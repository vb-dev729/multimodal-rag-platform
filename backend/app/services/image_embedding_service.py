from typing import List, Dict

from backend.app.embeddings.embedding_model import get_embedding_model


class ImageEmbeddingService:

    def __init__(self):
        self.embedding_model = get_embedding_model()

    def embed_image_descriptions(
        self,
        images: List[Dict]
    ) -> List[Dict]:

        if not images:
            return []

        descriptions = [
            image["description"]
            for image in images
        ]

        embeddings = self.embedding_model.generate_embeddings(
            descriptions
        )

        embedded_images = []

        for image, embedding in zip(images, embeddings):

            embedded_image = {
                **image,
                "embedding": embedding
            }

            embedded_images.append(embedded_image)

        return embedded_images