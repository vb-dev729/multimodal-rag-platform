import logging
import os
from time import perf_counter
from uuid import UUID

from fastapi import (
    FastAPI,
    UploadFile,
    File,
    HTTPException,
    Depends
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field

from backend.app.ingestion.document_processor import process_pdf
from backend.app.ingestion.image_extractor import extract_images_from_pdf

from backend.app.embeddings.embedding_service import EmbeddingService
from backend.app.embeddings.semantic_search import SemanticSearch
from backend.app.embeddings.hybrid_search import HybridSearch
from backend.app.embeddings.reranker import Reranker
from backend.app.embeddings.image_search import ImageSearch

from backend.app.services.document_store import save_document
from backend.app.services.document_service import DocumentService
from backend.app.services.image_ingestion_service import ImageIngestionService
from backend.app.services.image_store import get_owned_image_data

from backend.app.services.context_builder import ContextBuilder
from backend.app.services.prompt_builder import PromptBuilder
from backend.app.services.llm_service import LLMService
from backend.app.services.rag_chain import RAGAnswerChain
from backend.app.services.relevance_checker import RelevanceChecker
from backend.app.services.citation_validator import CitationValidator
from backend.app.services.citation_grounding_checker import (
    CitationGroundingChecker
)

from backend.app.services.conversation_service import ConversationService
from backend.app.services.memory_service import MemoryService
from backend.app.services.query_rewriter import QueryRewriter
from backend.app.services.query_decomposer import QueryDecomposer
from backend.app.services.multi_query_retrieval import MultiQueryRetrieval
from backend.app.services.vision_service import VisionService

from backend.app.auth_routes import router as auth_router
from backend.app.services.auth_service import get_access_token, get_current_user


logger = logging.getLogger(__name__)


# ==================================================
# FASTAPI APPLICATION
# ==================================================

app = FastAPI(
    title="Multimodal RAG Platform",
    description="AI-powered document intelligence platform",
    version="1.0.0"
)

default_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]
extra_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "").split(",")
    if origin.strip() and origin.strip() != "*"
]
allowed_origins = list(dict.fromkeys([*default_origins, *extra_origins]))

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth_router)

MAX_FILE_SIZE = 20 * 1024 * 1024


# ==================================================
# INITIALIZE SERVICES
# ==================================================

embedding_service = EmbeddingService()

semantic_search = SemanticSearch()
hybrid_search = HybridSearch()
reranker = Reranker()

image_search = ImageSearch()
image_ingestion_service = ImageIngestionService()
vision_service = VisionService()

document_service = DocumentService()
context_builder = ContextBuilder()

prompt_builder = PromptBuilder()
llm_service = LLMService()

rag_answer_chain = RAGAnswerChain(
    prompt_builder=prompt_builder,
    llm_service=llm_service
)

relevance_checker = RelevanceChecker(
    min_score=-5.0
)

citation_validator = CitationValidator()

citation_grounding_checker = CitationGroundingChecker(
    llm_service=llm_service
)

conversation_service = ConversationService()
memory_service = MemoryService()
query_rewriter = QueryRewriter()

query_decomposer = QueryDecomposer(
    max_subqueries=3
)

multi_query_retrieval = MultiQueryRetrieval(
    rrf_k=60
)


# ==================================================
# REQUEST MODELS
# ==================================================

class SearchRequest(BaseModel):
    query: str = Field(min_length=1)
    top_k: int = Field(default=3, gt=0)
    document_id: UUID | None = None


class RerankSearchRequest(BaseModel):
    query: str = Field(min_length=1)
    top_k: int = Field(default=3, gt=0)
    candidate_k: int = Field(default=20, gt=0)
    document_id: UUID | None = None


class ImageSearchRequest(BaseModel):
    query: str = Field(min_length=1)
    top_k: int = Field(default=5, gt=0)
    document_id: UUID | None = None


class AskRequest(BaseModel):
    query: str = Field(min_length=1)

    top_k: int = Field(default=3, gt=0)
    candidate_k: int = Field(default=20, gt=0)

    image_top_k: int = Field(default=3, gt=0)

    document_id: UUID | None = None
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
async def extract_document(
    file: UploadFile = File(...),
    current_user=Depends(get_current_user)
):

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
# MULTIMODAL DOCUMENT INGESTION
# ==================================================

@app.post("/documents/embed")
async def embed_document(
    file: UploadFile = File(...),
    current_user=Depends(get_current_user),
    access_token: str = Depends(get_access_token)
):

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="Filename is missing."
        )

    try:

        # STEP 1: Read PDF

        pdf_bytes = await file.read(MAX_FILE_SIZE + 1)

        if len(pdf_bytes) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File size exceeds the 20 MB limit."
            )

        # STEP 2: Extract and chunk PDF text

        document = process_pdf(
            pdf_bytes=pdf_bytes,
            filename=file.filename
        )

        # STEP 3: Generate text embeddings

        embedded_chunks = embedding_service.embed_chunks(
            document["chunks"]
        )

        # STEP 4: Store document and text chunks
        # Associate the document with the authenticated user.

        storage_result = save_document(
            filename=document["filename"],
            total_pages=document["total_pages"],
            embedded_chunks=embedded_chunks,
            user_id=current_user.id
        )

        document_id = storage_result["document_id"]

        # STEP 5: Extract images

        extracted_images = []
        image_ingestion_result = None
        image_ingestion_error = None

        try:

            extracted_images = extract_images_from_pdf(
                pdf_bytes=pdf_bytes,
                filename=file.filename
            )

            logger.info(
                "Images extracted from PDF: %s",
                len(extracted_images)
            )

            # STEP 6: Caption, embed and store images

            if extracted_images:

                image_ingestion_result = (
                    image_ingestion_service.process_images(
                        document_id=document_id,
                        images=extracted_images,
                        user_id=current_user.id,
                        access_token=access_token
                    )
                )

            else:

                image_ingestion_result = {
                    "document_id": document_id,
                    "total_images": 0,
                    "status": "no_images_to_process"
                }

        except Exception as error:

            logger.exception(
                "Image ingestion failed for document %s",
                document_id
            )

            image_ingestion_error = str(error)

        images_stored = (
            image_ingestion_result.get("total_images", 0)
            if image_ingestion_result
            else 0
        )

        # STEP 7: Return result

        return {
            "filename": document["filename"],
            "document_id": document_id,
            "total_pages": document["total_pages"],
            "total_chunks": len(embedded_chunks),

            "embedding_dimension": (
                embedding_service.embedding_model
                .get_embedding_dimension()
            ),

            "total_images_extracted": len(extracted_images),
            "total_images_stored": images_stored,

            "database_storage": storage_result,
            "image_ingestion": image_ingestion_result,
            "image_ingestion_error": image_ingestion_error,

            "status": (
                "multimodal_ingestion_completed"
                if image_ingestion_error is None
                else "text_ingestion_completed_image_ingestion_failed"
            )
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
def semantic_search_endpoint(
    request: SearchRequest,
    current_user=Depends(get_current_user)
):

    try:

        results = semantic_search.search(
            query=request.query,
            top_k=request.top_k,
            document_id=(
                str(request.document_id)
                if request.document_id is not None
                else None
            ),
            user_id=current_user.id
        )

        return {
            "query": request.query,
            "document_id": (
                str(request.document_id)
                if request.document_id is not None
                else None
            ),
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
def hybrid_search_endpoint(
    request: SearchRequest,
    current_user=Depends(get_current_user)
):

    try:

        results = hybrid_search.search(
            query=request.query,
            top_k=request.top_k,
            document_id=(
                str(request.document_id)
                if request.document_id is not None
                else None
            ),
            user_id=current_user.id
        )

        return {
            "query": request.query,
            "document_id": (
                str(request.document_id)
                if request.document_id is not None
                else None
            ),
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
def search_reranked(
    request: RerankSearchRequest,
    current_user=Depends(get_current_user)
):

    if request.top_k > request.candidate_k:
        raise HTTPException(
            status_code=400,
            detail="top_k cannot exceed candidate_k."
        )

    try:

        candidates = hybrid_search.search(
            query=request.query,
            top_k=request.candidate_k,
            document_id=(
                str(request.document_id)
                if request.document_id is not None
                else None
            ),
            user_id=current_user.id
        )

        results = reranker.rerank(
            query=request.query,
            documents=candidates,
            top_k=request.top_k
        )

        return {
            "query": request.query,
            "document_id": (
                str(request.document_id)
                if request.document_id is not None
                else None
            ),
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
def image_search_endpoint(
    request: ImageSearchRequest,
    current_user=Depends(get_current_user)
):

    try:

        results = image_search.search_images(
            query=request.query,
            top_k=request.top_k,
            document_id=(
                str(request.document_id)
                if request.document_id is not None
                else None
            ),
            user_id=current_user.id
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
# ==================================================

@app.post("/ask")
def ask_question(
    request: AskRequest,
    current_user=Depends(get_current_user),
    access_token: str = Depends(get_access_token)
):

    # ==========================================
    # REQUEST VALIDATION
    # ==========================================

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

    # ==========================================
    # LATENCY PROFILING
    # ==========================================

    total_start = perf_counter()

    stage_timings = {}

    def record_timing(stage_name, start_time):

        elapsed = (perf_counter() - start_time) * 1000

        stage_timings[stage_name] = round(
            stage_timings.get(stage_name, 0.0) + elapsed,
            2
        )

    def get_latency_report():

        total_time = (perf_counter() - total_start) * 1000

        timings = {
            name: round(value, 2)
            for name, value in stage_timings.items()
        }

        percentages = {
            name: round((value / total_time) * 100, 2)
            if total_time > 0 else 0.0
            for name, value in timings.items()
        }

        return {
            "total_time_ms": round(total_time, 2),
            "total_time_seconds": round(total_time / 1000, 2),
            "stage_timings_ms": timings,
            "stage_percentages": percentages
        }

    # ==========================================
    # DETAILED RETRIEVAL TIMINGS
    # ==========================================

    retrieval_timings = {
        "dense_retrieval_ms": 0.0,
        "sparse_retrieval_ms": 0.0,
        "rrf_merging_ms": 0.0,
        "sorting_ms": 0.0,
        "hybrid_total_ms": 0.0,

        "dense_breakdown": {},
        "sparse_breakdown": {}
    }

    def collect_retrieval_timings():

        current = getattr(
            hybrid_search,
            "last_timings_ms",
            {}
        ) or {}

        retrieval_timings["dense_retrieval_ms"] += (
            current.get("dense_retrieval_ms", 0.0)
        )

        retrieval_timings["sparse_retrieval_ms"] += (
            current.get("sparse_retrieval_ms", 0.0)
        )

        retrieval_timings["rrf_merging_ms"] += (
            current.get("rrf_merging_ms", 0.0)
        )

        retrieval_timings["sorting_ms"] += (
            current.get("sorting_ms", 0.0)
        )

        retrieval_timings["hybrid_total_ms"] += (
            current.get("total_ms", 0.0)
        )

        for key, value in current.get(
            "dense_breakdown", {}
        ).items():

            retrieval_timings["dense_breakdown"][key] = (
                retrieval_timings["dense_breakdown"].get(key, 0.0)
                + value
            )

        for key, value in current.get(
            "sparse_breakdown", {}
        ).items():

            retrieval_timings["sparse_breakdown"][key] = (
                retrieval_timings["sparse_breakdown"].get(key, 0.0)
                + value
            )

    try:

        # ==========================================
        # STEP 1: CREATE OR RETRIEVE CONVERSATION
        # ==========================================

        stage_start = perf_counter()

        if request.conversation_id is None:

            conversation = conversation_service.create_conversation(
                user_id=current_user.id
            )

            conversation_id = conversation["id"]

        else:

            conversation_id = request.conversation_id

            conversation = conversation_service.get_conversation(
                conversation_id=conversation_id,
                user_id=current_user.id
            )

            if not conversation:
                raise HTTPException(
                    status_code=404,
                    detail="Conversation not found."
                )

        record_timing("conversation_setup", stage_start)

        # ==========================================
        # STEP 2: RETRIEVE CONVERSATION HISTORY
        # ==========================================

        stage_start = perf_counter()

        history = memory_service.get_conversation_history(
            conversation_id=conversation_id,
            user_id=current_user.id
        )

        record_timing(
            "conversation_history_retrieval",
            stage_start
        )

        # ==========================================
        # STEP 3: SAVE USER MESSAGE
        # ==========================================

        stage_start = perf_counter()

        conversation_service.save_message(
            conversation_id=conversation_id,
            user_id=current_user.id,
            role="user",
            content=request.query
        )

        record_timing(
            "user_message_storage",
            stage_start
        )

        # ==========================================
        # STEP 4: QUERY REWRITING
        # ==========================================

        stage_start = perf_counter()

        rewritten_query = query_rewriter.rewrite_query(
            current_query=request.query,
            conversation_history=history
        )

        record_timing("query_rewriting", stage_start)

        logger.info("Original query: %s", request.query)
        logger.info("Rewritten query: %s", rewritten_query)

        logger.info(
            "Document filter: %s",
            request.document_id
        )

        # ==========================================
        # STEP 5: QUERY DECOMPOSITION
        # ==========================================

        stage_start = perf_counter()

        subqueries = query_decomposer.decompose_query(
            rewritten_query
        )

        record_timing("query_decomposition", stage_start)

        logger.info(
            "Generated subqueries: %s",
            subqueries
        )

        # ==========================================
        # STEP 6: MULTI-QUERY HYBRID RETRIEVAL
        # ==========================================

        ranked_results = []

        for index, subquery in enumerate(subqueries, start=1):

            logger.info(
                "Processing subquery %s: %s",
                index,
                subquery
            )

            stage_start = perf_counter()

            candidates = hybrid_search.search(
                query=subquery,
                top_k=request.candidate_k,
                document_id=(
                    str(request.document_id)
                    if request.document_id is not None
                    else None
                ),
                user_id=current_user.id
            )

            record_timing("hybrid_retrieval", stage_start)

            collect_retrieval_timings()

            logger.info(
                "Candidates retrieved for subquery %s: %s",
                index,
                len(candidates)
            )

            if not candidates:
                continue

            # ======================================
            # STEP 7: CROSS-ENCODER RERANKING
            # ======================================

            stage_start = perf_counter()

            reranked_results = reranker.rerank(
                query=subquery,
                documents=candidates,
                top_k=request.top_k
            )

            record_timing(
                "cross_encoder_reranking",
                stage_start
            )

            # ======================================
            # STEP 8: RELEVANCE FILTERING
            # ======================================

            stage_start = perf_counter()

            relevant_results = relevance_checker.filter_relevant(
                reranked_results
            )

            record_timing(
                "relevance_filtering",
                stage_start
            )

            logger.info(
                "Relevant results for subquery %s: %s",
                index,
                len(relevant_results)
            )

            if relevant_results:
                ranked_results.append(relevant_results)

        # ==========================================
        # STEP 9: MERGE RESULTS USING RRF
        # ==========================================

        stage_start = perf_counter()

        merged_results = multi_query_retrieval.merge_ranked_results(
            ranked_results
        )

        record_timing("rrf_merging", stage_start)

        relevant_text_results = merged_results

        logger.info(
            "Total unique text chunks after RRF: %s",
            len(relevant_text_results)
        )

        # ==========================================
        # STEP 10: IMAGE SEMANTIC RETRIEVAL
        # ==========================================

        stage_start = perf_counter()

        image_results = image_search.search_images(
            query=rewritten_query,
            top_k=request.image_top_k,
            document_id=(
                str(request.document_id)
                if request.document_id is not None
                else None
            ),
            user_id=current_user.id
        )

        record_timing("image_retrieval", stage_start)

        logger.info(
            "Images retrieved: %s",
            len(image_results)
        )

        # ==========================================
        # STEP 11: DIRECT IMAGE UNDERSTANDING
        # ==========================================

        stage_start = perf_counter()

        image_results = vision_service.analyze_images(
            images=image_results,
            query=rewritten_query,
            access_token=access_token
        )

        record_timing("vision_analysis", stage_start)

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
        # STEP 12: CHECK RETRIEVAL RESULTS
        # ==========================================

        if not relevant_text_results and not image_results:

            answer = (
                "The provided documents do not contain "
                "sufficient information to answer this question."
            )

            stage_start = perf_counter()

            conversation_service.save_message(
                conversation_id=conversation_id,
                user_id=current_user.id,
                role="assistant",
                content=answer,
                sources=[]
            )

            record_timing(
                "assistant_message_storage",
                stage_start
            )

            return {
                "query": request.query,
                "rewritten_query": rewritten_query,
                "subqueries": subqueries,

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
                },

                "citation_grounding": {
                    "overall_status": "not_applicable",
                    "total_claims": 0,
                    "supported_claims": 0,
                    "partially_supported_claims": 0,
                    "unsupported_claims": 0,
                    "claim_verifications": []
                },

                "retrieval_timings": retrieval_timings,
                "latency": get_latency_report()
            }

        # ==========================================
        # STEP 13: BUILD MULTIMODAL CONTEXT
        # ==========================================

        stage_start = perf_counter()

        context, sources = context_builder.build_multimodal_context(
            text_documents=relevant_text_results,
            image_documents=image_results
        )

        record_timing("context_building", stage_start)

        logger.info(
            "Total multimodal sources: %s",
            len(sources)
        )

        # ==========================================
        # STEP 14: FORMAT CONVERSATION HISTORY
        # ==========================================

        conversation_history = memory_service.format_history(
            history
        )

        # ==========================================
        # STEP 15: GENERATE ANSWER USING LCEL
        # ==========================================

        stage_start = perf_counter()

        answer = rag_answer_chain.invoke(
            query=rewritten_query,
            context=context,
            history=conversation_history
        )

        record_timing("answer_generation", stage_start)

        # Capture provider immediately after answer generation.

        answer_provider = llm_service.last_provider

        # ==========================================
        # STEP 16: SEPARATE TEXT AND IMAGE SOURCES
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
        # STEP 17: STRUCTURAL CITATION VALIDATION
        # ==========================================

        stage_start = perf_counter()

        citation_result = citation_validator.validate(
            answer=answer,
            sources=sources
        )

        record_timing("citation_validation", stage_start)

        logger.info(
            "Citation validation: %s",
            citation_result
        )

        # ==========================================
        # STEP 18: CITATION GROUNDING VERIFICATION
        # ==========================================

        stage_start = perf_counter()

        try:

            grounding_result = citation_grounding_checker.verify(
                answer=answer,
                context=context
            )

            logger.info(
                "Citation grounding status: %s",
                grounding_result.get("overall_status")
            )

        except Exception:

            logger.exception(
                "Citation grounding verification failed"
            )

            grounding_result = {
                "overall_status": "verification_failed",
                "error": (
                    "Citation grounding verification "
                    "could not be completed."
                )
            }

        finally:

            record_timing(
                "citation_grounding_verification",
                stage_start
            )

        # ==========================================
        # STEP 19: SAVE ASSISTANT RESPONSE
        # ==========================================

        stage_start = perf_counter()

        conversation_service.save_message(
            conversation_id=conversation_id,
            user_id=current_user.id,
            role="assistant",
            content=answer,
            sources=sources
        )

        record_timing(
            "assistant_message_storage",
            stage_start
        )

        # ==========================================
        # STEP 20: FINAL LATENCY REPORT
        # ==========================================

        latency_report = get_latency_report()

        logger.info(
            "RAG latency report: %s",
            latency_report
        )

        logger.info(
            "Detailed retrieval timings: %s",
            retrieval_timings
        )

        # ==========================================
        # STEP 21: FINAL RESPONSE
        # ==========================================

        return {

            "query": request.query,
            "rewritten_query": rewritten_query,
            "subqueries": subqueries,

            "conversation_id": str(conversation_id),

            "document_id": (
                str(request.document_id)
                if request.document_id is not None
                else None
            ),

            "answer": answer,

            "llm_provider": answer_provider,

            "total_sources": len(sources),

            "text_source_count": len(text_sources),
            "image_source_count": len(image_sources),

            "vision_success_count": vision_success_count,
            "vision_fallback_count": vision_fallback_count,

            "text_sources": text_sources,
            "image_sources": image_sources,
            "sources": sources,

            "citation_validation": citation_result,
            "citation_grounding": grounding_result,

            "retrieval_timings": retrieval_timings,

            "latency": latency_report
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
def get_all_documents(
    current_user=Depends(get_current_user)
):

    try:

        documents = document_service.get_all_documents(
            user_id=current_user.id
        )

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
def get_document(
    document_id: UUID,
    current_user=Depends(get_current_user)
):

    try:

        document = document_service.get_document(
            document_id=document_id,
            user_id=current_user.id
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
def delete_document(
    document_id: UUID,
    current_user=Depends(get_current_user),
    access_token: str = Depends(get_access_token)
):

    try:

        result = document_service.delete_document(
            document_id=document_id,
            user_id=current_user.id,
            access_token=access_token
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


# ==================================================
# CONVERSATION HISTORY
# ==================================================

@app.get("/conversations")
def list_conversations(
    current_user=Depends(get_current_user)
):

    try:
        conversations = conversation_service.list_conversations(
            user_id=current_user.id
        )
        return {
            "total_conversations": len(conversations),
            "conversations": conversations
        }
    except Exception:
        logger.exception("Failed to list conversations")
        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve conversations."
        )


@app.get("/conversations/{conversation_id}/messages")
def get_conversation_messages(
    conversation_id: UUID,
    current_user=Depends(get_current_user)
):

    try:
        conversation = conversation_service.get_conversation(
            conversation_id=conversation_id,
            user_id=current_user.id
        )
        if not conversation:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found."
            )

        messages = conversation_service.get_messages(
            conversation_id=conversation_id,
            user_id=current_user.id,
            limit=100
        )

        return {
            "conversation": conversation,
            "total_messages": len(messages),
            "messages": messages
        }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to retrieve conversation messages")
        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve conversation messages."
        )


@app.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: UUID,
    current_user=Depends(get_current_user)
):

    try:
        deleted = conversation_service.delete_conversation(
            conversation_id=conversation_id,
            user_id=current_user.id
        )
        if not deleted:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found."
            )

        return {
            "conversation_id": str(conversation_id),
            "status": "deleted_successfully"
        }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to delete conversation")
        raise HTTPException(
            status_code=500,
            detail="Failed to delete conversation."
        )


# ==================================================
# SECURE IMAGE SERVING
# ==================================================

@app.get("/images/{image_id}")
def get_image(
    image_id: UUID,
    current_user=Depends(get_current_user),
    access_token: str = Depends(get_access_token)
):

    try:
        image_info = get_owned_image_data(
            image_id=image_id,
            user_id=current_user.id,
            access_token=access_token
        )
        if not image_info:
            raise HTTPException(
                status_code=404,
                detail="Image not found."
            )

        image_bytes, media_type = image_info
        return Response(
            content=image_bytes,
            media_type=media_type
        )
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to serve image")
        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve image."
        )