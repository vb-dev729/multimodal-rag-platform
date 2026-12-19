from typing import List, Dict
from sentence_transformers import CrossEncoder
import os
import threading


class Reranker:

    def __init__(self):

        # Model will be loaded only when reranking is requested.
        self._model = None

        # Prevent multiple simultaneous model initializations.
        self._model_lock = threading.Lock()

    def _get_model(self):

        if self._model is None:

            with self._model_lock:

                if self._model is None:

                    device = os.getenv("RERANKER_DEVICE")

                    if device:
                        self._model = CrossEncoder(
                            "cross-encoder/ms-marco-MiniLM-L-6-v2",
                            device=device
                        )
                    else:
                        self._model = CrossEncoder(
                            "cross-encoder/ms-marco-MiniLM-L-6-v2"
                        )

        return self._model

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

        # Load model only when required and generate scores.
        model = self._get_model()

        scores = model.predict(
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