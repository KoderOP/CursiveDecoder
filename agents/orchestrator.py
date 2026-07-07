"""
Orchestrator Agent.
Chains Transcription, Correction, and Archivist Agents together.
Acts as the central entrypoint for processing documents and running search queries.
"""

import uuid
import datetime
from typing import Dict, Any, List, Optional

import config
import database
from agents.base import BaseAgent
from agents.transcription import TranscriptionAgent
from agents.correction import CorrectionAgent
from agents.archivist import ArchivistAgent

class CursiveDecoderOrchestrator(BaseAgent):
    def __init__(self):
        super().__init__(
            name="CursiveDecoderOrchestrator",
            instruction="Main orchestrator routing submissions through transcription, correction, and archiving."
        )
        self.transcriber = TranscriptionAgent()
        self.corrector = CorrectionAgent()
        self.archivist = ArchivistAgent()

    def submit_document(
        self,
        image_path: str,
        collection_id: str,
        metadata: Dict[str, Any],
        pin: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Submits a new document to the CursiveDecoder pipeline.
        Workflow: Image -> Transcribe -> Correct -> Archive.
        """
        print(f"\n[ORCHESTRATOR] Starting pipeline for image: {image_path}")
        
        # 1. Access Control Check (prior to running costly OCR)
        if not database.verify_collection_access(collection_id, pin):
            raise PermissionError(f"Access Denied: Collection '{collection_id}' requires a valid PIN.")

        # Generate a unique document ID
        doc_id = str(uuid.uuid4())
        print(f"[ORCHESTRATOR] Assigned Document ID: {doc_id}")

        # 2. Transcription Agent Step
        print("[ORCHESTRATOR] Routing to Transcription Agent...")
        transcription_result = self.transcriber.run(image_path)
        raw_text = transcription_result["text"]
        words_confidence = transcription_result["words"]
        print(f"[ORCHESTRATOR] Transcription complete. Word count: {len(words_confidence)}")

        # 3. Correction Agent Step
        print("[ORCHESTRATOR] Routing to Correction Agent...")
        correction_result = self.corrector.run(raw_text, words_confidence)
        corrected_text = correction_result["corrected_transcript"]
        flagged_terms = correction_result["flagged_terms"]
        review_needed = correction_result["review_needed"]
        print(f"[ORCHESTRATOR] Correction complete. Flagged {len(flagged_terms)} low-confidence terms.")

        # 4. Archivist Agent Step
        print("[ORCHESTRATOR] Routing to Archivist Agent for summarization, tagging, and secure storage...")
        archivist_result = self.archivist.run(
            doc_id=doc_id,
            collection_id=collection_id,
            image_path=image_path,
            metadata=metadata,
            raw_transcript=raw_text,
            confidence_data=words_confidence,
            corrected_transcript=corrected_text,
            flagged_terms=flagged_terms,
            review_needed=review_needed,
            pin=pin
        )
        print("[ORCHESTRATOR] Archiving complete. Document filed.")

        return {
            "doc_id": doc_id,
            "collection_id": collection_id,
            "summary": archivist_result["summary"],
            "tags": archivist_result["tags"],
            "review_needed": review_needed,
            "flagged_words_count": len(flagged_terms),
            "status": "success"
        }

    def search_collection(self, query: str, collection_id: str, pin: Optional[str] = None) -> List[Dict[str, Any]]:
        """Routes a search query directly to the Archivist Agent."""
        print(f"[ORCHESTRATOR] Routing search query '{query}' in collection '{collection_id}' to Archivist Agent...")
        return self.archivist.search(query, collection_id, pin)

    def get_document(self, doc_id: str, pin: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Retrieves and decrypts a specific document."""
        return database.get_document(doc_id, pin)

    def protect_collection(self, collection_id: str, pin: str, role: str = 'member') -> bool:
        """Sets access control on a collection."""
        return self.archivist.protect_collection(collection_id, pin, role)

    def update_transcript(self, doc_id: str, corrected_text: str, edited_by: str, pin: Optional[str] = None) -> bool:
        """
        Updates the corrected transcript of a document, e.g. after a human review.
        Clears the review_needed flag since manual review has occurred, and records editor info.
        """
        doc = database.get_document(doc_id, pin)
        if not doc:
            print(f"[ERROR] Document '{doc_id}' not found for update.")
            return False

        # Add manual edit log to metadata
        meta = doc["metadata"]
        if "edit_history" not in meta:
            meta["edit_history"] = []
        meta["edit_history"].append({
            "edited_by": edited_by,
            "timestamp": datetime.datetime.now().isoformat()
        })

        # Set flagged terms status to 'reviewed'
        flagged = doc["flagged_terms"]
        for f in flagged:
            f["status"] = "reviewed"

        success = database.save_document(
            doc_id=doc_id,
            collection_id=doc["collection_id"],
            image_path=doc["image_path"],
            metadata=meta,
            raw_transcript=doc["raw_transcript"],
            confidence_data=doc["confidence_data"],
            corrected_transcript=corrected_text,
            summary=doc["summary"],
            tags=doc["tags"],
            review_needed=False, # Clear flag
            flagged_terms=flagged
        )
        return success
