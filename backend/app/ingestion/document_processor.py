from backend.app.ingestion.pdf_extractor import extract_text_from_pdf
from backend.app.ingestion.text_cleaner import clean_text
from backend.app.ingestion.chunking_service import chunk_document_pages


def process_pdf(pdf_bytes: bytes, filename: str):

    """
    Complete initial PDF processing pipeline.

    1. Extract text.
    2. Clean text.
    3. Preserve page information.
    4. Generate chunks.
    """

    extracted_data = extract_text_from_pdf(pdf_bytes)

    processed_pages = []

    total_characters = 0

    for page in extracted_data["pages"]:

        cleaned_text = clean_text(page["text"])

        total_characters += len(cleaned_text)

        processed_pages.append({
            "page_number": page["page_number"],
            "text": cleaned_text,
            "character_count": len(cleaned_text),
            "has_text": bool(cleaned_text)
        })

    chunks = chunk_document_pages(
        pages=processed_pages,
        filename=filename,
        chunk_size=1500,
        chunk_overlap=200
    )

    return {
        "filename": filename,
        "total_pages": extracted_data["total_pages"],
        "total_characters": total_characters,
        "total_chunks": len(chunks),
        "metadata": extracted_data["metadata"],
        "extraction_status": (
            "text_extracted"
            if total_characters > 0
            else "no_text_detected_ocr_required"
        ),
        "pages": processed_pages,
        "chunks": chunks
    }