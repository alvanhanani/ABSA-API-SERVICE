#!/bin/bash

#########################################
# Install Dependencies dengan Progress Log
# Jalankan: bash install-requirements.sh
#########################################

echo "=========================================="
echo "   Installing ABSA API Dependencies"
echo "=========================================="
echo ""

# Upgrade pip terlebih dahulu
echo "[0/3] Upgrading pip..."
pip install --upgrade pip
echo ""

# Phase 1: Core API Dependencies (Cepat)
echo "=========================================="
echo "[1/3] Installing Core API Dependencies"
echo "=========================================="
echo "Packages: fastapi, uvicorn, gunicorn, httpx, etc."
echo ""

pip install fastapi>=0.110.0
pip install uvicorn[standard]>=0.27.0
pip install gunicorn>=21.2.0
pip install httpx>=0.24.0
pip install python-dotenv>=1.0.0
pip install pydantic>=2.5.0
pip install python-multipart>=0.0.6
pip install gdown>=5.1.0
pip install pandas>=1.0

echo ""
echo "✓ Core API dependencies installed!"
echo ""

# Phase 2: PyTorch (Paling lama)
echo "=========================================="
echo "[2/3] Installing PyTorch (~800MB)"
echo "=========================================="
echo "This will take 2-5 minutes depending on connection..."
echo ""

pip install torch>=2.0.0

echo ""
echo "✓ PyTorch installed!"
echo ""

# Phase 3: ML Dependencies
echo "=========================================="
echo "[3/3] Installing ML Dependencies"
echo "=========================================="
echo "Packages: transformers, pyabsa"
echo ""

pip install transformers>=4.30.0
pip install pyabsa>=2.0

echo ""
echo "✓ ML dependencies installed!"
echo ""

# Verification
echo "=========================================="
echo "   Verifying Installation"
echo "=========================================="
echo ""

python3 << EOF
import sys

packages = {
    'fastapi': 'FastAPI',
    'uvicorn': 'Uvicorn',
    'gunicorn': 'Gunicorn',
    'httpx': 'HTTPX',
    'pydantic': 'Pydantic',
    'pandas': 'Pandas',
    'torch': 'PyTorch',
    'transformers': 'Transformers',
    'pyabsa': 'PyABSA'
}

missing = []
installed = []

for pkg, name in packages.items():
    try:
        mod = __import__(pkg)
        version = getattr(mod, '__version__', 'unknown')
        print(f"✓ {name:15} {version}")
        installed.append(name)
    except ImportError:
        print(f"✗ {name:15} NOT INSTALLED")
        missing.append(name)

print("")
print("=" * 50)
if missing:
    print(f"✗ Missing packages: {', '.join(missing)}")
    sys.exit(1)
else:
    print(f"✓ All {len(installed)} packages installed successfully!")
    print("=" * 50)
EOF

exit_code=$?

if [ $exit_code -eq 0 ]; then
    echo ""
    echo "=========================================="
    echo "   ✓ Installation Complete!"
    echo "=========================================="
    echo ""
    echo "You can now run:"
    echo "  python src/app.py"
    echo ""
else
    echo ""
    echo "=========================================="
    echo "   ✗ Installation Failed"
    echo "=========================================="
    echo "Some packages failed to install."
    echo "Check the errors above."
    echo ""
    exit 1
fi
