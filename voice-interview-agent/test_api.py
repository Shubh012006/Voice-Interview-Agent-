import os
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("GOOGLE_API_KEY")
print(f"Key starts with: {API_KEY[:10]}...")
print(f"Key length: {len(API_KEY)}")

genai.configure(api_key=API_KEY)

try:
    model = genai.GenerativeModel("gemini-2.5-flash")
    response = model.generate_content("Say hello in one word.")
    print(f"SUCCESS: {response.text}")
except Exception as e:
    print(f"FAILED: {e}")
