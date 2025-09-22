#!/bin/bash

# Lotto Command Center - Monitoring Stack Startup Script
# This script starts Prometheus + Grafana monitoring stack

echo "🚀 Starting Lotto Command Center Monitoring Stack..."
echo "=================================================="

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    echo "❌ Docker is not installed. Please install Docker first."
    echo "   Visit: https://docs.docker.com/get-docker/"
    exit 1
fi

# Check if Docker Compose is installed
if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose is not installed. Please install Docker Compose first."
    echo "   Visit: https://docs.docker.com/compose/install/"
    exit 1
fi

# Check if Docker daemon is running
if ! docker info &> /dev/null; then
    echo "❌ Docker daemon is not running. Please start Docker first."
    exit 1
fi

# Create necessary directories
echo "📁 Creating monitoring directories..."
mkdir -p monitoring/prometheus/rules
mkdir -p monitoring/grafana/provisioning/datasources
mkdir -p monitoring/grafana/provisioning/dashboards
mkdir -p monitoring/grafana/dashboards

# Set proper permissions
chmod 755 monitoring/prometheus/rules
chmod 755 monitoring/grafana/provisioning/datasources
chmod 755 monitoring/grafana/provisioning/dashboards
chmod 755 monitoring/grafana/dashboards

echo "✅ Directories created successfully"

# Start monitoring stack
echo "🐳 Starting Docker containers..."
cd monitoring

# Start services
docker-compose up -d

# Wait for services to start
echo "⏳ Waiting for services to start..."
sleep 10

# Check service status
echo "🔍 Checking service status..."
docker-compose ps

# Test service connectivity
echo "🧪 Testing service connectivity..."

# Test Prometheus
if curl -s http://localhost:9090 > /dev/null; then
    echo "✅ Prometheus is running on http://localhost:9090"
else
    echo "❌ Prometheus is not responding"
fi

# Test Grafana
if curl -s http://localhost:3001 > /dev/null; then
    echo "✅ Grafana is running on http://localhost:3001"
else
    echo "❌ Grafana is not responding"
fi

# Test Node Exporter
if curl -s http://localhost:9100 > /dev/null; then
    echo "✅ Node Exporter is running on http://localhost:9100"
else
    echo "❌ Node Exporter is not responding"
fi

# Test cAdvisor
if curl -s http://localhost:8081 > /dev/null; then
    echo "✅ cAdvisor is running on http://localhost:8081"
else
    echo "❌ cAdvisor is not responding"
fi

echo ""
echo "🎉 Monitoring Stack Started Successfully!"
echo "=================================================="
echo "📊 Service URLs:"
echo "   Prometheus:    http://localhost:9090"
echo "   Grafana:       http://localhost:3001"
echo "   Node Exporter: http://localhost:9100"
echo "   cAdvisor:      http://localhost:8081"
echo ""
echo "🔑 Grafana Login:"
echo "   Username: admin"
echo "   Password: lotto123"
echo ""
echo "📈 Dashboards Available:"
echo "   - Lotto System Overview"
echo "   - Lotto Business Metrics"
echo ""
echo "🛑 To stop monitoring stack:"
echo "   cd monitoring && docker-compose down"
echo ""
echo "📝 To view logs:"
echo "   cd monitoring && docker-compose logs -f"
echo ""
echo "🔧 To restart services:"
echo "   cd monitoring && docker-compose restart"
echo ""
echo "✅ Monitoring setup complete!"
