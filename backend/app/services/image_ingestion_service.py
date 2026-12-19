import json
import logging
import shutil
import tempfile
import time

from pathlib import Path
from typing import Dict, List, Optional
from uuid import UUID

from backend.app.services.image_caption_service import ImageCaptionService
from backend.app.services.image_embedding_service import ImageEmbeddingService
from backend.app.services.image_store import save_images
from backend.app.services.storage_service import (
    SupabaseStorageService,
    build_image_object_path,
    guess_image_mime_type,
)

logger = logging.getLogger(__name__)


class ImageIngestionService:

    def __init__(self):

        self.caption_service = ImageCaptionService()
        self.embedding_service = ImageEmbeddingService()
        self.storage_service = SupabaseStorageService()

        # Optional local checkpoint for manual/offline runs; never required in production
        self.checkpoint_path = Path(
            "backend/storage/image_caption_checkpoint.json"
        )

    def load_checkpoint(self):

        try:
            if not self.checkpoint_path.exists():
                return {}

            with open(self.checkpoint_path, "r", encoding="utf-8") as file:
                return json.load(file)
        except Exception:
            logger.debug("Skipping optional caption checkpoint load.")
            return {}

    def save_checkpoint(self, checkpoint):

        try:
            self.checkpoint_path.parent.mkdir(
                parents=True,
                exist_ok=True
            )

            with open(self.checkpoint_path, "w", encoding="utf-8") as file:
                json.dump(checkpoint, file, indent=4)
        except Exception:
            logger.debug("Skipping optional caption checkpoint save.")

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
                time.sleep(wait_time)

    @staticmethod
    def _cleanup_temp_files(images: List[Dict]):
        temp_root = Path(tempfile.gettempdir()).resolve()
        parent_dirs = set()

        for image in images or []:
            raw_path = image.get("image_path")
            if not raw_path:
                continue

            path = Path(raw_path)
            try:
                resolved = path.resolve()
                if resolved.is_relative_to(temp_root):
                    if resolved.is_file():
                        resolved.unlink(missing_ok=True)
                    if resolved.parent != temp_root:
                        parent_dirs.add(resolved.parent)
            except Exception:
                logger.debug("Could not remove temporary image file: %s", raw_path)

        for parent_dir in parent_dirs:
            try:
                if parent_dir.is_relative_to(temp_root) and parent_dir.exists():
                    shutil.rmtree(parent_dir, ignore_errors=True)
            except Exception:
                logger.debug("Could not remove temporary directory: %s", parent_dir)

    def process_images(
        self,
        document_id: str,
        images: List[Dict],
        user_id=None,
        access_token: Optional[str] = None
    ) -> Dict:

        if not user_id:
            raise ValueError("User ID is required.")

        try:
            user_uuid = UUID(str(user_id))
        except (ValueError, TypeError, AttributeError):
            raise ValueError("Invalid user UUID.")

        if not images:

            return {
                "document_id": document_id,
                "total_images": 0,
                "status": "no_images_to_process"
            }

        if not access_token:
            raise ValueError("Authenticated access token is required for image storage.")

        checkpoint = self.load_checkpoint()

        described_images = []
        failed_images = []

        try:
            # Step 1: Generate descriptions and upload image bytes to Supabase Storage
            for image in images:

                local_image_path = image["image_path"]

                if local_image_path in checkpoint:
                    description = checkpoint[local_image_path]
                else:
                    try:
                        description = self.generate_caption_with_retry(
                            local_image_path
                        )
                        checkpoint[local_image_path] = description
                        self.save_checkpoint(checkpoint)
                    except Exception as error:
                        failed_images.append({
                            "filename": image["filename"],
                            "error": str(error)
                        })
                        continue

                try:
                    image_bytes = Path(local_image_path).read_bytes()
                    object_path = build_image_object_path(
                        user_id=user_uuid,
                        document_id=document_id,
                        filename=image["filename"]
                    )
                    mime_type = guess_image_mime_type(
                        image["filename"],
                        image.get("format")
                    )
                    self.storage_service.upload_bytes(
                        access_token=access_token,
                        object_path=object_path,
                        data=image_bytes,
                        content_type=mime_type
                    )
                except Exception as error:
                    failed_images.append({
                        "filename": image["filename"],
                        "error": f"Storage upload failed: {error}"
                    })
                    continue

                described_images.append({
                    **image,
                    "image_path": object_path,
                    "description": description
                })

            if not described_images:
                return {
                    "document_id": document_id,
                    "total_images": 0,
                    "failed_images": failed_images,
                    "status": "no_images_successfully_processed"
                }

            # Step 2: Generate embeddings
            embedded_images = (
                self.embedding_service.embed_image_descriptions(
                    described_images
                )
            )

            # Step 3: Store metadata, Storage object keys, and embeddings in PostgreSQL
            storage_result = save_images(
                document_id=document_id,
                embedded_images=embedded_images,
                user_id=user_uuid
            )

            return {
                "document_id": document_id,
                "total_images": len(embedded_images),
                "failed_images": failed_images,
                "storage_result": storage_result,
                "status": "image_ingestion_completed"
            }
        finally:
            self._cleanup_temp_files(images)
