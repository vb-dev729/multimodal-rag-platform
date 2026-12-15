
from typing import List, Dict, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from backend.app.database import engine
from backend.app.models import DocumentImage
from backend.app.embeddings.embedding_model import EmbeddingModel


class ImageSearch:

    def __init__(self):

        self.embedding_model = EmbeddingModel()

    def search_images(
        self,
        query: str,
        top_k: int = 5,
        document_id: Optional[str] = None
    ) -> List[Dict]:
        """
        Search relevant document images using
        cosine similarity between query and image embeddings.
        """

        if not query or not query.strip():
            raise ValueError("Search query cannot be empty.")

        if top_k <= 0:
            raise ValueError("top_k must be greater than zero.")

        # Step 1: Generate query embedding
        query_embedding = self.embedding_model.generate_embedding(
            query
        )

        # Step 2: Calculate cosine distance
        distance = DocumentImage.embedding.cosine_distance(
            query_embedding
        )

        # Step 3: Build database query
        with Session(engine) as session:

            db_query = (
                session.query(
                    DocumentImage,
                    distance.label("cosine_distance")
                )
                .filter(DocumentImage.embedding.isnot(None))
            )

            # Optional document-specific search
            if document_id:

                document_uuid = UUID(document_id)

                db_query = db_query.filter(
                    DocumentImage.document_id == document_uuid
                )

            # Step 4: Retrieve most similar images
            results = (
                db_query
                .order_by(distance.asc())
                .limit(top_k)
                .all()
            )

            # Step 5: Format results
            retrieved_images = []

            for image, cosine_distance in results:

                similarity = 1 - float(cosine_distance)

                retrieved_images.append({
                    "image_id": image.image_id,
                    "document_id": str(image.document_id),
                    "document_name": image.document_name,
                    "filename": image.image_filename,
                    "image_path": image.image_path,
                    "page_number": image.page_number,
                    "description": image.description,
                    "similarity_score": round(similarity, 4)
                })

            return retrieved_images
