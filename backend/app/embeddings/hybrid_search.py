from typing import List, Dict, Optional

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
        document_id: Optional[str] = None
    ) -> List[Dict]:

        """
        Combine dense and sparse retrieval using
        Reciprocal Rank Fusion.

        Supports optional document-specific retrieval.
        """

        # Step 1: Validate inputs
        if not query or not query.strip():
            raise ValueError("Search query cannot be empty.")

        if top_k <= 0:
            raise ValueError("top_k must be positive.")

        if rrf_k <= 0:
            raise ValueError("rrf_k must be positive.")

        # Retrieve more candidates before fusion
        candidate_k = max(top_k * 5, 20)

        # Step 2: Dense retrieval
        dense_results = self.dense_search.search(
            query=query,
            top_k=candidate_k,
            document_id=document_id
        )

        # Step 3: Sparse retrieval
        sparse_results = self.sparse_search.search(
            query=query,
            top_k=candidate_k,
            document_id=document_id
        )

        # Step 4: Store combined rankings
        fused_results = {}

        # Step 5: Add dense ranking contributions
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

        # Step 6: Add sparse ranking contributions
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

        # Step 7: Sort by combined RRF score
        ranked_results = sorted(
            fused_results.values(),
            key=lambda item: item["rrf_score"],
            reverse=True
        )

        # Step 8: Return final top-K results
        return ranked_results[:top_k]