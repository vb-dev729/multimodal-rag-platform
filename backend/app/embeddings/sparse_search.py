import re
import time
from typing import List, Dict
from uuid import UUID

from rank_bm25 import BM25Okapi

from backend.app.database import user_session
from backend.app.models import Document, DocumentChunk


class SparseSearch:

    def __init__(self):
        self.last_timings_ms = {}

    def tokenize(self, text: str) -> List[str]:

        return re.findall(
            r"\b[a-z0-9]+\b",
            text.lower()
        )

    def search(
        self,
        query: str,
        top_k: int = 3,
        document_id: str = None,
        user_id: str = None
    ) -> List[Dict]:

        if not query or not query.strip():
            raise ValueError("Search query cannot be empty.")

        if top_k <= 0:
            raise ValueError("top_k must be positive.")

        if not user_id:
            raise ValueError("user_id is required.")

        user_uuid = UUID(str(user_id))

        total_start = time.perf_counter()
        self.last_timings_ms = {}

        # 1. Query tokenization
        start = time.perf_counter()

        query_tokens = self.tokenize(query)

        self.last_timings_ms["query_tokenization_ms"] = (
            time.perf_counter() - start
        ) * 1000

        if not query_tokens:

            self.last_timings_ms["total_ms"] = (
                time.perf_counter() - total_start
            ) * 1000

            return []

        # 2. Fetch only the current user's chunks
        start = time.perf_counter()

        with user_session(user_uuid) as session:

            query_builder = (
                session.query(DocumentChunk)
                .join(
                    Document,
                    DocumentChunk.document_id == Document.id
                )
                .filter(Document.user_id == user_uuid)
            )

            if document_id is not None:

                query_builder = query_builder.filter(
                    DocumentChunk.document_id == UUID(str(document_id))
                )

            rows = query_builder.all()

            self.last_timings_ms["chunk_fetch_ms"] = (
                time.perf_counter() - start
            ) * 1000

            if not rows:

                self.last_timings_ms["total_ms"] = (
                    time.perf_counter() - total_start
                ) * 1000

                return []

            # 3. Tokenize document chunks
            start = time.perf_counter()

            documents = [
                chunk.text
                for chunk in rows
            ]

            tokenized_documents = [
                self.tokenize(document)
                for document in documents
            ]

            self.last_timings_ms["document_tokenization_ms"] = (
                time.perf_counter() - start
            ) * 1000

            # 4. Build BM25 index
            start = time.perf_counter()

            bm25 = BM25Okapi(tokenized_documents)

            self.last_timings_ms["bm25_index_build_ms"] = (
                time.perf_counter() - start
            ) * 1000

            # 5. Calculate BM25 scores
            start = time.perf_counter()

            scores = bm25.get_scores(query_tokens)

            self.last_timings_ms["bm25_scoring_ms"] = (
                time.perf_counter() - start
            ) * 1000

            # 6. Rank results
            start = time.perf_counter()

            ranked_indices = scores.argsort()[::-1]

            self.last_timings_ms["ranking_ms"] = (
                time.perf_counter() - start
            ) * 1000

            # 7. Format results
            start = time.perf_counter()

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

            self.last_timings_ms["result_formatting_ms"] = (
                time.perf_counter() - start
            ) * 1000

        self.last_timings_ms["total_ms"] = (
            time.perf_counter() - total_start
        ) * 1000

        return results