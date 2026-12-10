from backend.app.embeddings.hybrid_search import HybridSearch


hybrid_search = HybridSearch()

query = "Which component performs mathematical calculations?"

results = hybrid_search.search(
    query=query,
    top_k=3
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