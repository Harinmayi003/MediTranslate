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
from PIL import Image
from io import BytesIO
import json

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Depends

from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
from uuid import uuid4

from database import SessionLocal
from models import Report
from auth import get_current_user
# Tesseract configuration (Windows + Linux)
TESSERACT_PATH = os.getenv("TESSERACT_CMD")

if TESSERACT_PATH:
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH

# Load environment variables
env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path)

# Tesseract configuration (Windows + Linux)
TESSERACT_PATH = os.getenv(
    "TESSERACT_CMD",
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    if os.name == "nt"
    else "tesseract"
)

pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH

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

#Authentication routes

from auth_routes import router as auth_router
app.include_router(auth_router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
         "https://medi-translate-one.vercel.app"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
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

def format_result_value(value):
    """Display whole-number results without an unnecessary .0 suffix."""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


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
        display_result = format_result_value(item.result)
        report_data += f"""
        Test Name: {item.test_name}
        Result: {display_result} {item.unit}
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
    9. Do not say that results are "normal" or that the person
       is healthy. A reference-range comparison alone cannot
       establish health or rule out a medical condition.
    10. In the final reminder, explain that extracted results
        fall within, below, or above only the reference intervals
        printed on this report, as applicable.

    Use clear headings and simple language. Preserve the
    numerical formatting supplied above; do not add .0 to
    whole-number results.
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
    10. Do not translate a reference-range comparison into a
         claim that the person is healthy or that all results are
         clinically normal. Make clear that it is only a comparison
         with the ranges printed on the uploaded report.
    11. Preserve whole-number formatting; do not add .0.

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


# -------------------------------
# COMPLETE REPORT PROCESSING
# -------------------------------

SUPPORTED_PROCESS_LANGUAGES = {
    "english": "English",
    "telugu": "Telugu",
    "kannada": "Kannada",
    "hindi": "Hindi",
    "tamil": "Tamil",
    "malayalam": "Malayalam",
}


def _extract_report_contents(filename: str, contents: bytes):
    """
    Extract readable text from a PDF or image and structure any
    medical test rows that contain a numeric result and reference range.
    """
    extension = Path(filename).suffix.lower()
    page_count = None

    if extension == ".pdf":
        if not contents.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=400,
                detail="The uploaded file is not a valid PDF."
            )

        pdf_document = None
        try:
            pdf_document = fitz.open(stream=contents, filetype="pdf")
            page_texts = []

            for page_number, page in enumerate(pdf_document, start=1):
                page_text = page.get_text()

                # OCR scanned pages that do not contain selectable text.
                if not page_text.strip():
                    pix = page.get_pixmap(
                        matrix=fitz.Matrix(300 / 72, 300 / 72),
                        alpha=False
                    )
                    page_text = extract_text_from_image(pix.tobytes("png"))

                page_texts.append(
                    f"\n--- Page {page_number} ---\n{page_text}"
                )

            page_count = len(pdf_document)
            extracted_text = "\n".join(page_texts)

        except HTTPException:
            raise
        except Exception:
            raise HTTPException(
                status_code=400,
                detail="Unable to read this PDF. Please check that it is not damaged or password-protected."
            )
        finally:
            if pdf_document is not None:
                pdf_document.close()

    elif extension in {".jpg", ".jpeg", ".png"}:
        extracted_text = extract_text_from_image(contents)

    else:
        raise HTTPException(
            status_code=400,
            detail="Please upload a PDF, JPG, JPEG or PNG file."
        )

    medical_data = extract_medical_data(extracted_text)

    return extracted_text, medical_data, page_count


@app.post("/process-report")
async def process_report(
    file: UploadFile = File(...),
    target_language: str = Form("English"),
    current_user=Depends(get_current_user)
):
    """
    Upload -> OCR -> AI explanation -> translation -> PostgreSQL storage.
    """
    db = SessionLocal()
    saved_file_path = None

    try:
        if not file.filename:
            raise HTTPException(
                status_code=400,
                detail="Please select a file to upload."
            )

        language_key = target_language.strip().lower()

        if language_key not in SUPPORTED_PROCESS_LANGUAGES:
            raise HTTPException(
                status_code=400,
                detail="Unsupported language."
            )

        selected_language = SUPPORTED_PROCESS_LANGUAGES[language_key]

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

        extracted_text, medical_data, page_count = _extract_report_contents(
            file.filename,
            contents
        )

        explanation = ""
        translated_explanation = ""

        if medical_data:
            explanation_request = ExplainReportRequest(
                medical_data=[
                    MedicalResult(**item) for item in medical_data
                ]
            )

            explanation_result = explain_report(explanation_request)
            explanation = explanation_result.get("explanation", "")

            if not explanation:
                raise HTTPException(
                    status_code=502,
                    detail="The AI explanation service returned an empty response."
                )

            if selected_language == "English":
                translated_explanation = explanation
            else:
                translation_request = TranslateReportRequest(
                    explanation=explanation,
                    target_language=selected_language
                )

                translation_result = translate_report(translation_request)

                translated_explanation = translation_result.get(
                    "translated_explanation", ""
                )

        # Save original document locally.
        upload_directory = Path("uploads/reports")
        upload_directory.mkdir(parents=True, exist_ok=True)

        file_extension = Path(file.filename).suffix.lower()
        unique_filename = f"{uuid4().hex}{file_extension}"

        saved_file_path = upload_directory / unique_filename
        saved_file_path.write_bytes(contents)

        processing_status = (
            "completed" if medical_data else "review_required"
        )

        report_result = {
            "filename": file.filename,
            "pages": page_count,
            "target_language": selected_language,
            "processing_status": processing_status,
            "extracted_text": extracted_text,
            "medical_data": medical_data,
            "explanation": explanation,
            "translated_explanation": translated_explanation
        }

        # Save report information in PostgreSQL.
        report = Report(
            original_filename=file.filename,
            file_path=str(saved_file_path),
            target_language=selected_language,
            report_data=report_result,
            user_id=current_user.id
   )

        db.add(report)
        db.commit()
        db.refresh(report)

        return {
            **report_result,
            "report_id": report.id,
            "message": (
                "Medical report processed successfully!"
                if medical_data
                else "Report saved, but manual review is required."
            ),
            "warning": (
                "Please verify extracted test names, values, units and "
                "reference ranges against the original report. OCR can "
                "make mistakes. This tool does not provide a diagnosis "
                "or treatment; discuss results with a qualified "
                "healthcare professional."
            )
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        db.rollback()
        print("Report processing error:", str(e))

        raise HTTPException(
            status_code=500,
            detail="The report could not be processed. Please try again."
        )

    finally:
        db.close()
        await file.close()
# -------------------------------
# HANDWRITTEN PRESCRIPTION EXTRACTION
# -------------------------------
# 
@app.post("/extract-prescription")
async def extract_prescription(file: UploadFile = File(...)):
    """
    Extract medicine names and written instructions
    from handwritten prescription images using Gemini Vision.
    """

    try:
        # Validate file extension
        if not file.filename or not file.filename.lower().endswith(
            (".jpg", ".jpeg", ".png", ".webp")
        ):
            raise HTTPException(
                status_code=400,
                detail="Please upload a JPG, JPEG, PNG or WEBP prescription image."
            )

        # Read uploaded image
        contents = await file.read()

        if not contents:
            raise HTTPException(
                status_code=400,
                detail="The uploaded image is empty."
            )

        if len(contents) > 10 * 1024 * 1024:
            raise HTTPException(
                status_code=413,
                detail="Image size must not exceed 10 MB."
            )

        # Validate image contents
        try:
            image = Image.open(BytesIO(contents))
            image.verify()

            image = Image.open(BytesIO(contents)).convert("RGB")

        except Exception:
            raise HTTPException(
                status_code=400,
                detail="Invalid or unreadable image. Please upload a valid prescription image."
            )

        # Gemini Vision extraction instructions
        prompt = """
        You are MediTranslate, a careful handwritten prescription
        text extraction assistant.

        Your ONLY task is to extract information visibly written
        in the uploaded prescription.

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
        - Preserve the medicine name as handwritten.
        - Do not silently correct medicine names.
        - Do not infer dosage or frequency from medical knowledge.
        - Do not assume morning, afternoon or night.
        - Do not assume before-food or after-food instructions.
        - Do not convert unclear abbreviations into definite instructions.
        - Use null when a field is not written or cannot be read.
        - Record unclear handwriting in unreadable_text.
        - Confidence must be High, Medium or Low.
        - Confidence describes handwriting readability, not medical accuracy.
        - Set verification_status to "needs_verification"
          for every medicine.
        - Extract only information visible in the image.

        Return ONLY valid JSON in this structure:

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

        Do not include Markdown formatting or explanations.
        """

        # Send image to Gemini Vision
        response = gemini_client.models.generate_content(
            model=GEMINI_MODEL,
            contents=[prompt, image]
        )

        if not response.text:
            raise HTTPException(
                status_code=502,
                detail="Gemini returned an empty response."
            )

        # Parse Gemini JSON response
        response_text = response.text.strip()

        if response_text.startswith("```"):
            response_text = re.sub(
                r"^```(?:json)?\s*|\s*```$",
                "",
                response_text,
                flags=re.IGNORECASE
            ).strip()

        try:
            prescription_data = json.loads(response_text)

        except json.JSONDecodeError:
            raise HTTPException(
                status_code=502,
                detail="Unable to interpret the AI extraction response. Please try again."
            )

        # Validate response structure
        if not isinstance(prescription_data, dict):
            raise HTTPException(
                status_code=502,
                detail="Invalid prescription extraction response."
            )

        medicines = prescription_data.get("medicines")

        if not isinstance(medicines, list):
            raise HTTPException(
                status_code=502,
                detail="The AI response did not contain a valid medicine list."
            )

        # Ensure every medicine has the expected fields
        required_fields = [
            "medicine_name",
            "dosage",
            "frequency",
            "timing",
            "food_instruction",
            "duration",
            "confidence",
            "verification_status"
        ]

        for medicine in medicines:

            if not isinstance(medicine, dict):
                raise HTTPException(
                    status_code=502,
                    detail="Invalid medicine entry in AI response."
                )

            for field in required_fields:
                medicine.setdefault(field, None)

            if medicine["confidence"] not in ["High", "Medium", "Low"]:
                medicine["confidence"] = "Low"

            # Always require human verification
            medicine["verification_status"] = "needs_verification"

        return {
            "filename": file.filename,
            "message": "Prescription image processed successfully!",
            "processing_status": "completed",
            "medicines": medicines,
            "unreadable_text": prescription_data.get(
                "unreadable_text", []
            ),
            "warning": (
                "AI extraction may contain errors. Verify every "
                "medicine name and instruction with the prescribing "
                "doctor or pharmacist before use."
            )
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Prescription extraction service is temporarily unavailable. Please try again."
        )

    finally:
        await file.close()

@app.get("/reports")
def get_reports(current_user=Depends(get_current_user)):
    db = SessionLocal()

    try:
        reports = (
            db.query(Report)
            .filter(Report.user_id == current_user.id)
            .order_by(Report.uploaded_at.desc())
            .all()
        )

        return [
            {
                "id": report.id,
                "original_filename": report.original_filename,
                "target_language": report.target_language,
                "uploaded_at": report.uploaded_at.isoformat()
                if report.uploaded_at else None,
            }
            for report in reports
        ]

    except Exception as e:
        print("Get reports error:", str(e))

        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve saved reports."
        )

    finally:
        db.close()

@app.get("/reports/{report_id}")
def get_report(
    report_id: int,
    current_user=Depends(get_current_user)
):
    db = SessionLocal()

    try:
        report = (
            db.query(Report)
            .filter(
                Report.id == report_id,
                Report.user_id == current_user.id
            )
            .first()
        )

        if report is None:
            raise HTTPException(
                status_code=404,
                detail="Report not found."
            )

        return {
            "id": report.id,
            "original_filename": report.original_filename,
            "target_language": report.target_language,
            "uploaded_at": report.uploaded_at.isoformat()
            if report.uploaded_at else None,
            "report_data": report.report_data,
        }

    except HTTPException:
        raise

    except Exception as e:
        print("Get report error:", str(e))

        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve report."
        )

    finally:
        db.close()

@app.delete("/reports/{report_id}")
def delete_report(
    report_id: int,
    current_user=Depends(get_current_user)
):
    db = SessionLocal()

    try:
        report = (
            db.query(Report)
            .filter(
                Report.id == report_id,
                Report.user_id == current_user.id
            )
            .first()
        )

        if report is None:
            raise HTTPException(
                status_code=404,
                detail="Report not found."
            )

        # Delete the original uploaded file if it exists
        if report.file_path:
            file_path = Path(report.file_path)

            if file_path.exists():
                file_path.unlink()

        # Delete the database record
        db.delete(report)
        db.commit()

        return {
            "message": "Report deleted successfully.",
            "report_id": report_id
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        db.rollback()
        print("Delete report error:", str(e))

        raise HTTPException(
            status_code=500,
            detail="Failed to delete report."
        )

    finally:
        db.close()