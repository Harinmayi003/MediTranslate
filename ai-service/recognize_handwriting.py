from PIL import Image
import torch
from transformers import TrOCRProcessor, VisionEncoderDecoderModel

MODEL_NAME = "microsoft/trocr-base-handwritten"
IMAGE_PATH = "handwriting_test.jpeg"

print("Loading TrOCR...")

processor = TrOCRProcessor.from_pretrained(MODEL_NAME)
model = VisionEncoderDecoderModel.from_pretrained(MODEL_NAME)

device = torch.device("cpu")
model.to(device)
model.eval()

image = Image.open(IMAGE_PATH).convert("RGB")

# Crop the first handwritten line
line1 = image.crop((100, 780, 1200, 930))

# Crop the second handwritten line
line2 = image.crop((360, 980, 850, 1120))

lines = [line1, line2]

for index, line in enumerate(lines, start=1):

    pixel_values = processor(
        images=line,
        return_tensors="pt"
    ).pixel_values.to(device)

    with torch.no_grad():
        generated_ids = model.generate(
            pixel_values,
            max_new_tokens=64
        )

    text = processor.batch_decode(
        generated_ids,
        skip_special_tokens=True
    )[0]

    print(f"\nLine {index}: {text}")

print("\nRecognition test completed!")