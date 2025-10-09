#!/usr/bin/env python3
"""
SSH Log Forwarder - Forward logs from AWS server via SSH
"""

import paramiko
import time
import json
import logging
from datetime import datetime
from flask import Flask, jsonify, request

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SSHLogForwarder:
    def __init__(self, hostname, username, key_file=None, password=None):
        self.hostname = hostname
        self.username = username
        self.key_file = key_file
        self.password = password
        self.ssh_client = None
        self.forwarded_logs = []
        self.connected = False
        
    def connect(self):
        """Connect to the remote server"""
        try:
            self.ssh_client = paramiko.SSHClient()
            self.ssh_client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            
            if self.key_file:
                self.ssh_client.connect(
                    hostname=self.hostname,
                    username=self.username,
                    key_filename=self.key_file
                )
            else:
                self.ssh_client.connect(
                    hostname=self.hostname,
                    username=self.username,
                    password=self.password
                )
            
            self.connected = True
            logger.info(f"Connected to {self.hostname}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect to {self.hostname}: {e}")
            self.connected = False
            return False
    
    def get_production_logs(self, log_path="/var/log/thesantris/app.log", lines=100):
        """Get production logs from the remote server"""
        if not self.connected:
            if not self.connect():
                return []
        
        try:
            # Get recent log lines
            command = f"tail -n {lines} {log_path}"
            stdin, stdout, stderr = self.ssh_client.exec_command(command)
            
            logs = []
            for line in stdout.readlines():
                line = line.strip()
                if line:
                    logs.append({
                        'timestamp': datetime.now().isoformat(),
                        'log_line': line,
                        'source': f'{self.hostname}:{log_path}'
                    })
            
            logger.info(f"Retrieved {len(logs)} log lines from {log_path}")
            return logs
            
        except Exception as e:
            logger.error(f"Error getting logs from {log_path}: {e}")
            return []
    
    def get_production_errors(self, log_path="/var/log/thesantris/app.log"):
        """Get only error logs from production"""
        if not self.connected:
            if not self.connect():
                return []
        
        try:
            # Get error lines
            command = f"grep -i 'error\\|exception\\|critical\\|traceback' {log_path} | tail -n 50"
            stdin, stdout, stderr = self.ssh_client.exec_command(command)
            
            errors = []
            for line in stdout.readlines():
                line = line.strip()
                if line:
                    errors.append({
                        'timestamp': datetime.now().isoformat(),
                        'error_line': line,
                        'source': f'{self.hostname}:{log_path}',
                        'severity': 'error'
                    })
            
            logger.info(f"Retrieved {len(errors)} error lines from {log_path}")
            return errors
            
        except Exception as e:
            logger.error(f"Error getting error logs from {log_path}: {e}")
            return []
    
    def tail_logs_realtime(self, log_path="/var/log/thesantris/app.log"):
        """Tail logs in real-time"""
        if not self.connected:
            if not self.connect():
                return
        
        try:
            command = f"tail -f {log_path}"
            stdin, stdout, stderr = self.ssh_client.exec_command(command)
            
            logger.info(f"Starting real-time log tailing from {log_path}")
            
            while True:
                line = stdout.readline()
                if line:
                    log_entry = {
                        'timestamp': datetime.now().isoformat(),
                        'log_line': line.strip(),
                        'source': f'{self.hostname}:{log_path}',
                        'real_time': True
                    }
                    self.forwarded_logs.append(log_entry)
                    logger.info(f"Real-time log: {line.strip()}")
                else:
                    time.sleep(1)
                    
        except Exception as e:
            logger.error(f"Error in real-time log tailing: {e}")
    
    def close(self):
        """Close SSH connection"""
        if self.ssh_client:
            self.ssh_client.close()
            self.connected = False
            logger.info("SSH connection closed")

# Flask app for API endpoints
app = Flask(__name__)

# Initialize SSH forwarder (you'll need to configure these)
# Option 1: Use SSH key file
# ssh_forwarder = SSHLogForwarder(
#     hostname="your-aws-server.com",
#     username="ubuntu",
#     key_file="/path/to/your/key.pem"
# )

# Option 2: Use password (less secure)
# ssh_forwarder = SSHLogForwarder(
#     hostname="your-aws-server.com",
#     username="ubuntu",
#     password="your-password"
# )

# For now, create a mock forwarder
ssh_forwarder = None

@app.route('/api/ssh/logs/status')
def ssh_status():
    """Get SSH log forwarder status"""
    if ssh_forwarder:
        return jsonify({
            'status': 'success',
            'data': {
                'connected': ssh_forwarder.connected,
                'hostname': ssh_forwarder.hostname,
                'username': ssh_forwarder.username
            }
        })
    else:
        return jsonify({
            'status': 'error',
            'message': 'SSH forwarder not configured. Please configure hostname, username, and authentication.'
        })

@app.route('/api/ssh/logs/production')
def get_production_logs():
    """Get production logs via SSH"""
    if not ssh_forwarder:
        return jsonify({'status': 'error', 'message': 'SSH forwarder not configured'}), 500
    
    limit = request.args.get('limit', 50, type=int)
    logs = ssh_forwarder.get_production_logs(lines=limit)
    
    return jsonify({
        'status': 'success',
        'data': {
            'logs': logs,
            'total_count': len(logs),
            'source': f'SSH: {ssh_forwarder.hostname}'
        }
    })

@app.route('/api/ssh/logs/errors')
def get_production_errors():
    """Get production errors via SSH"""
    if not ssh_forwarder:
        return jsonify({'status': 'error', 'message': 'SSH forwarder not configured'}), 500
    
    errors = ssh_forwarder.get_production_errors()
    
    return jsonify({
        'status': 'success',
        'data': {
            'errors': errors,
            'total_count': len(errors),
            'source': f'SSH: {ssh_forwarder.hostname}'
        }
    })

@app.route('/api/ssh/logs/connect', methods=['POST'])
def connect_ssh():
    """Connect to SSH server"""
    data = request.get_json()
    
    global ssh_forwarder
    
    try:
        ssh_forwarder = SSHLogForwarder(
            hostname=data['hostname'],
            username=data['username'],
            key_file=data.get('key_file'),
            password=data.get('password')
        )
        
        if ssh_forwarder.connect():
            return jsonify({'status': 'success', 'message': 'Connected to SSH server'})
        else:
            return jsonify({'status': 'error', 'message': 'Failed to connect to SSH server'}), 500
            
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5002, debug=False)

