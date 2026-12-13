import logging
from uuid import UUID

from fastapi import FastAPI, UploadFile, File, HTTPException
from pydantic import BaseModel, Field

from backend.app.ingestion.document_processor import process_pdf

from backend.app.embeddings.embedding_service import EmbeddingService
from backend.app.embeddings.semantic_search import SemanticSearch
from backend.app.embeddings.hybrid_search import HybridSearch
from backend.app.embeddings.reranker import Reranker

from backend.app.services.document_store import save_document
from backend.app.services.context_builder import ContextBuilder
from backend.app.services.prompt_builder import PromptBuilder
from backend.app.services.llm_service import LLMService
from backend.app.services.rag_chain import RAGAnswerChain
from backend.app.services.relevance_checker import RelevanceChecker
from backend.app.services.citation_validator import CitationValidator

from backend.app.services.conversation_service import ConversationService
from backend.app.services.memory_service import MemoryService
from backend.app.services.query_rewriter import QueryRewriter


logger = logging.getLogger(__name__)


# --------------------------------------------------
# FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="Multimodal RAG Platform",
    description="AI-powered document intelligence platform",
    version="0.6.0"
)

MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB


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

# LCEL-based answer-generation chain
rag_answer_chain = RAGAnswerChain(
    prompt_builder=prompt_builder,
    llm_service=llm_service
)

relevance_checker = RelevanceChecker(min_score=-2.0)
citation_validator = CitationValidator()

# Conversation Memory Services
conversation_service = ConversationService()
memory_service = MemoryService()
query_rewriter = QueryRewriter()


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


class AskRequest(BaseModel):
    query: str = Field(min_length=1)
    top_k: int = Field(default=3, gt=0)
    candidate_k: int = Field(default=20, gt=0)
    conversation_id: UUID | None = None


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
        # Step 1: Read and validate the file size
        pdf_bytes = await file.read(MAX_FILE_SIZE + 1)

        if len(pdf_bytes) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File size exceeds the 20 MB limit."
            )

        # Step 2: Extract, clean and chunk PDF
        document = process_pdf(
            pdf_bytes=pdf_bytes,
            filename=file.filename
        )

        # Step 3: Generate embeddings
        embedded_chunks = embedding_service.embed_chunks(
            document["chunks"]
        )

        # Step 4: Store document and embeddings
        storage_result = save_document(
            filename=document["filename"],
            total_pages=document["total_pages"],
            embedded_chunks=embedded_chunks
        )

        # Step 5: Return storage information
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

    except HTTPException:
        raise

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
# CONVERSATION MEMORY + QUERY REWRITING + LCEL
# --------------------------------------------------

@app.post("/ask")
def ask_question(request: AskRequest):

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

        # --------------------------------------------------
        # STEP 1: CREATE OR RETRIEVE CONVERSATION
        # --------------------------------------------------

        if request.conversation_id is None:

            conversation = conversation_service.create_conversation()

            conversation_id = conversation["id"]

        else:

            conversation_id = request.conversation_id

            conversation = conversation_service.get_conversation(
                conversation_id
            )

            if not conversation:
                raise HTTPException(
                    status_code=404,
                    detail="Conversation not found."
                )

        # --------------------------------------------------
        # STEP 2: RETRIEVE PREVIOUS CONVERSATION HISTORY
        # --------------------------------------------------

        history = memory_service.get_conversation_history(
            conversation_id
        )

        # --------------------------------------------------
        # STEP 3: SAVE CURRENT USER MESSAGE
        # --------------------------------------------------

        conversation_service.save_message(
            conversation_id=conversation_id,
            role="user",
            content=request.query
        )

        # --------------------------------------------------
        # STEP 4: REWRITE QUERY USING CONVERSATION HISTORY
        # --------------------------------------------------

        rewritten_query = query_rewriter.rewrite_query(
            current_query=request.query,
            conversation_history=history
        )

        logger.info("Original query: %s", request.query)
        logger.info("Rewritten query: %s", rewritten_query)

        # --------------------------------------------------
        # STEP 5: HYBRID RETRIEVAL
        # --------------------------------------------------

        candidates = hybrid_search.search(
            query=rewritten_query,
            top_k=request.candidate_k
        )

        # --------------------------------------------------
        # STEP 6: HANDLE NO RETRIEVED DOCUMENTS
        # --------------------------------------------------

        if not candidates:

            answer = (
                "The provided documents do not contain "
                "sufficient information to answer this question."
            )

            conversation_service.save_message(
                conversation_id=conversation_id,
                role="assistant",
                content=answer,
                sources=[]
            )

            return {
                "query": request.query,
                "rewritten_query": rewritten_query,
                "conversation_id": str(conversation_id),
                "answer": answer,
                "llm_provider": None,
                "total_sources": 0,
                "sources": [],
                "citation_validation": {
                    "valid": True,
                    "valid_citations": [],
                    "invalid_citations": []
                }
            }

        # --------------------------------------------------
        # STEP 7: CROSS-ENCODER RERANKING
        # --------------------------------------------------

        reranked_results = reranker.rerank(
            query=rewritten_query,
            documents=candidates,
            top_k=request.top_k
        )

        # --------------------------------------------------
        # STEP 8: FILTER IRRELEVANT RESULTS
        # --------------------------------------------------

        relevant_results = relevance_checker.filter_relevant(
            reranked_results
        )

        if not relevant_results:

            answer = (
                "The provided documents do not contain "
                "sufficient relevant information to answer this question."
            )

            conversation_service.save_message(
                conversation_id=conversation_id,
                role="assistant",
                content=answer,
                sources=[]
            )

            return {
                "query": request.query,
                "rewritten_query": rewritten_query,
                "conversation_id": str(conversation_id),
                "answer": answer,
                "llm_provider": None,
                "total_sources": 0,
                "sources": [],
                "citation_validation": {
                    "valid": True,
                    "valid_citations": [],
                    "invalid_citations": []
                }
            }

        # --------------------------------------------------
        # STEP 9: BUILD CONTEXT
        # --------------------------------------------------

        context = context_builder.build_context(
            relevant_results
        )

        # --------------------------------------------------
        # STEP 10: GENERATE ANSWER USING LCEL
        # --------------------------------------------------

        conversation_history = memory_service.format_history(history)

        answer = rag_answer_chain.invoke(
            query=rewritten_query,
            context=context,
            history=conversation_history
        )

        # --------------------------------------------------
        # STEP 11: PREPARE SOURCE METADATA
        # --------------------------------------------------

        sources = []

        for index, result in enumerate(relevant_results, start=1):

            sources.append({
                "source": f"Source {index}",
                "document_name": result["document_name"],
                "page_number": result["page_number"],
                "chunk_id": result["chunk_id"]
            })

        # --------------------------------------------------
        # STEP 12: VALIDATE CITATIONS
        # --------------------------------------------------

        citation_result = citation_validator.validate(
            answer=answer,
            sources=sources
        )

        # --------------------------------------------------
        # STEP 13: SAVE ASSISTANT RESPONSE
        # --------------------------------------------------

        conversation_service.save_message(
            conversation_id=conversation_id,
            role="assistant",
            content=answer,
            sources=sources
        )

        # --------------------------------------------------
        # STEP 14: RETURN FINAL RESPONSE
        # --------------------------------------------------

        return {
            "query": request.query,
            "rewritten_query": rewritten_query,
            "conversation_id": str(conversation_id),
            "answer": answer,
            "llm_provider": llm_service.last_provider,
            "total_sources": len(sources),
            "sources": sources,
            "citation_validation": citation_result
        }

    except HTTPException:
        raise

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:

        logger.exception("RAG answer generation failed")

        raise HTTPException(
            status_code=502,
            detail="RAG answer generation failed. Check the backend logs."
        )