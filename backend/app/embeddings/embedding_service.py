from typing import List, Dict

from backend.app.embeddings.embedding_model import get_embedding_model


class EmbeddingService:

    def __init__(self):

        self.embedding_model = get_embedding_model()

    def embed_chunks(
        self,
        chunks: List[Dict]
    ) -> List[Dict]:

        """
        Generate embeddings for document chunks
        while preserving their metadata.
        """

        if not chunks:
            return []

        texts = [
            chunk["text"]
            for chunk in chunks
        ]

        embeddings = self.embedding_model.generate_embeddings(
            texts
        )

        embedded_chunks = []

        for chunk, embedding in zip(chunks, embeddings):

            embedded_chunk = {
                **chunk,
                "embedding": embedding
            }

            embedded_chunks.append(embedded_chunk)

        return embedded_chunks