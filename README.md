# Monitoring System - Lotto Command Center (The Santris)

**System:** AWS Monitor v2 - Local & Production Monitoring Dashboard  
**Port:** 7003 (Monitoring Dashboard)  
**Last Updated:** October 12, 2025

---

## Overview

The monitoring system provides real-time service health monitoring, automatic restart capabilities, and centralized logging for all Lotto Command Center services.

---

## Port Allocation

### Application Services
- **8080** - Frontend (Vue.js)
- **5001** - API Gateway
- **6001** - Phase1 Backend
- **6002** - Phase2 Backend

### Microservices (7000 series)
- **7000** - Prediction Scheduler
- **7001** - Email Service
- **7002** - Notification Service
- **7003** - **Monitoring Dashboard** (this service)
- **7004** - Port Watcher

### Databases
- **3306** - MySQL Database
- **6379** - Redis Cache

---

## Quick Start

### Local Development
\`\`\`bash
cd monitoring/aws-monitor
python3 app_local_services.py
\`\`\`
Access: http://localhost:7003

### Production Deployment
\`\`\`bash
ssh -i ~/.ssh/id_ed25524 ubuntu@thesantris.com
cd /home/ubuntu/monitoring/aws-monitor
screen -dmS monitoring bash -c 'python3 app_local_services.py'
\`\`\`
Access: https://thesantris.com:7003

---

## Features

1. **Real-Time Monitoring** - 11 services, 40-second intervals
2. **Web Dashboard** - Material Icons, mobile responsive
3. **Auto-Restart** - Configurable service restart on failure
4. **Centralized Logging** - JSON logs in monitoring_logs/

---

## Configuration Files

- \`services_config.json\` - Service definitions
- \`restart_config.json\` - Auto-restart settings

---

## Migration Notes

**Previous:** Prometheus + Grafana  
**Current:** AWS Monitor v2  
**Date:** October 12, 2025

**Removed:** Prometheus/Grafana/Docker infrastructure  
**Reason:** Simpler deployment, no Docker dependencies

---

**Maintained By:** Agimat v1.5 - Swordfish Project
