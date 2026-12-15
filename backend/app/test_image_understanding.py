from backend.app.services.image_understanding import (
    ImageUnderstandingService
)

from backend.app.ingestion.image_extractor import (
    extract_images_from_pdf
)


PDF_PATH = r"C:\Users\HP\Downloads\DSCA-PartA.pdf"


# Read PDF
with open(PDF_PATH, "rb") as pdf_file:
    pdf_bytes = pdf_file.read()


# Extract images
images = extract_images_from_pdf(
    pdf_bytes=pdf_bytes,
    filename="DSCA-PartA.pdf"
)


# Initialize Gemini Vision service
image_service = ImageUnderstandingService()


# Test only the first image to control API usage
if images:

    image = images[0]

    print("\nProcessing Image...")
    print("Filename:", image["filename"])
    print("Page:", image["page_number"])

    description = image_service.describe_image(
        image_path=image["image_path"]
    )

    print("\nImage Description:")
    print("=" * 60)
    print(description)
    print("=" * 60)

else:
    print("No images found.")