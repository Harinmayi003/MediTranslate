
import os
import json
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from PIL import Image

# Load API key
env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path)

API_KEY = os.getenv("GEMINI_API_KEY")

if not API_KEY:
    raise ValueError("GEMINI_API_KEY not found in .env file")

client = genai.Client(api_key=API_KEY)

MODEL = "gemini-3.5-flash-lite"
IMAGE_PATH = "prescription_test.webp.jpeg"

print("Loading prescription image...")
image = Image.open(IMAGE_PATH)

prompt = """
You are a careful handwritten medical prescription text extraction assistant.

Your task is ONLY to read and extract what is visibly written in the uploaded prescription.

Do not diagnose, recommend medicines, or provide medical advice.

For every medicine, extract:

1. medicine_name
2. dosage
3. frequency
4. timing
5. food_instruction
6. duration
7. confidence
8. verification_status

STRICT RULES:

- Never guess or invent medicine names.
- Preserve the medicine name as written, even if uncertain.
- Do not infer dosage or frequency from common medical practices.
- Do not assume morning, afternoon, or night unless visibly written.
- Do not assume before-food or after-food instructions.
- Do not convert unclear abbreviations into definite instructions.
- Use null when a field cannot be read or is not written.
- If only part of a medicine name is readable, explain this in unreadable_text.
- Confidence must be High, Medium, or Low based on handwriting clarity.
- verification_status must be "needs_verification" unless the writing is completely clear.
- Do not treat a readable medicine name as proof that its instructions are correct.

Return ONLY valid JSON in this exact structure:

{
  "medicines": [
    {
      "medicine_name": "string or null",
      "dosage": "string or null",
      "frequency": "string or null",
      "timing": "string or null",
      "food_instruction": "string or null",
      "duration": "string or null",
      "confidence": "High, Medium, or Low",
      "verification_status": "needs_verification"
    }
  ],
  "unreadable_text": [],
  "warning": "Please verify all extracted medicine names and instructions with the prescribing doctor or pharmacist."
}

Return no Markdown formatting or additional explanations.
"""

print("Sending image to Gemini Vision...")

response = client.models.generate_content(
    model=MODEL,
    contents=[prompt, image]
)

print("\n========== GEMINI PRESCRIPTION RESULT ==========\n")

try:
    result = json.loads(response.text)
    print(json.dumps(result, indent=4, ensure_ascii=False))

except (json.JSONDecodeError, TypeError):
    print("Gemini did not return valid JSON.")
    print(response.text)

print("\n================================================")