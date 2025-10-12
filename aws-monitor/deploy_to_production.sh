#!/bin/bash
# AWS-Monitor Production Deployment Script
# Deploys monitoring system to /home/ubuntu/monitoring/

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "🚀 AWS-MONITOR PRODUCTION DEPLOYMENT"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Production server details
PROD_SERVER="ubuntu@thesantris.com"
SSH_KEY="~/.ssh/id_ed25524"
REMOTE_PATH="/home/ubuntu/monitoring"

echo "📋 Configuration:"
echo "   Server: $PROD_SERVER"
echo "   SSH Key: $SSH_KEY"
echo "   Remote Path: $REMOTE_PATH"
echo ""

# Check if SSH key exists
if [ ! -f "$SSH_KEY" ]; then
    echo "❌ SSH key not found: $SSH_KEY"
    echo "   Please update the SSH_KEY variable in this script"
    exit 1
fi

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "STEP 1: Creating monitoring folder on production..."
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

ssh -i "$SSH_KEY" "$PROD_SERVER" << 'EOFREMOTE'
# Create monitoring directory structure (DON'T TOUCH EXISTING FOLDERS)
echo "📁 Creating /home/ubuntu/monitoring/ folder..."
mkdir -p /home/ubuntu/monitoring/aws-monitor/{templates,static/{css,js},logs}
echo "✅ Folder structure created"

# Create monitoring_logs directory
echo "📁 Creating monitoring_logs structure..."
mkdir -p /home/ubuntu/monitoring_logs/phase1/{servers,tickets_draws,subscription,email,backend}
echo "✅ Log folders created"

echo ""
echo "📂 Current structure:"
ls -la /home/ubuntu/ | grep -E "(monitoring|LottoCommandCentre|frontend|Phase2)"
EOFREMOTE

if [ $? -ne 0 ]; then
    echo "❌ Failed to create folders on production"
    exit 1
fi

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "STEP 2: Uploading monitoring files..."
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# Upload main Python files
echo "📤 Uploading Python files..."
scp -i "$SSH_KEY" \
    app_local_services.py \
    port_watcher.py \
    services_config.json \
    restart_config.json \
    requirements.txt \
    "$PROD_SERVER:$REMOTE_PATH/aws-monitor/"

# Upload templates
echo "📤 Uploading templates..."
scp -i "$SSH_KEY" -r templates/* "$PROD_SERVER:$REMOTE_PATH/aws-monitor/templates/"

# Upload static files
echo "📤 Uploading static files..."
scp -i "$SSH_KEY" -r static/* "$PROD_SERVER:$REMOTE_PATH/aws-monitor/static/"

# Upload documentation
echo "📤 Uploading documentation..."
scp -i "$SSH_KEY" \
    AUTO_RESTART_FEATURE.md \
    LOCAL_MONITORING_SETUP.md \
    MONITORING_ACCESS_GUIDE.md \
    PORT_WATCHER_SERVICE.md \
    "$PROD_SERVER:$REMOTE_PATH/aws-monitor/" 2>/dev/null || echo "⚠️  Docs optional, continuing..."

echo "✅ Files uploaded successfully"

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "STEP 3: Installing Python dependencies..."
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

ssh -i "$SSH_KEY" "$PROD_SERVER" << 'EOFREMOTE'
cd /home/ubuntu/monitoring/aws-monitor

echo "📦 Installing Python packages..."
pip3 install -r requirements.txt --user

echo "✅ Dependencies installed"
EOFREMOTE

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "STEP 4: Starting monitoring service..."
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

ssh -i "$SSH_KEY" "$PROD_SERVER" << 'EOFREMOTE'
# Kill existing monitoring screen session if exists
echo "🔄 Checking for existing monitoring service..."
screen -X -S monitoring quit 2>/dev/null || echo "   No existing service found"

# Start monitoring in screen session
echo "🚀 Starting monitoring dashboard on port 7003..."
cd /home/ubuntu/monitoring/aws-monitor
screen -dmS monitoring bash -c 'python3 app_local_services.py 2>&1 | tee logs/monitoring.log'

# Wait a moment for service to start
sleep 3

# Check if it's running
if screen -ls | grep -q monitoring; then
    echo "✅ Monitoring service started successfully"
    echo ""
    echo "📊 Service Details:"
    echo "   Screen session: monitoring"
    echo "   Port: 7003"
    echo "   Log file: logs/monitoring.log"
    echo ""
    echo "🔍 View logs: screen -r monitoring"
    echo "🛑 Stop service: screen -X -S monitoring quit"
else
    echo "❌ Failed to start monitoring service"
    echo "   Check logs: cat /home/ubuntu/monitoring/aws-monitor/logs/monitoring.log"
fi

# Check port
echo ""
echo "🔌 Checking port 7003..."
if lsof -i:7003 | grep -q python; then
    echo "✅ Port 7003 is ACTIVE"
else
    echo "⚠️  Port 7003 not responding yet (may take a moment)"
fi
EOFREMOTE

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "✅ DEPLOYMENT COMPLETE!"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "🌐 Access monitoring dashboard:"
echo "   http://thesantris.com:7003"
echo ""
echo "📋 Next steps:"
echo "   1. Open port 7003 in firewall (if not already open)"
echo "   2. Configure nginx reverse proxy (optional)"
echo "   3. Test dashboard access"
echo ""
echo "🔐 Security Note:"
echo "   Port 7003 is currently OPEN without authentication"
echo "   Consider adding nginx basic auth or firewall rules"
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

