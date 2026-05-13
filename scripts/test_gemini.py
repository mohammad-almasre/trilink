import os
import sys
from dotenv import load_dotenv
from google import genai

# Fix Windows console encoding for Arabic output
sys.stdout.reconfigure(encoding="utf-8")

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
response = client.models.generate_content(
    model="gemini-2.5-flash",
    contents="Say hello in Arabic.",
)
print(response.text)
