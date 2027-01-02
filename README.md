# Helix support assistant

The assistant answers support questions using product guides, PDF runbooks
and support tickets. Each answer includes sources and a confidence
rating of low, medium or high.

**Decision: HOLD the rollout to 40 customer success managers (CSMs).**
The latest version passed 41 of 50 support checks. It still missed
important details, including what happens to failed webhooks after
a customer fixes their endpoint.

[Production decision](reports/production_readiness.md) ·
[Phoenix analysis](ops/phoenix/analysis.md) ·
[Monitoring plan](ops/monitoring/monitoring_spec.md)

- [Public LangSmith dataset and experiments][public]
  — Compare `helix-rag-evaluation-v6-64cfa9aa` with
  `helix-rag-evaluation-v7-a3ce258d` on the same 50 questions.
- Workspace links (access required) — [Tracing project][traces] ·
  [Dataset][data] · [V6][v6] · [V7][v7]
- Loom walkthrough — Recording link pending.

## What changed since Module 1

I added LangSmith to compare answers across versions and Phoenix to
see which passages reached the model. I also added 13 data checks,
tested how ingestion handles failures and compared five passages
against eight. The monitoring plan defines when to alert the team.
Live alerts are still pending.

## How it works

1. **Load and clean.** Read Markdown, HTML and PDFs. Use Tesseract OCR
   on PDF pages with no text. Mask common personal details.
2. **Split and validate.** Split text into chunks of up to 1,000
   characters with 200 characters of overlap. Each chunk gets an ID
   based on its file path and position. Repeated imports reuse IDs,
   but shorter files can leave old chunks behind.
3. **Index.** Create embeddings with `text-embedding-3-small`.
   Validate them before writing to Pinecone.
4. **Retrieve.** Vector search finds 15 candidates. The reranker
   `pinecone-rerank-v0` scores them against the question and keeps
   eight. The baseline uses the first five vector matches directly.
5. **Answer.** `gpt-6-luna` uses the selected passages, cites supporting
   files and flags missing evidence. The model rates its own confidence.

## Experiment results

Each run used the same 50 questions from `helix-rag-v1.0`. The assistant
received only the question. The evaluators could use the reference
answer, expected sources and scoring notes.

- **V4** used prompt v2 and five passages. It passed 39/50 support
  checks and scored 0.9703 for faithfulness.
- **V5** used stricter instructions with the same five passages.
  It passed 40/50, but faithfulness fell to 0.9586.
- **V6** used prompt v2 and eight passages. It passed 41/50.
  Faithfulness was 0.9615 and answer relevancy was 0.7511.
  LangSmith incorrectly labels this prompt as v3.

**Did eight passages help?** Compared with V4, V6 found more of the
expected sources on average (92% versus 88.33%). It passed two more
support checks but used 35% more tokens. Mean response time rose
from 3.66 to 3.70 seconds. Each configuration ran once.

### Did the same questions fail again?

V7 repeated V6 with prompt v2 and eight passages. The retrieved text
matched in the same order for all 50 questions. Faithfulness rose
from 0.9615 to 0.9714 and answer relevancy from 0.7511 to 0.7671.
Two runs cannot establish a lasting improvement.

**Both runs passed 41/50, but two verdicts changed.**

- Eight failed twice — Q029, Q035, Q037, Q039, Q040, Q045, Q046,
  Q050. These need review for both answer quality and grading.
- Q043 went from pass to fail. Both answers covered Enterprise and
  exports. The V7 judge also required a custom retention contract.
  Clarify whether the scoring notes require that detail.
- Q049 went from fail to pass. V7 explained that missed webhooks
  need a replay and are not sent again automatically.

### How close did we get to the faithfulness target?

V7 scored 0.9714, about 0.0216 short of the estimated 0.993 target.
Forty answers scored 1.0. Even a fully supported answer can leave out
a required detail, as Q039 and Q040 did. The [readiness report][gap]
explains which answers to review first and why the rollout is on hold.

### How we scored answers

- **RAGAS faithfulness** checks whether the passages support the
  answer's claims. The target was a gain of 0.05 over the Module 1
  baseline of about 0.943. V7 gained about 0.0284. Verify the exact
  baseline and use matching judges before approving release.
- **RAGAS answer relevancy** checks whether the reply addresses
  the question. A relevant reply can still leave out a key fact.
- **Custom CSM judge** checks facts, completeness, next steps,
  policy limits and unsupported promises. Every applicable check
  must pass. Both runs cleared the 75% requirement with 82%.

I reviewed six examples against the reference answers, notes and
passages. Q032 missed a mobile limitation. Q037 paired an outbound
webhook question with an inbound reference.

Giving the judge access to retrieved passages changed its score
from 32/50 to 37/50 on the same answers. Only the grading changed.

The [earlier retrieval test](ops/evaluations/results/baseline.json)
found at least one expected file for 98% of questions. Average source
recall was 86.33%. Recall counts each expected file once, even when
several chunks come from it.

## What Phoenix revealed

I traced ten distinct questions. Two examples show why it matters
to inspect the passages before changing the prompt.

- **Q044 — Retrieval.** [Vector search](ops/phoenix/q044-vector-search.png)
  ranked the authentication runbook fifth.
  [BGE reranking](ops/phoenix/q044-reranking.png) dropped it.
  The later Phoenix trace ranked it third. Q044 passed in V6 and V7.
- **Q039 — Generation.** The model received the 80%, 100% and 125%
  billing alert thresholds but left them out of the answer.

Q039 and Q040 both scored 1.0 for faithfulness in V6 and V7, yet
failed both support reviews. The claims had support, but the replies
left out facts customers needed.

After BGE ran out of quota, I switched rerankers and tested a larger
selection. V4 and V6 both used the new reranker, so their comparison
shows what changed with eight passages. It cannot tell us which
reranker performs better.

## What stops bad data from entering Pinecone?

The last batch passed all [11 chunk checks][chunks] and
[both embedding checks][vectors] in Great Expectations.

- Require `doc_id`, `chunk_id`, `source` and `content` so every chunk
  has text and can be traced. Unique IDs prevent accidental overwrites.
- Require 1–1,000 characters per chunk and a median of 600–1,000.
  This catches empty chunks, oversized chunks and excessive splitting.
- Reject remaining email, US phone, SSN and card-number patterns.
  Redaction can also hide useful information, as it did with the
  public support address in Q035.
- Require a recorded vector dimension of exactly 1,536 to catch
  missing or incompatible embeddings.

Invalid chunks stop embedding. Invalid vectors stop storage.
The validation runner saves each completed report and exits with
an error on failure. CI should block release and keep the reports.
Check timestamps because a skipped check can leave an older file.

## When should the team investigate?

These five proposed warnings cover quality, speed and cost.

1. **Faithfulness below 0.95** on a full run signals a drop from V6.
2. **39 or fewer CSM passes out of 50** leaves little room above
   the minimum of 38.
3. **95th percentile latency above 8 seconds** for 10 minutes with
   at least 20 requests signals a slowdown. V6 took 6.68 seconds
   at this percentile.
4. **80% of reranker quota used** or too little capacity for the
   next run risks another interruption.
5. **Average recorded cost above $0.00045 per successful answer**
   over 50 completed requests warrants checking tokens and retries.
   V6 averaged $0.000363.

## What would change the decision?

1. Repeat all 50 questions under comparable conditions and meet
   both quality targets.
2. Verify that answers include critical details and that redaction
   keeps public contacts visible while protecting private data.
3. Demonstrate alerts, manual fallback and rollback in a supervised
   pilot. Test latency and cost under a realistic 40-user load.

## How to run

Use Python 3.12 and uv. Run these commands from the repository root.
Live tests, embeddings and evaluations can consume API credits.

### Set up

```bash
brew install tesseract  # macOS
uv sync --locked
cp -n .env.example .env
export PYTHONPATH=src:.
```

Set `OPENAI_API_KEY`, `PINECONE_API_KEY` and `LANGSMITH_API_KEY` in
your local `.env`. Keep it out of Git. Use these project settings.

```dotenv
PINECONE_NAMESPACE=checkpoint-3-v2
LANGSMITH_TRACING=true
LANGSMITH_PROJECT=helix-rag-checkpoint-3
LANGSMITH_ENDPOINT=https://aws.api.smith.langchain.com
PHOENIX_COLLECTOR_ENDPOINT=http://localhost:6006
```

### Ask a question

If the index already contains the corpus, skip ingestion.
Otherwise, check that reads and writes use the same namespace.

```bash
# Ingest only when needed
uv run --env-file .env python -m rag_homework.ingest
```

```bash
uv run --env-file .env python demo.py
```

Try “How much does the Pro plan cost?” Type `exit` to quit.

### Run checks and evaluations

Run only the commands you need. The validation command creates
embeddings without writing to Pinecone.

```bash
uv run --env-file .env python -m ops.data_quality.run_validations
uv run --env-file .env python -m ops.evaluations.retrieval_eval
uv run --env-file .env python -m ops.langsmith.setup
uv run --env-file .env python -m ops.langsmith.run_evals
```

For the original evaluation harness, use the commands below.
It runs the current pipeline. The [Module 1 results][original]
preserve the earlier scores.

```bash
mkdir -p src/evals/results
uv run --env-file .env python -m evals.harness
```

### Inspect Phoenix traces

Start the server with `uv run phoenix serve`. In a second terminal,
run the sample from the repository root.

```bash
PYTHONPATH=src:. uv run --env-file .env python -m ops.phoenix.instrument
```

Open [Phoenix](http://localhost:6006) and inspect search, reranking
and generation for ten distinct question IDs.

### Run tests

All nine tests passed locally. They cover ingestion, retrieval,
generation, evaluation and both validation failure paths.
The evaluation test can overwrite `src/evals/results/baseline.json`.

```bash
uv run --env-file .env python -m pytest tests/ -v
```

Add `--collect-only` to list tests without running them.
Imports may still contact Pinecone.

## With another week

I would repeat the evaluation with matched judges, test keyword
search alongside vector search and simulate a quota failure.

[chunks]: ops/data_quality/results/chunk_validation.json
[vectors]: ops/data_quality/results/embedding_validation.json
[original]: reports/module_1/summary.md
[v6]: https://aws.smith.langchain.com/o/4731ab6d-b0a9-42db-93c2-f662224cdb49/datasets/fabddbfe-b91e-4381-ac5a-5504eaf3f437/compare?selectedSessions=3d3786f9-f5e8-45ef-a466-938560f965f9
[traces]: https://aws.smith.langchain.com/o/4731ab6d-b0a9-42db-93c2-f662224cdb49/a/helix-rag-checkpoint-3/projects/p/f063ca6f-52e3-435e-b803-d9ee285da182
[data]: https://aws.smith.langchain.com/o/4731ab6d-b0a9-42db-93c2-f662224cdb49/a/-/datasets/fabddbfe-b91e-4381-ac5a-5504eaf3f437
[public]: https://aws.smith.langchain.com/public/32a780f6-4963-48f8-b7a0-676c69c00c6e/d
[v7]: https://aws.smith.langchain.com/o/4731ab6d-b0a9-42db-93c2-f662224cdb49/datasets/fabddbfe-b91e-4381-ac5a-5504eaf3f437/compare?selectedSessions=6803980c-b73d-469e-b2e6-ef19eb924edc
[gap]: reports/production_readiness.md#which-answers-should-we-review-first
