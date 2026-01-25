# ABSA API Service - Deployment Guide

## Prerequisites

### System Requirements
- Ubuntu 20.04 LTS or later
- Python 3.8+
- 4GB RAM minimum
- 2 CPU cores minimum
- 128GB storage

### Required Software
```bash
sudo apt update
sudo apt install python3 python3-pip python3-venv git -y
```

## Deployment Steps

### 1. Clone Repository

Connect to your Azure VM via SSH:
```bash
ssh your-user@your-vm-ip
```

Clone the repository:
```bash
git clone https://github.com/your-username/your-repo.git
cd api_service
```

### 2. Automated Deployment (Recommended)

Run the automated setup script:
```bash
bash start.sh
```

This script performs the following operations:
- Validates Python installation
- Creates virtual environment
- Installs all dependencies from requirements.txt
- Verifies model files integrity
- Creates required storage directories
- Starts the API service on port 8000

API will be available at: `http://your-vm-ip:8000`

### 3. Alternative Deployment Methods

#### Development Mode
For development with hot reload enabled:
```bash
bash start-dev.sh
```

#### Manual Deployment
Step-by-step manual installation:
```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install --upgrade pip
pip install -r requirements.txt

# Start service
gunicorn -w 2 -k uvicorn.workers.UvicornWorker src.app:app --bind 0.0.0.0:8000 --timeout 120
```

## Production Deployment

### Using Screen (Simple Background Process)

Install screen:
```bash
sudo apt install screen -y
```

Create and start session:
```bash
screen -S absa-api
bash start.sh
```

Detach from session: Press `Ctrl+A` then `D`

Reattach to session:
```bash
screen -r absa-api
```

List all sessions:
```bash
screen -ls
```

### Using Systemd (Production-grade)

Create systemd service file at `/etc/systemd/system/absa-api.service`:

```ini
[Unit]
Description=ABSA API Service
After=network.target

[Service]
Type=simple
User=your-username
WorkingDirectory=/home/your-username/api_service
Environment="PATH=/home/your-username/api_service/venv/bin"
ExecStart=/home/your-username/api_service/venv/bin/gunicorn -w 2 -k uvicorn.workers.UvicornWorker src.app:app --bind 0.0.0.0:8000 --timeout 120
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Enable and start the service:
```bash
sudo systemctl daemon-reload
sudo systemctl enable absa-api
sudo systemctl start absa-api
sudo systemctl status absa-api
```

Service management commands:
```bash
# Check status
sudo systemctl status absa-api

# View logs
sudo journalctl -u absa-api -f

# Restart service
sudo systemctl restart absa-api

# Stop service
sudo systemctl stop absa-api
```

## Network Configuration

### Configure Azure Network Security Group

1. Navigate to Azure Portal
2. Select your VM resource
3. Go to Networking > Network Security Group
4. Add inbound security rule:
   - Destination port: 8000
   - Protocol: TCP
   - Action: Allow
   - Priority: 1000
   - Name: AllowAPI

### Verify API Access

Test from command line:
```bash
curl http://your-vm-ip:8000/health
```

Access API documentation:
```
http://your-vm-ip:8000/docs
```

## Monitoring and Maintenance

### Resource Monitoring

Monitor system resources:
```bash
# CPU and RAM usage
htop

# Memory statistics
free -h

# Disk usage
df -h

# Process details
ps aux | grep gunicorn
```

### Application Logs

View application logs:
```bash
# If using screen
screen -r absa-api

# If using systemd
sudo journalctl -u absa-api -f --since "1 hour ago"
```

### Health Checks

Regular health check endpoint:
```bash
curl http://localhost:8000/health
```

## Updates and Maintenance

### Updating Application Code

```bash
# Navigate to application directory
cd /home/your-username/api_service

# Pull latest changes
git pull origin main

# Restart service
sudo systemctl restart absa-api
```

### Database Migrations

If using database migrations:
```bash
source venv/bin/activate
# Run migration commands here
```

## Troubleshooting

### Port Already in Use

Identify process using port 8000:
```bash
sudo lsof -i :8000
```

Terminate the process:
```bash
sudo kill -9 <PID>
```

### Permission Denied Errors

Set executable permissions:
```bash
chmod +x start.sh
chmod +x start-dev.sh
```

### Model Files Not Found

Verify model directory structure:
```bash
ls -la models/fast_lcf_atepc_steamgame_cdw_apcacc_83.5_apcf1_61.01_atef1_98.82/
```

Required files:
- fast_lcf_atepc.config
- fast_lcf_atepc.tokenizer
- fast_lcf_atepc.state_dict (if applicable)

### Memory Issues

Monitor memory usage:
```bash
free -h
top -o %MEM
```

### Service Won't Start

Check service status:
```bash
sudo systemctl status absa-api
```

View detailed logs:
```bash
sudo journalctl -u absa-api -n 50 --no-pager
```

## Performance Optimization

### Memory Optimization (4GB RAM)

Reduce number of Gunicorn workers in start.sh:
```bash
# Change from -w 2 to -w 1
gunicorn -w 1 -k uvicorn.workers.UvicornWorker src.app:app --bind 0.0.0.0:8000
```

### Add Swap Space

Create 2GB swap file:
```bash
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

Make swap permanent:
```bash
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

Verify swap:
```bash
sudo swapon --show
free -h
```

### Worker Configuration

Recommended worker calculation:
```
workers = (2 x CPU_cores) + 1
```

For 2 CPU cores: 2-3 workers recommended

Adjust timeout for long-running requests:
```bash
gunicorn -w 2 --timeout 300 ...
```

## Security Recommendations

### Firewall Configuration
```bash
sudo ufw allow 22/tcp
sudo ufw allow 8000/tcp
sudo ufw enable
```

### Environment Variables
Store sensitive configuration in `.env` file:
```bash
# Never commit .env to version control
echo ".env" >> .gitignore
```

### SSL/TLS Setup (Optional)
For production, consider using reverse proxy (Nginx) with SSL:
```bash
sudo apt install nginx certbot python3-certbot-nginx
```

## Backup and Recovery

### Backup Directories
```bash
# Storage data
tar -czf backup-storage-$(date +%Y%m%d).tar.gz storage/

# Model files (if needed)
tar -czf backup-models-$(date +%Y%m%d).tar.gz models/
```

### Restore from Backup
```bash
tar -xzf backup-storage-20260125.tar.gz
```

## Support and Documentation

For API documentation, visit: `http://your-vm-ip:8000/docs`

For additional support, refer to project README.md
