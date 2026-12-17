from typing import List, Dict, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from backend.app.database import engine
from backend.app.models import DocumentChunk
from backend.app.embeddings.embedding_model import EmbeddingModel


class SemanticSearch:

    def __init__(self):
        self.embedding_model = EmbeddingModel()

    def search(
        self,
        query: str,
        top_k: int = 3,
        document_id: Optional[str] = None
    ) -> List[Dict]:

        """
        Retrieve relevant document chunks using pgvector.

        If document_id is provided, search only that document.
        Otherwise, search across all documents.
        """

        if not query or not query.strip():
            raise ValueError("Search query cannot be empty.")

        if top_k <= 0:
            raise ValueError("top_k must be positive.")

        document_uuid = None

        if document_id is not None:
            try:
                document_uuid = UUID(str(document_id))
            except ValueError:
                raise ValueError("Invalid document_id.")

        query_embedding = (
            self.embedding_model.generate_embedding(query)
        )

        with Session(engine) as session:

            distance = DocumentChunk.embedding.cosine_distance(
                query_embedding
            )

            db_query = session.query(
                DocumentChunk,
                distance.label("cosine_distance")
            )

            # Apply document-specific filtering
            if document_uuid is not None:
                db_query = db_query.filter(
                    DocumentChunk.document_id == document_uuid
                )

            rows = (
                db_query
                .order_by(distance)
                .limit(top_k)
                .all()
            )

            results = []

            for chunk, cosine_distance in rows:

                results.append({
                    "chunk_id": chunk.chunk_id,
                    "document_id": str(chunk.document_id),
                    "document_name": chunk.document.filename,
                    "page_number": chunk.page_number,
                    "chunk_index": chunk.chunk_index,
                    "text": chunk.text,
                    "character_count": chunk.character_count,
                    "similarity_score": float(
                        1 - cosine_distance
                    )
                })

            return results