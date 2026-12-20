# ContextIQ — Evaluation Harness & Model Fallback Analysis

---

## A. Why an Evaluation Harness?

Building a RAG pipeline without an evaluation harness hides failure modes: a fluent LLM answer can mask bad retrieval, and good retrieval can be ruined by hallucinating or omitting key facts during generation. ContextIQ evaluates **retrieval** and **answer generation** independently:

1. **Retrieval Evaluation** isolates whether the search stack finds the right text chunks and images in the top-$K$ positions.
2. **Multimodal Evaluation** checks text relevance, image relevance, and combined coverage without conflating two different ranking spaces.
3. **RAGAS Evaluation** measures whether the generated answer is faithful to retrieved context, answers the user's question, and is backed by high-precision/high-recall context.

> **Important Note on Auth Compatibility:** `evaluate_retrieval.py`, `evaluate_multimodal.py`, and `ragas_evaluator.py` call `/search/*` and `/ask` without an `Authorization: Bearer <token>` header, as they were created prior to enforcing JWT authentication across all endpoints. Running them against the current secured API requires attaching a valid test user Bearer token.

---

## B. Text Retrieval Evaluation (`evaluate_retrieval.py`)

Evaluates three retrieval configurations against `backend/app/evaluation/dataset.json` (10 queries on `DSCA-PartA.pdf`) with `K = 3` and `CANDIDATE_K = 20`:
- **Dense Retrieval** (`POST /search/semantic`)
- **Hybrid Retrieval** (`POST /search/hybrid` — dense + BM25 fused with RRF, `rrf_k = 60`)
- **Hybrid + Cross-Encoder Reranking** (`POST /search/reranked` — top 20 hybrid candidates reranked to top 3 with `ms-marco-MiniLM-L-6-v2`)

### Metrics Implemented (`backend/app/evaluation/metrics.py`)

#### 1. Precision@K
- **Definition:** Fraction of the top-$K$ retrieved chunks that are relevant.
- **Formula:**
  $$\text{Precision@}K = \frac{|\text{Retrieved}_{1..K} \cap \text{Relevant}|}{K}$$
- **Interpretation & Why It Matters:** Measures signal-to-noise ratio in the context window. With $K=3$ and 1 relevant chunk, maximum possible Precision@3 is `0.3333`.

#### 2. Recall@K
- **Definition:** Fraction of all ground-truth relevant chunks that appear in the top-$K$.
- **Formula:**
  $$\text{Recall@}K = \frac{|\text{Retrieved}_{1..K} \cap \text{Relevant}|}{|\text{Relevant}|}$$
- **Interpretation & Why It Matters:** Measures whether required evidence reaches the LLM at all.

#### 3. Mean Reciprocal Rank (MRR)
- **Definition:** Average of the reciprocal rank of the *first* relevant chunk across all queries.
- **Formula:**
  $$\text{MRR} = \frac{1}{|Q|} \sum_{q \in Q} \frac{1}{\text{rank}_q}$$
  (where $\frac{1}{\text{rank}_q} = 0$ if no relevant chunk is retrieved).
- **Interpretation & Why It Matters:** Measures how quickly a user or downstream LLM encounters the first relevant piece of evidence.

#### 4. Normalized Discounted Cumulative Gain (`nDCG@K`)
- **Definition:** Position-weighted ranking quality normalized by the ideal ranking (`IDCG@K`), using binary relevance ($\text{rel}_i \in \{0, 1\}$).
- **Formula:**
  $$\text{DCG@}K = \sum_{i=1}^{K} \frac{\text{rel}_i}{\log_2(i + 1)}, \qquad \text{nDCG@}K = \frac{\text{DCG@}K}{\text{IDCG@}K}$$
- **Interpretation & Why It Matters:** Rewards placing *all* relevant chunks near the top, not just the first one.

### Verified Text Retrieval Results (`backend/app/evaluation/evaluation_results.json`)

| Method | Precision@3 | Recall@3 | MRR | nDCG@3 |
|---|---:|---:|---:|---:|
| Dense Retrieval | 0.3667 | 0.9000 | 0.9000 | 0.9000 |
| Hybrid Retrieval | 0.3000 | 0.7000 | 0.5833 | 0.6051 |
| **Hybrid + Cross-Encoder Reranking** | **0.4000** | **1.0000** | **0.9000** | **0.9262** |

**Key Observation:** Pure RRF Hybrid Retrieval initially dropped Recall@3 (`0.7000`) and MRR (`0.5833`) because BM25 diluted semantic ranks on short queries; however, fetching `candidate_k=20` hybrid candidates and rescoring with the Cross-Encoder recovered all missed relevant chunks (**Recall@3 = 1.0000**) and achieved the highest **nDCG@3 (0.9262)**.

---

## C. Multimodal Retrieval Evaluation (`evaluate_multimodal.py`)

Evaluates `backend/app/evaluation/multimodal_dataset.json` (10 queries across `DSCA-PartA.pdf` and `Environmentalism and environmental Justice.pdf`) at `K = 5`, `CANDIDATE_K = 20`:
- **7 queries** have ground-truth `relevant_chunk_ids` (text relevance).
- **5 queries** have ground-truth `relevant_image_ids` (image relevance).
- **2 queries** (`MMQ9`, `MMQ10`) require both text and image evidence simultaneously.

### Why Text, Image, and Combined Metrics Are Separated
Text retrieval and image retrieval operate on different corpora (`document_chunks` vs. `document_images`) and do not share a single calibrated similarity scale. Therefore:
- Text and image relevance are evaluated independently with `Precision@5`, `Recall@5`, `MRR`, and `nDCG@5` on the subset of queries that have ground truth for that modality.
- **Combined Retrieval** (`calculate_combined_metrics()` in `multimodal_metrics.py`) takes the **union** of top-5 reranked text results and top-5 image results (`10` retrieved items per query) and computes `combined_precision` and `combined_recall`. No unified MRR or nDCG is reported because the two modalities do not share a common ranking.

### Verified Multimodal Results (`backend/app/evaluation/multimodal_evaluation_results.json`)

| Modality / Method | Evaluated Queries | Precision@5 | Recall@5 | MRR | nDCG@5 |
|---|---:|---:|---:|---:|---:|
| Text: Semantic Search | 7 | 0.3143 | 0.9286 | 0.9286 | 0.8973 |
| Text: Hybrid Search | 7 | 0.3429 | 0.9643 | 0.9286 | 0.8904 |
| Text: Hybrid + Cross-Encoder | 7 | 0.3143 | 0.9286 | 0.9286 | **0.9202** |
| Image: Image Semantic Search | 5 | 0.2400 | **1.0000** | 0.8400 | 0.8774 |

- **Combined Union Summary (all 10 queries):**
  - `combined_precision`: **0.1700** (expectedly lower because every query retrieves 5 text + 5 image items even when only 1 modality has ground truth)
  - `combined_recall`: **0.9667** (`17` of `19` total relevant items retrieved across `50` text + `50` image items)
  - `text_recall`: **0.9286** (7 queries)
  - `image_recall`: **1.0000** (5 queries)

---

## D. RAGAS Answer Quality Evaluation (`ragas_evaluator.py`)

RAGAS evaluates end-to-end RAG outputs (`/search/reranked` + `/ask` at `TOP_K = 3`, `CANDIDATE_K = 20`) against `backend/app/evaluation/dataset.json` (10 questions with `reference_answer`).

### Metrics
1. **Faithfulness:** Measures whether all claims in the generated `response` are supported by `retrieved_contexts` (detects hallucinations). Limitation: does not check if the answer is complete.
2. **Answer Relevancy:** Measures how well the generated `response` addresses `user_input` using `GoogleEmbeddings` (`gemini-embedding-001`). Limitation: a concise answer can score slightly lower if phrased differently from generated reverse-questions.
3. **Context Precision:** Measures whether ground-truth-relevant chunks are ranked higher than irrelevant chunks in `retrieved_contexts` against `reference`. Limitation: depends on the judge LLM's judgment of chunk utility.
4. **Context Recall:** Measures how much of `reference` is attributable to `retrieved_contexts`. Limitation: sensitive to how `reference_answer` is phrased.

### Checkpointing & Failure Handling
- `ragas_evaluator.py` writes `ragas_checkpoint.json` atomically via `.tmp` + `os.replace()` **after every single metric**, invalidating stale checkpoints automatically if `GROQ_MODEL` or `GEMINI_MODEL` changes.
- Previously completed metrics with `status == "success"` are reused on resume.

### Verified RAGAS Results (`backend/app/evaluation/ragas_results.json`)

- **Models recorded:** Answer generation = `gemini-3.5-flash-lite`; Primary evaluator = `openai/gpt-oss-20b` (Groq); Fallback evaluator = `gemini-3.5-flash-lite` (Gemini).
- **Completion:** 10/10 queries, 0 failed evaluations.

| Metric | Score | Successful / Total | Groq (`openai/gpt-oss-20b`) | Gemini (`gemini-3.5-flash-lite`) |
|---|---:|---:|---:|---:|
| Faithfulness | **1.0000** | 10 / 10 | 10 | 0 |
| Answer Relevancy | **0.9307** | 10 / 10 | 10 | 0 |
| Context Precision | **1.0000** | 10 / 10 | 10 | 0 |
| Context Recall | **1.0000** | 10 / 10 | 10 | 0 |

> *Preliminary Scope:* These scores come from a 10-question benchmark on `DSCA-PartA.pdf` and do not establish universal performance across arbitrary documents or domains.

---

## E. Groq / Gemini Model Fallback Architecture & Testing

### 1. Why Multiple Providers?
Single-provider pipelines stall when free-tier rate limits (`429`), transient `5xx` errors, or structured-JSON parsing errors occur. Having both Groq and Gemini improves continuity and availability.

### 2. Two Distinct Fallback Implementations in Source Code

1. **Runtime Answer Generation (`backend/app/services/llm_service.py`):**
   - **Primary:** Gemini (`GEMINI_MODEL`, `gemini-3.5-flash-lite`), up to `2` attempts with exponential backoff (`2s`).
   - **Fallback:** Groq (`GROQ_MODEL`, `openai/gpt-oss-20b` via `https://api.groq.com/openai/v1`, `max_retries=0`), up to `2` attempts.
   - **Triggers:** HTTP `408`, `409`, `429`, `>= 500`, or transient error strings (`rate limit`, `resource_exhausted`, `unavailable`, `timeout`, `connection error`). Non-retryable errors raise immediately.
   - **Tracking:** `self.last_provider` records `"gemini"` or `"groq"` per call.

2. **RAGAS Evaluation (`backend/app/evaluation/ragas_evaluator.py`):**
   - **Primary Evaluator:** Groq (`openai/gpt-oss-20b`), `MAX_RETRIES = 2`, `RETRY_DELAY = 5s` (`5s` wait before retry 2).
   - **Fallback Evaluator:** Gemini (`gemini-3.5-flash-lite`), `MAX_RETRIES = 2`.
   - **Granularity:** Fallback happens **per metric** inside `evaluate_metric_with_fallback()`, not per full evaluation run. Each metric records `{"score": ..., "provider": "groq" | "gemini" | null, "status": "success" | "failed"}`.

```mermaid
flowchart TD
    Start["evaluate_metric_with_fallback(metric_name, input)"] --> G1["Try Groq (openai/gpt-oss-20b)\nAttempt 1..2 (5s backoff on retryable)"]
    G1 -->|"Success"| SaveG["Return score, provider='groq'"]
    G1 -->|"Non-retryable or 2 attempts failed"| M1["Switch to Gemini (gemini-3.5-flash-lite)\nAttempt 1..2 (5s backoff on retryable)"]
    M1 -->|"Success"| SaveM["Return score, provider='gemini'"]
    M1 -->|"Failed"| Fail["Return score=None, provider=None, status='failed'"]
```

### 3. Configuration vs. Actual Execution (Critical Distinction)
- **Provider configured:** Both Groq (`openai/gpt-oss-20b`) and Gemini (`gemini-3.5-flash-lite`) are configured in `ragas_evaluator.py`.
- **Provider selected as primary:** Groq.
- **Provider actually executed in `ragas_results.json`:** **Groq executed all 10/10 evaluations across all 4 metrics (40/40). Gemini executed 0/10.**
- **Fallback activation status:** In `ragas_results.json`, Gemini fallback was **never triggered** because Groq succeeded on every metric. While `backend/app/test_groq_fallback.py` exists for simulating a `429` error on `LLMService`, **live Gemini fallback activation in `ragas_evaluator.py` is currently an unverified test scenario.**

### 4. Reliability & Trade-Offs
- **Why Groq primary for RAGAS, Gemini primary for `/ask`:** Groq delivers very fast structured JSON evaluation at low latency, while Gemini handles multimodal vision natively (`ImageCaptionService`, `VisionService`) and serves as primary answer generator.
- **Judge variance:** Different LLMs (`openai/gpt-oss-20b` vs. `gemini-3.5-flash-lite`) can score borderline Faithfulness or Context Precision differently; LLM-as-a-judge scores are useful directional signals, not absolute ground truth.

### 5. Recommended Future Fallback Verification Test
1. Use an isolated test environment (do not alter production `.env`).
2. Simulate a Groq `429` or `503` error in `evaluate_with_provider` for one metric (e.g., via `unittest.mock.patch` on `GROQ_METRICS["faithfulness"].ascore`).
3. Run `evaluate_metric_with_fallback` on a single test item.
4. Confirm Gemini receives the request, returns a valid float score, and logs `"provider": "gemini"` in `ragas_checkpoint.json` / `ragas_results.json`.
