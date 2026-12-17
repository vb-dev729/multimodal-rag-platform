import logging
from uuid import UUID

from fastapi import FastAPI, UploadFile, File, HTTPException
from pydantic import BaseModel, Field

from backend.app.ingestion.document_processor import process_pdf

from backend.app.embeddings.embedding_service import EmbeddingService
from backend.app.embeddings.semantic_search import SemanticSearch
from backend.app.embeddings.hybrid_search import HybridSearch
from backend.app.embeddings.reranker import Reranker
from backend.app.embeddings.image_search import ImageSearch

from backend.app.services.document_store import save_document
from backend.app.services.document_service import DocumentService

from backend.app.services.context_builder import ContextBuilder
from backend.app.services.prompt_builder import PromptBuilder
from backend.app.services.llm_service import LLMService
from backend.app.services.rag_chain import RAGAnswerChain
from backend.app.services.relevance_checker import RelevanceChecker
from backend.app.services.citation_validator import CitationValidator

from backend.app.services.conversation_service import ConversationService
from backend.app.services.memory_service import MemoryService
from backend.app.services.query_rewriter import QueryRewriter
from backend.app.services.vision_service import VisionService


logger = logging.getLogger(__name__)


# ==================================================
# FASTAPI APPLICATION
# ==================================================

app = FastAPI(
    title="Multimodal RAG Platform",
    description="AI-powered document intelligence platform",
    version="0.9.0"
)

MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB


# ==================================================
# INITIALIZE SERVICES
# ==================================================

# Text embedding and retrieval
embedding_service = EmbeddingService()

semantic_search = SemanticSearch()
hybrid_search = HybridSearch()
reranker = Reranker()

# Image retrieval
image_search = ImageSearch()

# Direct image understanding
vision_service = VisionService()

# Document management
document_service = DocumentService()

# Context building
context_builder = ContextBuilder()

# LLM and LangChain
prompt_builder = PromptBuilder()
llm_service = LLMService()

rag_answer_chain = RAGAnswerChain(
    prompt_builder=prompt_builder,
    llm_service=llm_service
)

# Relevance and citation validation
relevance_checker = RelevanceChecker(
    min_score=-5.0
)

citation_validator = CitationValidator()

# Conversation memory
conversation_service = ConversationService()
memory_service = MemoryService()
query_rewriter = QueryRewriter()


# ==================================================
# REQUEST MODELS
# ==================================================

class SearchRequest(BaseModel):

    query: str = Field(min_length=1)
    top_k: int = Field(default=3, gt=0)


class RerankSearchRequest(BaseModel):

    query: str = Field(min_length=1)
    top_k: int = Field(default=3, gt=0)
    candidate_k: int = Field(default=20, gt=0)


class ImageSearchRequest(BaseModel):

    query: str = Field(min_length=1)
    top_k: int = Field(default=5, gt=0)
    document_id: UUID | None = None


class AskRequest(BaseModel):

    query: str = Field(min_length=1)

    # Text retrieval
    top_k: int = Field(default=3, gt=0)
    candidate_k: int = Field(default=20, gt=0)

    # Image retrieval
    image_top_k: int = Field(default=3, gt=0)

    # Document-specific retrieval
    document_id: UUID | None = None

    # Conversation memory
    conversation_id: UUID | None = None


# ==================================================
# HOME
# ==================================================

@app.get("/")
def home():

    return {
        "message": "Welcome to Multimodal RAG Platform",
        "status": "Backend is running"
    }


# ==================================================
# HEALTH CHECK
# ==================================================

@app.get("/health")
def health_check():

    return {
        "status": "healthy"
    }


# ==================================================
# PDF EXTRACTION AND CHUNKING
# ==================================================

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

    except HTTPException:
        raise

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    finally:
        await file.close()


# ==================================================
# PDF EMBEDDING GENERATION AND STORAGE
# ==================================================

@app.post("/documents/embed")
async def embed_document(file: UploadFile = File(...)):

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="Filename is missing."
        )

    try:

        # Step 1: Read PDF
        pdf_bytes = await file.read(MAX_FILE_SIZE + 1)

        if len(pdf_bytes) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File size exceeds the 20 MB limit."
            )

        # Step 2: Extract and chunk PDF
        document = process_pdf(
            pdf_bytes=pdf_bytes,
            filename=file.filename
        )

        # Step 3: Generate embeddings
        embedded_chunks = embedding_service.embed_chunks(
            document["chunks"]
        )

        # Step 4: Store document and chunks
        storage_result = save_document(
            filename=document["filename"],
            total_pages=document["total_pages"],
            embedded_chunks=embedded_chunks
        )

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


# ==================================================
# DENSE / SEMANTIC TEXT SEARCH
# ==================================================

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


# ==================================================
# HYBRID TEXT SEARCH
# ==================================================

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


# ==================================================
# HYBRID SEARCH + CROSS-ENCODER RERANKING
# ==================================================

@app.post("/search/reranked")
def search_reranked(request: RerankSearchRequest):

    if request.top_k > request.candidate_k:
        raise HTTPException(
            status_code=400,
            detail="top_k cannot exceed candidate_k."
        )

    try:

        # Step 1: Retrieve candidates
        candidates = hybrid_search.search(
            query=request.query,
            top_k=request.candidate_k
        )

        # Step 2: Rerank candidates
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


# ==================================================
# IMAGE SEMANTIC SEARCH
# ==================================================

@app.post("/search/images")
def image_search_endpoint(request: ImageSearchRequest):

    try:

        results = image_search.search_images(
            query=request.query,
            top_k=request.top_k,
            document_id=(
                str(request.document_id)
                if request.document_id is not None
                else None
            )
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


# ==================================================
# MULTIMODAL RAG QUESTION ANSWERING
#
# 1. Conversation Memory
# 2. Query Rewriting
# 3. Hybrid Text Retrieval
# 4. Cross-Encoder Reranking
# 5. Image Semantic Retrieval
# 6. Gemini Vision Analysis
# 7. Multimodal Context Building
# 8. LangChain LCEL
# 9. Gemini / Groq Answer Generation
# 10. Citation Validation
# 11. Document-Specific Retrieval
# ==================================================

@app.post("/ask")
def ask_question(request: AskRequest):

    # ------------------------------------------
    # REQUEST VALIDATION
    # ------------------------------------------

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

        # ==========================================
        # STEP 1: CREATE OR RETRIEVE CONVERSATION
        # ==========================================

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

        # ==========================================
        # STEP 2: RETRIEVE CONVERSATION HISTORY
        # ==========================================

        history = memory_service.get_conversation_history(
            conversation_id
        )

        # ==========================================
        # STEP 3: SAVE USER MESSAGE
        # ==========================================

        conversation_service.save_message(
            conversation_id=conversation_id,
            role="user",
            content=request.query
        )

        # ==========================================
        # STEP 4: QUERY REWRITING
        # ==========================================

        rewritten_query = query_rewriter.rewrite_query(
            current_query=request.query,
            conversation_history=history
        )

        logger.info("Original query: %s", request.query)
        logger.info("Rewritten query: %s", rewritten_query)

        logger.info(
            "Document filter: %s",
            request.document_id
        )

        # ==========================================
        # STEP 5: HYBRID TEXT RETRIEVAL
        # ==========================================

        text_candidates = hybrid_search.search(
            query=rewritten_query,
            top_k=request.candidate_k,
            document_id=(
                str(request.document_id)
                if request.document_id is not None
                else None
            )
        )

        logger.info(
            "Text candidates retrieved: %s",
            len(text_candidates)
        )

        # ==========================================
        # STEP 6: CROSS-ENCODER RERANKING
        # ==========================================

        if text_candidates:

            reranked_results = reranker.rerank(
                query=rewritten_query,
                documents=text_candidates,
                top_k=request.top_k
            )

            relevant_text_results = (
                relevance_checker.filter_relevant(
                    reranked_results
                )
            )

        else:

            relevant_text_results = []

        logger.info(
            "Relevant text documents: %s",
            len(relevant_text_results)
        )

        # ==========================================
        # STEP 7: IMAGE SEMANTIC RETRIEVAL
        # ==========================================

        image_results = image_search.search_images(
            query=rewritten_query,
            top_k=request.image_top_k,
            document_id=(
                str(request.document_id)
                if request.document_id is not None
                else None
            )
        )

        logger.info(
            "Images retrieved: %s",
            len(image_results)
        )

        # ==========================================
        # STEP 8: DIRECT IMAGE UNDERSTANDING
        # ==========================================

        image_results = vision_service.analyze_images(
            images=image_results,
            query=rewritten_query
        )

        vision_success_count = sum(
            1
            for image in image_results
            if image.get("vision_status") == "success"
        )

        vision_fallback_count = sum(
            1
            for image in image_results
            if image.get("vision_status") == "fallback"
        )

        logger.info(
            "Gemini Vision successful analyses: %s/%s",
            vision_success_count,
            len(image_results)
        )

        logger.info(
            "Gemini Vision fallback images: %s",
            vision_fallback_count
        )

        # ==========================================
        # STEP 9: CHECK RETRIEVAL RESULTS
        # ==========================================

        if not relevant_text_results and not image_results:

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

                "document_id": (
                    str(request.document_id)
                    if request.document_id is not None
                    else None
                ),

                "answer": answer,
                "llm_provider": None,

                "total_sources": 0,
                "text_source_count": 0,
                "image_source_count": 0,

                "vision_success_count": 0,
                "vision_fallback_count": 0,

                "text_sources": [],
                "image_sources": [],
                "sources": [],

                "citation_validation": {
                    "valid": True,
                    "valid_citations": [],
                    "invalid_citations": []
                }
            }

        # ==========================================
        # STEP 10: BUILD MULTIMODAL CONTEXT
        # ==========================================

        context, sources = (
            context_builder.build_multimodal_context(
                text_documents=relevant_text_results,
                image_documents=image_results
            )
        )

        logger.info(
            "Total multimodal sources: %s",
            len(sources)
        )

        # ==========================================
        # STEP 11: FORMAT CONVERSATION HISTORY
        # ==========================================

        conversation_history = memory_service.format_history(
            history
        )

        # ==========================================
        # STEP 12: GENERATE ANSWER USING LCEL
        # ==========================================

        answer = rag_answer_chain.invoke(
            query=rewritten_query,
            context=context,
            history=conversation_history
        )

        # ==========================================
        # STEP 13: SEPARATE TEXT AND IMAGE SOURCES
        # ==========================================

        text_sources = [
            source
            for source in sources
            if source["source_type"] == "text"
        ]

        image_sources = [
            source
            for source in sources
            if source["source_type"] == "image"
        ]

        # ==========================================
        # STEP 14: CITATION VALIDATION
        # ==========================================

        citation_result = citation_validator.validate(
            answer=answer,
            sources=sources
        )

        # ==========================================
        # STEP 15: SAVE ASSISTANT RESPONSE
        # ==========================================

        conversation_service.save_message(
            conversation_id=conversation_id,
            role="assistant",
            content=answer,
            sources=sources
        )

        # ==========================================
        # STEP 16: RETURN FINAL RESPONSE
        # ==========================================

        return {
            "query": request.query,
            "rewritten_query": rewritten_query,
            "conversation_id": str(conversation_id),

            "document_id": (
                str(request.document_id)
                if request.document_id is not None
                else None
            ),

            "answer": answer,

            "llm_provider": llm_service.last_provider,

            "total_sources": len(sources),

            "text_source_count": len(text_sources),
            "image_source_count": len(image_sources),

            "vision_success_count": vision_success_count,
            "vision_fallback_count": vision_fallback_count,

            "text_sources": text_sources,
            "image_sources": image_sources,
            "sources": sources,

            "citation_validation": citation_result
        }

    # ==========================================
    # ERROR HANDLING
    # ==========================================

    except HTTPException:
        raise

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:

        logger.exception(
            "Multimodal RAG answer generation failed"
        )

        raise HTTPException(
            status_code=502,
            detail=(
                "Multimodal RAG answer generation failed. "
                "Check the backend logs."
            )
        )


# ==================================================
# DOCUMENT MANAGEMENT
# ==================================================


# ------------------------------------------
# GET ALL DOCUMENTS
# ------------------------------------------

@app.get("/documents")
def get_all_documents():

    try:

        documents = document_service.get_all_documents()

        return {
            "total_documents": len(documents),
            "documents": documents
        }

    except Exception:

        logger.exception(
            "Failed to retrieve documents"
        )

        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve documents."
        )


# ------------------------------------------
# GET DOCUMENT DETAILS
# ------------------------------------------

@app.get("/documents/{document_id}")
def get_document(document_id: UUID):

    try:

        document = document_service.get_document(
            document_id=document_id
        )

        if not document:

            raise HTTPException(
                status_code=404,
                detail="Document not found."
            )

        return document

    except HTTPException:
        raise

    except Exception:

        logger.exception(
            "Failed to retrieve document"
        )

        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve document."
        )


# ------------------------------------------
# DELETE DOCUMENT
# ------------------------------------------

@app.delete("/documents/{document_id}")
def delete_document(document_id: UUID):

    try:

        result = document_service.delete_document(
            document_id=document_id
        )

        if not result:

            raise HTTPException(
                status_code=404,
                detail="Document not found."
            )

        return result

    except HTTPException:
        raise

    except Exception:

        logger.exception(
            "Failed to delete document"
        )

        raise HTTPException(
            status_code=500,
            detail="Failed to delete document."
        )