import os
from typing import Dict, List, Any, Optional
import torch
from pyabsa import AspectTermExtraction as ATEPC
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")

class ABSAModel:
    
    def __init__(self, checkpoint_path: Optional[str] = None):
        self.checkpoint_path = checkpoint_path or os.path.join(
            os.path.dirname(os.path.dirname(__file__)), 
            "models"
        )
        self.model = None
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        print(f"Using device: {self.device}")
        
    def _ensure_model_files(self):
        """Pastikan file model tersedia, download jika perlu"""
        model_dir = Path(self.checkpoint_path) / "fast_lcf_atepc_steamgame_cdw_apcacc_83.5_apcf1_61.01_atef1_98.82"
        state_dict = model_dir / "fast_lcf_atepc.state_dict"
        
        # Cek apakah file state_dict ada (file paling besar)
        if not state_dict.exists():
            print("⚠ State dict file not found, attempting to download from cloud...")
            try:
                from download_model import download_model_files
                if download_model_files():
                    print("✓ Model files downloaded successfully")
                else:
                    raise Exception("Failed to download model files")
            except Exception as e:
                print(f"✗ Error downloading model: {e}")
                raise FileNotFoundError(
                    "Model state_dict not found and download failed. "
                    "Please download model files manually or set proper environment variables."
                )
        
    def load_model(self):
        try:
            # Pastikan model files ada
            self._ensure_model_files()
            
            if os.path.exists(self.checkpoint_path):
                print(f"Loading model from: {self.checkpoint_path}")
                self.model = ATEPC.AspectExtractor(
                    checkpoint=self.checkpoint_path,
                    auto_device=self.device
                )
                print(f"✓ Model loaded successfully from {self.checkpoint_path}")
            else:
                raise FileNotFoundError(
                    f"Checkpoint path tidak ditemukan: {self.checkpoint_path}\n"
                    f"Silakan simpan checkpoint model Anda di folder 'models/'"
                )
        except Exception as e:
            print(f"✗ Error loading model: {e}")
            raise
    
    def predict(self, text: str, print_result: bool = False) -> Dict[str, Any]:
        if not self.model:
            raise ValueError(
                "Model belum di-load. Jalankan load_model() terlebih dahulu."
            )
        
        try:
            # Import split_text function
            import sys
            from pathlib import Path
            src_dir = Path(__file__).parent
            if str(src_dir) not in sys.path:
                sys.path.insert(0, str(src_dir))
            from utils import split_text
            
            # Check word count - split kalau lebih dari 150 kata
            word_count = len(text.split())
            
            if word_count > 150:
                # Split text jadi chunks
                chunks = split_text(text, limit=150, overlap=20)
                
                # Process setiap chunk
                all_aspects = []
                all_raw_results = []
                
                for chunk in chunks:
                    chunk_result = self.model.predict(
                        text=chunk,
                        print_result=print_result,
                        save_result=False,
                        ignore_error=True,
                        eval_batch_size=32
                    )
                    all_raw_results.append(chunk_result)
                
                # Combine results dari semua chunks
                combined_result = self._combine_chunk_results(text, all_raw_results)
                return combined_result
            else:
                # Text pendek, process langsung
                result = self.model.predict(
                    text=text,
                    print_result=print_result,
                    save_result=False,
                    ignore_error=True,
                    eval_batch_size=32
                )
                
                formatted_result = self._format_prediction(text, result)
                return formatted_result
            
        except Exception as e:
            print(f"Error during prediction: {e}")
            raise
    
    def _combine_chunk_results(self, original_text: str, chunk_results: List) -> Dict[str, Any]:
        """
        Combine hasil prediksi dari multiple chunks jadi satu result.
        Menggabungkan aspects dan menghitung sentiment overall.
        """
        all_aspects = []
        aspect_tracker = {}  # Track duplicate aspects
        
        for chunk_result in chunk_results:
            if hasattr(chunk_result, 'aspect') or isinstance(chunk_result, dict):
                if isinstance(chunk_result, dict):
                    aspect_list = chunk_result.get('aspect', [])
                    sentiment_list = chunk_result.get('sentiment', [])
                    confidence_list = chunk_result.get('confidence', [])
                else:
                    aspect_list = getattr(chunk_result, 'aspect', [])
                    sentiment_list = getattr(chunk_result, 'sentiment', [])
                    confidence_list = getattr(chunk_result, 'confidence', [])
                
                for i, aspect in enumerate(aspect_list):
                    # Filter: only include aspects with 3 words or less
                    word_count = len(aspect.split())
                    if word_count <= 3:
                        sentiment = sentiment_list[i] if i < len(sentiment_list) else "neutral"
                        confidence = confidence_list[i] if i < len(confidence_list) else 0.0
                        
                        # Track untuk avoid duplicate aspects
                        aspect_key = aspect.lower()
                        if aspect_key not in aspect_tracker:
                            aspect_tracker[aspect_key] = {
                                "aspect": aspect,
                                "sentiment": sentiment,
                                "confidence": confidence,
                                "count": 1
                            }
                        else:
                            # Kalau ada duplicate, ambil yang confidence lebih tinggi
                            if confidence > aspect_tracker[aspect_key]["confidence"]:
                                aspect_tracker[aspect_key]["sentiment"] = sentiment
                                aspect_tracker[aspect_key]["confidence"] = confidence
                            aspect_tracker[aspect_key]["count"] += 1
        
        # Convert dari tracker ke list
        for data in aspect_tracker.values():
            all_aspects.append({
                "aspect": data["aspect"],
                "sentiment": data["sentiment"],
                "confidence": round(data["confidence"], 4)
            })
        
        # Calculate sentiment distribution
        sentiment_scores = {"positive": 0.0, "negative": 0.0, "neutral": 0.0}
        sentiment_counts = {"positive": 0, "negative": 0, "neutral": 0}
        
        for asp in all_aspects:
            sentiment = asp.get("sentiment", "neutral").lower()
            confidence = asp.get("confidence", 0.0)
            
            if sentiment in sentiment_counts:
                sentiment_counts[sentiment] += 1
                sentiment_scores[sentiment] += confidence
        
        # Determine overall sentiment
        if sentiment_scores["positive"] > sentiment_scores["negative"] and sentiment_scores["positive"] > sentiment_scores["neutral"]:
            overall_sentiment = "positive"
        elif sentiment_scores["negative"] > sentiment_scores["positive"] and sentiment_scores["negative"] > sentiment_scores["neutral"]:
            overall_sentiment = "negative"
        else:
            overall_sentiment = "neutral"
        
        return {
            "text": original_text,
            "aspects": all_aspects,
            "summary": {
                "total_aspects": len(all_aspects),
                "filtered_aspects": 0,  # Already filtered in loop
                "overall_sentiment": overall_sentiment,
                "sentiment_distribution": sentiment_counts,
                "chunked": True,
                "chunks_processed": len(chunk_results)
            }
        }
    
    def _format_prediction(self, text: str, raw_result) -> Dict[str, Any]:
        aspects = []
        filtered_count = 0  # Track filtered aspects
        
        if hasattr(raw_result, 'aspect') or isinstance(raw_result, dict):
            if isinstance(raw_result, dict):
                aspect_list = raw_result.get('aspect', [])
                sentiment_list = raw_result.get('sentiment', [])
                confidence_list = raw_result.get('confidence', [])
            else:
                aspect_list = getattr(raw_result, 'aspect', [])
                sentiment_list = getattr(raw_result, 'sentiment', [])
                confidence_list = getattr(raw_result, 'confidence', [])
            
            for i, aspect in enumerate(aspect_list):
                # Filter: only include aspects with 3 words or less
                word_count = len(aspect.split())
                if word_count <= 3:
                    aspect_data = {
                        "aspect": aspect,
                        "sentiment": sentiment_list[i] if i < len(sentiment_list) else "neutral",
                        "confidence": round(confidence_list[i], 4) if i < len(confidence_list) else 0.0
                    }
                    aspects.append(aspect_data)
                else:
                    filtered_count += 1
        
        sentiment_scores = {"positive": 0.0, "negative": 0.0, "neutral": 0.0}
        sentiment_counts = {"positive": 0, "negative": 0, "neutral": 0}
        
        for asp in aspects:
            sentiment = asp.get("sentiment", "neutral").lower()
            confidence = asp.get("confidence", 0.0)
            
            if sentiment in sentiment_counts:
                sentiment_counts[sentiment] += 1
                sentiment_scores[sentiment] += confidence
        
        if sentiment_scores["positive"] > sentiment_scores["negative"] and sentiment_scores["positive"] > sentiment_scores["neutral"]:
            overall_sentiment = "positive"
        elif sentiment_scores["negative"] > sentiment_scores["positive"] and sentiment_scores["negative"] > sentiment_scores["neutral"]:
            overall_sentiment = "negative"
        else:
            overall_sentiment = "neutral"
        
        return {
            "text": text,
            "aspects": aspects,
            "summary": {
                "total_aspects": len(aspects),
                "filtered_aspects": filtered_count,
                "overall_sentiment": overall_sentiment,
                "sentiment_distribution": sentiment_counts
            }
        }
    
    def batch_predict(self, texts: List[str], print_result: bool = False) -> List[Dict[str, Any]]:
        if not self.model:
            raise ValueError(
                "Model belum di-load. Jalankan load_model() terlebih dahulu."
            )
        
        results = []
        try:
            for text in texts:
                result = self.predict(text, print_result=print_result)
                results.append(result)
        except Exception as e:
            print(f"Error during batch prediction: {e}")
            raise
            
        return results
    
    def get_model_info(self) -> Dict[str, Any]:
        return {
            "model_path": self.checkpoint_path,
            "device": self.device,
            "status": "loaded" if self.model else "not_loaded",
            "framework": "PyABSA"
        }

_model_instance = None

def get_model_instance(checkpoint_path: Optional[str] = None) -> ABSAModel:
    global _model_instance
    if _model_instance is None:
        _model_instance = ABSAModel(checkpoint_path)
        _model_instance.load_model()
    return _model_instance
