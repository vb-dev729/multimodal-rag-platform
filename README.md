# ContextIQ

**Production-Grade Multimodal RAG & Document Intelligence Platform with an Evaluation Harness**

> **Every Answer, Backed by Context.**

ContextIQ is an end-to-end multimodal Retrieval-Augmented Generation (RAG) and Document Intelligence platform. It ingests PDFs containing both text and visual diagrams, indexes them in PostgreSQL (`pgvector`), retrieves relevant evidence using hybrid dense + BM25 search with Reciprocal Rank Fusion (RRF) and Cross-Encoder reranking, generates grounded answers with source citations, and measures retrieval and generation quality with a dedicated evaluation harness.

---

## 1. Project Overview

### The Problem
Conventional document question-answering systems break down on real-world technical and academic PDFs for four reasons:
1. **Single-strategy retrieval misses evidence:** Pure semantic search struggles with exact acronyms, identifiers, and technical terms, while pure keyword search misses paraphrased concepts.
2. **Visual information is ignored:** Diagrams, charts, tables, and photographs inside PDFs carry critical meaning that text-only extractors discard.
3. **Unverified generation hallucinates:** Without strict context grounding and citation validation, LLMs can fabricate claims or cite non-existent sources.
4. **Manual spot-checking does not scale:** Without an independent evaluation harness, you cannot tell whether a bad answer came from weak retrieval or weak generation.

### How ContextIQ Solves It
- **Hybrid + Reranked Text Retrieval:** Combines `all-MiniLM-L6-v2` dense vector search (`pgvector`) with BM25 lexical search via Reciprocal Rank Fusion (RRF), followed by `ms-marco-MiniLM-L-6-v2` Cross-Encoder reranking and relevance thresholding.
- **Multimodal Image Intelligence:** Extracts embedded PDF images, generates structured visual descriptions with Gemini Vision, embeds those descriptions into `pgvector`, and runs query-time Gemini Vision analysis alongside text retrieval.
- **Multi-Tenant Security:** Enforces Supabase JWT authentication, application-level `user_id` ownership filters, PostgreSQL Row-Level Security (RLS) via a least-privilege `app_user` role with transaction-local `set_config`, and private per-user Supabase Storage (`contextiq-files`).
- **Independent Evaluation Harness:** Separately measures text retrieval (`Precision@K`, `Recall@K`, `MRR`, `nDCG@K`), multimodal retrieval (text, image, and union-based combined metrics), and end-to-end RAG answer quality (`Faithfulness`, `Answer Relevancy`, `Context Precision`, `Context Recall` via RAGAS).

---

## 2. Key Features

### Document Ingestion & Multimodal Processing
- PDF text extraction (`pymupdf`) with whitespace normalization and page-level metadata preservation.
- Overlapping recursive character chunking (`chunk_size=1500`, `chunk_overlap=200`).
- 384-dimensional normalized embeddings (`sentence-transformers/all-MiniLM-L6-v2`).
- Embedded PDF image extraction to temporary storage, Gemini Vision captioning, and 384-dim image description embeddings.
- Private Supabase Storage upload (`<user_uuid>/<document_uuid>/<unique_image_filename>`) with automatic temporary file cleanup.

### Hybrid Retrieval, Reranking & Grounded Generation
- Dense semantic search (`pgvector` cosine distance) and sparse BM25 (`rank_bm25`) retrieval.
- Reciprocal Rank Fusion (`rrf_k=60`) and Cross-Encoder reranking (`cross-encoder/ms-marco-MiniLM-L-6-v2`, lazy-loaded with thread lock).
- Conversational query rewriting, multi-query decomposition (up to 3 subqueries), and multi-query RRF merging.
- LCEL answer generation (`langchain_core.runnables.RunnableLambda`) with primary **Gemini** (`gemini-3.5-flash-lite`) and automatic **Groq** (`openai/gpt-oss-20b`) fallback.
- Structural citation validation (`CitationValidator`) and claim-level grounding verification (`CitationGroundingChecker`).

### Security, Persistence & Frontend
- React + Vite light-themed SaaS UI (`ContextIQ` / `ContextIQ Assistant`) with login/signup, dashboard metrics, drag-and-drop PDF upload, document details/deletion, persistent conversation sidebar, Markdown + GFM rendering, expandable text citations, and authenticated Blob image previews.
- Multi-tenant isolation via Supabase Auth JWTs, SQLAlchemy `user_session()`/`user_connection()` transaction-local `app.current_user_id`, PostgreSQL RLS on all 5 tables, and private Storage policies.

### Evaluation Harness
- **Text Retrieval Evaluation:** Compares Dense, Hybrid, and Hybrid + Cross-Encoder Reranking at `K=3` (`candidate_k=20`).
- **Multimodal Retrieval Evaluation:** Evaluates text, image, and union-based combined retrieval at `K=5` with false-positive diagnostics.
- **RAGAS Evaluation:** Evaluates Faithfulness, Answer Relevancy, Context Precision, and Context Recall using Groq (`openai/gpt-oss-20b`) as primary judge and Gemini (`gemini-3.5-flash-lite`) as per-metric fallback with atomic checkpointing.

---

## Documentation

Detailed engineering documentation for ContextIQ is organized in docs/:

| Document | Description |
|---|---|
| [System Architecture](docs/ARCHITECTURE.md) | End-to-end architecture, ingestion pipeline, multimodal processing, database design, security, and system diagrams. |
| [Evaluation Harness](docs/EVALUATION.md) | Text retrieval metrics, multimodal evaluation, RAGAS metrics, actual evaluation results, and Groq/Gemini fallback analysis. |
| [Technical Decisions](docs/TECHNICAL_DECISIONS.md) | Technology choices, engineering rationale, alternatives, and trade-offs. |
| [Engineering Interview Preparation](docs/ENGINEERING_QA.md) | Project pitches, architecture walkthrough, 32 technical questions and answers, engineering challenges, and resume discussion. |

---

## 3. System Architecture

```mermaid
flowchart TB
    subgraph Client["Frontend (React + Vite)"]
        UI["Dashboard / Documents / ContextIQ Assistant"]
        AuthCtx["AuthContext + Axios Bearer Client"]
    end

    subgraph API["Backend (FastAPI)"]
        Auth["Supabase Auth JWT Verification (get_current_user)"]
        Ingest["PDF & Image Ingestion (pymupdf + Captioning + All-MiniLM-L6-v2)"]
        QueryProc["Query Rewriter & Decomposer"]
        Ret["Dense (pgvector) + Sparse (BM25) + RRF + CrossEncoder Reranker"]
        Vision["VisionService (Gemini Vision) + ContextBuilder"]
        Gen["RAGAnswerChain (Gemini primary -> Groq fallback) + Citation Validators"]
        Media["Secure Endpoints (/conversations, /images/{id})"]
    end

    subgraph Data["Supabase Infrastructure"]
        PG[("PostgreSQL + pgvector\n(app_user + Transaction-Local RLS)")]
        Bucket[("Supabase Storage\n(Private bucket: contextiq-files)")]
    end

    UI --> AuthCtx --> Auth
    Auth --> Ingest & QueryProc & Media
    Ingest --> PG
    Ingest --> Bucket
    QueryProc --> Ret --> PG
    Ret --> Vision --> Bucket
    Vision --> Gen --> PG
    Media --> PG
    Media --> Bucket
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for detailed component interactions and database schema diagrams, and [docs/EVALUATION.md](docs/EVALUATION.md) for the evaluation harness architecture.

---

## 4. Technology Stack

| Technology | Purpose | Why It Was Used |
|---|---|---|
| **React 18 + Vite 6 (JSX)** | Frontend SPA & build tool | Fast HMR, modular component architecture, lightweight production bundles |
| **React Router DOM v6** | Client-side routing | Clean protected routes (`ProtectedRoute`) and URL-synced conversation threads |
| **Axios** | HTTP client | Request/response interceptors for Bearer token injection, `401` handling, and Blob image fetching |
| **Lucide React & React Hot Toast** | Icons & notifications | Crisp SaaS iconography and non-blocking status feedback |
| **React Markdown + remark-gfm** | AI response rendering | Safe rendering of headings, lists, code blocks, and GFM tables |
| **FastAPI + Uvicorn + Pydantic** | Backend REST API | High-performance async/sync endpoints, automatic schema validation, dependency injection |
| **SQLAlchemy 2 + psycopg3** | PostgreSQL ORM & Core | Explicit transaction management (`user_session` / `user_connection`) and parameterized SQL |
| **Sentence Transformers** | Dense embeddings & Cross-Encoder | Local `all-MiniLM-L6-v2` (384-dim) and `ms-marco-MiniLM-L-6-v2` reranker with zero per-token embedding cost |
| **rank-bm25** | Sparse lexical retrieval | Fast in-memory `BM25Okapi` scoring over user-scoped chunks |
| **PyMuPDF (`pymupdf`)** | PDF text & image extraction | Reliable page-level text and embedded image extraction from PDF streams |
| **LangChain Core (`langchain_core`)** | LCEL prompt/LLM chaining | Lightweight `RunnableLambda` composition without heavy framework lock-in |
| **Google GenAI SDK (`google-genai`)** | Answer generation, vision & captioning | `gemini-3.5-flash-lite` for multimodal vision analysis and primary answer generation |
| **OpenAI SDK (Groq base URL)** | Fallback LLM & primary RAGAS judge | Fast inference with `openai/gpt-oss-20b` via Groq's OpenAI-compatible API |
| **RAGAS** | Answer quality evaluation | Automated LLM-as-a-judge evaluation of Faithfulness, Relevancy, Context Precision, and Recall |
| **Supabase (PostgreSQL, pgvector, Auth, Storage)** | Managed data, auth & object storage | Unified Postgres vector store, JWT auth, RLS isolation, and private image bucket |

---

## 5. Complete RAG Pipeline

1. **Document Upload (`POST /documents/embed`):** Accepts PDFs up to 20 MB, validates filename/size, and binds ownership to `current_user.id`.
2. **Text Extraction & Cleaning:** `pymupdf` extracts page text; `text_cleaner.py` normalizes whitespace while preserving page numbers.
3. **Chunking & Overlap:** `chunking_service.py` / `chunker.py` splits each page into overlapping chunks (`chunk_size=1500`, `chunk_overlap=200` characters).
4. **Embedding Generation & Storage:** `all-MiniLM-L6-v2` generates normalized 384-dim embeddings stored in `document_chunks` (`pgvector`) inside a `user_session(user_id)` transaction.
5. **Query Processing (`/ask`):** Loads bounded conversation history (`MemoryService`, max 10 messages / 8000 chars), rewrites follow-up queries into standalone queries (`QueryRewriter`), and decomposes complex questions into up to 3 subqueries (`QueryDecomposer`).
6. **Hybrid Retrieval + RRF:** Each subquery runs `SemanticSearch` (`pgvector` cosine distance) and `SparseSearch` (`BM25Okapi`) over `Document.user_id == user_uuid`, fused via Reciprocal Rank Fusion (`1 / (60 + rank)`).
7. **Cross-Encoder Reranking & Filtering:** `ms-marco-MiniLM-L-6-v2` rescores top `candidate_k=20` candidates down to `top_k=3`, `RelevanceChecker` filters scores `< -5.0`, and `MultiQueryRetrieval` merges subquery results with RRF (`rrf_k=60`).
8. **Context Building & Grounded Generation:** `ContextBuilder` formats `[Source N]` blocks; `RAGAnswerChain` calls `LLMService` (Gemini primary → Groq fallback).
9. **Citation & Grounding Checks:** `CitationValidator` verifies every `[Source N]` reference exists in retrieved sources; `CitationGroundingChecker` evaluates claim-level support.

---

## 6. Multimodal RAG Pipeline

- **Image Extraction:** `extract_images_from_pdf()` extracts embedded PDF images into a temporary directory (`tempfile.mkdtemp`).
- **Captioning & Storage:** `ImageIngestionService` captions each image via `ImageCaptionService` (Gemini Vision), uploads the image bytes to the private Supabase Storage bucket `contextiq-files` under `<user_uuid>/<document_uuid>/<unique_filename>`, embeds the caption with `all-MiniLM-L6-v2`, stores the metadata + Storage key in `document_images`, and removes temporary files in a `finally` block.
- **Query-Time Image Retrieval & Vision Analysis:** `ImageSearch` performs `pgvector` cosine similarity search over `document_images` (scoped to `Document.user_id == user_uuid`), and `VisionService` downloads the retrieved images from Supabase Storage and runs query-specific Gemini Vision analysis (falling back to the stored description if Vision fails).
- **Authenticated Previews:** `ContextBuilder` attaches `"image_url": "/images/{image_id}"` to `image_sources`; the frontend fetches `/images/{image_id}` via Axios with `Authorization: Bearer <token>` as a `Blob` and renders it via `URL.createObjectURL()`.

---

## 7. Evaluation Harness

ContextIQ separates retrieval evaluation from end-to-end generation evaluation so retrieval bottlenecks and LLM hallucinations can be diagnosed independently.

### Summary of Verified Evaluation Results

#### A. Text Retrieval (`backend/app/evaluation/evaluation_results.json` — 10 queries, `K=3`, `candidate_k=20`)
| Method | Precision@3 | Recall@3 | MRR | nDCG@3 |
|---|---:|---:|---:|---:|
| Dense Retrieval | 0.3667 | 0.9000 | 0.9000 | 0.9000 |
| Hybrid Retrieval | 0.3000 | 0.7000 | 0.5833 | 0.6051 |
| **Hybrid + Cross-Encoder Reranking** | **0.4000** | **1.0000** | **0.9000** | **0.9262** |

#### B. Multimodal Retrieval (`backend/app/evaluation/multimodal_evaluation_results.json` — 10 queries, `K=5`, `candidate_k=20`)
- **Text Retrieval (7 queries with text ground truth):** Hybrid + Cross-Encoder achieved `nDCG@5 = 0.9202`, `MRR = 0.9286`, `Recall@5 = 0.9286`.
- **Image Retrieval (5 queries with image ground truth):** `Precision@5 = 0.2400`, `Recall@5 = 1.0000`, `MRR = 0.8400`, `nDCG@5 = 0.8774`.
- **Combined Union (10 queries):** `combined_precision = 0.1700`, `combined_recall = 0.9667` (`17/19` relevant items retrieved across `50` text and `50` image results).

#### C. RAGAS Answer Quality (`backend/app/evaluation/ragas_results.json` — 10 queries, 10/10 succeeded)
| Metric | Score | Evaluator Used |
|---|---:|---|
| Faithfulness | **1.0000** | Groq (`openai/gpt-oss-20b`) — 10/10 |
| Answer Relevancy | **0.9307** | Groq (`openai/gpt-oss-20b`) — 10/10 |
| Context Precision | **1.0000** | Groq (`openai/gpt-oss-20b`) — 10/10 |
| Context Recall | **1.0000** | Groq (`openai/gpt-oss-20b`) — 10/10 |

> *Note: These results come from 10-query benchmark datasets and demonstrate preliminary pipeline behavior rather than universal production performance.*

Full methodology, formulas, and per-query diagnostics are documented in [docs/EVALUATION.md](docs/EVALUATION.md).

---

## 8. Model Fallback

ContextIQ uses two distinct dual-provider configurations:
- **Runtime Answer Generation (`LLMService`):** Primary **Gemini** (`gemini-3.5-flash-lite`) → Fallback **Groq** (`openai/gpt-oss-20b`) on retryable errors (`408`, `409`, `429`, `5xx`, or transient network/quota errors).
- **RAGAS Evaluation (`ragas_evaluator.py`):** Primary **Groq** (`openai/gpt-oss-20b`) → Per-metric fallback **Gemini** (`gemini-3.5-flash-lite`).

In the recorded 10-question RAGAS run (`ragas_results.json`), Groq succeeded on all 40 metric evaluations (`10/10` per metric) and Gemini handled `0/10`. Gemini evaluator fallback is implemented in code, while live fallback execution during a RAGAS run remains an unverified test scenario. See [docs/EVALUATION.md](docs/EVALUATION.md) for details.

---

## 9. Authentication and Security

- **JWT Authentication:** All protected FastAPI routes require `Authorization: Bearer <token>` verified via `supabase.auth.get_user(access_token)` (`401` on missing/invalid/expired tokens).
- **Defense-in-Depth Isolation:** Every database query executes through `user_session(user_id)` or `user_connection(user_id)` inside an explicit transaction that sets `set_config('app.current_user_id', :user_id, true)` for PostgreSQL RLS (`app_user` role, `NOBYPASSRLS`, `NOINHERIT`), **while also preserving explicit SQL `user_id` filters**.
- **Private Storage:** Extracted images live in the private `contextiq-files` bucket (`<user_uuid>/<document_uuid>/<unique_filename>`), served only through authenticated `GET /images/{image_id}` ownership checks and cleaned up on `DELETE /documents/{document_id}`.

---

## 10. Project Structure

```text
multimodal-rag-platform/
├── backend/
│   ├── app/
│   │   ├── embeddings/          # EmbeddingModel singleton, Semantic/Sparse/Hybrid/Image search, Reranker
│   │   ├── evaluation/          # Retrieval, multimodal, and RAGAS evaluators + datasets + JSON results
│   │   ├── ingestion/           # PDF text/image extractors, text cleaner, chunkers
│   │   ├── services/            # Auth, Storage, Document/Image/Conversation/Memory, LLM, Vision, Citations
│   │   ├── auth_routes.py       # /auth/signup, /auth/login, /auth/me
│   │   ├── database.py          # SQLAlchemy engine, user_session(), user_connection()
│   │   ├── main.py              # FastAPI app, CORS, protected API endpoints
│   │   ├── models.py            # Document, DocumentChunk, DocumentImage ORM models
│   │   ├── manual_hybrid_search.py
│   │   ├── manual_image_search.py
│   │   └── test_security_integration.py
│   ├── migrations/
│   │   ├── 001_create_app_user_role.sql
│   │   ├── 002_enable_rls_policies.sql
│   │   └── 003_supabase_storage_bucket_and_policies.sql
│   ├── .env.example
│   └── requirements.txt
├── docs/
│   ├── ARCHITECTURE.md
│   ├── ENGINEERING_QA.md
│   ├── EVALUATION.md
│   └── TECHNICAL_DECISIONS.md
├── frontend/
│   ├── src/
│   │   ├── components/layout/   # AppLayout, Sidebar, Topbar
│   │   ├── context/             # AuthContext
│   │   ├── pages/               # Login, Signup, Dashboard, Documents, Chat, ChatHistory, Settings
│   │   ├── routes/              # ProtectedRoute
│   │   ├── services/            # api.js, authService.js, documentService.js, chatService.js
│   │   ├── styles/              # variables.css, global.css
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── .env.example
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── LEARNING_LOG.md
└── README.md
```

---

## 11. Installation and Setup (Windows PowerShell)

### Prerequisites
- Python 3.12+
- Node.js 22+ & npm
- A Supabase project (PostgreSQL with `pgvector`, Supabase Auth, Supabase Storage)
- Gemini API key and Groq API key

### 1. Backend Setup
```powershell
cd multimodal-rag-platform
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
```

Copy `backend\.env.example` to `backend\.env` and fill in your credentials (never commit `backend\.env`):
```ini
DATABASE_URL=postgresql+psycopg://app_user.<project_ref>:<password>@<host>:5432/postgres
SUPABASE_URL=https://<project_ref>.supabase.co
SUPABASE_KEY=<supabase_publishable_or_anon_key>
SUPABASE_STORAGE_BUCKET=contextiq-files
GEMINI_API_KEY=<your_gemini_api_key>
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_VISION_MODEL=gemini-3.5-flash-lite
GROQ_API_KEY=<your_groq_api_key>
GROQ_MODEL=openai/gpt-oss-20b
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

### 2. Supabase Database & Storage Migrations
Run in the **Supabase SQL Editor** in order:
1. `backend/migrations/001_create_app_user_role.sql` (replace the password placeholder locally before running).
2. `backend/migrations/002_enable_rls_policies.sql`.
3. `backend/migrations/003_supabase_storage_bucket_and_policies.sql`.

### 3. Frontend Setup
```powershell
cd frontend
Copy-Item .env.example .env
npm install
```

### 4. Run Locally
**Terminal 1 (Backend):**
```powershell
cd multimodal-rag-platform
.\venv\Scripts\uvicorn.exe backend.app.main:app --reload
```

**Terminal 2 (Frontend):**
```powershell
cd multimodal-rag-platform\frontend
npm run dev
```
Open `http://localhost:5173`.

---

## 12. API Documentation

| Method | Endpoint | Description | Auth Required |
|---|---|---|---|
| `GET` | `/` | Root status message | No |
| `GET` | `/health` | Health check | No |
| `POST` | `/auth/signup` | Register user via Supabase Auth | No |
| `POST` | `/auth/login` | Authenticate user and return JWT | No |
| `GET` | `/auth/me` | Return authenticated user profile | Yes (Bearer) |
| `POST` | `/documents/extract` | Extract text and chunks from uploaded PDF | Yes (Bearer) |
| `POST` | `/documents/embed` | Ingest PDF text + images, embed, and store | Yes (Bearer) |
| `GET` | `/documents` | List authenticated user's documents | Yes (Bearer) |
| `GET` | `/documents/{document_id}` | Get document metadata and counts | Yes (Bearer) |
| `DELETE` | `/documents/{document_id}` | Delete document, chunks, image records, and Storage objects | Yes (Bearer) |
| `POST` | `/search/semantic` | Dense `pgvector` cosine similarity search | Yes (Bearer) |
| `POST` | `/search/hybrid` | Dense + BM25 search fused with RRF | Yes (Bearer) |
| `POST` | `/search/reranked` | Hybrid search followed by Cross-Encoder reranking | Yes (Bearer) |
| `POST` | `/search/images` | Semantic search over extracted image descriptions | Yes (Bearer) |
| `POST` | `/ask` | Multimodal RAG Q&A with memory, citations, and grounding | Yes (Bearer) |
| `GET` | `/conversations` | List authenticated user's conversations | Yes (Bearer) |
| `GET` | `/conversations/{conversation_id}/messages` | Retrieve chronological messages for owned conversation | Yes (Bearer) |
| `DELETE` | `/conversations/{conversation_id}` | Delete owned conversation and cascaded messages | Yes (Bearer) |
| `GET` | `/images/{image_id}` | Stream owned image bytes from private Storage | Yes (Bearer) |

---

## 13. Limitations and Future Improvements

- **Evaluation dataset size:** Current retrieval, multimodal, and RAGAS benchmarks use 10-query datasets on domain PDFs; larger multi-domain benchmarks are needed.
- **Evaluation script auth:** `evaluate_retrieval.py`, `evaluate_multimodal.py`, and `ragas_evaluator.py` were written before Bearer auth was added to `/search/*` and `/ask` and need a test token header to run against the secured API.
- **File formats:** Only PDF ingestion is currently supported.
- **Fallback live testing:** Automated RAGAS fallback to Gemini when Groq fails has not been exercised in a recorded live run.
- **Future work:** Larger evaluation suites, streaming `/ask` responses, OCR for scanned PDFs, and production observability.

---

## 14. Resume Highlights

- Built **ContextIQ**, a multi-tenant Multimodal RAG Document Intelligence platform (FastAPI, React/Vite, Supabase PostgreSQL/`pgvector`) supporting PDF text chunking, vision-based diagram captioning, and private Supabase Storage image serving.
- Implemented hybrid retrieval combining 384-dim `all-MiniLM-L6-v2` dense search and `BM25Okapi` sparse search via Reciprocal Rank Fusion (`rrf_k=60`) and lazy-loaded `ms-marco-MiniLM-L-6-v2` Cross-Encoder reranking, improving text retrieval **nDCG@3 from 0.9000 (dense) to 0.9262** and **Recall@3 to 1.0000** on a 10-query benchmark.
- Engineered an independent evaluation harness across text retrieval, multimodal retrieval (`96.67%` combined union recall at `K=5`), and RAGAS answer quality (**1.0000 Faithfulness**, **0.9307 Answer Relevancy**, **1.0000 Context Precision/Recall** on 10 queries) with dual-provider Groq/Gemini fallback and atomic checkpointing.
- Enforced defense-in-depth multi-tenant isolation using Supabase Auth JWTs, least-privilege PostgreSQL `app_user` role (`NOBYPASSRLS`), transaction-local `set_config('app.current_user_id', ..., true)` RLS policies across 5 tables, and private user-scoped Storage policies.

---

## 15. Screenshots

- *Dashboard:* `<!-- Add screenshot: docs/screenshots/dashboard.png -->`
- *Document Upload & Management:* `<!-- Add screenshot: docs/screenshots/documents.png -->`
- *ContextIQ Assistant Chat:* `<!-- Add screenshot: docs/screenshots/chat.png -->`
- *Source Citations & Grounding:* `<!-- Add screenshot: docs/screenshots/citations.png -->`
- *Multimodal Image Retrieval:* `<!-- Add screenshot: docs/screenshots/image-retrieval.png -->`
- *Evaluation Results:* `<!-- Add screenshot: docs/screenshots/evaluation.png -->`
