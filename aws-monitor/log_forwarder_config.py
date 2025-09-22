"""
Log Forwarder Configuration
"""

# AWS Configuration
AWS_CONFIG = {
    'region': 'us-west-2',
    'log_groups': [
        '/aws/ec2/thesantris',
        '/aws/elasticbeanstalk/thesantris',
        '/aws/lambda/thesantris',
        '/var/log/thesantris/app.log'
    ],
    'forward_interval': 60,  # seconds
}

# SSH Configuration (for direct server access)
SSH_CONFIG = {
    'hostname': 'your-aws-server.com',  # Replace with actual AWS server hostname
    'username': 'ubuntu',  # Replace with actual username
    'key_file': '/path/to/your/aws-key.pem',  # Replace with actual key file path
    'log_paths': [
        '/var/log/thesantris/app.log',
        '/var/log/nginx/access.log',
        '/var/log/nginx/error.log',
        '/var/log/syslog'
    ]
}

# Production Backend URLs
PRODUCTION_URLS = {
    'backend': 'https://www.thesantris.com/p1',
    'frontend': 'https://www.thesantris.com',
    'health_endpoint': '/health',
    'api_endpoints': [
        '/p1/health',
        '/p1/notifications/poll',
        '/p1/users/profile'
    ]
}

# Log Forwarding Methods
FORWARDING_METHODS = {
    'cloudwatch': {
        'enabled': True,
        'port': 5003,
        'description': 'AWS CloudWatch Logs → Local'
    },
    'ssh': {
        'enabled': False,  # Set to True when SSH is configured
        'port': 5002,
        'description': 'SSH → Local (Real-time)'
    },
    'api_monitoring': {
        'enabled': True,
        'port': 5000,
        'description': 'Production API Health Monitoring'
    }
}

# Log Parsing Rules
LOG_PARSING_RULES = {
    'error_keywords': ['ERROR', 'CRITICAL', 'EXCEPTION', 'TRACEBACK', 'FAILED'],
    'warning_keywords': ['WARNING', 'WARN', 'DEPRECATED'],
    'info_keywords': ['INFO', 'STARTED', 'STOPPED', 'HEALTHY'],
    'timestamp_format': '%Y-%m-%d %H:%M:%S,%f'
}

# Monitoring Endpoints
MONITORING_ENDPOINTS = {
    'aws_logs': 'http://localhost:5003/api/aws/logs/forwarded',
    'ssh_logs': 'http://localhost:5002/api/ssh/logs/production',
    'production_health': 'http://localhost:5000/api/health',
    'production_errors': 'http://localhost:5000/api/production/backend-errors'
}
