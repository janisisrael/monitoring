# 🔍 Port Watcher Service

## Overview

A dedicated microservice that monitors all application ports every 40 seconds and provides a simple API for querying port status.

**Port:** 7004  
**Check Interval:** 40 seconds  
**Type:** Standalone Flask API

---

## Monitored Services

| Service | Port | Type |
|---------|------|------|
| Frontend (Vue.js) | 8080 | Web |
| API Gateway | 5001 | API |
| Phase1 Backend | 6001 | API |
| Phase2 Backend | 6002 | API |
| Prediction Scheduler | 7000 | Service |
| Email Service | 7001 | Service |
| Notification Service | 7002 | Service |
| Monitoring Dashboard | 7003 | Service |
| MySQL Database | 3306 | Database |
| Redis Cache | 6379 | Cache |

**Total:** 10 services

---

## API Endpoints

### 1. Service Info
```http
GET /
```

**Response:**
```json
{
  "service": "Port Watcher",
  "version": "1.0",
  "port": 7004,
  "status": "running",
  "monitoring": 10,
  "interval": 40
}
```

### 2. Health Check
```http
GET /health
```

**Response:**
```json
{
  "status": "healthy",
  "service": "port_watcher",
  "timestamp": "2025-10-09T04:19:01.162400Z"
}
```

### 3. All Port Statuses
```http
GET /api/ports
```

**Response:**
```json
{
  "timestamp": "2025-10-09T04:18:49.900652Z",
  "check_count": 1,
  "interval": 40,
  "services": {
    "Frontend (Vue.js)": {
      "name": "Frontend (Vue.js)",
      "port": 8080,
      "host": "localhost",
      "status": "UP",
      "is_up": true,
      "timestamp": "2025-10-09T04:18:49.900652Z"
    },
    ...
  }
}
```

### 4. Summary
```http
GET /api/ports/summary
```

**Response:**
```json
{
  "timestamp": "2025-10-09T04:18:49.900652Z",
  "total": 10,
  "up": 6,
  "down": 4,
  "up_services": ["Frontend (Vue.js)", "API Gateway", ...],
  "down_services": ["Phase2 Backend", "Prediction Scheduler", ...],
  "check_count": 1
}
```

### 5. Specific Service
```http
GET /api/ports/<service_name>
```

**Example:**
```http
GET /api/ports/API%20Gateway
```

**Response:**
```json
{
  "name": "API Gateway",
  "port": 5001,
  "host": "localhost",
  "status": "UP",
  "is_up": true,
  "timestamp": "2025-10-09T04:18:49.900652Z"
}
```

---

## Running the Service

### Start
```bash
cd monitoring/aws-monitor
source venv/bin/activate
python3 port_watcher.py &
```

### Run in Background (Production)
```bash
nohup python3 port_watcher.py > /tmp/port_watcher.log 2>&1 &
```

### Check Status
```bash
curl http://localhost:7004/health
```

### Stop
```bash
pkill -f port_watcher.py
```

---

## Log File

**Location:** `port_watcher.log`

**Sample Output:**
```
2025-10-08 22:18:49,901 - INFO - ✅ Frontend (Vue.js)              (Port 8080) - UP
2025-10-08 22:18:49,901 - INFO - ✅ API Gateway                    (Port 5001) - UP
2025-10-08 22:18:49,902 - INFO - ❌ Phase2 Backend                 (Port 6002) - DOWN
2025-10-08 22:18:49,903 - INFO - 📊 Summary: 6 UP, 4 DOWN
2025-10-08 22:18:49,903 - WARNING - ⚠️ Services DOWN: Phase2 Backend, Prediction Scheduler
```

---

## Features

✅ **Simple & Lightweight** - Minimal dependencies  
✅ **Fast** - Socket-based port checking  
✅ **RESTful API** - Easy integration  
✅ **Background Monitoring** - Runs every 40 seconds  
✅ **Detailed Logging** - Human-readable logs  
✅ **CORS Enabled** - Can be called from anywhere  
✅ **Health Endpoint** - For monitoring the monitor  

---

## Use Cases

1. **Integration with Main Dashboard** - Pull data via API
2. **External Monitoring** - Other services can check status
3. **Alerting Systems** - Trigger alerts on DOWN services
4. **Load Balancers** - Health check endpoint
5. **DevOps Tools** - CI/CD pipeline checks

---

## Differences from Main Monitoring Service

| Feature | Port Watcher (7004) | Monitoring Dashboard (7003) |
|---------|---------------------|----------------------------|
| Purpose | Simple port checking | Full monitoring & logs |
| UI | API only | Web dashboard |
| Logs | Own log file | Structured JSON logs |
| Restart | No | Yes (auto-restart) |
| Database | No | Yes (MySQL/Redis checks) |
| Size | ~200 lines | ~2000+ lines |

---

## Integration Example

### JavaScript
```javascript
// Get summary
fetch('http://localhost:7004/api/ports/summary')
  .then(res => res.json())
  .then(data => {
    console.log(`Services: ${data.up} UP, ${data.down} DOWN`);
  });
```

### Python
```python
import requests

# Get all port statuses
response = requests.get('http://localhost:7004/api/ports')
data = response.json()

for service_name, status in data['services'].items():
    print(f"{service_name}: {status['status']}")
```

### Bash
```bash
# Check if API Gateway is up
curl -s http://localhost:7004/api/ports/summary | jq '.up_services[]' | grep "API Gateway"
```

---

## Future Enhancements

- [ ] WebSocket for real-time updates
- [ ] Historical port status tracking
- [ ] Email alerts on port down
- [ ] Slack/webhook notifications
- [ ] Response time tracking
- [ ] Downtime duration tracking
- [ ] Custom port configurations via API

---

**Status:** ✅ Running on port 7004  
**Last Updated:** 2025-10-09  
**API URL:** http://localhost:7004

