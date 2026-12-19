from typing import List, Dict, Optional
from uuid import UUID

from backend.app.database import user_session
from backend.app.models import Document, DocumentImage
from backend.app.embeddings.embedding_model import get_embedding_model


class ImageSearch:

    def __init__(self):

        self.embedding_model = get_embedding_model()

    def search_images(
        self,
        query: str,
        top_k: int = 5,
        document_id: Optional[str] = None,
        user_id=None
    ) -> List[Dict]:

        """
        Search relevant document images using
        cosine similarity between query and image embeddings.

        Only images belonging to the authenticated user
        are included in retrieval.
        """

        if not query or not query.strip():
            raise ValueError("Search query cannot be empty.")

        if top_k <= 0:
            raise ValueError("top_k must be greater than zero.")

        if user_id is None:
            raise ValueError("user_id is required.")

        try:
            user_uuid = UUID(str(user_id))
        except (ValueError, TypeError):
            raise ValueError("Invalid user_id.")

        document_uuid = None

        if document_id is not None:

            try:
                document_uuid = UUID(str(document_id))
            except (ValueError, TypeError):
                raise ValueError("Invalid document_id.")

        # STEP 1: Generate query embedding

        query_embedding = self.embedding_model.generate_embedding(
            query
        )

        # STEP 2: Calculate cosine distance

        distance = DocumentImage.embedding.cosine_distance(
            query_embedding
        )

        # STEP 3: Build database query

        with user_session(user_uuid) as session:

            db_query = (
                session.query(
                    DocumentImage,
                    distance.label("cosine_distance")
                )
                .join(
                    Document,
                    DocumentImage.document_id == Document.id
                )
                .filter(
                    Document.user_id == user_uuid,
                    DocumentImage.embedding.isnot(None)
                )
            )

            # Optional document-specific search

            if document_uuid is not None:

                db_query = db_query.filter(
                    DocumentImage.document_id == document_uuid
                )

            # STEP 4: Retrieve most similar images

            results = (
                db_query
                .order_by(distance.asc())
                .limit(top_k)
                .all()
            )

            # STEP 5: Format results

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

                    "similarity_score": round(
                        similarity,
                        4
                    )
                })

            return retrieved_images