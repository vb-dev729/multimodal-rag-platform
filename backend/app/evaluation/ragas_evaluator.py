import os
import json
import asyncio
import requests

from pathlib import Path
from dotenv import load_dotenv

from google import genai
from openai import OpenAI

from ragas.llms import llm_factory
from ragas.embeddings import GoogleEmbeddings

from ragas.metrics.collections import (
    Faithfulness,
    AnswerRelevancy,
    ContextPrecision,
    ContextRecall
)


# ==================================================
# CONFIGURATION
# ==================================================

BASE_URL = "http://127.0.0.1:8000"

CANDIDATE_K = 20
TOP_K = 3

MAX_RETRIES = 2
RETRY_DELAY = 5

BASE_DIR = Path(__file__).resolve().parents[3]

DATASET_PATH = Path(__file__).with_name("dataset.json")
OUTPUT_PATH = Path(__file__).with_name("ragas_results.json")
CHECKPOINT_PATH = Path(__file__).with_name("ragas_checkpoint.json")

load_dotenv(BASE_DIR / "backend" / ".env")


# ==================================================
# API CONFIGURATION
# ==================================================

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL")

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL")


if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY is missing.")

if not GEMINI_MODEL:
    raise ValueError("GEMINI_MODEL is missing.")

if not GROQ_API_KEY:
    raise ValueError("GROQ_API_KEY is missing.")

if not GROQ_MODEL:
    raise ValueError("GROQ_MODEL is missing.")


# ==================================================
# INITIALIZE PROVIDERS
# ==================================================

# Gemini client

gemini_client = genai.Client(
    api_key=GEMINI_API_KEY
)


# Groq client

groq_client = OpenAI(
    api_key=GROQ_API_KEY,
    base_url="https://api.groq.com/openai/v1"
)


# Ragas-compatible Groq LLM

groq_llm = llm_factory(
    GROQ_MODEL,
    provider="groq",
    client=groq_client
)


# Ragas-compatible Gemini LLM

gemini_llm = llm_factory(
    GEMINI_MODEL,
    provider="google",
    client=gemini_client
)


# Gemini embeddings

evaluator_embeddings = GoogleEmbeddings(
    client=gemini_client,
    model="gemini-embedding-001"
)


# ==================================================
# INITIALIZE METRICS FOR BOTH PROVIDERS
# ==================================================

def create_metrics(llm):

    return {
        "faithfulness": Faithfulness(
            llm=llm
        ),

        "answer_relevancy": AnswerRelevancy(
            llm=llm,
            embeddings=evaluator_embeddings
        ),

        "context_precision": ContextPrecision(
            llm=llm
        ),

        "context_recall": ContextRecall(
            llm=llm
        )
    }


GROQ_METRICS = create_metrics(groq_llm)

GEMINI_METRICS = create_metrics(gemini_llm)

METRIC_NAMES = [
    "faithfulness",
    "answer_relevancy",
    "context_precision",
    "context_recall"
]


# ==================================================
# LOAD DATASET
# ==================================================

def load_dataset():

    with open(DATASET_PATH, "r", encoding="utf-8") as file:
        dataset = json.load(file)

    if not isinstance(dataset, list) or not dataset:
        raise ValueError("Dataset must be a non-empty list.")

    required_fields = [
        "query_id",
        "query",
        "reference_answer"
    ]

    for index, item in enumerate(dataset):

        for field in required_fields:

            if field not in item:
                raise ValueError(
                    f"Missing field '{field}' in dataset item {index}."
                )

    return dataset


# ==================================================
# CHECKPOINT MANAGEMENT
# ==================================================

def load_checkpoint():

    if not CHECKPOINT_PATH.exists():
        return {}

    try:

        with open(
            CHECKPOINT_PATH,
            "r",
            encoding="utf-8"
        ) as file:

            checkpoint = json.load(file)

        if (
            checkpoint.get("groq_model") != GROQ_MODEL
            or checkpoint.get("gemini_model") != GEMINI_MODEL
        ):

            print(
                "\nCheckpoint model configuration has changed."
            )

            print("Starting a fresh evaluation.")

            return {}

        results = checkpoint.get("query_results", [])

        if not isinstance(results, list):
            return {}

        return {
            item["query_id"]: item
            for item in results
            if isinstance(item, dict) and "query_id" in item
        }

    except (json.JSONDecodeError, OSError, AttributeError):

        print("\nCould not read checkpoint. Starting fresh.")

        return {}


def save_checkpoint(all_results):

    checkpoint = {

        "groq_model": GROQ_MODEL,

        "gemini_model": GEMINI_MODEL,

        "query_results": list(all_results.values())
    }

    temporary_path = CHECKPOINT_PATH.with_suffix(".tmp")

    with open(
        temporary_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            checkpoint,
            file,
            indent=4,
            ensure_ascii=False
        )

    os.replace(
        temporary_path,
        CHECKPOINT_PATH
    )


# ==================================================
# BACKEND REQUEST
# ==================================================

def post_request(endpoint, payload):

    url = f"{BASE_URL}{endpoint}"

    try:

        response = requests.post(
            url,
            json=payload,
            timeout=120
        )

        if not response.ok:

            print("\nAPI ERROR")
            print("Endpoint:", endpoint)
            print("Status:", response.status_code)
            print("Response:", response.text)

            response.raise_for_status()

        result = response.json()

        if not isinstance(result, dict):

            raise RuntimeError(
                f"Expected JSON object from {endpoint}."
            )

        return result

    except requests.RequestException as error:

        raise RuntimeError(
            f"Backend request failed for {endpoint}: {error}"
        ) from error


# ==================================================
# RETRIEVE CONTEXT
# ==================================================

def get_retrieved_context(query):

    result = post_request(
        "/search/reranked",
        {
            "query": query,
            "candidate_k": CANDIDATE_K,
            "top_k": TOP_K
        }
    )

    return result.get("results", [])


# ==================================================
# GENERATE ANSWER USING GEMINI
# ==================================================

def generate_answer(query):

    result = post_request(
        "/ask",
        {
            "query": query,
            "candidate_k": CANDIDATE_K,
            "top_k": TOP_K
        }
    )

    if "answer" not in result:

        raise RuntimeError(
            "The /ask endpoint did not return an answer."
        )

    return result


# ==================================================
# METRIC INPUTS
# ==================================================

def build_metric_inputs(query, answer, contexts, reference):

    return {

        "faithfulness": {
            "user_input": query,
            "response": answer,
            "retrieved_contexts": contexts
        },

        "answer_relevancy": {
            "user_input": query,
            "response": answer
        },

        "context_precision": {
            "user_input": query,
            "retrieved_contexts": contexts,
            "reference": reference
        },

        "context_recall": {
            "user_input": query,
            "retrieved_contexts": contexts,
            "reference": reference
        }
    }


# ==================================================
# ERROR CLASSIFICATION
# ==================================================

def get_status_code(error):

    status_code = getattr(
        error,
        "status_code",
        None
    )

    if status_code is not None:
        return status_code

    response = getattr(
        error,
        "response",
        None
    )

    if response is not None:
        return getattr(response, "status_code", None)

    return None


def is_retryable_error(error):

    status_code = get_status_code(error)

    error_name = type(error).__name__.lower()

    error_message = str(error).lower()

    retryable_status_codes = {
        408,
        429,
        500,
        502,
        503,
        504
    }

    if status_code in retryable_status_codes:
        return True

    retryable_names = (
        "ratelimit",
        "timeout",
        "serviceunavailable",
        "internalserver",
        "connection"
    )

    if any(
        name in error_name
        for name in retryable_names
    ):
        return True

    retryable_messages = (
        "rate limit",
        "rate_limit",
        "tokens per minute",
        "temporarily unavailable",
        "service unavailable",
        "timed out",
        "timeout",
        "failed to generate json",
        "failed to generate structured output"
    )

    return any(
        message in error_message
        for message in retryable_messages
    )


# ==================================================
# EVALUATE USING ONE PROVIDER
# ==================================================

async def evaluate_with_provider(
    metric,
    metric_input,
    metric_name,
    provider_name
):

    for attempt in range(1, MAX_RETRIES + 1):

        try:

            result = await metric.ascore(
                **metric_input
            )

            score = float(result.value)

            print(
                f"{metric_name}: {score:.4f} "
                f"(provider: {provider_name})"
            )

            return {
                "score": score,
                "provider": provider_name,
                "status": "success"
            }

        except Exception as error:

            retryable = is_retryable_error(error)

            if not retryable or attempt == MAX_RETRIES:

                print(
                    f"{provider_name} failed for "
                    f"{metric_name}: {error}"
                )

                return None

            wait_time = RETRY_DELAY * (2 ** (attempt - 1))

            print(
                f"{provider_name}: {metric_name} failed. "
                f"Retrying in {wait_time} seconds "
                f"(attempt {attempt}/{MAX_RETRIES})."
            )

            await asyncio.sleep(wait_time)

    return None


# ==================================================
# GROQ -> GEMINI FALLBACK
# ==================================================

async def evaluate_metric_with_fallback(
    metric_name,
    metric_input
):

    print(
        f"\nEvaluating {metric_name} using Groq..."
    )

    # First attempt: Groq

    groq_result = await evaluate_with_provider(
        GROQ_METRICS[metric_name],
        metric_input,
        metric_name,
        "groq"
    )

    if groq_result is not None:
        return groq_result

    # Second attempt: Gemini fallback

    print(
        f"\nSwitching {metric_name} to Gemini fallback..."
    )

    gemini_result = await evaluate_with_provider(
        GEMINI_METRICS[metric_name],
        metric_input,
        metric_name,
        "gemini"
    )

    if gemini_result is not None:
        return gemini_result

    # Both providers failed

    print(
        f"\nBoth Groq and Gemini failed for {metric_name}."
    )

    return {
        "score": None,
        "provider": None,
        "status": "failed"
    }


# ==================================================
# EVALUATE ONE QUESTION
# ==================================================

async def evaluate_one(item, existing_result, all_results):

    query_id = item["query_id"]

    query = item["query"]

    reference = item["reference_answer"]

    print("\n" + "=" * 65)
    print(f"Evaluating {query_id}: {query}")
    print("=" * 65)

    # Reuse previous answer and contexts if available

    if (
        existing_result
        and existing_result.get("answer") is not None
        and isinstance(existing_result.get("retrieved_contexts"), list)
    ):

        print("\nReusing saved answer and contexts.")

        answer = existing_result["answer"]

        contexts = existing_result["retrieved_contexts"]

    else:

        # Retrieve documents

        retrieved_documents = get_retrieved_context(query)

        # Generate answer

        answer_result = generate_answer(query)

        answer = answer_result["answer"]

        # Identify contexts actually used by /ask

        source_ids = {
            source["chunk_id"]
            for source in answer_result.get("sources", [])
            if source.get("chunk_id")
        }

        contexts = [
            document["text"]
            for document in retrieved_documents
            if document.get("chunk_id") in source_ids
            and document.get("text")
        ]

    print(f"\nAnswer: {answer}")

    print(f"Number of contexts: {len(contexts)}")

    if not contexts:

        print(
            "WARNING: No contexts matched the sources returned by /ask."
        )

    # Prepare metric inputs

    metric_inputs = build_metric_inputs(
        query,
        answer,
        contexts,
        reference
    )

    # Reuse previously completed metrics

    previous_metrics = (
        existing_result.get("metrics", {})
        if existing_result
        else {}
    )

    metric_results = {}

    for metric_name in METRIC_NAMES:

        previous = previous_metrics.get(metric_name)

        # Skip successful metrics

        if (
            isinstance(previous, dict)
            and previous.get("status") == "success"
            and previous.get("score") is not None
        ):

            metric_results[metric_name] = previous

            print(
                f"\n{metric_name}: "
                f"{previous['score']:.4f} "
                f"(already completed using {previous['provider']})"
            )

            continue

        # Evaluate missing or failed metric

        result = await evaluate_metric_with_fallback(
            metric_name,
            metric_inputs[metric_name]
        )

        metric_results[metric_name] = result

        # Save immediately after each metric

        current_result = {

            "query_id": query_id,

            "query": query,

            "answer": answer,

            "reference_answer": reference,

            "retrieved_contexts": contexts,

            "metrics": metric_results.copy()
        }

        all_results[query_id] = current_result

        save_checkpoint(all_results)

    final_result = {

        "query_id": query_id,

        "query": query,

        "answer": answer,

        "reference_answer": reference,

        "retrieved_contexts": contexts,

        "metrics": metric_results
    }

    all_results[query_id] = final_result

    save_checkpoint(all_results)

    print(f"\nCheckpoint saved for {query_id}.")

    return final_result


# ==================================================
# CALCULATE SUMMARY
# ==================================================

def calculate_summary(all_results):

    average_metrics = {}

    metric_statistics = {}

    for metric_name in METRIC_NAMES:

        scores = []

        provider_counts = {
            "groq": 0,
            "gemini": 0
        }

        for result in all_results:

            metric = result.get(
                "metrics", {}
            ).get(metric_name, {})

            if (
                metric.get("status") == "success"
                and metric.get("score") is not None
            ):

                scores.append(metric["score"])

                provider = metric.get("provider")

                if provider in provider_counts:
                    provider_counts[provider] += 1

        successful = len(scores)

        failed = len(all_results) - successful

        average_metrics[metric_name] = (

            sum(scores) / successful
            if successful else None
        )

        metric_statistics[metric_name] = {

            "successful": successful,

            "failed": failed,

            "total": len(all_results),

            "provider_counts": provider_counts
        }

    return average_metrics, metric_statistics


# ==================================================
# MAIN
# ==================================================

async def main():

    print("\nRAGAS EVALUATION HARNESS")

    print("=" * 65)

    print("Primary evaluator: Groq")

    print("Fallback evaluator: Gemini")

    print(f"Groq model: {GROQ_MODEL}")

    print(f"Gemini model: {GEMINI_MODEL}")

    dataset = load_dataset()

    print(f"\nTotal questions: {len(dataset)}")

    # Check backend connection

    try:

        health = requests.get(
            f"{BASE_URL}/health",
            timeout=10
        )

        health.raise_for_status()

        print("\nBackend connection successful.")

    except requests.RequestException as error:

        raise RuntimeError(
            f"Cannot connect to backend: {error}"
        ) from error

    # Load previous checkpoint

    all_results = load_checkpoint()

    print(
        f"\nPreviously checkpointed questions: "
        f"{len(all_results)}"
    )

    # Evaluate questions

    for item in dataset:

        query_id = item["query_id"]

        existing_result = all_results.get(query_id)

        if existing_result:

            print(
                f"\nResuming {query_id}: "
                "previously saved results found."
            )

        result = await evaluate_one(
            item,
            existing_result,
            all_results
        )

        all_results[query_id] = result

    # Keep results in dataset order

    ordered_results = [

        all_results[item["query_id"]]

        for item in dataset

        if item["query_id"] in all_results
    ]

    # Calculate final scores

    average_metrics, metric_statistics = calculate_summary(
        ordered_results
    )

    # Display results

    print("\n")

    print("=" * 75)

    print("FINAL RAGAS EVALUATION RESULTS")

    print("=" * 75)

    for metric_name in METRIC_NAMES:

        score = average_metrics[metric_name]

        stats = metric_statistics[metric_name]

        if score is not None:

            print(
                f"{metric_name:<25}: {score:.4f}"
            )

        else:

            print(
                f"{metric_name:<25}: N/A"
            )

        print(
            f"{'':25} Successful: {stats['successful']} | "
            f"Failed: {stats['failed']}"
        )

        print(
            f"{'':25} Groq: {stats['provider_counts']['groq']} | "
            f"Gemini: {stats['provider_counts']['gemini']}"
        )

    # Save final results

    output = {

        "total_queries": len(dataset),

        "answer_generation_model": GEMINI_MODEL,

        "primary_evaluation_model": GROQ_MODEL,

        "fallback_evaluation_model": GEMINI_MODEL,

        "average_metrics": average_metrics,

        "metric_statistics": metric_statistics,

        "query_results": ordered_results
    }

    with open(
        OUTPUT_PATH,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            output,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\nEvaluation completed.")

    print(f"Results saved to: {OUTPUT_PATH}")

    print(f"Checkpoint saved to: {CHECKPOINT_PATH}")


# ==================================================
# ENTRY POINT
# ==================================================

if __name__ == "__main__":

    asyncio.run(main())