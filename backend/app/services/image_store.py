from pathlib import Path
from typing import Optional
import uuid

from sqlalchemy.dialects.postgresql import insert

from backend.app.database import user_session
from backend.app.models import Document, DocumentImage
from backend.app.services.storage_service import (
    SupabaseStorageService,
    guess_image_mime_type,
    is_legacy_local_path,
)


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


def get_owned_image_data(
    image_id: uuid.UUID,
    user_id,
    access_token: Optional[str] = None
):
    """
    Retrieve an image's bytes and MIME type only if its associated document
    belongs to the authenticated user.

    Supports Supabase Storage object keys (primary) as well as legacy local
    paths under backend/storage/extracted_images.
    Returns (bytes, media_type) or None if not found / unauthorized.
    """
    if not user_id:
        raise ValueError("User ID is required.")

    user_uuid = uuid.UUID(str(user_id))
    image_id_str = str(uuid.UUID(str(image_id)))

    with user_session(user_uuid) as session:
        row = (
            session.query(
                DocumentImage.image_path,
                DocumentImage.format,
                DocumentImage.image_filename,
            )
            .join(
                Document,
                DocumentImage.document_id == Document.id
            )
            .filter(
                DocumentImage.image_id == image_id_str,
                DocumentImage.document_id.isnot(None),
                Document.user_id == user_uuid
            )
            .first()
        )

    if not row or not row[0]:
        return None

    raw_path, image_format, image_filename = row[0], row[1], row[2]
    media_type = guess_image_mime_type(
        image_filename or raw_path,
        image_format
    )

    # Legacy local filesystem fallback for pre-migration records
    if is_legacy_local_path(raw_path):
        project_root = Path(__file__).resolve().parents[3]
        storage_root = (
            project_root
            / "backend"
            / "storage"
            / "extracted_images"
        ).resolve()

        resolved_path = Path(raw_path)
        if not resolved_path.is_absolute():
            resolved_path = project_root / resolved_path
        resolved_path = resolved_path.resolve()

        if not resolved_path.is_relative_to(storage_root):
            return None

        if not resolved_path.is_file():
            return None

        return resolved_path.read_bytes(), media_type

    # Supabase Storage retrieval
    if not access_token:
        return None

    try:
        storage_service = SupabaseStorageService()
        image_bytes = storage_service.download_bytes(
            access_token=access_token,
            object_path=raw_path,
        )
        if not image_bytes:
            return None
        return image_bytes, media_type
    except Exception:
        return None