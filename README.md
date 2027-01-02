# RAG-HOMEWORK-PROJECT

## Project Overview

A Retrieval-Augmented Generation (RAG) application that answers Helix support questions from product documentation, operational runbooks, and support tickets. The system loads Markdown, PDF, and HTML documents, including scanned PDFs through OCR. It redacts common PII, validates chunks and embeddings with Great Expectations, and stores vectors in Pinecone. Retrieval uses OpenAI embeddings, Pinecone search, and Pinecone reranking. Generation uses LangChain structured output with sources and confidence. LangSmith and Arize Phoenix provide tracing and evaluation.

The original Module 1 evaluation used 50 test questions, RAGAS, and a baseline-versus-reranking comparison. Later work added data-quality gates, retrieval recall and hit metrics, LangSmith experiments, a custom CSM judge, and a monitoring specification.

## Architecture

```mermaid
flowchart TD
    A[PDF, Markdown, HTML] --> B[Document Loaders]
    B --> C[OCR if scanned PDF]
    C --> D[PII Redaction]
    D --> E[Text Chunking]
    E --> F[Deterministic Chunk IDs]
    F --> G[Great Expectations: chunks]
    G --> H[OpenAI Embeddings]
    H --> I[Great Expectations: embeddings]
    I --> J[(Pinecone Vector Store)]

    K[User Query] --> L[Query Embedding]
    L --> M[Vector Search]
    J --> M
    M --> N[Top 15 Chunks]
    N --> O[Pinecone Reranker]
    O --> P[Top 8 Chunks]
    P --> Q[LLM Generation]
    K --> Q
    Q --> R[Structured Response]
    R --> S[Answer, Sources, Confidence]
```

Ingestion, retrieval, reranking, and generation are traced with LangSmith `@traceable` and OpenTelemetry spans for Phoenix.

## Ingestion

### Document Format Handling

| Format      | Loader              | Processing                                 |
| ----------- | ------------------- | ------------------------------------------ |
| Markdown    | TextLoader          | Extracts raw text                          |
| PDF         | PyPDFLoader         | Extracts text page by page                 |
| Scanned PDF | PyMuPDF + Tesseract | Uses OCR at 300 DPI when extracted page text is empty |
| HTML        | BSHTMLLoader        | Extracts text from HTML documents          |

Each chunk receives a `doc_id` containing its relative path under `corpus/`.

### PII Redaction

After loading, the pipeline replaces emails, SSNs, credit-card-like numbers, and US phone numbers with `[EMAIL]`, `[SSN]`, `[CREDIT_CARD]`, and `[US_PHONE]`. Great Expectations later fails ingestion if any of those patterns remain in chunk text.

### Chunking Strategy

The application uses LangChain's `RecursiveCharacterTextSplitter`:

- **Chunk size:** 1,000 characters
- **Chunk overlap:** 200 characters

A 1,000-character chunk balances context preservation with retrieval specificity. The 200-character overlap helps keep related sentences together across chunk boundaries.

Each chunk also receives a deterministic ID of the form `{doc_id}:{chunk_index}`. Re-ingesting the same corpus upserts the same IDs.

### Data Quality Gates

Ingestion runs two Great Expectations suites before writing to Pinecone:

**Chunk suite (`helix_data_quality`)** — 11 expectations:

- `doc_id`, `chunk_id`, `content`, and `source` are present
- `chunk_id` values are unique
- chunk length is between 1 and 1,000 characters
- median chunk length is between 600 and 1,000
- content does not match the four PII regexes

**Embedding suite (`helix_embeddings_quality`)** — 2 expectations:

- embedding dimension is present
- every embedding has dimension 1,536

Results are written to `ops/data_quality/results/chunk_validation.json` and `ops/data_quality/results/embedding_validation.json`. A failed suite raises an error and skips the Pinecone upsert.

The latest saved reports show both suites passing.

### Trade-offs

The chunking configuration was selected as a reasonable starting point. PII redaction can also mask public support addresses that appear in the corpus, which can make a grounded answer look incomplete if the original address was expected.

## Retrieval Strategy

### Baseline Retrieval

Baseline retrieval uses OpenAI `text-embedding-3-small` and Pinecone cosine similarity. For each query, the system retrieves the top 5 chunks from the configured Pinecone namespace and passes them to generation.

### Retrieval with Reranking

The default pipeline:

1. Retrieve the top 15 candidate chunks with vector search.
2. Rerank those candidates against the original query with Pinecone `pinecone-rerank-v0`.
3. Keep the 8 highest-ranked chunks.
4. Pass those chunks to generation.

`BGE_RERANKER_MODEL` (`bge-reranker-v2-m3`) is still defined in `retrieve.py`. The live rerank call uses `pinecone-rerank-v0`. An earlier BGE run exhausted a monthly rerank quota; that incident is documented in `monitoring_spec.md`.

### Why Reranking?

Vector similarity is effective at finding semantically related chunks, but it does not always put the most useful chunk first. Reranking scores each candidate against the original question. It improves ranking without a separate keyword index. It cannot recover a relevant chunk that never appeared in the initial 15.

### Module 1 Before vs. After

These frozen Module 1 results used the earlier pipeline: BGE reranking and 5 final chunks. They are stored in `reports/module_1/` and `src/evals/results/`.

| Metric            | Baseline | Reranking | Change |
| ----------------- | -------: | --------: | -----: |
| Faithfulness      |    0.943 |     0.941 | -0.002 |
| Answer Relevance  |    0.737 |     0.724 | -0.013 |
| Context Precision |    0.891 |     0.968 | +0.077 |

Reranking improved context precision by 7.7 percentage points. Faithfulness and answer relevance decreased slightly.

### Trade-offs

- Additional inference cost
- Increased retrieval latency
- Dependence on the initial candidate set
- Provider quota limits on rerank requests

## Generation

The current generator is `gpt-6-luna` with structured output against this schema:

- `answer`: string
- `sources`: list of document IDs
- `confidence`: `low`, `medium`, or `high`

The system prompt instructs the model to:

- answer only from retrieved context
- combine facts from multiple documents
- include conditions, limitations, exceptions, and next steps
- cite only supporting document IDs
- assign confidence from how completely the context supports the answer
- acknowledge missing or contradictory evidence

LangChain LCEL combines the prompt template with the structured-output model. Confidence is self-reported by the LLM.

The interactive demo is `demo.py`. It uses reranking by default and prints the structured response plus retrieved contexts.

## Evaluation Results

### Module 1 RAGAS Evaluation

The Module 1 harness evaluated 50 questions with ground-truth answers and expected sources.

- **Faithfulness:** whether the generated answer is supported by retrieved context
- **Answer Relevance:** how closely the generated answer addresses the question
- **Context Precision:** how well relevant chunks are ranked in the retrieved context

| Metric            | Baseline | Reranking | Required |
| ----------------- | -------: | --------: | -------: |
| Faithfulness      |    0.943 |     0.941 |   ≥ 0.70 |
| Answer Relevance  |    0.737 |     0.724 |      N/A |
| Context Precision |    0.891 |     0.968 |   ≥ 0.60 |

Both strategies exceeded the Module 1 thresholds. Re-running `src/evals/harness.py` today would use the current pipeline (`pinecone-rerank-v0`, 8 chunks, updated prompt), so the numbers would differ from this frozen table.

### Retrieval Evaluation

`ops/evaluations/retrieval_eval.py` scores expected-source recall and hit rate.

A saved baseline retrieval run over 50 questions is in `ops/evaluations/results/baseline.json`:

| Metric | Value |
| ------ | ----: |
| Average recall | 0.863 |
| Hit rate | 0.980 |
| Average precision | 0.272 |
| Average latency | 804 ms |

The current script evaluates `retrive_with_reranking` at depth 8 and writes `ops/evaluations/results/reranking_top8.json`.

### LangSmith Evaluation

Checkpoint 3 evaluation uses LangSmith dataset `helix-rag-v1.0` and three evaluators:

- RAGAS faithfulness
- RAGAS answer relevancy
- Custom CSM v2, a binary judge for correctness, completeness, actionability, policy compliance, and reliability

`ops/langsmith/run_evals.py` records model, reranker, namespace, prompt version, and `top_n=8`.

`monitoring_spec.md` compares two LangSmith runs that both used `gpt-6-luna`, namespace `checkpoint-3-v2`, `pinecone-rerank-v0`, and 15 candidates:

| Measure | V4 · 5 chunks | V6 · 8 chunks |
| ------- | ------------: | ------------: |
| Mean RAGAS faithfulness | 0.9703 | 0.9615 |
| Mean RAGAS answer relevancy | 0.7631 | 0.7511 |
| Custom CSM v2 | 39/50 | 41/50 |
| Mean expected-source recall | 88.33% | 92.00% |
| All expected sources recovered | 39/50 | 43/50 |
| Mean / p95 latency | 3.66 / 5.91 s | 3.70 / 6.68 s |
| Mean recorded tokens per run | 1,594 | 2,149 |
| Mean recorded cost per run, USD | 0.000287 | 0.000363 |

Eight chunks improved source coverage and CSM pass rate in that comparison. Faithfulness declined and token use rose. These are single-run measurements. The monitoring spec currently holds a 40-CSM rollout because V6 faithfulness is below the approximate release target derived from the Module 1 baseline.

### Automated Testing

The suite covers:

- Document loading
- Document chunking
- Complete ingestion with mocked embeddings and Pinecone
- Baseline retrieval across all 50 questions
- Reranking retrieval across all 50 questions, expecting 1 to 8 chunks
- Structured answer generation
- End-to-end evaluation harness execution
- Chunk-validation failure stops ingestion before embedding
- Embedding-validation failure stops ingestion before index upsert

### Representative Failure Cases

#### Failure Case 1 — Missing Relevant Context (Q020)

**Question:** What's the support response SLA on Pro?

**Expected answer:** 8 hours.

**Generated answer (baseline):** The provided context doesn’t specify a support response SLA for Pro. It only states that Enterprise customers without custom terms have a 1-hour response SLA.

**Analysis:** Baseline retrieval missed `product-docs/billing/plans.md`. The model stayed faithful to the retrieved context and could not answer correctly.

**Improvement:** The Module 1 reranking pipeline retrieved the correct document first. Context precision increased from 0.000 to 1.000, and answer relevance increased from 0.000 to 0.897.

#### Failure Case 2 — Incomplete Answer Generation (Q035)

**Question:** What do I do if I'm locked out by IP allowlist?

**Expected answer:** Contact support from an Owner or Admin email address to disable enforcement after identity verification. Prevent future lockouts by including an emergency CIDR and using VPN ranges.

**Generated answer:** Contact support@helix.io from the email address of any workspace Owner or Admin. Helix can disable enforcement after identity verification.

**Analysis:** Retrieval found the recovery instructions. The generated answer omitted the prevention steps. Faithfulness and context precision were 1.000; answer relevance was 0.216.

The later PII redaction step can also replace the public support address with `[EMAIL]`. That case is noted in `monitoring_spec.md`.

#### Failure Case 3 — Insufficient Retrieval Diversity (Q044)

**Question:** We're getting paged at 3am because production is failing on 401s but the API key wasn't rotated. What's the standard runbook?

**Expected answer:** Investigate API key deletion, permission changes, and possible authentication service degradation.

**Generated answer:** Check the workspace audit log to see whether the key was deleted. Deleted keys cannot be restored; generate a new key and deploy it to production. To reduce the chance of recurrence, use scoped keys and restrict key-deletion permissions to Admins/Owners.

**Analysis:** Retrieved chunks were concentrated in one support ticket and a rate-limit runbook. The authentication-degradation runbook was missing from the final context. Context precision was 1.000; answer relevance was 0.218.

## Observability and Monitoring

- **LangSmith:** ingestion and RAG functions are `@traceable`. Tracing is enabled with `LANGSMITH_TRACING=true`.
- **Phoenix:** `ops/phoenix/instrument.py` registers OpenTelemetry export to `http://localhost:6006/v1/traces` and runs a sample of evaluation questions. Retrieval and reranking create spans named `Vector Search` and `Reranking`.
- **Monitoring spec:** `monitoring_spec.md` proposes quality, reliability, quota, and cost alerts. No live alerts are deployed.

## How to Run

### Prerequisites

- Python 3.12
- uv
- Tesseract OCR (macOS: `brew install tesseract`)
- OpenAI API key
- Pinecone API key
- LangSmith API key for tracing and Checkpoint 3 evals
- Phoenix running locally on port 6006 if you want traces from `ops/phoenix/instrument.py`

### 1. Clone the repository

```bash
git clone REPOSITORY_URL rag-homework && cd rag-homework
```

### 2. Install dependencies

```bash
brew install tesseract && uv sync
```

Create a `.env` file in the project root:

```env
OPENAI_API_KEY=your_openai_api_key
PINECONE_API_KEY=your_pinecone_api_key
PINECONE_NAMESPACE=checkpoint-3-v2

LANGSMITH_API_KEY=your_langsmith_api_key
LANGSMITH_TRACING=true
LANGSMITH_PROJECT=helix-rag-checkpoint-3
LANGSMITH_ENDPOINT=https://aws.api.smith.langchain.com
```

Use `PYTHONPATH=src:.` for every command below so both `src/` packages and top-level `ops/` imports resolve.

### 3. Ingest documents

Loads `corpus/`, validates chunks and embeddings, and upserts into Pinecone index `rag-homework` in `PINECONE_NAMESPACE`.

```bash
PYTHONPATH=src:. uv run python src/rag_homework/ingest.py
```

Optional standalone validation without upserting:

```bash
PYTHONPATH=src:. uv run python ops/data_quality/run_validations.py
```

### 4. Run a sample query

```bash
PYTHONPATH=src:. uv run python -c 'from rag_homework.pipeline import main; print(main("How much does the Pro plan cost?")["response"])'
```

Interactive demo:

```bash
PYTHONPATH=src:. uv run python demo.py
```

Type `exit` to quit.

### 5. Run Module 1 evaluations

Reads `src/evals/test_set.json` and writes reports under `src/evals/results/`.

```bash
mkdir -p src/evals/results && PYTHONPATH=src:. uv run python src/evals/harness.py
```

Frozen Module 1 reports are also stored in `reports/module_1/`.

### 6. Run retrieval evaluation

```bash
PYTHONPATH=src:. uv run python ops/evaluations/retrieval_eval.py
```

### 7. Run LangSmith evaluations

Create or update the dataset, then run the experiment:

```bash
PYTHONPATH=src:. uv run python ops/langsmith/setup.py
PYTHONPATH=src:. uv run python ops/langsmith/run_evals.py
```

### 8. Capture Phoenix traces

Start Phoenix on port 6006, then:

```bash
PYTHONPATH=src:. uv run python ops/phoenix/instrument.py
```

### 9. Run tests

```bash
PYTHONPATH=src:. uv run pytest src/tests tests
```

Run every command from the project root.

## What I Would Do With Another Week

### 1. Re-score the current pipeline on the frozen Module 1 harness

The saved RAGAS table reflects the earlier BGE / 5-chunk configuration. A fresh run of the current 8-chunk `pinecone-rerank-v0` pipeline would make Module 1 and Checkpoint 3 numbers comparable.

### 2. Close the faithfulness gap before a wider rollout

V6 improved CSM pass rate and source recall, and faithfulness remained below the monitoring-spec release target. I would inspect the lowest-scoring answers, then adjust context size or prompt wording and repeat the 50-question run.

### 3. Add hybrid search

`rank-bm25` is already a project dependency and is unused. Combining BM25 with vector search could help exact identifiers, error codes, and product names.

### 4. Improve retrieval diversity

Q044 still needs information from more than one document family. Multi-query retrieval or a diversity constraint on the final context would target that failure mode.

### 5. Harden evaluation and operations

Repeat LangSmith runs to measure judge variance, record prompt hashes with experiment metadata, add retry handling around provider quota errors, and implement the monitoring-spec alerts after the proposed thresholds are approved.
