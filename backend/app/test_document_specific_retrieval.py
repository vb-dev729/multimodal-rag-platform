from backend.app.embeddings.semantic_search import SemanticSearch
from backend.app.embeddings.sparse_search import SparseSearch
from backend.app.embeddings.hybrid_search import HybridSearch


# Use the actual document UUID from your Supabase documents table
DOCUMENT_ID = "56d769d5-b604-4c47-807c-71c2beea698b"

QUERY = "Explain the common bus system"


def verify_document_filter(results, expected_document_id):

    for result in results:

        assert result["document_id"] == expected_document_id, (
            f"Unexpected document retrieved: "
            f"{result['document_id']}"
        )


def main():

    print("\n========== DOCUMENT-SPECIFIC RETRIEVAL ==========\n")

    # 1. Dense Search
    print("1. Testing Dense Search")

    dense = SemanticSearch()

    dense_results = dense.search(
        query=QUERY,
        top_k=5,
        document_id=DOCUMENT_ID
    )

    verify_document_filter(dense_results, DOCUMENT_ID)

    print("Dense results:", len(dense_results))

    for result in dense_results:
        print(
            result["document_name"],
            "| Page:",
            result["page_number"]
        )

    # 2. Sparse Search
    print("\n2. Testing Sparse Search")

    sparse = SparseSearch()

    sparse_results = sparse.search(
        query=QUERY,
        top_k=5,
        document_id=DOCUMENT_ID
    )

    verify_document_filter(sparse_results, DOCUMENT_ID)

    print("Sparse results:", len(sparse_results))

    for result in sparse_results:
        print(
            result["document_name"],
            "| Page:",
            result["page_number"]
        )

    # 3. Hybrid Search
    print("\n3. Testing Hybrid Search")

    hybrid = HybridSearch()

    hybrid_results = hybrid.search(
        query=QUERY,
        top_k=5,
        document_id=DOCUMENT_ID
    )

    verify_document_filter(hybrid_results, DOCUMENT_ID)

    print("Hybrid results:", len(hybrid_results))

    for result in hybrid_results:
        print(
            result["document_name"],
            "| Page:",
            result["page_number"],
            "| RRF:",
            round(result["rrf_score"], 5)
        )

    print("\nALL DOCUMENT-SPECIFIC RETRIEVAL TESTS PASSED!")


if __name__ == "__main__":
    main()