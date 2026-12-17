from PIL import Image
import torch
from transformers import TrOCRProcessor, VisionEncoderDecoderModel

MODEL_NAME = "microsoft/trocr-base-handwritten"
IMAGE_PATH = "prescription_test.webp.jpeg"

print("Loading TrOCR...")

processor = TrOCRProcessor.from_pretrained(MODEL_NAME)
model = VisionEncoderDecoderModel.from_pretrained(MODEL_NAME)

device = torch.device("cpu")
model.to(device)
model.eval()

image = Image.open(IMAGE_PATH).convert("RGB")

# Crop individual handwritten sections
crops = [
    (180, 180, 1050, 330),
    (200, 300, 1100, 450),
    (250, 430, 1100, 620),
    (250, 650, 1100, 900),
    (250, 900, 1100, 1120),
    (250, 1100, 1100, 1300),
    (250, 1300, 1050, 1590)
]

print("\nRecognizing individual sections...\n")

for i, box in enumerate(crops, start=1):

    cropped_image = image.crop(box)

    pixel_values = processor(
        images=cropped_image,
        return_tensors="pt"
    ).pixel_values.to(device)

    with torch.no_grad():
        generated_ids = model.generate(
            pixel_values,
            max_new_tokens=100
        )

    text = processor.batch_decode(
        generated_ids,
        skip_special_tokens=True
    )[0]

    print(f"Section {i}: {text}")

print("\nPrescription recognition completed!")