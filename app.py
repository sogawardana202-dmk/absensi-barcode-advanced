from flask import Flask, render_template, request, jsonify, redirect, url_for, session, send_file
from flask_socketio import SocketIO, emit
import sqlite3
import datetime
from datetime import date, datetime
import cv2
from pyzbar.pyzbar import decode
import numpy as np
import os
import shutil
import pandas as pd
import io
from geopy.distance import geodesic
from apscheduler.schedulers.background import BackgroundScheduler
import json

app = Flask(__name__)
app.config['SECRET_KEY'] = 'smkn1airputih2024_advanced'
socketio = SocketIO(app)

# Konfigurasi
SCHOOL_LOCATION = (-1.2345, 100.1234)  # Ganti dengan koordinat sekolah
ALLOWED_DISTANCE_KM = 0.5  # 500 meter

# Inisialisasi database
def init_db():
    conn = sqlite3.connect('absensi.db')
    c = conn.cursor()

    # Tabel users
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  username TEXT UNIQUE,
                  password TEXT,
                  role TEXT,
                  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')

    # Tabel siswa
    c.execute('''CREATE TABLE IF NOT EXISTS siswa
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  nis TEXT UNIQUE,
                  nama TEXT,
                  kelas TEXT,
                  jurusan TEXT,
                  foto TEXT)''')

    # Tabel absensi
    c.execute('''CREATE TABLE IF NOT EXISTS absensi
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  nis TEXT,
                  nama TEXT,
                  kelas TEXT,
                  jurusan TEXT,
                  tanggal DATE,
                  jam TIME,
                  status TEXT,
                  latitude REAL,
                  longitude REAL,
                  foto_bukti TEXT,
                  FOREIGN KEY (nis) REFERENCES siswa (nis))''')

    # Insert sample data
    sample_users = [
        ('admin', 'admin123', 'admin'),
        ('guru', 'guru123', 'guru'),
        ('operator', 'operator123', 'operator')
    ]

    sample_siswa = [
        ('12345', 'Ahmad Rizki', 'XII TKJ 1', 'Teknik Komputer dan Jaringan', 'ahmad.jpg'),
        ('12346', 'Siti Aisyah', 'XII TKJ 1', 'Teknik Komputer dan Jaringan', 'siti.jpg'),
        ('12347', 'Budi Santoso', 'XII TKJ 2', 'Teknik Komputer dan Jaringan', 'budi.jpg'),
        ('12348', 'Maya Sari', 'XII RPL 1', 'Rekayasa Perangkat Lunak', 'maya.jpg'),
        ('12349', 'Rizki Pratama', 'XII RPL 1', 'Rekayasa Perangkat Lunak', 'rizki.jpg'),
    ]

    try:
        c.executemany('INSERT OR IGNORE INTO users (username, password, role) VALUES (?, ?, ?)', sample_users)
        c.executemany('INSERT OR IGNORE INTO siswa (nis, nama, kelas, jurusan, foto) VALUES (?, ?, ?, ?, ?)', sample_siswa)
    except Exception as e:
        print(f"Database init error: {e}")

    conn.commit()
    conn.close()

init_db()

# Backup database otomatis
def backup_database():
    backup_dir = 'backups'
    if not os.path.exists(backup_dir):
        os.makedirs(backup_dir)

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_file = os.path.join(backup_dir, f'absensi_backup_{timestamp}.db')

    try:
        shutil.copy2('absensi.db', backup_file)
        print(f"Backup created: {backup_file}")

        # Hapus backup lama (simpan hanya 7 hari terakhir)
        for file in os.listdir(backup_dir):
            file_path = os.path.join(backup_dir, file)
            if os.path.isfile(file_path):
                file_time = datetime.fromtimestamp(os.path.getctime(file_path))
                if (datetime.now() - file_time).days > 7:
                    os.remove(file_path)
                    print(f"Old backup deleted: {file_path}")
    except Exception as e:
        print(f"Backup error: {e}")

# Schedule backup setiap hari jam 00:00
scheduler = BackgroundScheduler()
scheduler.add_job(func=backup_database, trigger='cron', hour=0, minute=0)
scheduler.start()

# Helper functions
def is_within_school_area(user_lat, user_lng):
    if not user_lat or not user_lng:
        return True  # Skip location check if not provided

    user_location = (user_lat, user_lng)
    distance = geodesic(SCHOOL_LOCATION, user_location).km
    return distance <= ALLOWED_DISTANCE_KM

def send_notification(message, type='info'):
    socketio.emit('notification', {
        'message': message,
        'type': type,
        'timestamp': datetime.now().isoformat()
    })

def get_statistics():
    conn = sqlite3.connect('absensi.db')
    c = conn.cursor()

    today = date.today().isoformat()

    # Total siswa
    c.execute('SELECT COUNT(*) FROM siswa')
    total_siswa = c.fetchone()[0]

    # Absensi hari ini
    c.execute('SELECT COUNT(*) FROM absensi WHERE tanggal = ?', (today,))
    absensi_hari_ini = c.fetchone()[0]

    # Persentase
    persentase = (absensi_hari_ini / total_siswa * 100) if total_siswa > 0 else 0

    # Top kelas
    c.execute('''SELECT kelas, COUNT(*) as total
                 FROM absensi WHERE tanggal = ?
                 GROUP BY kelas ORDER BY total DESC LIMIT 5''', (today,))
    top_kelas = c.fetchall()

    # Riwayat 7 hari
    c.execute('''SELECT tanggal, COUNT(*) as total
                 FROM absensi
                 WHERE tanggal >= date('now', '-7 days')
                 GROUP BY tanggal ORDER BY tanggal''')
    riwayat_7_hari = c.fetchall()

    conn.close()

    return {
        'total_siswa': total_siswa,
        'absensi_hari_ini': absensi_hari_ini,
        'persentase': persentase,
        'top_kelas': top_kelas,
        'riwayat_7_hari': riwayat_7_hari
    }

# Routes
@app.route('/')
def index():
    if 'user_id' in session:
        if session['role'] == 'admin':
            return redirect(url_for('admin_dashboard'))
        else:
            return redirect(url_for('absensi'))
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = sqlite3.connect('absensi.db')
        c = conn.cursor()
        c.execute('SELECT * FROM users WHERE username = ? AND password = ?', (username, password))
        user = c.fetchone()
        conn.close()

        if user:
            session['user_id'] = user[0]
            session['username'] = user[1]
            session['role'] = user[3]

            if user[3] == 'admin':
                return redirect(url_for('admin_dashboard'))
            else:
                return redirect(url_for('absensi'))
        else:
            return render_template('login.html', error='Username atau password salah')

    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/absensi')
def absensi():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return render_template('absensi.html')

@app.route('/admin')
def admin_dashboard():
    if 'user_id' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))

    stats = get_statistics()
    return render_template('admin.html', **stats)

@app.route('/scan_barcode', methods=['POST'])
def scan_barcode():
    try:
        if 'barcode_image' not in request.files:
            return jsonify({'success': False, 'message': 'Tidak ada file yang diupload'})

        file = request.files['barcode_image']
        if file.filename == '':
            return jsonify({'success': False, 'message': 'Tidak ada file yang dipilih'})

        # Simpan file sementara
        filename = 'temp_barcode.png'
        file.save(filename)

        # Baca dan decode barcode
        image = cv2.imread(filename)
        decoded_objects = decode(image)

        # Hapus file sementara
        os.remove(filename)

        if not decoded_objects:
            return jsonify({'success': False, 'message': 'Tidak dapat membaca barcode'})

        nis = decoded_objects[0].data.decode('utf-8')

        # Cari data siswa
        conn = sqlite3.connect('absensi.db')
        c = conn.cursor()
        c.execute('SELECT * FROM siswa WHERE nis = ?', (nis,))
        siswa = c.fetchone()

        if not siswa:
            conn.close()
            return jsonify({'success': False, 'message': 'Siswa tidak ditemukan'})

        # Cek apakah sudah absen hari ini
        today = date.today().isoformat()
        c.execute('SELECT * FROM absensi WHERE nis = ? AND tanggal = ?', (nis, today))
        sudah_absen = c.fetchone()

        if sudah_absen:
            conn.close()
            return jsonify({'success': False, 'message': 'Siswa sudah absen hari ini'})

        # Simpan absensi
        now = datetime.now()
        waktu_absen = now.strftime('%H:%M:%S')

        c.execute('''INSERT INTO absensi (nis, nama, kelas, jurusan, tanggal, jam, status)
                     VALUES (?, ?, ?, ?, ?, ?, ?)''',
                  (siswa[1], siswa[2], siswa[3], siswa[4], today, waktu_absen, 'Hadir'))

        conn.commit()
        conn.close()

        # Kirim notifikasi real-time
        send_notification(f'{siswa[2]} telah melakukan absensi', 'success')

        return jsonify({
            'success': True,
            'message': 'Absensi berhasil',
            'data': {
                'nis': siswa[1],
                'nama': siswa[2],
                'kelas': siswa[3],
                'jurusan': siswa[4],
                'jam': waktu_absen
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error: {str(e)}'})

@app.route('/manual_entry', methods=['POST'])
def manual_entry():
    nis = request.form.get('nis')
    latitude = request.form.get('latitude')
    longitude = request.form.get('longitude')

    if not nis:
        return jsonify({'success': False, 'message': 'NIS harus diisi'})

    # Cek lokasi jika provided
    if latitude and longitude:
        if not is_within_school_area(float(latitude), float(longitude)):
            return jsonify({'success': False, 'message': 'Anda harus berada di area sekolah untuk absensi'})

    # Cari data siswa
    conn = sqlite3.connect('absensi.db')
    c = conn.cursor()
    c.execute('SELECT * FROM siswa WHERE nis = ?', (nis,))
    siswa = c.fetchone()

    if not siswa:
        conn.close()
        return jsonify({'success': False, 'message': 'Siswa tidak ditemukan'})

    # Cek apakah sudah absen hari ini
    today = date.today().isoformat()
    c.execute('SELECT * FROM absensi WHERE nis = ? AND tanggal = ?', (nis, today))
    sudah_absen = c.fetchone()

    if sudah_absen:
        conn.close()
        return jsonify({'success': False, 'message': 'Siswa sudah absen hari ini'})

    # Simpan absensi
    now = datetime.now()
    waktu_absen = now.strftime('%H:%M:%S')

    c.execute('''INSERT INTO absensi (nis, nama, kelas, jurusan, tanggal, jam, status, latitude, longitude)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
              (siswa[1], siswa[2], siswa[3], siswa[4], today, waktu_absen, 'Hadir', latitude, longitude))

    conn.commit()
    conn.close()

    # Kirim notifikasi
    send_notification(f'{siswa[2]} - Absensi manual berhasil', 'success')

    return jsonify({
        'success': True,
        'message': 'Absensi manual berhasil',
        'data': {
            'nis': siswa[1],
            'nama': siswa[2],
            'kelas': siswa[3],
            'jurusan': siswa[4],
            'jam': waktu_absen
        }
    })

@app.route('/hasil')
def hasil():
    tanggal = request.args.get('tanggal', date.today().isoformat())

    conn = sqlite3.connect('absensi.db')
    c = conn.cursor()

    c.execute('''SELECT * FROM absensi WHERE tanggal = ? ORDER BY jam DESC''', (tanggal,))
    absensi_data = c.fetchall()

    c.execute('''SELECT COUNT(*) FROM absensi WHERE tanggal = ?''', (tanggal,))
    total_absen = c.fetchone()[0]

    c.execute('''SELECT COUNT(*) FROM siswa''')
    total_siswa = c.fetchone()[0]

    conn.close()

    return render_template('hasil.html',
                         absensi_data=absensi_data,
                         tanggal=tanggal,
                         total_absen=total_absen,
                         total_siswa=total_siswa,
                         now=datetime.now())  # ← TAMBAHKAN INI


@app.route('/export/excel')
def export_excel():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    tanggal = request.args.get('tanggal', date.today().isoformat())

    conn = sqlite3.connect('absensi.db')
    df = pd.read_sql_query('''
        SELECT nis, nama, kelas, jurusan, jam, status
        FROM absensi WHERE tanggal = ?
    ''', conn, params=(tanggal,))
    conn.close()

    # Create Excel in memory
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        df.to_excel(writer, sheet_name='Absensi', index=False)

        # Auto-adjust columns width
        worksheet = writer.sheets['Absensi']
        for i, col in enumerate(df.columns):
            max_len = max(df[col].astype(str).map(len).max(), len(col)) + 2
            worksheet.set_column(i, i, max_len)

    output.seek(0)

    return send_file(output,
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                     as_attachment=True,
                     download_name=f'absensi_{tanggal}.xlsx')

@app.route('/api/statistics')
def api_statistics():
    stats = get_statistics()
    return jsonify(stats)

@app.route('/api/recent_activity')
def api_recent_activity():
    conn = sqlite3.connect('absensi.db')
    c = conn.cursor()
    c.execute('''SELECT nama, kelas, jam FROM absensi
                 WHERE tanggal = ? ORDER BY jam DESC LIMIT 10''',
              (date.today().isoformat(),))
    activities = c.fetchall()
    conn.close()

    return jsonify([{
        'nama': activity[0],
        'kelas': activity[1],
        'jam': activity[2]
    } for activity in activities])


@app.route('/tambah_siswa', methods=['GET', 'POST'])
def tambah_siswa():
    if 'user_id' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))

    if request.method == 'POST':
        nis = request.form['nis']
        nama = request.form['nama']
        kelas = request.form['kelas']
        jurusan = request.form['jurusan']

        conn = sqlite3.connect('absensi.db')
        c = conn.cursor()

        try:
            c.execute('INSERT INTO siswa (nis, nama, kelas, jurusan) VALUES (?, ?, ?, ?)',
                     (nis, nama, kelas, jurusan))
            conn.commit()
            message = 'Siswa berhasil ditambahkan!'
            message_type = 'success'
        except sqlite3.IntegrityError:
            message = 'NIS sudah ada! Gunakan NIS yang berbeda.'
            message_type = 'danger'
        finally:
            conn.close()

        return render_template('tambah_siswa.html', message=message, message_type=message_type)

    return render_template('tambah_siswa.html')

@app.route('/data_siswa')
def data_siswa():
    if 'user_id' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))

    conn = sqlite3.connect('absensi.db')
    c = conn.cursor()
    c.execute('SELECT * FROM siswa ORDER BY kelas, nama')
    siswa_data = c.fetchall()
    conn.close()

    return render_template('data_siswa.html', siswa_data=siswa_data)


@app.route('/edit_siswa/<int:siswa_id>', methods=['GET', 'POST'])
def edit_siswa(siswa_id):
    if 'user_id' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))

    conn = sqlite3.connect('absensi.db')
    c = conn.cursor()

    if request.method == 'POST':
        nis = request.form['nis']
        nama = request.form['nama']
        kelas = request.form['kelas']
        jurusan = request.form['jurusan']

        try:
            c.execute('''UPDATE siswa SET nis = ?, nama = ?, kelas = ?, jurusan = ?
                         WHERE id = ?''', (nis, nama, kelas, jurusan, siswa_id))
            conn.commit()
            conn.close()
            return redirect(url_for('data_siswa'))
        except sqlite3.IntegrityError:
            conn.close()
            return render_template('edit_siswa.html',
                                 error='NIS sudah ada! Gunakan NIS yang berbeda.',
                                 siswa=('', '', '', ''))

    # GET request - ambil data siswa
    c.execute('SELECT * FROM siswa WHERE id = ?', (siswa_id,))
    siswa = c.fetchone()
    conn.close()

    if not siswa:
        return redirect(url_for('data_siswa'))

    return render_template('edit_siswa.html', siswa=siswa)

@app.route('/hapus_siswa/<int:siswa_id>')
def hapus_siswa(siswa_id):
    if 'user_id' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))

    conn = sqlite3.connect('absensi.db')
    c = conn.cursor()

    # Hapus data absensi siswa terlebih dahulu (foreign key constraint)
    c.execute('DELETE FROM absensi WHERE nis = (SELECT nis FROM siswa WHERE id = ?)', (siswa_id,))

    # Hapus data siswa
    c.execute('DELETE FROM siswa WHERE id = ?', (siswa_id,))
    conn.commit()
    conn.close()

    return redirect(url_for('data_siswa'))

# WebSocket events
@socketio.on('connect')
def handle_connect():
    print('Client connected')
    emit('connection_response', {'data': 'Connected to attendance system'})

@socketio.on('disconnect')
def handle_disconnect():
    print('Client disconnected')

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)
