class AWSMonitorDashboard {
                    constructor() {
            this.apiBase = '/api';
            this.refreshInterval = null;
            this.chart = null;
            this.isRefreshing = false;
            this.config = {
                auto_restart_enabled: true,
                max_restart_attempts: 3
            };
            
            this.init();
        }
            

            // Configuration Management
            async loadConfiguration() {
                try {
                    const response = await fetch('http://localhost:7004/api/config');
                    const config = await response.json();
                    
                    // Update UI
                    const toggle = document.getElementById('autoRestartToggle');
                    const status = document.getElementById('autoRestartStatus');
                    const maxAttempts = document.getElementById('maxRestartAttempts');
                    
                    if (config.auto_restart_enabled) {
                        toggle.classList.add('active');
                        status.textContent = 'Enabled';
                        status.style.color = '#00BF9A';
                    } else {
                        toggle.classList.remove('active');
                        status.textContent = 'Disabled';
                        status.style.color = '#FA5252';
                    }
                    
                    if (maxAttempts) {
                        maxAttempts.value = config.max_restart_attempts || 3;
                    }
                    
                    console.log('✅ Configuration loaded:', config);
                } catch (error) {
                    console.error('Failed to load configuration:', error);
                }
            }

            async toggleAutoRestart() {
                try {
                    // Get current config
                    const response = await fetch('http://localhost:7004/api/config');
                    const config = await response.json();
                    
                    // Toggle the setting
                    const newValue = !config.auto_restart_enabled;
                    
                    // Update on server
                    const updateResponse = await fetch('http://localhost:7004/api/config', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({auto_restart_enabled: newValue})
                    });
                    
                    const result = await updateResponse.json();
                    
                    if (result.success) {
                        console.log('✅ Auto-restart', newValue ? 'enabled' : 'disabled');
                        this.loadConfiguration(); // Refresh UI
                    } else {
                        console.error('Failed to update configuration');
                    }
                } catch (error) {
                    console.error('Error toggling auto-restart:', error);
                }
            }

            async updateMaxAttempts() {
                try {
                    const maxAttempts = document.getElementById('maxRestartAttempts').value;
                    
                    const response = await fetch('http://localhost:7004/api/config', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({max_restart_attempts: parseInt(maxAttempts)})
                    });
                    
                    const result = await response.json();
                    
                    if (result.success) {
                        console.log('✅ Max restart attempts updated to', maxAttempts);
                    } else {
                        console.error('Failed to update max attempts');
                    }
                } catch (error) {
                    console.error('Error updating max attempts:', error);
                }
            }

            async init() {
                this.setupEventListeners();
                        this.updateWatcherStatus();
        await this.loadConfig();
                await this.refreshData();
                this.startAutoRefresh();
                this.initChart();
            }
            
            setupEventListeners() {
                document.getElementById('startBtn').addEventListener('click', () => this.startMonitoring());
                document.getElementById('stopBtn').addEventListener('click', () => this.stopMonitoring());
                document.getElementById('refreshBtn').addEventListener('click', () => this.refreshData());
                
                // Auto-restart toggle
                document.getElementById('autoRestartToggle').addEventListener('click', () => this.toggleAutoRestart());
                
                // Max restart attempts
                document.getElementById('maxRestartAttempts').addEventListener('change', (e) => {
                    this.updateConfig('max_restart_attempts', parseInt(e.target.value));
                });
                
                // Error filters
                ['severityFilter', 'serviceFilter', 'limitFilter'].forEach(id => {
                    document.getElementById(id).addEventListener('change', () => this.loadErrors());
                });
                
                // Logs toggle
                document.getElementById('logsToggle').addEventListener('click', () => this.toggleLogs());
                
                // Log filters
                ['logLevelFilter', 'logServiceFilter', 'logLimitFilter'].forEach(id => {
                    document.getElementById(id).addEventListener('change', () => this.loadLogs());
                });
            }
            
            async loadConfig() {
                try {
                    const response = await fetch(`http://localhost:7004/api/config`);
                    this.config = await response.json();
                    this.updateConfigUI();
                } catch (error) {
                    console.error('Failed to load config:', error);
                }
            }
            
            updateConfigUI() {
                const toggle = document.getElementById('autoRestartToggle');
                const status = document.getElementById('autoRestartStatus');
                const maxAttempts = document.getElementById('maxRestartAttempts');
                
                if (this.config.auto_restart_enabled) {
                    toggle.classList.add('active');
                    status.textContent = 'Enabled';
                } else {
                    toggle.classList.remove('active');
                    status.textContent = 'Disabled';
                }
                
                maxAttempts.value = this.config.max_restart_attempts;
            }
            
            async toggleAutoRestart() {
                const newValue = !this.config.auto_restart_enabled;
                await this.updateConfig('auto_restart_enabled', newValue);
            }
            
            async updateConfig(key, value) {
                try {
                    const response = await fetch(`http://localhost:7004/api/config`, {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ [key]: value })
                    });
                    
                    if (response.ok) {
                        this.config[key] = value;
                        this.updateConfigUI();
                    }
                } catch (error) {
                    console.error('Failed to update config:', error);
                }
            }
            
            async startMonitoring() {
                try {
                    await fetch(`${this.apiBase}/start`, { method: 'POST' });
                    this.updateStatus('Running', true);
                } catch (error) {
                    console.error('Failed to start monitoring:', error);
                }
            }
            
            async stopMonitoring() {
                try {
                    await fetch(`${this.apiBase}/stop`, { method: 'POST' });
                    this.updateStatus('Stopped', false);
                } catch (error) {
                    console.error('Failed to stop monitoring:', error);
                }
            }
            
            updateStatus(status, running) {
                const statusEl = document.getElementById('monitorStatus');
                statusEl.className = `status-indicator ${running ? 'status-running' : 'status-stopped'}`;
                statusEl.innerHTML = `<div class="pulse"></div><span>${status}</span>`;
            }
            
            async refreshData() {
                // Prevent multiple simultaneous refreshes
                if (this.isRefreshing) {
                    console.log('⚠️ Refresh already in progress, skipping...');
                    return;
                }
                
                this.isRefreshing = true;
                
                // Update refresh button state
                const refreshBtn = document.getElementById('refreshBtn');
                if (refreshBtn) {
                    const originalText = refreshBtn.innerHTML;
                    refreshBtn.innerHTML = ' Refreshing...';
                    refreshBtn.disabled = true;
                }
                
                try {
                    await Promise.all([
                        this.loadServices(),
                        this.loadErrors(),
                        this.updateChart(),
                        this.loadLottoMonitoring(),
                        this.loadBackendMonitoring()
                    ]);
        this.updateWatcherStatus();
        await this.loadRestartActivity();

                    
                    // Retry chart initialization if it failed
                    if (!this.chart) {
                        console.log('🔄 Retrying chart initialization...');
                        setTimeout(() => {
                            this.initChart();
                            if (this.chart) {
                                this.updateChart();
                            }
                        }, 1000);
                    }
                } catch (error) {
                    console.error('❌ Error during refresh:', error);
                } finally {
                    this.isRefreshing = false;
                    
                    // Restore refresh button state
                    if (refreshBtn) {
                        refreshBtn.innerHTML = 'Refresh';
                        refreshBtn.disabled = false;
                    }
                }
            }
            
            async loadServices() {
                try {
                    const response = await fetch(`${this.apiBase}/health`);
                    const data = await response.json();
                    
                    this.updateStatus(data.monitoring ? 'Running' : 'Stopped', data.monitoring);
                    this.renderServices(data.services);
                } catch (error) {
                    console.error('Failed to load services:', error);
                    document.getElementById('servicesGrid').innerHTML = '<div class="no-data">Failed to load services</div>';
                }
            }
            
            renderServices(services) {
                const grid = document.getElementById('servicesGrid');
                
                if (Object.keys(services).length === 0) {
                    grid.innerHTML = '<div class="no-data">No services monitored yet</div>';
                    return;
                }
                
                grid.innerHTML = Object.entries(services).map(([name, service]) => {
                    let description = '';
                    switch (name.toLowerCase()) {
                        case 'ec2':
                            description = 'Virtual servers in the cloud for running apps, websites, or databases.';
                            break;
                        case 'ecs':
                            description = 'Run and manage containerized applications without managing servers.';
                            break;
                        case 'elasticbeanstalk':
                            description = 'Deploy and scale web apps automatically with minimal setup.';
                            break;
                        case 'lambda':
                            description = 'Serverless functions that run code in response to events.';
                            break;
                        case 'rds':
                            description = 'Managed relational databases with automated backups and scaling.';
                            break;
                        default:
                            description = '';
                    }

                    return `
                        <div class="service-card ${service.status}" data-service="${name}">
                            <div class="service-header">
                                <div class="service-name">${name}</div>
                                <div class="service-status status-${service.status}">${service.status}</div>
                            </div>
                            <div class="service-metrics">
                                <div class="metric">
                                    <div class="metric-value">${(service.response_time * 1000).toFixed(0)}ms</div>
                                    <div class="metric-label">Response Time</div>
                                </div>
                                <div class="metric">
                                    <div class="metric-value">${service.error_count}</div>
                                    <div class="metric-label">Errors</div>
                                </div>
                                <div class="metric">
                                    <div class="metric-value">${service.port}</div>
                                    <div class="metric-label">Port</div>
                                </div>
                                <div class="metric">
                                    <div class="metric-value">${new Date(service.last_check).toLocaleTimeString()}</div>
                                    <div class="metric-label">Last Check</div>
                                </div>
                            </div>
                            <div><span class="descrtip">${description}</span></div>
                            ${this.renderRestartButton(name)}
                        </div>
                    `;
                }).join('');

                
                // Add restart button event listeners
                grid.querySelectorAll('.btn-restart').forEach(btn => {
                    btn.addEventListener('click', (e) => {
                        const service = e.target.dataset.service;
                        this.restartService(service);
                    });
                });
            }
            
            renderRestartButton(serviceName) {
                if (['ec2', 'ecs', 'elasticbeanstalk'].includes(serviceName)) {
                    return `
                        <button class="btn btn-restart" data-service="${serviceName}" style="margin-top: 20px; padding: 10px 20px; font-size: 0.85em;">
                             Restart ${serviceName.toUpperCase()}
                        </button>
                    `;
                }
                return '';
            }
            
            async restartService(serviceName) {
                try {
                    const response = await fetch(`${this.apiBase}/restart/${serviceName}`, {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' }
                    });
                    
                    if (response.ok) {
                        alert(`Restart initiated for ${serviceName}`);
                    } else {
                        alert(`Failed to restart ${serviceName}`);
                    }
                } catch (error) {
                    console.error('Failed to restart service:', error);
                    alert(`Error restarting ${serviceName}`);
                }
            }
            
            async loadErrors() {
                try {
                    const severity = document.getElementById('severityFilter').value;
                    const service = document.getElementById('serviceFilter').value;
                    const limit = document.getElementById('limitFilter').value;
                    
                    const params = new URLSearchParams();
                    if (severity) params.append('severity', severity);
                    if (service) params.append('service', service);
                    if (limit) params.append('limit', limit);
                    
                    const response = await fetch(`${this.apiBase}/errors?${params}`);
                    const errors = await response.json();
                    
                    this.renderErrors(errors);
                } catch (error) {
                    console.error('Failed to load errors:', error);
                    document.getElementById('errorsContainer').innerHTML = '<div class="no-data">Failed to load errors</div>';
                }
            }
            
            renderErrors(errors) {
                const container = document.getElementById('errorsContainer');
                
                if (errors.length === 0) {
                    container.innerHTML = '<div class="no-data">No errors found</div>';
                    return;
                }
                
                container.innerHTML = errors.reverse().map(error => `
                    <div class="error-item ${error.severity}">
                        <div class="error-header">
                            <span class="error-service">${error.service_name}</span>
                            <span class="error-time">${new Date(error.timestamp).toLocaleString()}</span>
                        </div>
                        <div class="error-message">${error.error_message}</div>
                        <div class="error-details">
                            <span class="error-location">${error.file_name}:${error.line_number}</span>
                            <span>Severity: ${error.severity}</span>
                            ${error.auto_restart_attempted ? `
                                <span class="restart-badge ${error.restart_successful ? '' : 'restart-failed'}">
                                    Auto-restart ${error.restart_successful ? 'successful' : 'failed'}
                                </span>
                            ` : ''}
                        </div>
                    </div>
                `).join('');
            }
            
            initChart() {
                try {
                    const canvas = document.getElementById('errorChart');
                    if (!canvas) {
                        console.error('❌ Error chart canvas not found');
                        return;
                    }
                    
                    const ctx = canvas.getContext('2d');
                    if (!ctx) {
                        console.error('❌ Error getting chart context');
                        return;
                    }
                    
                    // Destroy existing chart if it exists
                    if (this.chart) {
                        console.log('🔄 Destroying existing chart...');
                        this.chart.destroy();
                        this.chart = null;
                    }

                    // Set explicit canvas dimensions before creating chart
                    canvas.width = canvas.offsetWidth;
                    canvas.height = 350;
                    canvas.style.width = '100%';
                    canvas.style.height = '350px';
                    canvas.style.maxHeight = '350px';
                    
                    this.chart = new Chart(ctx, {
                        type: 'line',
                        data: {
                            labels: [],
                            datasets: [{
                                label: 'Errors per Hour',
                                data: [],
                                borderColor: '#FA5252',
                                backgroundColor: 'rgba(250, 82, 82, 0.1)',
                                tension: 0.1,
                                borderWidth: 3,
                                pointBackgroundColor: '#FA5252',
                                pointBorderColor: '#FFFFFF',
                                pointBorderWidth: 2,
                                pointRadius: 6
                            }]
                        },
                        options: {
                            responsive: true,
                            maintainAspectRatio: false,
                            aspectRatio: false,
                            interaction: {
                                intersect: false
                            },
                            scales: {
                                y: {
                                    beginAtZero: true,
                                    grid: {
                                        color: 'rgba(0, 0, 0, 0.1)',
                                        drawBorder: false
                                    },
                                    ticks: {
                                        color: '#2A354F',
                                        font: {
                                            weight: '600'
                                        }
                                    }
                                },
                                x: {
                                    grid: {
                                        color: 'rgba(0, 0, 0, 0.1)',
                                        drawBorder: false
                                    },
                                    ticks: {
                                        color: '#2A354F',
                                        font: {
                                            weight: '600'
                                        }
                                    }
                                }
                            },
                            plugins: {
                                legend: {
                                    display: true,
                                    labels: {
                                        color: '#2A354F',
                                        font: {
                                            weight: '600'
                                        }
                                    }
                                }
                            },
                            onResize: function(chart, size) {
                                // Prevent chart from growing beyond container
                                if (size.height > 350) {
                                    chart.canvas.style.height = '350px';
                                    chart.height = 350;
                                }
                            }
                        }
                    });
                    
                    console.log('✅ Chart initialized successfully');
                } catch (error) {
                    console.error('❌ Error initializing chart:', error);
                    this.chart = null;
                }
            }
            
            async updateChart() {
                try {
                    if (!this.chart) {
                        console.warn('⚠️ Chart not initialized, skipping update');
                        return;
                    }
                    
                    const response = await fetch(`${this.apiBase}/errors?limit=500`);
                    const errors = await response.json();
                    
                    // Group errors by hour
                    const hourlyErrors = {};
                    const now = new Date();
                    
                    // Initialize last 24 hours with empty data
                    const labels = [];
                    const data = [];
                    
                    for (let i = 23; i >= 0; i--) {
                        const hour = new Date(now.getTime() - i * 60 * 60 * 1000);
                        const key = hour.getHours() + ':00';
                        labels.push(key);
                        hourlyErrors[key] = 0;
                        data.push(0); // Initialize with 0
                    }
                    
                    // Count errors for each hour
                    errors.forEach(error => {
                        const errorDate = new Date(error.timestamp);
                        const hourKey = errorDate.getHours() + ':00';
                        if (hourlyErrors.hasOwnProperty(hourKey)) {
                            hourlyErrors[hourKey]++;
                        }
                    });
                    
                    // Update data array with actual counts
                    labels.forEach((label, index) => {
                        data[index] = hourlyErrors[label] || 0;
                    });
                    
                    // Clear and update chart data
                    this.chart.data.labels = labels;
                    this.chart.data.datasets[0].data = data;
                    this.chart.update('none'); // Use 'none' mode for better performance
                    
                    console.log('✅ Chart updated successfully');
                } catch (error) {
                    console.error('❌ Failed to update chart:', error);
                }
            }
            
            startAutoRefresh() {
                // Stop any existing interval
                this.stopAutoRefresh();
                
                this.refreshInterval = setInterval(() => {
                    // Only refresh if not already refreshing
                    if (!this.isRefreshing) {
                        console.log('🔄 Auto-refreshing data...');
                        this.refreshData();
                    } else {
                        console.log('⚠️ Skipping auto-refresh - manual refresh in progress');
                    }
                }, 30000); // Refresh every 30 seconds
                
                console.log('✅ Auto-refresh started (30s interval)');
            }
            
            stopAutoRefresh() {
                if (this.refreshInterval) {
                    clearInterval(this.refreshInterval);
                    this.refreshInterval = null;
                    console.log('🛑 Auto-refresh stopped');
                }
            }
            
            // Cleanup method
            cleanup() {
                this.stopAutoRefresh();
                if (this.chart) {
                    this.chart.destroy();
                    this.chart = null;
                }
                console.log('🧹 Dashboard cleanup completed');
            }
            
            // Logs functionality
            toggleLogs() {
                const logsStats = document.getElementById('logsStats');
                const logsFilters = document.getElementById('logsFilters');
                const logsContainer = document.getElementById('logsContainer');
                const logsToggle = document.getElementById('logsToggle');
                
                const isVisible = logsStats.style.display !== 'none';
                
                if (isVisible) {
                    logsStats.style.display = 'none';
                    logsFilters.style.display = 'none';
                    logsContainer.style.display = 'none';
                    logsToggle.textContent = '📊 Show Logs';
                } else {
                    logsStats.style.display = 'flex';
                    logsFilters.style.display = 'flex';
                    logsContainer.style.display = 'block';
                    logsToggle.textContent = '📊 Hide Logs';
                    this.loadLogs();
                }
            }
            
            async loadLogs() {
                try {
                    const level = document.getElementById('logLevelFilter').value;
                    const service = document.getElementById('logServiceFilter').value;
                    const limit = document.getElementById('logLimitFilter').value;
                    
                    const params = new URLSearchParams();
                    if (level) params.append('level', level);
                    if (service) params.append('service', service);
                    if (limit) params.append('limit', limit);
                    
                    const response = await fetch(`${this.apiBase}/logs?${params}`);
                    if (!response.ok) {
                        if (response.status === 404) {
                            // Logs endpoint not implemented yet, show placeholder
                            document.getElementById('logsContainer').innerHTML = `
                                <div class="logs-empty">
                                    <h4>📋 Logs Feature</h4>
                                    <p>Logs endpoint not yet implemented on backend.</p>
                                    <p>Add the /api/logs endpoint to your backend to view aws_monitor.log</p>
                                    <div style="margin-top: 15px; padding: 10px; background: rgba(0,0,0,0.3); border-radius: 8px; font-family: monospace; font-size: 0.8em;">
                                        <strong>Backend endpoint needed:</strong><br>
                                        @app.route('/api/logs')<br>
                                        def get_logs():<br>
                                        &nbsp;&nbsp;&nbsp;&nbsp;# Read aws_monitor.log file<br>
                                        &nbsp;&nbsp;&nbsp;&nbsp;# Return structured log data
                                    </div>
                                </div>
                            `;
                            return;
                        }
                        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
                    }
                    
                    const logs = await response.json();
                    this.renderLogs(logs);
                    this.updateLogStats(logs);
                } catch (error) {
                    console.error('❌ Failed to load logs:', error);
                    document.getElementById('logsContainer').innerHTML = '<div class="logs-empty">Failed to load logs: ' + error.message + '</div>';
                }
            }
            
            renderLogs(logs) {
                const container = document.getElementById('logsContainer');
                
                if (!logs || logs.length === 0) {
                    container.innerHTML = '<div class="logs-empty">No logs found</div>';
                    return;
                }
                
                container.innerHTML = logs.reverse().map(log => {
                    const level = this.getLogLevel(log.message || log.error_message || '');
                    const service = log.service_name || this.extractServiceFromLog(log.message || log.error_message || '');
                    const timestamp = new Date(log.timestamp).toLocaleString();
                    const message = log.message || log.error_message || 'No message';
                    
                    return `
                        <div class="log-entry ${level.toLowerCase()}">
                            <div>
                                <span class="log-timestamp">${timestamp}</span>
                                <span class="log-level ${level.toLowerCase()}">${level}</span>
                                ${service ? `<span class="log-service">${service.toUpperCase()}</span>` : ''}
                            </div>
                            <div class="log-message">${this.escapeHtml(message)}</div>
                            ${log.file_name && log.line_number ? `
                                <div class="log-details">
                                    <span class="log-location">${log.file_name}:${log.line_number}</span>
                                    ${log.severity ? `<span class="log-severity">Severity: ${log.severity}</span>` : ''}
                                </div>
                            ` : ''}
                        </div>
                    `;
                }).join('');
            }
            
            getLogLevel(message) {
                const lowerMessage = message.toLowerCase();
                if (lowerMessage.includes('error') || lowerMessage.includes('failed') || lowerMessage.includes('exception')) {
                    return 'ERROR';
                } else if (lowerMessage.includes('warning') || lowerMessage.includes('warn')) {
                    return 'WARNING';
                } else if (lowerMessage.includes('success') || lowerMessage.includes('completed') || lowerMessage.includes('started')) {
                    return 'SUCCESS';
                } else {
                    return 'INFO';
                }
            }
            
            extractServiceFromLog(message) {
                const services = ['ec2', 'rds', 'lambda', 'ecs', 'elasticbeanstalk'];
                const lowerMessage = message.toLowerCase();
                
                for (const service of services) {
                    if (lowerMessage.includes(service)) {
                        return service.toUpperCase();
                    }
                }
                return null;
            }
            
            updateLogStats(logs) {
                const stats = {
                    total: logs.length,
                    error: 0,
                    warning: 0,
                    info: 0,
                    success: 0
                };
                
                logs.forEach(log => {
                    const message = log.message || log.error_message || '';
                    const level = this.getLogLevel(message);
                    stats[level.toLowerCase()]++;
                });
                
                document.getElementById('totalLogs').textContent = stats.total;
                document.getElementById('errorLogs').textContent = stats.error;
                document.getElementById('warningLogs').textContent = stats.warning;
                document.getElementById('infoLogs').textContent = stats.info;
            }
            
            escapeHtml(text) {
                const div = document.createElement('div');
                div.textContent = text;
                return div.innerHTML;
            }

            // Lotto Command Center Monitoring Functions
            async loadLottoMonitoring() {
                try {
                    await Promise.all([
                        this.loadWCLCStats(),
                        this.loadTicketScanStats(),
                        this.loadTriggerStats(),
                        this.loadQueueStats(),
                        this.loadLottoActivity()
                    ]);
                } catch (error) {
                    console.error('❌ Failed to load lotto monitoring data:', error);
                }
            }

            async loadWCLCStats() {
                try {
                    const response = await fetch(`${this.apiBase}/lotto/wclc-stats`);
                    if (!response.ok) {
                        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
                    }
                    
                    const data = await response.json();
                    if (data.status === 'success') {
                        this.updateWCLCStats(data.data);
                    }
                } catch (error) {
                    console.error('❌ Failed to load WCLC stats:', error);
                    this.setWCLCStatus('error', 'Error');
                }
            }

            updateWCLCStats(stats) {
                const successRate = stats.total_fetches > 0 ? 
                    ((stats.successful_fetches / stats.total_fetches) * 100).toFixed(1) : '0';
                const avgTime = stats.avg_response_time ? 
                    stats.avg_response_time.toFixed(0) : '0';
                
                document.getElementById('wclcSuccessRate').textContent = `${successRate}%`;
                document.getElementById('wclcAvgTime').textContent = avgTime;
                document.getElementById('wclcTotalFetches').textContent = stats.total_fetches || '0';
                document.getElementById('wclcLastFetch').textContent = stats.last_fetch_time ? 
                    new Date(stats.last_fetch_time).toLocaleTimeString() : 'Never';
                
                // Set status based on success rate
                if (successRate >= 95) {
                    this.setWCLCStatus('healthy', 'Healthy');
                } else if (successRate >= 80) {
                    this.setWCLCStatus('warning', 'Warning');
                } else {
                    this.setWCLCStatus('error', 'Error');
                }
            }

            setWCLCStatus(status, text) {
                const statusEl = document.getElementById('wclcStatus');
                statusEl.className = `lotto-stat-status ${status}`;
                statusEl.textContent = text;
            }

            async loadTicketScanStats() {
                try {
                    const response = await fetch(`${this.apiBase}/lotto/ticket-scan-stats`);
                    if (!response.ok) {
                        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
                    }
                    
                    const data = await response.json();
                    if (data.status === 'success') {
                        this.updateTicketScanStats(data.data);
                    }
                } catch (error) {
                    console.error('❌ Failed to load ticket scan stats:', error);
                    this.setTicketScanStatus('error', 'Error');
                }
            }

            updateTicketScanStats(stats) {
                // Use the success_rate directly from the API response
                const successRate = stats.success_rate || 0;
                
                document.getElementById('ticketScanSuccessRate').textContent = `${successRate}%`;
                document.getElementById('ticketScanTotalScans').textContent = stats.total_scans || '0';
                document.getElementById('ticketScanFailures').textContent = stats.failed_scans || '0';
                document.getElementById('ticketScanLastScan').textContent = stats.last_scan_time ? 
                    new Date(stats.last_scan_time).toLocaleTimeString() : 'Never';
                
                // Set status based on success rate
                if (successRate >= 95) {
                    this.setTicketScanStatus('healthy', 'Healthy');
                } else if (successRate >= 80) {
                    this.setTicketScanStatus('warning', 'Warning');
                } else {
                    this.setTicketScanStatus('error', 'Error');
                }
            }

            setTicketScanStatus(status, text) {
                const statusEl = document.getElementById('ticketScanStatus');
                statusEl.className = `lotto-stat-status ${status}`;
                statusEl.textContent = text;
            }

            async loadTriggerStats() {
                try {
                    const response = await fetch(`${this.apiBase}/lotto/trigger-stats`);
                    if (!response.ok) {
                        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
                    }
                    
                    const data = await response.json();
                    if (data.status === 'success') {
                        this.updateTriggerStats(data.data);
                    }
                } catch (error) {
                    console.error('❌ Failed to load trigger stats:', error);
                    this.setTriggerStatus('error', 'Error');
                }
            }

            updateTriggerStats(stats) {
                document.getElementById('triggerTotalEvents').textContent = stats.total_events || '0';
                document.getElementById('triggerRecentEvents').textContent = stats.recent_events_24h || '0';
                document.getElementById('triggerLastEvent').textContent = stats.last_event_time ? 
                    new Date(stats.last_event_time).toLocaleTimeString() : 'Never';
                document.getElementById('triggerStatusText').textContent = stats.trigger_active ? 'Active' : 'Inactive';
                
                // Set status based on trigger activity
                if (stats.trigger_active) {
                    this.setTriggerStatus('healthy', 'Active');
                } else {
                    this.setTriggerStatus('warning', 'Inactive');
                }
            }

            setTriggerStatus(status, text) {
                const statusEl = document.getElementById('triggerStatus');
                statusEl.className = `lotto-stat-status ${status}`;
                statusEl.textContent = text;
            }

            async loadQueueStats() {
                try {
                    const response = await fetch(`${this.apiBase}/lotto/queue-stats`);
                    if (!response.ok) {
                        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
                    }
                    
                    const data = await response.json();
                    if (data.status === 'success') {
                        this.updateQueueStats(data.data);
                    }
                } catch (error) {
                    console.error('❌ Failed to load queue stats:', error);
                    this.setQueueStatus('error', 'Error');
                }
            }

            updateQueueStats(stats) {
                document.getElementById('queuePending').textContent = stats.pending || '0';
                document.getElementById('queueProcessing').textContent = stats.processing || '0';
                document.getElementById('queueCompleted').textContent = stats.completed || '0';
                document.getElementById('queueErrors').textContent = stats.errors || '0';
                
                // Set status based on queue health
                const totalItems = (stats.pending || 0) + (stats.processing || 0) + (stats.completed || 0) + (stats.errors || 0);
                const errorRate = totalItems > 0 ? ((stats.errors || 0) / totalItems) * 100 : 0;
                
                if (errorRate <= 5) {
                    this.setQueueStatus('healthy', 'Healthy');
                } else if (errorRate <= 15) {
                    this.setQueueStatus('warning', 'Warning');
                } else {
                    this.setQueueStatus('error', 'Error');
                }
            }

            setQueueStatus(status, text) {
                const statusEl = document.getElementById('queueStatus');
                statusEl.className = `lotto-stat-status ${status}`;
                statusEl.textContent = text;
            }

            async loadLottoActivity() {
                try {
                    const response = await fetch(`${this.apiBase}/lotto/dashboard`);
                    if (!response.ok) {
                        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
                    }
                    
                    const data = await response.json();
                    if (data.status === 'success') {
                        this.renderLottoActivity(data.data.recent_activity || []);
                    }
                } catch (error) {
                    console.error('❌ Failed to load lotto activity:', error);
                    document.getElementById('lottoActivityContainer').innerHTML = 
                        '<div class="no-data">Failed to load activity</div>';
                }
            }

            renderLottoActivity(activities) {
                const container = document.getElementById('lottoActivityContainer');
                
                if (!activities || activities.length === 0) {
                    container.innerHTML = '<div class="no-data">No recent activity</div>';
                    return;
                }
                
                container.innerHTML = activities.slice(0, 10).map(activity => {
                    const timestamp = new Date(activity.timestamp || activity.created_at).toLocaleString();
                    const type = activity.event_type || activity.type || 'Unknown';
                    const message = activity.message || activity.description || 'No message';
                    const level = this.getActivityLevel(type, message);
                    
                    return `
                        <div class="lotto-activity-item ${level}">
                            <div class="lotto-activity-header">
                                <span class="lotto-activity-type">${type}</span>
                                <span class="lotto-activity-time">${timestamp}</span>
                            </div>
                            <div class="lotto-activity-message">${this.escapeHtml(message)}</div>
                        </div>
                    `;
                }).join('');
            }

            getActivityLevel(type, message) {
                const lowerType = type.toLowerCase();
                const lowerMessage = message.toLowerCase();
                
                if (lowerType.includes('error') || lowerMessage.includes('error') || 
                    lowerType.includes('failed') || lowerMessage.includes('failed')) {
                    return 'error';
                } else if (lowerType.includes('warning') || lowerMessage.includes('warning') ||
                           lowerType.includes('queue') || lowerType.includes('pending')) {
                    return 'warning';
                } else if (lowerType.includes('success') || lowerMessage.includes('success') ||
                           lowerType.includes('completed') || lowerMessage.includes('completed')) {
                    return 'success';
                } else {
                    return 'info';
                }
            }

            // Production Backend Monitoring Functions
            async loadBackendMonitoring() {
                try {
                    await Promise.all([
                        this.loadBackendErrors(),
                        this.loadBackendLogs()
                    ]);
                } catch (error) {
                    console.error('❌ Failed to load backend monitoring data:', error);
                }
            }

            async loadBackendErrors() {
                try {
                    const response = await fetch(`${this.apiBase}/production/backend-errors`);
                    if (!response.ok) {
                        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
                    }
                    
                    const data = await response.json();
                    if (data.status === 'success') {
                        this.updateBackendErrors(data.data);
                    }
                } catch (error) {
                    console.error('❌ Failed to load backend errors:', error);
                    this.setBackendErrorStatus('error', 'Error');
                }
            }

            updateBackendErrors(data) {
                const errors = data.errors || [];
                const totalErrors = errors.length;
                const criticalErrors = errors.filter(e => e.severity === 'critical').length;
                const recentErrors = errors.filter(e => {
                    const errorDate = new Date(e.timestamp);
                    const dayAgo = new Date(Date.now() - 24 * 60 * 60 * 1000);
                    return errorDate > dayAgo;
                }).length;
                
                const lastError = errors.length > 0 ? 
                    new Date(errors[0].timestamp).toLocaleTimeString() : 'None';
                
                document.getElementById('backendErrorCount').textContent = totalErrors;
                document.getElementById('backendCriticalErrors').textContent = criticalErrors;
                document.getElementById('backendRecentErrors').textContent = recentErrors;
                document.getElementById('backendLastError').textContent = lastError;
                
                // Set status based on error count
                if (totalErrors === 0) {
                    this.setBackendErrorStatus('healthy', 'No Errors');
                } else if (criticalErrors === 0 && recentErrors < 5) {
                    this.setBackendErrorStatus('warning', 'Minor Issues');
                } else {
                    this.setBackendErrorStatus('error', 'Issues Found');
                }
                
                // Render recent errors
                this.renderBackendErrors(errors.slice(0, 10));
            }

            setBackendErrorStatus(status, text) {
                const statusEl = document.getElementById('backendErrorStatus');
                statusEl.className = `lotto-stat-status ${status}`;
                statusEl.textContent = text;
            }

            renderBackendErrors(errors) {
                const container = document.getElementById('backendErrorContainer');
                
                if (!errors || errors.length === 0) {
                    container.innerHTML = '<div class="no-data">No backend errors found</div>';
                    return;
                }
                
                container.innerHTML = errors.map(error => {
                    const timestamp = new Date(error.timestamp).toLocaleString();
                    const severity = error.severity || 'unknown';
                    const message = error.message || error.error_message || 'No message';
                    const module = error.module || 'Unknown';
                    
                    return `
                        <div class="lotto-activity-item ${severity}">
                            <div class="lotto-activity-header">
                                <span class="lotto-activity-type">${module}</span>
                                <span class="lotto-activity-time">${timestamp}</span>
                            </div>
                            <div class="lotto-activity-message">${this.escapeHtml(message)}</div>
                        </div>
                    `;
                }).join('');
            }

            async loadBackendLogs() {
                try {
                    const response = await fetch(`${this.apiBase}/production/backend-logs`);
                    if (!response.ok) {
                        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
                    }
                    
                    const data = await response.json();
                    if (data.status === 'success') {
                        this.updateBackendLogs(data.data);
                    }
                } catch (error) {
                    console.error('❌ Failed to load backend logs:', error);
                    this.setBackendLogStatus('error', 'Error');
                }
            }

            updateBackendLogs(data) {
                const logs = data.logs || [];
                const totalLogs = logs.length;
                const errorLogs = logs.filter(l => l.level && l.level.toLowerCase().includes('error')).length;
                const warningLogs = logs.filter(l => l.level && l.level.toLowerCase().includes('warning')).length;
                
                const lastLog = logs.length > 0 ? 
                    new Date(logs[0].timestamp).toLocaleTimeString() : 'None';
                
                document.getElementById('backendTotalLogs').textContent = totalLogs;
                document.getElementById('backendErrorLogs').textContent = errorLogs;
                document.getElementById('backendWarningLogs').textContent = warningLogs;
                document.getElementById('backendLastLog').textContent = lastLog;
                
                // Set status based on log health
                if (errorLogs === 0 && warningLogs < 10) {
                    this.setBackendLogStatus('healthy', 'Healthy');
                } else if (errorLogs < 5 && warningLogs < 20) {
                    this.setBackendLogStatus('warning', 'Minor Issues');
                } else {
                    this.setBackendLogStatus('error', 'Issues Found');
                }
            }

            setBackendLogStatus(status, text) {
                const statusEl = document.getElementById('backendLogStatus');
                statusEl.className = `lotto-stat-status ${status}`;
                statusEl.textContent = text;
            }

    async updateWatcherStatus() {
            try {
                const response = await fetch('http://localhost:7004/api/watcher-status');
                const data = await response.json();
            
                const statusIndicator = document.getElementById('monitorStatus');
                if (statusIndicator) {
                    statusIndicator.className = 'status-indicator status-active';
                    statusIndicator.innerHTML = '<div class="pulse"></div><span>Active</span>';
                }
            } catch (error) {
                const statusIndicator = document.getElementById('monitorStatus');
                if (statusIndicator) {
                    statusIndicator.className = 'status-indicator status-stopped';
                    statusIndicator.innerHTML = '<div class="pulse"></div><span>Stopped</span>';
                }
            }
        }

        /**
         * Load and display restart activity
         */
    async loadRestartActivity() {
            try {
                const response = await fetch('http://localhost:7004/api/restart-activity');
                const activities = await response.json();
            
                const panel = document.getElementById('restartAlertsPanel');
                const container = document.getElementById('restartAlertsContainer');
            
                if (activities.length === 0) {
                    panel.style.display = 'none';
                    return;
                }
            
                panel.style.display = 'block';
            
                container.innerHTML = activities.map(activity => {
                    const timeAgo = this.getTimeAgo(activity.timestamp);
                    const statusIcon = {
                        'restarting': '🔄',
                        'success': '✅',
                        'failed': '❌'
                    }[activity.status] || '⚠️';
                
                    return `
                        <div class="restart-alert ${activity.status}">
                            <div class="restart-alert-header">
                                <div class="restart-alert-service">${statusIcon} ${activity.service}</div>
                                <div class="restart-alert-time">${timeAgo}</div>
                            </div>
                            <div class="restart-alert-message">${activity.message}</div>
                            ${activity.attempts > 0 ? `<div class="restart-alert-attempts">Attempt ${activity.attempts}</div>` : ''}
                        </div>
                    `;
                }).join('');
            
            } catch (error) {
                console.error('Failed to load restart activity:', error);
            }
        }

        /**
         * Get relative time (e.g., "2 minutes ago")
         */
    getTimeAgo(timestamp) {
            const now = new Date();
            const then = new Date(timestamp);
            const seconds = Math.floor((now - then) / 1000);
        
            if (seconds < 60) return 'Just now';
            if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`;
            if (seconds < 86400) return `${Math.floor(seconds / 3600)} hours ago`;
            return `${Math.floor(seconds / 86400)} days ago`;
        }

        }
        
        // Initialize dashboard when page loads
        document.addEventListener('DOMContentLoaded', () => {
            window.dashboard = new AWSMonitorDashboard();
        });
        
        // Cleanup when page unloads
        window.addEventListener('beforeunload', () => {
            if (window.dashboard) {
                window.dashboard.cleanup();
            }
        });
    /**
     * Update Port Watcher Status Indicator
     */

