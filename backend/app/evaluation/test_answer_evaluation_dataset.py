import json
from pathlib import Path


DATASET_PATH = Path(__file__).with_name(
    "answer_evaluation_dataset.json"
)


def validate_dataset():

    with open(
        DATASET_PATH,
        "r",
        encoding="utf-8"
    ) as file:

        dataset = json.load(file)

    assert isinstance(dataset, list), (
        "Dataset must be a JSON list."
    )

    assert len(dataset) > 0, (
        "Dataset cannot be empty."
    )

    required_fields = [
        "query_id",
        "query",
        "document_id",
        "question_type",
        "reference_answer",
        "required_points",
        "expected_modalities",
        "answerable"
    ]

    query_ids = set()

    for index, item in enumerate(dataset):

        for field in required_fields:

            assert field in item, (
                f"Missing field '{field}' "
                f"in question {index + 1}"
            )

        assert item["query_id"] not in query_ids, (
            f"Duplicate query ID: {item['query_id']}"
        )

        query_ids.add(item["query_id"])

        assert isinstance(item["required_points"], list)

        assert len(item["required_points"]) > 0

        assert isinstance(item["expected_modalities"], list)

        assert item["answerable"] in [True, False]

    print("\nANSWER EVALUATION DATASET VALIDATION")
    print("=" * 50)

    print("Total questions:", len(dataset))

    print(
        "Unique question IDs:",
        len(query_ids)
    )

    print("\nQuestion distribution:")

    question_types = {}

    for item in dataset:

        question_type = item["question_type"]

        question_types[question_type] = (
            question_types.get(question_type, 0) + 1
        )

    for question_type, count in question_types.items():

        print(f"{question_type}: {count}")

    print("\nDataset validation successful!")


if __name__ == "__main__":

    validate_dataset()