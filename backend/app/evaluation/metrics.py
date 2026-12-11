def precision_at_k(retrieved, relevant, k):

    if k <= 0:
        raise ValueError("k must be positive")

    top_k = retrieved[:k]

    relevant_count = sum(
        1 for chunk in top_k
        if chunk in relevant
    )

    return relevant_count / k

def recall_at_k(retrieved, relevant, k):

    if k <= 0:
        raise ValueError("k must be positive")

    if not relevant:
        return 0.0

    top_k = retrieved[:k]

    relevant_count = sum(
        1 for chunk in top_k
        if chunk in relevant
    )

    return relevant_count / len(relevant)

def reciprocal_rank(retrieved, relevant):

    for rank, chunk in enumerate(retrieved, start=1):

        if chunk in relevant:
            return 1 / rank

    return 0.0

import math


def ndcg_at_k(retrieved, relevant, k):

    if k <= 0:
        raise ValueError("k must be positive")

    if not relevant:
        return 0.0

    top_k = retrieved[:k]

    dcg = 0.0

    for rank, chunk in enumerate(top_k, start=1):

        relevance = 1 if chunk in relevant else 0

        dcg += relevance / math.log2(rank + 1)

    ideal_relevant_count = min(len(relevant), k)

    idcg = sum(
        1 / math.log2(rank + 1)
        for rank in range(1, ideal_relevant_count + 1)
    )

    return dcg / idcg if idcg > 0 else 0.0

