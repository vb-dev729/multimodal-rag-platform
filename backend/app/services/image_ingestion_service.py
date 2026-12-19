import json
import time

from pathlib import Path
from typing import List, Dict
from uuid import UUID

from backend.app.services.image_caption_service import ImageCaptionService
from backend.app.services.image_embedding_service import ImageEmbeddingService
from backend.app.services.image_store import save_images


class ImageIngestionService:

    def __init__(self):

        self.caption_service = ImageCaptionService()
        self.embedding_service = ImageEmbeddingService()

        self.checkpoint_path = Path(
            "backend/storage/image_caption_checkpoint.json"
        )

    def load_checkpoint(self):

        if not self.checkpoint_path.exists():
            return {}

        with open(self.checkpoint_path, "r", encoding="utf-8") as file:
            return json.load(file)

    def save_checkpoint(self, checkpoint):

        self.checkpoint_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        with open(self.checkpoint_path, "w", encoding="utf-8") as file:
            json.dump(checkpoint, file, indent=4)

    def generate_caption_with_retry(
        self,
        image_path: str,
        max_retries: int = 4
    ):

        for attempt in range(max_retries):

            try:

                return self.caption_service.generate_description(
                    image_path
                )

            except Exception as error:

                error_message = str(error)

                retryable = (
                    "503" in error_message
                    or "429" in error_message
                    or "500" in error_message
                    or "UNAVAILABLE" in error_message
                    or "RESOURCE_EXHAUSTED" in error_message
                )

                if not retryable:
                    raise

                if attempt == max_retries - 1:
                    raise

                wait_time = 2 ** (attempt + 1)

                print(
                    f"Temporary Gemini error. "
                    f"Retrying in {wait_time} seconds..."
                )

                time.sleep(wait_time)

    def process_images(
        self,
        document_id: str,
        images: List[Dict],
        user_id=None
    ) -> Dict:

        if not user_id:
            raise ValueError("User ID is required.")

        try:
            user_uuid = UUID(str(user_id))
        except (ValueError, TypeError, AttributeError):
            raise ValueError("Invalid user UUID.")

        if not images:

            return {
                "total_images": 0,
                "status": "no_images_to_process"
            }

        checkpoint = self.load_checkpoint()

        described_images = []
        failed_images = []

        print(f"\nProcessing {len(images)} images...")

        # Step 1: Generate descriptions
        for index, image in enumerate(images, start=1):

            image_path = image["image_path"]

            print(
                f"\nProcessing image {index}/{len(images)}: "
                f"{image['filename']}"
            )

            # Reuse previously generated description
            if image_path in checkpoint:

                description = checkpoint[image_path]

                print("Using saved description.")

            else:

                try:

                    description = self.generate_caption_with_retry(
                        image_path
                    )

                    checkpoint[image_path] = description

                    # Save immediately after successful captioning
                    self.save_checkpoint(checkpoint)

                    print("Description generated successfully.")

                except Exception as error:

                    print("Image processing failed:", error)

                    failed_images.append({
                        "filename": image["filename"],
                        "error": str(error)
                    })

                    continue

            described_images.append({
                **image,
                "description": description
            })

        print("\nSuccessfully described:", len(described_images))
        print("Failed images:", len(failed_images))

        if not described_images:

            return {
                "document_id": document_id,
                "total_images": 0,
                "failed_images": failed_images,
                "status": "no_images_successfully_processed"
            }

        # Step 2: Generate embeddings
        print("\nGenerating image embeddings...")

        embedded_images = (
            self.embedding_service.embed_image_descriptions(
                described_images
            )
        )

        print("Image embeddings generated successfully.")

        # Step 3: Store images
        print("\nSaving images to PostgreSQL...")

        storage_result = save_images(
            document_id=document_id,
            embedded_images=embedded_images,
            user_id=user_uuid
        )

        print("Images stored successfully.")

        return {
            "document_id": document_id,
            "total_images": len(embedded_images),
            "failed_images": failed_images,
            "storage_result": storage_result,
            "status": "image_ingestion_completed"
        }