
from typing import List, Dict, Tuple


class ContextBuilder:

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

    def build_multimodal_context(
        self,
        text_documents: List[Dict],
        image_documents: List[Dict]
    ) -> Tuple[str, List[Dict]]:
        """
        Build a combined context from retrieved text chunks
        and image descriptions.

        Returns:
            context: Combined textual context.
            sources: Metadata for citation validation.
        """

        context_parts = []
        sources = []

        source_index = 1

        # -----------------------------------------
        # STEP 1: Add retrieved text documents
        # -----------------------------------------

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

        # -----------------------------------------
        # STEP 2: Add retrieved image descriptions
        # -----------------------------------------

        for image in image_documents:

            source_id = f"Source {source_index}"

            source = f"""
[{source_id}]
Source Type: Image
Document: {image["document_name"]}
Page: {image["page_number"]}
Image Filename: {image["filename"]}

Image Description:
{image["description"]}
"""

            context_parts.append(source.strip())

            sources.append({
                "source": source_id,
                "source_type": "image",
                "document_name": image["document_name"],
                "page_number": image["page_number"],
                "image_id": image["image_id"],
                "image_filename": image["filename"]
            })

            source_index += 1

        combined_context = "\n\n".join(context_parts)

        return combined_context, sources
