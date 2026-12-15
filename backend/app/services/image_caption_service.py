import os
import mimetypes

from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types


# Load environment variables from backend/.env
BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")


class ImageCaptionService:

    def __init__(self):

        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise ValueError("GEMINI_API_KEY is missing.")

        self.model_name = os.getenv(
            "GEMINI_VISION_MODEL",
            os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        )

        self.client = genai.Client(api_key=api_key)

    def generate_description(self, image_path: str) -> str:
        """
        Generate an original visual description of an extracted
        PDF image using Gemini Vision.
        """

        # Step 1: Validate image path
        if not os.path.exists(image_path):
            raise FileNotFoundError(
                f"Image not found: {image_path}"
            )

        # Step 2: Determine MIME type
        mime_type, _ = mimetypes.guess_type(image_path)

        if not mime_type or not mime_type.startswith("image/"):
            raise ValueError("Unsupported image format.")

        # Step 3: Read image bytes
        with open(image_path, "rb") as image_file:
            image_bytes = image_file.read()

        if not image_bytes:
            raise ValueError("Image file is empty.")

        # Step 4: Create image part
        image_part = types.Part.from_bytes(
            data=image_bytes,
            mime_type=mime_type
        )

        # Step 5: Visual analysis prompt
        prompt = """
        You are an expert visual analyst working on a document
        understanding system.

        Study the provided image and produce an original,
        independent summary of its visual information.

        Your task:

        1. Identify the general type of visual:
           diagram, chart, graph, illustration, table, or photograph.

        2. Describe the major visual components.

        3. Explain how the components are connected or organized.

        4. Explain the main concept or purpose communicated
           by the visual.

        5. Mention important trends, patterns, or relationships
           where applicable.

        Important instructions:

        - Use your own original wording.
        - Do not reproduce paragraphs or lengthy text from the image.
        - Do not transcribe copyrighted passages.
        - Summarize the visual meaning instead of copying its content.
        - Do not invent details that cannot be observed.
        - If some labels are unreadable, mention that.

        Return a concise, informative description in plain text.
        """

        # Step 6: Generate description using Gemini Vision
        response = self.client.models.generate_content(
            model=self.model_name,
            contents=[
                prompt,
                image_part
            ],
            config=types.GenerateContentConfig(
                temperature=0.2,
                max_output_tokens=500
            )
        )

        # Step 7: Extract generated text
        description = response.text

        # Step 8: Diagnose empty responses
        if not description or not description.strip():

            print("\n========== GEMINI RESPONSE DEBUG ==========")

            print("Model:", self.model_name)
            print("Response:", response)

            candidates = getattr(response, "candidates", None)

            if candidates:

                for index, candidate in enumerate(candidates):

                    print(f"\nCandidate {index + 1}")

                    finish_reason = getattr(
                        candidate,
                        "finish_reason",
                        None
                    )

                    print("Finish reason:", finish_reason)

                    print(
                        "Safety ratings:",
                        getattr(candidate, "safety_ratings", None)
                    )

                    print(
                        "Finish message:",
                        getattr(candidate, "finish_message", None)
                    )

                    content = getattr(candidate, "content", None)

                    if content:
                        print("Content:", content)

            print(
                "Prompt feedback:",
                getattr(response, "prompt_feedback", None)
            )

            print("===========================================\n")

            raise ValueError(
                "Gemini returned an empty image description. "
                "Check the debug information above."
            )

        # Step 9: Return clean description
        return description.strip()
