import re
from typing import List, Dict

from rank_bm25 import BM25Okapi
from sqlalchemy.orm import Session

from backend.app.database import engine
from backend.app.models import DocumentChunk


class SparseSearch:

    def __init__(self):
        pass

    # -----------------------------------------
    # TEXT TOKENIZATION
    # -----------------------------------------

    def tokenize(self, text: str) -> List[str]:

        """
        Convert text into lowercase tokens.
        """

        return re.findall(
            r"\b[a-z0-9]+\b",
            text.lower()
        )

    # -----------------------------------------
    # BM25 SEARCH
    # -----------------------------------------

    def search(
        self,
        query: str,
        top_k: int = 3
    ) -> List[Dict]:

        """
        Retrieve relevant chunks using BM25.
        """

        if not query or not query.strip():
            raise ValueError("Search query cannot be empty.")

        if top_k <= 0:
            raise ValueError("top_k must be positive.")

        # Step 1: Tokenize query
        query_tokens = self.tokenize(query)

        if not query_tokens:
            return []

        # Step 2: Retrieve stored chunks from PostgreSQL
        with Session(engine) as session:

            rows = (
                session.query(DocumentChunk)
                .all()
            )

            if not rows:
                return []

            # Step 3: Extract document texts
            documents = [
                chunk.text
                for chunk in rows
            ]

            # Step 4: Tokenize documents
            tokenized_documents = [
                self.tokenize(document)
                for document in documents
            ]

            # Step 5: Build BM25 model
            bm25 = BM25Okapi(tokenized_documents)

            # Step 6: Calculate BM25 scores
            scores = bm25.get_scores(query_tokens)

            # Step 7: Rank documents
            ranked_indices = scores.argsort()[::-1]

            results = []

            for index in ranked_indices:

                score = float(scores[index])

                # Ignore chunks with no matching terms
                if score <= 0:
                    continue

                chunk = rows[index]

                results.append({
                    "chunk_id": chunk.chunk_id,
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