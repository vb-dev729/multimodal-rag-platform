from sentence_transformers import SentenceTransformer
from typing import List
from functools import lru_cache
import os


class EmbeddingModel:

    def __init__(
        self,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    ):

        self.model_name = model_name

        # Use the configured device, or let SentenceTransformer
        # automatically select one.
        device = os.getenv("EMBEDDING_DEVICE")

        if device:
            self.model = SentenceTransformer(
                model_name,
                device=device
            )
        else:
            self.model = SentenceTransformer(model_name)

        self.embedding_dimension = (
            self.model.get_embedding_dimension()
        )

    def generate_embedding(self, text: str) -> List[float]:

        if not text or not text.strip():
            raise ValueError("Input text cannot be empty.")

        embedding = self.model.encode(
            text,
            convert_to_numpy=True,
            normalize_embeddings=True
        )

        return embedding.tolist()

    def generate_embeddings(
        self,
        texts: List[str]
    ) -> List[List[float]]:

        if not texts:
            return []

        if any(not text or not text.strip() for text in texts):
            raise ValueError(
                "All input texts must be non-empty."
            )

        embeddings = self.model.encode(
            texts,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False
        )

        return embeddings.tolist()

    def get_embedding_dimension(self):
        return self.embedding_dimension


@lru_cache(maxsize=1)
def get_embedding_model():

    """
    Return one shared EmbeddingModel instance.

    All services reuse the same SentenceTransformer model.
    """

    return EmbeddingModel()