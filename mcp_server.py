"""
CursiveDecoder Model Context Protocol (MCP) Server.
Exposes the multi-agent system tools to external LLM clients.
Provides tools: submit_document, get_transcript, flag_low_confidence_terms, search_collection, update_transcript.
"""

import os
import json
import sys
from typing import Optional
from fastmcp import FastMCP

# Add root folder to python path to resolve imports correctly when running as an MCP server
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import database
from agents.orchestrator import CursiveDecoderOrchestrator

# Initialize database schemas
database.init_databases()

# Create FastMCP server instance
mcp = FastMCP(
    "CursiveDecoder",
    description="Multi-agent OCR and historical document transcription/correction system."
)

# Instantiate the Orchestrator
orchestrator = CursiveDecoderOrchestrator()

@mcp.tool()
def protect_collection(collection_id: str, pin: str) -> str:
    """
    Sets a password PIN on a collection. Any future read/write operations
    on this collection will require this PIN.
    
    Args:
        collection_id: Unique identifier for the collection.
        pin: Numeric or string PIN/password to protect the collection.
    """
    try:
        success = orchestrator.protect_collection(collection_id, pin)
        if success:
            return json.dumps({
                "status": "success",
                "message": f"Collection '{collection_id}' is now protected with a PIN."
            }, indent=2)
        else:
            return json.dumps({"status": "error", "message": "Failed to set collection PIN."}, indent=2)
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)}, indent=2)

@mcp.tool()
def submit_document(image_path: str, collection_id: str, metadata_json: str, pin: Optional[str] = None) -> str:
    """
    Submits a handwritten document image to the multi-agent transcription and correction pipeline.
    The document will be automatically transcribed, corrected by the LLM, summarized, tagged, and securely filed.
    
    Args:
        image_path: Absolute path to the local image file (e.g. JPG, PNG).
        collection_id: The collection ID to file this document into.
        metadata_json: JSON string containing document metadata (e.g. date, sender, recipient, source).
        pin: Access PIN if the collection is password-protected.
    """
    try:
        # Validate metadata_json
        try:
            metadata = json.loads(metadata_json)
        except json.JSONDecodeError:
            return json.dumps({
                "status": "error",
                "message": "Invalid JSON format for metadata_json."
            }, indent=2)

        result = orchestrator.submit_document(
            image_path=image_path,
            collection_id=collection_id,
            metadata=metadata,
            pin=pin
        )
        return json.dumps(result, indent=2)
    except PermissionError as pe:
        return json.dumps({"status": "access_denied", "message": str(pe)}, indent=2)
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)}, indent=2)

@mcp.tool()
def get_transcript(doc_id: str, pin: Optional[str] = None) -> str:
    """
    Retrieves the raw and corrected transcripts for an archived document.
    
    Args:
        doc_id: The unique ID of the document.
        pin: Access PIN if the collection containing the document is protected.
    """
    try:
        doc = orchestrator.get_document(doc_id, pin)
        if not doc:
            return json.dumps({"status": "not_found", "message": f"Document '{doc_id}' not found."}, indent=2)
            
        return json.dumps({
            "doc_id": doc["id"],
            "collection_id": doc["collection_id"],
            "image_path": doc["image_path"],
            "metadata": doc["metadata"],
            "raw_transcript": doc["raw_transcript"],
            "corrected_transcript": doc["corrected_transcript"],
            "summary": doc["summary"],
            "tags": doc["tags"],
            "review_needed": doc["review_needed"]
        }, indent=2)
    except PermissionError as pe:
        return json.dumps({"status": "access_denied", "message": str(pe)}, indent=2)
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)}, indent=2)

@mcp.tool()
def flag_low_confidence_terms(doc_id: str, pin: Optional[str] = None) -> str:
    """
    Retrieves only the flagged low-confidence terms for a document, complete with context and correction suggestions.
    Useful for human-in-the-loop review interfaces.
    
    Args:
        doc_id: The unique ID of the document.
        pin: Access PIN if the collection containing the document is protected.
    """
    try:
        doc = orchestrator.get_document(doc_id, pin)
        if not doc:
            return json.dumps({"status": "not_found", "message": f"Document '{doc_id}' not found."}, indent=2)
            
        return json.dumps({
            "doc_id": doc["id"],
            "collection_id": doc["collection_id"],
            "review_needed": doc["review_needed"],
            "flagged_terms": doc["flagged_terms"]
        }, indent=2)
    except PermissionError as pe:
        return json.dumps({"status": "access_denied", "message": str(pe)}, indent=2)
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)}, indent=2)

@mcp.tool()
def search_collection(query: str, collection_id: str, pin: Optional[str] = None) -> str:
    """
    Searches the encrypted document collection. Decrypts and queries records dynamically.
    
    Args:
        query: Search term (searches transcripts, metadata, summaries, and tags).
        collection_id: The collection ID to search within.
        pin: Access PIN if the collection is protected.
    """
    try:
        results = orchestrator.search_collection(query, collection_id, pin)
        summary_results = []
        for r in results:
            summary_results.append({
                "doc_id": r["id"],
                "metadata": r["metadata"],
                "summary": r["summary"],
                "tags": r["tags"],
                "review_needed": r["review_needed"]
            })
        return json.dumps({
            "query": query,
            "collection_id": collection_id,
            "results_count": len(summary_results),
            "results": summary_results
        }, indent=2)
    except PermissionError as pe:
        return json.dumps({"status": "access_denied", "message": str(pe)}, indent=2)
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)}, indent=2)

@mcp.tool()
def update_transcript(doc_id: str, corrected_text: str, edited_by: str, pin: Optional[str] = None) -> str:
    """
    Updates the corrected transcript of a document (e.g. after a manual human verification).
    Clears the low-confidence review flag.
    
    Args:
        doc_id: The unique ID of the document.
        corrected_text: The finalized corrected text.
        edited_by: Identifier of the editor (e.g. name or email).
        pin: Access PIN if the collection containing the document is protected.
    """
    try:
        success = orchestrator.update_transcript(doc_id, corrected_text, edited_by, pin)
        if success:
            return json.dumps({
                "status": "success",
                "message": f"Transcript for document '{doc_id}' updated successfully by '{edited_by}'."
            }, indent=2)
        else:
            return json.dumps({"status": "error", "message": "Failed to update transcript."}, indent=2)
    except PermissionError as pe:
        return json.dumps({"status": "access_denied", "message": str(pe)}, indent=2)
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)}, indent=2)

if __name__ == "__main__":
    # When executed, start the MCP stdio server
    mcp.run()
