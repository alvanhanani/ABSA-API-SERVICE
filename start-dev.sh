#!/bin/bash

#########################################
# ABSA API Service - Development Mode
# Jalankan: bash start-dev.sh
#########################################

set -e

echo "🔧 Starting ABSA API in Development Mode..."
echo ""

# Activate venv
source venv/bin/activate

# Start with uvicorn (hot reload enabled)
uvicorn src.app:app \
    --host 0.0.0.0 \
    --port 8000 \
    --reload \
    --log-level info
