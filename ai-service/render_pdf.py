import fitz

# Ask for the original PDF location
pdf_path = input("Enter the full path of your PDF: ")

# Open PDF
document = fitz.open(pdf_path)

# Render the first page at 300 DPI
page = document[0]

matrix = fitz.Matrix(300 / 72, 300 / 72)

pix = page.get_pixmap(
    matrix=matrix,
    alpha=False
)

# Save high-resolution image
output_path = "medical_report_300dpi.png"

pix.save(output_path)

print("High-resolution image created successfully!")
print("Saved as:", output_path)
print("Image dimensions:", pix.width, "x", pix.height)

document.close()