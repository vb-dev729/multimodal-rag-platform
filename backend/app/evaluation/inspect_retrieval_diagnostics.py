import json

from pathlib import Path
from sqlalchemy.orm import Session

from backend.app.database import engine
from backend.app.models import DocumentChunk, DocumentImage


REPORT_PATH = Path(
    "backend/app/evaluation/multimodal_evaluation_results.json"
)


def inspect_diagnostics():

    with open(REPORT_PATH, "r", encoding="utf-8") as file:
        report = json.load(file)

    diagnostics = report["retrieval_diagnostics"]

    with Session(engine) as session:

        for item in diagnostics:

            query_id = item["query_id"]
            query = item["query"]

            text_data = item["text"]
            image_data = item["images"]

            print("\n" + "=" * 90)
            print(f"QUERY: {query_id}")
            print(f"QUESTION: {query}")
            print("=" * 90)

            # ======================================
            # TEXT RESULTS
            # ======================================

            print("\nTEXT RETRIEVAL RESULTS")

            for chunk_id in text_data["retrieved_ids"]:

                chunk = (
                    session.query(DocumentChunk)
                    .filter(
                        DocumentChunk.chunk_id == chunk_id
                    )
                    .first()
                )

                if not chunk:
                    print(f"\nChunk not found: {chunk_id}")
                    continue

                is_relevant = (
                    chunk_id in text_data["relevant_ids"]
                )

                status = (
                    "GROUND-TRUTH MATCH"
                    if is_relevant
                    else "NOT ANNOTATED"
                )

                print("\n" + "-" * 70)
                print(f"Chunk ID: {chunk_id}")
                print(f"Page: {chunk.page_number}")
                print(f"Status: {status}")
                print(f"Content:\n{chunk.text}")

            # ======================================
            # IMAGE RESULTS
            # ======================================

            print("\nIMAGE RETRIEVAL RESULTS")

            for image_id in image_data["retrieved_ids"]:

                image = (
                    session.query(DocumentImage)
                    .filter(
                        DocumentImage.image_id == image_id
                    )
                    .first()
                )

                if not image:
                    print(f"\nImage not found: {image_id}")
                    continue

                is_relevant = (
                    image_id in image_data["relevant_ids"]
                )

                status = (
                    "GROUND-TRUTH MATCH"
                    if is_relevant
                    else "NOT ANNOTATED"
                )

                print("\n" + "-" * 70)
                print(f"Image ID: {image_id}")
                print(f"Page: {image.page_number}")
                print(f"Filename: {image.image_filename}")
                print(f"Status: {status}")
                print(f"Description:\n{image.description}")

            print("\n")


if __name__ == "__main__":
    inspect_diagnostics()