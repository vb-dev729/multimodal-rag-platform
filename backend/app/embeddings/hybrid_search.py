from typing import List, Dict

from backend.app.embeddings.semantic_search import SemanticSearch
from backend.app.embeddings.sparse_search import SparseSearch


class HybridSearch:

    def __init__(self):

        self.dense_search = SemanticSearch()
        self.sparse_search = SparseSearch()

    def search(
        self,
        query: str,
        top_k: int = 3,
        rrf_k: int = 60,
        document_id: str = None
    ) -> List[Dict]:

        if not query or not query.strip():
            raise ValueError("Search query cannot be empty.")

        if top_k <= 0:
            raise ValueError("top_k must be positive.")

        if rrf_k <= 0:
            raise ValueError("rrf_k must be positive.")

        candidate_k = max(top_k * 5, 20)

        # 1. Dense retrieval
        dense_results = self.dense_search.search(
            query=query,
            top_k=candidate_k,
            document_id=document_id
        )

        # 2. Sparse retrieval
        sparse_results = self.sparse_search.search(
            query=query,
            top_k=candidate_k,
            document_id=document_id
        )

        # 3. Reciprocal Rank Fusion
        fused_results = {}

        for rank, result in enumerate(dense_results, start=1):

            chunk_id = result["chunk_id"]

            if chunk_id not in fused_results:

                fused_results[chunk_id] = {
                    **result,
                    "rrf_score": 0.0,
                    "dense_rank": None,
                    "sparse_rank": None
                }

            fused_results[chunk_id]["rrf_score"] += (
                1 / (rrf_k + rank)
            )

            fused_results[chunk_id]["dense_rank"] = rank

        for rank, result in enumerate(sparse_results, start=1):

            chunk_id = result["chunk_id"]

            if chunk_id not in fused_results:

                fused_results[chunk_id] = {
                    **result,
                    "rrf_score": 0.0,
                    "dense_rank": None,
                    "sparse_rank": None
                }

            fused_results[chunk_id]["rrf_score"] += (
                1 / (rrf_k + rank)
            )

            fused_results[chunk_id]["sparse_rank"] = rank

        # 4. Sort by RRF score
        ranked_results = sorted(
            fused_results.values(),
            key=lambda item: item["rrf_score"],
            reverse=True
        )

        return ranked_results[:top_k]