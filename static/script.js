// JavaScript untuk aplikasi absensi barcode advanced
const socket = io();

// Global variables
let currentLocation = null;

document.addEventListener('DOMContentLoaded', function() {
    // Initialize components
    initializeSocket();
    initializeGPS();
    loadInitialData();
    
    // Event handlers
    const uploadForm = document.getElementById('uploadForm');
    if (uploadForm) {
        uploadForm.addEventListener('submit', handleBarcodeUpload);
    }

    const manualForm = document.getElementById('manualForm');
    if (manualForm) {
        manualForm.addEventListener('submit', handleManualEntry);
    }
});

// Socket.IO initialization
function initializeSocket() {
    socket.on('connect', function() {
        console.log('Connected to server');
        showNotification('Terhubung ke sistem real-time', 'success');
    });

    socket.on('notification', function(data) {
        showNotification(data.message, data.type);
    });

    socket.on('attendance_update', function(data) {
        addToActivityList(data);
        updateStats();
    });

    socket.on('disconnect', function() {
        showNotification('Koneksi terputus', 'warning');
    });
}

// GPS functionality
function initializeGPS() {
    if ("geolocation" in navigator) {
        navigator.geolocation.getCurrentPosition(
            function(position) {
                currentLocation = {
                    latitude: position.coords.latitude,
                    longitude: position.coords.longitude
                };
                document.getElementById('gpsStatus').innerHTML = 
                    '<span class="text-success">Lokasi terdeteksi - Di area sekolah</span>';
            },
            function(error) {
                console.error("GPS Error:", error);
                document.getElementById('gpsStatus').innerHTML = 
                    '<span class="text-warning">Lokasi tidak terdeteksi - Absensi tetap bisa dilakukan</span>';
            },
            {
                enableHighAccuracy: true,
                timeout: 10000,
                maximumAge: 60000
            }
        );
    } else {
        document.getElementById('gpsStatus').innerHTML = 
            '<span class="text-warning">GPS tidak didukung di browser ini</span>';
    }
}

// Load initial data
async function loadInitialData() {
    try {
        // Load statistics
        const statsResponse = await fetch('/api/statistics');
        const stats = await statsResponse.json();
        
        document.getElementById('todayCount').textContent = stats.absensi_hari_ini;
        document.getElementById('totalStudents').textContent = stats.total_siswa;
        
        // Load recent activities
        const activityResponse = await fetch('/api/recent_activity');
        const activities = await activityResponse.json();
        
        activities.forEach(activity => {
            addToActivityList(activity);
        });
        
        updateActivityCount();
        
    } catch (error) {
        console.error('Error loading initial data:', error);
    }
}

// Handle barcode upload
async function handleBarcodeUpload(e) {
    e.preventDefault();
    
    const formData = new FormData();
    const fileInput = document.getElementById('barcodeImage');
    const scanButton = document.getElementById('scanButton');
    
    if (!fileInput.files[0]) {
        showAlert('Pilih file gambar terlebih dahulu', 'warning');
        return;
    }

    // Show loading state
    scanButton.innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i>Memproses...';
    scanButton.disabled = true;

    formData.append('barcode_image', fileInput.files[0]);

    try {
        const response = await fetch('/scan_barcode', {
            method: 'POST',
            body: formData
        });

        const result = await response.json();
        
        if (result.success) {
            showAlert(result.message, 'success');
            displayStudentInfo(result.data);
            // Trigger real-time update
            socket.emit('new_attendance', result.data);
        } else {
            showAlert(result.message, 'danger');
        }
    } catch (error) {
        console.error('Error:', error);
        showAlert('Terjadi kesalahan saat memproses barcode', 'danger');
    } finally {
        // Reset button state
        scanButton.innerHTML = '<i class="fas fa-qrcode me-2"></i>Scan Barcode';
        scanButton.disabled = false;
        // Reset form
        document.getElementById('uploadForm').reset();
    }
}

// Handle manual entry
async function handleManualEntry(e) {
    e.preventDefault();
    
    const nisInput = document.getElementById('nisInput');
    const manualButton = document.getElementById('manualButton');
    const nis = nisInput.value.trim();

    if (!nis) {
        showAlert('Masukkan NIS siswa', 'warning');
        return;
    }

    // Show loading state
    manualButton.innerHTML = '<i class="fas fa-spinner fa-spin me-1"></i>Memproses...';
    manualButton.disabled = true;

    const formData = new FormData();
    formData.append('nis', nis);
    
    // Add GPS data if available
    if (currentLocation) {
        formData.append('latitude', currentLocation.latitude);
        formData.append('longitude', currentLocation.longitude);
    }

    try {
        const response = await fetch('/manual_entry', {
            method: 'POST',
            body: formData
        });

        const result = await response.json();
        
        if (result.success) {
            showAlert(result.message, 'success');
            displayStudentInfo(result.data);
            // Trigger real-time update
            socket.emit('new_attendance', result.data);
            nisInput.value = '';
        } else {
            showAlert(result.message, 'danger');
        }
    } catch (error) {
        console.error('Error:', error);
        showAlert('Terjadi kesalahan saat memproses absensi', 'danger');
    } finally {
        // Reset button state
        manualButton.innerHTML = '<i class="fas fa-check me-1"></i>Absen';
        manualButton.disabled = false;
    }
}

// Display student information
function displayStudentInfo(data) {
    const studentInfoDiv = document.getElementById('studentInfo');
    
    const studentInfoHTML = `
        <div class="student-success-card p-3 rounded">
            <div class="text-center mb-3">
                <i class="fas fa-check-circle fa-3x text-success mb-2"></i>
                <h5 class="text-success">Absensi Berhasil!</h5>
            </div>
            <div class="row">
                <div class="col-md-6">
                    <p><strong><i class="fas fa-id-card me-2"></i>NIS:</strong> ${data.nis}</p>
                    <p><strong><i class="fas fa-user me-2"></i>Nama:</strong> ${data.nama}</p>
                </div>
                <div class="col-md-6">
                    <p><strong><i class="fas fa-users me-2"></i>Kelas:</strong> ${data.kelas}</p>
                    <p><strong><i class="fas fa-clock me-2"></i>Waktu:</strong> ${data.jam}</p>
                </div>
            </div>
            <div class="text-center mt-3">
                <small class="text-muted">
                    <i class="fas fa-info-circle me-1"></i>
                    Data telah tersimpan di database
                </small>
            </div>
        </div>
    `;
    
    studentInfoDiv.innerHTML = studentInfoHTML;
    studentInfoDiv.style.display = 'block';
    
    // Auto hide after 10 seconds
    setTimeout(() => {
        studentInfoDiv.style.display = 'none';
    }, 10000);
}

// Add activity to list
function addToActivityList(data) {
    const activityList = document.getElementById('activityList');
    
    // Remove empty state if exists
    const emptyState = activityList.querySelector('.text-center.text-muted');
    if (emptyState) {
        emptyState.remove();
    }
    
    const activityItem = document.createElement('div');
    activityItem.className = 'activity-item';
    
    const now = new Date();
    const timeString = now.toLocaleTimeString('id-ID');
    
    activityItem.innerHTML = `
        <div class="activity-icon">
            <i class="fas fa-user-check"></i>
        </div>
        <div class="activity-info">
            <p class="activity-name">${data.nama}</p>
            <p class="activity-details">${data.kelas} • ${data.jam}</p>
        </div>
        <div class="activity-time">
            <small class="text-muted">${timeString}</small>
        </div>
    `;
    
    // Add to top of the list
    activityList.insertBefore(activityItem, activityList.firstChild);
    
    // Limit to 10 items
    if (activityList.children.length > 10) {
        activityList.removeChild(activityList.lastChild);
    }
    
    updateActivityCount();
}

// Update activity count
function updateActivityCount() {
    const activityList = document.getElementById('activityList');
    const activityCount = document.getElementById('activityCount');
    const items = activityList.querySelectorAll('.activity-item');
    activityCount.textContent = items.length;
}

// Update statistics
async function updateStats() {
    try {
        const response = await fetch('/api/statistics');
        const stats = await response.json();
        
        document.getElementById('todayCount').textContent = stats.absensi_hari_ini;
        document.getElementById('totalStudents').textContent = stats.total_siswa;
    } catch (error) {
        console.error('Error updating stats:', error);
    }
}

// Show alert message
function showAlert(message, type) {
    const alertDiv = document.getElementById('resultAlert');
    alertDiv.textContent = message;
    alertDiv.className = `alert alert-${type} alert-dismissible fade show`;
    alertDiv.style.display = 'block';

    // Auto hide after 5 seconds
    setTimeout(() => {
        alertDiv.style.display = 'none';
    }, 5000);
}

// Show notification
function showNotification(message, type) {
    const notificationArea = document.getElementById('notificationArea');
    
    const notification = document.createElement('div');
    notification.className = `toast show align-items-center text-bg-${type} border-0 mb-2`;
    notification.innerHTML = `
        <div class="d-flex">
            <div class="toast-body">
                <i class="fas fa-${getNotificationIcon(type)} me-2"></i>
                ${message}
            </div>
            <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
        </div>
    `;
    
    notificationArea.appendChild(notification);
    
    // Auto remove after 5 seconds
    setTimeout(() => {
        if (notification.parentNode) {
            notification.remove();
        }
    }, 5000);
}

// Get appropriate icon for notification type
function getNotificationIcon(type) {
    const icons = {
        'success': 'check-circle',
        'danger': 'exclamation-triangle',
        'warning': 'exclamation-circle',
        'info': 'info-circle'
    };
    return icons[type] || 'info-circle';
}

// Real-time clock update
function updateClock() {
    const now = new Date();
    const timeString = now.toLocaleTimeString('id-ID');
    const dateString = now.toLocaleDateString('id-ID', {
        weekday: 'long',
        year: 'numeric',
        month: 'long',
        day: 'numeric'
    });
    
    const clockElement = document.getElementById('liveClock');
    if (clockElement) {
        clockElement.innerHTML = `
            <i class="fas fa-clock me-2"></i>${timeString}
            <br>
            <small>${dateString}</small>
        `;
    }
}

// Initialize clock if element exists
if (document.getElementById('liveClock')) {
    updateClock();
    setInterval(updateClock, 1000);
}
