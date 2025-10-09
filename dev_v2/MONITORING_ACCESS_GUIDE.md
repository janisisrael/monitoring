# 🌐 Monitoring Dashboard Access Guide

## 📋 Overview

This guide covers two methods to access the Monitoring Dashboard (Port 7003):
1. **SSH Tunnel** - Quick, secure, works immediately
2. **Subdomain** - Access from anywhere with password protection

---

## 🚀 METHOD 1: SSH TUNNEL (Quick Start)

### What is SSH Tunnel?
Creates a secure encrypted connection from your local machine to the server, forwarding port 7003 to your local computer.

### Prerequisites
- SSH key file: `id_ed25524` (stored in `monitoring/aws-monitor/ssh_keys/`)
- SSH access to thesantris.com

### How to Use

#### Basic Command
```bash
ssh -i ~/.ssh/id_ed25524 -L 7003:localhost:7003 ubuntu@thesantris.com
```

#### If using the key from monitoring folder:
```bash
ssh -i ./ssh_keys/id_ed25524 -L 7003:localhost:7003 ubuntu@thesantris.com
```

#### Access Dashboard
Once connected, open browser:
```
http://localhost:7003
```

### Tunnel Multiple Ports (Bonus)
```bash
ssh -i ~/.ssh/id_ed25524 \
  -L 7003:localhost:7003 \
  -L 7004:localhost:7004 \
  ubuntu@thesantris.com
```

This allows access to:
- Dashboard: http://localhost:7003
- Port Watcher API: http://localhost:7004

### Keep Tunnel Running in Background
```bash
# Run in background
ssh -i ~/.ssh/id_ed25524 -L 7003:localhost:7003 -N -f ubuntu@thesantris.com

# To close later
ps aux | grep "ssh.*7003"
kill [PID]
```

### Pros & Cons

✅ **Pros:**
- Works immediately (no setup on server)
- Most secure (encrypted SSH tunnel)
- No firewall changes needed
- No public exposure
- Free

❌ **Cons:**
- Need to keep terminal/connection open
- Only works from computers with SSH key
- Can't access from phone/tablet easily
- One connection at a time

---

## 🌐 METHOD 2: SUBDOMAIN (monitor.thesantris.com)

### What You Get
- Access from anywhere: https://monitor.thesantris.com
- Password protected
- SSL encrypted
- Works on any device (phone, tablet, any computer)
- No SSH needed

### Setup Steps

#### STEP 1: DNS Configuration

Add DNS record in your DNS provider (Cloudflare/Route53/etc):

**Option A: A Record**
```
Type: A
Name: monitor
Value: [Your AWS Server IP]
TTL: 300
```

**Option B: CNAME (if main domain already points to server)**
```
Type: CNAME
Name: monitor
Value: thesantris.com
TTL: 300
```

⏱️ Wait 5-30 minutes for DNS propagation

#### STEP 2: Create Nginx Configuration

SSH to server:
```bash
ssh -i ~/.ssh/id_ed25524 ubuntu@thesantris.com
```

Create Nginx config:
```bash
sudo nano /etc/nginx/sites-available/monitor
```

Paste this configuration:
```nginx
server {
    listen 80;
    server_name monitor.thesantris.com;
    
    # Redirect HTTP to HTTPS (will be added by certbot)
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl;
    server_name monitor.thesantris.com;
    
    # SSL certificates will be added by certbot
    
    # Basic Authentication
    auth_basic "Monitoring Dashboard - Restricted Access";
    auth_basic_user_file /etc/nginx/.htpasswd;
    
    # Proxy to monitoring dashboard
    location / {
        proxy_pass http://localhost:7003;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_cache_bypass $http_upgrade;
    }
    
    # Security headers
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-XSS-Protection "1; mode=block" always;
}
```

Enable the site:
```bash
sudo ln -s /etc/nginx/sites-available/monitor /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

#### STEP 3: Create Password Authentication

Create password file:
```bash
sudo apt install apache2-utils -y
sudo htpasswd -c /etc/nginx/.htpasswd swordfish
```

Enter a strong password when prompted.

#### STEP 4: Install SSL Certificate

Install certbot (if not already installed):
```bash
sudo apt install certbot python3-certbot-nginx -y
```

Get SSL certificate:
```bash
sudo certbot --nginx -d monitor.thesantris.com
```

Follow the prompts:
- Enter email address
- Agree to terms
- Choose to redirect HTTP to HTTPS (option 2)

#### STEP 5: Test Access

Open browser and go to:
```
https://monitor.thesantris.com
```

Enter credentials:
- Username: `swordfish`
- Password: [what you set in Step 3]

### SSL Certificate Auto-Renewal

Certbot automatically sets up renewal. Verify:
```bash
sudo certbot renew --dry-run
```

### Pros & Cons

✅ **Pros:**
- Access from anywhere
- Works on any device (phone, tablet, any computer)
- No SSH needed
- Password protected
- SSL encrypted
- Professional setup
- Multiple users possible

❌ **Cons:**
- ~30-45 minutes setup time
- Requires DNS configuration
- Need to manage SSL certificates (auto-renews)
- Exposed to internet (but password protected)

---

## 🔑 SSH Key Management

### Key Location
SSH keys are stored in: `monitoring/aws-monitor/ssh_keys/`

Files:
- `id_ed25524` - Private key (KEEP SECRET!)
- `id_ed25524.pub` - Public key

### Copy to Another Computer

#### Method 1: USB Drive (Recommended)
1. Copy entire `ssh_keys` folder to USB
2. On other computer:
```bash
mkdir -p ~/.ssh
cp /path/to/usb/ssh_keys/id_ed25524* ~/.ssh/
chmod 600 ~/.ssh/id_ed25524
chmod 644 ~/.ssh/id_ed25524.pub
```

#### Method 2: Manual Setup on New Computer
1. Copy the private key content
2. On new computer:
```bash
mkdir -p ~/.ssh
nano ~/.ssh/id_ed25524
# Paste content
chmod 600 ~/.ssh/id_ed25524
```

### ⚠️ Security Warning
- **NEVER** share your private key
- **NEVER** email or upload to cloud
- Keep it secure like a password
- Anyone with this key can access your server

---

## 📊 Comparison Table

| Feature | SSH Tunnel | Subdomain |
|---------|------------|-----------|
| **Setup Time** | 0 minutes ✅ | 30-45 minutes |
| **Security** | Very High ✅ | High (with password) |
| **Access From** | Computers with SSH key | Anywhere ✅ |
| **Device Support** | Desktop/Laptop | Any device ✅ |
| **Maintenance** | None ✅ | SSL renewal (automatic) |
| **Multi-user** | No | Yes ✅ |
| **Internet Required** | Yes | Yes |
| **Cost** | Free ✅ | Free ✅ |

---

## 🎯 Recommended Workflow

### For Immediate Use (Today)
1. Use SSH Tunnel method
2. Test dashboard functionality
3. Verify monitoring and auto-restart

### For Long-term Use (Tomorrow)
1. Set up subdomain
2. Configure Nginx + SSL
3. Access from anywhere

---

## 🔧 Troubleshooting

### SSH Tunnel Issues

**Problem:** "Permission denied (publickey)"
```bash
# Check key permissions
chmod 600 ~/.ssh/id_ed25524

# Use verbose mode to see error
ssh -v -i ~/.ssh/id_ed25524 -L 7003:localhost:7003 ubuntu@thesantris.com
```

**Problem:** "Address already in use"
```bash
# Check what's using port 7003
lsof -i :7003

# Kill the process
kill [PID]
```

**Problem:** Can't access http://localhost:7003
```bash
# Verify tunnel is active
ps aux | grep "ssh.*7003"

# Try accessing with curl first
curl http://localhost:7003
```

### Subdomain Issues

**Problem:** DNS not resolving
```bash
# Check DNS propagation
dig monitor.thesantris.com
nslookup monitor.thesantris.com
```

**Problem:** 502 Bad Gateway
```bash
# Check if monitoring services are running on server
sudo systemctl status monitoring-dashboard
sudo systemctl status port-watcher

# Check nginx error log
sudo tail -f /var/log/nginx/error.log
```

**Problem:** Certificate errors
```bash
# Renew certificate
sudo certbot renew --force-renewal

# Check certificate status
sudo certbot certificates
```

---

## 📝 Quick Reference Commands

### SSH Tunnel
```bash
# Basic tunnel
ssh -i ~/.ssh/id_ed25524 -L 7003:localhost:7003 ubuntu@thesantris.com

# Background tunnel
ssh -i ~/.ssh/id_ed25524 -L 7003:localhost:7003 -N -f ubuntu@thesantris.com

# Access
http://localhost:7003
```

### Subdomain Management
```bash
# Test Nginx config
sudo nginx -t

# Reload Nginx
sudo systemctl reload nginx

# Check SSL certificate
sudo certbot certificates

# Renew SSL certificate
sudo certbot renew

# View access logs
sudo tail -f /var/log/nginx/access.log

# View error logs
sudo tail -f /var/log/nginx/error.log
```

---

## 🆘 Support

If you encounter issues:
1. Check the Troubleshooting section above
2. Check server logs: `/tmp/dashboard_startup.log`
3. Check Port Watcher logs: `/tmp/port_watcher.log`
4. Check Nginx logs: `/var/log/nginx/error.log`

---

## 📅 Maintenance Schedule

### Weekly
- Check dashboard is accessible
- Verify auto-restart is working

### Monthly
- Review access logs (if using subdomain)
- Check SSL certificate expiry (auto-renews)

### As Needed
- Update password (subdomain method)
- Rotate SSH keys (tunnel method)

---

**Created:** 2025-10-09  
**Last Updated:** 2025-10-09  
**Version:** 1.0
