from pathlib import Path
from PIL import Image
from sqlalchemy.orm import Session

from backend.app.database import engine
from backend.app.models import Document
from backend.app.services.image_ingestion_service import ImageIngestionService


# Existing Supabase document ID
DOCUMENT_ID = "56d769d5-b604-4c47-807c-71c2beea698b"

# Missing image
IMAGE_PATH = Path(
    "backend/storage/extracted_images/"
    "C__Users_HP_Downloads_DSCA-PartA_0f1083fa/"
    "page_19_image_1.jpeg"
)

DOCUMENT_NAME = "DSCA-PartA.pdf"


def main():

    print("\n========== MISSING IMAGE INGESTION ==========")

    if not IMAGE_PATH.exists():
        raise FileNotFoundError(
            f"Image not found: {IMAGE_PATH}"
        )

    # Read image dimensions
    with Image.open(IMAGE_PATH) as img:
        width, height = img.size
        image_format = img.format

    image_metadata = {
        "filename": IMAGE_PATH.name,
        "image_path": str(IMAGE_PATH),
        "document_name": DOCUMENT_NAME,
        "page_number": 19,
        "image_index": 1,
        "width": width,
        "height": height,
        "format": image_format,
        "size_bytes": IMAGE_PATH.stat().st_size
    }

    print("Image:", IMAGE_PATH.name)
    print("Dimensions:", width, "x", height)
    print("Format:", image_format)

    # Look up the document owner
    with Session(engine) as session:
        document = (
            session.query(Document)
            .filter(Document.id == DOCUMENT_ID)
            .first()
        )
        if not document:
            raise ValueError("Document not found.")
        user_id = str(document.user_id)

    # Process ONLY this image
    ingestion_service = ImageIngestionService()

    result = ingestion_service.process_images(
        document_id=DOCUMENT_ID,
        images=[image_metadata],
        user_id=user_id
    )

    print("\n========== INGESTION RESULT ==========")
    print(result)

    if result.get("storage_result", {}).get("status") == "stored_successfully":
        print("\nSUCCESS: Missing image ingestion completed!")
    else:
        print("\nPlease inspect the ingestion result.")


if __name__ == "__main__":
    main()