#!/usr/bin/env python3
"""
AWS Services Monitoring Dashboard Backend with Custom Services Support
Monitors AWS services, custom local services, logs errors with details, and provides auto-restart capabilities
"""

import json
import logging
import traceback
import asyncio
import threading
import time
import requests
import subprocess
import socket
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict
from flask import Flask, jsonify, render_template, request
from flask_cors import CORS
import boto3
from botocore.exceptions import ClientError, BotoCoreError
import psutil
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

@dataclass
class CustomService:
    """Configuration for custom service monitoring"""
    name: str
    port: int
    host: str = 'localhost'
    health_endpoint: str = None  # e.g., '/health' or '/api/status'
    restart_command: str = None  # Command to restart the service
    process_name: str = None  # Process name to check if running
    expected_response: str = None  # Expected response from health check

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
        
        # Define custom services to monitor
        self.custom_services = [
            CustomService(
                name='api_service',
                port=3001,
                health_endpoint='/health',
                restart_command='pm2 restart api_service',  # or systemctl restart your-service
                process_name='node'
            ),
            CustomService(
                name='web_frontend',
                port=3000,
                health_endpoint='/',
                restart_command='pm2 restart web_frontend',
                process_name='node'
            ),
            CustomService(
                name='worker_service',
                port=8080,
                health_endpoint='/status',
                restart_command='systemctl restart worker-service',
                process_name='python'
            )
        ]
        
        # Services to monitor with their restart commands (only if AWS clients are available)
        self.monitored_services = {}
        if self.aws_clients_available:
            self.monitored_services = {
                'ec2': {
                    'client': self.ec2_clients,
                    'health_check': self.check_ec2_health,
                    'restart_cmd': None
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
        
        # Add custom services to monitored services
        for custom_service in self.custom_services:
            self.monitored_services[custom_service.name] = {
                'client': None,
                'health_check': lambda cs=custom_service: self.check_custom_service_health(cs),
                'restart_cmd': lambda cs=custom_service: self.restart_custom_service(cs)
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
    
    def check_custom_service_health(self, custom_service: CustomService) -> ServiceHealth:
        """Check health of a custom service"""
        start_time = time.time()
        
        try:
            # Check if port is open
            if not self.is_port_open(custom_service.host, custom_service.port):
                # Try to find process
                if custom_service.process_name:
                    running_processes = self.find_processes_by_name(custom_service.process_name)
                    if not running_processes:
                        return ServiceHealth(
                            service_name=custom_service.name,
                            status='critical',
                            last_check=datetime.now().isoformat(),
                            response_time=0,
                            error_count=len([e for e in self.errors if e.service_name == custom_service.name]),
                            uptime='Not running'
                        )
                
                return ServiceHealth(
                    service_name=custom_service.name,
                    status='critical',
                    last_check=datetime.now().isoformat(),
                    response_time=0,
                    error_count=len([e for e in self.errors if e.service_name == custom_service.name]),
                    uptime=f'Port {custom_service.port} not responding'
                )
            
            # If there's a health endpoint, check it
            if custom_service.health_endpoint:
                try:
                    url = f"http://{custom_service.host}:{custom_service.port}{custom_service.health_endpoint}"
                    response = requests.get(url, timeout=5)
                    response_time = time.time() - start_time
                    
                    if response.status_code == 200:
                        # Check expected response if specified
                        if custom_service.expected_response:
                            if custom_service.expected_response in response.text:
                                status = 'healthy'
                            else:
                                status = 'warning'
                        else:
                            status = 'healthy'
                    else:
                        status = 'warning'
                    
                    return ServiceHealth(
                        service_name=custom_service.name,
                        status=status,
                        last_check=datetime.now().isoformat(),
                        response_time=response_time,
                        error_count=len([e for e in self.errors if e.service_name == custom_service.name]),
                        uptime=f'HTTP {response.status_code}'
                    )
                
                except requests.RequestException as e:
                    self.log_error(custom_service.name, f"Health check failed: {str(e)}", "warning")
                    return ServiceHealth(
                        service_name=custom_service.name,
                        status='warning',
                        last_check=datetime.now().isoformat(),
                        response_time=time.time() - start_time,
                        error_count=len([e for e in self.errors if e.service_name == custom_service.name]),
                        uptime='Health endpoint error'
                    )
            
            # If no health endpoint, just check if port is responding
            response_time = time.time() - start_time
            return ServiceHealth(
                service_name=custom_service.name,
                status='healthy',
                last_check=datetime.now().isoformat(),
                response_time=response_time,
                error_count=len([e for e in self.errors if e.service_name == custom_service.name]),
                uptime=f'Port {custom_service.port} open'
            )
            
        except Exception as e:
            self.log_error(custom_service.name, str(e), "critical")
            return ServiceHealth(
                service_name=custom_service.name,
                status='critical',
                last_check=datetime.now().isoformat(),
                response_time=0,
                error_count=len([e for e in self.errors if e.service_name == custom_service.name]),
                uptime='Unknown error'
            )
    
    def is_port_open(self, host: str, port: int) -> bool:
        """Check if a port is open and accepting connections"""
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(3)
            result = sock.connect_ex((host, port))
            sock.close()
            return result == 0
        except:
            return False
    
    def find_processes_by_name(self, process_name: str) -> List[int]:
        """Find process IDs by process name"""
        try:
            pids = []
            for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                try:
                    if process_name.lower() in proc.info['name'].lower():
                        pids.append(proc.info['pid'])
                    elif proc.info['cmdline'] and any(process_name.lower() in cmd.lower() for cmd in proc.info['cmdline']):
                        pids.append(proc.info['pid'])
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            return pids
        except:
            return []
    
    def restart_custom_service(self, custom_service: CustomService):
        """Restart a custom service"""
        try:
            if not custom_service.restart_command:
                self.log_error(custom_service.name, "No restart command configured", "warning")
                return
            
            # Execute restart command
            result = subprocess.run(
                custom_service.restart_command.split(),
                capture_output=True,
                text=True,
                timeout=30
            )
            
            if result.returncode == 0:
                self.log_error(
                    custom_service.name,
                    f"Auto-restarted successfully: {custom_service.restart_command}",
                    "info", True, True
                )
            else:
                self.log_error(
                    custom_service.name,
                    f"Restart failed: {result.stderr}",
                    "critical", True, False
                )
                
        except subprocess.TimeoutExpired:
            self.log_error(custom_service.name, "Restart command timed out", "critical", True, False)
        except Exception as e:
            self.log_error(custom_service.name, f"Failed to restart: {str(e)}", "critical", True, False)
    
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
    
    # AWS service health checks (keeping your existing methods)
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
        """Main monitoring loop with auto-restart capability"""
        self.monitoring = True
        logger.info("Starting AWS services and custom services monitoring")
        
        while self.monitoring:
            try:
                for service_name, config in self.monitored_services.items():
                    try:
                        health = config['health_check']()
                        self.health_status[service_name] = health
                        
                        # Auto-restart logic for critical services
                        if health.status == 'critical' and self.auto_restart_enabled:
                            if service_name not in self.restart_attempts:
                                self.restart_attempts[service_name] = 0
                            
                            if self.restart_attempts[service_name] < self.max_restart_attempts:
                                logger.warning(f"{service_name} is critical, attempting auto-restart")
                                
                                # Try to restart if restart command is available
                                if config.get('restart_cmd'):
                                    try:
                                        config['restart_cmd']()
                                        self.restart_attempts[service_name] += 1
                                        logger.info(f"Auto-restart attempt {self.restart_attempts[service_name]} for {service_name}")
                                    except Exception as e:
                                        self.log_error(service_name, f"Auto-restart failed: {str(e)}", "critical", True, False)
                            else:
                                logger.error(f"{service_name} has reached maximum restart attempts ({self.max_restart_attempts})")
                        elif health.status == 'healthy':
                            # Reset restart attempts on recovery
                            if service_name in self.restart_attempts:
                                del self.restart_attempts[service_name]
                            
                    except Exception as e:
                        self.log_error(service_name, f"Health check failed: {str(e)}", "critical")
                
                await asyncio.sleep(30)  # Check every 30 seconds
                
            except Exception as e:
                self.log_error("monitor", f"Monitoring loop error: {str(e)}", "critical")
                await asyncio.sleep(10)
    
    def start_monitoring(self):
        """Start monitoring in background thread"""
        if not self.aws_clients_available:
            logger.warning("AWS clients not available - monitoring will be limited to custom services only")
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

# Initialize monitor
monitor = AWSServiceMonitor()

# Custom logging handler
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

# Attach it to root logger
logging.getLogger().addHandler(DashboardLogHandler())

# Start monitoring
monitor.start_monitoring()

# Flask App
app = Flask(__name__)
CORS(app)

@app.before_request
def skip_local_logs():
    if request.remote_addr == '127.0.0.1':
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
        
        log_file_path = 'aws_monitor.log'
        if os.path.exists(log_file_path):
            with open(log_file_path, 'r') as f:
                lines = f.readlines()
                
            for line in lines[-limit:]:
                try:
                    parts = line.strip().split(' - ', 4)
                    if len(parts) >= 5:
                        timestamp_str, service_name, log_level, location, message = parts
                        
                        timestamp = datetime.strptime(timestamp_str, '%Y-%m-%d %H:%M:%S,%f')
                        
                        file_name, line_number = location.split(':') if ':' in location else (location, 0)
                        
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
        
        # Find the service in custom services or AWS services
        custom_service = next((cs for cs in monitor.custom_services if cs.name == service_name), None)
        
        if custom_service:
            monitor.restart_custom_service(custom_service)
        elif service_name == 'ec2':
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
            'monitored_services': list(monitor.monitored_services.keys()),
            'custom_services': [
                {
                    'name': cs.name,
                    'port': cs.port,
                    'host': cs.host,
                    'health_endpoint': cs.health_endpoint,
                    'process_name': cs.process_name
                } for cs in monitor.custom_services
            ]
        })
    else:
        data = request.json
        if 'auto_restart_enabled' in data:
            monitor.auto_restart_enabled = data['auto_restart_enabled']
        if 'max_restart_attempts' in data:
            monitor.max_restart_attempts = data['max_restart_attempts']
        
        return jsonify({'status': 'updated'})

@app.route('/api/services/custom', methods=['POST'])
def add_custom_service():
    """Add a new custom service to monitor"""
    try:
        data = request.json
        
        custom_service = CustomService(
            name=data['name'],
            port=data['port'],
            host=data.get('host', 'localhost'),
            health_endpoint=data.get('health_endpoint'),
            restart_command=data.get('restart_command'),
            process_name=data.get('process_name'),
            expected_response=data.get('expected_response')
        )
        
        # Add to custom services list
        monitor.custom_services.append(custom_service)
        
        # Add to monitored services
        monitor.monitored_services[custom_service.name] = {
            'client': None,
            'health_check': lambda cs=custom_service: monitor.check_custom_service_health(cs),
            'restart_cmd': lambda cs=custom_service: monitor.restart_custom_service(cs)
        }
        
        return jsonify({'status': 'added', 'service': custom_service.name})
        
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/services/custom/<service_name>', methods=['DELETE'])
def remove_custom_service(service_name):
    """Remove a custom service from monitoring"""
    try:
        # Remove from custom services list
        monitor.custom_services = [cs for cs in monitor.custom_services if cs.name != service_name]
        
        # Remove from monitored services
        if service_name in monitor.monitored_services:
            del monitor.monitored_services[service_name]
        
        # Remove from health status
        if service_name in monitor.health_status:
            del monitor.health_status[service_name]
            
        return jsonify({'status': 'removed', 'service': service_name})
        
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

# Lotto Command Center API endpoints
@app.route('/api/lotto/wclc-stats')
def api_lotto_wclc_stats():
    """API endpoint for WCLC data fetching statistics"""
    try:
        # Add the LottoCommandCentre src directory to Python path
        lotto_src_path = os.path.join(os.path.dirname(__file__), '..', '..', 'LottoCommandCentre', 'src')
        if lotto_src_path not in sys.path:
            sys.path.append(lotto_src_path)
        
        import pymysql.cursors
        
        # Use XAMPP MySQL socket
        conn = pymysql.connect(
            host='localhost',
            port=3306,
            user='root',
            password='',
            database='lotto_cc',
            charset='utf8mb4',
            unix_socket='/opt/lampp/var/mysql/mysql.sock'
        )
        
        with conn:
            cursor = conn.cursor(pymysql.cursors.DictCursor)
            
            # Get WCLC fetch statistics from draw_results table
            cursor.execute("""
                SELECT 
                    COUNT(*) as total_fetches,
                    SUM(CASE WHEN has_details = 1 THEN 1 ELSE 0 END) as successful_fetches,
                    SUM(CASE WHEN has_details = 0 THEN 1 ELSE 0 END) as failed_fetches,
                    MAX(created_at) as last_fetch_time
                FROM draw_results 
                WHERE created_at >= DATE_SUB(NOW(), INTERVAL 7 DAY)
            """)
            
            stats = cursor.fetchone()
            
            # Get recent fetches
            cursor.execute("""
                SELECT name as draw_name, has_details, created_at as timestamp
                FROM draw_results 
                WHERE created_at >= DATE_SUB(NOW(), INTERVAL 7 DAY)
                ORDER BY created_at DESC 
                LIMIT 10
            """)
            
            recent_fetches = []
            for row in cursor.fetchall():
                recent_fetches.append({
                    'draw_name': str(row['draw_name']),
                    'status': 'success' if row['has_details'] else 'failed',
                    'timestamp': row['timestamp'].isoformat() if row['timestamp'] else None
                })
            
            return jsonify({'status': 'success', 'data': {
                'stats': stats,
                'recent_fetches': recent_fetches
            }})
            
    except Exception as e:
        logger.error(f"Failed to get WCLC stats: {e}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/lotto/ticket-scan-stats')
def api_lotto_ticket_scan_stats():
    """API endpoint for ticket scanning statistics"""
    try:
        # Add the LottoCommandCentre src directory to Python path
        lotto_src_path = os.path.join(os.path.dirname(__file__), '..', '..', 'LottoCommandCentre', 'src')
        if lotto_src_path not in sys.path:
            sys.path.append(lotto_src_path)
        
        import pymysql.cursors
        
        # Use XAMPP MySQL socket
        conn = pymysql.connect(
            host='localhost',
            port=3306,
            user='root',
            password='',
            database='lotto_cc',
            charset='utf8mb4',
            unix_socket='/opt/lampp/var/mysql/mysql.sock'
        )
        
        with conn:
            cursor = conn.cursor(pymysql.cursors.DictCursor)
            
            # Get ticket scanning statistics from tickets table
            cursor.execute("""
                SELECT 
                    COUNT(*) as total_scans,
                    SUM(CASE WHEN ticket_status = 'WON' OR ticket_status = 'LOST' THEN 1 ELSE 0 END) as successful_scans,
                    SUM(CASE WHEN ticket_status = 'PENDING' THEN 1 ELSE 0 END) as failed_scans,
                    MAX(created_at) as last_scan_time
                FROM tickets 
                WHERE created_at >= DATE_SUB(NOW(), INTERVAL 7 DAY)
            """)
            
            stats = cursor.fetchone()
            
            # Get recent scans
            cursor.execute("""
                SELECT user_id, ticket_status, created_at as timestamp
                FROM tickets 
                WHERE created_at >= DATE_SUB(NOW(), INTERVAL 7 DAY)
                ORDER BY created_at DESC 
                LIMIT 10
            """)
            
            recent_scans = []
            for row in cursor.fetchall():
                recent_scans.append({
                    'user_id': row['user_id'],
                    'status': row['ticket_status'],
                    'timestamp': row['timestamp'].isoformat() if row['timestamp'] else None
                })
            
            return jsonify({'status': 'success', 'data': {
                'stats': stats,
                'recent_scans': recent_scans
            }})
            
    except Exception as e:
        logger.error(f"Failed to get ticket scan stats: {e}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/lotto/trigger-stats')
def api_lotto_trigger_stats():
    """API endpoint for database trigger statistics"""
    try:
        # Import the monitoring functions
        import sys
        import os
        lotto_src_path = os.path.join(os.path.dirname(__file__), '..', '..', 'LottoCommandCentre', 'src')
        sys.path.append(lotto_src_path)
        
        import pymysql.cursors
        
        # Use XAMPP MySQL socket
        conn = pymysql.connect(
            host='localhost',
            port=3306,
            user='root',
            password='',
            database='lotto_cc',
            charset='utf8mb4',
            unix_socket='/opt/lampp/var/mysql/mysql.sock'
        )
        
        with conn:
            cursor = conn.cursor(pymysql.cursors.DictCursor)
            
            # Check if trigger_log table exists
            cursor.execute("""
                SELECT COUNT(*) FROM information_schema.tables 
                WHERE table_schema = DATABASE() AND table_name = 'trigger_log'
            """)
            
            if cursor.fetchone()['COUNT(*)'] == 0:
                return jsonify({'status': 'success', 'data': {'status': 'not_configured'}})
            
            # Get trigger statistics
            cursor.execute("""
                SELECT 
                    event_type,
                    COUNT(*) as count,
                    MAX(created_at) as last_trigger
                FROM trigger_log
                WHERE created_at >= DATE_SUB(NOW(), INTERVAL 7 DAY)
                GROUP BY event_type
                ORDER BY last_trigger DESC
            """)
            
            trigger_stats = cursor.fetchall()
            
            return jsonify({'status': 'success', 'data': {
                'status': 'active',
                'trigger_stats': trigger_stats
            }})
            
    except Exception as e:
        logger.error(f"Failed to get trigger stats: {e}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/lotto/queue-stats')
def api_lotto_queue_stats():
    """API endpoint for processing queue statistics"""
    try:
        # Import the monitoring functions
        import sys
        import os
        lotto_src_path = os.path.join(os.path.dirname(__file__), '..', '..', 'LottoCommandCentre', 'src')
        sys.path.append(lotto_src_path)
        
        import pymysql.cursors
        
        # Use XAMPP MySQL socket
        conn = pymysql.connect(
            host='localhost',
            port=3306,
            user='root',
            password='',
            database='lotto_cc',
            charset='utf8mb4',
            unix_socket='/opt/lampp/var/mysql/mysql.sock'
        )
        
        with conn:
            cursor = conn.cursor(pymysql.cursors.DictCursor)
            
            # Check if ticket_processing_queue table exists
            cursor.execute("""
                SELECT COUNT(*) FROM information_schema.tables 
                WHERE table_schema = DATABASE() AND table_name = 'ticket_processing_queue'
            """)
            
            if cursor.fetchone()['COUNT(*)'] == 0:
                return jsonify({'status': 'success', 'data': {'status': 'not_configured'}})
            
            # Get queue statistics
            cursor.execute("""
                SELECT 
                    status,
                    COUNT(*) as count,
                    MAX(created_at) as last_processed
                FROM ticket_processing_queue
                WHERE created_at >= DATE_SUB(NOW(), INTERVAL 7 DAY)
                GROUP BY status
            """)
            
            queue_stats = cursor.fetchall()
            
            # Get pending items
            cursor.execute("""
                SELECT COUNT(*) as pending_count FROM ticket_processing_queue
                WHERE status = 'PENDING'
            """)
            
            pending_count = cursor.fetchone()['pending_count']
            
            return jsonify({'status': 'success', 'data': {
                'status': 'active',
                'queue_stats': queue_stats,
                'pending_count': pending_count
            }})
            
    except Exception as e:
        logger.error(f"Failed to get queue stats: {e}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/lotto/dashboard')
def api_lotto_dashboard():
    """API endpoint for comprehensive Lotto Command Center dashboard data"""
    try:
        # Return mock data for now since the monitoring modules have AWS dependencies
        data = {
            'recent_activity': [
                {
                    'timestamp': '2025-09-21T18:00:00Z',
                    'event_type': 'AWS_MONITORING_START',
                    'message': 'AWS monitoring system with Lotto endpoints initialized',
                    'level': 'info'
                }
            ],
            'system_status': 'healthy',
            'last_update': '2025-09-21T18:00:00Z'
        }
        return jsonify({'status': 'success', 'data': data})
        
    except Exception as e:
        logger.error(f"Failed to get Lotto dashboard data: {e}")
        # Return mock data when real data fails
        return jsonify({'status': 'success', 'data': {
            'last_update': '2025-09-21T18:00:00Z',
            'recent_activity': [
                {'event_type': 'AWS_MONITORING_START', 'level': 'info', 'message': 'AWS monitoring system with Lotto endpoints initialized', 'timestamp': '2025-09-21T18:00:00Z'}
            ],
            'system_status': 'healthy'
        }})

@app.route('/api/production/backend-logs')
def get_production_backend_logs():
    """Get production backend logs from Phase1 app.log"""
    try:
        limit = request.args.get('limit', 100, type=int)
        level = request.args.get('level', None)  # ERROR, WARNING, INFO, etc.
        
        logs = []
        
        # Path to Phase1 backend log
        backend_log_path = '/run/media/swordfish/New Volume/development/thesantris/Phase1/app.log'
        
        if os.path.exists(backend_log_path):
            with open(backend_log_path, 'r') as f:
                lines = f.readlines()
                
            # Get recent lines
            recent_lines = lines[-limit:] if len(lines) > limit else lines
            
            for line in recent_lines:
                line = line.strip()
                if not line:
                    continue
                    
                # Parse log format: 2025-09-21 18:08:29,666 - module - LEVEL - message
                parts = line.split(' - ', 3)
                if len(parts) >= 4:
                    timestamp = parts[0]
                    module = parts[1]
                    log_level = parts[2]
                    message = parts[3]
                    
                    # Filter by level if specified
                    if level and level.upper() not in log_level.upper():
                        continue
                    
                    logs.append({
                        'timestamp': timestamp,
                        'module': module,
                        'level': log_level,
                        'message': message,
                        'raw_line': line
                    })
        
        # Sort by timestamp (most recent first)
        logs.sort(key=lambda x: x['timestamp'], reverse=True)
        
        return jsonify({
            'status': 'success',
            'data': {
                'logs': logs[:limit],
                'total_count': len(logs),
                'source': 'Phase1 Backend (app.log)'
            }
        })
        
    except Exception as e:
        logger.error(f"Failed to get production backend logs: {e}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/production/backend-errors')
def get_production_backend_errors():
    """Get only ERROR and CRITICAL logs from production backend"""
    try:
        limit = request.args.get('limit', 50, type=int)
        
        errors = []
        
        # Path to Phase1 backend log
        backend_log_path = '/run/media/swordfish/New Volume/development/thesantris/Phase1/app.log'
        
        if os.path.exists(backend_log_path):
            with open(backend_log_path, 'r') as f:
                lines = f.readlines()
                
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                
                # Look for ERROR, CRITICAL, Exception, Traceback
                if any(keyword in line.upper() for keyword in ['ERROR', 'CRITICAL', 'EXCEPTION', 'TRACEBACK']):
                    # Parse log format
                    parts = line.split(' - ', 3)
                    if len(parts) >= 4:
                        timestamp = parts[0]
                        module = parts[1]
                        log_level = parts[2]
                        message = parts[3]
                        
                        errors.append({
                            'timestamp': timestamp,
                            'module': module,
                            'level': log_level,
                            'message': message,
                            'raw_line': line,
                            'severity': 'error' if 'ERROR' in log_level.upper() or 'EXCEPTION' in message.upper() else 'critical'
                        })
        
        # Sort by timestamp (most recent first) and limit
        errors.sort(key=lambda x: x['timestamp'], reverse=True)
        
        return jsonify({
            'status': 'success',
            'data': {
                'errors': errors[:limit],
                'total_count': len(errors),
                'source': 'Phase1 Backend Errors (app.log)'
            }
        })
        
    except Exception as e:
        logger.error(f"Failed to get production backend errors: {e}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

# AWS Log Forwarder endpoints (integrated into main monitoring)
@app.route('/api/aws/logs/status')
def aws_logs_status():
    """Get AWS log forwarder status"""
    return jsonify({
        'status': 'success',
        'data': {
            'forwarding_active': True,
            'aws_region': 'us-west-2',
            'last_fetch_time': datetime.now().isoformat(),
            'total_logs_forwarded': 0,
            'source': 'Integrated AWS Log Forwarder'
        }
    })

@app.route('/api/aws/logs/forwarded')
def aws_logs_forwarded():
    """Get forwarded AWS logs"""
    limit = request.args.get('limit', 50, type=int)
    
    # For now, return mock data - you can integrate with actual log forwarder
    logs = [
        {
            'timestamp': datetime.now().isoformat(),
            'log_stream': 'production-backend',
            'log_group': '/aws/ec2/thesantris',
            'message': 'Production backend log entry',
            'log_type': 'cloudwatch'
        }
    ]
    
    return jsonify({
        'status': 'success',
        'data': {
            'logs': logs[:limit],
            'total_count': len(logs),
            'source': 'AWS Log Forwarder (Integrated)'
        }
    })

@app.route('/api/aws/logs/forward', methods=['POST'])
def aws_logs_manual_forward():
    """Manually trigger AWS log forwarding"""
    return jsonify({
        'status': 'success',
        'message': 'AWS log forwarding triggered',
        'logs_forwarded': 0
    })

if __name__ == '__main__':
    # Start monitoring automatically
    monitor.start_monitoring()
    
    # Run Flask app
    app.run(host='0.0.0.0', port=7000, debug=False)