from fastapi import FastAPI, UploadFile, File, HTTPException
from pydantic import BaseModel

from backend.app.ingestion.document_processor import process_pdf
from backend.app.embeddings.embedding_service import EmbeddingService
from backend.app.embeddings.semantic_search import SemanticSearch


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
    embedded_chunks: list[dict]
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

        # Step 3: Return embedded chunks
        return {
            "filename": document["filename"],
            "total_chunks": len(embedded_chunks),
            "embedding_dimension": (
                embedding_service.embedding_model
                .get_embedding_dimension()
            ),
            "embedded_chunks": embedded_chunks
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

        # Search for the most relevant chunks
        results = semantic_search.search(
            query=request.query,
            embedded_chunks=request.embedded_chunks,
            top_k=request.top_k
        )

        return {
            "query": request.query,
            "results": results
        }

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )