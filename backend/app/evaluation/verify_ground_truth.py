import json
import uuid
from pathlib import Path
from collections import defaultdict

from sqlalchemy.orm import Session

from backend.app.database import engine
from backend.app.models import Document, DocumentChunk, DocumentImage


# ==========================================
# PATH CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

DATASET_PATH = BASE_DIR / "multimodal_dataset.json"


# ==========================================
# MAIN VERIFICATION FUNCTION
# ==========================================

def verify_ground_truth():

    print("\n")
    print("=" * 65)
    print("MULTIMODAL GROUND-TRUTH DATABASE VERIFICATION")
    print("=" * 65)

    # 1. Load dataset
    with open(DATASET_PATH, "r", encoding="utf-8") as file:
        dataset = json.load(file)

    print(f"\nDataset loaded: {len(dataset)} queries")

    # 2. Collect all reference IDs
    all_chunk_ids = set()
    all_image_ids = set()
    all_document_ids = set()

    for item in dataset:

        all_document_ids.add(item["document_id"])

        all_chunk_ids.update(item["relevant_chunk_ids"])

        all_image_ids.update(item["relevant_image_ids"])

    print(f"Unique document IDs: {len(all_document_ids)}")
    print(f"Unique chunk IDs: {len(all_chunk_ids)}")
    print(f"Unique image IDs: {len(all_image_ids)}")

    # 3. Query Supabase
    with Session(engine) as session:

        # Fetch documents
        documents = (
            session.query(Document)
            .filter(
                Document.id.in_(
                    [uuid.UUID(doc_id) for doc_id in all_document_ids]
                )
            )
            .all()
        )

        existing_documents = {
            str(document.id)
            for document in documents
        }

        # Fetch chunks
        chunks = (
            session.query(
                DocumentChunk.chunk_id,
                DocumentChunk.document_id
            )
            .filter(
                DocumentChunk.chunk_id.in_(all_chunk_ids)
            )
            .all()
        )

        # Fetch images
        images = (
            session.query(
                DocumentImage.image_id,
                DocumentImage.document_id
            )
            .filter(
                DocumentImage.image_id.in_(all_image_ids)
            )
            .all()
        )

    # 4. Build lookup dictionaries
    chunk_lookup = defaultdict(set)

    for chunk_id, document_id in chunks:
        chunk_lookup[chunk_id].add(str(document_id))

    image_lookup = defaultdict(set)

    for image_id, document_id in images:
        image_lookup[image_id].add(str(document_id))

    # 5. Verify each query
    missing_documents = []
    missing_chunks = []
    missing_images = []

    chunk_document_mismatches = []
    image_document_mismatches = []

    print("\n")
    print("-" * 65)
    print("QUERY-WISE VERIFICATION")
    print("-" * 65)

    for item in dataset:

        query_id = item["query_id"]
        expected_document_id = item["document_id"]

        query_chunk_ids = item["relevant_chunk_ids"]
        query_image_ids = item["relevant_image_ids"]

        query_errors = []

        # Check document
        if expected_document_id not in existing_documents:

            missing_documents.append(
                (query_id, expected_document_id)
            )

            query_errors.append("Document missing")

        # Check chunks
        for chunk_id in query_chunk_ids:

            if chunk_id not in chunk_lookup:

                missing_chunks.append(
                    (query_id, chunk_id)
                )

                query_errors.append(
                    f"Missing chunk: {chunk_id}"
                )

            elif expected_document_id not in chunk_lookup[chunk_id]:

                chunk_document_mismatches.append(
                    (query_id, chunk_id, expected_document_id)
                )

                query_errors.append(
                    f"Chunk belongs to another document: {chunk_id}"
                )

        # Check images
        for image_id in query_image_ids:

            if image_id not in image_lookup:

                missing_images.append(
                    (query_id, image_id)
                )

                query_errors.append(
                    f"Missing image: {image_id}"
                )

            elif expected_document_id not in image_lookup[image_id]:

                image_document_mismatches.append(
                    (query_id, image_id, expected_document_id)
                )

                query_errors.append(
                    f"Image belongs to another document: {image_id}"
                )

        # Print result
        if query_errors:

            print(f"\n{query_id}: FAILED")

            for error in query_errors:
                print(f"  - {error}")

        else:

            print(
                f"\n{query_id}: PASSED "
                f"({len(query_chunk_ids)} chunks, "
                f"{len(query_image_ids)} images)"
            )

    # 6. Final report
    print("\n")
    print("=" * 65)
    print("FINAL VERIFICATION REPORT")
    print("=" * 65)

    print(f"\nTotal queries: {len(dataset)}")

    print(
        f"Documents found: "
        f"{len(existing_documents)}/{len(all_document_ids)}"
    )

    print(
        f"Chunks found: "
        f"{len(all_chunk_ids) - len(missing_chunks)}/"
        f"{len(all_chunk_ids)}"
    )

    print(
        f"Images found: "
        f"{len(all_image_ids) - len(missing_images)}/"
        f"{len(all_image_ids)}"
    )

    print(f"\nMissing documents: {len(missing_documents)}")
    print(f"Missing chunks: {len(missing_chunks)}")
    print(f"Missing images: {len(missing_images)}")

    print(
        f"Chunk-document mismatches: "
        f"{len(chunk_document_mismatches)}"
    )

    print(
        f"Image-document mismatches: "
        f"{len(image_document_mismatches)}"
    )

    # 7. Final status
    all_valid = not any([
        missing_documents,
        missing_chunks,
        missing_images,
        chunk_document_mismatches,
        image_document_mismatches
    ])

    print("\n")

    if all_valid:

        print("GROUND-TRUTH VERIFICATION: PASSED")

        print(
            "All ground-truth references exist in Supabase "
            "and belong to their expected documents."
        )

    else:

        print("GROUND-TRUTH VERIFICATION: FAILED")

        print(
            "Please inspect the errors above before running "
            "the multimodal evaluation."
        )

    print("\n" + "=" * 65)


if __name__ == "__main__":

    verify_ground_truth()