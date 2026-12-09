from fastapi import FastAPI, UploadFile, File, HTTPException
from pydantic import BaseModel

from backend.app.ingestion.document_processor import process_pdf
from backend.app.embeddings.embedding_service import EmbeddingService
from backend.app.embeddings.semantic_search import SemanticSearch
from backend.app.services.document_store import save_document

app = FastAPI(
    title="Multimodal RAG Platform",
    description="AI-powered document intelligence platform",
    version="0.3.0"
)


MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB


# Initialize services
embedding_service = EmbeddingService()
semantic_search = SemanticSearch()


# Request model for semantic search
class SearchRequest(BaseModel):
    query: str
    top_k: int = 3


# --------------------------------------------------
# HOME ENDPOINT
# --------------------------------------------------

@app.get("/")
def home():

    return {
        "message": "Welcome to Multimodal RAG Platform",
        "status": "Backend is running"
    }


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------

@app.get("/health")
def health_check():

    return {
        "status": "healthy"
    }


# --------------------------------------------------
# PDF EXTRACTION AND CHUNKING
# --------------------------------------------------

@app.post("/documents/extract")
async def extract_document(file: UploadFile = File(...)):

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="Filename is missing."
        )

    pdf_bytes = await file.read(MAX_FILE_SIZE + 1)

    if len(pdf_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size exceeds the 20 MB limit."
        )

    try:

        result = process_pdf(
            pdf_bytes=pdf_bytes,
            filename=file.filename
        )

        return result

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    finally:

        await file.close()


# --------------------------------------------------
# PDF EMBEDDING GENERATION
# --------------------------------------------------

@app.post("/documents/embed")
async def embed_document(file: UploadFile = File(...)):

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="Filename is missing."
        )

    pdf_bytes = await file.read(MAX_FILE_SIZE + 1)

    if len(pdf_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size exceeds the 20 MB limit."
        )

    try:

        # Step 1: Extract, clean and chunk PDF
        document = process_pdf(
            pdf_bytes=pdf_bytes,
            filename=file.filename
        )

        # Step 2: Generate embeddings
        embedded_chunks = embedding_service.embed_chunks(
            document["chunks"]
        )

        # Step 3: Store document and embeddings in PostgreSQL
        storage_result = save_document(
            filename=document["filename"],
            total_pages=document["total_pages"],
            embedded_chunks=embedded_chunks
        )

        # Step 4: Return storage information
        return {
            "filename": document["filename"],
            "total_pages": document["total_pages"],
            "total_chunks": len(embedded_chunks),
            "embedding_dimension": (
                embedding_service.embedding_model
                .get_embedding_dimension()
            ),
            "database_storage": storage_result
        }

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    finally:

        await file.close()


# --------------------------------------------------
# SEMANTIC SEARCH
# --------------------------------------------------

@app.post("/search/semantic")
def semantic_search_endpoint(request: SearchRequest):

    try:

        results = semantic_search.search(
            query=request.query,
            top_k=request.top_k
        )

        return {
            "query": request.query,
            "total_results": len(results),
            "results": results
        }

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )