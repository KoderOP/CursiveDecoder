"""
Transcription Agent.
Transcribes handwritten text from images using Google Cloud Vision DOCUMENT_TEXT_DETECTION,
including a local SQLite cache layer and an offline mock fallback mode.
"""

import os
from typing import Dict, Any, List, Tuple
from pathlib import Path

import config
import database
from agents.base import BaseAgent

class TranscriptionAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="TranscriptionAgent",
            instruction="Takes an image of a handwritten document and extracts raw text along with word-level confidence scores."
        )

    def run(self, image_path: str) -> Dict[str, Any]:
        """
        Transcribes the image. Uses local SQLite cache to avoid API charges.
        Falls back to Mock mode if configured or if Vision credentials are missing.
        """
        image_path_obj = Path(image_path)
        if not image_path_obj.exists():
            raise FileNotFoundError(f"Image file not found at: {image_path}")

        # 1. Read file bytes and calculate hash
        with open(image_path, "rb") as f:
            image_bytes = f.read()
        image_hash = database.compute_image_hash(image_bytes)

        # 2. Check local response cache
        cached = database.get_cached_response(image_hash)
        if cached:
            print(f"[INFO] Using cached Vision response for image: {image_path_obj.name}")
            return cached

        # 3. Cache Miss - Proceed to call API or Fallback
        use_mock = config.MOCK_MODE or not config.is_vision_configured()
        
        if use_mock:
            print(f"[INFO] OCR Cache Miss. Using OFFLINE MOCK mode for: {image_path_obj.name}")
            result = self._get_mock_response(image_path_obj.name)
        else:
            print(f"[INFO] OCR Cache Miss. CALLING LIVE GCP Vision API for: {image_path_obj.name}")
            result = self._call_vision_api(image_bytes)

        # 4. Save to cache
        database.save_cached_response(image_hash, result)
        return result

    def _call_vision_api(self, image_bytes: bytes) -> Dict[str, Any]:
        """Calls Google Cloud Vision API and parses text + word confidence."""
        from google.cloud import vision
        
        client = vision.ImageAnnotatorClient()
        image = vision.Image(content=image_bytes)
        
        response = client.document_text_detection(image=image)
        
        if response.error.message:
            raise RuntimeError(f"Vision API Error: {response.error.message}")
            
        annotation = response.full_text_annotation
        if not annotation:
            return {"text": "", "words": []}

        words_data = []
        word_index = 0
        
        for page in annotation.pages:
            for block in page.blocks:
                for paragraph in block.paragraphs:
                    for word in paragraph.words:
                        # Reconstruct the word from individual symbols
                        word_text = "".join([symbol.text for symbol in word.symbols])
                        # Google Cloud Vision word object has a confidence float (0.0 to 1.0)
                        confidence = getattr(word, "confidence", 0.0)
                        
                        words_data.append({
                            "word": word_text,
                            "confidence": round(float(confidence), 4),
                            "index": word_index
                        })
                        word_index += 1
                        
        return {
            "text": annotation.text,
            "words": words_data
        }

    def _get_mock_response(self, filename: str) -> Dict[str, Any]:
        """Provides high-quality realistic mock responses with deliberate low confidence words."""
        # Clean name for key matching
        name_key = filename.lower()
        
        # Scenario A: Letter from Valley Forge
        if "letter" in name_key or "valley" in name_key or "forge" in name_key:
            raw_text = (
                "Dearest Friend, I write to you in great haste. The winter at Valley Forge has "
                "been exceeding cold and our supplies are running low. Yesterday, we received "
                "word that General Washington will visit our camp."
            )
            # Low confidence values for words: "haste" (0.42), "Forge" (0.35), "exceeding" (0.48), "supplies" (0.39)
            words = [
                {"word": "Dearest", "confidence": 0.98},
                {"word": "Friend,", "confidence": 0.96},
                {"word": "I", "confidence": 0.99},
                {"word": "write", "confidence": 0.95},
                {"word": "to", "confidence": 0.99},
                {"word": "you", "confidence": 0.97},
                {"word": "in", "confidence": 0.99},
                {"word": "great", "confidence": 0.92},
                {"word": "haste.", "confidence": 0.42}, # Low
                {"word": "The", "confidence": 0.98},
                {"word": "winter", "confidence": 0.89},
                {"word": "at", "confidence": 0.99},
                {"word": "Valley", "confidence": 0.91},
                {"word": "Forge", "confidence": 0.35},  # Low
                {"word": "has", "confidence": 0.98},
                {"word": "been", "confidence": 0.97},
                {"word": "exceeding", "confidence": 0.48}, # Low
                {"word": "cold", "confidence": 0.95},
                {"word": "and", "confidence": 0.99},
                {"word": "our", "confidence": 0.94},
                {"word": "supplies", "confidence": 0.39},  # Low
                {"word": "are", "confidence": 0.98},
                {"word": "running", "confidence": 0.92},
                {"word": "low.", "confidence": 0.96},
                {"word": "Yesterday,", "confidence": 0.91},
                {"word": "we", "confidence": 0.99},
                {"word": "received", "confidence": 0.93},
                {"word": "word", "confidence": 0.95},
                {"word": "that", "confidence": 0.99},
                {"word": "General", "confidence": 0.92},
                {"word": "Washington", "confidence": 0.97},
                {"word": "will", "confidence": 0.98},
                {"word": "visit", "confidence": 0.94},
                {"word": "our", "confidence": 0.93},
                {"word": "camp.", "confidence": 0.97}
            ]
            
        # Scenario B: Historical Diary
        elif "diary" in name_key or "journal" in name_key:
            raw_text = (
                "Oct 14. Set sail from Boston. The seas were rough and many fell ill. "
                "Captain declared we should reach the island in three days if the wind holds."
            )
            # Low confidence values for: "Boston" (0.44), "rough" (0.32), "Captain" (0.49), "holds" (0.41)
            words = [
                {"word": "Oct", "confidence": 0.92},
                {"word": "14.", "confidence": 0.95},
                {"word": "Set", "confidence": 0.94},
                {"word": "sail", "confidence": 0.91},
                {"word": "from", "confidence": 0.97},
                {"word": "Boston.", "confidence": 0.44}, # Low
                {"word": "The", "confidence": 0.98},
                {"word": "seas", "confidence": 0.88},
                {"word": "were", "confidence": 0.97},
                {"word": "rough", "confidence": 0.32},   # Low
                {"word": "and", "confidence": 0.99},
                {"word": "many", "confidence": 0.94},
                {"word": "fell", "confidence": 0.93},
                {"word": "ill.", "confidence": 0.91},
                {"word": "Captain", "confidence": 0.49}, # Low
                {"word": "declared", "confidence": 0.90},
                {"word": "we", "confidence": 0.99},
                {"word": "should", "confidence": 0.96},
                {"word": "reach", "confidence": 0.94},
                {"word": "the", "confidence": 0.99},
                {"word": "island", "confidence": 0.93},
                {"word": "in", "confidence": 0.99},
                {"word": "three", "confidence": 0.95},
                {"word": "days", "confidence": 0.96},
                {"word": "if", "confidence": 0.99},
                {"word": "the", "confidence": 0.99},
                {"word": "wind", "confidence": 0.92},
                {"word": "holds.", "confidence": 0.41}  # Low
            ]
            
        # Default fallback
        else:
            raw_text = (
                "The archive contains ancient papers. We must handle them with extreme care "
                "to preserve the ink for future generations."
            )
            # Low confidence values for: "archive" (0.45), "extreme" (0.38), "generations" (0.40)
            words = [
                {"word": "The", "confidence": 0.99},
                {"word": "archive", "confidence": 0.45}, # Low
                {"word": "contains", "confidence": 0.93},
                {"word": "ancient", "confidence": 0.91},
                {"word": "papers.", "confidence": 0.97},
                {"word": "We", "confidence": 0.99},
                {"word": "must", "confidence": 0.98},
                {"word": "handle", "confidence": 0.94},
                {"word": "them", "confidence": 0.98},
                {"word": "with", "confidence": 0.99},
                {"word": "extreme", "confidence": 0.38}, # Low
                {"word": "care", "confidence": 0.94},
                {"word": "to", "confidence": 0.99},
                {"word": "preserve", "confidence": 0.92},
                {"word": "the", "confidence": 0.99},
                {"word": "ink", "confidence": 0.89},
                {"word": "for", "confidence": 0.99},
                {"word": "future", "confidence": 0.94},
                {"word": "generations.", "confidence": 0.40} # Low
            ]

        # Add index fields dynamically
        for idx, w in enumerate(words):
            w["index"] = idx

        return {
            "text": raw_text,
            "words": words
        }
