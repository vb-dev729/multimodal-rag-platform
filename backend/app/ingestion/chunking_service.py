from typing import List, Dict

from backend.app.ingestion.chunker import create_chunks


def chunk_document_pages(
    pages: List[Dict],
    filename: str,
    chunk_size: int = 1500,
    chunk_overlap: int = 200
) -> List[Dict]:

    """
    Generate chunks from document pages while
    preserving page-level metadata.
    """

    all_chunks = []

    for page in pages:

        page_number = page["page_number"]
        page_text = page["text"]

        page_chunks = create_chunks(
            text=page_text,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap
        )

        for chunk_index, chunk_text in enumerate(page_chunks):

            chunk_data = {
                "chunk_id": (
                    f"{filename}_page_{page_number}_chunk_{chunk_index}"
                ),
                "document_name": filename,
                "page_number": page_number,
                "chunk_index": chunk_index,
                "text": chunk_text,
                "character_count": len(chunk_text)
            }

            all_chunks.append(chunk_data)

    return all_chunks