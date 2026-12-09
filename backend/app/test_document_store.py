from backend.app.services.document_store import save_document


# Dummy embedding with 384 dimensions
dummy_embedding = [0.1] * 384


# Sample chunk
sample_chunks = [
    {
        "chunk_id": "test_document_page_1_chunk_0",
        "document_name": "test_document.pdf",
        "page_number": 1,
        "chunk_index": 0,
        "text": "This is a test document about computer architecture.",
        "character_count": 55,
        "embedding": dummy_embedding
    }
]


result = save_document(
    filename="test_document.pdf",
    total_pages=1,
    embedded_chunks=sample_chunks
)

print(result)