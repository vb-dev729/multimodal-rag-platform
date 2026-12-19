from sqlalchemy.orm import Session

from backend.app.database import engine
from backend.app.models import Document, DocumentImage
from backend.app.services.image_store import save_images


DOCUMENT_ID = "56d769d5-b604-4c47-807c-71c2beea698b"


# Step 1: Retrieve the document owner and an existing image
with Session(engine) as session:

    document = (
        session.query(Document)
        .filter(
            Document.id == DOCUMENT_ID
        )
        .first()
    )

    if not document:
        raise ValueError("Document not found.")

    user_id = str(document.user_id)

    image = (
        session.query(DocumentImage)
        .filter(
            DocumentImage.document_id == DOCUMENT_ID
        )
        .first()
    )

    if not image:
        raise ValueError("No existing image found.")

    # Prepare the same image for another insertion
    test_image = {
        "filename": image.image_filename,
        "document_name": image.document_name,
        "image_path": image.image_path,
        "page_number": image.page_number,
        "image_index": image.image_index,
        "width": image.width,
        "height": image.height,
        "format": image.format,
        "size_bytes": image.size_bytes,
        "description": image.description,
        "embedding": list(image.embedding)
    }

    image_id_before = image.image_id


# Step 2: Count records before insertion
with Session(engine) as session:

    count_before = (
        session.query(DocumentImage)
        .filter(
            DocumentImage.document_id == DOCUMENT_ID
        )
        .count()
    )


# Step 3: Attempt to save the same image again
result = save_images(
    document_id=DOCUMENT_ID,
    embedded_images=[test_image],
    user_id=user_id
)


# Step 4: Count records after insertion
with Session(engine) as session:

    count_after = (
        session.query(DocumentImage)
        .filter(
            DocumentImage.document_id == DOCUMENT_ID
        )
        .count()
    )

    updated_image = (
        session.query(DocumentImage)
        .filter(
            DocumentImage.document_id == DOCUMENT_ID,
            DocumentImage.image_filename == test_image["filename"]
        )
        .first()
    )

    image_id_after = updated_image.image_id


# Step 5: Display results
print("\n========== DUPLICATE PROTECTION TEST ==========")

print("Image filename:", test_image["filename"])

print("Records before:", count_before)

print("Records after:", count_after)

print("Image ID before:", image_id_before)

print("Image ID after:", image_id_after)

print("Storage result:", result)


assert count_before == count_after, "Duplicate record created!"

assert image_id_before == image_id_after, "Existing image ID changed!"

print("\nSUCCESS: Duplicate protection is working!")