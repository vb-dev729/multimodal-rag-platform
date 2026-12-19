import time
from typing import List, Dict

from backend.app.embeddings.semantic_search import SemanticSearch
from backend.app.embeddings.sparse_search import SparseSearch


class HybridSearch:

    def __init__(self):

        self.dense_search = SemanticSearch()
        self.sparse_search = SparseSearch()

        self.last_timings_ms = {}

    def search(
        self,
        query: str,
        top_k: int = 3,
        rrf_k: int = 60,
        document_id: str = None,
        user_id=None
    ) -> List[Dict]:

        if not query or not query.strip():
            raise ValueError("Search query cannot be empty.")

        if top_k <= 0:
            raise ValueError("top_k must be positive.")

        if rrf_k <= 0:
            raise ValueError("rrf_k must be positive.")

        if user_id is None:
            raise ValueError("user_id is required.")

        total_start = time.perf_counter()

        self.last_timings_ms = {}

        candidate_k = max(top_k * 5, 20)

        # ==========================================
        # 1. DENSE RETRIEVAL
        # ==========================================

        start = time.perf_counter()

        dense_results = self.dense_search.search(
            query=query,
            top_k=candidate_k,
            document_id=document_id,
            user_id=user_id
        )

        dense_total = (
            time.perf_counter() - start
        ) * 1000

        self.last_timings_ms["dense_retrieval_ms"] = dense_total

        self.last_timings_ms["dense_breakdown"] = (
            self.dense_search.last_timings_ms.copy()
        )

        # ==========================================
        # 2. SPARSE RETRIEVAL
        # ==========================================

        start = time.perf_counter()

        sparse_results = self.sparse_search.search(
            query=query,
            top_k=candidate_k,
            document_id=document_id,
            user_id=user_id
        )

        sparse_total = (
            time.perf_counter() - start
        ) * 1000

        self.last_timings_ms["sparse_retrieval_ms"] = sparse_total

        self.last_timings_ms["sparse_breakdown"] = (
            self.sparse_search.last_timings_ms.copy()
        )

        # ==========================================
        # 3. RECIPROCAL RANK FUSION
        # ==========================================

        start = time.perf_counter()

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

        rrf_time = (
            time.perf_counter() - start
        ) * 1000

        self.last_timings_ms["rrf_merging_ms"] = rrf_time

        # ==========================================
        # 4. SORT BY RRF SCORE
        # ==========================================

        start = time.perf_counter()

        ranked_results = sorted(
            fused_results.values(),
            key=lambda item: item["rrf_score"],
            reverse=True
        )

        sorting_time = (
            time.perf_counter() - start
        ) * 1000

        self.last_timings_ms["sorting_ms"] = sorting_time

        # ==========================================
        # 5. TOTAL HYBRID RETRIEVAL TIME
        # ==========================================

        self.last_timings_ms["total_ms"] = (
            time.perf_counter() - total_start
        ) * 1000

        return ranked_results[:top_k]