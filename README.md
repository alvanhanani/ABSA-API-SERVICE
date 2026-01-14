# ABSA API Service

API untuk Aspect-Based Sentiment Analysis menggunakan PyABSA dengan model microsoft/mdeberta-v3-base.

## Setup

### 1. Install Dependencies
```powershell
cd D:\absa_app\api_service
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Simpan Model Checkpoint

**PENTING:** Simpan checkpoint hasil training Anda ke folder `models/`

```
api_service/
├── models/
│   └── <nama_checkpoint>/          # Letakkan checkpoint Anda di sini
│       ├── config.json
│       ├── pytorch_model.bin
│       └── ... (file checkpoint lainnya)
├── src/
│   ├── app.py
│   ├── model.py
│   └── utils.py
└── requirements.txt
```

**Contoh:**
- Dari hasil training, folder checkpoint biasanya ada di: `checkpoints/fast_lcf_atepc_microsoft_mdeberta_v3_base_<timestamp>/`
- Copy seluruh folder tersebut ke `api_service/models/`

### 3. Run API Server

```powershell
# Dari folder api_service
cd D:\absa_app\api_service
.\venv\Scripts\Activate.ps1

# Run server
python src/app.py
```

Server akan berjalan di: `http://localhost:8000`

## API Endpoints

### 1. Health Check
```
GET /
```

**Response:**
```json
{
  "message": "ABSA API Service",
  "status": "running",
  "version": "1.0.0",
  "model_loaded": true
}
```

### 2. Analyze Single Text (Prediksi Satuan)
```
POST /analyze
```

**Request Body:**
```json
{
  "text": "Game terus crash setiap match sangat menjengkelkan, pahal game nya seru apalagi cerita nya menarik banget"
}
```

**Response:**
```json
{
  "text": "Game terus crash...",
  "aspects": [
    {
      "aspect": "crash",
      "sentiment": "negative",
      "confidence": 0.9542
    },
    {
      "aspect": "game",
      "sentiment": "positive",
      "confidence": 0.8731
    },
    {
      "aspect": "cerita",
      "sentiment": "positive",
      "confidence": 0.9123
    }
  ],
  "summary": {
    "total_aspects": 3,
    "overall_sentiment": "positive",
    "sentiment_distribution": {
      "positive": 2,
      "negative": 1,
      "neutral": 0
    }
  }
}
```

### 3. Batch Analyze
```
POST /batch-analyze
```

**Request Body:**
```json
{
  "texts": [
    "Game keeps crashing every match which is really frustrating",
    "Graphics look stunning but the texture quality varies inconsistently"
  ]
}
```

**Response:**
```json
{
  "total": 2,
  "results": [
    {
      "text": "Game keeps crashing...",
      "aspects": [...],
      "summary": {...}
    },
    {
      "text": "Graphics look stunning...",
      "aspects": [...],
      "summary": {...}
    }
  ]
}
```

### 4. Model Info
```
GET /model-info
```

**Response:**
```json
{
  "model_name": "PyABSA ATEPC (microsoft/mdeberta-v3-base)",
  "status": "loaded",
  "checkpoint_path": "D:\\absa_app\\api_service\\models",
  "device": "cuda",
  "framework": "PyABSA",
  "capabilities": [
    "aspect_term_extraction",
    "aspect_sentiment_classification",
    "multilingual_support (English & Indonesian)"
  ]
}
```

## Testing dengan cURL

### Test Analyze
```powershell
curl -X POST "http://localhost:8000/analyze" `
  -H "Content-Type: application/json" `
  -d '{\"text\": \"Game terus crash setiap match sangat menjengkelkan\"}'
```

### Test Batch Analyze
```powershell
curl -X POST "http://localhost:8000/batch-analyze" `
  -H "Content-Type: application/json" `
  -d '{\"texts\": [\"Game keeps crashing\", \"Graphics are amazing\"]}'
```

## Swagger Documentation

Akses interactive API docs di:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## Notes

- API support bahasa Indonesia dan English
- Maximum text length: 5000 karakter
- Maximum batch size: 100 texts
- Model otomatis menggunakan GPU jika tersedia, CPU jika tidak
