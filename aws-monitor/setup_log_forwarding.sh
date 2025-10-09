#!/bin/bash

echo "=== AWS LOG FORWARDING SETUP ==="
echo ""

# Check if AWS CLI is configured
if ! aws sts get-caller-identity >/dev/null 2>&1; then
    echo "❌ AWS CLI not configured. Please run 'aws configure' first."
    exit 1
fi

echo "✅ AWS CLI configured"

# Install required Python packages
echo "📦 Installing required packages..."
pip install paramiko boto3 flask

# Create log directories
mkdir -p logs/aws
mkdir -p logs/ssh

echo "📁 Created log directories"

# Set up AWS CloudWatch log groups
echo "☁️ Setting up AWS CloudWatch log groups..."
python3 -c "
import boto3
import sys

try:
    logs_client = boto3.client('logs', region_name='us-west-2')
    
    log_groups = [
        '/aws/ec2/thesantris',
        '/aws/elasticbeanstalk/thesantris',
        '/aws/lambda/thesantris'
    ]
    
    for log_group in log_groups:
        try:
            logs_client.create_log_group(logGroupName=log_group)
            print(f'✅ Created log group: {log_group}')
        except logs_client.exceptions.ResourceAlreadyExistsException:
            print(f'ℹ️  Log group already exists: {log_group}')
        except Exception as e:
            print(f'❌ Error creating {log_group}: {e}')
            
except Exception as e:
    print(f'❌ AWS setup failed: {e}')
    sys.exit(1)
"

echo ""
echo "🚀 Log forwarding setup complete!"
echo ""
echo "NEXT STEPS:"
echo "1. Start AWS CloudWatch log forwarder:"
echo "   python3 log_forwarder.py"
echo ""
echo "2. (Optional) Configure SSH forwarder:"
echo "   - Edit ssh_log_forwarder.py with your AWS server details"
echo "   - Start SSH forwarder: python3 ssh_log_forwarder.py"
echo ""
echo "3. Test the endpoints:"
echo "   curl http://localhost:5001/api/aws/logs/status"
echo "   curl http://localhost:5002/api/ssh/logs/status"
echo ""
echo "4. View forwarded logs:"
echo "   curl http://localhost:5001/api/aws/logs/forwarded"
echo "   curl http://localhost:5002/api/ssh/logs/production"

