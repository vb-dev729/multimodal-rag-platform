# ContextIQ — Technical Decisions & Engineering Trade-Offs

This document records the key architectural and algorithmic choices in ContextIQ, along with alternatives, trade-offs, and model memory optimizations observed in the codebase.

> **Benchmarking Scope:** Only the retrieval strategies (Dense vs. Hybrid vs. Hybrid + Cross-Encoder) were formally benchmarked in `evaluation_results.json` and `multimodal_evaluation_results.json`. Alternative frameworks, databases, and embedding models listed below were not formally benchmarked and are included as architectural trade-off comparisons.

---

## 1. Web & Frontend Stack

### 1. FastAPI vs. Flask
- **Problem:** Need a Python backend supporting multipart PDF uploads, Pydantic request validation, dependency-injected auth, and OpenAPI docs.
- **Selected Approach:** FastAPI + Uvicorn + Pydantic v2.
- **Alternatives:** Flask, Django REST Framework.
- **Trade-Offs:** FastAPI provides native `Depends()` injection (used for `get_current_user` and `get_access_token`) and automatic UUID/schema validation out of the box, at the cost of Pydantic learning curve vs. Flask's minimalism.

### 2. React + Vite (JavaScript / JSX)
- **Problem:** Need a responsive SaaS frontend for document uploads, chat, citations, and authenticated image previews.
- **Selected Approach:** React 18 + Vite 6 in plain JavaScript/JSX.
- **Alternatives:** Next.js, TypeScript + React, server-rendered templates.
- **Trade-Offs:** Vite builds fast static bundles without SSR complexity, and plain JSX keeps iteration rapid while avoiding TypeScript build/type-maintenance overhead for this project's scope.

---

## 2. Embeddings & Vector Storage

### 3. Sentence Transformers (`sentence-transformers/all-MiniLM-L6-v2`, 384-dim)
- **Problem:** Need fast, zero-per-token-cost semantic embeddings for both text chunks and image descriptions.
- **Selected Approach:** Local `all-MiniLM-L6-v2` producing 384-dimensional normalized vectors.
- **Alternatives:** OpenAI `text-embedding-3-small` (1536-dim), Gemini `gemini-embedding-001` (used only in RAGAS evaluation), `bge-large` (1024-dim).
- **Trade-Offs:** 384-dim vectors keep PostgreSQL storage, index size, and CPU inference small and fast, trading away some high-dimensional nuance on very specialized jargon.

### 4. Supabase PostgreSQL + `pgvector`
- **Problem:** Need relational metadata (`documents`, `conversations`, `messages`), ACID transactions, and vector similarity search in one place.
- **Selected Approach:** Supabase PostgreSQL with `pgvector` (`Vector(384)`).
- **Alternatives:** Separate vector DB (Pinecone, Qdrant, Chroma) + PostgreSQL.
- **Trade-Offs:** Keeping vectors and relational ownership (`user_id`, `document_id` FKs) in one PostgreSQL database enables single-query `INNER JOIN` tenant filtering (`Document.user_id == user_uuid`) and transactional consistency, avoiding dual-write drift at small-to-medium scale.

---

## 3. Retrieval, Fusion & Reranking

### 5. Dense Retrieval vs. BM25 Sparse Retrieval vs. Hybrid + RRF
- **Problem:** Dense search misses exact keywords/acronyms; BM25 misses synonyms and paraphrases.
- **Selected Approach:** Run both `SemanticSearch` (`pgvector` cosine distance) and `SparseSearch` (`BM25Okapi`) over user-scoped chunks, and merge via Reciprocal Rank Fusion (`rrf_k = 60`).
- **Why RRF:** RRF uses `1 / (60 + rank)` rather than raw scores, avoiding brittle score normalization between cosine similarity (`[0, 1]`) and unbounded BM25 scores.
- **Trade-Off:** `SparseSearch` currently fetches user chunks from PostgreSQL and builds `BM25Okapi` per request, which is simple and strictly user-isolated but scales linearly with a user's chunk count.

### 6. Cross-Encoder Reranking (`cross-encoder/ms-marco-MiniLM-L-6-v2`)
- **Problem:** Bi-encoder embeddings encode query and chunk independently, missing fine-grained token interactions.
- **Selected Approach:** Retrieve `candidate_k = 20` hybrid candidates, then jointly score `(query, text)` pairs with `ms-marco-MiniLM-L-6-v2` down to `top_k = 3`.
- **Trade-Off:** Cross-encoder inference is much slower than bi-encoder dot products, so it is applied only to the top 20 candidates. As shown in `evaluation_results.json`, this improved `nDCG@3` from `0.6051` (Hybrid) / `0.9000` (Dense) to **`0.9262`** and `Recall@3` to **`1.0000`**.

---

## 4. Multimodal & LLM Providers

### 7. Gemini Vision for Captioning & Query-Time Analysis
- **Problem:** PDF diagrams and charts cannot be understood from extracted text alone.
- **Selected Approach:** `ImageCaptionService` generates ingestion-time descriptions (embedded into `pgvector`), and `VisionService` runs query-time Gemini Vision (`gemini-3.5-flash-lite`) on retrieved images with graceful fallback to stored captions.
- **Trade-Off:** Ingestion-time captioning adds Gemini API latency during `/documents/embed`, and query-time Vision adds latency during `/ask`, in exchange for accurate diagram-grounded answers.

### 8. Dual-Provider LLM Strategy (Gemini + Groq)
- **Problem:** Relying on one external LLM API risks outages or `429` rate limits during generation or evaluation.
- **Selected Approach:** `LLMService` uses Gemini (`gemini-3.5-flash-lite`) primary with Groq (`openai/gpt-oss-20b`) fallback; `ragas_evaluator.py` uses Groq primary with Gemini per-metric fallback.
- **Trade-Off:** Requires managing two API keys and accepting minor style/scoring differences when fallback activates.

---

## 5. Security & Evaluation

### 9. Supabase Auth + Least-Privilege `app_user` + PostgreSQL RLS
- **Problem:** Direct SQLAlchemy connections using `postgres` have `rolbypassrls = true`, bypassing RLS.
- **Selected Approach:** Dedicated `app_user` role (`NOBYPASSRLS`, `NOINHERIT`) + `user_session()` / `user_connection()` setting transaction-local `set_config('app.current_user_id', :user_id, true)` + 20 RLS policies + preserved SQLAlchemy `user_id` filters.
- **Trade-Off:** Requires every database path to supply `user_id` (making offline admin scripts separate from runtime `app_user` paths), in exchange for true defense-in-depth isolation.

### 10. Private Supabase Storage (`contextiq-files`)
- **Problem:** Local `backend/storage/extracted_images` does not persist across ephemeral cloud deployments and mixes tenant files on disk.
- **Selected Approach:** Store images in private bucket `contextiq-files` under `<user_uuid>/<document_uuid>/<unique_filename>` using per-request user JWTs and Storage RLS policies; serve via authenticated `GET /images/{image_id}` proxy.
- **Trade-Off:** Proxying bytes through FastAPI adds bandwidth overhead compared to signed URLs, but avoids exposing bucket URLs or requiring a `service_role` key.

### 11. Evaluation Harness (IR Metrics + RAGAS)
- **Selected Approach:** `Precision@K`, `Recall@K`, `MRR`, `nDCG@K` for retrieval; `Faithfulness`, `Answer Relevancy`, `Context Precision`, `Context Recall` via RAGAS for generation.
- **Why Both:** IR metrics deterministically verify ranking without LLM judge noise; RAGAS catches generation hallucinations and context gaps.

---

## 6. Model Loading and Memory Optimization

Inspecting `backend/app/embeddings/embedding_model.py` and `backend/app/embeddings/reranker.py` confirms two intentional memory optimizations:

1. **Shared Embedding Singleton (`@lru_cache(maxsize=1) def get_embedding_model()`):**
   - Previously, instantiating separate `EmbeddingModel()` objects across `EmbeddingService`, `SemanticSearch`, `ImageSearch`, and `ImageEmbeddingService` would load multiple copies of `all-MiniLM-L6-v2` into RAM.
   - `get_embedding_model()` caches a single shared instance in memory across services.
2. **Lazy, Thread-Safe Cross-Encoder Loading (`Reranker._get_model()`):**
   - `Reranker.__init__()` sets `self._model = None` and initializes `self._model_lock = threading.Lock()`.
   - `CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")` is loaded only on the first `rerank()` call using double-checked locking.
   - **Trade-Off:** Startup time and baseline RAM stay lower when `/search/reranked` or `/ask` have not been called yet, at the cost of a one-time cold-start load on the first reranked request.
3. **Device Configuration:** Both `EMBEDDING_DEVICE` and `RERANKER_DEVICE` environment variables allow pinning models to `cpu` or `cuda` without code changes. *(Note: No local RAM profiling logs are stored in the repository, so exact MB figures are not reported as verified measurements here.)*
