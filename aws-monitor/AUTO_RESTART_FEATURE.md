# 🔄 Auto-Restart Feature Documentation

## Overview

The monitoring dashboard now includes intelligent auto-restart capabilities for services that go down. The system can detect when a service crashes and automatically restart it, with configurable limits to prevent restart loops.

---

## Features

### 1. Auto-Restart Toggle
- **Location:** Configuration panel on dashboard
- **Function:** Enable/disable automatic service restarts
- **Default:** Disabled (for safety)
- **Persistence:** Settings saved to `restart_config.json`

### 2. Max Restart Attempts
- **Range:** 1-10 attempts
- **Default:** 3 attempts
- **Purpose:** Prevents infinite restart loops
- **Behavior:** After max attempts, manual intervention required

### 3. Restart Attempt Tracking
- Tracks attempts per service separately
- Resets to 0 when service becomes healthy
- Persists across monitoring restarts

---

## How It Works

### Monitoring Flow

```
Every 40 seconds:
  ↓
Check all services
  ↓
Is service DOWN? → NO → Continue monitoring
  ↓ YES
Is auto-restart enabled? → NO → Log warning only
  ↓ YES
Attempts < max_attempts? → NO → Log error, skip restart
  ↓ YES
Execute restart sequence
  ↓
Wait 5 seconds
  ↓
Verify restart success
  ↓
Update attempt counter
```

### Restart Sequence

1. **Detection:** Service status = "critical" (port not accessible)
2. **Check Process:** Verify if old process is still running
3. **Kill Process:** `pkill -f 'pattern'`
4. **Wait:** 2 seconds for cleanup
5. **Start Process:** Execute start command
6. **Verify:** Wait 5 seconds and re-check status
7. **Log:** Record success/failure

---

## Configured Services

### Services with Auto-Restart

| Service | Port | Start Command |
|---------|------|---------------|
| **API Gateway** | 5001 | `cd Phase1 && python src/api_gateway.py` |
| **Phase1 Backend** | 6001 | `cd Phase1 && python src/main.py` |
| **Phase2 Backend** | 6002 | `cd Phase2 && python app.py` |
| **Prediction Scheduler** | 6008 | `cd Phase2 && python prediction_scheduler.py` |

### Services WITHOUT Auto-Restart

- **MySQL Database** (requires manual restart)
- **Redis Cache** (requires manual restart)
- **Frontend (Vue.js)** (requires manual restart)
- **Email Service** (not configured yet)
- **Notification Service** (not configured yet)

---

## Configuration File

**Location:** `monitoring/aws-monitor/restart_config.json`

```json
{
  "auto_restart_enabled": false,
  "max_restart_attempts": 3,
  "restart_attempts": {
    "Phase1 Backend": 1,
    "API Gateway": 0
  },
  "restart_commands": {
    "API Gateway": {
      "check_process": "api_gateway.py",
      "kill_command": "pkill -f 'python.*api_gateway.py'",
      "start_command": "cd Phase1 && source venv/bin/activate && python src/api_gateway.py > /tmp/api_gateway.log 2>&1 &",
      "working_directory": "/path/to/Phase1"
    }
  }
}
```

---

## API Endpoints

### Get Configuration
```http
GET /api/restart-config
```

**Response:**
```json
{
  "auto_restart_enabled": false,
  "max_restart_attempts": 3,
  "restart_attempts": {},
  "restart_commands": {...}
}
```

### Update Configuration
```http
POST /api/restart-config
Content-Type: application/json

{
  "auto_restart_enabled": true,
  "max_restart_attempts": 5
}
```

**Response:**
```json
{
  "success": true,
  "config": {...},
  "message": "Configuration updated successfully"
}
```

### Manual Restart
```http
POST /api/restart/Phase1%20Backend
```

**Response:**
```json
{
  "success": true,
  "message": "Phase1 Backend restart command executed"
}
```

### Reset Attempts Counter
```http
POST /api/restart-attempts/reset/Phase1%20Backend
```

**Response:**
```json
{
  "success": true,
  "message": "Restart attempts reset for Phase1 Backend"
}
```

---

## Safety Features

### 1. Max Attempts Limit
- Prevents infinite restart loops
- Configurable from dashboard
- Per-service tracking

### 2. Automatic Reset
- Attempts counter resets when service becomes healthy
- Ensures fresh start after manual fixes

### 3. Process Detection
- Checks if process is actually running before killing
- Prevents unnecessary kill commands

### 4. Verification
- Waits 5 seconds after restart
- Re-checks service status
- Logs success/failure

### 5. Persistent Configuration
- Settings saved to JSON file
- Survives monitoring service restarts
- Can be manually edited if needed

---

## Usage Guide

### Enable Auto-Restart

1. Open dashboard: http://localhost:7003
2. Scroll to "Configuration" panel
3. Click the toggle next to "Auto-Restart Services"
4. Wait for status to change to "Enabled"

### Set Max Attempts

1. Find "Max Restart Attempts" input
2. Enter value between 1-10
3. Value saves automatically on change

### Monitor Restart Activity

- Check service cards for status changes
- View logs in "Phase1 Application Logs" section
- Filter by "Servers" category to see restart logs
- Look for messages like:
  - "🔄 Attempting to restart..."
  - "✅ Successfully restarted..."
  - "❌ Failed to restart..."

### Manual Restart

If auto-restart fails or is disabled:
1. Click on service card
2. Click "Restart" button (if available)
3. Or use API endpoint directly

---

## Troubleshooting

### Service Won't Restart

**Check:**
- Is auto-restart enabled?
- Has max attempts been reached?
- Is service configured in `restart_config.json`?
- Check logs for error messages

**Solutions:**
- Reset attempts counter
- Manually verify service can start
- Check start command in config file
- Verify paths and permissions

### Restart Loop

**Symptoms:**
- Service restarts repeatedly
- Max attempts reached quickly

**Causes:**
- Service crashes immediately on start
- Configuration error
- Missing dependencies

**Solutions:**
- Disable auto-restart
- Check service logs in `/tmp/`
- Fix underlying issue
- Test manual start first

### Settings Not Saving

**Check:**
- File permissions on `restart_config.json`
- Browser console for errors
- API endpoint responses

---

## Logs

### Restart Activity Logs

**Location:** `monitoring_logs/phase1/servers/servers.log`

**Sample:**
```json
{
  "timestamp": "2025-10-09T04:30:15.123456Z",
  "level": "WARNING",
  "message": "⚠️ Phase1 Backend is DOWN - attempting auto-restart"
}
{
  "timestamp": "2025-10-09T04:30:17.234567Z",
  "level": "INFO",
  "message": "🔄 Attempting to restart Phase1 Backend (attempt 1/3)"
}
{
  "timestamp": "2025-10-09T04:30:22.345678Z",
  "level": "INFO",
  "message": "✅ Phase1 Backend successfully restarted and is now healthy"
}
```

---

## Best Practices

1. **Start Disabled:** Keep auto-restart disabled until you're confident services are stable
2. **Test Manually:** Test restart commands manually before enabling auto-restart
3. **Monitor Logs:** Regularly check logs for restart activity
4. **Set Reasonable Limits:** Use 3-5 max attempts to balance recovery vs. spam
5. **Fix Root Causes:** Don't rely on auto-restart to mask underlying issues
6. **Update Commands:** Keep restart commands up-to-date when paths or procedures change

---

## Future Enhancements

- [ ] Email notifications on restart events
- [ ] Restart cooldown period
- [ ] Service-specific max attempts
- [ ] Restart history dashboard
- [ ] Slack/webhook notifications
- [ ] Pre-restart health checks
- [ ] Graceful shutdown before restart

---

**Status:** ✅ Fully Implemented and Tested  
**Last Updated:** 2025-10-09  
**Dashboard:** http://localhost:7003

