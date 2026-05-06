import os
from dotenv import load_dotenv
import google.generativeai as genai

# Load environment variables
load_dotenv()

# Get API key from .env
API_KEY = os.getenv("GEMINI_API_KEY")

if not API_KEY:
    print("❌ GEMINI_API_KEY not found in .env file")
    exit()

print(f"Testing API key: {API_KEY[:8]}...{API_KEY[-4:]}")

try:
    # Configure Gemini
    genai.configure(api_key=API_KEY)

    # List available models
    models = genai.list_models()

    print("✅ API Key accepted! Available models:")

    for model in models:
        print(f"  - {model.name}")

    # Test generation
    model = genai.GenerativeModel("gemini-1.5-flash")

    response = model.generate_content(
        "Say 'API key is working'"
    )

    print(f"✅ Generation successful: {response.text}")

except Exception as e:
    print(f"❌ Error: {e}")

    if hasattr(e, "response"):
        print(f"Response status: {e.response.status_code}")
        print(f"Response text: {e.response.text}")
