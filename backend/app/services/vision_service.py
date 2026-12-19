
import os
import logging
import time

from pathlib import Path
from typing import Dict, List, Optional

from dotenv import load_dotenv
from google import genai
from google.genai import types

from backend.app.services.storage_service import (
    SupabaseStorageService,
    guess_image_mime_type,
    is_legacy_local_path,
)


logger = logging.getLogger(__name__)


# ==================================================
# LOAD ENVIRONMENT VARIABLES
# ==================================================

BACKEND_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BACKEND_DIR / ".env")


class VisionService:

    def __init__(self):

        # ------------------------------------------
        # GEMINI API CONFIGURATION
        # ------------------------------------------

        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise ValueError(
                "GEMINI_API_KEY is missing from backend/.env"
            )

        self.model_name = os.getenv(
            "GEMINI_VISION_MODEL",
            "gemini-3.5-flash-lite"
        )

        self.client = genai.Client(
            api_key=api_key
        )

        # Repository root
        self.project_root = Path(__file__).resolve().parents[3]

        logger.info(
            "VisionService initialized using model: %s",
            self.model_name
        )

    # ==================================================
    # RESOLVE IMAGE PATH
    # ==================================================

    def resolve_image_path(self, image_path: str) -> Path:

        path = Path(image_path)

        if path.is_absolute():
            resolved_path = path
        else:
            resolved_path = self.project_root / path

        if not resolved_path.exists():

            raise FileNotFoundError(
                f"Image not found: {resolved_path}"
            )

        return resolved_path

    # ==================================================
    # ANALYZE A SINGLE IMAGE USING GEMINI VISION
    # ==================================================

    def analyze_image(
        self,
        image_path: str,
        query: str,
        description: str = "",
        access_token: Optional[str] = None
    ) -> str:

        # ------------------------------------------
        # STEP 1: LOAD ORIGINAL IMAGE
        # ------------------------------------------

        if is_legacy_local_path(image_path):
            resolved_path = self.resolve_image_path(
                image_path
            )
            image_bytes = resolved_path.read_bytes()
            image_name = resolved_path.name
            image_format = resolved_path.suffix.lower()

            mime_types = {
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".png": "image/png",
                ".webp": "image/webp"
            }

            mime_type = mime_types.get(image_format)
            if not mime_type:
                raise ValueError(
                    f"Unsupported image format: {image_format}"
                )
        else:
            if not access_token:
                raise ValueError(
                    "Access token is required to load image from Storage."
                )
            storage_service = SupabaseStorageService()
            image_bytes = storage_service.download_bytes(
                access_token=access_token,
                object_path=image_path,
            )
            image_name = Path(image_path).name
            mime_type = guess_image_mime_type(image_name)
            if not mime_type.startswith("image/"):
                raise ValueError(
                    f"Unsupported image format: {image_name}"
                )

        # ------------------------------------------
        # STEP 2: CONVERT IMAGE INTO GEMINI PART
        # ------------------------------------------

        image_part = types.Part.from_bytes(
            data=image_bytes,
            mime_type=mime_type
        )

        # ------------------------------------------
        # STEP 3: CREATE QUERY-SPECIFIC PROMPT
        # ------------------------------------------

        prompt = f"""
You are an expert visual document understanding assistant.

A user has asked:

{query}

The image was extracted from a technical document.

Previously generated image description:

{description}

Your task:

1. Examine the actual image carefully.
2. Identify diagrams, charts, tables, labels and relationships.
3. Extract important visible information.
4. Explain how the visual elements relate to the user's question.
5. Preserve technical terminology, labels and numerical values.
6. Do not invent information that is not visible.
7. If the image is unrelated to the question, explicitly mention that.
8. Provide a concise but informative analysis.

Return only the visual analysis.
"""

        # ------------------------------------------
        # STEP 4: GENERATE RESPONSE WITH RETRIES
        # ------------------------------------------

        max_attempts = 3

        retryable_errors = [
            "503",
            "UNAVAILABLE",
            "429",
            "RESOURCE_EXHAUSTED",
            "500",
            "INTERNAL",
            "502",
            "504"
        ]

        for attempt in range(1, max_attempts + 1):

            try:

                logger.info(
                    "Gemini Vision attempt %s/%s for %s",
                    attempt,
                    max_attempts,
                    resolved_path.name
                )

                response = self.client.models.generate_content(
                    model=self.model_name,
                    contents=[
                        prompt,
                        image_part
                    ],
                    config=types.GenerateContentConfig(
                        temperature=0.2,
                        max_output_tokens=800
                    )
                )

                # Check response
                if not response.text:

                    raise ValueError(
                        "Gemini Vision returned an empty response."
                    )

                visual_analysis = response.text.strip()

                logger.info(
                    "Vision analysis completed for %s",
                    resolved_path.name
                )

                return visual_analysis

            except Exception as error:

                error_message = str(error).upper()

                is_retryable = any(
                    error_code in error_message
                    for error_code in retryable_errors
                )

                # ----------------------------------
                # RETRY TEMPORARY API ERRORS
                # ----------------------------------

                if is_retryable and attempt < max_attempts:

                    wait_time = 2 ** attempt

                    logger.warning(
                        "Temporary Gemini Vision error: %s. "
                        "Retrying in %s seconds...",
                        error,
                        wait_time
                    )

                    time.sleep(wait_time)

                    continue

                # ----------------------------------
                # FINAL FAILURE
                # ----------------------------------

                logger.error(
                    "Gemini Vision failed for %s after attempt %s: %s",
                    image_name,
                    attempt,
                    error
                )

                raise

        raise RuntimeError(
            "Gemini Vision failed after all retry attempts."
        )

    # ==================================================
    # ANALYZE MULTIPLE RETRIEVED IMAGES
    # ==================================================

    def analyze_images(
        self,
        images: List[Dict],
        query: str,
        access_token: Optional[str] = None
    ) -> List[Dict]:

        if not images:
            return []

        analyzed_images = []

        for image in images:

            try:

                logger.info(
                    "Analyzing image: %s",
                    image["filename"]
                )

                # ----------------------------------
                # ANALYZE ORIGINAL IMAGE
                # ----------------------------------

                visual_analysis = self.analyze_image(
                    image_path=image["image_path"],
                    query=query,
                    description=image.get(
                        "description",
                        ""
                    ),
                    access_token=access_token
                )

                analyzed_images.append({

                    **image,

                    "vision_analysis": visual_analysis,

                    "vision_status": "success"

                })

                logger.info(
                    "Successfully analyzed: %s",
                    image["filename"]
                )

            except Exception as error:

                logger.exception(
                    "Vision analysis failed for %s",
                    image.get("filename", "unknown image")
                )

                # ----------------------------------
                # FALLBACK TO ORIGINAL DESCRIPTION
                # ----------------------------------

                analyzed_images.append({

                    **image,

                    "vision_analysis": image.get(
                        "description",
                        ""
                    ),

                    "vision_status": "fallback",

                    "vision_error": str(error)

                })

        return analyzed_images
