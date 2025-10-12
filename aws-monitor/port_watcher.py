#!/usr/bin/env python3
"""
Port Watcher Service
Monitors all service ports every 40 seconds and provides API
Port: 7004
"""

import socket
import time
import json
import logging
from datetime import datetime
from pathlib import Path
from flask import Flask, jsonify, request
import subprocess
from flask_cors import CORS

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('port_watcher.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)

# Services to monitor
SERVICES = [
    {'name': 'Frontend (Vue.js)', 'port': 8080, 'host': 'localhost'},
    {'name': 'API Gateway', 'port': 5001, 'host': 'localhost'},
    {'name': 'Phase1 Backend', 'port': 6001, 'host': 'localhost'},
    {'name': 'Phase2 Backend', 'port': 6002, 'host': 'localhost'},
    {'name': 'Prediction Scheduler', 'port': 7000, 'host': 'localhost'},
    {'name': 'Email Service', 'port': 7001, 'host': 'localhost'},
    {'name': 'Notification Service', 'port': 7002, 'host': 'localhost'},
    {'name': 'Monitoring Dashboard', 'port': 7003, 'host': 'localhost'},
    {'name': 'MySQL Database', 'port': 3306, 'host': 'localhost'},
    {'name': 'Redis Cache', 'port': 6379, 'host': 'localhost'},
]

CHECK_INTERVAL = 40  # seconds


# Load restart configuration
import json
from pathlib import Path

start_time = time.time()

RESTART_CONFIG_FILE = Path(__file__).parent / 'restart_config.json'

def load_restart_config():
    """Load restart configuration"""
    try:
        with open(RESTART_CONFIG_FILE, 'r') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Failed to load restart config: {e}")
        return {"auto_restart_enabled": False, "max_restart_attempts": 3, "restart_commands": {}, "restart_attempts": {}}

def save_restart_config(config_data):
    """Save restart configuration"""
    try:
        with open(RESTART_CONFIG_FILE, 'w') as f:
            json.dump(config_data, f, indent=2)
        return True
    except Exception as e:
        logger.error(f"Failed to save restart config: {e}")
        return False

restart_config = load_restart_config()


# Restart activity tracking
restart_activity = []  # List of recent restart attempts

def add_restart_activity(service_name, status, message, attempts=0):
    """Add restart activity to tracking"""
    global restart_activity
    activity = {
        'service': service_name,
        'status': status,  # 'restarting', 'success', 'failed'
        'message': message,
        'attempts': attempts,
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    }
    restart_activity.insert(0, activity)  # Add to beginning
    # Keep only last 10 activities
    restart_activity = restart_activity[:10]



def restart_service(service_name):
    """Restart a service"""
    config = load_restart_config()
    restart_info = config['restart_commands'].get(service_name)
    
    if not restart_info:
        logger.warning(f"No restart command configured for {service_name}")
        add_restart_activity(service_name, 'failed', 'No restart command configured', 0)
        return False
    
    # Get current attempt count
    attempt_count = service_restart_attempts.get(service_name, 0) + 1
    add_restart_activity(service_name, 'restarting', f'Attempting restart (attempt {attempt_count})', attempt_count)
    
    try:
        # Kill existing process
        kill_cmd = f"pkill -f {restart_info['kill_pattern']}"
        logger.info(f"Killing existing process: {kill_cmd}")
        subprocess.run(kill_cmd, shell=True, check=False)
        time.sleep(2)
        
        # Start new process
        start_cmd = restart_info['start_command']
        logger.info(f"Starting service: {start_cmd}")
        subprocess.Popen(start_cmd, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(3)
        
        # Verify it started
        service_info = next((s for s in SERVICES if s['name'] == service_name), None)
        if service_info:
            is_up = check_port(service_info['host'], service_info['port'])
            if is_up:
                logger.info(f"✅ {service_name} successfully restarted")
                add_restart_activity(service_name, 'success', 'Service successfully restarted', attempt_count)
                service_restart_attempts[service_name] = 0  # Reset attempts
                return True
            else:
                logger.warning(f"⚠️ {service_name} restart may have failed (port not responding)")
                add_restart_activity(service_name, 'failed', 'Service not responding after restart', attempt_count)
                return False
        else:
            add_restart_activity(service_name, 'success', 'Restart command executed', attempt_count)
            return True
            
    except Exception as e:
        logger.error(f"Error restarting {service_name}: {str(e)}")
        add_restart_activity(service_name, 'failed', f'Error: {str(e)}', attempt_count)
        return False


def reset_restart_attempts(service_name):
    """Reset restart attempts counter"""
    global restart_config
    if service_name in restart_config.get('restart_attempts', {}):
        restart_config['restart_attempts'][service_name] = 0
        save_restart_config(restart_config)


port_status = {}
last_check_time = None
check_count = 0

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

def check_all_ports():
    """Check all configured ports"""
    global port_status, last_check_time, check_count
    
    check_count += 1
    results = {}
    timestamp = datetime.utcnow().isoformat() + 'Z'
    
    logger.info(f"{'='*60}")
    logger.info(f"🔍 Port Check #{check_count} - {time.strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info(f"{'='*60}")
    
    for service in SERVICES:
        name = service['name']
        host = service['host']
        port = service['port']
        
        is_open = check_port(host, port)
        status = 'UP' if is_open else 'DOWN'
        
        results[name] = {
            'name': name,
            'port': port,
            'host': host,
            'status': status,
            'is_up': is_open,
            'timestamp': timestamp
        }
        
        # Log status
        status_icon = '✅' if is_open else '❌'
        logger.info(f"{status_icon} {name:30} (Port {port:4}) - {status}")
    
    # Summary
    up_count = sum(1 for r in results.values() if r['is_up'])
    down_count = len(results) - up_count
    
    logger.info(f"{'='*60}")
    logger.info(f"📊 Summary: {up_count} UP, {down_count} DOWN")
    
    if down_count > 0:
        down_services = [r['name'] for r in results.values() if not r['is_up']]
        logger.warning(f"⚠️ Services DOWN: {', '.join(down_services)}")
    
    logger.info(f"{'='*60}\n")
    
    port_status = results
    last_check_time = timestamp
    
    return results

def monitor_loop():
    """Main monitoring loop"""
    logger.info("🚀 Port Watcher starting...")
    logger.info(f"📍 Check Interval: {CHECK_INTERVAL} seconds")
    logger.info(f"📊 Monitoring {len(SERVICES)} services:")
    for service in SERVICES:
        logger.info(f"   • {service['name']} (Port {service['port']})")
    logger.info("="*60)
    
    while True:
        try:
            check_all_ports()
            time.sleep(CHECK_INTERVAL)
        except Exception as e:
            logger.error(f"❌ Error in monitoring loop: {e}")
            time.sleep(10)

# API Endpoints
@app.route('/')
def index():
    """Root endpoint"""
    return jsonify({
        'service': 'Port Watcher',
        'version': '1.0',
        'port': 7004,
        'status': 'running',
        'monitoring': len(SERVICES),
        'interval': CHECK_INTERVAL
    })

@app.route('/health')
def health():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'service': 'port_watcher',
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    })

@app.route('/api/ports')
def get_port_status():
    """Get current port status"""
    return jsonify({
        'timestamp': last_check_time,
        'check_count': check_count,
        'interval': CHECK_INTERVAL,
        'services': port_status
    })

@app.route('/api/ports/<service_name>')
def get_service_port(service_name):
    """Get specific service port status"""
    if service_name in port_status:
        return jsonify(port_status[service_name])
    else:
        return jsonify({'error': 'Service not found'}), 404

@app.route('/api/ports/summary')
def get_summary():
    """Get summary of port status"""
    up_count = sum(1 for s in port_status.values() if s['is_up'])
    down_count = len(port_status) - up_count
    
    up_services = [s['name'] for s in port_status.values() if s['is_up']]
    down_services = [s['name'] for s in port_status.values() if not s['is_up']]
    
    return jsonify({
        'timestamp': last_check_time,
        'total': len(port_status),
        'up': up_count,
        'down': down_count,
        'up_services': up_services,
        'down_services': down_services,
        'check_count': check_count
    })



# Configuration API Endpoints
@app.route('/api/config', methods=['GET'])
def get_config():
    """Get restart configuration"""
    return jsonify(restart_config)

@app.route('/api/config', methods=['POST'])
def update_config():
    """Update restart configuration"""
    global restart_config
    try:
        data = request.get_json()
        
        if 'auto_restart_enabled' in data:
            restart_config['auto_restart_enabled'] = bool(data['auto_restart_enabled'])
        
        if 'max_restart_attempts' in data:
            restart_config['max_restart_attempts'] = int(data['max_restart_attempts'])
        
        if save_restart_config(restart_config):
            logger.info(f"Configuration updated: auto_restart={restart_config['auto_restart_enabled']}, max_attempts={restart_config['max_restart_attempts']}")
            return jsonify({
                'success': True,
                'config': restart_config
            })
        else:
            return jsonify({'success': False, 'message': 'Failed to save'}), 500
            
    except Exception as e:
        logger.error(f"Error updating config: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/restart/<service_name>', methods=['POST'])
def manual_restart_service(service_name):
    """Manually restart a specific service"""
    try:
        logger.info(f"Manual restart requested for {service_name}")
        success = restart_service(service_name)
        
        if success:
            return jsonify({'success': True, 'message': f'{service_name} restart initiated'})
        else:
            return jsonify({'success': False, 'message': f'Failed to restart {service_name}'}), 500
            
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/restart-activity')
def get_restart_activity():
    """Get recent restart activity"""
    return jsonify(restart_activity)

@app.route('/api/watcher-status')
def get_watcher_status():
    """Get Port Watcher status"""
    return jsonify({
        'status': 'active',
        'uptime': time.time() - start_time if 'start_time' in globals() else 0,
        'services_monitored': len(SERVICES),
        'check_interval': 40
    })


if __name__ == '__main__':
    # Start monitoring in background thread
    import threading
    monitor_thread = threading.Thread(target=monitor_loop, daemon=True)
    monitor_thread.start()
    
    # Wait for first check to complete
    time.sleep(2)
    
    logger.info("="*60)
    logger.info("🌐 Port Watcher API running on http://localhost:7004")
    logger.info("📊 Endpoints:")
    logger.info("   GET /              - Service info")
    logger.info("   GET /health        - Health check")
    logger.info("   GET /api/ports     - All port statuses")
    logger.info("   GET /api/ports/summary - Summary")
    logger.info("="*60)
    
    # Run Flask app
    app.run(host='0.0.0.0', port=7004, debug=False)
