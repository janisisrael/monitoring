#!/usr/bin/env python3
"""
Simple Local Service Monitor for Lotto Command Center
Monitors the main services: API Gateway, Phase 1 Backend, Frontend
"""

import socket
import requests
import time
import json
from datetime import datetime
from flask import Flask, jsonify, render_template_string
from flask_cors import CORS
import threading

app = Flask(__name__)
CORS(app)

# Service configuration
SERVICES = {
    'api_gateway': {
        'name': 'API Gateway',
        'port': 5001,
        'health_endpoint': '/p1/health',
        'description': 'Main API Gateway - Routes requests to backend services'
    },
    'phase1_backend': {
        'name': 'Phase 1 Backend',
        'port': 6001,
        'health_endpoint': '/health',
        'description': 'Phase 1 Backend - Core lottery services'
    },
    'frontend': {
        'name': 'Frontend (Vue.js)',
        'port': 8080,
        'health_endpoint': '/',
        'description': 'Frontend Application - Vue.js dashboard'
    }
}

# Monitoring data
monitoring_data = {
    'services': {},
    'last_update': None,
    'uptime': time.time()
}

def check_port(host, port, timeout=3):
    """Check if a port is open"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        result = sock.connect_ex((host, port))
        sock.close()
        return result == 0
    except Exception:
        return False

def check_http_endpoint(url, timeout=5):
    """Check HTTP endpoint"""
    try:
        response = requests.get(url, timeout=timeout)
        return {
            'status': 'up' if response.status_code == 200 else 'down',
            'status_code': response.status_code,
            'response_time': response.elapsed.total_seconds()
        }
    except Exception as e:
        return {
            'status': 'down',
            'error': str(e),
            'response_time': None
        }

def monitor_services():
    """Monitor all services"""
    global monitoring_data
    
    while True:
        services_status = {}
        
        for service_id, config in SERVICES.items():
            # Check port connectivity
            port_open = check_port('localhost', config['port'])
            
            # Check HTTP endpoint if port is open
            http_status = None
            if port_open:
                url = f"http://localhost:{config['port']}{config['health_endpoint']}"
                http_status = check_http_endpoint(url)
            
            services_status[service_id] = {
                'name': config['name'],
                'port': config['port'],
                'description': config['description'],
                'port_status': 'open' if port_open else 'closed',
                'http_status': http_status,
                'overall_status': 'up' if port_open and (http_status is None or http_status['status'] == 'up') else 'down',
                'last_check': datetime.now().isoformat()
            }
        
        monitoring_data['services'] = services_status
        monitoring_data['last_update'] = datetime.now().isoformat()
        
        # Wait 30 seconds before next check
        time.sleep(30)

# Start monitoring in background thread
monitor_thread = threading.Thread(target=monitor_services, daemon=True)
monitor_thread.start()

@app.route('/')
def dashboard():
    """Main monitoring dashboard"""
    return render_template_string('''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Lotto Command Center - Service Monitor</title>
    <style>
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            margin: 0;
            padding: 20px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
        }
        .container {
            max-width: 1200px;
            margin: 0 auto;
        }
        .header {
            text-align: center;
            color: white;
            margin-bottom: 30px;
        }
        .header h1 {
            font-size: 2.5em;
            margin: 0;
            text-shadow: 2px 2px 4px rgba(0,0,0,0.3);
        }
        .header p {
            font-size: 1.2em;
            margin: 10px 0;
            opacity: 0.9;
        }
        .services-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(350px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }
        .service-card {
            background: white;
            border-radius: 15px;
            padding: 25px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
            transition: transform 0.3s ease;
        }
        .service-card:hover {
            transform: translateY(-5px);
        }
        .service-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 15px;
        }
        .service-name {
            font-size: 1.4em;
            font-weight: bold;
            color: #333;
        }
        .status-badge {
            padding: 8px 16px;
            border-radius: 20px;
            font-weight: bold;
            font-size: 0.9em;
        }
        .status-up {
            background: #4CAF50;
            color: white;
        }
        .status-down {
            background: #f44336;
            color: white;
        }
        .service-details {
            color: #666;
            line-height: 1.6;
        }
        .service-details p {
            margin: 8px 0;
        }
        .port-info {
            background: #f8f9fa;
            padding: 10px;
            border-radius: 8px;
            margin: 10px 0;
        }
        .http-info {
            background: #e8f5e8;
            padding: 10px;
            border-radius: 8px;
            margin: 10px 0;
        }
        .error-info {
            background: #ffe8e8;
            padding: 10px;
            border-radius: 8px;
            margin: 10px 0;
            color: #d32f2f;
        }
        .stats-bar {
            background: white;
            border-radius: 15px;
            padding: 20px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
            margin-bottom: 20px;
        }
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
        }
        .stat-item {
            text-align: center;
        }
        .stat-value {
            font-size: 2em;
            font-weight: bold;
            color: #667eea;
        }
        .stat-label {
            color: #666;
            margin-top: 5px;
        }
        .refresh-info {
            text-align: center;
            color: white;
            margin-top: 20px;
            opacity: 0.8;
        }
        .auto-refresh {
            color: #4CAF50;
            font-weight: bold;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🎯 Lotto Command Center</h1>
            <p>Service Monitoring Dashboard</p>
        </div>
        
        <div class="stats-bar">
            <div class="stats-grid">
                <div class="stat-item">
                    <div class="stat-value" id="uptime">--</div>
                    <div class="stat-label">System Uptime</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value" id="services-up">--</div>
                    <div class="stat-label">Services Up</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value" id="last-check">--</div>
                    <div class="stat-label">Last Check</div>
                </div>
            </div>
        </div>
        
        <div class="services-grid" id="services-grid">
            <div class="service-card">
                <div class="service-header">
                    <div class="service-name">Loading...</div>
                    <div class="status-badge status-down">Checking...</div>
                </div>
                <div class="service-details">
                    <p>Initializing monitoring...</p>
                </div>
            </div>
        </div>
        
        <div class="refresh-info">
            <p>🔄 <span class="auto-refresh">Auto-refresh</span> every 30 seconds</p>
        </div>
    </div>

    <script>
        function updateDashboard() {
            fetch('/api/status')
                .then(response => response.json())
                .then(data => {
                    updateStats(data);
                    updateServices(data.services);
                })
                .catch(error => {
                    console.error('Error fetching status:', error);
                });
        }
        
        function updateStats(data) {
            const uptime = Math.floor((Date.now() - new Date(data.uptime * 1000)) / 1000);
            document.getElementById('uptime').textContent = formatUptime(uptime);
            
            const servicesUp = Object.values(data.services).filter(s => s.overall_status === 'up').length;
            document.getElementById('services-up').textContent = servicesUp + '/' + Object.keys(data.services).length;
            
            const lastCheck = new Date(data.last_update).toLocaleTimeString();
            document.getElementById('last-check').textContent = lastCheck;
        }
        
        function updateServices(services) {
            const grid = document.getElementById('services-grid');
            grid.innerHTML = '';
            
            Object.entries(services).forEach(([id, service]) => {
                const card = createServiceCard(service);
                grid.appendChild(card);
            });
        }
        
        function createServiceCard(service) {
            const card = document.createElement('div');
            card.className = 'service-card';
            
            const statusClass = service.overall_status === 'up' ? 'status-up' : 'status-down';
            const statusText = service.overall_status === 'up' ? 'UP' : 'DOWN';
            
            let httpInfo = '';
            if (service.http_status) {
                if (service.http_status.status === 'up') {
                    httpInfo = `
                        <div class="http-info">
                            <strong>HTTP Status:</strong> ${service.http_status.status_code}<br>
                            <strong>Response Time:</strong> ${(service.http_status.response_time * 1000).toFixed(0)}ms
                        </div>
                    `;
                } else {
                    httpInfo = `
                        <div class="error-info">
                            <strong>HTTP Error:</strong> ${service.http_status.error || 'Connection failed'}
                        </div>
                    `;
                }
            }
            
            card.innerHTML = `
                <div class="service-header">
                    <div class="service-name">${service.name}</div>
                    <div class="status-badge ${statusClass}">${statusText}</div>
                </div>
                <div class="service-details">
                    <p><strong>Description:</strong> ${service.description}</p>
                    <div class="port-info">
                        <strong>Port:</strong> ${service.port}<br>
                        <strong>Port Status:</strong> ${service.port_status}
                    </div>
                    ${httpInfo}
                    <p><strong>Last Check:</strong> ${new Date(service.last_check).toLocaleTimeString()}</p>
                </div>
            `;
            
            return card;
        }
        
        function formatUptime(seconds) {
            const hours = Math.floor(seconds / 3600);
            const minutes = Math.floor((seconds % 3600) / 60);
            const secs = seconds % 60;
            return `${hours}h ${minutes}m ${secs}s`;
        }
        
        // Initial load
        updateDashboard();
        
        // Auto-refresh every 30 seconds
        setInterval(updateDashboard, 30000);
    </script>
</body>
</html>
    ''')

@app.route('/api/status')
def api_status():
    """API endpoint for service status"""
    return jsonify(monitoring_data)

@app.route('/api/services')
def api_services():
    """API endpoint for individual services"""
    return jsonify(monitoring_data['services'])

if __name__ == '__main__':
    print("🚀 Starting Lotto Command Center Service Monitor...")
    print("📊 Dashboard: http://localhost:5035")
    print("🔌 API: http://localhost:5035/api/status")
    print("📋 Monitoring Services:")
    for service_id, config in SERVICES.items():
        print(f"   • {config['name']} (Port {config['port']})")
    print("\nPress Ctrl+C to stop monitoring")
    
    app.run(host='0.0.0.0', port=5035, debug=False)


