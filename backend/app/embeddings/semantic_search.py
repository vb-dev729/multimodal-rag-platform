from typing import List, Dict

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
        top_k: int = 3
    ) -> List[Dict]:

        """
        Retrieve relevant document chunks directly
        from PostgreSQL using pgvector.
        """

        # Step 1: Validate query
        if not query or not query.strip():
            raise ValueError("Search query cannot be empty.")

        if top_k <= 0:
            raise ValueError("top_k must be positive.")

        # Step 2: Generate query embedding
        query_embedding = (
            self.embedding_model.generate_embedding(query)
        )

        # Step 3: Connect to PostgreSQL
        with Session(engine) as session:

            # Step 4: Calculate cosine distance in PostgreSQL
            distance = DocumentChunk.embedding.cosine_distance(
                query_embedding
            )

            # Step 5: Retrieve chunks and their distances
            rows = (
                session.query(
                    DocumentChunk,
                    distance.label("cosine_distance")
                )
                .order_by(distance)
                .limit(top_k)
                .all()
            )

            # Step 6: Prepare results
            results = []

            for chunk, cosine_distance in rows:

                result = {
                    "chunk_id": chunk.chunk_id,
                    "document_name": chunk.document.filename,
                    "page_number": chunk.page_number,
                    "chunk_index": chunk.chunk_index,
                    "text": chunk.text,
                    "character_count": chunk.character_count,

                    "similarity_score": float(
                        1 - cosine_distance
                    )
                }

                results.append(result)

            return results