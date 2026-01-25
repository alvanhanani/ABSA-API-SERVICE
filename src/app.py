from fastapi import FastAPI, HTTPException, status, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import uvicorn
import os
import sys
import csv
import io
import json
import threading
import time
from pathlib import Path
from datetime import datetime
import httpx

src_dir = Path(__file__).parent
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))

from model import get_model_instance
from utils import clean_text, validate_text_input
from cleaners.data_cleaner import clean_reviews_batch

app = FastAPI(
    title="ABSA API Service", 
    version="1.0.0",
    description="API untuk Aspect-Based Sentiment Analysis menggunakan PyABSA"
)

# CORS middleware untuk dashboard
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Untuk production, ganti dengan domain dashboard
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Pydantic Models
class TextRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=5000, description="Text untuk dianalisis")
    
    class Config:
        json_schema_extra = {
            "example": {
                "text": "Game terus crash setiap match sangat menjengkelkan, pahal game nya seru apalagi cerita nya menarik banget"
            }
        }

class AspectDetail(BaseModel):
    aspect: str
    sentiment: str
    confidence: float

class AnalysisResponse(BaseModel):
    text: str
    aspects: List[AspectDetail]
    summary: Dict[str, Any]

class BatchRequest(BaseModel):
    texts: List[str] = Field(..., min_length=1, description="Array of review texts untuk dianalisis")
    batch_size: Optional[int] = Field(32, description="Ukuran batch untuk processing (default: 32)")
    
class BatchCSVResponse(BaseModel):
    total_processed: int
    results: List[AnalysisResponse]
    statistics: Dict[str, Any]

# Global model instance
model = None

@app.on_event("startup")
async def startup_event():
    """
    Load model saat aplikasi startup
    """
    global model
    print("=" * 60)
    print("ABSA API Service - Starting Up")
    print("=" * 60)
    
    try:
        # Cari checkpoint di folder models/
        models_dir = Path(__file__).parent.parent / "models"
        
        print(f"\n[1/3] Checking model directory...")
        if not models_dir.exists():
            print(f"✗ Error: models/ folder not found at {models_dir}")
            raise FileNotFoundError(
                f"Model directory not found: {models_dir}\n"
                "Please create the directory and download model files."
            )
        
        # Cari folder checkpoint (fast_lcf_atepc_*)
        checkpoints = [d for d in models_dir.iterdir() if d.is_dir() and d.name.startswith("fast_lcf_atepc")]
        
        if not checkpoints:
            print(f"✗ Error: No checkpoint found in {models_dir}")
            raise FileNotFoundError(
                "No checkpoint folder found in models/ directory.\n"
                "Expected folder name: fast_lcf_atepc_*\n"
                "Please download model files first."
            )
        
        checkpoint_path = str(checkpoints[0])
        print(f"✓ Found checkpoint: {checkpoints[0].name}")
        
        # Cek file-file penting
        print(f"\n[2/3] Verifying model files...")
        checkpoint_dir = Path(checkpoint_path)
        required_files = [
            "fast_lcf_atepc.config",
            "fast_lcf_atepc.tokenizer",
        ]
        
        missing_files = []
        for file in required_files:
            file_path = checkpoint_dir / file
            if file_path.exists():
                print(f"  ✓ {file}")
            else:
                print(f"  ✗ {file} - MISSING")
                missing_files.append(file)
        
        if missing_files:
            raise FileNotFoundError(
                f"Missing required model files: {', '.join(missing_files)}\n"
                "Please ensure all model files are downloaded."
            )
        
        # Load model
        print(f"\n[3/3] Loading model...")
        model = get_model_instance(checkpoint_path)
        
        if model and model.model:
            print("✓ Model loaded successfully!")
            print("=" * 60)
            print("✓ ABSA API Service Ready!")
            print("=" * 60)
        else:
            raise Exception("Model instance created but model.model is None")
            
    except Exception as e:
        print("\n" + "=" * 60)
        print("✗ STARTUP FAILED")
        print("=" * 60)
        print(f"Error: {e}")
        print("\nAPI will NOT work properly without model loaded.")
        print("\nTo fix:")
        print("1. Ensure models/ directory exists")
        print("2. Download model files: bash download-model.sh")
        print("3. Restart the application")
        print("=" * 60)
        raise

@app.get("/")
async def root():
    return {
        "message": "ABSA API Service",
        "status": "running",
        "version": "1.0.0",
        "model_loaded": model is not None and model.model is not None,
        "timestamp": datetime.now().isoformat()
    }

@app.get("/health")
async def health_check():
    model_loaded = model is not None and model.model is not None
    
    storage_stats = {
        "scraped_games": 0,
        "analyzed_games": 0,
        "total_reviews": 0
    }
    
    try:
        scraped_path = Path(__file__).parent.parent / "storage" / "scraped_data"
        analysis_path = Path(__file__).parent.parent / "storage" / "analysis_results"
        
        if scraped_path.exists():
            txt_files = list(scraped_path.glob("*.txt"))
            appids = set()
            total_reviews = 0
            for txt_file in txt_files:
                appid = txt_file.stem.split('_')[0]
                appids.add(appid)
                try:
                    with open(txt_file, 'r', encoding='utf-8') as f:
                        total_reviews += sum(1 for _ in f)
                except:
                    pass
            storage_stats["scraped_games"] = len(appids)
            storage_stats["total_reviews"] = total_reviews
        
        if analysis_path.exists():
            analysis_files = list(analysis_path.glob("*.json"))
            analyzed_appids = set()
            for f in analysis_files:
                appid = f.stem.split('_')[0]
                analyzed_appids.add(appid)
            storage_stats["analyzed_games"] = len(analyzed_appids)
    except:
        pass
    
    return {
        "status": "healthy" if model_loaded else "degraded",
        "model_loaded": model_loaded,
        "api_version": "1.0.0",
        "storage": storage_stats,
        "timestamp": datetime.now().isoformat()
    }

@app.post("/analyze", response_model=AnalysisResponse)
async def analyze_sentiment(request: TextRequest):
    """
    Endpoint untuk analisis aspect-based sentiment dari single text
    
    Returns:
        - text: Original text
        - aspects: List of detected aspects dengan sentiment dan confidence
        - summary: Summary statistik hasil analisis
    """
    if model is None or model.model is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Model belum di-load. Pastikan checkpoint model tersedia di folder 'models/'"
        )
    
    # Validasi dan clean text
    text = clean_text(request.text)
    if not validate_text_input(text):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Text tidak valid. Panjang text harus antara 1-5000 karakter."
        )
    
    try:
        # Predict menggunakan model
        result = model.predict(text, print_result=False)
        return result
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error saat melakukan analisis: {str(e)}"
        )

@app.post("/batch-analyze")
async def batch_analyze(request: BatchRequest):
    """
    Endpoint untuk analisis batch multiple texts (dari FE yang sudah parse CSV)
    UNLIMITED - bisa handle ribuan reviews
    
    Parameters:
        - texts: Array of review texts
        - batch_size: Ukuran batch untuk processing (default 32, sesuaikan dengan RAM)
    
    Returns:
        - total_processed: Jumlah text yang diproses
        - results: List hasil analisis per text
        - statistics: Statistik sentiment keseluruhan
    """
    if model is None or model.model is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Model belum di-load. Pastikan checkpoint model tersedia di folder 'models/'"
        )
    
    total_texts = len(request.texts)
    print(f"Starting batch analysis for {total_texts} reviews...")
    
    # Validasi dan clean texts
    cleaned_texts = []
    for idx, text in enumerate(request.texts):
        cleaned = clean_text(text)
        if validate_text_input(cleaned):
            cleaned_texts.append(cleaned)
        else:
            print(f"Skipped invalid text at index {idx}")
    
    if not cleaned_texts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tidak ada text valid yang bisa diproses"
        )
    
    try:
        print(f"Processing {len(cleaned_texts)} valid texts...")
        
        # Batch predict dengan progress
        results = model.batch_predict(cleaned_texts, print_result=False)
        
        # Hitung statistik keseluruhan
        total_positive = sum(1 for r in results if r['summary']['overall_sentiment'] == 'positive')
        total_negative = sum(1 for r in results if r['summary']['overall_sentiment'] == 'negative')
        total_neutral = sum(1 for r in results if r['summary']['overall_sentiment'] == 'neutral')
        total_aspects = sum(r['summary']['total_aspects'] for r in results)
        
        print(f"✓ Batch analysis completed: {len(results)} reviews processed")
        
        return {
            "total_processed": len(results),
            "total_skipped": total_texts - len(cleaned_texts),
            "results": results,
            "statistics": {
                "total_reviews": len(results),
                "total_aspects_found": total_aspects,
                "average_aspects_per_review": round(total_aspects / len(results), 2) if results else 0,
                "sentiment_distribution": {
                    "positive": total_positive,
                    "negative": total_negative,
                    "neutral": total_neutral
                },
                "sentiment_percentage": {
                    "positive": round(total_positive / len(results) * 100, 2) if results else 0,
                    "negative": round(total_negative / len(results) * 100, 2) if results else 0,
                    "neutral": round(total_neutral / len(results) * 100, 2) if results else 0
                }
            },
            "processed_at": datetime.now().isoformat()
        }
    except Exception as e:
        print(f"✗ Error during batch analysis: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error saat melakukan batch analisis: {str(e)}"
        )

@app.post("/batch-analyze-csv")
async def batch_analyze_csv(file: UploadFile = File(...)):
    """
    Endpoint untuk upload CSV file dan batch process
    
    Format CSV yang diharapkan:
    - Column 'review' atau 'text' berisi review text
    - Atau CSV single column tanpa header
    
    Returns:
        - JSON hasil analisis dengan statistik
        - Bisa di-download sebagai CSV juga lewat /export-results
    """
    if model is None or model.model is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Model belum di-load. Pastikan checkpoint model tersedia di folder 'models/'"
        )
    
    # Validasi file type
    if not file.filename or not file.filename.endswith('.csv'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File harus berformat CSV"
        )
    
    try:
        # Read CSV file
        contents = await file.read()
        decoded = contents.decode('utf-8')
        csv_reader = csv.DictReader(io.StringIO(decoded))
        
        # Extract texts dari CSV
        texts = []
        
        # Coba berbagai nama column yang mungkin
        possible_columns = ['review', 'text', 'comment', 'content', 'description']
        
        for row in csv_reader:
            # Cari column yang berisi review text
            text = None
            for col in possible_columns:
                if col in row and row[col]:
                    text = row[col]
                    break
            
            # Jika tidak ada column yang match, ambil value pertama
            if text is None and row:
                text = list(row.values())[0]
            
            if text:
                texts.append(text)
        
        if not texts:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tidak ada text yang ditemukan di CSV. Pastikan ada column 'review' atau 'text'"
            )
        
        print(f"Found {len(texts)} reviews in CSV file: {file.filename}")
        
        # Clean texts
        cleaned_texts = [clean_text(t) for t in texts if validate_text_input(clean_text(t))]
        
        # Batch predict
        results = model.batch_predict(cleaned_texts, print_result=False)
        
        # Hitung statistik
        total_positive = sum(1 for r in results if r['summary']['overall_sentiment'] == 'positive')
        total_negative = sum(1 for r in results if r['summary']['overall_sentiment'] == 'negative')
        total_neutral = sum(1 for r in results if r['summary']['overall_sentiment'] == 'neutral')
        total_aspects = sum(r['summary']['total_aspects'] for r in results)
        
        return {
            "filename": file.filename,
            "total_processed": len(results),
            "total_skipped": len(texts) - len(cleaned_texts),
            "results": results,
            "statistics": {
                "total_reviews": len(results),
                "total_aspects_found": total_aspects,
                "average_aspects_per_review": round(total_aspects / len(results), 2) if results else 0,
                "sentiment_distribution": {
                    "positive": total_positive,
                    "negative": total_negative,
                    "neutral": total_neutral
                },
                "sentiment_percentage": {
                    "positive": round(total_positive / len(results) * 100, 2) if results else 0,
                    "negative": round(total_negative / len(results) * 100, 2) if results else 0,
                    "neutral": round(total_neutral / len(results) * 100, 2) if results else 0
                }
            },
            "processed_at": datetime.now().isoformat()
        }
        
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Error decoding CSV file. Pastikan file UTF-8 encoded"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error processing CSV: {str(e)}"
        )

@app.post("/export-results-csv")
async def export_results_csv(results: List[Dict[str, Any]]):
    """
    Export hasil analisis ke CSV file untuk di-download
    
    Request body: Array of analysis results dari endpoint batch-analyze
    
    Returns: CSV file
    """
    # Buat CSV di memory
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Header
    writer.writerow([
        'text', 
        'overall_sentiment', 
        'total_aspects', 
        'aspects_detail',
        'positive_count',
        'negative_count',
        'neutral_count'
    ])
    
    # Data
    for result in results:
        aspects_str = '; '.join([
            f"{a['aspect']}({a['sentiment']}, {a['confidence']:.2f})" 
            for a in result.get('aspects', [])
        ])
        
        summary = result.get('summary', {})
        sentiment_dist = summary.get('sentiment_distribution', {})
        
        writer.writerow([
            result.get('text', ''),
            summary.get('overall_sentiment', ''),
            summary.get('total_aspects', 0),
            aspects_str,
            sentiment_dist.get('positive', 0),
            sentiment_dist.get('negative', 0),
            sentiment_dist.get('neutral', 0)
        ])
    
    # Convert to bytes
    output.seek(0)
    
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition": f"attachment; filename=absa_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        }
    )

@app.get("/model-info")
async def get_model_info():
    if model is None or model.model is None:
        return {
            "status": "not_loaded",
            "message": "Model not loaded",
            "model_loaded": False
        }
    
    info = model.get_model_info()
    checkpoint_path = info.get("model_path", "")
    checkpoint_name = Path(checkpoint_path).name if checkpoint_path else ""
    
    metrics = {
        "apc_accuracy": None,
        "apc_f1": None,
        "ate_f1": None
    }
    
    if checkpoint_name:
        import re
        apc_acc_match = re.search(r'apcacc[_]?([\d.]+)', checkpoint_name)
        apc_f1_match = re.search(r'apcf1[_]?([\d.]+)', checkpoint_name)
        ate_f1_match = re.search(r'atef1[_]?([\d.]+)', checkpoint_name)
        
        if apc_acc_match:
            try:
                metrics["apc_accuracy"] = float(apc_acc_match.group(1))
            except:
                pass
        
        if apc_f1_match:
            try:
                metrics["apc_f1"] = float(apc_f1_match.group(1))
            except:
                pass
        
        if ate_f1_match:
            try:
                metrics["ate_f1"] = float(ate_f1_match.group(1))
            except:
                pass
    
    return {
        "model_name": "PyABSA ATEPC (google-bert/bert-base-multilingual-uncased)",
        "status": "loaded",
        "model_loaded": True,
        "checkpoint_name": checkpoint_name,
        "checkpoint_path": checkpoint_path,
        "device": info.get("device", "unknown"),
        "framework": "PyABSA",
        "capabilities": [
            "Aspect Term Extraction",
            "Aspect Sentiment Classification", 
            "Multilingual Support (English & Indonesian)",
            "Batch Processing"
        ],
        "metrics": metrics
    }

@app.get("/steam/search")
async def steam_store_search(term: str = "", language: str = "indonesian,english", country: str = "ID"):
    """
    Proxy endpoint untuk Steam Store Search API
    """
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                "https://store.steampowered.com/api/storesearch/",
                params={"term": term, "l": language, "cc": country},
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                    "Accept": "application/json"
                }
            )
            response.raise_for_status()
            return response.json()
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Steam API timeout")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error searching store: {str(e)}")

@app.get("/steam/appdetails/{appid}")
async def steam_app_details(appid: str):
    """
    Proxy endpoint untuk Steam App Details API
    """
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"https://store.steampowered.com/api/appdetails",
                params={"appids": appid},
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                    "Accept": "application/json"
                }
            )
            response.raise_for_status()
            return response.json()
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Steam API timeout")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching app details: {str(e)}")

@app.get("/steam/appreviews/{appid}")
async def steam_app_reviews(
    appid: str,
    cursor: str = "*",
    num_per_page: int = 100,
    filter: str = "all",
    language: str = "indonesian,english"
):
    """
    Proxy endpoint untuk Steam App Reviews API
    """
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"https://store.steampowered.com/appreviews/{appid}",
                params={
                    "json": 1,
                    "filter": filter,
                    "language": language,
                    "cursor": cursor,
                    "num_per_page": num_per_page
                },
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                    "Accept": "application/json",
                    "Referer": "https://store.steampowered.com/"
                }
            )
            response.raise_for_status()
            return response.json()
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Steam API timeout")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching reviews: {str(e)}")

# ==================== STEAM DATA STORAGE ENDPOINTS ====================

class SaveReviewsRequest(BaseModel):
    appid: str
    game_name: str
    reviews: List[Dict[str, Any]]

@app.post("/steam/save-scraped-reviews")
async def save_scraped_reviews(request: SaveReviewsRequest):
    """
    Simpan scraped reviews ke CSV dengan data cleaning.
    
    Cleaning steps:
    1. Case folding (lowercase)
    2. Remove HTML tags
    3. Remove URLs
    4. Filter: hanya a-z, 0-9, spasi
    """
    try:
        # Clean reviews
        cleaned_reviews = clean_reviews_batch(request.reviews)
        
        if not cleaned_reviews:
            raise HTTPException(
                status_code=400,
                detail="Semua reviews kosong setelah cleaning"
            )
        
        # Setup storage path
        storage_path = Path(__file__).parent.parent / "storage" / "scraped_data"
        storage_path.mkdir(parents=True, exist_ok=True)
        
        # Hapus file lama dengan appid yang sama (TXT)
        for old_file in storage_path.glob(f"{request.appid}_*.txt"):
            old_file.unlink()
        
        # Hapus analysis status lama (karena data berubah, analysis tidak valid)
        status_path = Path(__file__).parent.parent / "storage" / "analysis_status"
        if status_path.exists():
            for old_status in status_path.glob(f"{request.appid}.json"):
                old_status.unlink()
                print(f"Deleted old analysis status: {old_status}")
        
        # Hapus analysis results lama (karena based on old CSV)
        results_path = Path(__file__).parent.parent / "storage" / "analysis_results"
        if results_path.exists():
            for old_result in results_path.glob(f"{request.appid}_*.json"):
                old_result.unlink()
                print(f"Deleted old analysis result: {old_result}")
        
        # Buat filename dengan timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{request.appid}_{timestamp}.txt"
        file_path = storage_path / filename
        
        # Simpan ke TXT (1 review per line, TANPA KUTIP!)
        with open(file_path, 'w', encoding='utf-8') as f:
            for review in cleaned_reviews:
                f.write(review.get('review', '') + '\n')
        
        return {
            "success": True,
            "file_path": str(file_path),
            "filename": filename,
            "total_saved": len(cleaned_reviews),
            "total_cleaned": len(request.reviews) - len(cleaned_reviews)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error saving reviews: {str(e)}")

@app.get("/steam/scraping-history/{appid}")
async def get_scraping_history(appid: str):
    """
    Cek history scraping untuk appid tertentu.
    """
    try:
        storage_path = Path(__file__).parent.parent / "storage" / "scraped_data"
        
        if not storage_path.exists():
            return {
                "exists": False,
                "total_scraped": 0,
                "last_scraped": None,
                "file_path": None
            }
        
        # Cari file dengan appid
        files = list(storage_path.glob(f"{appid}_*.txt"))
        
        if not files:
            return {
                "exists": False,
                "total_scraped": 0,
                "last_scraped": None,
                "file_path": None
            }
        
        # Ambil file terbaru
        latest_file = max(files, key=lambda f: f.stat().st_mtime)
        
        # Hitung total rows
        with open(latest_file, 'r', encoding='utf-8') as f:
            total_rows = sum(1 for _ in f)  # Tanpa header
        
        # Parse timestamp dari filename
        timestamp_str = latest_file.stem.split('_', 1)[1]  # Extract timestamp part
        last_scraped = datetime.strptime(timestamp_str, "%Y%m%d_%H%M%S")
        
        return {
            "exists": True,
            "total_scraped": total_rows,
            "last_scraped": last_scraped.strftime("%d %b %Y %H:%M"),
            "file_path": str(latest_file),
            "filename": latest_file.name
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error checking history: {str(e)}")

@app.get("/analysis/scraped-games")
async def get_scraped_games():
    """
    List semua game yang sudah di-scrape beserta status analisisnya.
    """
    try:
        scraped_path = Path(__file__).parent.parent / "storage" / "scraped_data"
        analysis_path = Path(__file__).parent.parent / "storage" / "analysis_results"
        
        if not scraped_path.exists():
            return {"games": []}
        
        # Group files by appid
        games_dict = {}
        for txt_file in scraped_path.glob("*.txt"):
            # Parse filename: {appid}_{timestamp}.txt
            parts = txt_file.stem.split('_')
            if len(parts) >= 2:
                appid = parts[0]
                timestamp_str = '_'.join(parts[1:])
                
                try:
                    scraped_date = datetime.strptime(timestamp_str, "%Y%m%d_%H%M%S")
                    
                    # Count reviews
                    with open(txt_file, 'r', encoding='utf-8') as f:
                        total_reviews = sum(1 for _ in f)
                    
                    # Check if analyzed
                    analyzed = False
                    analysis_date = None
                    if analysis_path.exists():
                        analysis_files = list(analysis_path.glob(f"{appid}_*.json"))
                        if analysis_files:
                            analyzed = True
                            latest_analysis = max(analysis_files, key=lambda f: f.stat().st_mtime)
                            # Parse analysis timestamp
                            analysis_parts = latest_analysis.stem.split('_')
                            if len(analysis_parts) >= 2:
                                analysis_timestamp = '_'.join(analysis_parts[1:])
                                try:
                                    analysis_dt = datetime.strptime(analysis_timestamp, "%Y%m%d_%H%M%S")
                                    analysis_date = analysis_dt.strftime("%d %b %Y %H:%M")
                                except:
                                    pass
                    
                    # Simpan atau update jika lebih baru
                    if appid not in games_dict or scraped_date > games_dict[appid]['scraped_date_obj']:
                        games_dict[appid] = {
                            'appid': appid,
                            'total_reviews': total_reviews,
                            'scraped_date': scraped_date.strftime("%d %b %Y %H:%M"),
                            'scraped_date_obj': scraped_date,
                            'analyzed': analyzed,
                            'analysis_date': analysis_date,
                            'txt_filename': txt_file.name
                        }
                except:
                    continue
        
        # Convert to list dan fetch game details dari Steam API
        games_list = []
        for game in games_dict.values():
            del game['scraped_date_obj']  # Remove helper field
            games_list.append(game)
        
        # Sort by scraped_date descending
        games_list.sort(key=lambda x: x['scraped_date'], reverse=True)
        
        return {"games": games_list}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching scraped games: {str(e)}")

def _background_analyze(appid: str, reviews: list, batch_size: int = 32):
    """
    Background thread untuk analisis reviews.
    """
    status_path = Path(__file__).parent.parent / "storage" / "analysis_status"
    analysis_path = Path(__file__).parent.parent / "storage" / "analysis_results"
    lock_path = Path(__file__).parent.parent / "storage" / "locks"
    
    status_file = status_path / f"{appid}.json"
    lock_file = lock_path / "analysis.lock"
    
    try:
        # Update status: processing
        start_time = time.time()
        status_data = {
            "status": "processing",
            "progress": 0,
            "total": len(reviews),
            "start_time": datetime.now().isoformat(),
            "estimated_seconds": None,
            "sample_review": None
        }
        with open(status_file, 'w', encoding='utf-8') as f:
            json.dump(status_data, f, ensure_ascii=False, indent=2)
        
        # Process reviews
        all_aspects = {}
        overall_sentiment = {"positive": 0, "negative": 0, "neutral": 0}
        processed_count = 0
        sample_review = None
        longest_by_sentiment = {
            "positive": {"text": "", "result": None},
            "negative": {"text": "", "result": None},
            "neutral": {"text": "", "result": None}
        }
        
        # Benchmark first 10 reviews untuk estimasi
        benchmark_start = time.time()
        benchmark_count = min(10, len(reviews))
        
        # Process in batches for efficiency
        for batch_start in range(0, len(reviews), batch_size):
            batch_end = min(batch_start + batch_size, len(reviews))
            batch = reviews[batch_start:batch_end]
            
            # Process each review in current batch
            for text in batch:
                try:
                    result = model.predict(text)
                    
                    # Track longest review for each sentiment
                    overall_sent = result.get('summary', {}).get('overall_sentiment', '').lower()
                    if overall_sent in ['positive', 'negative', 'neutral'] and result.get('aspects'):
                        if len(text) > len(longest_by_sentiment[overall_sent]["text"]):
                            longest_by_sentiment[overall_sent] = {
                                "text": text,
                                "result": result
                            }
                    
                    # Aggregate aspects
                    if 'aspects' in result:
                        for aspect_data in result['aspects']:
                            aspect = aspect_data['aspect'].lower()
                            sentiment = aspect_data['sentiment'].lower()
                            
                            if aspect not in all_aspects:
                                all_aspects[aspect] = {"positive": 0, "negative": 0, "neutral": 0}
                            
                            if sentiment in ['positive', 'negative', 'neutral']:
                                all_aspects[aspect][sentiment] += 1
                                overall_sentiment[sentiment] += 1
                    
                    processed_count += 1
                    
                    # Update estimation after benchmark
                    if processed_count == benchmark_count:
                        elapsed = time.time() - benchmark_start
                        avg_time = elapsed / benchmark_count
                        remaining = len(reviews) - processed_count
                        estimated_seconds = int(remaining * avg_time)
                        status_data['estimated_seconds'] = estimated_seconds
                        
                except Exception as e:
                    print(f"Error processing review: {e}")
                    continue
            
            # Update status after each batch (more efficient than every 50 reviews)
            elapsed = time.time() - start_time
            if processed_count > benchmark_count:
                avg_time = elapsed / processed_count
                remaining = len(reviews) - processed_count
                estimated_seconds = int(remaining * avg_time)
            else:
                estimated_seconds = status_data.get('estimated_seconds')
            
            status_data.update({
                "progress": processed_count,
                "total": len(reviews),
                "sample_review": sample_review,
                "estimated_seconds": estimated_seconds
            })
            with open(status_file, 'w', encoding='utf-8') as f:
                json.dump(status_data, f, ensure_ascii=False, indent=2)
            
            print(f"Batch {batch_start//batch_size + 1}: Processed {processed_count}/{len(reviews)} reviews...")
        
        # Determine dominant sentiment
        dominant_sentiment = max(overall_sentiment, key=overall_sentiment.get)
        
        # Select longest review based on dominant sentiment
        if longest_by_sentiment[dominant_sentiment]["result"]:
            selected = longest_by_sentiment[dominant_sentiment]
            sample_review = {
                "text": selected["text"],
                "aspects": selected["result"]['aspects'],
                "overall_sentiment": dominant_sentiment
            }
        
        # Sort aspects
        sorted_aspects = dict(
            sorted(all_aspects.items(), key=lambda x: sum(x[1].values()), reverse=True)
        )
        
        # Save result
        timestamp = datetime.now()
        result_data = {
            "appid": appid,
            "total_reviews": len(reviews),
            "processed_reviews": processed_count,
            "analyzed_date": timestamp.strftime("%d %b %Y %H:%M"),
            "aspects": sorted_aspects,
            "overall_sentiment": overall_sentiment,
            "sample_review": sample_review
        }
        
        # Hapus file analisis lama
        for old_file in analysis_path.glob(f"{appid}_*.json"):
            old_file.unlink()
        
        result_filename = f"{appid}_{timestamp.strftime('%Y%m%d_%H%M%S')}.json"
        result_path = analysis_path / result_filename
        
        with open(result_path, 'w', encoding='utf-8') as f:
            json.dump(result_data, f, ensure_ascii=False, indent=2)
        
        # Update status: completed
        status_data.update({
            "status": "completed",
            "progress": processed_count,
            "estimated_seconds": 0,
            "result_file": result_filename
        })
        with open(status_file, 'w', encoding='utf-8') as f:
            json.dump(status_data, f, ensure_ascii=False, indent=2)
        
        print(f"✓ Analysis completed: {processed_count} reviews")
        
    except Exception as e:
        print(f"✗ Analysis failed: {e}")
        # Update status: error
        status_data = {
            "status": "error",
            "error": str(e),
            "progress": processed_count if 'processed_count' in locals() else 0,
            "total": len(reviews)
        }
        with open(status_file, 'w', encoding='utf-8') as f:
            json.dump(status_data, f, ensure_ascii=False, indent=2)
    
    finally:
        # Remove lock
        if lock_file.exists():
            lock_file.unlink()

@app.post("/analysis/analyze-game/{appid}")
async def analyze_game(appid: str, batch_size: int = 32):
    """
    Start background analysis untuk game reviews.
    Returns immediately, proses berjalan di background.
    """
    try:
        # Path storage
        scraped_path = Path(__file__).parent.parent / "storage" / "scraped_data"
        status_path = Path(__file__).parent.parent / "storage" / "analysis_status"
        lock_path = Path(__file__).parent.parent / "storage" / "locks"
        
        status_path.mkdir(parents=True, exist_ok=True)
        lock_path.mkdir(parents=True, exist_ok=True)
        
        # Check lock - hanya 1 analisis berjalan
        lock_file = lock_path / "analysis.lock"
        if lock_file.exists():
            # Check if lock is stale (>1 hour)
            if time.time() - lock_file.stat().st_mtime < 3600:
                raise HTTPException(status_code=409, detail="Another analysis is in progress. Please wait.")
            else:
                lock_file.unlink()  # Remove stale lock
        
        # Cari TXT file
        txt_files = list(scraped_path.glob(f"{appid}_*.txt"))
        if not txt_files:
            raise HTTPException(status_code=404, detail=f"No scraped data found for appid {appid}")
        
        txt_file = max(txt_files, key=lambda f: f.stat().st_mtime)
        
        # Baca reviews (1 review per line)
        reviews = []
        with open(txt_file, 'r', encoding='utf-8') as f:
            for line in f:
                text = line.strip()
                if text:
                    reviews.append(text)
        
        if not reviews:
            raise HTTPException(status_code=400, detail="TXT file is empty")
        
        if model is None:
            raise HTTPException(status_code=503, detail="Model not loaded")
        
        # Create lock
        lock_file.touch()
        
        # Start background thread
        thread = threading.Thread(
            target=_background_analyze,
            args=(appid, reviews, batch_size),
            daemon=True
        )
        thread.start()
        
        return {
            "success": True,
            "message": "Analysis started in background",
            "appid": appid,
            "total_reviews": len(reviews)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error starting analysis: {str(e)}")

@app.get("/analysis/status/{appid}")
async def get_analysis_status(appid: str):
    """
    Get status analisis yang sedang berjalan atau terakhir.
    Untuk polling progress dari frontend.
    """
    try:
        status_path = Path(__file__).parent.parent / "storage" / "analysis_status"
        status_file = status_path / f"{appid}.json"
        
        if not status_file.exists():
            return {"status": "not_started"}
        
        with open(status_file, 'r', encoding='utf-8') as f:
            status_data = json.load(f)
        
        # Calculate progress percentage
        if status_data.get('total', 0) > 0:
            progress_percent = int((status_data.get('progress', 0) / status_data['total']) * 100)
            status_data['progress_percent'] = progress_percent
        
        return status_data
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching status: {str(e)}")

@app.get("/analysis/results/{appid}")
async def get_analysis_results(appid: str):
    """
    Get hasil analisis untuk game tertentu.
    """
    try:
        analysis_path = Path(__file__).parent.parent / "storage" / "analysis_results"
        
        if not analysis_path.exists():
            raise HTTPException(status_code=404, detail="No analysis results found")
        
        # Cari file analisis untuk appid ini
        result_files = list(analysis_path.glob(f"{appid}_*.json"))
        
        if not result_files:
            raise HTTPException(status_code=404, detail=f"No analysis results found for appid {appid}")
        
        # Ambil file terbaru
        latest_file = max(result_files, key=lambda f: f.stat().st_mtime)
        
        # Read JSON
        with open(latest_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        return data
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching analysis results: {str(e)}")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
