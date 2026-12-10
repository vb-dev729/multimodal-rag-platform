from backend.app.embeddings.sparse_search import SparseSearch


sparse_search = SparseSearch()

query = "Which component performs mathematical calculations?"

results = sparse_search.search(
    query=query,
    top_k=3
)

print("\nQuery:", query)

print("\nBM25 Results:\n")

for index, result in enumerate(results, start=1):

    print(f"Rank: {index}")

    print("Document:", result["document_name"])

    print("Page:", result["page_number"])

    print("BM25 Score:", result["bm25_score"])

    print("Text:", result["text"])

    print("-" * 60)