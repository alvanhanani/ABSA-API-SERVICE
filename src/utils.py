import re
from typing import List, Dict, Any
import json
from datetime import datetime

def split_text(text: str, limit: int = 150, overlap: int = 20) -> List[str]:
    """
    Split panjang text jadi chunks untuk avoid model overload.
    
    Args:
        text: Text yang mau dipecah
        limit: Maksimal kata per chunk (default: 150)
        overlap: Kata yang overlap antar chunk (default: 20)
    
    Returns:
        List of text chunks
    """
    words = text.split()
    chunks = []
    
    # Kalau katanya sedikit, langsung return
    if len(words) <= limit:
        return [text]
    
    # Kalau panjang, potong-potong dengan overlap
    for i in range(0, len(words), limit - overlap):
        # Ambil potongan kata dari i sampai i+limit
        chunk_words = words[i : i + limit]
        chunk_text = " ".join(chunk_words)
        chunks.append(chunk_text)
        
        # Break kalau sudah sampai akhir
        if i + limit >= len(words):
            break
    
    return chunks

def clean_text(text: str) -> str:
    text = re.sub(r'\s+', ' ', text)
    text = text.strip()
    return text

def validate_text_input(text: str, min_length: int = 1, max_length: int = 5000) -> bool:
    if not text or not isinstance(text, str):
        return False
    
    text_length = len(text.strip())
    return min_length <= text_length <= max_length

def format_prediction_result(raw_result: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "text": raw_result.get("text", ""),
        "sentiment": raw_result.get("sentiment", "neutral"),
        "confidence": round(raw_result.get("confidence", 0.0), 4),
        "aspects": raw_result.get("aspects", []),
        "timestamp": datetime.now().isoformat()
    }

def batch_process_texts(texts: List[str], batch_size: int = 10) -> List[List[str]]:
    batches = []
    for i in range(0, len(texts), batch_size):
        batches.append(texts[i:i + batch_size])
    return batches

def save_predictions_to_file(predictions: List[Dict], filepath: str = "predictions.json"):
    try:
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(predictions, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        print(f"Error saving predictions: {e}")
        return False

def load_predictions_from_file(filepath: str = "predictions.json") -> List[Dict]:
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading predictions: {e}")
        return []

def calculate_sentiment_statistics(predictions: List[Dict]) -> Dict[str, Any]:
    if not predictions:
        return {
            "total": 0,
            "positive": 0,
            "negative": 0,
            "neutral": 0
        }
    
    stats = {
        "total": len(predictions),
        "positive": 0,
        "negative": 0,
        "neutral": 0,
        "average_confidence": 0.0
    }
    
    total_confidence = 0
    for pred in predictions:
        sentiment = pred.get("sentiment", "neutral").lower()
        if sentiment in stats:
            stats[sentiment] += 1
        total_confidence += pred.get("confidence", 0.0)
    
    stats["average_confidence"] = round(total_confidence / len(predictions), 4)
    
    return stats
