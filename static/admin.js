// Advanced admin dashboard functionality
class AdminDashboard {
    constructor() {
        this.initializeCharts();
        this.loadRealTimeData();
        this.setupAutoRefresh();
    }

    initializeCharts() {
        // Attendance trend chart
        this.attendanceChart = new Chart(
            document.getElementById('attendanceChart'),
            {
                type: 'line',
                data: {
                    labels: [],
                    datasets: [{
                        label: 'Absensi Harian',
                        data: [],
                        borderColor: '#0066cc',
                        backgroundColor: 'rgba(0, 102, 204, 0.1)',
                        tension: 0.4,
                        fill: true
                    }]
                },
                options: {
                    responsive: true,
                    plugins: {
                        legend: {
                            display: false
                        },
                        tooltip: {
                            mode: 'index',
                            intersect: false
                        }
                    },
                    scales: {
                        y: {
                            beginAtZero: true,
                            title: {
                                display: true,
                                text: 'Jumlah Absensi'
                            }
                        }
                    }
                }
            }
        );

        // Class distribution chart
        this.classChart = new Chart(
            document.getElementById('classChart'),
            {
                type: 'doughnut',
                data: {
                    labels: [],
                    datasets: [{
                        data: [],
                        backgroundColor: [
                            '#0066cc', '#00a859', '#ff6b00', 
                            '#ff6b6b', '#764ba2', '#f9c74f'
                        ]
                    }]
                },
                options: {
                    responsive: true,
                    plugins: {
                        legend: {
                            position: 'bottom'
                        }
                    }
                }
            }
        );
    }

    async loadRealTimeData() {
        try {
            const [statsResponse, activityResponse] = await Promise.all([
                fetch('/api/statistics'),
                fetch('/api/recent_activity')
            ]);

            const stats = await statsResponse.json();
            const activities = await activityResponse.json();

            this.updateDashboard(stats);
            this.updateCharts(stats);
            this.updateActivity(activities);

        } catch (error) {
            console.error('Error loading real-time data:', error);
        }
    }

    updateDashboard(stats) {
        // Update stat cards if they exist
        const elements = {
            'total_siswa': stats.total_siswa,
            'absensi_hari_ini': stats.absensi_hari_ini,
            'persentase': stats.persentase.toFixed(1)
        };

        Object.keys(elements).forEach(key => {
            const element = document.getElementById(key);
            if (element) {
                element.textContent = elements[key];
            }
        });
    }

    updateCharts(stats) {
        // Update line chart with 7-day history
        if (stats.riwayat_7_hari && this.attendanceChart) {
            const labels = stats.riwayat_7_hari.map(item => {
                const date = new Date(item[0]);
                return date.toLocaleDateString('id-ID', { weekday: 'short' });
            });
            const data = stats.riwayat_7_hari.map(item => item[1]);

            this.attendanceChart.data.labels = labels;
            this.attendanceChart.data.datasets[0].data = data;
            this.attendanceChart.update();
        }

        // Update class distribution chart
        if (stats.top_kelas && this.classChart) {
            const labels = stats.top_kelas.map(item => item[0]);
            const data = stats.top_kelas.map(item => item[1]);

            this.classChart.data.labels = labels;
            this.classChart.data.datasets[0].data = data;
            this.classChart.update();
        }
    }

    updateActivity(activities) {
        const activityContainer = document.getElementById('recentActivity');
        
        if (activities.length === 0) {
            activityContainer.innerHTML = `
                <div class="text-center text-muted py-4">
                    <i class="fas fa-inbox fa-2x mb-3"></i>
                    <p>Tidak ada aktivitas terbaru</p>
                </div>
            `;
            return;
        }

        const activityHtml = activities.map(activity => `
            <div class="d-flex justify-content-between align-items-center border-bottom py-2">
                <div class="flex-grow-1">
                    <h6 class="mb-1 text-primary">${activity.nama}</h6>
                    <small class="text-muted">
                        <i class="fas fa-users me-1"></i>${activity.kelas}
                        <i class="fas fa-clock ms-2 me-1"></i>${activity.jam}
                    </small>
                </div>
                <span class="badge bg-success">
                    <i class="fas fa-check me-1"></i>Hadir
                </span>
            </div>
        `).join('');

        activityContainer.innerHTML = activityHtml;
    }

    setupAutoRefresh() {
        // Refresh data every 30 seconds
        setInterval(() => {
            this.loadRealTimeData();
        }, 30000);
    }
}

// Initialize dashboard when page loads
document.addEventListener('DOMContentLoaded', function() {
    new AdminDashboard();
});
