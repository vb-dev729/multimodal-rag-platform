
from typing import List, Dict, Tuple


class ContextBuilder:

    # ==================================================
    # 1. TEXT-ONLY CONTEXT BUILDER
    # ==================================================

    def build_context(self, documents: List[Dict]) -> str:
        """
        Build context from retrieved text documents.

        Maintains backward compatibility with the existing
        text-only RAG pipeline.
        """

        if not documents:
            return ""

        context_parts = []

        for index, document in enumerate(documents, start=1):

            source = f"""
[Source {index}]
Source Type: Text
Document: {document["document_name"]}
Page: {document["page_number"]}

Content:
{document["text"]}
"""

            context_parts.append(source.strip())

        return "\n\n".join(context_parts)

    # ==================================================
    # 2. MULTIMODAL CONTEXT BUILDER
    # ==================================================

    def build_multimodal_context(
        self,
        text_documents: List[Dict],
        image_documents: List[Dict]
    ) -> Tuple[str, List[Dict]]:
        """
        Build combined context from:

        1. Retrieved text chunks.
        2. Retrieved image descriptions.
        3. Gemini Vision analysis of original images.

        Returns:
            context: Combined textual context for the LLM.
            sources: Metadata used for citation validation.
        """

        context_parts = []
        sources = []

        source_index = 1

        # ------------------------------------------
        # STEP 1: ADD RETRIEVED TEXT DOCUMENTS
        # ------------------------------------------

        for document in text_documents:

            source_id = f"Source {source_index}"

            source = f"""
[{source_id}]
Source Type: Text

Document: {document["document_name"]}
Page: {document["page_number"]}

Content:
{document["text"]}
"""

            context_parts.append(source.strip())

            sources.append({
                "source": source_id,
                "source_type": "text",
                "document_name": document["document_name"],
                "page_number": document["page_number"],
                "chunk_id": document["chunk_id"]
            })

            source_index += 1

        # ------------------------------------------
        # STEP 2: ADD RETRIEVED IMAGE DOCUMENTS
        # ------------------------------------------

        for image in image_documents:

            source_id = f"Source {source_index}"

            # Original caption generated during ingestion
            image_description = image.get(
                "description",
                ""
            )

            # Query-specific analysis from Gemini Vision
            vision_analysis = image.get(
                "vision_analysis",
                ""
            )

            # Fallback if Vision analysis is unavailable
            if not vision_analysis:
                vision_analysis = image_description

            source = f"""
[{source_id}]
Source Type: Image

Document: {image["document_name"]}
Page: {image["page_number"]}
Image Filename: {image["filename"]}

Original Image Description:
{image_description}

Query-Specific Visual Analysis:
{vision_analysis}
"""

            context_parts.append(source.strip())

            image_id = image.get("image_id")

            sources.append({
                "source": source_id,
                "source_type": "image",
                "document_name": image["document_name"],
                "page_number": image["page_number"],
                "image_id": image_id,
                "image_filename": image["filename"],
                **(
                    {"image_url": f"/images/{image_id}"}
                    if image_id
                    else {}
                )
            })

            source_index += 1

        # ------------------------------------------
        # STEP 3: COMBINE ALL CONTEXT
        # ------------------------------------------

        combined_context = "\n\n".join(context_parts)

        return combined_context, sources
