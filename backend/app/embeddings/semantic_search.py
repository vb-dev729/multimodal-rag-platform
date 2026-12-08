from typing import List, Dict

import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

from backend.app.embeddings.embedding_model import EmbeddingModel


class SemanticSearch:

    def __init__(self):

        self.embedding_model = EmbeddingModel()

    def search(
        self,
        query: str,
        embedded_chunks: List[Dict],
        top_k: int = 3
    ) -> List[Dict]:

        """
        Retrieve the most relevant chunks
        using cosine similarity.
        """

        if not query or not query.strip():
            raise ValueError("Search query cannot be empty.")

        if top_k <= 0:
            raise ValueError("top_k must be positive.")

        if not embedded_chunks:
            return []

        query_embedding = (
            self.embedding_model.generate_embedding(query)
        )

        document_embeddings = np.array([
            chunk["embedding"]
            for chunk in embedded_chunks
        ])

        query_vector = np.array(query_embedding).reshape(1, -1)

        similarities = cosine_similarity(
            query_vector,
            document_embeddings
        )[0]

        ranked_indices = np.argsort(similarities)[::-1]

        results = []

        for index in ranked_indices[:top_k]:

            result = embedded_chunks[index].copy()

            result["similarity_score"] = float(
                similarities[index]
            )

            results.append(result)

        return results