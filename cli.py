"""
CursiveDecoder CLI & Review Skill.
Provides commands to interact with CursiveDecoder and review low-confidence terms.
Commands: init, protect, submit, search, review-flagged.
"""

import sys
import os
import argparse
import json
from typing import Optional

# Resolve imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import database
import config
from agents.orchestrator import CursiveDecoderOrchestrator

def main():
    parser = argparse.ArgumentParser(
        description="CursiveDecoder - AI-powered Handwriting Transcription & Archival Review CLI."
    )
    subparsers = parser.add_subparsers(dest="command", help="Sub-commands")

    # 1. init command
    subparsers.add_parser("init", help="Initialize databases and security keys.")

    # 2. protect command
    protect_parser = subparsers.add_parser("protect", help="Password-protect a document collection.")
    protect_parser.add_argument("collection_id", help="Name of the collection to protect.")
    protect_parser.add_argument("pin", help="Password PIN for the collection.")

    # 3. submit command
    submit_parser = subparsers.add_parser("submit", help="Submit a handwritten document to the pipeline.")
    submit_parser.add_argument("image_path", help="Path to the handwritten document image file.")
    submit_parser.add_argument("collection_id", help="Target collection for archiving.")
    submit_parser.add_argument("--meta", help="Optional JSON string of metadata.", default="{}")
    submit_parser.add_argument("--pin", help="Security PIN if collection is protected.", default=None)

    # 4. search command
    search_parser = subparsers.add_parser("search", help="Search transcripts and metadata in a collection.")
    search_parser.add_argument("query", help="Text query to search for.")
    search_parser.add_argument("collection_id", help="Collection to search in.")
    search_parser.add_argument("--pin", help="Security PIN if collection is protected.", default=None)

    # 5. review-flagged command (The Custom Agent Skill!)
    review_parser = subparsers.add_parser(
        "review-flagged", 
        help="Interactive CLI review skill to inspect and correct low-confidence words."
    )
    review_parser.add_argument("doc_id", help="Unique ID of the document to review.")
    review_parser.add_argument("--pin", help="Security PIN if collection is protected.", default=None)
    review_parser.add_argument("--reviewer", help="Name of the reviewer.", default="Human Reviewer")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(0)

    # Execute commands
    if args.command == "init":
        print("[CLI] Initializing databases...")
        database.init_databases()
        print(f"[CLI] Key file path: {config.KEY_FILE}")
        config.print_config_summary()
        sys.exit(0)

    # Setup orchestrator for other commands
    orchestrator = CursiveDecoderOrchestrator()

    if args.command == "protect":
        print(f"[CLI] Protecting collection '{args.collection_id}'...")
        success = orchestrator.protect_collection(args.collection_id, args.pin)
        if success:
            print("[SUCCESS] Collection protected successfully.")
        else:
            print("[ERROR] Failed to protect collection.")

    elif args.command == "submit":
        try:
            metadata = json.loads(args.meta)
        except json.JSONDecodeError:
            print("[ERROR] Metadata must be a valid JSON string.")
            sys.exit(1)

        print(f"[CLI] Submitting document {args.image_path}...")
        try:
            result = orchestrator.submit_document(
                image_path=args.image_path,
                collection_id=args.collection_id,
                metadata=metadata,
                pin=args.pin
            )
            print(f"[SUCCESS] Document processed! Document ID: {result['doc_id']}")
            print(f"Summary: {result['summary']}")
            print(f"Tags: {', '.join(result['tags'])}")
            print(f"Low-Confidence Words Flagged: {result['flagged_words_count']}")
            if result['review_needed']:
                print(f"-> Action Required: Run 'python cli.py review-flagged {result['doc_id']}' to review flags.")
        except Exception as e:
            print(f"[ERROR] submission failed: {e}")
            sys.exit(1)

    elif args.command == "search":
        print(f"[CLI] Searching for '{args.query}' in collection '{args.collection_id}'...")
        try:
            results = orchestrator.search_collection(args.query, args.collection_id, args.pin)
            print(f"\n[CLI] Found {len(results)} matching document(s):")
            print("=" * 60)
            for doc in results:
                print(f"ID: {doc['id']}")
                print(f"Image: {doc['image_path']}")
                print(f"Summary: {doc['summary']}")
                print(f"Tags: {', '.join(doc['tags'])}")
                print("-" * 60)
        except Exception as e:
            print(f"[ERROR] Search failed: {e}")
            sys.exit(1)

    elif args.command == "review-flagged":
        run_review_skill(orchestrator, args.doc_id, args.pin, args.reviewer)

def run_review_skill(orchestrator: CursiveDecoderOrchestrator, doc_id: str, pin: Optional[str], reviewer: str):
    """Interactive loop to review and correct low-confidence words."""
    try:
        doc = orchestrator.get_document(doc_id, pin)
    except Exception as e:
        print(f"[ERROR] Failed to fetch document: {e}")
        sys.exit(1)

    if not doc:
        print(f"[ERROR] Document '{doc_id}' not found.")
        sys.exit(1)

    flagged_terms = doc["flagged_terms"]
    
    # Filter for pending ones
    pending_flags = [f for f in flagged_terms if f.get("status", "pending") == "pending"]

    if not pending_flags:
        print(f"\n[CLI] No pending low-confidence terms for document '{doc_id}'.")
        print("Transcript has already been fully reviewed.")
        sys.exit(0)

    print(f"\n" + "=" * 60)
    print(f"         CursiveDecoder Human-in-the-Loop Review")
    print(f"         Document ID: {doc_id}")
    print(f"         Reviewing {len(pending_flags)} low-confidence term(s)")
    print("=" * 60)

    # Split corrected transcript to replace words at specific indexes
    # We split by whitespace to keep alignment with the 0-based word indices
    transcript_words = doc["corrected_transcript"].split()

    for i, flag in enumerate(pending_flags):
        idx = flag["index"]
        original = flag["word"]
        suggestion = flag["suggestion"]
        context = flag["context"]
        reason = flag.get("reason", "Low OCR confidence.")

        print(f"\n[Term {i+1}/{len(pending_flags)}] Word Index: {idx} | Confidence: {flag.get('confidence', 0.0):.2%}")
        print(f"Context: {context}")
        print(f"Original Read:       '{original}'")
        print(f"LLM Suggestion:      '{suggestion}' (Reason: {reason})")
        print("-" * 40)
        print("Select action:")
        print("  [Enter] - Accept LLM Suggestion")
        print("  [o]     - Keep Original OCR Word")
        print("  [Type any other text] - Input a custom manual correction")
        
        try:
            choice = input("\nYour choice: ").strip()
        except KeyboardInterrupt:
            print("\n[INFO] Review cancelled. Edits not saved.")
            sys.exit(0)

        chosen_word = suggestion
        
        if choice == "":
            print(f"-> Accepted suggestion: '{suggestion}'")
            chosen_word = suggestion
        elif choice.lower() in ('o', 'orig', 'original'):
            print(f"-> Kept original: '{original}'")
            chosen_word = original
        else:
            print(f"-> Entered custom correction: '{choice}'")
            chosen_word = choice

        # Apply update in the words list
        # Since the index aligns with splits, update it
        if idx < len(transcript_words):
            # Clean punctuation from original if we are replacing it, 
            # but let's just drop-in the replacement.
            transcript_words[idx] = chosen_word
        else:
            # Fallback if text length changed or mismatch
            print("[WARNING] Word index out of bounds of current transcript. Appending to end.")
            transcript_words.append(chosen_word)

    # Reconstruct the corrected text
    new_corrected_text = " ".join(transcript_words)

    # Save updates via the orchestrator
    print("\n[CLI] Saving manual corrections...")
    success = orchestrator.update_transcript(
        doc_id=doc_id,
        corrected_text=new_corrected_text,
        edited_by=reviewer,
        pin=pin
    )

    if success:
        print("[SUCCESS] Manual review saved. The review_needed flag is cleared.")
        print("\nFinal Transcript Preview:")
        print("-" * 60)
        print(new_corrected_text)
        print("-" * 60)
    else:
        print("[ERROR] Failed to save corrections to database.")

if __name__ == "__main__":
    main()
