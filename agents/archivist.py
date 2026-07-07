"""
Archivist Agent.
Generates historical summaries and tags using an LLM.
Handles filing documents into local encrypted SQLite database and searching past entries.
Also implements basic per-collection access control configuration.
"""

import json
from typing import Dict, Any, List, Tuple, Optional

import config
import database
from agents.base import BaseAgent

class ArchivistAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="ArchivistAgent",
            instruction="Organizes documents, generates summary/tags, and handles secure storage and search queries."
        )

    def run(
        self,
        doc_id: str,
        collection_id: str,
        image_path: str,
        metadata: Dict[str, Any],
        raw_transcript: str,
        confidence_data: List[Dict[str, Any]],
        corrected_transcript: str,
        flagged_terms: List[Dict[str, Any]] = None,
        review_needed: bool = False,
        pin: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Files a transcribed and corrected document.
        Generates summary/tags first, then saves it to the encrypted database.
        """
        # 1. Enforce access control for the collection during write
        if not database.verify_collection_access(collection_id, pin):
            raise PermissionError(f"Access Denied: Cannot write to collection '{collection_id}' without valid PIN.")

        # 2. Generate summary and tags
        summary, tags = self.generate_summary_and_tags(corrected_transcript, metadata)

        # 3. Save to database (database layer handles automatic field-level encryption)
        success = database.save_document(
            doc_id=doc_id,
            collection_id=collection_id,
            image_path=image_path,
            metadata=metadata,
            raw_transcript=raw_transcript,
            confidence_data=confidence_data,
            corrected_transcript=corrected_transcript,
            summary=summary,
            tags=tags,
            review_needed=review_needed,
            flagged_terms=flagged_terms
        )

        if not success:
            raise RuntimeError(f"Failed to save document '{doc_id}' to the database.")

        return {
            "doc_id": doc_id,
            "collection_id": collection_id,
            "summary": summary,
            "tags": tags,
            "status": "archived"
        }

    def generate_summary_and_tags(self, text: str, metadata: Dict[str, Any]) -> Tuple[str, List[str]]:
        """Generates a summary and historical tags using LLM or mock fallback."""
        use_mock = config.MOCK_MODE or not config.is_gemini_configured()
        
        if use_mock:
            return self._generate_mock_summary_and_tags(text)
            
        return self._generate_live_summary_and_tags(text, metadata)

    def _call_gemini_api(self, prompt: str) -> str:
        """Call Gemini API using either new google-genai or old google-generativeai SDK."""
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
        except Exception:
            try:
                import google.generativeai as genai_old
                genai_old.configure(api_key=config.GEMINI_API_KEY)
                model = genai_old.GenerativeModel('gemini-1.5-flash')
                response = model.generate_content(
                    prompt,
                    generation_config={"response_mime_type": "application/json"}
                )
                return response.text
            except Exception as e:
                raise RuntimeError(f"Gemini API call failed: {e}")

    def _generate_live_summary_and_tags(self, text: str, metadata: Dict[str, Any]) -> Tuple[str, List[str]]:
        """Invokes Gemini to generate summary and tags based on text and metadata."""
        prompt = f"""
You are the Archivist Agent in CursiveDecoder. Your task is to index historical document transcripts.
Analyze the following text and metadata. Generate a brief summary (1-2 sentences max) capturing the core subject, and compile a list of relevant indexing tags (people, places, events, themes).

Metadata: {json.dumps(metadata)}
Transcript:
---
{text}
---

Output a JSON object containing:
1. "summary": A brief historical summary.
2. "tags": A list of string tags.

Output format (JSON):
{{
  "summary": "A letter detailing conditions at Valley Forge...",
  "tags": ["Revolutionary War", "George Washington", "Letters"]
}}
"""
        try:
            response_text = self._call_gemini_api(prompt)
            data = json.loads(response_text)
            summary = data.get("summary", "Historical record.")
            tags = data.get("tags", ["historical"])
            return summary, tags
        except Exception as e:
            print(f"[ERROR] Live metadata generation failed: {e}. Falling back to mock values.")
            return self._generate_mock_summary_and_tags(text)

    def _generate_mock_summary_and_tags(self, text: str) -> Tuple[str, List[str]]:
        """Generates realistic mock summaries and tags for demo scenarios."""
        if "Valley Forge" in text:
            summary = (
                "A letter written in haste describing freezing winter conditions and low supplies at Valley Forge, "
                "mentioning that General Washington is expected to visit the camp."
            )
            tags = ["Valley Forge", "George Washington", "Revolutionary War", "1776", "Correspondence"]
        elif "Boston" in text:
            summary = (
                "A diary entry detailing departure from Boston, rough sea conditions, and illness among the crew, "
                "with predictions of arrival in three days if winds hold."
            )
            tags = ["Boston", "Maritime Diary", "Sea Voyage", "Weather Conditions", "18th Century"]
        else:
            summary = "An archival record discussing the preservation of ancient documents and inks for future generations."
            tags = ["Archive", "Preservation", "Document History"]
            
        return summary, tags

    def protect_collection(self, collection_id: str, pin: str, role: str = 'member') -> bool:
        """Sets a security PIN on a collection to restrict read and write access."""
        return database.register_collection(collection_id, pin, role)

    def search(self, query: str, collection_id: str, pin: Optional[str] = None) -> List[Dict[str, Any]]:
        """Searches the database, returning only decrypted documents that match the query and are authorized."""
        return database.search_documents(query, collection_id, pin)
