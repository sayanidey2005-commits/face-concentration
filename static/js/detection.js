class ConcentrationTracker {
    constructor() {
        this.isTracking = false;
        this.sessionStartTime = null;
        this.focusData = [];
        this.distractionCount = 0;
        this.chart = null;
        this.dataUpdateInterval = null;
        this.cameraStream = null;
        
        this.initializeElements();
        this.initializeChart();
        this.setupEventListeners();
        this.setupVideoFeed();
    }
    
    initializeElements() {
        this.videoFeed = document.getElementById('video-feed');
        this.startBtn = document.getElementById('start-camera');
        this.stopBtn = document.getElementById('stop-camera');
        this.fullscreenBtn = document.getElementById('fullscreen');
        this.resetBtn = document.getElementById('reset-session');
        this.concentrationFill = document.getElementById('concentration-fill');
        this.concentrationText = document.getElementById('concentration-text');
        this.focusScore = document.getElementById('focus-score');
        this.eyeAR = document.getElementById('eye-ar');
        this.mouthAR = document.getElementById('mouth-ar');
        this.sessionTime = document.getElementById('session-time');
        this.totalTime = document.getElementById('total-time');
        this.statusDot = document.getElementById('status-dot');
        this.statusText = document.getElementById('status-text');
        this.peakFocus = document.getElementById('peak-focus');
        this.avgFocus = document.getElementById('avg-focus');
        this.distractionCountEl = document.getElementById('distraction-count');
        this.faceStatus = document.getElementById('faceStatus');
        this.permissionAlert = document.getElementById('permissionAlert');
        this.errorAlert = document.getElementById('errorAlert');
    }
    
    initializeChart() {
        const ctx = document.getElementById('focus-chart').getContext('2d');
        this.chart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: Array.from({length: 20}, (_, i) => ''),
                datasets: [{
                    label: 'Concentration Level',
                    data: Array(20).fill(0),
                    borderColor: '#6366f1',
                    backgroundColor: 'rgba(99, 102, 241, 0.1)',
                    borderWidth: 2,
                    fill: true,
                    tension: 0.4,
                    pointBackgroundColor: '#6366f1',
                    pointBorderColor: '#ffffff',
                    pointBorderWidth: 2,
                    pointRadius: 3,
                    pointHoverRadius: 5
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: {
                        beginAtZero: true,
                        max: 100,
                        grid: {
                            color: 'rgba(0, 0, 0, 0.1)'
                        },
                        ticks: {
                            callback: function(value) {
                                return value + '%';
                            }
                        }
                    },
                    x: {
                        grid: {
                            display: false
                        },
                        ticks: {
                            display: false
                        }
                    }
                },
                plugins: {
                    legend: {
                        display: false
                    },
                    tooltip: {
                        callbacks: {
                            label: function(context) {
                                return `Concentration: ${context.parsed.y}%`;
                            }
                        }
                    }
                },
                interaction: {
                    intersect: false,
                    mode: 'index'
                }
            }
        });
    }
    
    setupEventListeners() {
        this.startBtn.addEventListener('click', () => this.startTracking());
        this.stopBtn.addEventListener('click', () => this.stopTracking());
        this.fullscreenBtn.addEventListener('click', () => this.toggleFullscreen());
        this.resetBtn.addEventListener('click', () => this.resetSession());
        
        // Handle page visibility changes
        document.addEventListener('visibilitychange', () => {
            if (document.hidden) {
                this.stopTracking();
            }
        });
    }
    
    setupVideoFeed() {
        // Set up error handling for video feed
        this.videoFeed.onerror = () => {
            this.showError('Failed to load video feed. Please check camera permissions.');
        };
        
        this.videoFeed.onload = () => {
            this.hideAlerts();
        };
    }
    
    async startTracking() {
        try {
            // Request camera permission first
            await this.requestCameraPermission();
            
            this.isTracking = true;
            this.sessionStartTime = Date.now();
            this.focusData = [];
            this.distractionCount = 0;
            
            this.startBtn.disabled = true;
            this.stopBtn.disabled = false;
            this.resetBtn.disabled = false;
            
            this.statusDot.className = 'status-dot';
            this.statusText.textContent = 'Initializing...';
            this.faceStatus.innerHTML = '<i class="fas fa-search"></i><span>Searching for face...</span>';
            
            // Reset chart
            this.chart.data.datasets[0].data = Array(20).fill(0);
            this.chart.update();
            
            this.updateSessionTimer();
            this.startDataUpdates();
            
            this.showNotification('Camera started successfully! Face detection is now active.', 'success');
            
        } catch (error) {
            console.error('Error starting tracking:', error);
            this.showError('Failed to start camera: ' + error.message);
        }
    }
    
    async requestCameraPermission() {
        try {
            this.cameraStream = await navigator.mediaDevices.getUserMedia({ 
                video: { 
                    width: { ideal: 640 },
                    height: { ideal: 480 },
                    frameRate: { ideal: 30 }
                } 
            });
            
            // Stop the stream immediately since we're using Flask video feed
            this.cameraStream.getTracks().forEach(track => track.stop());
            
            this.hideAlerts();
            return true;
            
        } catch (error) {
            if (error.name === 'NotAllowedError') {
                this.showPermissionAlert();
            } else if (error.name === 'NotFoundError') {
                this.showError('No camera found on your device.');
            } else if (error.name === 'NotReadableError') {
                this.showError('Camera is already in use by another application.');
            } else {
                this.showError('Unable to access camera: ' + error.message);
            }
            throw error;
        }
    }
    
    stopTracking() {
        this.isTracking = false;
        this.startBtn.disabled = false;
        this.stopBtn.disabled = true;
        
        this.statusText.textContent = 'Ready';
        this.statusDot.className = 'status-dot';
        this.faceStatus.innerHTML = '<i class="fas fa-user"></i><span>Waiting for face detection...</span>';
        
        if (this.dataUpdateInterval) {
            clearInterval(this.dataUpdateInterval);
            this.dataUpdateInterval = null;
        }
        
        if (this.cameraStream) {
            this.cameraStream.getTracks().forEach(track => track.stop());
            this.cameraStream = null;
        }
        
        this.calculateSessionSummary();
        this.showNotification('Tracking stopped.', 'info');
    }
    
    startDataUpdates() {
        this.dataUpdateInterval = setInterval(() => {
            this.updateConcentrationData();
        }, 1000);
    }
    
    async updateConcentrationData() {
        if (!this.isTracking) return;
        
        try {
            const response = await fetch('/api/concentration_data');
            if (!response.ok) throw new Error('Network response was not ok');
            
            const data = await response.json();
            
            const concentration = data.score || 0;
            const status = data.status || 'Unknown';
            const distractionCount = data.distraction_count || 0;
            
            // Update UI elements
            this.concentrationFill.style.width = `${concentration}%`;
            this.concentrationText.textContent = `${concentration}%`;
            this.focusScore.textContent = `${concentration}%`;
            
            // Update status with color coding
            this.statusText.textContent = status;
            this.statusDot.className = 'status-dot ' + 
                (status === 'Focused' ? 'focused' : 
                 status === 'Moderate' ? 'moderate' : 
                 status === 'Distracted' ? 'distracted' : '');
            
            // Update face status
            if (status === 'No face detected') {
                this.faceStatus.innerHTML = '<i class="fas fa-user-slash"></i><span>No face detected</span>';
                this.faceStatus.style.color = '#ef4444';
            } else {
                this.faceStatus.innerHTML = `<i class="fas fa-user-check"></i><span>Face detected - ${status}</span>`;
                this.faceStatus.style.color = status === 'Focused' ? '#10b981' : 
                                            status === 'Moderate' ? '#f59e0b' : '#ef4444';
            }
            
            // Update chart
            this.focusData.push(concentration);
            if (this.focusData.length > 20) {
                this.focusData.shift();
            }
            
            this.chart.data.datasets[0].data = [...this.focusData];
            this.chart.update('active');
            
            // Update distraction count
            this.distractionCount = distractionCount;
            this.distractionCountEl.textContent = this.distractionCount;
            
        } catch (error) {
            console.error('Error updating concentration data:', error);
            if (this.isTracking) {
                this.showError('Failed to get concentration data. Please check your connection.');
            }
        }
    }
    
    updateSessionTimer() {
        if (!this.isTracking) return;
        
        const elapsed = Math.floor((Date.now() - this.sessionStartTime) / 1000);
        const minutes = Math.floor(elapsed / 60);
        const seconds = elapsed % 60;
        
        const timeString = `${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;
        this.sessionTime.textContent = timeString;
        this.totalTime.textContent = timeString;
        
        setTimeout(() => this.updateSessionTimer(), 1000);
    }
    
    calculateSessionSummary() {
        if (this.focusData.length === 0) {
            this.peakFocus.textContent = '0%';
            this.avgFocus.textContent = '0%';
            return;
        }
        
        const peak = Math.max(...this.focusData);
        const average = this.focusData.reduce((a, b) => a + b, 0) / this.focusData.length;
        
        this.peakFocus.textContent = `${Math.round(peak)}%`;
        this.avgFocus.textContent = `${Math.round(average)}%`;
    }
    
    async resetSession() {
        try {
            const response = await fetch('/api/reset_session', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            });
            
            if (response.ok) {
                this.focusData = [];
                this.distractionCount = 0;
                this.distractionCountEl.textContent = '0';
                this.sessionTime.textContent = '00:00';
                this.totalTime.textContent = '00:00';
                this.peakFocus.textContent = '0%';
                this.avgFocus.textContent = '0%';
                this.concentrationFill.style.width = '0%';
                this.concentrationText.textContent = '0%';
                this.focusScore.textContent = '0%';
                
                this.chart.data.datasets[0].data = Array(20).fill(0);
                this.chart.update();
                
                this.showNotification('Session reset successfully!', 'success');
            }
        } catch (error) {
            console.error('Error resetting session:', error);
            this.showError('Error resetting session.');
        }
    }
    
    toggleFullscreen() {
        const videoWrapper = document.querySelector('.video-wrapper');
        
        if (!document.fullscreenElement) {
            if (videoWrapper.requestFullscreen) {
                videoWrapper.requestFullscreen();
            } else if (videoWrapper.webkitRequestFullscreen) {
                videoWrapper.webkitRequestFullscreen();
            } else if (videoWrapper.msRequestFullscreen) {
                videoWrapper.msRequestFullscreen();
            }
        } else {
            if (document.exitFullscreen) {
                document.exitFullscreen();
            } else if (document.webkitExitFullscreen) {
                document.webkitExitFullscreen();
            } else if (document.msExitFullscreen) {
                document.msExitFullscreen();
            }
        }
    }
    
    showPermissionAlert() {
        this.permissionAlert.style.display = 'block';
        this.errorAlert.style.display = 'none';
    }
    
    showError(message) {
        document.getElementById('errorMessage').textContent = message;
        this.errorAlert.style.display = 'block';
        this.permissionAlert.style.display = 'none';
    }
    
    hideAlerts() {
        this.permissionAlert.style.display = 'none';
        this.errorAlert.style.display = 'none';
    }
    
    showNotification(message, type = 'info') {
        const notification = document.createElement('div');
        notification.style.cssText = `
            position: fixed;
            top: 100px;
            right: 20px;
            background: ${type === 'success' ? '#10b981' : type === 'error' ? '#ef4444' : '#6366f1'};
            color: white;
            padding: 1rem 1.5rem;
            border-radius: 0.5rem;
            box-shadow: 0 10px 25px rgba(0,0,0,0.2);
            z-index: 10000;
            transform: translateX(400px);
            transition: transform 0.3s ease;
            max-width: 400px;
        `;
        notification.textContent = message;
        
        document.body.appendChild(notification);
        
        setTimeout(() => {
            notification.style.transform = 'translateX(0)';
        }, 100);
        
        setTimeout(() => {
            notification.style.transform = 'translateX(400px)';
            setTimeout(() => {
                if (notification.parentNode) {
                    notification.parentNode.removeChild(notification);
                }
            }, 300);
        }, 4000);
    }
}

// Initialize the tracker when the page loads
document.addEventListener('DOMContentLoaded', () => {
    window.concentrationTracker = new ConcentrationTracker();
});