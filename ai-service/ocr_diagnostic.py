import cv2
import pytesseract

pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)

image = cv2.imread("medical_report_300dpi.png")

gray = cv2.cvtColor(
    image,
    cv2.COLOR_BGR2GRAY
)

# Method 1: Original grayscale
images = {
    "Original Grayscale": gray
}

# Method 2: Otsu thresholding
images["Otsu"] = cv2.threshold(
    gray,
    0,
    255,
    cv2.THRESH_BINARY + cv2.THRESH_OTSU
)[1]

# Method 3: Adaptive thresholding
images["Adaptive"] = cv2.adaptiveThreshold(
    gray,
    255,
    cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
    cv2.THRESH_BINARY,
    31,
    11
)

# Test different OCR modes
for image_name, processed_image in images.items():

    for psm in [3, 4, 6, 11]:

        text = pytesseract.image_to_string(
            processed_image,
            lang="eng",
            config=f"--oem 3 --psm {psm}"
        )

        print("\n" + "=" * 50)
        print(image_name, "| PSM:", psm)
        print("=" * 50)

        print(text)