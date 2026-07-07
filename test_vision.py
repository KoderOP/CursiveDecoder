#!/usr/bin/env python3
"""
CursiveDecoder - Step 0: Google Cloud Vision API Credentials Sanity Check.
This script tests Google Cloud Vision's DOCUMENT_TEXT_DETECTION feature
using an image path provided via the command line.
It prints the raw JSON response to verify application credentials.
"""

import os
import sys
import argparse

def main():
    parser = argparse.ArgumentParser(description="Test Google Cloud Vision DOCUMENT_TEXT_DETECTION.")
    parser.add_argument("image_path", help="Path to the sample image file to analyze.")
    args = parser.parse_args()

    # 1. Verification of environment variable
    creds_env = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
    if creds_env:
        print(f"[INFO] GOOGLE_APPLICATION_CREDENTIALS is set to: {creds_env}")
        if not os.path.exists(creds_env):
            print(f"[WARNING] Credentials file does not exist at: {creds_env}")
    else:
        print("[WARNING] GOOGLE_APPLICATION_CREDENTIALS environment variable is not set.")
        print("[WARNING] The client will attempt to use default system/metadata credentials if available.")

    # 2. Check if the image file exists
    if not os.path.exists(args.image_path):
        print(f"[ERROR] Image file not found: {args.image_path}")
        sys.exit(1)

    print(f"[INFO] Reading image: {args.image_path}")
    try:
        with open(args.image_path, "rb") as image_file:
            content = image_file.read()
    except Exception as e:
        print(f"[ERROR] Failed to read image file: {e}")
        sys.exit(1)

    # 3. Initialize Vision client
    print("[INFO] Initializing Google Cloud Vision client...")
    try:
        from google.cloud import vision
        from google.protobuf.json_format import MessageToJson
    except ImportError:
        print("[ERROR] Failed to import google-cloud-vision or protobuf.")
        print("Please install them first: pip install google-cloud-vision protobuf")
        sys.exit(1)

    try:
        client = vision.ImageAnnotatorClient()
    except Exception as e:
        print(f"[ERROR] Failed to create ImageAnnotatorClient: {e}")
        print("Make sure you have valid credentials set up.")
        sys.exit(1)

    # 4. Construct request and call API
    print("[INFO] Sending request to Google Cloud Vision API (DOCUMENT_TEXT_DETECTION)...")
    image = vision.Image(content=content)
    
    try:
        response = client.document_text_detection(image=image)
    except Exception as e:
        print(f"[ERROR] API call failed: {e}")
        sys.exit(1)

    # 5. Check for API errors
    if response.error.message:
        print(f"[ERROR] Vision API returned error: {response.error.message}")
        print(f"Details: {response.error.code} - {response.error.details}")
        sys.exit(1)

    # 6. Parse and print the JSON response
    print("\n[SUCCESS] Received response from Google Cloud Vision API!")
    print("--------------------------------------------------------------------------------")
    try:
        # Convert response protobuf to a standard JSON string
        json_response = MessageToJson(response._pb)
        print(json_response)
    except Exception as e:
        print(f"[WARNING] Failed to serialize response to JSON: {e}")
        print("Falling back to raw printing of full_text_annotation...")
        if response.full_text_annotation:
            print(response.full_text_annotation.text)
        else:
            print("No text detected.")

    print("--------------------------------------------------------------------------------")
    print("[INFO] Sanity check completed successfully.")

if __name__ == "__main__":
    main()
