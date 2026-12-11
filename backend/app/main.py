from fastapi import FastAPI, UploadFile, File, HTTPException
from pydantic import BaseModel, Field

from backend.app.ingestion.document_processor import process_pdf
from backend.app.embeddings.embedding_service import EmbeddingService
from backend.app.embeddings.semantic_search import SemanticSearch
from backend.app.services.document_store import save_document
from backend.app.embeddings.hybrid_search import HybridSearch
from backend.app.embeddings.reranker import Reranker

from backend.app.services.context_builder import ContextBuilder
from backend.app.services.prompt_builder import PromptBuilder
from backend.app.services.llm_service import LLMService
from backend.app.services.relevance_checker import RelevanceChecker
from backend.app.services.citation_validator import CitationValidator
import logging
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Multimodal RAG Platform",
    description="AI-powered document intelligence platform",
    version="0.4.0"
)


MAX_FILE_SIZE = 20 * 1024 * 1024


# --------------------------------------------------
# INITIALIZE SERVICES
# --------------------------------------------------

embedding_service = EmbeddingService()
semantic_search = SemanticSearch()
hybrid_search = HybridSearch()
reranker = Reranker()

context_builder = ContextBuilder()
prompt_builder = PromptBuilder()
llm_service = LLMService()

relevance_checker = RelevanceChecker(min_score=-2.0)
citation_validator = CitationValidator()


# --------------------------------------------------
# REQUEST MODELS
# --------------------------------------------------

class SearchRequest(BaseModel):
    query: str = Field(min_length=1)
    top_k: int = Field(default=3, gt=0)


class RerankSearchRequest(BaseModel):
    query: str = Field(min_length=1)
    top_k: int = Field(default=3, gt=0)
    candidate_k: int = Field(default=20, gt=0)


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

    try:
        pdf_bytes = await file.read(MAX_FILE_SIZE + 1)

        if len(pdf_bytes) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File size exceeds the 20 MB limit."
            )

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
# PDF EMBEDDING GENERATION AND DATABASE STORAGE
# --------------------------------------------------

@app.post("/documents/embed")
async def embed_document(file: UploadFile = File(...)):

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="Filename is missing."
        )

    try:
        pdf_bytes = await file.read(MAX_FILE_SIZE + 1)

        if len(pdf_bytes) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File size exceeds the 20 MB limit."
            )

        # Step 1: Extract, clean and chunk PDF
        document = process_pdf(
            pdf_bytes=pdf_bytes,
            filename=file.filename
        )

        # Step 2: Generate embeddings
        embedded_chunks = embedding_service.embed_chunks(
            document["chunks"]
        )

        # Step 3: Store document and embeddings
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
# DENSE / SEMANTIC SEARCH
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


# --------------------------------------------------
# HYBRID SEARCH
# --------------------------------------------------

@app.post("/search/hybrid")
def hybrid_search_endpoint(request: SearchRequest):

    try:
        results = hybrid_search.search(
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


# --------------------------------------------------
# HYBRID SEARCH + CROSS-ENCODER RERANKING
# --------------------------------------------------

@app.post("/search/reranked")
def search_reranked(request: RerankSearchRequest):

    if request.top_k > request.candidate_k:
        raise HTTPException(
            status_code=400,
            detail="top_k cannot exceed candidate_k."
        )

    try:
        # Step 1: Retrieve candidates using Hybrid Search
        candidates = hybrid_search.search(
            query=request.query,
            top_k=request.candidate_k
        )

        # Step 2: Rerank candidates using Cross-Encoder
        results = reranker.rerank(
            query=request.query,
            documents=candidates,
            top_k=request.top_k
        )

        return {
            "query": request.query,
            "total_candidates": len(candidates),
            "total_results": len(results),
            "results": results
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


# --------------------------------------------------
# RAG QUESTION ANSWERING
# --------------------------------------------------

@app.post("/ask")
def ask_question(request: RerankSearchRequest):

    if not request.query.strip():
        raise HTTPException(
            status_code=400,
            detail="Query cannot be empty."
        )

    if request.top_k > request.candidate_k:
        raise HTTPException(
            status_code=400,
            detail="top_k cannot exceed candidate_k."
        )

    try:
        # Step 1: Hybrid retrieval
        candidates = hybrid_search.search(
            query=request.query,
            top_k=request.candidate_k
        )

        if not candidates:
            return {
                "query": request.query,
                "answer": (
                    "The provided documents do not contain "
                    "sufficient information to answer this question."
                ),
                "total_sources": 0,
                "sources": [],
                "citation_validation": {
                    "valid": True,
                    "valid_citations": [],
                    "invalid_citations": []
                }
            }

        # Step 2: Cross-Encoder reranking
        reranked_results = reranker.rerank(
            query=request.query,
            documents=candidates,
            top_k=request.top_k
        )

        # Step 3: Filter irrelevant results
        relevant_results = relevance_checker.filter_relevant(
            reranked_results
        )

        if not relevant_results:
            return {
                "query": request.query,
                "answer": (
                    "The provided documents do not contain "
                    "sufficient relevant information to answer this question."
                ),
                "total_sources": 0,
                "sources": [],
                "citation_validation": {
                    "valid": True,
                    "valid_citations": [],
                    "invalid_citations": []
                }
            }

        # Step 4: Build context using relevant documents only
        context = context_builder.build_context(
            relevant_results
        )

        # Step 5: Build grounded prompt
        prompt = prompt_builder.build_prompt(
            query=request.query,
            context=context
        )

        # Step 6: Generate answer using Gemini
        answer = llm_service.generate_answer(prompt)

        # Step 7: Prepare source metadata
        sources = []

        for index, result in enumerate(relevant_results, start=1):
            sources.append({
                "source": f"Source {index}",
                "document_name": result["document_name"],
                "page_number": result["page_number"],
                "chunk_id": result["chunk_id"]
            })

        # Step 8: Validate citations
        citation_result = citation_validator.validate(
            answer=answer,
            sources=sources
        )

        # Step 9: Return final response
        return {
            "query": request.query,
            "answer": answer,
            "llm_provider": llm_service.last_provider,
            "total_sources": len(sources),
            "sources": sources,
            "citation_validation": citation_result
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as e:
        logger.exception("RAG answer generation failed")
        raise HTTPException(
            status_code=502,
            detail="RAG answer generation failed. Check the backend logs."
        )
