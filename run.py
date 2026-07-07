"""
CursiveDecoder Main Wrapper.
Supports running the CLI, the MCP Server, or the Demo environment.
Commands:
  python run.py demo         - Set up and run an offline-capable demo with seed data.
  python run.py mcp          - Start the Model Context Protocol stdio server.
  python run.py cli [args]   - Execute CLI commands (or run without 'cli' to pass directly).
"""

import sys
import os
from pathlib import Path

# Setup Path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import database
import config
from cli import main as cli_main

def create_seed_data():
    """Generates dummy image files in a seed_data directory so the demo works immediately."""
    seed_dir = config.BASE_DIR / "seed_data"
    seed_dir.mkdir(exist_ok=True)
    
    files = {
        "letter_valley_forge.png": b"MOCK_IMAGE_VALLEY_FORGE_1776_BINARY",
        "diary_boston_voyage.png": b"MOCK_IMAGE_BOSTON_VOYAGE_DIARY_BINARY",
        "general_archive_care.png": b"MOCK_IMAGE_GENERAL_ARCHIVE_CARE_BINARY"
    }
    
    print("\n[DEMO] Setting up mock handwriting images in 'seed_data/'...")
    for filename, content in files.items():
        filepath = seed_dir / filename
        filepath.write_bytes(content)
        print(f"  -> Created: seed_data/{filename}")
    
    return seed_dir

def run_demo():
    """Runs a complete end-to-end walkthrough of the CursiveDecoder features."""
    print("=" * 60)
    print("             CursiveDecoder Offline Demo Setup")
    print("=" * 60)
    
    # 1. Init Database
    database.init_databases()
    config.print_config_summary()
    
    # 2. Setup mock images
    seed_dir = create_seed_data()
    
    # 3. Instantiate orchestrator
    from agents.orchestrator import CursiveDecoderOrchestrator
    orchestrator = CursiveDecoderOrchestrator()
    
    # 4. Protect a collection
    collection_id = "revolutionary_archives"
    pin = "1776"
    print(f"\n[DEMO] Protecting collection '{collection_id}' with PIN '{pin}'...")
    orchestrator.protect_collection(collection_id, pin)
    
    # 5. Process first document (Protected Collection)
    doc1_path = str(seed_dir / "letter_valley_forge.png")
    print(f"\n[DEMO] 1. Processing Protected Document: '{doc1_path}' into '{collection_id}'")
    try:
        res1 = orchestrator.submit_document(
            image_path=doc1_path,
            collection_id=collection_id,
            metadata={"date": "1776-07-04", "author": "Soldier", "source": "Valley Forge Archive"},
            pin=pin
        )
        print(f"  -> SUCCESS! Document ID: {res1['doc_id']}")
        print(f"  -> Summary: {res1['summary']}")
        print(f"  -> Tags: {res1['tags']}")
        print(f"  -> Flagged word count: {res1['flagged_words_count']}")
        doc1_id = res1['doc_id']
    except Exception as e:
        print(f"  -> FAILED: {e}")
        doc1_id = None

    # 6. Process second document (Unprotected Collection)
    doc2_path = str(seed_dir / "diary_boston_voyage.png")
    print(f"\n[DEMO] 2. Processing Public Document: '{doc2_path}' into 'sea_logs'")
    try:
        res2 = orchestrator.submit_document(
            image_path=doc2_path,
            collection_id="sea_logs",
            metadata={"date": "1789-10-14", "author": "Captain", "source": "Boston Port Collection"}
        )
        print(f"  -> SUCCESS! Document ID: {res2['doc_id']}")
        print(f"  -> Summary: {res2['summary']}")
        print(f"  -> Tags: {res2['tags']}")
        print(f"  -> Flagged word count: {res2['flagged_words_count']}")
        doc2_id = res2['doc_id']
    except Exception as e:
        print(f"  -> FAILED: {e}")
        doc2_id = None

    print("\n" + "=" * 60)
    print("                    Demo Setup Completed!")
    print("=" * 60)
    print("\nYou can now try the following CLI commands to test the system:\n")
    
    if doc1_id:
        print("A. Search in the protected collection (requires PIN):")
        print(f"   python run.py search \"Washington\" revolutionary_archives --pin 1776")
        print("\nB. Run the human-in-the-loop review skill on the flagged terms:")
        print(f"   python run.py review-flagged {doc1_id} --pin 1776")
        
    if doc2_id:
        print("\nC. Search in the public collection:")
        print(f"   python run.py search \"Boston\" sea_logs")
        print(f"\nD. Run human-in-the-loop review on the public logs:")
        print(f"   python run.py review-flagged {doc2_id}")

    print("\nE. Try running as an MCP server for Claude Desktop / LLM clients:")
    print("   python run.py mcp")
    print("=" * 60)

def main():
    if len(sys.argv) > 1:
        cmd = sys.argv[1]
        
        if cmd == "demo":
            run_demo()
            sys.exit(0)
            
        elif cmd == "mcp":
            print("[SERVER] Launching Model Context Protocol (MCP) Server via fastmcp...")
            # We import and call the mcp server run
            from mcp_server import mcp as mcp_instance
            mcp_instance.run()
            sys.exit(0)
            
        elif cmd == "cli":
            # Remove "cli" argument and pass the rest to the CLI entry point
            sys.argv.pop(1)
            cli_main()
            sys.exit(0)

    # By default, route directly to CLI main (allowing transparent execution)
    cli_main()

if __name__ == "__main__":
    main()
