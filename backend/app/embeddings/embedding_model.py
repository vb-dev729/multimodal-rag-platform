from sentence_transformers import SentenceTransformer
from typing import List
import numpy as np


class EmbeddingModel:

    def __init__(
        self,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    ):

        self.model_name = model_name

        self.model = SentenceTransformer(model_name)

        self.embedding_dimension = (
            self.model.get_sentence_embedding_dimension()
        )

    def generate_embedding(self, text: str) -> List[float]:

        """
        Convert a single text into an embedding vector.
        """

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

        """
        Convert multiple texts into embedding vectors.
        """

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