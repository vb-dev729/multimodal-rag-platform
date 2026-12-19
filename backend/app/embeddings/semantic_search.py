import time
from typing import List, Dict, Optional
from uuid import UUID

from backend.app.database import user_session
from backend.app.models import Document, DocumentChunk
from backend.app.embeddings.embedding_model import get_embedding_model


class SemanticSearch:

    def __init__(self):
        self.embedding_model = get_embedding_model()
        self.last_timings_ms = {}

    def search(
        self,
        query: str,
        top_k: int = 3,
        document_id: Optional[str] = None,
        user_id=None
    ) -> List[Dict]:

        if not query or not query.strip():
            raise ValueError("Search query cannot be empty.")

        if top_k <= 0:
            raise ValueError("top_k must be positive.")

        if user_id is None:
            raise ValueError("user_id is required.")

        try:
            user_uuid = UUID(str(user_id))
        except (ValueError, TypeError):
            raise ValueError("Invalid user_id.")

        document_uuid = None

        if document_id is not None:
            try:
                document_uuid = UUID(str(document_id))
            except (ValueError, TypeError):
                raise ValueError("Invalid document_id.")

        total_start = time.perf_counter()

        self.last_timings_ms = {}

        # 1. Query embedding generation

        start = time.perf_counter()

        query_embedding = (
            self.embedding_model.generate_embedding(query)
        )

        self.last_timings_ms["embedding_generation_ms"] = (
            time.perf_counter() - start
        ) * 1000

        # 2. Vector database query

        start = time.perf_counter()

        with user_session(user_uuid) as session:

            distance = DocumentChunk.embedding.cosine_distance(
                query_embedding
            )

            db_query = (
                session.query(
                    DocumentChunk,
                    distance.label("cosine_distance")
                )
                .join(
                    Document,
                    DocumentChunk.document_id == Document.id
                )
                .filter(
                    Document.user_id == user_uuid
                )
            )

            # Optional document-specific filtering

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

            self.last_timings_ms["vector_db_query_ms"] = (
                time.perf_counter() - start
            ) * 1000

            # 3. Format retrieved results

            start = time.perf_counter()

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

            self.last_timings_ms["result_formatting_ms"] = (
                time.perf_counter() - start
            ) * 1000

        # 4. Total execution time

        self.last_timings_ms["total_ms"] = (
            time.perf_counter() - total_start
        ) * 1000

        return results