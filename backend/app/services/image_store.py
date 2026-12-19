import uuid

from sqlalchemy.dialects.postgresql import insert

from backend.app.database import user_session
from backend.app.models import Document, DocumentImage


def save_images(
    document_id: str,
    embedded_images: list,
    user_id=None
):
    """
    Save image metadata, descriptions and embeddings.

    Verifies that the target document belongs to the
    authenticated user before inserting or updating images.

    If an image already exists for the same document
    and filename, update the existing record.
    """

    if not user_id:
        raise ValueError("User ID is required.")

    try:
        user_uuid = uuid.UUID(str(user_id))
    except (ValueError, TypeError, AttributeError):
        raise ValueError("Invalid user UUID.")

    try:
        document_uuid = uuid.UUID(str(document_id))
    except (ValueError, TypeError, AttributeError):
        raise ValueError("Invalid document UUID.")

    if not embedded_images:
        return {
            "document_id": str(document_uuid),
            "total_images": 0,
            "status": "no_images_to_store"
        }

    with user_session(user_uuid) as session:

        try:

            # Verify document exists and belongs to the authenticated user
            document = (
                session.query(Document)
                .filter(
                    Document.id == document_uuid,
                    Document.user_id == user_uuid
                )
                .first()
            )

            if not document:
                raise ValueError("Document not found or access denied.")

            inserted_or_updated = 0

            for image in embedded_images:

                embedding = image["embedding"]

                if len(embedding) != 384:
                    raise ValueError(
                        "Image embedding dimension must be 384."
                    )

                image_data = {
                    "id": uuid.uuid4(),
                    "image_id": str(uuid.uuid4()),
                    "document_id": document_uuid,
                    "document_name": image["document_name"],
                    "page_number": image["page_number"],
                    "image_filename": image["filename"],
                    "image_path": image.get("image_path"),
                    "image_index": image.get("image_index"),
                    "width": image.get("width"),
                    "height": image.get("height"),
                    "format": image.get("format"),
                    "size_bytes": image.get("size_bytes"),
                    "description": image["description"],
                    "embedding": embedding
                }

                statement = insert(
                    DocumentImage
                ).values(**image_data)

                statement = statement.on_conflict_do_update(
                    constraint="uq_document_image",
                    set_={
                        "document_name": statement.excluded.document_name,
                        "page_number": statement.excluded.page_number,
                        "image_path": statement.excluded.image_path,
                        "image_index": statement.excluded.image_index,
                        "width": statement.excluded.width,
                        "height": statement.excluded.height,
                        "format": statement.excluded.format,
                        "size_bytes": statement.excluded.size_bytes,
                        "description": statement.excluded.description,
                        "embedding": statement.excluded.embedding
                    }
                )

                session.execute(statement)

                inserted_or_updated += 1

            session.commit()

            return {
                "document_id": document_id,
                "total_images": inserted_or_updated,
                "status": "stored_successfully"
            }

        except Exception:

            session.rollback()

            raise