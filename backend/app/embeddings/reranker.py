from typing import List, Dict
from sentence_transformers import CrossEncoder


class Reranker:

    def __init__(self):

        self.model = CrossEncoder(
            "cross-encoder/ms-marco-MiniLM-L-6-v2"
        )

    def rerank(
        self,
        query: str,
        documents: List[Dict],
        top_k: int = 3
    ) -> List[Dict]:

        if not query or not query.strip():
            raise ValueError("Search query cannot be empty.")

        if top_k <= 0:
            raise ValueError("top_k must be positive.")

        if not documents:
            return []

        # Create query-document pairs
        pairs = [
            (query, document["text"])
            for document in documents
        ]

        # Generate relevance scores
        scores = self.model.predict(
            pairs,
            batch_size=16,
            show_progress_bar=False
        )

        # Attach scores to documents
        reranked_results = []

        for document, score in zip(documents, scores):

            result = {
                **document,
                "rerank_score": float(score)
            }

            reranked_results.append(result)

        # Sort by reranking score
        reranked_results.sort(
            key=lambda item: item["rerank_score"],
            reverse=True
        )

        # Assign final ranks
        for rank, result in enumerate(
            reranked_results,
            start=1
        ):
            result["rerank_rank"] = rank

        return reranked_results[:top_k]