"""
Correction Agent.
Cleans up likely misreads from OCR transcripts using a Gemini LLM.
Flags low-confidence terms (using OCR confidence scores) and suggests corrections,
preserving historical vocabulary and period-appropriate spellings.
"""

import json
from typing import Dict, Any, List, Tuple

import config
from agents.base import BaseAgent

class CorrectionAgent(BaseAgent):
    def __init__(self, confidence_threshold: float = 0.60):
        super().__init__(
            name="CorrectionAgent",
            instruction="Review raw transcripts, identify OCR errors, and suggest context-aware corrections using an LLM."
        )
        self.confidence_threshold = confidence_threshold

    def run(self, raw_text: str, words: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Runs the correction pipeline.
        Returns a dictionary containing:
          - 'corrected_transcript': The draft corrected transcript.
          - 'flagged_terms': List of flagged low-confidence terms for human review.
          - 'review_needed': Boolean indicating if human review is needed.
        """
        # 1. Filter words below confidence threshold
        low_confidence_words = [
            w for w in words if w.get("confidence", 1.0) < self.confidence_threshold
        ]

        # Enhance with surrounding word context to make review easier
        enhanced_flagged_words = []
        for lcw in low_confidence_words:
            idx = lcw["index"]
            word = lcw["word"]
            conf = lcw["confidence"]
            
            # Find context (up to 2 words before and 2 words after)
            before = [w["word"] for w in words if idx - 2 <= w["index"] < idx]
            after = [w["word"] for w in words if idx < w["index"] <= idx + 2]
            context_str = f"... {' '.join(before)} [{word}] {' '.join(after)} ..."
            
            enhanced_flagged_words.append({
                "index": idx,
                "word": word,
                "confidence": conf,
                "context": context_str,
                "suggestion": word, # Default suggestion is original
                "reason": "Low confidence score."
            })

        # 2. Check if we should run in mock mode
        use_mock = config.MOCK_MODE or not config.is_gemini_configured()

        if use_mock:
            print("[INFO] Gemini API Key not configured or Mock active. Running CorrectionAgent in MOCK mode.")
            return self._run_mock_correction(raw_text, enhanced_flagged_words)

        # 3. Call LLM for correction
        return self._run_live_correction(raw_text, enhanced_flagged_words)

    def _call_gemini_api(self, prompt: str) -> str:
        """Call Gemini API using either new google-genai or old google-generativeai SDK."""
        # Try importing new google-genai SDK
        try:
            from google import genai
            from google.genai import types
            client = genai.Client(api_key=config.GEMINI_API_KEY)
            
            response = client.models.generate_content(
                model='gemini-2.5-flash',
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json"
                )
            )
            return response.text
        except Exception as e_new:
            # Fallback to old google-generativeai SDK
            try:
                import google.generativeai as genai_old
                genai_old.configure(api_key=config.GEMINI_API_KEY)
                model = genai_old.GenerativeModel('gemini-1.5-flash')
                
                response = model.generate_content(
                    prompt,
                    generation_config={"response_mime_type": "application/json"}
                )
                return response.text
            except Exception as e_old:
                raise RuntimeError(
                    f"Gemini API call failed under both new/old SDKs.\nNew: {e_new}\nOld: {e_old}"
                )

    def _run_live_correction(self, raw_text: str, flagged_words: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Uses a Gemini LLM call to suggest corrections and clean text."""
        prompt = f"""
You are the Correction Agent in CursiveDecoder, a system for transcribing historical handwritten documents.
Your task is to analyze the raw OCR transcript and correct likely misreads using context clues.

CRITICAL RULES:
1. Preserve period-appropriate vocabulary, archaic spellings (e.g., "exceeding cold" instead of "exceedingly cold"), and historical capitalization.
2. Only correct actual OCR misreads. Do not just modernize the text.
3. Pay close attention to words flagged as low-confidence by the OCR.

Raw Transcript:
---
{raw_text}
---

List of low-confidence words detected by the OCR (with context):
{json.dumps(flagged_words, indent=2)}

Analyze the text and output a JSON object containing:
1. "corrected_text": The complete, corrected transcript of the document.
2. "corrections": A list of corrections made. Each correction must contain:
   - "index": The 0-based index of the word.
   - "original": The original word from the OCR.
   - "suggestion": Your suggested correction (can be the same as original if you believe it is correct).
   - "reason": A brief explanation of the change or preservation.

Output format must be valid JSON:
{{
  "corrected_text": "Dearest Friend, I write to you in great haste...",
  "corrections": [
     {{
       "index": 8,
       "original": "haste.",
       "suggestion": "haste.",
       "reason": "Verified from surrounding context"
     }}
  ]
}}
"""
        try:
            response_text = self._call_gemini_api(prompt)
            data = json.loads(response_text)
            
            corrected_transcript = data.get("corrected_text", raw_text)
            corrections = data.get("corrections", [])
            
            # Map LLM suggestions back into flagged_words
            corr_map = {c["index"]: (c["suggestion"], c["reason"]) for c in corrections if "index" in c}
            
            for fw in flagged_words:
                idx = fw["index"]
                if idx in corr_map:
                    fw["suggestion"] = corr_map[idx][0]
                    fw["reason"] = corr_map[idx][1]
                    
            return {
                "corrected_transcript": corrected_transcript,
                "flagged_terms": flagged_words,
                "review_needed": len(flagged_words) > 0
            }
            
        except Exception as e:
            print(f"[ERROR] Live correction failed: {e}. Falling back to mock correction.")
            return self._run_mock_correction(raw_text, flagged_words)

    def _run_mock_correction(self, raw_text: str, flagged_words: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Performs simulated corrections for common demo scenarios."""
        corrected_transcript = raw_text
        
        # If we have a specific known scenario, apply realistic corrections
        # 1. Valley Forge Letter Scenario
        if "Valley Forge" in raw_text:
            # We want to show a correction suggestion
            # Example: "exceeding" is archaic but correct, we will preserve it
            # Forge is correct, haste is correct, supplies is correct.
            # Let's say OCR wrote "exceeding" but LLM suggests "exceeding" is correct, but adds reason.
            # Let's mock a correction of something to make it interesting
            for fw in flagged_words:
                if fw["word"] == "haste.":
                    fw["suggestion"] = "haste."
                    fw["reason"] = "Spelling is correct, fits grammatical context."
                elif fw["word"] == "Forge":
                    fw["suggestion"] = "Forge"
                    fw["reason"] = "Capitalized noun, verified by 'Valley'."
                elif fw["word"] == "exceeding":
                    fw["suggestion"] = "exceeding"
                    fw["reason"] = "Archaic adverbial form of 'exceedingly' - preserved."
                elif fw["word"] == "supplies":
                    fw["suggestion"] = "supplies"
                    fw["reason"] = "Fits context of 'running low'."
                    
        # 2. Sea Diary Scenario
        elif "Boston" in raw_text:
            for fw in flagged_words:
                if fw["word"] == "Boston.":
                    fw["suggestion"] = "Boston."
                    fw["reason"] = "Fits context of 'Set sail from'."
                elif fw["word"] == "rough":
                    fw["suggestion"] = "rough"
                    fw["reason"] = "Fits context of 'seas'."
                elif fw["word"] == "Captain":
                    fw["suggestion"] = "Captain"
                    fw["reason"] = "Fits 'declared we should'."
                elif fw["word"] == "holds.":
                    fw["suggestion"] = "holds."
                    fw["reason"] = "Fits 'if the wind'."
                    
        # Default scenario
        else:
            for fw in flagged_words:
                fw["suggestion"] = fw["word"]
                fw["reason"] = "Verified as likely correct from general context."

        return {
            "corrected_transcript": corrected_transcript,
            "flagged_terms": flagged_words,
            "review_needed": len(flagged_words) > 0
        }
