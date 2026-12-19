import os
from uuid import UUID

from backend.app.embeddings.hybrid_search import HybridSearch


def get_test_user_id() -> str:
    test_user_id = os.getenv("TEST_USER_ID")
    if not test_user_id or not test_user_id.strip():
        raise ValueError("TEST_USER_ID environment variable is required.")
    return str(UUID(test_user_id.strip()))


def main():
    user_id = get_test_user_id()

    hybrid_search = HybridSearch()

    query = "Which component performs mathematical calculations?"

    results = hybrid_search.search(
        query=query,
        top_k=3,
        user_id=user_id
    )

    print("\nQuery:", query)

    print("\nHYBRID SEARCH RESULTS\n")

    for rank, result in enumerate(results, start=1):

        print(f"Rank: {rank}")

        print("Document:", result["document_name"])

        print("Page:", result["page_number"])

        print("Dense Rank:", result["dense_rank"])

        print("Sparse Rank:", result["sparse_rank"])

        print("RRF Score:", result["rrf_score"])

        print("Text:", result["text"])

        print("-" * 70)

    print("\n========== RETRIEVAL LATENCY REPORT ==========")

    timings = hybrid_search.last_timings_ms

    print("\nDENSE RETRIEVAL")

    for key, value in timings["dense_breakdown"].items():
        print(f"{key}: {value:.3f} ms")

    print(f"Total Dense Retrieval: {timings['dense_retrieval_ms']:.3f} ms")

    print("\nSPARSE RETRIEVAL")

    for key, value in timings["sparse_breakdown"].items():
        print(f"{key}: {value:.3f} ms")

    print(f"Total Sparse Retrieval: {timings['sparse_retrieval_ms']:.3f} ms")

    print("\nHYBRID RETRIEVAL")

    print(f"RRF Merging: {timings['rrf_merging_ms']:.3f} ms")
    print(f"Sorting: {timings['sorting_ms']:.3f} ms")
    print(f"Total Hybrid Retrieval: {timings['total_ms']:.3f} ms")

    print("\n==============================================")


if __name__ == "__main__":
    main()
