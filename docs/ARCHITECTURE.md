# ContextIQ — System Architecture

> **Production-Grade Multimodal RAG & Document Intelligence Platform with an Evaluation Harness**

---

## 1. System Overview & High-Level Architecture

ContextIQ separates online request serving (FastAPI + React + Supabase) from offline quality measurement (the Evaluation Harness) while sharing a single PostgreSQL/`pgvector` vector store and Supabase Storage bucket.

```mermaid
flowchart LR
    User["Authenticated User"] --> FE["React + Vite SPA\n(Axios + AuthContext)"]
    FE -->|"Bearer JWT + JSON / multipart"| API["FastAPI Application\n(main.py)"]

    API -->|"JWT verify"| SupaAuth["Supabase Auth"]
    API -->|"set_config('app.current_user_id', uid, true)\nas role app_user"| PG[("Supabase PostgreSQL\n+ pgvector (5 RLS tables)")]
    API -->|"User JWT Storage client"| Storage[("Supabase Storage\nBucket: contextiq-files")]
    API -->|"Captioning / Vision / Generation"| Gemini["Google Gemini\n(gemini-3.5-flash-lite)"]
    API -->|"LLM Fallback"| Groq["Groq OpenAI-Compatible API\n(openai/gpt-oss-20b)"]
```

---

## 2. Frontend Architecture (`frontend/src/`)

- **Entry & Routing (`App.jsx`, `ProtectedRoute.jsx`):** Uses React Router v6. Public routes (`/login`, `/signup`) redirect authenticated users to `/dashboard`. Protected routes render inside `AppLayout` (`Sidebar` + `Topbar`).
- **State & API Client (`AuthContext.jsx`, `api.js`):**
  - `api.js` configures Axios with `VITE_API_BASE_URL` (default `http://127.0.0.1:8000`).
  - Request interceptor attaches `Authorization: Bearer <token>` from `localStorage`.
  - Response interceptor clears expired tokens on `401` and dispatches `auth:unauthorized` so `AuthContext` logs the user out cleanly.
- **Service Layer (`services/`):**
  - `authService.js`: `/auth/login`, `/auth/signup`, `/auth/me`.
  - `documentService.js`: `/documents`, `/documents/{id}`, `/documents/embed` (with `onUploadProgress`), `DELETE /documents/{id}`.
  - `chatService.js`: `/conversations`, `/conversations/{id}/messages`, `DELETE /conversations/{id}`, `POST /ask`, and `fetchImageObjectUrl()` (fetches `/images/{image_id}` as a `Blob` with Bearer auth and revokes object URLs on unmount).
- **Pages:** `Dashboard.jsx`, `Documents.jsx`, `Chat.jsx` (conversation sidebar + Markdown/GFM + expandable citations + authenticated image preview modal), `ChatHistory.jsx`, `Settings.jsx`.

---

## 3. Backend Architecture (`backend/app/`)

- **API Layer (`main.py`, `auth_routes.py`):** Exposes 19 routes. All 15 non-public/non-auth-entry endpoints inject `current_user=Depends(get_current_user)` (and `access_token=Depends(get_access_token)` where Supabase Storage is accessed).
- **CORS (`main.py`):** Allows `http://localhost:5173`, `http://127.0.0.1:5173`, and optional `CORS_ORIGINS` env values (excluding `*`) with `Authorization` and `Content-Type` headers.

---

## 4. Document Ingestion & Multimodal Processing

```mermaid
sequenceDiagram
    participant U as User
    participant API as FastAPI (/documents/embed)
    participant PDF as process_pdf + extract_images_from_pdf
    participant Emb as EmbeddingModel (all-MiniLM-L6-v2)
    participant Cap as ImageCaptionService (Gemini)
    participant St as Supabase Storage (contextiq-files)
    participant DB as PostgreSQL (app_user + RLS)

    U->>API: Upload PDF (<= 20 MB) + Bearer JWT
    API->>PDF: Extract & clean page text -> 1500/200 chunks
    API->>Emb: Encode text chunks (384-dim normalized)
    API->>DB: save_document() via user_session(user_id)
    API->>PDF: Extract embedded images to temp dir
    loop For each extracted image
        API->>Cap: Generate visual description (retry on 429/500/503)
        API->>St: Upload bytes to <user_uuid>/<doc_uuid>/<unique_file>
    end
    API->>Emb: Encode image descriptions (384-dim)
    API->>DB: save_images() via user_session(user_id)
    Note over API,PDF: finally: remove temp files & directory
```

- **Chunking (`chunking_service.py`, `chunker.py`):** Splits each cleaned page into `chunk_size=1500` character chunks with `chunk_overlap=200` characters, assigning deterministic `chunk_id` values (`<filename>_page_<n>_chunk_<i>`).
- **Temporary File Hygiene:** `extract_images_from_pdf()` writes to `tempfile.mkdtemp(prefix=...)` by default; `ImageIngestionService._cleanup_temp_files()` deletes temporary files and directories in a `finally` block even on failures.

---

## 5. Retrieval, Reranking & Answer Generation (`/ask`)

1. **Conversation & Memory (`ConversationService`, `MemoryService`):** Creates or verifies ownership of `conversation_id`, retrieves up to `10` recent messages (capped at `8000` characters), and saves the user message atomically.
2. **Query Rewriting & Decomposition:** `QueryRewriter` rewrites follow-ups using conversation history; `QueryDecomposer` splits multi-part questions into up to `3` subqueries.
3. **Hybrid Retrieval per Subquery:**
   - **Dense (`SemanticSearch`):** `pgvector` cosine distance (`DocumentChunk.embedding.cosine_distance(query_embedding)`) joined with `Document` and filtered by `Document.user_id == user_uuid`.
   - **Sparse (`SparseSearch`):** Fetches user-scoped chunks, tokenizes with `r"\b[a-z0-9]+\b"`, builds an in-memory `BM25Okapi` index, and returns positive-scoring chunks.
   - **Fusion (`HybridSearch`):** Fuses `candidate_k = max(top_k * 5, 20)` results from dense and sparse using Reciprocal Rank Fusion (`1 / (60 + rank)`).
4. **Reranking & Relevance Filtering:** `Reranker` scores `(query, chunk["text"])` pairs with `cross-encoder/ms-marco-MiniLM-L-6-v2` (`batch_size=16`) and `RelevanceChecker` drops items with `rerank_score < -5.0`. `MultiQueryRetrieval` merges subquery lists via RRF (`rrf_k=60`).
5. **Multimodal Vision Step:** `ImageSearch` retrieves top `image_top_k` images from `document_images` via `pgvector` cosine distance; `VisionService` downloads them from Supabase Storage (or legacy local paths) and analyzes them with Gemini Vision (falling back to stored `description` on error).
6. **Generation & Validation:** `ContextBuilder` constructs `[Source N]` context blocks; `RAGAnswerChain` runs `PromptBuilder | LLMService.generate_answer`; `CitationValidator` and `CitationGroundingChecker` validate structural citations and claim grounding; the assistant message and sources are persisted.

---

## 6. Model Loading & Memory Optimization

- **Shared Embedding Singleton (`embedding_model.py`):** `@lru_cache(maxsize=1) def get_embedding_model()` ensures `EmbeddingService`, `SemanticSearch`, `ImageSearch`, and `ImageEmbeddingService` share a single in-process `SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")` instance rather than loading duplicate weights. Optional `EMBEDDING_DEVICE` env var controls device placement.
- **Lazy Cross-Encoder (`reranker.py`):** `Reranker._model` starts as `None` and is initialized only on the first `rerank()` call inside a double-checked `threading.Lock()`, preventing startup memory overhead when reranking is not called and avoiding duplicate loads under concurrent requests. Optional `RERANKER_DEVICE` env var controls device placement.

---

## 7. Database Schema, RLS & Storage Security

```mermaid
erDiagram
    documents ||--o{ document_chunks : "document_id (CASCADE)"
    documents ||--o{ document_images : "document_id (CASCADE)"
    conversations ||--o{ messages : "conversation_id (CASCADE)"

    documents {
        uuid id PK
        uuid user_id "NOT NULL, indexed"
        text filename
        int total_pages
        timestamptz created_at
    }
    document_chunks {
        uuid id PK
        uuid document_id FK
        text chunk_id
        int page_number
        int chunk_index
        text text
        vector_384 embedding
    }
    document_images {
        uuid id PK
        text image_id "UNIQUE"
        uuid document_id FK "NULLABLE"
        text image_path "Storage key or legacy path"
        text description
        vector_384 embedding
    }
    conversations {
        uuid id PK
        uuid user_id "NOT NULL"
        text title
        timestamptz created_at
        timestamptz updated_at
    }
    messages {
        uuid id PK
        uuid conversation_id FK
        text role
        text content
        jsonb sources
        timestamptz created_at
    }
```

- **Least-Privilege Runtime Role (`001_create_app_user_role.sql`):** `app_user` has `LOGIN`, `NOSUPERUSER`, `NOCREATEDB`, `NOCREATEROLE`, `NOREPLICATION`, `NOBYPASSRLS`, `NOINHERIT`, and only `CONNECT`, `USAGE ON SCHEMA public`, and `SELECT, INSERT, UPDATE, DELETE` on the 5 tables.
- **Transaction-Local RLS (`database.py`, `002_enable_rls_policies.sql`):** `user_session(user_id)` and `user_connection(user_id)` execute `SELECT set_config('app.current_user_id', :user_id, true)` inside an explicit transaction. All 20 policies check `NULLIF(current_setting('app.current_user_id', true), '')::uuid` (denying access when unset), and `document_images` policies require `document_id IS NOT NULL`.
- **Supabase Storage (`storage_service.py`, `003_supabase_storage_bucket_and_policies.sql`):** `contextiq-files` is a private bucket (`public = false`) with 4 policies restricting `SELECT`, `INSERT`, `UPDATE`, `DELETE` to `authenticated` users where `(storage.foldername(name))[1] = auth.uid()::text`.

---

## 8. Evaluation Harness Architecture

```mermaid
flowchart LR
    DS1["dataset.json\n(10 text queries)"] --> RetEval["evaluate_retrieval.py\n(K=3, candidate_k=20)"]
    RetEval -->|"POST /search/*"| API["FastAPI Backend"]
    RetEval --> Out1["evaluation_results.json"]

    DS2["multimodal_dataset.json\n(10 multimodal queries)"] --> MMEval["evaluate_multimodal.py\n(K=5, candidate_k=20)"]
    MMEval -->|"POST /search/* & /search/images"| API
    MMEval --> Out2["multimodal_evaluation_results.json"]

    DS1 --> RagasEval["ragas_evaluator.py\n(K=3, candidate_k=20)"]
    RagasEval -->|"POST /search/reranked & /ask"| API
    RagasEval -->|"Primary Judge"| GroqJudge["Groq (openai/gpt-oss-20b)"]
    RagasEval -->|"Per-metric Fallback"| GemJudge["Gemini (gemini-3.5-flash-lite)"]
    RagasEval --> Ckpt["ragas_checkpoint.json"]
    RagasEval --> Out3["ragas_results.json"]
```
