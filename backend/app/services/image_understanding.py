import os
import time
import mimetypes

from pathlib import Path
from google import genai
from google.genai import types
from dotenv import load_dotenv


load_dotenv("backend/.env")


class ImageUnderstandingService:

    def __init__(self):

        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise ValueError("GEMINI_API_KEY not found")

        self.client = genai.Client(api_key=api_key)

        self.model_name = os.getenv(
            "GEMINI_MODEL",
            "gemini-3.5-flash-lite"
        )

    def describe_image(self, image_path: str) -> str:

        image_path = Path(image_path)

        if not image_path.exists():
            raise FileNotFoundError(
                f"Image not found: {image_path}"
            )

        mime_type, _ = mimetypes.guess_type(str(image_path))

        if not mime_type:
            mime_type = "image/jpeg"

        with open(image_path, "rb") as image_file:
            image_bytes = image_file.read()

        image_part = types.Part.from_bytes(
            data=image_bytes,
            mime_type=mime_type
        )

        prompt = """
        You are an expert document and image understanding assistant.

        Analyze the provided image carefully.

        Identify:
        1. What the image represents.
        2. Important objects, components, or entities.
        3. Relationships between different components.
        4. Important labels, text, or annotations.
        5. The overall purpose of the image.

        If the image contains a diagram, explain its structure
        and how its components are connected.

        If it contains a chart, explain its trends and observations.

        If it contains a table, summarize its structure
        and important information.

        Provide a detailed, factual description.
        Do not invent information that is not visible.
        """

        max_retries = 3

        for attempt in range(max_retries):

            try:

                response = self.client.models.generate_content(
                    model=self.model_name,
                    contents=[
                        prompt,
                        image_part
                    ]
                )

                if not response.text:
                    raise ValueError(
                        "Gemini returned an empty description"
                    )

                return response.text.strip()

            except Exception as error:

                if attempt == max_retries - 1:
                    raise RuntimeError(
                        f"Image understanding failed after "
                        f"{max_retries} attempts: {error}"
                    ) from error

                wait_time = 2 ** attempt

                print(
                    f"Request failed. Retrying in "
                    f"{wait_time} seconds..."
                )

                time.sleep(wait_time)