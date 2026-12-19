from pathlib import Path

from sqlalchemy.orm import Session

from backend.app.database import engine
from backend.app.models import Document

from backend.app.services.image_ingestion_service import (
    ImageIngestionService
)


# Directory containing extracted images
IMAGE_DIRECTORY = Path(
    "backend/storage/extracted_images"
)

# Original PDF filename
DOCUMENT_FILENAME = "DSCA-PartA.pdf"

SUPPORTED_FORMATS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".bmp"
}


# Step 1: Find the existing document in PostgreSQL
with Session(engine) as session:

    document = (
        session.query(Document)
        .filter(Document.filename == DOCUMENT_FILENAME)
        .first()
    )

    if not document:
        raise ValueError(
            f"Document '{DOCUMENT_FILENAME}' "
            "was not found in PostgreSQL."
        )

    document_id = str(document.id)
    user_id = str(document.user_id)


print("\nDocument ID:", document_id)


# Step 2: Find extracted images
image_paths = [
    path
    for path in IMAGE_DIRECTORY.rglob("*")
    if path.is_file()
    and path.suffix.lower() in SUPPORTED_FORMATS
]


if not image_paths:
    raise FileNotFoundError(
        "No extracted images found."
    )


print("\nTotal extracted images:", len(image_paths))


# Step 3: Prepare image metadata
images = []

for index, image_path in enumerate(image_paths, start=1):

    images.append({

        "filename": image_path.name,

        "image_path": str(image_path),

        "document_name": DOCUMENT_FILENAME,

        "page_number": int(
            image_path.name.split("_")[1]
        ),

        "image_index": index,

        "width": 0,

        "height": 0,

        "format": image_path.suffix.replace(".", ""),

        "size_bytes": image_path.stat().st_size
    })


# Step 4: Run complete image ingestion pipeline
image_ingestion_service = ImageIngestionService()

result = image_ingestion_service.process_images(
    document_id=document_id,
    images=images,
    user_id=user_id
)


# Step 5: Display results
print("\n========== IMAGE INGESTION RESULTS ==========")

print("Document ID:", result["document_id"])

print("Total Images:", result["total_images"])

print("Storage Status:", result["status"])

print("\nStorage Details:")
print(result["storage_result"])

print("\nImage ingestion test completed successfully!")