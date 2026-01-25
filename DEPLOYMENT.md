# 🚀 Deployment Guide - ABSA API Service

Panduan lengkap untuk deploy dan manage ABSA API Service di VM Linux Azure.

---

## 📋 Prerequisites

- VM Linux (Ubuntu 20.04/22.04)
- Python 3.10+ atau Python 3.12
- Minimal RAM 2GB + Swap 4GB
- Port 8080 atau 8000 sudah dibuka di Azure Network Security Group

---

## 🔧 Setup Awal (First Time Installation)

### 1. SSH ke VM

```bash
ssh username@IP_PUBLIC_VM
```

Contoh:
```bash
ssh vanhanid@20.195.123.45
```

### 2. Clone Repository

```bash
cd ~
git clone https://github.com/your-repo/ABSA-API-SERVICE.git
cd ABSA-API-SERVICE
```

### 3. Install Python & Dependencies

```bash
# Update sistem
sudo apt update
sudo apt install -y python3 python3-pip python3-venv

# Install Python 3.12 (optional, untuk matching dengan local)
sudo apt install -y software-properties-common
sudo add-apt-repository ppa:deadsnakes/ppa
sudo apt update
sudo apt install -y python3.12 python3.12-venv python3.12-dev
```

### 4. Enable Swap 4GB (Recommended)

```bash
# Buat swap file
sudo fallocate -l 4G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile

# Buat permanent
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab

# Verify
free -h
```

### 5. Setup Virtual Environment

```bash
# Buat venv dengan Python 3.12 (atau python3)
python3.12 -m venv venv

# Aktivasi venv
source venv/bin/activate

# Upgrade pip
pip install --upgrade pip
```

### 6. Install Requirements

**Option A: Install sekaligus**
```bash
pip install -r requirements.txt
```

**Option B: Install manual (jika koneksi lambat)**
```bash
# Package kecil dulu
pip install fastapi>=0.110.0 uvicorn[standard]>=0.27.0 gunicorn>=21.2.0 \
  httpx>=0.24.0 python-dotenv>=1.0.0 pydantic>=2.5.0 \
  python-multipart>=0.0.6 gdown>=5.1.0 pandas>=1.0 \
  protobuf>=3.20.0 sentencepiece>=0.1.99

# Package besar (otomatis install torch & transformers)
pip install pyabsa>=2.0
```

### 7. Setup Storage Directories

```bash
# Buat folder storage dengan permission
mkdir -p storage/{analysis_results,analysis_status,locks,scraped_data}
chmod -R 777 storage/
chown -R $USER:$USER storage/
```

### 8. Setup Environment Variables (Optional)

Jika ingin custom Google Drive ID untuk model:

```bash
nano .env
```

Isi:
```dotenv
MODEL_STATE_DICT_ID=18tcoEBjfaRA8sZIEWCYicoCnUsW5Tzfc
```

Save: `Ctrl+O`, Enter, `Ctrl+X`

---

## 🚀 Menjalankan Aplikasi

### Development Mode (Manual)

```bash
# Aktifkan venv
source venv/bin/activate

# Jalankan
uvicorn src.app:app --host 0.0.0.0 --port 8080
```

**Catatan:** Aplikasi akan stop ketika SSH ditutup!

---

### Production Mode (Background dengan nohup)

```bash
# Aktifkan venv
source venv/bin/activate

# Jalankan dengan nohup
nohup uvicorn src.app:app --host 0.0.0.0 --port 8080 > app.log 2>&1 &
```

**Aplikasi tetap jalan walau SSH ditutup!** ✅

---

## 📊 Monitoring & Management

### 1. Cek Status Aplikasi

```bash
# Cek process running
ps aux | grep uvicorn

# Cek dengan detail
ps aux | grep "uvicorn src.app"
```

Output:
```
vanhanid  5967  2.5  15.3  ... uvicorn src.app:app --host 0.0.0.0 --port 8080
```
- **5967** = PID (Process ID)

### 2. Cek Log Aplikasi

```bash
# Lihat log real-time
tail -f app.log

# Lihat 50 baris terakhir
tail -50 app.log

# Lihat semua log
cat app.log

# Keluar dari tail: Tekan Ctrl+C
```

### 3. Cek Port Listening

```bash
# Cek port 8080 terbuka
sudo netstat -tulpn | grep 8080

# Atau pakai ss
sudo ss -tulpn | grep 8080
```

### 4. Test Aplikasi dari VM

```bash
# Test endpoint
curl http://localhost:8080

# Test health check (jika ada)
curl http://localhost:8080/health
```

### 5. Test dari Browser/Postman

```
http://IP_PUBLIC_VM:8080
http://IP_PUBLIC_VM:8080/docs  # Swagger UI
```

---

## 🔄 Stop & Restart Aplikasi

### Stop Aplikasi

```bash
# Cara 1: Kill dengan PID
ps aux | grep uvicorn
kill 5967  # Ganti dengan PID yang muncul

# Cara 2: Kill otomatis
kill $(ps aux | grep 'uvicorn src.app' | grep -v grep | awk '{print $2}')

# Cara 3: Force kill (jika stuck)
kill -9 $(ps aux | grep 'uvicorn src.app' | grep -v grep | awk '{print $2}')
```

### Restart Aplikasi

```bash
# 1. Stop aplikasi
kill $(ps aux | grep 'uvicorn src.app' | grep -v grep | awk '{print $2}')

# 2. Start ulang
cd ~/ABSA-API-SERVICE
source venv/bin/activate
nohup uvicorn src.app:app --host 0.0.0.0 --port 8080 > app.log 2>&1 &

# 3. Verify
ps aux | grep uvicorn
tail -f app.log
```

---

## 🛠️ Helper Scripts (Bonus)

### Buat Script Start

```bash
nano start.sh
```

Isi:
```bash
#!/bin/bash
cd ~/ABSA-API-SERVICE
source venv/bin/activate
nohup uvicorn src.app:app --host 0.0.0.0 --port 8080 > app.log 2>&1 &
echo "✓ API Service started! PID: $!"
tail -5 app.log
```

### Buat Script Stop

```bash
nano stop.sh
```

Isi:
```bash
#!/bin/bash
PID=$(ps aux | grep 'uvicorn src.app' | grep -v grep | awk '{print $2}')
if [ ! -z "$PID" ]; then
    kill $PID
    echo "✓ API Service stopped (PID: $PID)"
else
    echo "⚠ API Service not running"
fi
```

### Buat Script Status

```bash
nano status.sh
```

Isi:
```bash
#!/bin/bash
PID=$(ps aux | grep 'uvicorn src.app' | grep -v grep | awk '{print $2}')
if [ ! -z "$PID" ]; then
    echo "✓ API Service is RUNNING (PID: $PID)"
    echo ""
    echo "Last 10 lines of log:"
    tail -10 app.log
else
    echo "✗ API Service is NOT running"
fi
```

### Set Executable

```bash
chmod +x start.sh stop.sh status.sh
```

### Cara Pakai Scripts

```bash
./start.sh     # Start aplikasi
./stop.sh      # Stop aplikasi
./status.sh    # Cek status & log
```

---

## 🔄 Update Aplikasi (Pull dari Git)

```bash
# 1. Stop aplikasi
./stop.sh

# 2. Pull update
git pull origin main

# 3. Aktivasi venv & update dependencies (jika ada)
source venv/bin/activate
pip install -r requirements.txt

# 4. Start ulang
./start.sh
```

---

## 📝 Troubleshooting

### Model tidak ter-download

```bash
# Download manual
source venv/bin/activate
python src/download_model.py
```

### Permission Denied pada storage/

```bash
chmod -R 777 storage/
chown -R $USER:$USER storage/
```

### Port sudah dipakai

```bash
# Cek process yang pakai port 8080
sudo lsof -i :8080

# Kill process
sudo kill -9 <PID>
```

### Memory habis saat install

```bash
# Enable swap 4GB
sudo fallocate -l 4G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

### Aplikasi crash/error

```bash
# Cek log
tail -100 app.log

# Cek error detail
cat app.log | grep -i error
```

---

## 🔐 Security Best Practices

1. **Jangan pakai port default:**
   ```bash
   uvicorn src.app:app --host 0.0.0.0 --port 8443  # Custom port
   ```

2. **Enable firewall:**
   ```bash
   sudo ufw allow 8080/tcp
   sudo ufw enable
   ```

3. **Setup Nginx sebagai reverse proxy** (production)

4. **Enable HTTPS dengan SSL certificate**

---

## 📞 Support

Jika ada masalah, cek:
1. `app.log` untuk error details
2. `ps aux | grep uvicorn` untuk cek process
3. `free -h` untuk cek memory
4. Azure Network Security Group untuk cek port

---

**Aplikasi siap production!** 🚀
