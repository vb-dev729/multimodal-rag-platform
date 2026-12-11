import os
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from openai import OpenAI


BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")


class LLMService:

    def __init__(self):

        # Gemini configuration
        gemini_api_key = os.getenv("GEMINI_API_KEY")

        if not gemini_api_key:
            raise ValueError(
                "GEMINI_API_KEY is missing from backend/.env"
            )

        self.gemini_model = os.getenv(
            "GEMINI_MODEL",
            "gemini-3.5-flash-lite"
        )

        self.gemini_client = genai.Client(
            api_key=gemini_api_key
        )

        # Groq configuration
        groq_api_key = os.getenv("GROQ_API_KEY")

        if not groq_api_key:
            raise ValueError(
                "GROQ_API_KEY is missing from backend/.env"
            )

        self.groq_model = os.getenv(
            "GROQ_MODEL",
            "openai/gpt-oss-20b"
        )

        self.groq_client = OpenAI(
            api_key=groq_api_key,
            base_url="https://api.groq.com/openai/v1",
            max_retries=0
        )

        self.last_provider = None

        self.max_attempts = 2

    # --------------------------------------------------
    # CHECK WHETHER AN ERROR IS TEMPORARY
    # --------------------------------------------------

    def is_retryable_error(self, error):

        status_code = getattr(error, "status_code", None)

        if status_code in (408, 409, 429):
            return True

        if isinstance(status_code, int) and status_code >= 500:
            return True

        error_text = str(error).lower()

        temporary_errors = [
            "resource_exhausted",
            "rate limit",
            "ratelimit",
            "quota exceeded",
            "service unavailable",
            "unavailable",
            "internal server error",
            "deadline exceeded",
            "timed out",
            "timeout",
            "connection error",
            "connection reset"
        ]

        return any(
            message in error_text
            for message in temporary_errors
        )

    # --------------------------------------------------
    # GENERATE ANSWER USING GEMINI
    # --------------------------------------------------

    def generate_with_gemini(self, prompt):

        for attempt in range(1, self.max_attempts + 1):

            try:

                print(
                    f"Generating answer using Gemini "
                    f"(attempt {attempt}/{self.max_attempts})..."
                )

                response = self.gemini_client.models.generate_content(
                    model=self.gemini_model,
                    contents=prompt
                )

                answer = response.text

                if not answer or not answer.strip():
                    raise RuntimeError(
                        "Gemini returned an empty response."
                    )

                self.last_provider = "gemini"

                return answer.strip()

            except Exception as error:

                print(f"Gemini error: {error}")

                if not self.is_retryable_error(error):
                    raise

                if attempt < self.max_attempts:

                    wait_time = 2 ** attempt

                    print(
                        f"Retrying Gemini in {wait_time} seconds..."
                    )

                    time.sleep(wait_time)

                else:

                    print(
                        "Gemini retries exhausted. "
                        "Switching to Groq..."
                    )

        return None

    # --------------------------------------------------
    # GENERATE ANSWER USING GROQ
    # --------------------------------------------------

    def generate_with_groq(self, prompt):

        for attempt in range(1, self.max_attempts + 1):

            try:

                print(
                    f"Generating answer using Groq "
                    f"(attempt {attempt}/{self.max_attempts})..."
                )

                response = self.groq_client.chat.completions.create(
                    model=self.groq_model,
                    messages=[
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ],
                    temperature=0.2
                )

                answer = response.choices[0].message.content

                if not answer or not answer.strip():
                    raise RuntimeError(
                        "Groq returned an empty response."
                    )

                self.last_provider = "groq"

                return answer.strip()

            except Exception as error:

                print(f"Groq error: {error}")

                if not self.is_retryable_error(error):
                    raise

                if attempt < self.max_attempts:

                    wait_time = 2 ** attempt

                    print(
                        f"Retrying Groq in {wait_time} seconds..."
                    )

                    time.sleep(wait_time)

        raise RuntimeError(
            "Both Gemini and Groq failed to generate an answer."
        )

    # --------------------------------------------------
    # MAIN ANSWER GENERATION
    # --------------------------------------------------

    def generate_answer(self, prompt: str) -> str:

        if not prompt or not prompt.strip():
            raise ValueError("Prompt cannot be empty.")

        self.last_provider = None

        try:

            answer = self.generate_with_gemini(prompt)

            if answer:
                return answer

        except Exception as error:

            print(
                f"Gemini generation failed: {error}"
            )

            if not self.is_retryable_error(error):
                raise

            print("Activating Groq fallback...")

        answer = self.generate_with_groq(prompt)

        return answer