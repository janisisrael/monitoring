#!/usr/bin/env python3
"""
AWS Services Monitoring Dashboard Backend
Monitors AWS services, logs errors with details, and provides auto-restart capabilities
"""

import json
import logging
import traceback
import asyncio
import threading
import time
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict
from flask import Flask, jsonify, render_template, request
from flask_cors import CORS
import boto3
from botocore.exceptions import ClientError, BotoCoreError
import psutil
import subprocess
import os


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s',
    handlers=[
        logging.FileHandler('aws_monitor.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


DEFAULT_REGION = 'us-east-1' 
REGIONS = ['us-east-1', 'us-east-2', 'ca-central-1', 'us-west-2']
        
@dataclass
class ServiceError:
    """Data class for service errors"""
    timestamp: str
    service_name: str
    error_type: str
    error_message: str
    file_name: str
    line_number: int
    stack_trace: str
    severity: str
    auto_restart_attempted: bool = False
    restart_successful: bool = False

@dataclass
class ServiceHealth:
    """Data class for service health status"""
    service_name: str
    status: str  # 'healthy', 'warning', 'critical', 'unknown'
    last_check: str
    response_time: float
    error_count: int
    uptime: str

class AWSServiceMonitor:
    """Main AWS services monitoring class"""
    
    def __init__(self):
        self.services = {}
        self.errors = []
        self.health_status = {}
        self.monitoring = False
        self.auto_restart_enabled = True
        self.restart_attempts = {}
        self.max_restart_attempts = 3
        
        # Initialize AWS clients (with error handling)
        self.aws_clients_available = False
        self.ec2_clients = {}
        self.rds_client = None
        self.lambda_client = None
        self.ecs_client = None
        self.eb_client = None
        self.cloudwatch_client = None
        
        try:
            self.init_aws_clients()
            self.aws_clients_available = True
        except Exception as e:
            logger.warning(f"AWS clients not available: {e}")
            self.aws_clients_available = False
        
        # Services to monitor with their restart commands (only if AWS clients are available)
        self.monitored_services = {}
        if self.aws_clients_available:
            self.monitored_services = {
                'ec2': {
                    'client': self.ec2_clients,  # now a dict of clients per region
                    'health_check': self.check_ec2_health,
                    'restart_cmd': None  # EC2 instances managed separately
                },
                'rds': {
                    'client': self.rds_client,
                    'health_check': self.check_rds_health,
                    'restart_cmd': None
                },
                'lambda': {
                    'client': self.lambda_client,
                    'health_check': self.check_lambda_health,
                    'restart_cmd': None
                },
                'ecs': {
                    'client': self.ecs_client,
                    'health_check': self.check_ecs_health,
                    'restart_cmd': self.restart_ecs_service
                },
                'elasticbeanstalk': {
                    'client': self.eb_client,
                    'health_check': self.check_eb_health,
                    'restart_cmd': self.restart_eb_environment
                }
            }
    
    
    def init_aws_clients(self):
        """Initialize AWS service clients"""
        try:
            # Keep clients for each region in a dict
            self.ec2_clients = {}
            for region in REGIONS:
                ec2 = boto3.client('ec2', region_name=region)
                # Test connection
                ec2.describe_instances()
                self.ec2_clients[region] = ec2

            # Other clients (region-specific if needed)
            self.rds_client = boto3.client('rds', region_name=DEFAULT_REGION)
            self.lambda_client = boto3.client('lambda', region_name=DEFAULT_REGION)
            self.ecs_client = boto3.client('ecs', region_name=DEFAULT_REGION)
            self.eb_client = boto3.client('elasticbeanstalk', region_name=DEFAULT_REGION)
            self.cloudwatch_client = boto3.client('cloudwatch', region_name=DEFAULT_REGION)

            logger.info("AWS clients initialized successfully for regions: %s", list(self.ec2_clients.keys()))
        except Exception as e:
            self.log_error("init_aws_clients", str(e), "critical")
    
    def log_error(self, service_name: str, error_message: str, severity: str = "error", 
                  auto_restart: bool = False, restart_success: bool = False):
        """Log detailed error information"""
        try:
            # Get stack trace information
            stack = traceback.extract_stack()
            if len(stack) >= 2:
                frame = stack[-2]
                file_name = os.path.basename(frame.filename)
                line_number = frame.lineno
            else:
                file_name = "unknown"
                line_number = 0
            
            error = ServiceError(
                timestamp=datetime.now().isoformat(),
                service_name=service_name,
                error_type=type(Exception).__name__,
                error_message=error_message,
                file_name=file_name,
                line_number=line_number,
                stack_trace=traceback.format_exc(),
                severity=severity,
                auto_restart_attempted=auto_restart,
                restart_successful=restart_success
            )
            
            self.errors.append(error)
            
            # Keep only last 1000 errors
            if len(self.errors) > 1000:
                self.errors = self.errors[-1000:]
            
            # Log to file
            logger.error(f"{service_name}: {error_message} at {file_name}:{line_number}")
            
        except Exception as e:
            logger.critical(f"Failed to log error: {e}")
    
    def check_ec2_health(self) -> ServiceHealth:
        """Check EC2 instances health across all regions"""
        total_running = 0
        total_stopped = 0
        start_time = time.time()

        try:
            for region, ec2 in self.ec2_clients.items():
                response = ec2.describe_instances()
                instances = [i for r in response['Reservations'] for i in r['Instances']]

                running_instances = [i for i in instances if i['State']['Name'] == 'running']
                stopped_instances = [i for i in instances if i['State']['Name'] == 'stopped']

                total_running += len(running_instances)
                total_stopped += len(stopped_instances)
                logger.info(f"EC2 {region}: {len(running_instances)} running, {len(stopped_instances)} stopped")

            status = 'healthy' if total_running > 0 else 'critical'
            response_time = time.time() - start_time

            return ServiceHealth(
                service_name='ec2',
                status=status,
                last_check=datetime.now().isoformat(),
                response_time=response_time,
                error_count=len([e for e in self.errors if e.service_name == 'ec2']),
                uptime=f"{total_running} running, {total_stopped} stopped"
            )

        except Exception as e:
            self.log_error("ec2", str(e), "critical")
            return ServiceHealth('ec2', 'critical', datetime.now().isoformat(), 0, 0, 'unknown')


    
    def check_rds_health(self) -> ServiceHealth:
        """Check RDS instances health"""
        try:
            start_time = time.time()
            response = self.rds_client.describe_db_instances()
            response_time = time.time() - start_time
            
            instances = response['DBInstances']
            available_instances = [i for i in instances if i['DBInstanceStatus'] == 'available']
            
            status = 'healthy' if len(available_instances) == len(instances) else 'warning'
            
            return ServiceHealth(
                service_name='rds',
                status=status,
                last_check=datetime.now().isoformat(),
                response_time=response_time,
                error_count=len([e for e in self.errors if e.service_name == 'rds']),
                uptime=f"{len(available_instances)}/{len(instances)} available"
            )
            
        except Exception as e:
            self.log_error("rds", str(e), "critical")
            return ServiceHealth('rds', 'critical', datetime.now().isoformat(), 0, 0, 'unknown')
    
    def check_lambda_health(self) -> ServiceHealth:
        """Check Lambda functions health"""
        try:
            start_time = time.time()
            response = self.lambda_client.list_functions()
            response_time = time.time() - start_time
            
            functions = response['Functions']
            
            # Check recent errors in CloudWatch
            error_count = 0
            for func in functions[:5]:  # Check first 5 functions
                try:
                    cw_response = self.cloudwatch_client.get_metric_statistics(
                        Namespace='AWS/Lambda',
                        MetricName='Errors',
                        Dimensions=[{'Name': 'FunctionName', 'Value': func['FunctionName']}],
                        StartTime=datetime.now() - timedelta(minutes=5),
                        EndTime=datetime.now(),
                        Period=300,
                        Statistics=['Sum']
                    )
                    if cw_response['Datapoints']:
                        error_count += sum(dp['Sum'] for dp in cw_response['Datapoints'])
                except:
                    pass
            
            status = 'healthy' if error_count == 0 else 'warning'
            
            return ServiceHealth(
                service_name='lambda',
                status=status,
                last_check=datetime.now().isoformat(),
                response_time=response_time,
                error_count=error_count,
                uptime=f"{len(functions)} functions"
            )
            
        except Exception as e:
            self.log_error("lambda", str(e), "critical")
            return ServiceHealth('lambda', 'critical', datetime.now().isoformat(), 0, 0, 'unknown')
    
    def check_ecs_health(self) -> ServiceHealth:
        """Check ECS services health"""
        try:
            start_time = time.time()
            clusters = self.ecs_client.list_clusters()['clusterArns']
            response_time = time.time() - start_time
            
            total_services = 0
            running_services = 0
            
            for cluster in clusters:
                services = self.ecs_client.list_services(cluster=cluster)['serviceArns']
                total_services += len(services)
                
                if services:
                    service_details = self.ecs_client.describe_services(
                        cluster=cluster, services=services
                    )['services']
                    
                    for service in service_details:
                        if service['status'] == 'ACTIVE' and service['runningCount'] > 0:
                            running_services += 1
            
            status = 'healthy' if running_services == total_services else 'warning'
            
            return ServiceHealth(
                service_name='ecs',
                status=status,
                last_check=datetime.now().isoformat(),
                response_time=response_time,
                error_count=len([e for e in self.errors if e.service_name == 'ecs']),
                uptime=f"{running_services}/{total_services} services running"
            )
            
        except Exception as e:
            self.log_error("ecs", str(e), "critical")
            return ServiceHealth('ecs', 'critical', datetime.now().isoformat(), 0, 0, 'unknown')
    
    def check_eb_health(self) -> ServiceHealth:
        """Check Elastic Beanstalk environments health"""
        try:
            start_time = time.time()
            response = self.eb_client.describe_environments()
            response_time = time.time() - start_time
            
            environments = response['Environments']
            healthy_envs = [e for e in environments if e['Health'] == 'Green']
            
            status = 'healthy' if len(healthy_envs) == len(environments) else 'warning'
            
            return ServiceHealth(
                service_name='elasticbeanstalk',
                status=status,
                last_check=datetime.now().isoformat(),
                response_time=response_time,
                error_count=len([e for e in self.errors if e.service_name == 'elasticbeanstalk']),
                uptime=f"{len(healthy_envs)}/{len(environments)} healthy"
            )
            
        except Exception as e:
            self.log_error("elasticbeanstalk", str(e), "critical")
            return ServiceHealth('elasticbeanstalk', 'critical', datetime.now().isoformat(), 0, 0, 'unknown')
    
    def restart_ec2_instances(self, region: str, instance_ids: List[str]):
        """Restart stopped EC2 instances per region"""
        try:
            if region in self.ec2_clients:
                ec2 = self.ec2_clients[region]
                ec2.start_instances(InstanceIds=instance_ids)
                self.log_error("ec2", f"Auto-restarted instances in {region}: {instance_ids}", "info", True, True)
            else:
                self.log_error("ec2", f"No EC2 client for region: {region}", "warning")
        except Exception as e:
            self.log_error("ec2", f"Failed to restart instances in {region}: {str(e)}", "critical", True, False)
    
    def restart_ecs_service(self, service_name, cluster_name):
        """Restart ECS service"""
        try:
            self.ecs_client.update_service(
                cluster=cluster_name,
                service=service_name,
                forceNewDeployment=True
            )
            self.log_error("ecs", f"Auto-restarted service: {service_name}", "info", True, True)
        except Exception as e:
            self.log_error("ecs", f"Failed to restart service {service_name}: {str(e)}", "critical", True, False)
    
    def restart_eb_environment(self, environment_name):
        """Restart Elastic Beanstalk environment"""
        try:
            self.eb_client.restart_app_server(EnvironmentName=environment_name)
            self.log_error("elasticbeanstalk", f"Auto-restarted environment: {environment_name}", "info", True, True)
        except Exception as e:
            self.log_error("elasticbeanstalk", f"Failed to restart environment {environment_name}: {str(e)}", "critical", True, False)
    
    async def monitor_services(self):
        """Main monitoring loop"""
        self.monitoring = True
        logger.info("Starting AWS services monitoring")
        
        while self.monitoring:
            try:
                for service_name, config in self.monitored_services.items():
                    try:
                        health = config['health_check']()
                        self.health_status[service_name] = health
                        
                        if health.status == 'critical':
                            logger.warning(f"{service_name} is in critical state")
                            
                    except Exception as e:
                        self.log_error(service_name, f"Health check failed: {str(e)}", "critical")
                
                await asyncio.sleep(30)  # Check every 30 seconds
                
            except Exception as e:
                self.log_error("monitor", f"Monitoring loop error: {str(e)}", "critical")
                await asyncio.sleep(10)
    
    def start_monitoring(self):
        """Start monitoring in background thread"""
        if not self.aws_clients_available:
            logger.warning("AWS clients not available - monitoring will be limited to local services only")
            return
            
        if not self.monitoring:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            def run_monitor():
                loop.run_until_complete(self.monitor_services())
            
            thread = threading.Thread(target=run_monitor, daemon=True)
            thread.start()
            logger.info("Monitoring thread started")
    
    def stop_monitoring(self):
        """Stop monitoring"""
        self.monitoring = False
        logger.info("Monitoring stopped")



monitor = AWSServiceMonitor()
# --- Add this right after ---
class DashboardLogHandler(logging.Handler):
    """Custom logging handler to sync errors to the monitor dashboard"""
    def emit(self, record):
        if record.levelno >= logging.ERROR:
            monitor.errors.append(
                ServiceError(
                    timestamp=datetime.now().isoformat(),
                    service_name=getattr(record, "name", "unknown"),
                    error_type="LoggingError",
                    error_message=record.getMessage(),
                    file_name=getattr(record, "pathname", "unknown"),
                    line_number=getattr(record, "lineno", 0),
                    stack_trace="",
                    severity="error"
                )
            )
            if len(monitor.errors) > 1000:
                monitor.errors = monitor.errors[-1000:]



# --- Attach it to root logger so all errors are captured ---
logging.getLogger().addHandler(DashboardLogHandler())

# --- Start monitoring ---
monitor.start_monitoring()


# Flask App
app = Flask(__name__)
CORS(app)




@app.before_request
def skip_local_logs():
    if request.remote_addr == '127.0.0.1':
        # You could also set a flag to not log this request
        import logging
        logging.getLogger('werkzeug').setLevel(logging.ERROR)



@app.route('/')
def dashboard():
    """Serve the main dashboard"""
    return render_template('dashboard.html')

@app.route('/api/health')
def get_health():
    """Get current health status of all services"""
    return jsonify({
        'services': {name: asdict(health) for name, health in monitor.health_status.items()},
        'monitoring': monitor.monitoring,
        'last_update': datetime.now().isoformat()
    })

@app.route('/api/errors')
def get_errors():
    """Get recent errors"""
    limit = request.args.get('limit', 100, type=int)
    severity = request.args.get('severity', None)
    service = request.args.get('service', None)
    
    errors = monitor.errors
    
    if severity:
        errors = [e for e in errors if e.severity == severity]
    
    if service:
        errors = [e for e in errors if e.service_name == service]
    
    # Get most recent errors
    errors = errors[-limit:]
    
    return jsonify([asdict(error) for error in errors])


@app.route('/api/logs')
def get_logs():
    """Get logs from aws_monitor.log file"""
    try:
        limit = request.args.get('limit', 100, type=int)
        level = request.args.get('level', None)
        service = request.args.get('service', None)
        
        logs = []
        
        # Read the log file
        log_file_path = 'aws_monitor.log'
        if os.path.exists(log_file_path):
            with open(log_file_path, 'r') as f:
                lines = f.readlines()
                
            # Parse log lines and convert to structured format
            for line in lines[-limit:]:  # Get last N lines
                try:
                    # Parse log line format: 2024-01-15 10:30:45,123 - service_name - ERROR - filename.py:123 - message
                    parts = line.strip().split(' - ', 4)
                    if len(parts) >= 5:
                        timestamp_str, service_name, log_level, location, message = parts
                        
                        # Parse timestamp
                        timestamp = datetime.strptime(timestamp_str, '%Y-%m-%d %H:%M:%S,%f')
                        
                        # Parse location (filename:line)
                        file_name, line_number = location.split(':') if ':' in location else (location, 0)
                        
                        # Apply filters
                        if level and log_level.upper() != level.upper():
                            continue
                        if service and service_name.lower() != service.lower():
                            continue
                        
                        logs.append({
                            'timestamp': timestamp.isoformat(),
                            'service_name': service_name,
                            'level': log_level,
                            'file_name': file_name,
                            'line_number': int(line_number) if line_number.isdigit() else 0,
                            'message': message,
                            'severity': log_level.lower()
                        })
                        
                except Exception as e:
                    # Skip malformed lines
                    continue
        
        return jsonify(logs)
        
    except Exception as e:
        logger.error(f"Failed to read logs: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/start', methods=['POST'])
def start_monitoring():
    """Start monitoring"""
    monitor.start_monitoring()
    return jsonify({'status': 'started'})

@app.route('/api/stop', methods=['POST'])
def stop_monitoring():
    """Stop monitoring"""
    monitor.stop_monitoring()
    return jsonify({'status': 'stopped'})

@app.route('/api/restart/<service_name>', methods=['POST'])
def restart_service(service_name):
    """Manually restart a service"""
    try:
        data = request.json or {}
        
        if service_name == 'ec2':
            instance_id = data.get('instance_id')
            if instance_id:
                monitor.ec2_client.reboot_instances(InstanceIds=[instance_id])
        elif service_name == 'ecs':
            cluster = data.get('cluster')
            service = data.get('service')
            if cluster and service:
                monitor.restart_ecs_service(service, cluster)
        elif service_name == 'elasticbeanstalk':
            environment = data.get('environment')
            if environment:
                monitor.restart_eb_environment(environment)
        
        return jsonify({'status': 'restart_initiated', 'service': service_name})
    
    except Exception as e:
        monitor.log_error(service_name, f"Manual restart failed: {str(e)}", "error")
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/config', methods=['GET', 'POST'])
def handle_config():
    """Get or update configuration"""
    if request.method == 'GET':
        return jsonify({
            'auto_restart_enabled': monitor.auto_restart_enabled,
            'max_restart_attempts': monitor.max_restart_attempts,
            'monitored_services': list(monitor.monitored_services.keys())
        })
    else:
        data = request.json
        if 'auto_restart_enabled' in data:
            monitor.auto_restart_enabled = data['auto_restart_enabled']
        if 'max_restart_attempts' in data:
            monitor.max_restart_attempts = data['max_restart_attempts']
        
        return jsonify({'status': 'updated'})

if __name__ == '__main__':
    # Start monitoring automatically
    monitor.start_monitoring()
    
    # Run Flask app
    app.run(host='0.0.0.0', port=5000, debug=False)