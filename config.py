"""
CursiveDecoder Configuration Management.
Handles environment variables, credentials, database paths, and encryption keys.
"""

import os
import sys
import base64
from pathlib import Path
from cryptography.fernet import Fernet

# Root directory of the project
BASE_DIR = Path(__file__).resolve().parent

# Database configuration
DB_PATH = os.environ.get("CURSIVE_DECODER_DB_PATH", str(BASE_DIR / "cursivedecoder.db"))

# OCR API Response Cache configuration
CACHE_PATH = os.environ.get("CURSIVE_DECODER_CACHE_PATH", str(BASE_DIR / "vision_cache.db"))

# Live vs. Mock mode settings
# If set to True, the system runs in Mock mode.
# If False or unset, it will try to use live API credentials, but falls back to Mock if they are missing.
MOCK_MODE = os.environ.get("CURSIVE_DECODER_MOCK", "False").lower() in ("true", "1", "yes")

# Gemini API Key for Correction and Archivist Agents
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")

# Google Application Credentials for Vision API
GOOGLE_APPLICATION_CREDENTIALS = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")

# Check if we should log warnings or use offline mode
def is_vision_configured() -> bool:
    if GOOGLE_APPLICATION_CREDENTIALS and os.path.exists(GOOGLE_APPLICATION_CREDENTIALS):
        return True
    return False

def is_gemini_configured() -> bool:
    return bool(GEMINI_API_KEY)

# Encryption Key Management (Security Feature)
# A Fernet key must be 32 url-safe base64-encoded bytes.
ENCRYPTION_KEY_ENV = os.environ.get("CURSIVE_DECODER_KEY")
KEY_FILE = BASE_DIR / ".key"

def load_or_create_encryption_key() -> bytes:
    """
    Loads encryption key from environment variable, fallback to a local .key file.
    Generates a new key file if none is found.
    """
    # 1. Check environment variable
    if ENCRYPTION_KEY_ENV:
        try:
            # Validate it's a proper Fernet key
            key_bytes = ENCRYPTION_KEY_ENV.encode('utf-8')
            Fernet(key_bytes)
            return key_bytes
        except Exception:
            print("[WARNING] Invalid encryption key in CURSIVE_DECODER_KEY environment variable. Falling back...")

    # 2. Check local key file
    if KEY_FILE.exists():
        try:
            key_bytes = KEY_FILE.read_bytes()
            Fernet(key_bytes)
            return key_bytes
        except Exception:
            print("[WARNING] Invalid encryption key in local key file. Re-generating...")

    # 3. Generate a new key and save to file
    print("[INFO] No valid encryption key found. Generating a new key file at .key...")
    new_key = Fernet.generate_key()
    try:
        KEY_FILE.write_bytes(new_key)
        # Set file permissions to owner read/write only if not on Windows (best-effort security)
        try:
            os.chmod(KEY_FILE, 0o600)
        except Exception:
            pass
    except Exception as e:
        print(f"[WARNING] Failed to write key file: {e}. Cryptography will use a transient in-memory key.")
    return new_key

# Global encryption key and helper functions
ENCRYPTION_KEY = load_or_create_encryption_key()
cipher_suite = Fernet(ENCRYPTION_KEY)

def encrypt_value(value: str) -> str:
    """Encrypts a string value using Fernet symmetric encryption."""
    if not value:
        return ""
    encrypted_bytes = cipher_suite.encrypt(value.encode('utf-8'))
    return encrypted_bytes.decode('utf-8')

def decrypt_value(encrypted_value: str) -> str:
    """Decrypts a base64 encrypted string back to plaintext."""
    if not encrypted_value:
        return ""
    try:
        decrypted_bytes = cipher_suite.decrypt(encrypted_value.encode('utf-8'))
        return decrypted_bytes.decode('utf-8')
    except Exception as e:
        print(f"[ERROR] Decryption failed: {e}")
        return "[DECRYPTION ERROR: INVALID KEY]"

# Summary configuration log
def print_config_summary():
    print("=" * 60)
    print("           CursiveDecoder Configuration Summary")
    print("=" * 60)
    print(f"Database Path:      {DB_PATH}")
    print(f"Cache Path:         {CACHE_PATH}")
    
    vision_ok = is_vision_configured()
    print(f"Vision API:         {'LIVE' if (vision_ok and not MOCK_MODE) else 'MOCK FALLBACK'}")
    if not vision_ok and not MOCK_MODE:
        print("  -> (No valid GOOGLE_APPLICATION_CREDENTIALS set/found)")
        
    gemini_ok = is_gemini_configured()
    print(f"Gemini LLM API:     {'LIVE' if (gemini_ok and not MOCK_MODE) else 'MOCK/STUBBED'}")
    if not gemini_ok and not MOCK_MODE:
        print("  -> (No GEMINI_API_KEY environment variable set/found)")
        
    print(f"Encryption Key:     {'Using environment key' if ENCRYPTION_KEY_ENV else 'Using local .key file'}")
    print("=" * 60)
