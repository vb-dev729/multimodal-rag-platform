from backend.app.evaluation.metrics import (
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
    ndcg_at_k
)


def calculate_retrieval_metrics(
    retrieved_ids,
    relevant_ids,
    k=5
):
    """
    Calculate Precision@K, Recall@K, MRR and nDCG@K.
    """

    if not relevant_ids:
        return None

    return {
        f"precision@{k}": round(
            precision_at_k(retrieved_ids, relevant_ids, k), 4
        ),

        f"recall@{k}": round(
            recall_at_k(retrieved_ids, relevant_ids, k), 4
        ),

        "mrr": round(
            reciprocal_rank(retrieved_ids, relevant_ids), 4
        ),

        f"ndcg@{k}": round(
            ndcg_at_k(retrieved_ids, relevant_ids, k), 4
        )
    }


def calculate_combined_metrics(
    retrieved_text_ids,
    retrieved_image_ids,
    relevant_text_ids,
    relevant_image_ids,
    k=5
):
    """
    Calculate combined text-image retrieval metrics.

    Both modalities are evaluated together.

    Precision denominator:
        Number of retrieved text + image results.

    Recall denominator:
        Total relevant text + image ground-truth items.
    """

    retrieved_text = retrieved_text_ids[:k]
    retrieved_images = retrieved_image_ids[:k]

    relevant_text = set(relevant_text_ids)
    relevant_images = set(relevant_image_ids)

    retrieved_text_set = set(retrieved_text)
    retrieved_image_set = set(retrieved_images)

    relevant_text_found = (
        retrieved_text_set & relevant_text
    )

    relevant_images_found = (
        retrieved_image_set & relevant_images
    )

    text_hits = len(relevant_text_found)
    image_hits = len(relevant_images_found)

    total_hits = text_hits + image_hits

    total_retrieved = (
        len(retrieved_text) + len(retrieved_images)
    )

    total_relevant = (
        len(relevant_text) + len(relevant_images)
    )

    combined_precision = (
        total_hits / total_retrieved
        if total_retrieved > 0
        else 0.0
    )

    combined_recall = (
        total_hits / total_relevant
        if total_relevant > 0
        else 0.0
    )

    return {
        "combined_precision": round(
            combined_precision, 4
        ),

        "combined_recall": round(
            combined_recall, 4
        ),

        "text_recall": (
            round(text_hits / len(relevant_text), 4)
            if relevant_text else None
        ),

        "image_recall": (
            round(image_hits / len(relevant_images), 4)
            if relevant_images else None
        ),

        "counts": {
            "retrieved_text": len(retrieved_text),
            "retrieved_images": len(retrieved_images),
            "relevant_text_retrieved": text_hits,
            "relevant_images_retrieved": image_hits,
            "total_relevant_retrieved": total_hits,
            "total_relevant_items": total_relevant
        }
    }