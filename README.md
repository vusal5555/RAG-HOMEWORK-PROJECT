# RAG-HOMEWORK-PROJECT

#Project Overview

A Retrieval-Augmented Generation (RAG) application that answers questions using a knowledge base of product documentation, operational runbooks, and support tickets. The system supports Markdown, PDF, and HTML documents, including scanned PDFs through OCR. It uses OpenAI embeddings, Pinecone for vector storage and retrieval, and LangChain for structured answer generation with sources and confidence levels. A reranking model improves the relevance ranking of retrieved chunks before generation. The application was evaluated against 50 test questions using RAGAS and validated through seven passing pytest tests.

#Architecture diagram

## Architecture

```mermaid
flowchart TD
    A[PDF, Markdown, HTML] --> B[Document Loaders]
    B --> C[OCR if scanned PDF]
    C --> D[Text Chunking]
    D --> E[OpenAI Embeddings]
    E --> F[(Pinecone Vector Store)]

    G[User Query] --> H[Query Embedding]
    H --> I[Vector Search]
    F --> I
    I --> J[Top 15 Chunks]
    J --> K[BGE Reranker]
    K --> L[Top 5 Chunks]
    L --> M[LLM Generation]
    G --> M
    M --> N[Structured Response]
    N --> O[Answer, Sources, Confidence]
```

## Chunking Strategy

The application uses LangChain's `RecursiveCharacterTextSplitter` with the following configuration:

- **Chunk size:** 1,000 characters
- **Chunk overlap:** 200 characters

A chunk size of 1,000 characters balances context preservation with retrieval specificity. Smaller chunks may lose important context, while larger chunks may introduce irrelevant information.

The 200-character overlap helps preserve information across chunk boundaries, reducing the risk of separating related sentences or instructions.

### Document Format Handling

| Format      | Loader              | Processing                                 |
| ----------- | ------------------- | ------------------------------------------ |
| Markdown    | TextLoader          | Extracts raw text                          |
| PDF         | PyPDFLoader         | Extracts text page by page                 |
| Scanned PDF | PyMuPDF + Tesseract | Uses OCR when extracted page text is empty |
| HTML        | BSHTMLLoader        | Extracts text from HTML documents          |

All documents are processed into a consistent format before chunking. Each chunk receives a `doc_id` containing its relative file path, allowing the system to identify and cite source documents.

### Trade-offs

The chunking configuration was selected as a reasonable starting point rather than through systematic experimentation. Future evaluations could compare different chunk sizes and overlaps to determine which configuration provides the best retrieval performance.

## Retrieval Strategy

### Baseline Retrieval

The baseline approach uses semantic vector search with OpenAI's `text-embedding-3-small` embedding model and Pinecone's cosine similarity search.

For each user query, the system retrieves the top 5 most similar chunks and passes them to the generation model.

### Retrieval with Reranking

To improve retrieval quality, I implemented reranking using Pinecone's `bge-reranker-v2-m3` model.

The improved retrieval pipeline works as follows:

1. Retrieve the top 15 candidate chunks using vector search.
2. Score each candidate against the original user query using the reranking model.
3. Select the 5 highest-ranked chunks.
4. Pass the selected chunks to the generation model.

### Why Reranking?

Vector similarity search is effective at identifying semantically similar documents, but it does not always rank the most relevant chunks first.

Reranking provides a more detailed relevance assessment of each candidate chunk against the original question. I chose this approach because it improves relevance ranking without requiring an additional keyword index or query rewriting mechanism.

### Before vs. After

Both strategies were evaluated using the same 50-question dataset.

| Metric            | Baseline | Reranking | Change |
| ----------------- | -------: | --------: | -----: |
| Faithfulness      |    0.943 |     0.941 | -0.002 |
| Answer Relevance  |    0.737 |     0.724 | -0.013 |
| Context Precision |    0.891 |     0.968 | +0.077 |

Reranking improved context precision by 7.7 percentage points, indicating that relevant chunks were ranked more effectively.

However, faithfulness and answer relevance decreased slightly. This demonstrates that improving retrieval ranking does not necessarily improve every generation metric.

### Trade-offs

- Additional inference cost.
- Increased retrieval latency.
- Dependence on the initial candidate set: reranking cannot recover relevant chunks that were not initially retrieved.

Despite these trade-offs, reranking achieved a measurable improvement in context precision while maintaining faithfulness above the required threshold.

### Generation Prompt

YSTEM_PROMPT = """
You are a helpful assistant that can answer questions about the user's message.
You can use the following context to answer the question:
{context}

Answer only using the provided context.

Sources:

- Return only document IDs that directly support your answer.
- Never invent source IDs.

Confidence:

- High: The context directly and completely answers the question.
- Medium: The context partially answers the question.
- Low: The context is insufficient or contradictory.

If the context does not contain the answer, acknowledge
that you have insufficient information.
"""

USER_MESSAGE = """
{user_message}

### Prompt Design and Reasoning

The generation prompt is structured around four principles:

- **Grounding:** The model is instructed to answer using the retrieved context to reduce hallucinations.
- **Source attribution:** Each retrieved chunk includes its document ID, enabling the model to cite supporting documents.
- **Uncertainty handling:** The model assigns a confidence level based on the availability and completeness of supporting evidence.
- **Structured output:** A Pydantic schema enforces a consistent response containing `answer`, `sources`, and `confidence`.

The system prompt defines the model's behavior and constraints, while the user prompt provides the question and retrieved context.

LangChain's LCEL combines the prompt template with the structured-output language model.

One limitation is that confidence is self-reported by the LLM rather than independently calibrated. Therefore, a high confidence value does not guarantee factual correctness.

## Evaluation Results

The application was evaluated using a dataset of 50 questions with ground-truth answers and expected source documents. Both baseline retrieval and retrieval with reranking were evaluated using RAGAS.

### Evaluation Metrics

- **Faithfulness:** Measures whether the generated answer is supported by the retrieved context.
- **Answer Relevance:** Measures how closely the generated answer addresses the original question.
- **Context Precision:** Measures how effectively relevant chunks are ranked within the retrieved context.

### Results

| Metric            | Baseline | Reranking | Required |
| ----------------- | -------: | --------: | -------: |
| Faithfulness      |    0.943 |     0.941 |   ≥ 0.70 |
| Answer Relevance  |    0.737 |     0.724 |      N/A |
| Context Precision |    0.891 |     0.968 |   ≥ 0.60 |

Both retrieval strategies exceeded the required evaluation thresholds.

Reranking improved context precision by 7.7 percentage points, while faithfulness and answer relevance decreased slightly. This suggests that improved retrieval ranking does not necessarily translate into improved generation quality.

### Automated Testing

All seven pytest tests passed, covering:

- Document loading
- Document chunking
- Complete ingestion workflow with mocked external services
- Baseline retrieval across all 50 questions
- Reranking retrieval across all 50 questions
- Structured answer generation
- End-to-end evaluation harness execution

### Representative Failure Cases

#### Failure Case 1 — Missing Relevant Context (Q020)

**Question:** What's the support response SLA on Pro?

**Expected answer:** 8 hours.

**Generated answer (baseline):** The provided context doesn’t specify a support response SLA for Pro. It only states that Enterprise customers without custom terms have a 1-hour response SLA.

**Analysis:** The baseline retrieval strategy failed to retrieve `product-docs/billing/plans.md`, which contains the correct answer. Instead, it retrieved documents discussing other SLA policies.

The model remained faithful to its retrieved context but could not answer the question correctly.

**Improvement:** The reranking pipeline retrieved the correct document in first position, resulting in the correct answer. Context precision increased from 0.000 to 1.000, and answer relevance increased from 0.000 to 0.897.

#### Failure Case 2 — Incomplete Answer Generation (Q035)

**Question:** What do I do if I'm locked out by IP allowlist?

**Expected answer:** Contact support from an Owner or Admin email address to disable enforcement after identity verification. Prevent future lockouts by including an emergency CIDR and using VPN ranges.

**Generated answer:** Contact support@helix.io from the email address of any workspace Owner or Admin. Helix can disable enforcement after identity verification.

**Analysis:** The system successfully retrieved the relevant documentation, including recovery instructions and prevention recommendations. However, the generated answer omitted the preventive measures included in the ground-truth answer.

Despite achieving faithfulness and context precision scores of 1.000, answer relevance was only 0.216. The omission demonstrates incomplete generation, although the low relevance score may also reflect evaluator variability.

**Proposed improvement:** Experiment with prompt instructions that encourage complete answers containing relevant recovery steps and preventive measures.

#### Failure Case 3 — Insufficient Retrieval Diversity (Q044)

**Question:** We're getting paged at 3am because production is failing on 401s but the API key wasn't rotated. What's the standard runbook?

**Expected answer:** Investigate API key deletion, permission changes, and possible authentication service degradation.

**Generated answer:** Check the workspace audit log to see whether the key was deleted. Deleted keys cannot be restored; generate a new key and deploy it to production. To reduce the chance of recurrence, use scoped keys and restrict key-deletion permissions to Admins/Owners.

**Analysis:** Three of the five retrieved chunks came from the same support ticket, while the remaining two came from a rate-limit runbook. The retrieval results lacked sufficient diversity to cover alternative causes of authentication failures.

The baseline retrieved the authentication degradation runbook, but the reranking pipeline did not retain it in the final context.

Although context precision was 1.000, the answer was incomplete and achieved an answer relevance score of only 0.218.

**Proposed improvement:** Experiment with multi-query retrieval, document diversity constraints, or a larger final context window. Introduce context recall as an additional evaluation metric to measure whether all necessary information has been retrieved.

## How to Run

### Prerequisites

- Python 3.12
- uv
- Tesseract OCR (macOS: `brew install tesseract`)
- OpenAI API key
- Pinecone API key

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
```

### 3. Ingest documents

Loads `corpus/` and writes chunks to the Pinecone index `rag-homework`.

```bash
PYTHONPATH=src uv run python src/rag_homework/ingest.py
```

### 4. Run a sample query

Uses reranking by default and prints the structured answer (`answer`, `sources`, `confidence`).

```bash
PYTHONPATH=src uv run python -c 'from rag_homework.pipeline import main; print(main("How much does the Pro plan cost?")["response"])'
```

### 5. Run evaluations

Reads `src/evals/test_set.json` and writes reports under `src/evals/results/`.

```bash
mkdir -p src/evals/results && PYTHONPATH=src uv run python src/evals/harness.py
```

- `baseline.json`
- `reranking.json`
- `summary.md`

### 6. Run tests

```bash
PYTHONPATH=src uv run pytest src/tests
```

Run every command from the project root.

## What I Would Do With Another Week

### 1. Improve Evaluation Coverage

Introduce context recall, answer correctness, and source attribution metrics. The current metrics do not fully capture whether the system retrieves all necessary information or whether the generated answer matches the ground truth.

Additionally, investigate inconsistent LLM judge scores and repeat evaluations to measure their reliability.

### 2. Implement Multi-Query Retrieval

Generate multiple variations of the original question to increase retrieval coverage. This could help answer complex questions that require information from multiple documents, as demonstrated by failure case Q044.

### 3. Experiment With Hybrid Search

Combine semantic search with keyword-based retrieval to improve matching for technical terminology, error codes, product names, and exact identifiers.

Compare hybrid search against the existing retrieval strategies using the same evaluation dataset.

### 4. Optimize Chunking and Retrieval Parameters

Experiment with different chunk sizes, overlaps, candidate counts, and final context sizes. The current configuration was selected as a reasonable starting point but has not been systematically optimized.

### 5. Improve Generation Reliability

Introduce stricter source validation, improve instructions for generating complete answers, and investigate more reliable confidence estimation.

### 6. Improve Production Readiness

Implement incremental indexing, deterministic document IDs to prevent duplicate records, API retry mechanisms, evaluation checkpoints, and structured logging.

Measure latency and token consumption to understand the trade-offs between retrieval quality, response time, and operational cost.
