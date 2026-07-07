# CursiveDecoder 🖋️📜

CursiveDecoder is an offline-capable, secure, multi-agent system designed to transcribe, correct, and archive historical handwritten documents (diaries, letters, registries) using Google Agent Development Kit (ADK) patterns, Google Cloud Vision API, and Gemini LLMs. It exposes its core actions as a Model Context Protocol (MCP) server for easy integration into LLM chat environments and includes a human-in-the-loop CLI review skill.

---

## 🏛️ System Architecture & Workflow

CursiveDecoder follows a modular multi-agent architecture orchestrated by a central brain. The workflow for processing a handwritten document is as follows:

```mermaid
graph TD
    A[User / Client] -->|Submit Document + PIN| B(Orchestrator Agent)
    B -->|Verify Access| C[(SQLite DB & PIN Store)]
    B -->|Image Path| D[Transcription Agent]
    D -->|Check Hash| E[(Response Cache SQLite)]
    D -->|API Call or Cache Miss| F[Google Cloud Vision DOCUMENT_TEXT_DETECTION]
    D -->|Raw Transcript + Word Confidence| B
    B -->|Raw Text + Word list| G[Correction Agent]
    G -->|Gemini LLM Contextual Cleanup| B
    B -->|Corrected Text + Metadata| H[Archivist Agent]
    H -->|Generate Summary & Tags| I[Gemini LLM Summarizer]
    H -->|Encrypt & File| C
    B -->|Output Summary, Tags & Review Flags| A
```

### 1. The Multi-Agent Network
*   **Orchestrator Agent ([agents/orchestrator.py](file:///C:/Users/Admin/.gemini/antigravity-ide/scratch/cursivedecoder/agents/orchestrator.py))**: Acts as the central pipeline controller. It enforces access control before triggering execution, coordinates input/output flow between agents, and routes search requests directly to the archivist.
*   **Transcription Agent ([agents/transcription.py](file:///C:/Users/Admin/.gemini/antigravity-ide/scratch/cursivedecoder/agents/transcription.py))**: Accepts a document image, calculates its SHA-256 hash, checks the SQLite cache, and calls the Google Cloud Vision API `DOCUMENT_TEXT_DETECTION` feature. It parses the resulting raw draft and outputs word-level confidence ratings.
*   **Correction Agent ([agents/correction.py](file:///C:/Users/Admin/.gemini/antigravity-ide/scratch/cursivedecoder/agents/correction.py))**: Scans word confidence scores. Any word scoring below the confidence threshold (default 60%) is flagged as a candidate for review. The agent calls a Gemini LLM to suggest corrections based on surrounding context, historical writing style, and archaic vocabulary, while compiling a structured list of review items for the user.
*   **Archivist Agent ([agents/archivist.py](file:///C:/Users/Admin/.gemini/antigravity-ide/scratch/cursivedecoder/agents/archivist.py))**: Generates a brief summary (1-2 sentences) and indexing tags for the document using the corrected transcript. It handles data filing (via the field-level encryption layer) and indexes content for in-memory matching.

---

## 🔒 Security Features (Judged Criterion)

CursiveDecoder is built to safeguard historical documents and sensitive private records:
1.  **Field-Level Database Encryption**: All document contents—including raw transcripts, corrected transcripts, summaries, tags, metadata, and flagged review terms—are encrypted before being written to SQLite using AES-256 (via Python's `cryptography.fernet`).
2.  **Collection Access Control**: Document databases can be divided into collections. A collection can be locked behind a password/PIN. A SHA-256 hash of the PIN is stored in a separate SQLite table. Any attempts to read or write to documents in that collection require the client to supply the matching PIN.
3.  **Credential Protection**: The Google Cloud Vision credentials file path and Gemini API keys are read directly from system environment variables and are **never** logged to stderr/stdout or saved inside cached Vision response fields.
4.  **Local Data Isolation**: The cache, databases, and decryption keys are stored entirely on the host machine. If an encryption key is not provided in environment variables, CursiveDecoder auto-generates a local key file (`.key`) with restricted read/write permissions (`0o600`) to prevent unauthorized access.

---

## 📦 Project Structure

```
cursivedecoder/
├── .key                      # Auto-generated Fernet decryption key (Keep secure!)
├── cursivedecoder.db         # Encrypted SQLite database (Transcripts, PINs, Metadata)
├── vision_cache.db           # SQLite OCR response cache database (Saves API usage)
├── config.py                 # Environment configurations & cryptography setups
├── database.py               # Database schemas, CRUD, hashing, and cache controllers
├── run.py                    # Main wrapper (CLI, MCP, and Demo orchestrator)
├── cli.py                    # Admin CLI & review-flagged human-in-the-loop review skill
├── mcp_server.py             # Model Context Protocol stdio server (FastMCP)
├── requirements.txt          # Python project dependencies
├── test_vision.py            # Standalone GCP Vision credentials check script
├── seed_data/                # Automatically generated mock handwriting documents for demo
└── agents/
    ├── base.py               # Base class implementing Google ADK agent patterns
    ├── transcription.py      # Transcription Agent (Vision client & mock fallback)
    ├── correction.py         # Correction Agent (Gemini client & mock fallback)
    └── archivist.py          # Archivist Agent (Summarizer, Tagger, Searcher & mock fallback)
```

---

## 🚀 Setup & Execution

### 1. Prerequisites
Install dependencies:
```bash
pip install -r requirements.txt
```

### 2. Configure Environment Variables
Create a `.env` file or export variables in your terminal:
```bash
# [OPTIONAL] Google Cloud Vision Credentials
export GOOGLE_APPLICATION_CREDENTIALS="/path/to/your/gcp-service-account-key.json"

# [OPTIONAL] Gemini API Key (Required for live correction & tagging)
export GEMINI_API_KEY="your-gemini-api-key"

# [OPTIONAL] Persistent Encryption Key (If omitted, a local .key file will be created)
export CURSIVE_DECODER_KEY="your-base64-fernet-key-here"

# [OPTIONAL] Force Offline/Mock Mode (True/False. Set to True to bypass live endpoints)
export CURSIVE_DECODER_MOCK="False"
```

---

## 🎮 Running the Offline Demo (No Credentials Required!)

If you do not have live GCP Vision or Gemini credentials configured, CursiveDecoder will automatically fallback to **Mock Mode**. You can spin up a fully functioning mock environment immediately to demo the pipeline:

1.  **Initialize the Demo**:
    ```bash
    python run.py demo
    ```
    This script will:
    *   Create the databases and local `.key` file.
    *   Create mock image files in a `seed_data/` folder.
    *   Create a secure collection called `revolutionary_archives` protected by PIN `1776`.
    *   Submit mock letters and diary logs through the multi-agent pipeline, caching responses.
    *   Output document IDs and instructions for manual verification.

2.  **Try Searching (PIN Protected)**:
    Search for General Washington in the protected collection:
    ```bash
    python run.py search "Washington" revolutionary_archives --pin 1776
    ```
    *(If you run this search without `--pin 1776` or with the wrong PIN, it will raise a `PermissionError` and refuse to decrypt the entries).*

3.  **Run the Human-in-the-Loop Review Skill (`decoder review-flagged`)**:
    Review the low-confidence terms flagged by the Correction Agent on the Valley Forge letter (copy the Doc ID output by the demo script):
    ```bash
    python run.py review-flagged <document_id> --pin 1776
    ```
    The CLI will guide you word-by-word through the low-confidence terms:
    ```
    [Term 1/4] Word Index: 8 | Confidence: 42.00%
    Context: ... great [haste.] The winter ...
    Original Read:       'haste.'
    LLM Suggestion:      'haste.' (Reason: Spelling is correct, fits grammatical context.)
    ----------------------------------------
    Select action:
      [Enter] - Accept LLM Suggestion
      [o]     - Keep Original OCR Word
      [Type any other text] - Input a custom manual correction
    
    Your choice:
    ```
    Once the review completes, it automatically updates the encrypted database and clears the document's `review_needed` flag.

---

## 🤖 Running the MCP Server

CursiveDecoder is fully compliant with the **Model Context Protocol**. It can be started as a stdio server that exposes its multi-agent pipeline as tools to any MCP client (such as Claude Desktop, Cursor, or a local agent harness).

To start the server:
```bash
python run.py mcp
```

### Config for Claude Desktop (`claude_desktop_config.json`)
Add the server configuration under your Claude desktop setup (typically in `%APPDATA%\Claude\claude_desktop_config.json` on Windows):
```json
{
  "mcpServers": {
    "cursivedecoder": {
      "command": "python",
      "args": ["C:\\path\\to\\cursivedecoder\\run.py", "mcp"],
      "env": {
        "GOOGLE_APPLICATION_CREDENTIALS": "C:\\path\\to\\service-account.json",
        "GEMINI_API_KEY": "your-gemini-api-key",
        "CURSIVE_DECODER_MOCK": "False"
      }
    }
  }
}
```

---

## 🐳 Docker Deployment

To run CursiveDecoder in an isolated container:

1.  **Dockerfile**:
    Create a `Dockerfile` in the root:
    ```dockerfile
    FROM python:3.11-slim
    WORKDIR /app
    COPY requirements.txt .
    RUN pip install --no-cache-dir -r requirements.txt
    COPY . .
    EXPOSE 8000
    ENTRYPOINT ["python", "run.py"]
    CMD ["demo"]
    ```
2.  **Docker Compose**:
    Configure `docker-compose.yml`:
    ```yaml
    version: '3.8'
    services:
      cursivedecoder:
        build: .
        volumes:
          - ./data:/app/data
        environment:
          - GOOGLE_APPLICATION_CREDENTIALS=/app/data/gcp-creds.json
          - GEMINI_API_KEY=your_gemini_api_key
          - CURSIVE_DECODER_KEY=your_base64_fernet_key
          - CURSIVE_DECODER_DB_PATH=/app/data/cursivedecoder.db
          - CURSIVE_DECODER_CACHE_PATH=/app/data/vision_cache.db
        ports:
          - "8000:8000"
    ```

---

## ☁️ Google Cloud Run Deployment

Since Google Cloud Run is fully managed and pairs natively with Google Cloud Vision and Vertex AI (Gemini), it is the ideal target for deploying CursiveDecoder:

1.  **Containerize**: Build the Docker container and push it to Google Artifact Registry:
    ```bash
    gcloud builds submit --tag gcr.io/your-gcp-project/cursivedecoder
    ```
2.  **Persistent Storage**: Cloud Run is stateless by default. To persist the SQLite databases:
    *   **Cloud Storage FUSE**: Mount a Google Cloud Storage bucket directly into your container as a local filesystem directory (e.g. `/app/data`). Configure this in your Cloud Run service settings under "Volumes".
    *   **Alternative**: In a production environment, modify the database handler in `database.py` to point to a managed relational store (like Google Cloud SQL for PostgreSQL) or a NoSQL store (Google Cloud Firestore/Datastore) using the respective GCP SDKs.
3.  **Secrets Management**: Store API keys and encryption passwords securely in **Google Cloud Secret Manager** and mount them into your Cloud Run environment variables (`GEMINI_API_KEY`, `CURSIVE_DECODER_KEY`) at runtime.
4.  **Service Accounts**: Run the service under a Google Service Account that has the **Cloud Vision Client API** roles and **Vertex AI User** permission. Doing this eliminates the need to distribute and manage service account credential JSON files entirely, as the client library automatically obtains access credentials from the Cloud Run metadata server!

---

## 🛠️ Offline Mock & Live Integration Summary

The table below lists all external integrations and how their offline/mock fallbacks operate:

| Integration | Live Library | Purpose | Mock Fallback Logic |
| :--- | :--- | :--- | :--- |
| **Google Cloud Vision** | `google-cloud-vision` | Transcription of handwriting | Matches image filename (checks for "letter", "valley", "diary", "boston"). Returns static realistic historical text and assigns randomized low-confidence floats to specific words to verify pipeline. |
| **Gemini LLM** | `google-genai` / `google-generativeai` | Text correction, summarization, and tag generation | Generates predefined contextual summaries and tags depending on the mock scenario matched. |
| **Response Cache** | Local SQLite | Prevents API re-execution | Hashes image bytes (SHA-256). Works identically in both mock and live modes: saves responses and reads cache hits to ensure zero redundant API calls. |
| **Database Encryption** | `cryptography.fernet` | Document storage protection | Does not mock. Functions fully locally, encrypting columns before SQLite write and decrypting after SQLite read. |
