import re
import fitz
import cv2
import pytesseract
import numpy as np
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel

from fastapi import FastAPI, UploadFile, File, HTTPException


# Tesseract configuration
pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)

# Load environment variables
env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path)

# Initialize Gemini
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY not found in .env")

gemini_client = genai.Client(api_key=GEMINI_API_KEY)

GEMINI_MODEL = "gemini-3.5-flash-lite"

# FastAPI application
app = FastAPI(
    title="MediTranslate AI Service",
    description="AI-powered medical report translation and explanation service",
    version="1.0.0"
)


@app.get("/")
def home():
    return {
        "message": "Welcome to MediTranslate AI Service!",
        "status": "Running Successfully"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


# Create a structured record only when a numeric result and
# a numeric reference interval can both be read.
def _build_medical_record(test_name, result_text, unit, reference_range):
    range_match = re.search(
        r"([\d,]+(?:\.\d+)?)\s*[–—-]\s*([\d,]+(?:\.\d+)?)",
        reference_range
    )

    if not range_match:
        return None

    try:
        result = float(result_text.replace(",", ""))
        lower = float(range_match.group(1).replace(",", ""))
        upper = float(range_match.group(2).replace(",", ""))

        if lower > upper:
            return None

        if result < lower:
            status = "Below Reference Range"
        elif result > upper:
            status = "Above Reference Range"
        else:
            status = "Within Reference Range"

        return {
            "test_name": test_name.strip(),
            "result": result,
            "unit": unit.strip(),
            "reference_range": reference_range.strip(),
            "status": status
        }

    except (ValueError, AttributeError):
        return None


def extract_medical_data(text):
    results = []
    seen = set()

    # Format 1: all fields on one line.
    # Example: Haemoglobin 12.8 g/dL 12.0-15.5
    row_pattern = re.compile(
        r"^(.*?)\s+"
        r"([\d,]+(?:\.\d+)?)\s+"
        r"([^\s]+)\s+"
        r"([\d,]+(?:\.\d+)?\s*[–—-]\s*[\d,]+(?:\.\d+)?)\s*$"
    )

    for raw_line in text.splitlines():
        match = row_pattern.match(raw_line.strip())
        if not match:
            continue

        record = _build_medical_record(
            match.group(1),
            match.group(2),
            match.group(3),
            match.group(4)
        )

        if record:
            key = record["test_name"].lower()
            if key not in seen:
                results.append(record)
                seen.add(key)

    # Format 2: text-based PDF with one field per line.
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    header_index = next(
        (i for i, line in enumerate(lines)
         if line.lower() == "reference range"),
        -1
    )

    if header_index >= 0:
        i = header_index + 1

        while i + 3 < len(lines):
            test_name = lines[i]

            if test_name.lower() in {
                "additional notes",
                "laboratory comment",
                "end of sample report"
            }:
                break

            record = _build_medical_record(
                test_name,
                lines[i + 1],
                lines[i + 2],
                lines[i + 3]
            )

            if record:
                key = record["test_name"].lower()
                if key not in seen:
                    results.append(record)
                    seen.add(key)

            i += 4

    return results


# OCR: diagnostic testing showed grayscale + PSM 3
# worked best on the current high-resolution sample.
def extract_text_from_image(image_bytes):
    image_array = np.frombuffer(image_bytes, np.uint8)

    image = cv2.imdecode(
        image_array,
        cv2.IMREAD_COLOR
    )

    if image is None:
        raise ValueError("Unable to read the uploaded image.")

    gray = cv2.cvtColor(
        image,
        cv2.COLOR_BGR2GRAY
    )

    return pytesseract.image_to_string(
        gray,
        lang="eng",
        config="--oem 3 --psm 3"
    )


@app.post("/extract-pdf")
async def extract_pdf(file: UploadFile = File(...)):
    pdf_document = None

    try:
        if not file.filename or not file.filename.lower().endswith(".pdf"):
            raise HTTPException(
                status_code=400,
                detail="Please upload a PDF file."
            )

        contents = await file.read()

        if not contents:
            raise HTTPException(
                status_code=400,
                detail="The uploaded file is empty."
            )

        if len(contents) > 10 * 1024 * 1024:
            raise HTTPException(
                status_code=413,
                detail="File size must not exceed 10 MB."
            )

        if not contents.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=400,
                detail="The uploaded file is not a valid PDF."
            )

        pdf_document = fitz.open(
            stream=contents,
            filetype="pdf"
        )

        page_texts = []

        for page_number, page in enumerate(pdf_document, start=1):
            page_text = page.get_text()

            # Use OCR only when this PDF page has no selectable text.
            if not page_text.strip():
                pix = page.get_pixmap(
                    matrix=fitz.Matrix(300 / 72, 300 / 72),
                    alpha=False
                )
                page_text = extract_text_from_image(
                    pix.tobytes("png")
                )

            page_texts.append(
                f"\n--- Page {page_number} ---\n{page_text}"
            )

        page_count = len(pdf_document)
        extracted_text = "\n".join(page_texts)
        medical_data = extract_medical_data(extracted_text)

        message = (
            "PDF processed successfully!"
            if extracted_text.strip()
            else "No readable text found in the PDF."
        )

        return {
            "filename": file.filename,
            "pages": page_count,
            "message": message,
            "extracted_text": extracted_text,
            "medical_data": medical_data
        }

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=400,
            detail=f"Unable to process PDF: {str(error)}"
        )

    finally:
        if pdf_document is not None:
            pdf_document.close()
        await file.close()


@app.post("/extract-image")
async def extract_image(file: UploadFile = File(...)):
    try:
        if not file.filename or not file.filename.lower().endswith(
            (".jpg", ".jpeg", ".png")
        ):
            raise HTTPException(
                status_code=400,
                detail="Please upload a JPG or PNG image."
            )

        contents = await file.read()

        if not contents:
            raise HTTPException(
                status_code=400,
                detail="The uploaded file is empty."
            )

        if len(contents) > 10 * 1024 * 1024:
            raise HTTPException(
                status_code=413,
                detail="File size must not exceed 10 MB."
            )

        extracted_text = extract_text_from_image(contents)
        medical_data = extract_medical_data(extracted_text)

        message = (
            "Image processed successfully!"
            if extracted_text.strip()
            else "No readable text found in the image."
        )

        return {
            "filename": file.filename,
            "message": message,
            "extracted_text": extracted_text,
            "medical_data": medical_data
        }

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=400,
            detail=f"Unable to process image: {str(error)}"
        )

    finally:
        await file.close()
# -------------------------------
# AI MEDICAL REPORT EXPLANATION
# -------------------------------

class MedicalResult(BaseModel):
    test_name: str
    result: float
    unit: str
    reference_range: str
    status: str


class ExplainReportRequest(BaseModel):
    medical_data: list[MedicalResult]


@app.post("/explain-report")
def explain_report(request: ExplainReportRequest):

    # Convert medical results into text
    report_data = ""

    for item in request.medical_data:
        report_data += f"""
        Test Name: {item.test_name}
        Result: {item.result} {item.unit}
        Reference Range: {item.reference_range}
        Status: {item.status}
        """

    # Instructions for Gemini
    prompt = f"""
    You are MediTranslate, a medical report explanation assistant.

    Explain the following medical test results in simple,
    easy-to-understand English.

    Medical Report Data:
    {report_data}

    Instructions:

    1. Explain what each medical test measures.
    2. Explain the reported result in simple language.
    3. Compare the result only with the reference range
       provided in the report.
    4. Do not diagnose any disease or medical condition.
    5. Do not recommend medicines or treatments.
    6. Do not invent or modify medical values.
    7. If information is insufficient, clearly mention it.
    8. Remind the user that a qualified healthcare
       professional should interpret medical results.

    Use clear headings and simple language.
    """

    try:
        response = gemini_client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt
        )

        return {
            "message": "Medical report explained successfully!",
            "explanation": response.text
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"AI explanation failed: {str(e)}"
        )
# -------------------------------
# REGIONAL LANGUAGE TRANSLATION
# -------------------------------

class TranslateReportRequest(BaseModel):
    explanation: str
    target_language: str


@app.post("/translate-report")
def translate_report(request: TranslateReportRequest):

    supported_languages = [
        "Telugu",
        "Kannada",
        "Hindi",
        "Tamil",
        "Malayalam"
    ]

    # Validate the requested language
    if request.target_language not in supported_languages:
        raise HTTPException(
            status_code=400,
            detail="Unsupported language. Choose Telugu, Kannada, Hindi, Tamil or Malayalam."
        )

    prompt = f"""
    You are MediTranslate, a medical information translation assistant.

    Translate the following medical report explanation into
    {request.target_language}.

    IMPORTANT INSTRUCTIONS:

    1. Preserve all medical values and numerical results exactly.
    2. Preserve units and reference ranges exactly.
    3. Do not change the meaning of medical information.
    4. Use simple, natural language that ordinary people can understand.
    5. Keep important medical terminology accurate.
    6. Do not add new medical information.
    7. Do not diagnose diseases or recommend treatments.
    8. Preserve the medical safety disclaimer.
    9. Use the native script of the requested language.

    Text to translate:

    {request.explanation}
    """

    try:
        response = gemini_client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt
        )

        if not response.text:
            raise HTTPException(
                status_code=502,
                detail="Gemini returned an empty translation."
            )

        return {
            "message": "Translation completed successfully!",
            "target_language": request.target_language,
            "translated_explanation": response.text
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Translation service is temporarily unavailable."
        )
    