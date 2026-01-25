"""
Script untuk download model dari Google Drive menggunakan gdown
"""
import os
import gdown
from pathlib import Path
import sys
from dotenv import load_dotenv

# Load environment variables dari .env file
load_dotenv()

def download_file_from_google_drive(file_id, destination):
    """Download file dari Google Drive menggunakan gdown"""
    destination.parent.mkdir(parents=True, exist_ok=True)
    
    url = f'https://drive.google.com/uc?id={file_id}'
    
    print(f"Downloading from Google Drive to {destination}...")
    try:
        gdown.download(url, str(destination), quiet=False)
        print(f"✓ Download complete: {destination}")
        return True
    except Exception as e:
        print(f"✗ Download failed: {e}")
        return False

def download_model_files():
    """Download semua file model yang diperlukan"""
    
    # Path ke model directory
    base_dir = Path(__file__).parent.parent
    model_dir = base_dir / "models" / "fast_lcf_atepc_steamgame_cdw_apcacc_83.5_apcf1_61.01_atef1_98.82"
    
    # File yang perlu di-download (hanya state_dict yang besar)
    # Default Google Drive ID jika tidak ada di environment variable
    files_to_download = {
        'fast_lcf_atepc.state_dict': os.getenv('MODEL_STATE_DICT_ID', '18tcoEBjfaRA8sZIEWCYicoCnUsW5Tzfc'),
    }
    
    for filename, file_id in files_to_download.items():
        file_path = model_dir / filename
        
        # Skip jika file sudah ada
        if file_path.exists():
            print(f"✓ {filename} already exists, skipping...")
            continue
        
        # Skip jika file_id kosong
        if not file_id:
            print(f"⚠ Warning: No Google Drive ID for {filename}")
            print(f"  Set environment variable: MODEL_STATE_DICT_ID or MODEL_TOKENIZER_ID")
            continue
        
        try:
            download_file_from_google_drive(file_id, file_path)
        except Exception as e:
            print(f"✗ Error downloading {filename}: {e}")
            return False
    
    return True

if __name__ == "__main__":
    print("=" * 60)
    print("ABSA Model Downloader")
    print("=" * 60)
    
    success = download_model_files()
    
    if success:
        print("\n✓ All model files ready!")
        sys.exit(0)
    else:
        print("\n✗ Failed to download some files")
        sys.exit(1)
