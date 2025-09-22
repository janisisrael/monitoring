# 🚀 AWS Production Monitoring Setup Guide

## ✅ **ALREADY CONFIGURED & WORKING!**

Your AWS production monitoring system is **already set up and running**! Here's what you have:

## 🌐 **Access Your Monitoring**

### **Main Dashboards:**
- **AWS Monitoring Dashboard:** http://localhost:5000
- **AWS Log Forwarder:** http://localhost:5003

### **API Endpoints:**

#### **1. AWS Services Monitoring**
```bash
# Check AWS services status
curl http://localhost:5000/api/health

# View AWS services health
curl http://localhost:5000/api/health | jq '.services'
```

#### **2. Production Backend Monitoring**
```bash
# Get production backend errors
curl http://localhost:5000/api/production/backend-errors

# Get production backend logs
curl http://localhost:5000/api/production/backend-logs
```

#### **3. AWS Log Forwarding**
```bash
# Check log forwarder status
curl http://localhost:5003/api/aws/logs/status

# View forwarded AWS logs
curl http://localhost:5003/api/aws/logs/forwarded

# Manually trigger log forwarding
curl -X POST http://localhost:5003/api/aws/logs/forward
```

#### **4. Lotto Command Center**
```bash
# Lotto dashboard
curl http://localhost:5000/api/lotto/dashboard

# Lotto queue stats
curl http://localhost:5000/api/lotto/queue-stats

# Lotto ticket scan stats
curl http://localhost:5000/api/lotto/ticket-scan-stats
```

## 🔧 **What's Running**

### **Port 5000 - Main AWS Monitoring**
- ✅ AWS Services (EC2, RDS, Lambda, ECS, etc.)
- ✅ Production Backend Error Monitoring
- ✅ Lotto Command Center APIs
- ✅ System Error Logging

### **Port 5003 - AWS Log Forwarder**
- ✅ CloudWatch Logs Integration
- ✅ Automatic log forwarding (every 60 seconds)
- ✅ Manual log forwarding triggers
- ✅ AWS production log monitoring

## 📊 **Current Status**

- **AWS Services:** 8 services monitored
- **Production Errors:** 146 errors captured
- **Log Forwarding:** Active
- **AWS Region:** us-west-2
- **Cost:** $0.00 (free tier)

## 🚀 **How to Use**

### **1. View Real-time Monitoring**
Open your browser and go to:
- http://localhost:5000 (Main dashboard)
- http://localhost:5003 (Log forwarder)

### **2. Check Production Errors**
```bash
# Get latest production errors
curl http://localhost:5000/api/production/backend-errors | jq '.data.errors[0:5]'
```

### **3. Monitor AWS Services**
```bash
# Check all AWS services
curl http://localhost:5000/api/health | jq '.services | to_entries[] | {service: .key, status: .value.status}'
```

### **4. View Forwarded AWS Logs**
```bash
# Check if AWS logs are being forwarded
curl http://localhost:5003/api/aws/logs/forwarded | jq '.data.total_count'
```

## 🔄 **Automatic Features**

- **AWS Services Monitoring:** Every 30 seconds
- **Log Forwarding:** Every 60 seconds
- **Error Capture:** Real-time
- **Health Checks:** Continuous

## 💡 **Tips**

1. **Bookmark the dashboards** for quick access
2. **Use the API endpoints** for automation
3. **Check logs regularly** for production issues
4. **Monitor AWS services** for infrastructure health

## 🆘 **Troubleshooting**

If something stops working:
```bash
# Restart main monitoring
pkill -f "python monitoring.py"
cd /run/media/swordfish/New\ Volume/development/thesantris/monitoring/aws-monitor
source venv/bin/activate
export AWS_ACCESS_KEY_ID='YOUR_AWS_ACCESS_KEY_ID'
export AWS_SECRET_ACCESS_KEY='YOUR_AWS_SECRET_ACCESS_KEY'
export AWS_DEFAULT_REGION='us-west-2'
python monitoring.py &

# Restart log forwarder
pkill -f "log_forwarder.py"
python log_forwarder.py &
```

## 🎯 **Summary**

**Your AWS production monitoring is ready!**
- ✅ **FREE** (within AWS free tier)
- ✅ **EASY** (already configured)
- ✅ **COMPREHENSIVE** (AWS + Production + Lotto)
- ✅ **REAL-TIME** (continuous monitoring)

**Start monitoring your production system now!** 🚀
