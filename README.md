# Helix support assistant

**Checkpoint 3 · Operations and evaluation · HOLD for rollout to 40 CSMs**

The assistant answers Helix support questions from Markdown documentation, PDF runbooks and HTML tickets. It returns an answer, supporting document paths and a confidence label. The latest candidate passed 41 of 50 customer-support checks. Its faithfulness score of 0.9615 falls short of the approximate 0.993 target.

[LangSmith V6 experiment](https://aws.smith.langchain.com/o/4731ab6d-b0a9-42db-93c2-f662224cdb49/datasets/fabddbfe-b91e-4381-ac5a-5504eaf3f437/compare?selectedSessions=3d3786f9-f5e8-45ef-a466-938560f965f9) · [Phoenix analysis](ops/phoenix/analysis.md) · [Monitoring plan](ops/monitoring/monitoring_spec.md) · [Production decision](reports/production_readiness.md)

- **LangSmith tracing project** — [helix-rag-checkpoint-3](https://aws.smith.langchain.com/o/4731ab6d-b0a9-42db-93c2-f662224cdb49/a/helix-rag-checkpoint-3/projects/p/f063ca6f-52e3-435e-b803-d9ee285da182)
- **LangSmith evaluation dataset** — [helix-rag-v1.0](https://aws.smith.langchain.com/o/4731ab6d-b0a9-42db-93c2-f662224cdb49/a/-/datasets/fabddbfe-b91e-4381-ac5a-5504eaf3f437)
- **Loom walkthrough** — Add the public or unlisted recording URL here before submission.

## What changed since Module 1

I added LangSmith tracing and versioned evaluations to the original RAG pipeline, then used Phoenix traces to locate evidence lost during reranking. I added two Great Expectations suites covering 13 rules, tested both failure paths and compared five versus eight final chunks. The monitoring plan defines alert thresholds and response procedures for a future pilot. Live alerting remains unimplemented.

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

LangSmith traces ingestion and question answering. Phoenix captures the instrumented query path, including retrieval, reranking and generation.

## Ingestion

### Document Format Handling

| Format      | Loader              | Processing                                            |
| ----------- | ------------------- | ----------------------------------------------------- |
| Markdown    | TextLoader          | Extracts raw text                                     |
| PDF         | PyPDFLoader         | Extracts text page by page                            |
| Scanned PDF | PyMuPDF + Tesseract | Uses OCR at 300 DPI when extracted page text is empty |
| HTML        | BSHTMLLoader        | Extracts text from HTML documents                     |

Each chunk receives a `doc_id` containing its relative path under `corpus/`.

### PII Redaction

After loading, the pipeline replaces emails, SSNs, credit-card-like numbers, and US phone numbers with `[EMAIL]`, `[SSN]`, `[CREDIT_CARD]`, and `[US_PHONE]`. Great Expectations later fails ingestion if any of those patterns remain in chunk text.

### Chunking Strategy

The application uses LangChain's `RecursiveCharacterTextSplitter`:

- **Chunk size:** 1,000 characters
- **Chunk overlap:** 200 characters

A 1,000-character chunk balances context preservation with retrieval specificity. The 200-character overlap helps keep related sentences together across chunk boundaries.

Each chunk also receives a deterministic ID of the form `{doc_id}:{chunk_index}`. Re-ingesting the same corpus upserts the same IDs.

### Data quality contract

| Great Expectations rule                                    | Failure it catches                                                   |
| ---------------------------------------------------------- | -------------------------------------------------------------------- |
| Non-null `doc_id`, `chunk_id`, `source` and `content` (4)  | Missing provenance, identifier or text                               |
| Unique `chunk_id` (1)                                      | Two chunks competing for the same upsert ID                          |
| Length 1–1,000 characters (1)                              | Empty chunks or splitter overflow                                    |
| Median length 600–1,000 characters (1)                     | A batch dominated by unusually short fragments or a changed splitter |
| No matching email, US phone, SSN or card-like patterns (4) | Residual matches after redaction                                     |
| Present embedding dimension and exactly 1,536 values (2)   | Missing vectors or incompatible dimensions                           |

The reported batch passed [11 chunk checks](ops/data_quality/results/chunk_validation.json) and [2 embedding checks](ops/data_quality/results/embedding_validation.json). Ingestion stops before embedding on a failed chunk suite and before upsert on a failed embedding suite. The standalone runner writes each completed suite's report and exits nonzero on failure. In CI, use that exit code to block promotion and retain the reports. A skipped suite may leave an older report on disk. Check timestamps before treating both as current.

Regex checks can miss sensitive data or remove useful public contact details. Q035 lost its required support address. Stable chunk IDs also leave obsolete positions behind when documents shrink. See the [risk controls](reports/production_readiness.md).

## Retrieval Strategy

### Baseline Retrieval

Baseline retrieval uses OpenAI `text-embedding-3-small` and Pinecone cosine similarity. For each query, the system retrieves the top 5 chunks from the configured Pinecone namespace and passes them to generation.

### Retrieval with Reranking

The default pipeline:

1. Retrieve the top 15 candidate chunks with vector search.
2. Rerank those candidates against the original query with Pinecone `pinecone-rerank-v0`.
3. Keep the 8 highest-ranked chunks.
4. Pass those chunks to generation.

`BGE_RERANKER_MODEL` (`bge-reranker-v2-m3`) is still defined in `retrieve.py`. The live rerank call uses `pinecone-rerank-v0`. An earlier BGE run exhausted a monthly rerank quota; that incident is documented in the [monitoring plan](ops/monitoring/monitoring_spec.md).

### Why Reranking?

Vector similarity is effective at finding semantically related chunks, but it does not always put the most useful chunk first. Reranking scores each candidate against the original question. It can promote a relevant passage or discard it. It cannot recover a relevant chunk that never appeared in the initial 15.

Reranking adds latency, cost and a dependency on provider capacity. A quota error can prevent the entire request from reaching generation.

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

The interactive demo is `demo.py`. It uses reranking by default and prints the structured response plus retrieved source IDs.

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

### Retrieval evaluation

The [earlier retrieval baseline](ops/evaluations/results/baseline.json) averaged 86.33% source recall, 98% hit rate and 804 ms retrieval latency over 50 questions. This is a separate experiment from V4. For each question, divide the number of distinct expected document paths in the first k chunks by the number of distinct expected paths. Average those ratios across questions. A hit means at least one match. Repeated chunks from one path count once. Finding the right document does not establish that the relevant passage reached the model.

### LangSmith evaluation and judge calibration

Each example in `helix-rag-v1.0` has a question, reference answer, expected sources, scoring notes and metadata. The target receives the question alone. Reference answers and notes are available to evaluation only.

- **RAGAS faithfulness** checks whether retrieved passages support generated claims.
- **RAGAS answer relevancy** checks whether the response addresses the question.
- **Custom CSM v2** awards one point only when all applicable criteria pass. The judge checks correctness, completeness, actionability, policy compliance and unsupported commitments against the reference, scoring notes and retrieved context.

I reviewed six cases against the scoring notes and passages. Q032 omitted a documented mobile limitation. Q037 exposed a possible mismatch between an outbound webhook question and an inbound reference. Adding context to the judge changed eight failures to passes and three passes to failures on the same 50 answers. The score moved from 32/50 to 37/50 through grading changes alone. This review identifies calibration issues without establishing independent judge accuracy.

### Experiment results

All three completed runs used 50 questions, `gpt-6-luna`, namespace `checkpoint-3-v2`, 15 initial candidates and `pinecone-rerank-v0`. A separate BGE experiment encountered a monthly quota error and is excluded.

| Measure               |     V4 |     V5 | [V6](https://aws.smith.langchain.com/o/4731ab6d-b0a9-42db-93c2-f662224cdb49/datasets/fabddbfe-b91e-4381-ac5a-5504eaf3f437/compare?selectedSessions=3d3786f9-f5e8-45ef-a466-938560f965f9) |
| --------------------- | -----: | -----: | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------: |
| Prompt / final chunks | v2 / 5 | v3 / 5 |                                                                                                                                                                                   v2 / 8 |
| Faithfulness          | 0.9703 | 0.9586 |                                                                                                                                                                                   0.9615 |
| Answer relevancy      | 0.7631 | 0.7400 |                                                                                                                                                                                   0.7511 |
| Custom CSM v2         |  39/50 |  40/50 |                                                                                                                                                                                    41/50 |
| Mean source recall    | 88.33% | 88.33% |                                                                                                                                                                                   92.00% |
| Mean latency          | 3.66 s | 3.91 s |                                                                                                                                                                                   3.70 s |
| Mean recorded tokens  |  1,594 |  1,710 |                                                                                                                                                                                    2,149 |

**Version correction.** V6 used prompt v2. The experiment owner confirmed the exported v3 label was stale. Preserve the export and use the actual prompt when reproducing V6.

V4 and V6 shared the same first five passages on every question. Expanding to eight recovered missing sources for Q012, Q017, Q036 and Q049. The CSM pass rate rose four percentage points, while faithfulness fell 0.0088 and average token use rose 34.8%. These are single runs. Q049 recovered a source but still omitted the no-backfill rule.

### Automated Testing

All nine tests passed in the latest local run. The suite covers the following behaviors.

- Document loading
- Document chunking
- Complete ingestion with mocked embeddings and Pinecone
- Baseline retrieval across all 50 questions
- Reranking retrieval across all 50 questions, expecting 1 to 8 chunks
- Structured answer generation
- End-to-end evaluation harness execution
- Chunk-validation failure stops ingestion before embedding
- Embedding-validation failure stops ingestion before index upsert

## Phoenix findings

The [trace analysis](ops/phoenix/analysis.md) covers ten distinct questions, including Q001. In Q044, [vector search](ops/phoenix/q044-vector-search.png) ranked the authentication degradation runbook fifth. [BGE reranking](ops/phoenix/q044-reranking.png) removed it and kept five chunks from two other documents. Q039 showed a separate failure. The prompt contained the billing alert thresholds but the answer omitted them.

After switching rerankers because of quota exhaustion, I tested a larger final context. V4 versus V6 measures that change on the new reranker. It does not isolate the effect of switching providers or models.

## Monitoring priorities

These are proposed warnings. The [monitoring specification](ops/monitoring/monitoring_spec.md) defines critical limits, windows, escalation and recovery.

| Signal                              | Warning                                            | Rationale                                                                     |
| ----------------------------------- | -------------------------------------------------- | ----------------------------------------------------------------------------- |
| Mean faithfulness                   | Below 0.95 on a complete evaluation                | Detect deterioration from 0.9615. Release approval uses a stricter threshold. |
| CSM pass rate                       | 39 or fewer passes in 50                           | Two lost passes leave little margin above the required 38.                    |
| End-to-end p95                      | Above 8 s for 10 minutes with at least 20 requests | V6 p95 was 6.68 s. Look for sustained slowdowns.                              |
| Model quota                         | 80% used or insufficient reserve before a run      | A previous BGE evaluation exhausted the monthly allowance.                    |
| Recorded cost per successful answer | Above USD 0.00045 over 50 completed requests       | V6 averaged USD 0.000363. Watch for longer prompts and retry costs.           |

## Production decision

**HOLD.** Three findings would change the decision.

1. A reproducible 50-question evaluation meets both the CSM and faithfulness requirements with comparable judge settings.
2. Human review confirms fixes for critical omissions and the public contact redaction issue without exposing customer data.
3. A supervised pilot and failure drills demonstrate acceptable latency, quota handling, monitoring and rollback.

See the [readiness report](reports/production_readiness.md) for the evidence and proposed acceptance tests.

## How to Run

### Prerequisites

- Python 3.12
- uv
- Tesseract OCR (macOS: `brew install tesseract`)
- OpenAI API key
- Pinecone API key
- LangSmith API key for tracing and Checkpoint 3 evals
- Phoenix running locally on port 6006 if you want traces from `ops/phoenix/instrument.py`

### 1. Install dependencies

From the repository root on macOS, install Tesseract if needed. Use the committed lockfile.

```bash
brew install tesseract
uv sync --locked
cp -n .env.example .env
```

### 2. Configure the environment

Set `OPENAI_API_KEY`, `PINECONE_API_KEY` and `LANGSMITH_API_KEY` in your local `.env`. Keep secrets out of Git. Use the following settings for the checkpoint environment.

```dotenv
PINECONE_NAMESPACE=checkpoint-3-v2
LANGSMITH_TRACING=true
LANGSMITH_PROJECT=helix-rag-checkpoint-3
LANGSMITH_ENDPOINT=https://aws.api.smith.langchain.com
PHOENIX_COLLECTOR_ENDPOINT=http://localhost:6006
```

The commands below use the repository root and `src` for imports. Live queries, embedding validation, ingestion, integration tests and evaluations can consume provider credits. Check reranker capacity before running the full suite.

### 3. Ingest documents

Loads `corpus/`, validates chunks and embeddings, and upserts into Pinecone index `rag-homework` in the namespace selected by the upsert call. Verify that both ingestion and retrieval point to `checkpoint-3-v2` before writing.

```bash
PYTHONPATH=src:. uv run --env-file .env python -m rag_homework.ingest
```

Optional standalone validation without upserting:

```bash
PYTHONPATH=src:. uv run --env-file .env python -m ops.data_quality.run_validations
```

### 4. Run a sample query

```bash
PYTHONPATH=src:. uv run --env-file .env python -c 'from rag_homework.pipeline import main; print(main("How much does the Pro plan cost?")["response"])'
```

Interactive demo:

```bash
PYTHONPATH=src:. uv run --env-file .env python demo.py
```

Type `exit` to quit.

### 5. Run Module 1 evaluations

Reads `src/evals/test_set.json` and writes reports under `src/evals/results/`.

```bash
mkdir -p src/evals/results && PYTHONPATH=src:. uv run --env-file .env python -m evals.harness
```

Frozen Module 1 reports are also stored in `reports/module_1/`.

### 6. Run retrieval evaluation

```bash
PYTHONPATH=src:. uv run --env-file .env python -m ops.evaluations.retrieval_eval
```

### 7. Run LangSmith evaluations

Create or update the dataset, then run the experiment:

```bash
PYTHONPATH=src:. uv run --env-file .env python -m ops.langsmith.setup
PYTHONPATH=src:. uv run --env-file .env python -m ops.langsmith.run_evals
```

### 8. Capture Phoenix traces

In one terminal, start the local server and leave it running.

```bash
uv run phoenix serve
```

In a second terminal, run the sample and open [Phoenix](http://localhost:6006). Verify ten distinct question IDs and inspect the search, reranking and generation spans. The server and instrumented process start separately in this setup.

```bash
PYTHONPATH=src:. uv run --env-file .env python -m ops.phoenix.instrument
```

### 9. Run tests

```bash
PYTHONPATH=src:. uv run --env-file .env python -m pytest tests/ -v
```

The integration tests use live provider APIs and can consume credits. The evaluation smoke test can overwrite `src/evals/results/baseline.json`. Keep the frozen Module 1 results in `reports/module_1/`.

To check which tests pytest finds without running them, use the following command. Module imports may still contact Pinecone.

```bash
PYTHONPATH=src:. uv run --env-file .env python -m pytest tests/ --collect-only -q
```

## What I would do with another week

First, rescore the frozen baseline and candidate under identical judge settings. Then test retrieval diversity or hybrid keyword search on missed sources, keeping the same prompt and candidate budget. Finally, repeat the evaluation to estimate variance, record prompt hashes and exercise quota exhaustion and rollback before a supervised pilot.
