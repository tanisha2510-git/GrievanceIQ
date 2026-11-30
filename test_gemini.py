# test_gemini.py
# PURPOSE: Standalone connectivity test for the Gemini API using google-genai SDK.
#          Safely loads the API key from .env without printing or exposing it.

import os
import sys
from dotenv import load_dotenv

# 1. Load environment variables from .env
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY", "").strip()

# 2. Check if the key is missing or still set to the default placeholder
if not api_key or api_key in ("your-gemini-api-key-here", "your_gemini_api_key_here"):
    print("[FAILED] GEMINI_API_KEY is not configured in .env.")
    print("Please open the .env file and paste your Gemini API key from https://aistudio.google.com/app/apikey")
    sys.exit(1)

# 3. Import the google-genai SDK
try:
    from google import genai
    from google.genai.errors import APIError
except ImportError as e:
    print(f"[FAILED] google-genai library is not installed: {e}")
    sys.exit(1)

# 4. Initialize client and send test request
prompt = "Explain the purpose of a grievance management system in two sentences."

try:
    client = genai.Client(api_key=api_key)
    
    # Using gemini-3.5-flash (with gemini-3.8-flash fallback if needed)
    model_name = "gemini-3.5-flash"
    try:
        response = client.models.generate_content(
            model=model_name,
            contents=prompt
        )
    except APIError as api_err:
        if api_err.code == 503:
            # Fallback if 503 temporary high demand
            model_name = "gemini-3.8-flash"
            response = client.models.generate_content(
                model=model_name,
                contents=prompt
            )
        else:
            raise
    
    print("[PASSED] Gemini connection test successful!\n")
    print("Response:")
    print(response.text.strip())

except APIError as e:
    print("[FAILED] Gemini API returned an error:")
    if e.code == 400 or "API_KEY_INVALID" in str(e) or "INVALID_ARGUMENT" in str(e):
        print("- Cause: The API key provided in .env appears to be invalid or malformed.")
    elif e.code == 429 or "RESOURCE_EXHAUSTED" in str(e):
        print("- Cause: Quota limit reached or rate limit exceeded. Please check your AI Studio quota.")
    elif e.code == 403 or "PERMISSION_DENIED" in str(e):
        print("- Cause: Permission denied. Make sure the API key has permission for Gemini API.")
    else:
        print(f"- Error code: {e.code}")
        print(f"- Details: {e.message}")
    sys.exit(1)

except Exception as e:
    err_str = str(e)
    print("[FAILED] Connection failed:")
    if "ConnectError" in err_str or "timeout" in err_str.lower() or "network" in err_str.lower():
        print("- Cause: Network connection error. Please check your internet connection.")
    else:
        print(f"- Cause: {type(e).__name__}: {err_str}")
    sys.exit(1)
