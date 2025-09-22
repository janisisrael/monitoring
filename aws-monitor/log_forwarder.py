#!/usr/bin/env python3
"""
AWS Log Forwarder - Forward AWS production logs to local monitoring
"""

import boto3
import json
import time
import os
import logging
from datetime import datetime, timedelta
from flask import Flask, jsonify, request

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AWSLogForwarder:
    def __init__(self):
        self.cloudwatch_logs = boto3.client('logs', region_name='us-west-2')
        self.forwarded_logs = []
        self.last_fetch_time = datetime.now() - timedelta(minutes=5)
        
    def create_log_group(self, log_group_name):
        """Create a CloudWatch log group if it doesn't exist"""
        try:
            self.cloudwatch_logs.create_log_group(logGroupName=log_group_name)
            logger.info(f"Created log group: {log_group_name}")
        except self.cloudwatch_logs.exceptions.ResourceAlreadyExistsException:
            logger.info(f"Log group already exists: {log_group_name}")
        except Exception as e:
            logger.error(f"Error creating log group: {e}")
    
    def forward_logs_from_ec2(self, instance_id=None):
        """Forward logs from EC2 instances"""
        try:
            # Get EC2 instances
            ec2 = boto3.client('ec2', region_name='us-west-2')
            instances = ec2.describe_instances()
            
            for reservation in instances['Reservations']:
                for instance in reservation['Instances']:
                    if instance['State']['Name'] == 'running':
                        instance_id = instance['InstanceId']
                        logger.info(f"Found running instance: {instance_id}")
                        
                        # Try to get logs from this instance
                        self.get_instance_logs(instance_id)
                        
        except Exception as e:
            logger.error(f"Error forwarding EC2 logs: {e}")
    
    def get_instance_logs(self, instance_id):
        """Get logs from a specific EC2 instance"""
        try:
            # Try to get system logs
            response = ec2.get_console_output(InstanceId=instance_id)
            if 'Output' in response:
                logs = response['Output']
                self.forwarded_logs.append({
                    'timestamp': datetime.now().isoformat(),
                    'instance_id': instance_id,
                    'log_type': 'console_output',
                    'content': logs[-1000:]  # Last 1000 characters
                })
                logger.info(f"Forwarded console logs from {instance_id}")
                
        except Exception as e:
            logger.error(f"Error getting instance logs: {e}")
    
    def forward_cloudwatch_logs(self, log_group_name='/aws/ec2/thesantris'):
        """Forward logs from CloudWatch Logs"""
        try:
            # Create log group if it doesn't exist
            self.create_log_group(log_group_name)
            
            # Get log streams
            streams_response = self.cloudwatch_logs.describe_log_streams(
                logGroupName=log_group_name,
                orderBy='LastEventTime',
                descending=True,
                limit=10
            )
            
            for stream in streams_response['logStreams']:
                stream_name = stream['logStreamName']
                
                # Get log events from this stream
                events_response = self.cloudwatch_logs.get_log_events(
                    logGroupName=log_group_name,
                    logStreamName=stream_name,
                    startTime=int(self.last_fetch_time.timestamp() * 1000),
                    limit=100
                )
                
                for event in events_response['events']:
                    self.forwarded_logs.append({
                        'timestamp': datetime.fromtimestamp(event['timestamp']/1000).isoformat(),
                        'log_stream': stream_name,
                        'log_group': log_group_name,
                        'message': event['message'],
                        'log_type': 'cloudwatch'
                    })
                
                logger.info(f"Forwarded {len(events_response['events'])} events from {stream_name}")
            
            # Update last fetch time
            self.last_fetch_time = datetime.now()
            
        except Exception as e:
            logger.error(f"Error forwarding CloudWatch logs: {e}")
    
    def get_forwarded_logs(self, limit=100):
        """Get the forwarded logs"""
        return self.forwarded_logs[-limit:] if len(self.forwarded_logs) > limit else self.forwarded_logs
    
    def start_forwarding(self, interval=60):
        """Start continuous log forwarding"""
        logger.info(f"Starting log forwarding every {interval} seconds...")
        
        while True:
            try:
                # Forward EC2 logs
                self.forward_logs_from_ec2()
                
                # Forward CloudWatch logs
                self.forward_cloudwatch_logs()
                
                # Sleep for the interval
                time.sleep(interval)
                
            except KeyboardInterrupt:
                logger.info("Log forwarding stopped")
                break
            except Exception as e:
                logger.error(f"Error in log forwarding loop: {e}")
                time.sleep(interval)

# Flask app for API endpoints
app = Flask(__name__)
forwarder = AWSLogForwarder()

@app.route('/api/aws/logs/forwarded')
def get_forwarded_logs():
    """Get forwarded AWS logs"""
    limit = request.args.get('limit', 50, type=int)
    logs = forwarder.get_forwarded_logs(limit)
    
    return jsonify({
        'status': 'success',
        'data': {
            'logs': logs,
            'total_count': len(forwarder.forwarded_logs),
            'source': 'AWS Log Forwarder'
        }
    })

@app.route('/api/aws/logs/forward', methods=['POST'])
def manual_forward():
    """Manually trigger log forwarding"""
    try:
        forwarder.forward_cloudwatch_logs()
        forwarder.forward_logs_from_ec2()
        
        return jsonify({
            'status': 'success',
            'message': 'Log forwarding completed',
            'logs_forwarded': len(forwarder.forwarded_logs)
        })
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/aws/logs/status')
def forwarding_status():
    """Get log forwarding status"""
    return jsonify({
        'status': 'success',
        'data': {
            'forwarding_active': True,
            'last_fetch_time': forwarder.last_fetch_time.isoformat(),
            'total_logs_forwarded': len(forwarder.forwarded_logs),
            'aws_region': 'us-west-2'
        }
    })

if __name__ == '__main__':
    # Start log forwarding in a separate thread
    import threading
    forwarding_thread = threading.Thread(target=forwarder.start_forwarding, daemon=True)
    forwarding_thread.start()
    
    # Start Flask app
    app.run(host='0.0.0.0', port=5003, debug=False)
