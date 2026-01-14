import re
from typing import List

import re

def clean_review_text(text: str, max_words: int = 150) -> str:
    if not text or not isinstance(text, str):
        return ""

    # 1. Lowercase
    text = text.lower()

    # 2. Remove all quotes (normal + smart quotes)
    quotes = ['"', "'", '`', '“', '”', '‘', '’']
    for q in quotes:
        text = text.replace(q, '')

    # 3. Remove HTML tags
    text = re.sub(r'<[^>]+>', ' ', text)

    # 4. Remove URLs
    text = re.sub(r'http\S+|www\.\S+', ' ', text)

    # 5. Remove emails
    text = re.sub(r'\S+@\S+', ' ', text)

    # 6. Keep only a-z, 0-9, space, comma, dot
    text = re.sub(r'[^a-z0-9\s,.]', ' ', text)

    # 7. Normalize dots
    text = re.sub(r'\.{2,}', '.', text)

    # 8. Normalize spaces
    text = re.sub(r'\s+', ' ', text).strip()

    # 9. Truncate words for ABSA
    words = text.split()
    if len(words) > max_words:
        text = ' '.join(words[:max_words])

    return text



def clean_reviews_batch(reviews: List[dict]) -> List[dict]:
    """
    Clean batch of reviews and filter out reviews with less than 4 words
    """
    cleaned = []
    for review in reviews:
        if not review or 'review' not in review:
            continue
        
        cleaned_text = clean_review_text(review['review'])
        
        # Skip if empty after cleaning
        if not cleaned_text:
            continue
        
        # Skip jika tidak ada huruf atau angka (cuma koma, titik, spasi)
        if not re.search(r'[a-z0-9]', cleaned_text):
            continue
        
        # Hitung kata yang benar (minimal 2 karakter dan ada huruf/angka)
        words = cleaned_text.split()
        valid_words = [w for w in words if len(w) >= 2 and re.search(r'[a-z0-9]', w)]
        
        # Skip if less than 5 valid words
        if len(valid_words) < 5:
            continue
            
        cleaned.append({
            **review,
            'review': cleaned_text
        })
    
    return cleaned


def validate_cleaned_text(text: str) -> bool:
    if not text:
        return False
    return bool(re.match(r'^[a-z0-9\s,.]+$', text))
