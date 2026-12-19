from uuid import UUID

from backend.app.database import user_session
from backend.app.models import Document, DocumentChunk


def save_document(
    filename: str,
    total_pages: int,
    embedded_chunks: list,
    user_id
):
    """
    Save document metadata, chunks and embeddings
    into PostgreSQL, associated with the authenticated user.
    """

    # Validate input
    if not embedded_chunks:
        raise ValueError("No embedded chunks provided.")

    if not user_id:
        raise ValueError("User ID is required.")

    # Convert user ID into UUID
    try:
        user_uuid = UUID(str(user_id))
    except (ValueError, TypeError, AttributeError):
        raise ValueError("Invalid user UUID.")

    with user_session(user_uuid) as session:

        try:

            # ==========================================
            # Step 1: Create document record
            # ==========================================

            document = Document(
                filename=filename,
                total_pages=total_pages,
                user_id=user_uuid
            )

            session.add(document)

            # Generate document UUID
            session.flush()
            document_uuid = document.id
            document_id = str(document_uuid)

            # ==========================================
            # Step 2: Prepare chunk records
            # ==========================================

            chunk_records = []

            for chunk in embedded_chunks:

                embedding = chunk["embedding"]

                # Validate embedding dimension
                if len(embedding) != 384:
                    raise ValueError(
                        "Embedding dimension must be 384."
                    )

                chunk_record = DocumentChunk(
                    document_id=document_uuid,
                    chunk_id=chunk["chunk_id"],
                    page_number=chunk["page_number"],
                    chunk_index=chunk["chunk_index"],
                    text=chunk["text"],
                    character_count=chunk["character_count"],
                    embedding=embedding
                )

                chunk_records.append(chunk_record)

            # ==========================================
            # Step 3: Insert all chunks
            # ==========================================

            session.add_all(chunk_records)

            # ==========================================
            # Step 4: Commit transaction
            # ==========================================

            session.commit()

            return {
                "document_id": document_id,
                "filename": filename,
                "total_chunks": len(chunk_records),
                "status": "stored_successfully"
            }

        except Exception:

            session.rollback()

            raise