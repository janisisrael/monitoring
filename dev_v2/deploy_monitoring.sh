#!/bin/bash

echo "╔══════════════════════════════════════════════════════════════════╗"
echo "║          🚀 DEPLOYING MONITORING TO AWS                          ║"
echo "╚══════════════════════════════════════════════════════════════════╝"
echo ""

SERVER="ubuntu@thesantris.com"
SSH_KEY="~/.ssh/id_ed25524"
REMOTE_DIR="/home/ubuntu/monitoring"

echo "📋 Pre-flight Check:"
echo "─────────────────────────────────────────────────────────────────"
echo "  Server: $SERVER"
echo "  SSH Key: $SSH_KEY"
echo "  Remote Dir: $REMOTE_DIR"
echo ""

# Check if SSH key exists
if [ ! -f ~/.ssh/id_ed25524 ]; then
    echo "❌ SSH key not found at ~/.ssh/id_ed25524"
    echo "   Copy from: ./ssh_keys/id_ed25524"
    exit 1
fi

echo "✅ SSH key found"
echo ""

# Test SSH connection
echo "🔌 Testing SSH connection..."
if ! ssh -i $SSH_KEY -o ConnectTimeout=5 $SERVER "echo 'Connection OK'" > /dev/null 2>&1; then
    echo "❌ Cannot connect to server"
    echo "   Check your internet connection and SSH key"
    exit 1
fi
echo "✅ SSH connection successful"
echo ""

# Create remote directory
echo "📁 Creating remote directory..."
ssh -i $SSH_KEY $SERVER "mkdir -p $REMOTE_DIR"
echo "✅ Remote directory ready"
echo ""

# Upload files
echo "📤 Uploading monitoring files..."
echo "─────────────────────────────────────────────────────────────────"

FILES_TO_UPLOAD=(
    "app_local_services.py"
    "port_watcher.py"
    "services_config.json"
    "restart_config.json"
    "requirements.txt"
)

DIRS_TO_UPLOAD=(
    "templates"
    "static"
)

for file in "${FILES_TO_UPLOAD[@]}"; do
    if [ -f "$file" ]; then
        echo "  📄 Uploading $file..."
        scp -i $SSH_KEY "$file" "$SERVER:$REMOTE_DIR/"
    else
        echo "  ⚠️  Warning: $file not found, skipping..."
    fi
done

for dir in "${DIRS_TO_UPLOAD[@]}"; do
    if [ -d "$dir" ]; then
        echo "  📁 Uploading $dir/..."
        scp -i $SSH_KEY -r "$dir" "$SERVER:$REMOTE_DIR/"
    else
        echo "  ⚠️  Warning: $dir not found, skipping..."
    fi
done

echo "✅ Files uploaded"
echo ""

# Create requirements.txt if it doesn't exist
echo "📦 Checking dependencies..."
ssh -i $SSH_KEY $SERVER "bash -s" << 'EOFREMOTE'
cd /home/ubuntu/monitoring

# Create requirements.txt if not exists
if [ ! -f requirements.txt ]; then
    cat > requirements.txt << 'EOFREQ'
Flask==2.3.0
requests==2.31.0
EOFREQ
    echo "✅ Created requirements.txt"
fi

# Install dependencies
if command -v python3 &> /dev/null; then
    echo "📦 Installing Python dependencies..."
    python3 -m pip install --user -r requirements.txt > /dev/null 2>&1
    echo "✅ Dependencies installed"
else
    echo "❌ Python3 not found on server"
    exit 1
fi
EOFREMOTE

echo ""

# Update restart_config.json with production paths
echo "⚙️  Updating configuration for production..."
ssh -i $SSH_KEY $SERVER "bash -s" << 'EOFCONFIG'
cd /home/ubuntu/monitoring

# Update restart_config.json with correct paths
cat > restart_config.json << 'EOFJSON'
{
    "auto_restart_enabled": false,
    "max_restart_attempts": 3,
    "restart_commands": {
        "API Gateway": {
            "kill_pattern": "api_gateway.py",
            "start_command": "cd /home/ubuntu/LottoCommandCentre/src && nohup python3 api_gateway.py > /tmp/api_gateway.log 2>&1 &"
        },
        "Phase1 Backend": {
            "kill_pattern": "main.py",
            "start_command": "cd /home/ubuntu/LottoCommandCentre/src && nohup python3 main.py > /tmp/phase1.log 2>&1 &"
        },
        "Phase2 Backend": {
            "kill_pattern": "phase2",
            "start_command": "cd /home/ubuntu/Phase2 && nohup python3 main.py > /tmp/phase2.log 2>&1 &"
        },
        "Prediction Scheduler": {
            "kill_pattern": "prediction_scheduler.py",
            "start_command": "cd /home/ubuntu/LottoCommandCentre/src && nohup python3 prediction_scheduler.py > /tmp/prediction.log 2>&1 &"
        }
    }
}
EOFJSON

echo "✅ Configuration updated"
EOFCONFIG

echo ""

# Start services
echo "🚀 Starting monitoring services..."
echo "─────────────────────────────────────────────────────────────────"

ssh -i $SSH_KEY $SERVER "bash -s" << 'EOFSTART'
cd /home/ubuntu/monitoring

# Kill existing monitoring processes
pkill -f port_watcher.py 2>/dev/null
pkill -f app_local_services.py 2>/dev/null
sleep 2

# Start Port Watcher
echo "  🔌 Starting Port Watcher (7004)..."
nohup python3 port_watcher.py > /tmp/port_watcher.log 2>&1 &
sleep 3

# Start Dashboard
echo "  📊 Starting Dashboard (7003)..."
nohup python3 app_local_services.py > /tmp/dashboard.log 2>&1 &
sleep 3

# Check if services are running
if pgrep -f port_watcher.py > /dev/null; then
    echo "  ✅ Port Watcher is running"
else
    echo "  ❌ Port Watcher failed to start"
fi

if pgrep -f app_local_services.py > /dev/null; then
    echo "  ✅ Dashboard is running"
else
    echo "  ❌ Dashboard failed to start"
fi
EOFSTART

echo ""
echo "═══════════════════════════════════════════════════════════════════"
echo "✅ DEPLOYMENT COMPLETE!"
echo "═══════════════════════════════════════════════════════════════════"
echo ""
echo "📊 Services Status:"
echo "─────────────────────────────────────────────────────────────────"
ssh -i $SSH_KEY $SERVER "bash -s" << 'EOFSTATUS'
if pgrep -f port_watcher.py > /dev/null; then
    echo "  ✅ Port Watcher (7004): Running"
else
    echo "  ❌ Port Watcher (7004): Not running"
fi

if pgrep -f app_local_services.py > /dev/null; then
    echo "  ✅ Dashboard (7003): Running"
else
    echo "  ❌ Dashboard (7003): Not running"
fi
EOFSTATUS

echo ""
echo "🌐 Access Dashboard:"
echo "─────────────────────────────────────────────────────────────────"
echo "  1. Create SSH tunnel:"
echo "     ssh -i ~/.ssh/id_ed25524 -L 7003:localhost:7003 $SERVER"
echo ""
echo "  2. Open browser:"
echo "     http://localhost:7003"
echo ""
echo "📝 View Logs:"
echo "─────────────────────────────────────────────────────────────────"
echo "  ssh -i ~/.ssh/id_ed25524 $SERVER"
echo "  tail -f /tmp/port_watcher.log"
echo "  tail -f /tmp/dashboard.log"
echo ""
echo "🎯 Next Steps:"
echo "─────────────────────────────────────────────────────────────────"
echo "  1. Test SSH tunnel access"
echo "  2. Verify all services are being monitored"
echo "  3. Enable auto-restart if desired"
echo "  4. Tomorrow: Set up subdomain (see MONITORING_ACCESS_GUIDE.md)"
echo ""
echo "✅ Monitoring system is live! 🚀"
