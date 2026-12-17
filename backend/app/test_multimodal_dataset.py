import json
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
DATASET_PATH = BASE_DIR / "multimodal_dataset.json"


def validate_dataset():

    print("\n========== MULTIMODAL DATASET VALIDATION ==========\n")

    # 1. Check dataset existence
    if not DATASET_PATH.exists():
        raise FileNotFoundError("multimodal_dataset.json not found!")

    # 2. Load dataset
    with open(DATASET_PATH, "r", encoding="utf-8") as file:
        dataset = json.load(file)

    print("Dataset loaded successfully.")

    # 3. Validate root structure
    if not isinstance(dataset, list) or not dataset:
        raise ValueError("Dataset must be a non-empty JSON list.")

    # 4. Required fields
    required_fields = [
        "query_id",
        "query",
        "document_id",
        "modality",
        "relevant_chunk_ids",
        "relevant_image_ids",
        "description"
    ]

    valid_modalities = {"text", "image", "multimodal"}

    query_ids = set()
    document_ids = set()

    text_count = 0
    image_count = 0
    multimodal_count = 0

    # 5. Validate individual queries
    for index, item in enumerate(dataset):

        if not isinstance(item, dict):
            raise ValueError(f"Query at index {index} must be an object.")

        for field in required_fields:
            if field not in item:
                raise ValueError(
                    f"Missing field '{field}' in query {index + 1}."
                )

        query_id = item["query_id"]

        if query_id in query_ids:
            raise ValueError(f"Duplicate query ID: {query_id}")

        query_ids.add(query_id)

        if not item["query"].strip():
            raise ValueError(f"{query_id}: Empty query.")

        if not item["description"].strip():
            raise ValueError(f"{query_id}: Empty description.")

        if not item["document_id"].strip():
            raise ValueError(f"{query_id}: Empty document ID.")

        document_ids.add(item["document_id"])

        modality = item["modality"]

        if modality not in valid_modalities:
            raise ValueError(
                f"{query_id}: Invalid modality '{modality}'."
            )

        text_ids = item["relevant_chunk_ids"]
        image_ids = item["relevant_image_ids"]

        if not isinstance(text_ids, list):
            raise ValueError(
                f"{query_id}: relevant_chunk_ids must be a list."
            )

        if not isinstance(image_ids, list):
            raise ValueError(
                f"{query_id}: relevant_image_ids must be a list."
            )

        # Validate modality against available ground truth
        if modality == "text":

            if not text_ids:
                raise ValueError(
                    f"{query_id}: Text query has no relevant chunks."
                )

            text_count += 1

        elif modality == "image":

            if not image_ids:
                raise ValueError(
                    f"{query_id}: Image query has no relevant images."
                )

            image_count += 1

        elif modality == "multimodal":

            if not text_ids or not image_ids:
                raise ValueError(
                    f"{query_id}: Multimodal query must contain "
                    "both text and image references."
                )

            multimodal_count += 1

        # Check for empty or duplicate ground-truth IDs
        if any(not str(x).strip() for x in text_ids + image_ids):
            raise ValueError(
                f"{query_id}: Empty ground-truth reference ID found."
            )

        if len(text_ids) != len(set(text_ids)):
            raise ValueError(
                f"{query_id}: Duplicate chunk IDs found."
            )

        if len(image_ids) != len(set(image_ids)):
            raise ValueError(
                f"{query_id}: Duplicate image IDs found."
            )

    # 6. Print summary
    print(f"Total queries: {len(dataset)}")
    print(f"Unique documents: {len(document_ids)}")
    print(f"Text-only queries: {text_count}")
    print(f"Image-only queries: {image_count}")
    print(f"Combined multimodal queries: {multimodal_count}")

    print("\nDataset structure validation: PASSED")

    print("\nIMPORTANT:")
    print("This validates JSON structure and ground-truth formatting.")
    print("It does NOT verify whether IDs exist in Supabase.")

    print("\n===================================================\n")


if __name__ == "__main__":
    validate_dataset()