# Lotto Command Center - Monitoring Stack

This directory contains the Prometheus + Grafana monitoring stack for the Lotto Command Center.

## 🚀 Quick Start

### Prerequisites
- Docker and Docker Compose installed
- Docker daemon running
- Ports 3000, 8081, 9090, 9100 available

### Start Monitoring
```bash
./start_monitoring.sh
```

### Stop Monitoring
```bash
./stop_monitoring.sh
```

## 📊 Services

| Service | Port | URL | Description |
|---------|------|-----|-------------|
| **Prometheus** | 9090 | http://localhost:9090 | Metrics collection and storage |
| **Grafana** | 3001 | http://localhost:3001 | Visualization and dashboards |
| **Node Exporter** | 9100 | http://localhost:9100 | System metrics |
| **cAdvisor** | 8081 | http://localhost:8081 | Container metrics |

## 🔑 Grafana Access

- **URL**: http://localhost:3001
- **Username**: `admin`
- **Password**: `lotto123`

## 📈 Dashboards

### 1. Lotto System Overview
- **URL**: http://localhost:3001/d/lotto-system-overview
- **Features**:
  - CPU Usage
  - Memory Usage
  - Disk Usage
  - Service Status
  - HTTP Request Rate

### 2. Lotto Business Metrics
- **URL**: http://localhost:3001/d/lotto-business-metrics
- **Features**:
  - API Request Rate
  - API Response Time
  - Active Users
  - Subscription Status
  - Database Query Rate

## 🔧 Configuration

### Prometheus Configuration
- **File**: `prometheus/prometheus.yml`
- **Scrape Targets**:
  - Phase 1 Backend (port 6001)
  - API Gateway (port 5001)
  - Frontend (port 8080)
  - System metrics (Node Exporter)
  - Container metrics (cAdvisor)

### Alert Rules
- **File**: `prometheus/rules/lotto_alerts.yml`
- **Alerts**:
  - High CPU Usage (>80%)
  - High Memory Usage (>85%)
  - Low Disk Space (<10%)
  - Service Down
  - High Error Rate (>10%)
  - High Response Time (>2s)

### Grafana Configuration
- **Datasources**: `grafana/provisioning/datasources/`
- **Dashboards**: `grafana/provisioning/dashboards/`
- **Dashboard Files**: `grafana/dashboards/`

## 🐳 Docker Commands

### Start Services
```bash
cd monitoring
docker-compose up -d
```

### Stop Services
```bash
cd monitoring
docker-compose down
```

### View Logs
```bash
cd monitoring
docker-compose logs -f
```

### Restart Services
```bash
cd monitoring
docker-compose restart
```

### Remove Everything
```bash
cd monitoring
docker-compose down -v
docker system prune -f
```

## 📝 Monitoring Integration

### Adding Metrics to Your Services

1. **Install Prometheus Client**:
```bash
pip install prometheus-client
```

2. **Add Metrics Endpoint**:
```python
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

# Define metrics
REQUEST_COUNT = Counter('lotto_http_requests_total', 'Total HTTP requests', ['method', 'endpoint', 'status'])
REQUEST_DURATION = Histogram('lotto_http_request_duration_seconds', 'HTTP request duration')

# Add metrics endpoint
@app.route('/metrics')
def metrics():
    return generate_latest(), 200, {'Content-Type': CONTENT_TYPE_LATEST}
```

3. **Instrument Your Code**:
```python
# Count requests
REQUEST_COUNT.labels(method=request.method, endpoint=request.path, status=response.status_code).inc()

# Measure duration
with REQUEST_DURATION.time():
    # Your code here
    pass
```

## 🔍 Troubleshooting

### Services Not Starting
1. Check Docker daemon is running
2. Check ports are available
3. Check Docker Compose file syntax

### No Metrics Data
1. Verify services are running
2. Check Prometheus targets: http://localhost:9090/targets
3. Verify metrics endpoints are accessible

### Grafana Login Issues
1. Default credentials: admin/lotto123
2. Check Grafana logs: `docker-compose logs grafana`

### Network Issues
1. Services use `host.docker.internal` to access host services
2. Verify host services are accessible from containers
3. Check firewall settings

## 📚 Useful URLs

- **Prometheus Targets**: http://localhost:9090/targets
- **Prometheus Alerts**: http://localhost:9090/alerts
- **Grafana Home**: http://localhost:3000
- **Node Exporter**: http://localhost:9100/metrics
- **cAdvisor**: http://localhost:8081

## 🚨 Alerts

The monitoring stack includes pre-configured alerts for:
- System resource usage
- Service availability
- Error rates
- Response times
- Database connectivity

Alerts are configured in `prometheus/rules/lotto_alerts.yml`.

## 📊 Data Retention

- **Prometheus**: 200 hours (8+ days)
- **Grafana**: Persistent storage
- **Logs**: Container logs only

## 🔄 Updates

To update the monitoring stack:
1. Stop services: `./stop_monitoring.sh`
2. Update configuration files
3. Start services: `./start_monitoring.sh`

## 📞 Support

For issues with the monitoring stack:
1. Check logs: `docker-compose logs -f`
2. Verify service status: `docker-compose ps`
3. Check Prometheus targets: http://localhost:9090/targets
4. Verify Grafana datasources: http://localhost:3000/datasources
