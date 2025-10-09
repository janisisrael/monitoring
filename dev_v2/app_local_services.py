#!/usr/bin/env python3
"""
Local Services Monitoring Dashboard Backend
Monitors local development services using services_config.json
"""

import json
import logging
import socket
import time
import requests
import pymysql
import redis
import subprocess
from datetime import datetime
from flask import Flask, jsonify, render_template, request, send_from_directory
from flask_cors import CORS
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('local_services_monitor.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)

# Load configuration
CONFIG_FILE = Path(__file__).parent / 'services_config.json'

def load_config():
    """Load services configuration from JSON file"""
    try:
        with open(CONFIG_FILE, 'r') as f:
            config = json.load(f)
            logger.info(f"Loaded config with {len(config.get('services', []))} services")
            return config
    except Exception as e:
        logger.error(f"Failed to load config: {e}")
        return {"services": [], "monitoring_interval": 40}

config = load_config()

# Load restart configuration
RESTART_CONFIG_FILE = Path(__file__).parent / 'restart_config.json'

def load_restart_config():
    """Load restart configuration from JSON file"""
    try:
        with open(RESTART_CONFIG_FILE, 'r') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Failed to load restart config: {e}")
        return {"auto_restart_enabled": False, "max_restart_attempts": 3, "restart_commands": {}, "restart_attempts": {}}

def save_restart_config(config_data):
    """Save restart configuration to JSON file"""
    try:
        with open(RESTART_CONFIG_FILE, 'w') as f:
            json.dump(config_data, f, indent=2)
        return True
    except Exception as e:
        logger.error(f"Failed to save restart config: {e}")
        return False

restart_config = load_restart_config()

def restart_service(service_name):
    """Restart a service by killing and starting it"""
    global restart_config
    
    if service_name not in restart_config.get('restart_commands', {}):
        logger.warning(f"No restart command configured for {service_name}")
        return False
    
    # Check restart attempts
    attempts = restart_config.get('restart_attempts', {})
    max_attempts = restart_config.get('max_restart_attempts', 3)
    current_attempts = attempts.get(service_name, 0)
    
    if current_attempts >= max_attempts:
        logger.error(f"Max restart attempts ({max_attempts}) reached for {service_name}")
        return False
    
    service_config = restart_config['restart_commands'][service_name]
    
    try:
        logger.info(f"🔄 Attempting to restart {service_name} (attempt {current_attempts + 1}/{max_attempts})")
        
        # Kill existing process
        kill_cmd = service_config['kill_command']
        logger.info(f"  Killing process: {kill_cmd}")
        subprocess.run(kill_cmd, shell=True, timeout=10)
        time.sleep(2)
        
        # Start new process
        start_cmd = service_config['start_command']
        logger.info(f"  Starting service: {start_cmd}")
        subprocess.run(start_cmd, shell=True, timeout=10)
        
        # Update restart attempts
        restart_config['restart_attempts'][service_name] = current_attempts + 1
        save_restart_config(restart_config)
        
        logger.info(f"✅ {service_name} restart command executed")
        return True
        
    except Exception as e:
        logger.error(f"❌ Failed to restart {service_name}: {e}")
        return False

def reset_restart_attempts(service_name):
    """Reset restart attempts counter for a service"""
    global restart_config
    if service_name in restart_config.get('restart_attempts', {}):
        restart_config['restart_attempts'][service_name] = 0
        save_restart_config(restart_config)

services_status = {}

def check_port(host, port):
    """Check if a port is open"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(2)
        result = sock.connect_ex((host, port))
        sock.close()
        return result == 0
    except Exception as e:
        logger.error(f"Error checking port {port}: {e}")
        return False

def check_http_endpoint(host, port, endpoint):
    """Check if HTTP endpoint is accessible"""
    try:
        url = f"http://{host}:{port}{endpoint}"
        response = requests.get(url, timeout=3)
        return response.status_code == 200
    except Exception as e:
        logger.debug(f"HTTP check failed for {host}:{port}{endpoint}: {e}")
        return False

def check_mysql(host, port):
    """Check MySQL connection"""
    try:
        conn = pymysql.connect(
            host=host,
            port=port,
            user='root',
            password='admin123',
            connect_timeout=2
        )
        conn.close()
        return True
    except Exception as e:
        logger.debug(f"MySQL check failed: {e}")
        return False

def check_redis(host, port):
    """Check Redis connection"""
    try:
        r = redis.Redis(host=host, port=port, socket_connect_timeout=2)
        r.ping()
        return True
    except Exception as e:
        logger.debug(f"Redis check failed: {e}")
        return False

def check_service(service):
    """Check service health based on type"""
    name = service['name']
    host = service['host']
    port = service['port']
    service_type = service['type']
    health_endpoint = service.get('health_endpoint')
    
    start_time = time.time()
    
    # First check if port is open
    port_open = check_port(host, port)
    response_time = round((time.time() - start_time) * 1000, 2)  # ms
    
    if not port_open:
        return {
            'name': name,
            'port': port,
            'status': 'critical',
            'health': 'unhealthy',
            'message': f'Port {port} is not accessible',
            'response_time': response_time,
            'last_check': datetime.utcnow().isoformat() + 'Z',
            'type': service_type
        }
    
    # Additional checks based on service type
    if service_type == 'database':
        db_healthy = check_mysql(host, port)
        return {
            'name': name,
            'port': port,
            'status': 'healthy' if db_healthy else 'critical',
            'health': 'healthy' if db_healthy else 'unhealthy',
            'message': 'Database connection successful' if db_healthy else 'Database connection failed',
            'response_time': response_time,
            'last_check': datetime.utcnow().isoformat() + 'Z',
            'type': service_type
        }
    
    elif service_type == 'cache':
        cache_healthy = check_redis(host, port)
        return {
            'name': name,
            'port': port,
            'status': 'healthy' if cache_healthy else 'critical',
            'health': 'healthy' if cache_healthy else 'unhealthy',
            'message': 'Redis connection successful' if cache_healthy else 'Redis connection failed',
            'response_time': response_time,
            'last_check': datetime.utcnow().isoformat() + 'Z',
            'type': service_type
        }
    
    elif service_type in ['web', 'api']:
        http_healthy = False
        if health_endpoint:
            http_healthy = check_http_endpoint(host, port, health_endpoint)
        
        is_healthy = port_open and (http_healthy or not health_endpoint)
        return {
            'name': name,
            'port': port,
            'status': 'healthy' if is_healthy else 'warning',
            'health': 'healthy' if is_healthy else 'degraded',
            'message': f'Service responding on port {port}' if port_open else f'Port {port} not accessible',
            'response_time': response_time,
            'last_check': datetime.utcnow().isoformat() + 'Z',
            'type': service_type
        }
    
    return {
        'name': name,
        'port': port,
        'status': 'healthy' if port_open else 'critical',
        'health': 'healthy' if port_open else 'unhealthy',
        'message': f'Port {port} is {"accessible" if port_open else "not accessible"}',
        'response_time': response_time,
        'last_check': datetime.utcnow().isoformat() + 'Z',
        'type': service_type
    }

def monitor_services():
    """Monitor all services periodically"""
    global services_status
    
    logger.info("Starting monitoring loop...")
    
    while True:
        try:
            status_update = {}
            all_services = config.get('services', [])
            
            for service in all_services:
                service_name = service['name']
                status = check_service(service)
                status_update[service_name] = status
                
                # Log status
                log_level = logging.INFO if status['status'] == 'healthy' else logging.WARNING
                logger.log(log_level, f"{service_name} ({status['port']}): {status['status']} - {status['message']}")
                
                # Auto-restart if enabled and service is critical
                if restart_config.get('auto_restart_enabled', False):
                    if status['status'] == 'critical':
                        logger.warning(f"⚠️ {service_name} is DOWN - attempting auto-restart")
                        restart_success = restart_service(service_name)
                        if restart_success:
                            # Wait a bit and re-check
                            time.sleep(5)
                            new_status = check_service(service)
                            if new_status['status'] != 'critical':
                                logger.info(f"✅ {service_name} successfully restarted and is now {new_status['status']}")
                                reset_restart_attempts(service_name)
                                status_update[service_name] = new_status
                            else:
                                logger.error(f"❌ {service_name} restart failed - service still down")
                    elif status['status'] == 'healthy':
                        # Reset attempts counter when service is healthy
                        reset_restart_attempts(service_name)
            
            services_status = status_update
            
            # Sleep for configured interval
            interval = config.get('monitoring_interval', 40)
            time.sleep(interval)
            
        except Exception as e:
            logger.error(f"Error in monitoring loop: {e}")
            time.sleep(10)


@app.route('/static/<path:path>')
def send_static(path):
    """Serve static files"""
    return send_from_directory('static', path)

@app.route('/')
def dashboard():
    """Render the monitoring dashboard"""
    return render_template('dashboard.html')

@app.route('/api/services')
def get_services():
    """API endpoint to get all services status"""
    return jsonify({
        'timestamp': datetime.utcnow().isoformat() + 'Z',
        'services': services_status,
        'config': config
    })

@app.route('/api/health')
def health_check():
    """Health check endpoint - fetch from Port Watcher and transform for dashboard"""
    try:
        import requests
        response = requests.get('http://localhost:7004/api/ports', timeout=2)
        data = response.json()
        
        # Transform Port Watcher format to Dashboard format
        services = {}
        for name, service_info in data.get('services', {}).items():
            # Map status: UP -> healthy, DOWN -> critical, WARNING -> warning
            status_map = {'UP': 'healthy', 'DOWN': 'critical', 'WARNING': 'warning'}
            status = status_map.get(service_info.get('status', 'DOWN'), 'critical')
            
            services[name] = {
                'status': status,
                'port': service_info.get('port', 0),
                'response_time': service_info.get('response_time', 0) / 1000.0 if service_info.get('response_time') else 0,  # Convert ms to seconds
                'error_count': 0,  # Port Watcher doesn't track error count
                'last_check': service_info.get('timestamp', datetime.utcnow().isoformat() + 'Z')
            }
        
        return jsonify({
            'status': 'healthy',
            'services': services,
            'timestamp': datetime.utcnow().isoformat() + 'Z'
        })
    except Exception as e:
        logger.error(f"Failed to fetch from Port Watcher: {str(e)}")
        return jsonify({
            'status': 'healthy',
            'services': {},
            'timestamp': datetime.utcnow().isoformat() + 'Z'
        })

@app.route('/api/config')
def get_config():
    """API endpoint to get configuration"""
    return jsonify(config)


# Additional API endpoints for dashboard compatibility
@app.route('/api/errors')
def get_errors():
    """Return error and warning logs from all sources - returns array"""
    try:
        # Get query parameters
        limit = int(request.args.get('limit', 100))
        service_filter = request.args.get('service', '')
        severity_filter = request.args.get('severity', '')
        
        error_objects = []
        error_id = 0
        
        # Define log directories
        log_base = Path('../../monitoring_logs/phase1')
        log_sources = {
            'tickets_draws': log_base / 'tickets_draws' / 'tickets_draws.log',
            'email': log_base / 'email' / 'email.log',
            'subscription': log_base / 'subscription' / 'subscription.log',
            'backend': log_base / 'backend' / 'backend.log',
            'servers': log_base / 'servers' / 'servers.log',
            'monitor': Path('local_services_monitor.log')
        }
        
        # Read logs from all sources, but only errors and warnings
        for source_name, log_path in log_sources.items():
            if not log_path.exists():
                continue
            
            # Apply service filter
            if service_filter and source_name != service_filter:
                continue
            
            try:
                with open(log_path, 'r') as f:
                    lines = f.readlines()
                    
                for line in lines:
                    line = line.strip()
                    if not line:
                        continue
                    
                    # Parse JSON log if possible
                    try:
                        import json as json_module
                        log_data = json_module.loads(line)
                        
                        # Extract severity from JSON
                        severity = log_data.get('level', 'INFO').lower()
                        if severity not in ['error', 'warning', 'critical']:
                            continue
                        
                        # Apply severity filter
                        if severity_filter and severity != severity_filter.lower():
                            continue
                        
                        error_objects.append({
                            'id': error_id,
                            'timestamp': log_data.get('timestamp', datetime.utcnow().isoformat() + 'Z'),
                            'service_name': source_name,
                            'error_type': log_data.get('module', 'Unknown'),
                            'error_message': log_data.get('message', line[:200]),
                            'severity': severity,
                            'file_name': log_data.get('module', 'N/A'),
                            'line_number': log_data.get('line', 0),
                            'stack_trace': log_data.get('traceback', ''),
                            'context': log_data.get('context', {}),
                            'auto_restart_attempted': False,
                            'restart_successful': False
                        })
                        error_id += 1
                        
                    except json_module.JSONDecodeError:
                        # Not JSON, parse as plain text
                        severity = 'info'
                        if 'ERROR' in line or 'error' in line.lower():
                            severity = 'error'
                        elif 'WARNING' in line or 'warning' in line.lower():
                            severity = 'warning'
                        elif 'CRITICAL' in line or 'critical' in line.lower():
                            severity = 'critical'
                        else:
                            continue  # Skip non-error logs
                        
                        # Apply severity filter
                        if severity_filter and severity != severity_filter.lower():
                            continue
                        
                        # Extract timestamp if present
                        timestamp_str = datetime.utcnow().isoformat() + 'Z'
                        parts = line.split(' - ')
                        if len(parts) > 0 and parts[0].startswith('20'):
                            timestamp_str = parts[0]
                        
                        error_objects.append({
                            'id': error_id,
                            'timestamp': timestamp_str,
                            'service_name': source_name,
                            'error_type': 'Error',
                            'error_message': line[:200],
                            'severity': severity,
                            'file_name': source_name,
                            'line_number': 0,
                            'stack_trace': line,
                            'context': {},
                            'auto_restart_attempted': False,
                            'restart_successful': False
                        })
                        error_id += 1
                        
            except Exception as e:
                logger.error(f"Error reading {log_path}: {e}")
                continue
        
        # Sort by timestamp (newest first) and limit
        error_objects = sorted(error_objects, key=lambda x: x['timestamp'], reverse=True)[:limit]
        
        return jsonify(error_objects)
    except Exception as e:
        logger.error(f"Error in get_errors: {e}")
        return jsonify([])

@app.route('/api/lotto/wclc-stats')
def get_wclc_stats():
    """Mock WCLC stats endpoint"""
    return jsonify({
        'total_fetches': 0,
        'successful_fetches': 0,
        'failed_fetches': 0,
        'last_fetch_time': None,
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    })

@app.route('/api/lotto/ticket-scan-stats')
def get_ticket_scan_stats():
    """Mock ticket scan stats endpoint"""
    return jsonify({
        'total_scans': 0,
        'successful_scans': 0,
        'failed_scans': 0,
        'last_scan_time': None,
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    })

@app.route('/api/lotto/trigger-stats')
def get_trigger_stats():
    """Mock trigger stats endpoint"""
    return jsonify({
        'total_triggers': 0,
        'successful_triggers': 0,
        'failed_triggers': 0,
        'last_trigger_time': None,
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    })


@app.route('/api/lotto/queue-stats')
def get_queue_stats():
    """Mock queue stats endpoint"""
    return jsonify({
        'pending': 0,
        'processing': 0,
        'completed': 0,
        'errors': 0,
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    })

@app.route('/api/lotto/dashboard')
def get_lotto_dashboard():
    """Mock lotto dashboard endpoint"""
    return jsonify({
        'recent_activity': [],
        'stats': {
            'active_tickets': 0,
            'pending_checks': 0,
            'winners_found': 0
        },
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    })

@app.route('/api/production/backend-errors')
def get_backend_errors():
    """Mock backend errors endpoint"""
    return jsonify({
        'errors': [],
        'total': 0,
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    })

@app.route('/api/production/backend-logs')
def get_backend_logs():
    """Mock backend logs endpoint"""
    return jsonify({
        'logs': [],
        'total': 0,
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    })

@app.route('/api/logs')
def get_logs():
    """Return monitoring logs from all sources - returns array"""
    try:
        # Get query parameters
        limit = int(request.args.get('limit', 100))
        service_filter = request.args.get('service', '')
        level_filter = request.args.get('level', '')
        
        log_objects = []
        log_id = 0
        
        # Define log directories based on our monitoring structure
        log_base = Path('../../monitoring_logs/phase1')
        log_sources = {
            'tickets_draws': log_base / 'tickets_draws' / 'tickets_draws.log',
            'email': log_base / 'email' / 'email.log',
            'subscription': log_base / 'subscription' / 'subscription.log',
            'backend': log_base / 'backend' / 'backend.log',
            'servers': log_base / 'servers' / 'servers.log',
            'monitor': Path('local_services_monitor.log')
        }
        
        # Read logs from all sources
        for source_name, log_path in log_sources.items():
            if not log_path.exists():
                continue
            
            # Apply service filter
            if service_filter and source_name != service_filter:
                continue
            
            try:
                with open(log_path, 'r') as f:
                    lines = f.readlines()[-limit:]
                    
                for line in lines:
                    line = line.strip()
                    if not line:
                        continue
                    
                    # Determine log level
                    level = 'INFO'
                    if 'ERROR' in line or 'error' in line:
                        level = 'ERROR'
                    elif 'WARNING' in line or 'warning' in line or 'WARN' in line:
                        level = 'WARNING'
                    elif 'SUCCESS' in line or 'success' in line:
                        level = 'SUCCESS'
                    
                    # Apply level filter
                    if level_filter and level != level_filter:
                        continue
                    
                    # Try to extract timestamp from log line
                    timestamp_str = datetime.utcnow().isoformat() + 'Z'
                    if line.startswith('20'):  # Log lines typically start with year
                        parts = line.split(' - ')
                        if len(parts) > 0:
                            timestamp_str = parts[0]
                    
                    log_objects.append({
                        'id': log_id,
                        'timestamp': timestamp_str,
                        'message': line,
                        'level': level,
                        'service': source_name
                    })
                    log_id += 1
            except Exception as e:
                logger.error(f"Error reading {log_path}: {e}")
                continue
        
        # Sort by timestamp (newest first) and limit
        log_objects = sorted(log_objects, key=lambda x: x['timestamp'], reverse=True)[:limit]
        
        return jsonify(log_objects)
    except Exception as e:
        logger.error(f"Error in get_logs: {e}")
        return jsonify([])

@app.route('/api/start', methods=['POST'])
def start_monitoring():
    """Mock start monitoring endpoint"""
    return jsonify({
        'status': 'running',
        'message': 'Monitoring is always running',
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    })

@app.route('/api/stop', methods=['POST'])
def stop_monitoring():
    """Mock stop monitoring endpoint"""
    return jsonify({
        'status': 'running',
        'message': 'Cannot stop monitoring in this mode',
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    })

@app.route('/api/restart/<service_name>', methods=['POST'])
def restart_service(service_name):
    """Mock restart service endpoint"""
    return jsonify({
        'status': 'info',
        'message': f'Auto-restart not available for {service_name} in local mode',
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    })


@app.route('/api/restart-config', methods=['GET'])
def get_restart_config():
    """Get restart configuration"""
    return jsonify(restart_config)

@app.route('/api/restart-config', methods=['POST'])
def update_restart_config():
    """Update restart configuration"""
    global restart_config
    try:
        data = request.get_json()
        
        # Update configuration
        if 'auto_restart_enabled' in data:
            restart_config['auto_restart_enabled'] = bool(data['auto_restart_enabled'])
        
        if 'max_restart_attempts' in data:
            restart_config['max_restart_attempts'] = int(data['max_restart_attempts'])
        
        # Save to file
        if save_restart_config(restart_config):
            logger.info(f"Configuration updated: auto_restart={restart_config['auto_restart_enabled']}, max_attempts={restart_config['max_restart_attempts']}")
            return jsonify({
                'success': True,
                'config': restart_config,
                'message': 'Configuration updated successfully'
            })
        else:
            return jsonify({
                'success': False,
                'message': 'Failed to save configuration'
            }), 500
            
    except Exception as e:
        logger.error(f"Error updating config: {e}")
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500

@app.route('/api/restart/<service_name>', methods=['POST'])
def manual_restart(service_name):
    """Manually restart a specific service"""
    try:
        # Find the service by name
        found = False
        for service in config.get('services', []):
            if service['name'] == service_name:
                found = True
                break
        
        if not found:
            return jsonify({
                'success': False,
                'message': f'Service {service_name} not found'
            }), 404
        
        logger.info(f"Manual restart requested for {service_name}")
        success = restart_service(service_name)
        
        if success:
            return jsonify({
                'success': True,
                'message': f'{service_name} restart command executed'
            })
        else:
            return jsonify({
                'success': False,
                'message': f'Failed to restart {service_name}'
            }), 500
            
    except Exception as e:
        logger.error(f"Error restarting service: {e}")
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500

@app.route('/api/restart-attempts/reset/<service_name>', methods=['POST'])
def reset_attempts(service_name):
    """Reset restart attempts counter for a service"""
    try:
        reset_restart_attempts(service_name)
        return jsonify({
            'success': True,
            'message': f'Restart attempts reset for {service_name}'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500


if __name__ == '__main__':
    # Start monitoring in background thread
    import threading
    monitor_thread = threading.Thread(target=monitor_services, daemon=True)
    monitor_thread.start()
    
    logger.info("=" * 60)
    logger.info("Starting Local Services Monitor")
    logger.info(f"Monitoring {len(config.get('services', []))} services")
    logger.info("Dashboard: http://localhost:7003")
    logger.info("=" * 60)
    
    # Run Flask app
    app.run(host='0.0.0.0', port=7003, debug=False)

# Additional API endpoints for dashboard compatibility
@app.route('/api/errors')
def get_errors():
    """Return error and warning logs from all sources - returns array"""
    try:
        # Get query parameters
        limit = int(request.args.get('limit', 100))
        service_filter = request.args.get('service', '')
        severity_filter = request.args.get('severity', '')
        
        error_objects = []
        error_id = 0
        
        # Define log directories
        log_base = Path('../../monitoring_logs/phase1')
        log_sources = {
            'tickets_draws': log_base / 'tickets_draws' / 'tickets_draws.log',
            'email': log_base / 'email' / 'email.log',
            'subscription': log_base / 'subscription' / 'subscription.log',
            'backend': log_base / 'backend' / 'backend.log',
            'servers': log_base / 'servers' / 'servers.log',
            'monitor': Path('local_services_monitor.log')
        }
        
        # Read logs from all sources, but only errors and warnings
        for source_name, log_path in log_sources.items():
            if not log_path.exists():
                continue
            
            # Apply service filter
            if service_filter and source_name != service_filter:
                continue
            
            try:
                with open(log_path, 'r') as f:
                    lines = f.readlines()
                    
                for line in lines:
                    line = line.strip()
                    if not line:
                        continue
                    
                    # Parse JSON log if possible
                    try:
                        import json as json_module
                        log_data = json_module.loads(line)
                        
                        # Extract severity from JSON
                        severity = log_data.get('level', 'INFO').lower()
                        if severity not in ['error', 'warning', 'critical']:
                            continue
                        
                        # Apply severity filter
                        if severity_filter and severity != severity_filter.lower():
                            continue
                        
                        error_objects.append({
                            'id': error_id,
                            'timestamp': log_data.get('timestamp', datetime.utcnow().isoformat() + 'Z'),
                            'service_name': source_name,
                            'error_type': log_data.get('module', 'Unknown'),
                            'error_message': log_data.get('message', line[:200]),
                            'severity': severity,
                            'file_name': log_data.get('module', 'N/A'),
                            'line_number': log_data.get('line', 0),
                            'stack_trace': log_data.get('traceback', ''),
                            'context': log_data.get('context', {}),
                            'auto_restart_attempted': False,
                            'restart_successful': False
                        })
                        error_id += 1
                        
                    except json_module.JSONDecodeError:
                        # Not JSON, parse as plain text
                        severity = 'info'
                        if 'ERROR' in line or 'error' in line.lower():
                            severity = 'error'
                        elif 'WARNING' in line or 'warning' in line.lower():
                            severity = 'warning'
                        elif 'CRITICAL' in line or 'critical' in line.lower():
                            severity = 'critical'
                        else:
                            continue  # Skip non-error logs
                        
                        # Apply severity filter
                        if severity_filter and severity != severity_filter.lower():
                            continue
                        
                        # Extract timestamp if present
                        timestamp_str = datetime.utcnow().isoformat() + 'Z'
                        parts = line.split(' - ')
                        if len(parts) > 0 and parts[0].startswith('20'):
                            timestamp_str = parts[0]
                        
                        error_objects.append({
                            'id': error_id,
                            'timestamp': timestamp_str,
                            'service_name': source_name,
                            'error_type': 'Error',
                            'error_message': line[:200],
                            'severity': severity,
                            'file_name': source_name,
                            'line_number': 0,
                            'stack_trace': line,
                            'context': {},
                            'auto_restart_attempted': False,
                            'restart_successful': False
                        })
                        error_id += 1
                        
            except Exception as e:
                logger.error(f"Error reading {log_path}: {e}")
                continue
        
        # Sort by timestamp (newest first) and limit
        error_objects = sorted(error_objects, key=lambda x: x['timestamp'], reverse=True)[:limit]
        
        return jsonify(error_objects)
    except Exception as e:
        logger.error(f"Error in get_errors: {e}")
        return jsonify([])

@app.route('/api/lotto/wclc-stats')
def get_wclc_stats():
    """Mock WCLC stats endpoint"""
    return jsonify({
        'total_fetches': 0,
        'successful_fetches': 0,
        'failed_fetches': 0,
        'last_fetch_time': None,
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    })

@app.route('/api/lotto/ticket-scan-stats')
def get_ticket_scan_stats():
    """Mock ticket scan stats endpoint"""
    return jsonify({
        'total_scans': 0,
        'successful_scans': 0,
        'failed_scans': 0,
        'last_scan_time': None,
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    })

@app.route('/api/lotto/trigger-stats')
def get_trigger_stats():
    """Mock trigger stats endpoint"""
    return jsonify({
        'total_triggers': 0,
        'successful_triggers': 0,
        'failed_triggers': 0,
        'last_trigger_time': None,
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    })

@app.route('/api/lotto/dashboard')
def get_lotto_dashboard():
    """Mock lotto dashboard endpoint"""
    return jsonify({
        'recent_activity': [],
        'stats': {
            'active_tickets': 0,
            'pending_checks': 0,
            'winners_found': 0
        },
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    })

@app.route('/api/production/backend-errors')
def get_backend_errors():
    """Mock backend errors endpoint"""
    return jsonify({
        'errors': [],
        'total': 0,
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    })

@app.route('/api/production/backend-logs')
def get_backend_logs():
    """Mock backend logs endpoint"""
    return jsonify({
        'logs': [],
        'total': 0,
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    })

@app.route('/api/logs')
def get_logs():
    """Return monitoring logs from all sources - returns array"""
    try:
        # Get query parameters
        limit = int(request.args.get('limit', 100))
        service_filter = request.args.get('service', '')
        level_filter = request.args.get('level', '')
        
        log_objects = []
        log_id = 0
        
        # Define log directories based on our monitoring structure
        log_base = Path('../../monitoring_logs/phase1')
        log_sources = {
            'tickets_draws': log_base / 'tickets_draws' / 'tickets_draws.log',
            'email': log_base / 'email' / 'email.log',
            'subscription': log_base / 'subscription' / 'subscription.log',
            'backend': log_base / 'backend' / 'backend.log',
            'servers': log_base / 'servers' / 'servers.log',
            'monitor': Path('local_services_monitor.log')
        }
        
        # Read logs from all sources
        for source_name, log_path in log_sources.items():
            if not log_path.exists():
                continue
            
            # Apply service filter
            if service_filter and source_name != service_filter:
                continue
            
            try:
                with open(log_path, 'r') as f:
                    lines = f.readlines()[-limit:]
                    
                for line in lines:
                    line = line.strip()
                    if not line:
                        continue
                    
                    # Determine log level
                    level = 'INFO'
                    if 'ERROR' in line or 'error' in line:
                        level = 'ERROR'
                    elif 'WARNING' in line or 'warning' in line or 'WARN' in line:
                        level = 'WARNING'
                    elif 'SUCCESS' in line or 'success' in line:
                        level = 'SUCCESS'
                    
                    # Apply level filter
                    if level_filter and level != level_filter:
                        continue
                    
                    # Try to extract timestamp from log line
                    timestamp_str = datetime.utcnow().isoformat() + 'Z'
                    if line.startswith('20'):  # Log lines typically start with year
                        parts = line.split(' - ')
                        if len(parts) > 0:
                            timestamp_str = parts[0]
                    
                    log_objects.append({
                        'id': log_id,
                        'timestamp': timestamp_str,
                        'message': line,
                        'level': level,
                        'service': source_name
                    })
                    log_id += 1
            except Exception as e:
                logger.error(f"Error reading {log_path}: {e}")
                continue
        
        # Sort by timestamp (newest first) and limit
        log_objects = sorted(log_objects, key=lambda x: x['timestamp'], reverse=True)[:limit]
        
        return jsonify(log_objects)
    except Exception as e:
        logger.error(f"Error in get_logs: {e}")
        return jsonify([])

@app.route('/api/start', methods=['POST'])
def start_monitoring():
    """Mock start monitoring endpoint"""
    return jsonify({
        'status': 'running',
        'message': 'Monitoring is always running',
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    })

@app.route('/api/stop', methods=['POST'])
def stop_monitoring():
    """Mock stop monitoring endpoint"""
    return jsonify({
        'status': 'running',
        'message': 'Cannot stop monitoring in this mode',
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    })

@app.route('/api/restart/<service_name>', methods=['POST'])
def restart_service(service_name):
    """Mock restart service endpoint"""
    return jsonify({
        'status': 'info',
        'message': f'Auto-restart not available for {service_name} in local mode',
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    })
