#!/bin/bash

# Lotto Command Center - Monitoring Stack Shutdown Script
# This script stops Prometheus + Grafana monitoring stack

echo "🛑 Stopping Lotto Command Center Monitoring Stack..."
echo "=================================================="

# Check if we're in the monitoring directory
if [ ! -f "docker-compose.yml" ]; then
    echo "❌ docker-compose.yml not found. Please run this script from the monitoring directory."
    exit 1
fi

# Stop services
echo "🐳 Stopping Docker containers..."
docker-compose down

# Wait for services to stop
echo "⏳ Waiting for services to stop..."
sleep 5

# Check service status
echo "🔍 Checking service status..."
docker-compose ps

# Clean up (optional)
read -p "🗑️  Do you want to remove volumes and data? (y/N): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "🗑️  Removing volumes and data..."
    docker-compose down -v
    docker system prune -f
    echo "✅ Volumes and data removed"
else
    echo "📦 Volumes and data preserved"
fi

echo ""
echo "✅ Monitoring Stack Stopped Successfully!"
echo "=================================================="
echo "📊 All monitoring services have been stopped."
echo ""
echo "🚀 To start monitoring again:"
echo "   ./start_monitoring.sh"
echo ""
echo "📝 To view logs:"
echo "   docker-compose logs -f"
echo ""
echo "🔧 To restart services:"
echo "   docker-compose restart"
echo ""
echo "✅ Shutdown complete!"
