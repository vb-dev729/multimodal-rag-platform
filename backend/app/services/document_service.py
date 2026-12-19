import logging
from pathlib import Path
from typing import Optional
from uuid import UUID

from sqlalchemy import func, select, delete

from backend.app.database import user_session
from backend.app.models import (
    Document,
    DocumentChunk,
    DocumentImage
)
from backend.app.services.storage_service import (
    SupabaseStorageService,
    is_legacy_local_path,
)

logger = logging.getLogger(__name__)


class DocumentService:

    def __init__(self):
        pass

    # ------------------------------------------
    # LIST ALL DOCUMENTS
    # ------------------------------------------

    def get_all_documents(self, user_id):

        if user_id is None:
            raise ValueError("user_id is required.")

        user_uuid = UUID(str(user_id))

        with user_session(user_uuid) as session:

            chunk_counts = (
                select(
                    DocumentChunk.document_id,
                    func.count(DocumentChunk.id).label("total_chunks")
                )
                .group_by(DocumentChunk.document_id)
                .subquery()
            )

            image_counts = (
                select(
                    DocumentImage.document_id,
                    func.count(DocumentImage.id).label("total_images")
                )
                .group_by(DocumentImage.document_id)
                .subquery()
            )

            query = (
                select(
                    Document,
                    func.coalesce(
                        chunk_counts.c.total_chunks, 0
                    ).label("total_chunks"),
                    func.coalesce(
                        image_counts.c.total_images, 0
                    ).label("total_images")
                )
                .outerjoin(
                    chunk_counts,
                    Document.id == chunk_counts.c.document_id
                )
                .outerjoin(
                    image_counts,
                    Document.id == image_counts.c.document_id
                )
                .where(
                    Document.user_id == user_uuid
                )
                .order_by(Document.created_at.desc())
            )

            results = session.execute(query).all()

            documents = []

            for document, total_chunks, total_images in results:

                documents.append({

                    "document_id": str(document.id),
                    "filename": document.filename,
                    "total_pages": document.total_pages,
                    "total_chunks": total_chunks,
                    "total_images": total_images,

                    "created_at": (
                        document.created_at.isoformat()
                        if document.created_at
                        else None
                    )
                })

            return documents

    # ------------------------------------------
    # GET DOCUMENT DETAILS
    # ------------------------------------------

    def get_document(self, document_id: UUID, user_id):

        if user_id is None:
            raise ValueError("user_id is required.")

        user_uuid = UUID(str(user_id))

        with user_session(user_uuid) as session:

            document = (
                session.query(Document)
                .filter(
                    Document.id == document_id,
                    Document.user_id == user_uuid
                )
                .first()
            )

            if not document:
                return None

            total_chunks = (
                session.query(func.count(DocumentChunk.id))
                .filter(
                    DocumentChunk.document_id == document_id
                )
                .scalar()
            )

            total_images = (
                session.query(func.count(DocumentImage.id))
                .filter(
                    DocumentImage.document_id == document_id
                )
                .scalar()
            )

            return {

                "document_id": str(document.id),
                "filename": document.filename,
                "total_pages": document.total_pages,
                "total_chunks": total_chunks,
                "total_images": total_images,

                "created_at": (
                    document.created_at.isoformat()
                    if document.created_at
                    else None
                )
            }

    # ------------------------------------------
    # DELETE DOCUMENT
    # ------------------------------------------

    def delete_document(
        self,
        document_id: UUID,
        user_id,
        access_token: Optional[str] = None
    ):

        if user_id is None:
            raise ValueError("user_id is required.")

        user_uuid = UUID(str(user_id))

        with user_session(user_uuid) as session:

            try:

                # Retrieve only a document owned by this user.

                document = (
                    session.query(Document)
                    .filter(
                        Document.id == document_id,
                        Document.user_id == user_uuid
                    )
                    .first()
                )

                if not document:
                    return None

                # Preserve image paths before deleting DB records.

                image_paths = (
                    session.query(DocumentImage.image_path)
                    .filter(
                        DocumentImage.document_id == document_id
                    )
                    .all()
                )

                filename = document.filename

                # Delete image records.

                session.execute(
                    delete(DocumentImage).where(
                        DocumentImage.document_id == document_id
                    )
                )

                # Delete text chunks.

                session.execute(
                    delete(DocumentChunk).where(
                        DocumentChunk.document_id == document_id
                    )
                )

                # Delete document metadata.

                session.delete(document)

                # Commit all database changes together.

                session.commit()

                # Remove Storage objects and any legacy local files after DB commit.

                storage_keys = []
                legacy_paths = []

                for row in image_paths:
                    raw_path = row[0]
                    if not raw_path:
                        continue
                    if is_legacy_local_path(raw_path):
                        legacy_paths.append(raw_path)
                    else:
                        storage_keys.append(raw_path)

                storage_delete_result = {
                    "deleted": [],
                    "failed": [],
                    "skipped": []
                }

                if storage_keys:
                    if access_token:
                        storage_service = SupabaseStorageService()
                        expected_prefix = f"{user_uuid}/{document_id}/"
                        storage_delete_result = storage_service.delete_objects(
                            access_token=access_token,
                            object_paths=storage_keys,
                            expected_prefix=expected_prefix
                        )
                    else:
                        logger.warning(
                            "Access token not provided; skipped Storage cleanup for document %s.",
                            document_id
                        )
                        storage_delete_result["failed"] = storage_keys

                deleted_files = len(storage_delete_result["deleted"])

                project_root = Path(__file__).resolve().parents[3]

                storage_root = (
                    project_root
                    / "backend"
                    / "storage"
                    / "extracted_images"
                ).resolve()

                for raw_path in legacy_paths:

                    image_path = Path(raw_path)

                    if not image_path.is_absolute():
                        image_path = project_root / image_path

                    image_path = image_path.resolve()

                    # Security: never delete outside extracted_images.

                    if not image_path.is_relative_to(storage_root):

                        logger.warning(
                            "Skipping image outside storage directory: %s",
                            image_path
                        )

                        continue

                    if image_path.is_file():

                        image_path.unlink()
                        deleted_files += 1

                return {

                    "document_id": str(document_id),
                    "filename": filename,
                    "deleted_image_files": deleted_files,
                    "storage_cleanup": storage_delete_result,
                    "status": "deleted_successfully"
                }

            except Exception:

                session.rollback()
                raise