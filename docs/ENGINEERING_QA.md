# ContextIQ — Interview Preparation Guide

> **ContextIQ:** Production-Grade Multimodal RAG & Document Intelligence Platform with an Evaluation Harness  
> **Tagline:** *Every Answer, Backed by Context.*

---

## A. Project Pitch

### 30-Second Pitch
"I built **ContextIQ**, a multi-tenant Multimodal RAG Document Intelligence platform using FastAPI, React, and Supabase PostgreSQL with `pgvector`. Beyond basic text search, it extracts and captions PDF diagrams using Gemini Vision, combines dense `pgvector` and BM25 search with Reciprocal Rank Fusion and Cross-Encoder reranking, enforces defense-in-depth Row-Level Security, and includes an independent evaluation harness using IR metrics and RAGAS."

### 60-Second Pitch
"**ContextIQ** solves two major gaps in typical RAG apps: missing visual evidence in PDFs and unmeasured answer quality. When a user uploads a PDF, the backend chunks text with overlap (`1500/200`), generates 384-dim `all-MiniLM-L6-v2` embeddings, extracts embedded images to temporary storage, captions them with Gemini Vision, and uploads them to a private Supabase Storage bucket (`contextiq-files`). At query time, `/ask` rewrites and decomposes the question, runs hybrid dense + BM25 search fused with RRF, reranks candidates with `ms-marco-MiniLM-L-6-v2`, analyzes relevant images with Gemini Vision, and validates citations. For reliability, `LLMService` falls back from Gemini to Groq, and our evaluation harness independently benchmarks retrieval (`nDCG@3 = 0.9262`, `Recall@3 = 1.0000`) and RAGAS quality (`Faithfulness = 1.0000`, `Answer Relevancy = 0.9307`)."

### 3-Minute Technical Walkthrough
1. **Problem & Goals:** Text-only RAG misses diagrams/charts, single-retriever pipelines struggle with either keywords or semantics, and without evaluation or tenant isolation, systems hallucinate or leak data.
2. **Ingestion & Storage:** `pymupdf` extracts text and images; text is cleaned and chunked (`1500` chars, `200` overlap); `all-MiniLM-L6-v2` embeds text and image captions; images are uploaded to private Supabase Storage under `<user_uuid>/<document_uuid>/<unique_filename>` and temp files are cleaned in `finally`.
3. **Retrieval & Generation (`/ask`):** Loads bounded conversation memory (`10` msgs / `8000` chars), rewrites and decomposes queries (up to `3` subqueries), runs `pgvector` cosine search + `BM25Okapi` fused via RRF (`rrf_k=60`), reranks top `20` candidates with `ms-marco-MiniLM-L-6-v2`, retrieves images and runs Gemini Vision, generates an answer via LCEL (`Gemini` primary → `Groq` fallback), and validates citations + claim grounding.
4. **Security:** Supabase JWT auth → FastAPI `Depends(get_current_user)` → SQLAlchemy `user_session()` / `user_connection()` setting transaction-local `set_config('app.current_user_id', uid, true)` under least-privilege `app_user` (`NOBYPASSRLS`) + explicit SQL `user_id` filters + private Storage RLS policies.
5. **Evaluation Harness:** Independently benchmarks text retrieval (`K=3`), multimodal retrieval (`K=5`), and RAGAS (`Faithfulness`, `Answer Relevancy`, `Context Precision`, `Context Recall`) with Groq primary and Gemini per-metric fallback.

---

## B. How to Walk an Interviewer Through the Architecture

Draw four vertical layers on the whiteboard:
1. **Client (React + Vite):** Axios attaches Bearer JWT; `Chat.jsx` renders Markdown + GFM, expandable `[Source N]` cards, and fetches `/images/{image_id}` as an authenticated `Blob`.
2. **API & Security (FastAPI):** `get_current_user` verifies JWT with Supabase Auth; `user_session` / `user_connection` binds transaction-local `app.current_user_id`.
3. **AI & Retrieval Core:** `EmbeddingModel` singleton + `SemanticSearch` (`pgvector`) + `SparseSearch` (`BM25`) + `Reranker` (lazy `CrossEncoder`) + `VisionService` + `LLMService` (Gemini/Groq).
4. **Data & Evaluation:** 5 RLS-protected PostgreSQL tables + private `contextiq-files` Storage bucket + offline evaluation scripts (`evaluate_retrieval.py`, `evaluate_multimodal.py`, `ragas_evaluator.py`).

---

## C. 32 Technical Questions & Model Answers

1. **What is RAG and why use it instead of fine-tuning?**  
   RAG retrieves up-to-date, user-specific evidence at query time and injects it into the prompt, avoiding expensive retraining and enabling verifiable source citations and instant document deletion.
2. **Why `sentence-transformers/all-MiniLM-L6-v2` (384-dim)?**  
   It runs locally on CPU with low memory and zero API embedding cost, while 384-dim vectors keep `pgvector` storage and similarity queries fast.
3. **Why use `pgvector` inside PostgreSQL instead of a separate vector DB?**  
   Storing vectors alongside `documents` and `user_id` allows single-query transactional `INNER JOIN` ownership filtering and `ON DELETE CASCADE` cleanup without syncing two databases.
4. **Why chunk at `1500` characters with `200` overlap?**  
   1500 characters balances semantic coherence with context budget, while 200-character overlap prevents splitting definitions or sentences across chunk boundaries.
5. **What is the trade-off of larger vs. smaller chunk overlap?**  
   Higher overlap improves boundary recall but increases chunk count, storage size, and duplicate text in top-$K$ results.
6. **How does semantic search work in ContextIQ?**  
   `SemanticSearch` encodes the query with `all-MiniLM-L6-v2` (normalized) and orders `DocumentChunk.embedding.cosine_distance(query_embedding)` in PostgreSQL after filtering by `Document.user_id`.
7. **How does BM25 (`SparseSearch`) complement dense search?**  
   BM25 matches exact tokens (`\b[a-z0-9]+\b`), acronyms, and rare identifiers where dense embeddings can smooth over exact lexical matches.
8. **Why use Reciprocal Rank Fusion (RRF) instead of averaging raw scores?**  
   Cosine similarity (`[0, 1]`) and BM25 scores have incompatible scales. RRF (`1 / (60 + rank)`) is rank-based and hyperparameter-light.
9. **What is the difference between a Bi-Encoder and a Cross-Encoder?**  
   A Bi-Encoder embeds query and document separately (fast, indexable in `pgvector`), while a Cross-Encoder (`ms-marco-MiniLM-L-6-v2`) processes `(query, text)` jointly through self-attention (much more accurate, slower, used only on `candidate_k=20`).
10. **Why did Hybrid + Cross-Encoder beat both Dense and Hybrid alone in your text benchmark?**  
    Pure RRF dropped `Recall@3` to `0.7000` due to BM25 noise on short queries, but feeding `candidate_k=20` hybrid results into the Cross-Encoder recovered `Recall@3 = 1.0000` and pushed `nDCG@3` to `0.9262`.
11. **How does ContextIQ handle multimodal PDFs?**  
    It extracts embedded images with `pymupdf`, captions them with Gemini Vision, embeds the captions into `pgvector`, and runs query-time Gemini Vision (`VisionService`) on retrieved images.
12. **Why store both ingestion captions and run query-time Vision analysis?**  
    Ingestion captions enable fast vector search over images, while query-time Vision inspects the actual image pixels specifically for the user's question (falling back to the caption if Vision fails).
13. **How are text and image retrieval evaluated in `evaluate_multimodal.py`?**  
    Each modality is evaluated with `Precision@5`, `Recall@5`, `MRR`, and `nDCG@5` against its own ground-truth IDs, and combined performance uses union-based `combined_precision` (`0.1700`) and `combined_recall` (`0.9667`).
14. **Why is there no unified MRR or nDCG across text and image results?**  
    Because text chunks and images come from separate retrievers with uncalibrated score spaces, there is no single unified ranking order.
15. **What is RAGAS and what four metrics do you measure?**  
    RAGAS is an LLM-as-a-judge framework measuring **Faithfulness** (`1.0000`), **Answer Relevancy** (`0.9307`), **Context Precision** (`1.0000`), and **Context Recall** (`1.0000`).
16. **How do Faithfulness and Context Recall differ?**  
    Faithfulness checks if the answer sticks to retrieved context (no hallucination); Context Recall checks if retrieved context contains all facts from the reference answer.
17. **What are the limitations of LLM-as-a-judge metrics?**  
    Scores depend on judge prompt sensitivity, model version, and small dataset size (10 queries), so they indicate directional quality rather than universal guarantees.
18. **How does ground-truth dataset creation work?**  
    `dataset.json` pairs queries with verified `relevant_chunk_ids` and `reference_answer`; `multimodal_dataset.json` adds `relevant_image_ids` and `document_id`.
19. **How does `LLMService` handle primary/fallback providers?**  
    It tries Gemini (`gemini-3.5-flash-lite`) up to 2 attempts on retryable errors (`408/409/429/5xx`), then falls back to Groq (`openai/gpt-oss-20b`) for up to 2 attempts, recording `last_provider`.
20. **How does `ragas_evaluator.py` differ from `LLMService` in fallback order?**  
    `ragas_evaluator.py` uses **Groq** (`openai/gpt-oss-20b`) as primary evaluator and **Gemini** (`gemini-3.5-flash-lite`) as per-metric fallback, saving `ragas_checkpoint.json` atomically after each metric.
21. **Was Gemini fallback triggered in `ragas_results.json`?**  
    No—Groq completed 10/10 on all 4 metrics (`gemini: 0`), so Gemini evaluator fallback is implemented in code but unverified in that live run.
22. **How does JWT authentication work in FastAPI?**  
    `HTTPBearer(auto_error=False)` extracts the Bearer token, `AuthService.verify_token()` validates it via `supabase.auth.get_user()`, and missing/invalid/expired tokens return `401`.
23. **Why wasn't Supabase RLS alone protecting SQLAlchemy queries?**  
    SQLAlchemy originally connected as `postgres`, which has `rolbypassrls = true`. PostgreSQL skips RLS policies for roles with `BYPASSRLS`.
24. **How did you make PostgreSQL RLS actually enforce isolation for SQLAlchemy?**  
    Created least-privilege `app_user` (`NOBYPASSRLS`, `NOINHERIT`), added 20 RLS policies, and wrapped DB access in `user_session()`/`user_connection()` calling `set_config('app.current_user_id', :uid, true)`.
25. **Why `set_config(..., true)` (transaction-local) instead of session-level `SET`?**  
    With SQLAlchemy connection pooling, session-level variables can leak to the next user's request on a reused connection. `is_local = true` automatically clears on `COMMIT` or `ROLLBACK`.
26. **Why keep SQL `user_id` filters if RLS is enabled?**  
    Defense in depth: if RLS is ever misconfigured or a query runs under a privileged role, application-level filters still block cross-tenant access (and vice versa).
27. **How is `image_store.py` protected against IDOR?**  
    `save_images()` verifies `Document.id == document_uuid AND Document.user_id == user_uuid` before upserting, and `get_owned_image_data()` joins `Document` and requires `document_id IS NOT NULL` + `Document.user_id == user_uuid`.
28. **Why proxy images through `GET /images/{image_id}` instead of public bucket URLs?**  
    `contextiq-files` is private (`public = false`). Proxying verifies JWT + DB ownership, never exposes Storage URLs or a `service_role` key to the browser, and lets the frontend fetch via Axios `Blob`.
29. **How does `EmbeddingModel` avoid loading duplicate weights in memory?**  
    `@lru_cache(maxsize=1) def get_embedding_model()` provides a single shared instance across all services.
30. **How does `Reranker` optimize startup memory and thread safety?**  
    It lazy-loads `CrossEncoder` on the first `rerank()` call using double-checked locking with `threading.Lock()`.
31. **How does `ConversationService.save_message()` prevent unauthorized message insertion?**  
    It uses an atomic `INSERT INTO messages ... SELECT ... FROM conversations WHERE id = :conversation_id AND user_id = :user_id`, raising `ValueError` if zero rows match.
32. **How does `DocumentService.delete_document()` handle DB and Storage consistency?**  
    It collects image keys, deletes `DocumentImage`, `DocumentChunk`, and `Document` inside one committed DB transaction, then removes matching `<user_uuid>/<document_id>/` objects from Supabase Storage (logging partial failures without failing the DB delete).

---

## D. Engineering Challenges & Solutions (From Project History)

1. **Challenge: `ObjectDeletedError` after switching to `app_user` + RLS**
   - **Problem:** `save_document()` accessed `document.id` after `session.commit()`.
   - **Why it occurred:** SQLAlchemy expires ORM attributes on commit, and transaction-local `set_config(..., true)` cleared at commit—so lazy-loading `document.id` ran a `SELECT` without RLS context and saw 0 rows.
   - **Solution:** Captured `document_uuid = document.id` after `session.flush()` before `session.commit()`.
2. **Challenge: `FATAL: (EAUTHQUERY) user not found in the database` on Supavisor**
   - **Problem:** Connecting as `app_user` through Supabase Pooler failed.
   - **Why it occurred:** `DATABASE_URL` had `postgres.app_user.<project_ref>` instead of `app_user.<project_ref>`.
   - **Solution:** Corrected the pooler username format to `app_user.<project_ref>`.
3. **Challenge: Eliminating local filesystem dependency for extracted images**
   - **Problem:** Storing images in `backend/storage/extracted_images` breaks on ephemeral hosts and mixes tenant files.
   - **Solution:** Migrated to private Supabase Storage (`contextiq-files`, `<user_uuid>/<document_uuid>/<unique_file>`), using temp dirs during captioning with `finally` cleanup and keeping legacy local-path fallback.
4. **Challenge: Hybrid RRF dilution on short queries**
   - **Problem:** Pure RRF Hybrid dropped `Recall@3` from `0.9000` (Dense) to `0.7000`.
   - **Solution:** Expanded hybrid candidate pool (`candidate_k=20`) and added `ms-marco-MiniLM-L-6-v2` Cross-Encoder reranking, raising `Recall@3` to `1.0000` and `nDCG@3` to `0.9262`.

---

## E. Resume Discussion Questions

- **What makes ContextIQ different from a basic RAG chatbot?**  
  Multimodal PDF diagram understanding, hybrid + RRF + Cross-Encoder retrieval, strict defense-in-depth multi-tenancy (JWT + `app_user` RLS + private Storage), and an automated retrieval + RAGAS evaluation harness.
- **Why did you implement an evaluation harness?**  
  To decouple retrieval ranking quality (`Precision@K`, `Recall@K`, `MRR`, `nDCG@K`) from LLM generation quality (RAGAS) and catch regressions quantitatively.
- **Why use both Groq and Gemini, and how does fallback work?**  
  Gemini handles multimodal vision and primary generation, while Groq provides fast `openai/gpt-oss-20b` inference as generation fallback and primary RAGAS judge—with retryable error detection (`408/409/429/5xx`), exponential backoff, and per-metric checkpointing.
- **What would you improve next?**  
  Update the evaluation scripts to pass Bearer tokens against the secured API, expand evaluation datasets beyond 10 queries, add a controlled test verifying Gemini RAGAS fallback execution, and add streaming responses for `/ask`.
