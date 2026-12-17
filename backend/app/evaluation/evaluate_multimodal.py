import json
import urllib.request
import urllib.error

from pathlib import Path
from datetime import datetime, timezone

from backend.app.evaluation.multimodal_metrics import (
    calculate_retrieval_metrics,
    calculate_combined_metrics
)


# ==================================================
# CONFIGURATION
# ==================================================

BASE_URL = "http://127.0.0.1:8000"

DATASET_PATH = Path(
    "backend/app/evaluation/multimodal_dataset.json"
)

OUTPUT_PATH = Path(
    "backend/app/evaluation/multimodal_evaluation_results.json"
)

K = 5
CANDIDATE_K = 20


# ==================================================
# API REQUEST
# ==================================================

def call_api(endpoint, payload):

    url = BASE_URL + endpoint

    data = json.dumps(payload).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json"
        },
        method="POST"
    )

    try:

        with urllib.request.urlopen(
            request,
            timeout=180
        ) as response:

            return json.loads(
                response.read().decode("utf-8")
            )

    except urllib.error.HTTPError as error:

        error_body = error.read().decode(
            "utf-8",
            errors="replace"
        )

        raise RuntimeError(
            f"API Error {error.code} at {endpoint}: "
            f"{error_body}"
        )

    except urllib.error.URLError as error:

        raise RuntimeError(
            f"Cannot connect to backend: {error}"
        )


# ==================================================
# LOAD DATASET
# ==================================================

def load_dataset():

    with open(
        DATASET_PATH,
        "r",
        encoding="utf-8"
    ) as file:

        dataset = json.load(file)

    if not isinstance(dataset, list):

        raise ValueError(
            "Expected a JSON list in multimodal_dataset.json"
        )

    return dataset


# ==================================================
# EXTRACT RESULT IDS
# ==================================================

def extract_ids(results, id_field):

    return [
        result[id_field]
        for result in results
        if result.get(id_field) is not None
    ]


# ==================================================
# TEXT RETRIEVAL
# ==================================================

def evaluate_text_method(
    query,
    document_id,
    endpoint,
    method_name
):

    payload = {
        "query": query,
        "top_k": K,
        "document_id": document_id
    }

    if endpoint == "/search/reranked":

        payload["candidate_k"] = CANDIDATE_K

    response = call_api(
        endpoint,
        payload
    )

    results = response.get("results", [])

    retrieved_ids = extract_ids(
        results,
        "chunk_id"
    )

    return {
        "method": method_name,
        "retrieved_ids": retrieved_ids,
        "retrieved_count": len(retrieved_ids)
    }


# ==================================================
# IMAGE RETRIEVAL
# ==================================================

def evaluate_image_method(
    query,
    document_id
):

    payload = {
        "query": query,
        "top_k": K,
        "document_id": document_id
    }

    response = call_api(
        "/search/images",
        payload
    )

    results = response.get("results", [])

    retrieved_ids = extract_ids(
        results,
        "image_id"
    )

    return {
        "method": "Image Semantic Search",
        "retrieved_ids": retrieved_ids,
        "retrieved_count": len(retrieved_ids)
    }


# ==================================================
# AGGREGATE STANDARD METRICS
# ==================================================

def aggregate_metrics(results):

    metric_names = [
        "precision@5",
        "recall@5",
        "mrr",
        "ndcg@5"
    ]

    summary = {}

    for metric in metric_names:

        values = [
            result[metric]
            for result in results
            if result.get(metric) is not None
        ]

        if values:

            summary[metric] = round(
                sum(values) / len(values), 4
            )

            summary[metric + "_evaluated_queries"] = (
                len(values)
            )

    return summary


# ==================================================
# AGGREGATE COMBINED METRICS
# ==================================================

def aggregate_combined_metrics(results):

    metric_names = [
        "combined_precision",
        "combined_recall",
        "text_recall",
        "image_recall"
    ]

    summary = {}

    for metric in metric_names:

        values = [
            result[metric]
            for result in results
            if result.get(metric) is not None
        ]

        if values:

            summary[metric] = round(
                sum(values) / len(values), 4
            )

            summary[metric + "_evaluated_queries"] = (
                len(values)
            )

    # Aggregate raw counts separately.

    count_names = [
        "retrieved_text",
        "retrieved_images",
        "relevant_text_retrieved",
        "relevant_images_retrieved",
        "total_relevant_retrieved",
        "total_relevant_items"
    ]

    counts = {}

    for count_name in count_names:

        counts[count_name] = sum(
            result["counts"][count_name]
            for result in results
        )

    summary["aggregate_counts"] = counts

    return summary


# ==================================================
# BUILD RETRIEVAL DIAGNOSTICS
# ==================================================

def build_retrieval_diagnostics(
    query_id,
    query,
    retrieved_text_ids,
    relevant_text_ids,
    retrieved_image_ids,
    relevant_image_ids
):

    # Text diagnostics

    relevant_text_set = set(relevant_text_ids)

    retrieved_text_set = set(retrieved_text_ids)

    text_true_positives = (
        retrieved_text_set & relevant_text_set
    )

    text_false_positives = (
        retrieved_text_set - relevant_text_set
    )

    # Image diagnostics

    relevant_image_set = set(relevant_image_ids)

    retrieved_image_set = set(retrieved_image_ids)

    image_true_positives = (
        retrieved_image_set & relevant_image_set
    )

    image_false_positives = (
        retrieved_image_set - relevant_image_set
    )

    return {

        "query_id": query_id,

        "query": query,

        "text": {

            "retrieved_ids": retrieved_text_ids,

            "relevant_ids": relevant_text_ids,

            "true_positives": sorted(
                text_true_positives
            ),

            "false_positives": sorted(
                text_false_positives
            ),

            "true_positive_count": len(
                text_true_positives
            ),

            "false_positive_count": len(
                text_false_positives
            )
        },

        "images": {

            "retrieved_ids": retrieved_image_ids,

            "relevant_ids": relevant_image_ids,

            "true_positives": sorted(
                image_true_positives
            ),

            "false_positives": sorted(
                image_false_positives
            ),

            "true_positive_count": len(
                image_true_positives
            ),

            "false_positive_count": len(
                image_false_positives
            )
        }
    }


# ==================================================
# MAIN EVALUATION
# ==================================================

def run_evaluation():

    dataset = load_dataset()

    print("\n" + "=" * 65)
    print("MULTIMODAL RETRIEVAL EVALUATION")
    print("=" * 65)

    print(f"Total queries: {len(dataset)}")
    print(f"Evaluation K: {K}")

    text_methods = {

        "Semantic Search": "/search/semantic",

        "Hybrid Search": "/search/hybrid",

        "Hybrid + Cross-Encoder": "/search/reranked"
    }

    text_results = {
        method: []
        for method in text_methods
    }

    image_results = []

    combined_results = []

    retrieval_diagnostics = []

    # --------------------------------------------------
    # PROCESS EVERY QUERY
    # --------------------------------------------------

    for index, item in enumerate(dataset, start=1):

        query_id = item["query_id"]

        query = item["query"]

        document_id = item["document_id"]

        relevant_text_ids = item.get(
            "relevant_chunk_ids", []
        )

        relevant_image_ids = item.get(
            "relevant_image_ids", []
        )

        print(
            f"\n[{index}/{len(dataset)}] "
            f"Evaluating {query_id}"
        )

        print(f"Query: {query}")

        # ==============================================
        # 1. TEXT RETRIEVAL
        # ==============================================

        text_retrieval = {}

        for method, endpoint in text_methods.items():

            print(f"  Running {method}...")

            result = evaluate_text_method(
                query=query,
                document_id=document_id,
                endpoint=endpoint,
                method_name=method
            )

            text_retrieval[method] = (
                result["retrieved_ids"]
            )

            print(
                f"    Retrieved: {result['retrieved_count']}"
            )

            # Modality-specific metrics

            if relevant_text_ids:

                metrics = calculate_retrieval_metrics(
                    result["retrieved_ids"],
                    relevant_text_ids,
                    K
                )

                text_results[method].append({

                    "query_id": query_id,

                    **metrics
                })

        # ==============================================
        # 2. IMAGE RETRIEVAL
        # ==============================================

        print("  Running Image Semantic Search...")

        image_result = evaluate_image_method(
            query=query,
            document_id=document_id
        )

        retrieved_image_ids = (
            image_result["retrieved_ids"]
        )

        print(
            f"    Retrieved images: "
            f"{image_result['retrieved_count']}"
        )

        # Image-specific metrics

        if relevant_image_ids:

            image_metrics = calculate_retrieval_metrics(
                retrieved_image_ids,
                relevant_image_ids,
                K
            )

            image_results.append({

                "query_id": query_id,

                **image_metrics
            })

        # ==============================================
        # 3. COMBINED RETRIEVAL
        # ==============================================

        # Use reranked text results and image results.

        reranked_text_ids = text_retrieval[
            "Hybrid + Cross-Encoder"
        ]

        combined_metrics = calculate_combined_metrics(
            retrieved_text_ids=reranked_text_ids,
            retrieved_image_ids=retrieved_image_ids,
            relevant_text_ids=relevant_text_ids,
            relevant_image_ids=relevant_image_ids,
            k=K
        )

        combined_results.append({

            "query_id": query_id,

            **combined_metrics
        })

        print(
            f"  Combined precision: "
            f"{combined_metrics['combined_precision']}"
        )

        print(
            f"  Combined recall: "
            f"{combined_metrics['combined_recall']}"
        )

        # ==============================================
        # 4. FALSE-POSITIVE DIAGNOSTICS
        # ==============================================

        diagnostic = build_retrieval_diagnostics(
            query_id=query_id,
            query=query,
            retrieved_text_ids=reranked_text_ids,
            relevant_text_ids=relevant_text_ids,
            retrieved_image_ids=retrieved_image_ids,
            relevant_image_ids=relevant_image_ids
        )

        retrieval_diagnostics.append(diagnostic)

        print(
            f"  Text false positives: "
            f"{diagnostic['text']['false_positive_count']}"
        )

        print(
            f"  Image false positives: "
            f"{diagnostic['images']['false_positive_count']}"
        )

    # ==================================================
    # FINAL SUMMARIES
    # ==================================================

    text_summary = {}

    for method, results in text_results.items():

        text_summary[method] = aggregate_metrics(
            results
        )

    image_summary = aggregate_metrics(
        image_results
    )

    combined_summary = aggregate_combined_metrics(
        combined_results
    )

    # ==================================================
    # FINAL REPORT
    # ==================================================

    report = {

        "evaluation_name": (
            "Multimodal Retrieval Evaluation"
        ),

        "evaluation_timestamp": datetime.now(
            timezone.utc
        ).isoformat(),

        "dataset": str(DATASET_PATH),

        "total_queries": len(dataset),

        "k": K,

        "candidate_k": CANDIDATE_K,

        "text_retrieval": {

            "summary": text_summary,

            "per_query_results": text_results
        },

        "image_retrieval": {

            "summary": image_summary,

            "per_query_results": image_results
        },

        "combined_retrieval": {

            "summary": combined_summary,

            "per_query_results": combined_results,

            "methodology": (
                "For every query, both text and image retrieval "
                "are executed. Combined precision and recall "
                "use the union of top-K reranked text results "
                "and top-K image results. Each modality is "
                "compared against its own ground-truth IDs. "
                "No unified MRR or nDCG is reported because "
                "the two retrieval systems do not share a "
                "common ranking."
            )
        },

        "retrieval_diagnostics": retrieval_diagnostics
    }

    # ==================================================
    # SAVE JSON REPORT
    # ==================================================

    with open(
        OUTPUT_PATH,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False
        )

    # ==================================================
    # DISPLAY RESULTS
    # ==================================================

    print("\n" + "=" * 65)
    print("FINAL EVALUATION SUMMARY")
    print("=" * 65)

    print("\nTEXT RETRIEVAL")

    for method, metrics in text_summary.items():

        print(f"\n{method}")

        for metric, value in metrics.items():

            print(f"  {metric}: {value}")

    print("\nIMAGE RETRIEVAL")

    for metric, value in image_summary.items():

        print(f"  {metric}: {value}")

    print("\nCOMBINED RETRIEVAL")

    for metric, value in combined_summary.items():

        print(f"  {metric}: {value}")

    # ==================================================
    # DIAGNOSTIC SUMMARY
    # ==================================================

    total_text_false_positives = sum(
        len(item["text"]["false_positives"])
        for item in retrieval_diagnostics
    )

    total_image_false_positives = sum(
        len(item["images"]["false_positives"])
        for item in retrieval_diagnostics
    )

    print("\nRETRIEVAL DIAGNOSTICS")

    print(
        f"Total text false positives: "
        f"{total_text_false_positives}"
    )

    print(
        f"Total image false positives: "
        f"{total_image_false_positives}"
    )

    print("\n" + "=" * 65)

    print("Evaluation completed successfully.")

    print(f"Report saved to: {OUTPUT_PATH}")


# ==================================================
# ENTRY POINT
# ==================================================

if __name__ == "__main__":

    run_evaluation()