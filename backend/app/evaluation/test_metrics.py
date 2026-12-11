from backend.app.evaluation.metrics import (
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
    ndcg_at_k
)


retrieved = [
    "B",
    "A",
    "D",
    "C",
    "E"
]

relevant = {"A", "C", "E"}

k = 3

precision = precision_at_k(retrieved, relevant, k)

recall = recall_at_k(retrieved, relevant, k)

mrr = reciprocal_rank(retrieved, relevant)

ndcg = ndcg_at_k(retrieved, relevant, k)


print("\nRAG EVALUATION RESULTS")
print("----------------------")

print("Precision@3:", round(precision, 4))
print("Recall@3:", round(recall, 4))
print("Reciprocal Rank:", round(mrr, 4))
print("nDCG@3:", round(ndcg, 4))

