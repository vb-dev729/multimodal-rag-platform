import json
import time
import requests

from pathlib import Path
from statistics import mean

from backend.app.evaluation.semantic_answer_evaluator import (
    SemanticAnswerEvaluator
)


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

DATASET_PATH = BASE_DIR / "answer_evaluation_dataset.json"

OUTPUT_PATH = BASE_DIR / "answer_evaluation_results.json"

ASK_API_URL = "http://127.0.0.1:8000/ask"

TOP_K = 5
CANDIDATE_K = 20
IMAGE_TOP_K = 3


# --------------------------------------------------
# INITIALIZE SEMANTIC EVALUATOR
# --------------------------------------------------

semantic_evaluator = SemanticAnswerEvaluator()


# --------------------------------------------------
# LOAD DATASET
# --------------------------------------------------

def load_dataset():

    with open(DATASET_PATH, "r", encoding="utf-8") as file:
        dataset = json.load(file)

    if not isinstance(dataset, list):
        raise ValueError("Dataset must be a JSON list.")

    if not dataset:
        raise ValueError("Dataset cannot be empty.")

    return dataset


# --------------------------------------------------
# REQUIRED POINT COVERAGE
# --------------------------------------------------

def calculate_required_point_coverage(
    query,
    answer,
    required_points
):

    return semantic_evaluator.evaluate(
        query=query,
        answer=answer,
        required_points=required_points
    )


# --------------------------------------------------
# CITATION METRICS
# --------------------------------------------------

def calculate_citation_metrics(grounding):

    total_claims = grounding.get("total_claims", 0)

    supported = grounding.get("supported_claims", 0)

    partially_supported = grounding.get(
        "partially_supported_claims", 0
    )

    unsupported = grounding.get("unsupported_claims", 0)

    if total_claims == 0:

        return {
            "citation_coverage": 0.0,
            "citation_support_accuracy": 0.0,
            "supported_claims": supported,
            "partially_supported_claims": partially_supported,
            "unsupported_claims": unsupported,
            "total_claims": total_claims
        }

    citation_coverage = (
        supported + partially_supported
    ) / total_claims

    citation_support_accuracy = (
        supported / total_claims
    )

    return {
        "citation_coverage": round(citation_coverage, 4),
        "citation_support_accuracy": round(
            citation_support_accuracy, 4
        ),
        "supported_claims": supported,
        "partially_supported_claims": partially_supported,
        "unsupported_claims": unsupported,
        "total_claims": total_claims
    }


# --------------------------------------------------
# EVALUATE ONE QUESTION
# --------------------------------------------------

def evaluate_question(question):

    payload = {

        "query": question["query"],

        "top_k": TOP_K,

        "candidate_k": CANDIDATE_K,

        "image_top_k": IMAGE_TOP_K,

        "document_id": question["document_id"]

    }

    print("\n" + "-" * 60)

    print(f"Evaluating: {question['query_id']}")

    print(f"Question: {question['query']}")

    # --------------------------------------------------
    # STEP 1: CALL RAG API
    # --------------------------------------------------

    start_time = time.perf_counter()

    response = requests.post(
        ASK_API_URL,
        json=payload,
        timeout=300
    )

    latency = time.perf_counter() - start_time

    response.raise_for_status()

    result = response.json()

    answer = result.get("answer", "")

    if not answer:
        raise ValueError("RAG API returned an empty answer.")

    # --------------------------------------------------
    # STEP 2: EXTRACT EVALUATION DATA
    # --------------------------------------------------

    grounding = result.get(
        "citation_grounding", {}
    )

    citation_validation = result.get(
        "citation_validation", {}
    )

    text_sources = result.get(
        "text_sources", []
    )

    image_sources = result.get(
        "image_sources", []
    )

    # --------------------------------------------------
    # STEP 3: SEMANTIC REQUIRED-POINT EVALUATION
    # --------------------------------------------------

    required_point_results = calculate_required_point_coverage(
        query=question["query"],
        answer=answer,
        required_points=question.get(
            "required_points", []
        )
    )

    # --------------------------------------------------
    # STEP 4: CITATION EVALUATION
    # --------------------------------------------------

    citation_results = calculate_citation_metrics(
        grounding
    )

    # --------------------------------------------------
    # STEP 5: PREPARE FINAL RESULT
    # --------------------------------------------------

    evaluation = {

        "query_id": question["query_id"],

        "query": question["query"],

        "question_type": question["question_type"],

        "answerable": question["answerable"],

        "answer": answer,

        "reference_answer": question["reference_answer"],

        "expected_modalities": question["expected_modalities"],

        "retrieval": {

            "text_source_count": len(text_sources),

            "image_source_count": len(image_sources),

            "total_sources": result.get(
                "total_sources", 0
            ),

            "text_sources": text_sources,

            "image_sources": image_sources

        },

        "required_point_evaluation": required_point_results,

        "semantic_evaluation_provider": (
            required_point_results.get("provider")
        ),

        "citation_validation": citation_validation,

        "citation_grounding": {

            "overall_status": grounding.get(
                "overall_status"
            ),

            **citation_results,

            "claim_verifications": grounding.get(
                "claim_verifications", []
            )

        },

        "llm_provider": result.get(
            "llm_provider"
        ),

        "latency_seconds": round(
            latency, 3
        ),

        "http_status": response.status_code

    }

    # --------------------------------------------------
    # STEP 6: PRINT QUESTION METRICS
    # --------------------------------------------------

    print(
        "Semantic Required-Point Coverage: "
        f"{required_point_results['coverage']:.2f}"
    )

    print(
        "Citation Coverage: "
        f"{citation_results['citation_coverage']:.2f}"
    )

    print(
        "Citation Support Accuracy: "
        f"{citation_results['citation_support_accuracy']:.2f}"
    )

    print(
        "RAG LLM Provider: "
        f"{result.get('llm_provider')}"
    )

    print(
        "Semantic Evaluator Provider: "
        f"{required_point_results.get('provider')}"
    )

    print(
        "Latency: "
        f"{latency:.2f} seconds"
    )

    return evaluation


# --------------------------------------------------
# AGGREGATE METRICS
# --------------------------------------------------

def calculate_aggregate_metrics(
    dataset,
    results
):

    successful_results = [
        item for item in results
        if "error" not in item
    ]

    failed_questions = (
        len(dataset) - len(successful_results)
    )

    if not successful_results:

        return {
            "total_questions": len(dataset),
            "successful_questions": 0,
            "failed_questions": failed_questions
        }

    avg_required_coverage = mean([

        item["required_point_evaluation"]["coverage"]

        for item in successful_results

    ])

    avg_citation_coverage = mean([

        item["citation_grounding"]["citation_coverage"]

        for item in successful_results

    ])

    avg_citation_accuracy = mean([

        item["citation_grounding"]["citation_support_accuracy"]

        for item in successful_results

    ])

    avg_latency = mean([

        item["latency_seconds"]

        for item in successful_results

    ])

    return {

        "total_questions": len(dataset),

        "successful_questions": len(successful_results),

        "failed_questions": failed_questions,

        "average_required_point_coverage": round(
            avg_required_coverage, 4
        ),

        "average_citation_coverage": round(
            avg_citation_coverage, 4
        ),

        "average_citation_support_accuracy": round(
            avg_citation_accuracy, 4
        ),

        "average_latency_seconds": round(
            avg_latency, 3
        )

    }


# --------------------------------------------------
# MAIN EVALUATION
# --------------------------------------------------

def main():

    dataset = load_dataset()

    results = []

    print("\n" + "=" * 65)

    print("END-TO-END SEMANTIC ANSWER EVALUATION")

    print("=" * 65)

    print(f"Total Questions: {len(dataset)}")

    # --------------------------------------------------
    # EVALUATE ALL QUESTIONS
    # --------------------------------------------------

    for question in dataset:

        try:

            evaluation = evaluate_question(question)

            results.append(evaluation)

        except Exception as error:

            print(
                f"\nEvaluation failed for "
                f"{question['query_id']}: {error}"
            )

            results.append({

                "query_id": question["query_id"],

                "error": str(error),

                "status": "failed"

            })

    # --------------------------------------------------
    # AGGREGATE METRICS
    # --------------------------------------------------

    aggregate_metrics = calculate_aggregate_metrics(
        dataset,
        results
    )

    # --------------------------------------------------
    # SAVE RESULTS
    # --------------------------------------------------

    final_output = {

        "evaluation_summary": aggregate_metrics,

        "individual_results": results

    }

    with open(
        OUTPUT_PATH,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            final_output,
            file,
            indent=4,
            ensure_ascii=False
        )

    # --------------------------------------------------
    # DISPLAY SUMMARY
    # --------------------------------------------------

    print("\n" + "=" * 65)

    print("EVALUATION COMPLETED")

    print("=" * 65)

    print(
        json.dumps(
            aggregate_metrics,
            indent=4
        )
    )

    print(
        f"\nResults saved to: {OUTPUT_PATH}"
    )


if __name__ == "__main__":

    main()
