import re
from typing import List, Dict
from uuid import UUID

from rank_bm25 import BM25Okapi
from sqlalchemy.orm import Session

from backend.app.database import engine
from backend.app.models import DocumentChunk


class SparseSearch:

    def __init__(self):
        pass

    def tokenize(self, text: str) -> List[str]:

        return re.findall(
            r"\b[a-z0-9]+\b",
            text.lower()
        )

    def search(
        self,
        query: str,
        top_k: int = 3,
        document_id: str = None
    ) -> List[Dict]:

        if not query or not query.strip():
            raise ValueError("Search query cannot be empty.")

        if top_k <= 0:
            raise ValueError("top_k must be positive.")

        query_tokens = self.tokenize(query)

        if not query_tokens:
            return []

        with Session(engine) as session:

            query_builder = session.query(DocumentChunk)

            # Optional document-specific filtering
            if document_id is not None:
                query_builder = query_builder.filter(
                    DocumentChunk.document_id == UUID(str(document_id))
                )

            rows = query_builder.all()

            if not rows:
                return []

            documents = [
                chunk.text
                for chunk in rows
            ]

            tokenized_documents = [
                self.tokenize(document)
                for document in documents
            ]

            bm25 = BM25Okapi(tokenized_documents)

            scores = bm25.get_scores(query_tokens)

            ranked_indices = scores.argsort()[::-1]

            results = []

            for index in ranked_indices:

                score = float(scores[index])

                if score <= 0:
                    continue

                chunk = rows[index]

                results.append({
                    "chunk_id": chunk.chunk_id,
                    "document_id": str(chunk.document_id),
                    "document_name": chunk.document.filename,
                    "page_number": chunk.page_number,
                    "chunk_index": chunk.chunk_index,
                    "text": chunk.text,
                    "character_count": chunk.character_count,
                    "bm25_score": score
                })

                if len(results) == top_k:
                    break

            return results