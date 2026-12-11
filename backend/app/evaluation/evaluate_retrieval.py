import json
import requests

from pathlib import Path
from statistics import mean

from backend.app.evaluation.metrics import (
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
    ndcg_at_k
)


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

BASE_URL = "http://127.0.0.1:8000"

K = 3
CANDIDATE_K = 20

DATASET_PATH = Path(__file__).with_name("dataset.json")

OUTPUT_PATH = Path(__file__).with_name("evaluation_results.json")


# --------------------------------------------------
# LOAD GROUND-TRUTH DATASET
# --------------------------------------------------

def load_dataset():

    with open(DATASET_PATH, "r", encoding="utf-8") as file:
        dataset = json.load(file)

    if not dataset:
        raise ValueError("Evaluation dataset is empty.")

    return dataset


# --------------------------------------------------
# CALL RETRIEVAL API
# --------------------------------------------------

def retrieve_chunks(endpoint, query):

    url = f"{BASE_URL}{endpoint}"

    if endpoint == "/search/reranked":

        payload = {
            "query": query,
            "candidate_k": CANDIDATE_K,
            "top_k": K
        }

    else:

        payload = {
            "query": query,
            "top_k": K
        }

    response = requests.post(
        url,
        json=payload,
        timeout=180
    )

    response.raise_for_status()

    response_data = response.json()

    results = response_data.get("results", [])

    chunk_ids = [
        result["chunk_id"]
        for result in results
    ]

    return chunk_ids


# --------------------------------------------------
# EVALUATE ONE QUERY
# --------------------------------------------------

def evaluate_query(retrieved, relevant):

    return {
        "precision_at_k": precision_at_k(
            retrieved,
            relevant,
            K
        ),

        "recall_at_k": recall_at_k(
            retrieved,
            relevant,
            K
        ),

        "mrr": reciprocal_rank(
            retrieved,
            relevant
        ),

        "ndcg_at_k": ndcg_at_k(
            retrieved,
            relevant,
            K
        )
    }


# --------------------------------------------------
# EVALUATE ONE RETRIEVAL METHOD
# --------------------------------------------------

def evaluate_method(dataset, method_name, endpoint):

    print("\n" + "=" * 65)
    print(f"EVALUATING: {method_name}")
    print("=" * 65)

    query_results = []

    for item in dataset:

        query_id = item["query_id"]
        query = item["query"]

        relevant = set(item["relevant_chunk_ids"])

        retrieved = retrieve_chunks(
            endpoint,
            query
        )

        metrics = evaluate_query(
            retrieved,
            relevant
        )

        result = {
            "query_id": query_id,
            "query": query,
            "retrieved_chunk_ids": retrieved,
            "relevant_chunk_ids": list(relevant),
            "metrics": metrics
        }

        query_results.append(result)

        print(f"\n{query_id}: {query}")

        print(f"Retrieved chunks: {len(retrieved)}")

        print(
            f"Precision@{K}: "
            f"{metrics['precision_at_k']:.4f}"
        )

        print(
            f"Recall@{K}: "
            f"{metrics['recall_at_k']:.4f}"
        )

        print(
            f"MRR: "
            f"{metrics['mrr']:.4f}"
        )

        print(
            f"nDCG@{K}: "
            f"{metrics['ndcg_at_k']:.4f}"
        )

    # Calculate average metrics across all queries

    average_metrics = {

        "precision_at_k": mean(
            result["metrics"]["precision_at_k"]
            for result in query_results
        ),

        "recall_at_k": mean(
            result["metrics"]["recall_at_k"]
            for result in query_results
        ),

        "mrr": mean(
            result["metrics"]["mrr"]
            for result in query_results
        ),

        "ndcg_at_k": mean(
            result["metrics"]["ndcg_at_k"]
            for result in query_results
        )
    }

    print("\nAVERAGE RESULTS")
    print("-" * 40)

    for metric, value in average_metrics.items():

        print(f"{metric}: {value:.4f}")

    return {
        "method": method_name,
        "average_metrics": average_metrics,
        "query_results": query_results
    }


# --------------------------------------------------
# MAIN EVALUATION PIPELINE
# --------------------------------------------------

def main():

    print("\nRAG EVALUATION HARNESS")
    print("=" * 65)

    dataset = load_dataset()

    print(f"Total evaluation queries: {len(dataset)}")
    print(f"Evaluation K: {K}")

    # Check backend availability

    health_response = requests.get(
        f"{BASE_URL}/health",
        timeout=10
    )

    health_response.raise_for_status()

    print("\nBackend connection successful.")

    # Retrieval methods to compare

    methods = [
        (
            "Dense Retrieval",
            "/search/semantic"
        ),
        (
            "Hybrid Retrieval",
            "/search/hybrid"
        ),
        (
            "Hybrid + Cross-Encoder Reranking",
            "/search/reranked"
        )
    ]

    all_results = []

    for method_name, endpoint in methods:

        result = evaluate_method(
            dataset,
            method_name,
            endpoint
        )

        all_results.append(result)

    # --------------------------------------------------
    # FINAL COMPARISON
    # --------------------------------------------------

    print("\n\n")
    print("=" * 80)
    print("FINAL RAG RETRIEVAL COMPARISON")
    print("=" * 80)

    print(
        f"{'Method':<38}"
        f"{'P@K':>10}"
        f"{'R@K':>10}"
        f"{'MRR':>10}"
        f"{'nDCG':>10}"
    )

    print("-" * 80)

    for result in all_results:

        metrics = result["average_metrics"]

        print(
            f"{result['method']:<38}"
            f"{metrics['precision_at_k']:>10.4f}"
            f"{metrics['recall_at_k']:>10.4f}"
            f"{metrics['mrr']:>10.4f}"
            f"{metrics['ndcg_at_k']:>10.4f}"
        )

    # --------------------------------------------------
    # SAVE RESULTS
    # --------------------------------------------------

    output = {
        "total_queries": len(dataset),
        "k": K,
        "candidate_k": CANDIDATE_K,
        "results": all_results
    }

    with open(OUTPUT_PATH, "w", encoding="utf-8") as file:

        json.dump(
            output,
            file,
            indent=4
        )

    print("\nEvaluation completed successfully.")

    print(f"Results saved to: {OUTPUT_PATH}")


if __name__ == "__main__":

    main()