#!/bin/bash

#########################################
# ABSA API Service - Auto Setup & Start
# Jalankan: bash start.sh
#########################################

set -e  # Exit jika ada error

echo "=========================================="
echo "   🚀 ABSA API Service Auto Setup"
echo "=========================================="
echo ""

# Warna untuk output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 1. Check Python
echo -e "${BLUE}[1/5] Checking Python...${NC}"
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 tidak ditemukan! Install dengan:"
    echo "   sudo apt update && sudo apt install python3 python3-pip python3-venv -y"
    exit 1
fi
echo -e "${GREEN}✓ Python3 found: $(python3 --version)${NC}"
echo ""

# 2. Setup Virtual Environment
echo -e "${BLUE}[2/5] Setup Virtual Environment...${NC}"
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
    echo -e "${GREEN}✓ Virtual environment created${NC}"
else
    echo -e "${GREEN}✓ Virtual environment already exists${NC}"
fi
echo ""

# 3. Activate venv & Install Dependencies
echo -e "${BLUE}[3/5] Installing Dependencies...${NC}"
source venv/bin/activate

# Upgrade pip
pip install --upgrade pip -q

# Install requirements
echo "Installing packages from requirements.txt..."
pip install -r requirements.txt -q
echo -e "${GREEN}✓ All dependencies installed${NC}"
echo ""

# 4. Check Model Files
echo -e "${BLUE}[4/5] Checking Model Files...${NC}"
MODEL_DIR="models/fast_lcf_atepc_steamgame_cdw_apcacc_83.5_apcf1_61.01_atef1_98.82"

if [ ! -d "$MODEL_DIR" ]; then
    echo -e "${YELLOW}⚠ Model directory tidak ditemukan!${NC}"
    echo "   Pastikan folder model sudah ada di: $MODEL_DIR"
    exit 1
fi

# Check critical model files
REQUIRED_FILES=("fast_lcf_atepc.config" "fast_lcf_atepc.tokenizer")
MISSING_FILES=()

for file in "${REQUIRED_FILES[@]}"; do
    if [ ! -f "$MODEL_DIR/$file" ]; then
        MISSING_FILES+=("$file")
    fi
done

if [ ${#MISSING_FILES[@]} -gt 0 ]; then
    echo -e "${YELLOW}⚠ Missing model files:${NC}"
    printf '   - %s\n' "${MISSING_FILES[@]}"
    echo "   Pastikan semua file model sudah ter-upload!"
    exit 1
fi

echo -e "${GREEN}✓ Model files ready${NC}"
echo ""

# 5. Create necessary directories
echo -e "${BLUE}[5/5] Setup Storage Directories...${NC}"
mkdir -p storage/analysis_results
mkdir -p storage/analysis_status
mkdir -p storage/locks
mkdir -p storage/scraped_data
echo -e "${GREEN}✓ Storage directories created${NC}"
echo ""

# Start API Service
echo "=========================================="
echo -e "${GREEN}   ✅ Setup Complete!${NC}"
echo "=========================================="
echo ""
echo -e "${BLUE}🚀 Starting ABSA API Service...${NC}"
echo ""
echo "API akan running di: http://0.0.0.0:8000"
echo "Docs: http://0.0.0.0:8000/docs"
echo ""
echo "Tekan Ctrl+C untuk stop service"
echo ""
echo "------------------------------------------"

# Start with gunicorn (production mode)
gunicorn -w 2 -k uvicorn.workers.UvicornWorker src.app:app \
    --bind 0.0.0.0:8000 \
    --timeout 120 \
    --access-logfile - \
    --error-logfile - \
    --log-level info
