# Helix support assistant

## Monitoring and alerting specification

**Draft for review · 2 January 2027 · Checkpoint 3 · Phase 7**

**HOLD the rollout to 40 customer success managers.** V6 and V7
each passed 41 of 50 support checks. Faithfulness reached 0.9714
in V7, below the approximate target of 0.993. Keep the V6 reference
values below until we have more runs. Verify alerts and manual
fallback before starting a supervised pilot.

This is a proposed monitoring plan. The thresholds, schedules, owners and notification routes require approval. No live alerts have been deployed.

## 1. Five signals to review first

These five signals cover the main ways the assistant could fail a support team. The detailed rules below define when to alert, who responds and what to check.

| Signal                              |                            V6 evidence | First warning                                       | Why it matters                                                           |
| ----------------------------------- | -------------------------------------: | --------------------------------------------------- | ------------------------------------------------------------------------ |
| Faithfulness                        |                                 0.9615 | Mean below 0.95                                     | A plausible answer may make unsupported claims.                          |
| Custom CSM pass rate                |                                  41/50 | 39 or fewer passes out of 50                        | An answer can be grounded yet omit a required condition.                 |
| End-to-end p95 latency              |                                 6.68 s | Above 8 s for 10 min                                | Averages hide slow responses during customer conversations.              |
| Reranker quota                      | Earlier BGE run exhausted 500 requests | 80% used or insufficient capacity for a planned run | Quota exhaustion stopped answers even though vector search still worked. |
| Recorded cost per successful answer |                           USD 0.000363 | Above USD 0.00045                                   | More context raised recorded cost roughly 27% from V4.                   |

## 2. Evidence and comparison rules

### Check individual failures after every full evaluation

V6 and V7 both passed 82%, but Q043 changed to a fail and Q049
to a pass. Eight questions failed twice. The overall rate alone
would have hidden both changes.

For each complete run, the AI engineer should match question IDs
against the previous run. Flag any new failure or second consecutive
failure for review, even when the average stays above the warning
threshold. This is a review task, not an automatic page.

1. Compare the passages and answer with the scoring notes.
2. If the required fact is missing from the prompt, inspect retrieval.
   If the fact is present, check the generated answer.
3. If the judge applied different requirements, ask the CSM lead
   to resolve the wording before changing the rubric. Keep both
   original scores and record the decision.

See the [V7 comparison](../../README.md#did-the-same-questions-fail-again).

### Why V6 is the reference run

The comparison uses the same 50 examples from LangSmith dataset `helix-rag-v1.0`. Both runs used `gpt-6-luna`, the `checkpoint-3-v2` namespace and `pinecone-rerank-v0`. Both searched 15 candidates. The first five context chunks matched across all 50 pairs.

| Measure                                         | V4 · 5 chunks | V6 · 8 chunks |
| ----------------------------------------------- | ------------: | ------------: |
| Mean RAGAS faithfulness                         |        0.9703 |        0.9615 |
| Mean RAGAS answer relevancy                     |        0.7631 |        0.7511 |
| Custom CSM v2                                   |         39/50 |         41/50 |
| Mean expected-source recall at the served depth |        88.33% |        92.00% |
| All expected sources recovered                  |         39/50 |         43/50 |
| At least one expected source recovered          |         49/50 |         49/50 |
| Mean / p95 latency                              | 3.66 / 5.91 s | 3.70 / 6.68 s |
| Mean recorded tokens per run                    |         1,594 |         2,149 |
| Mean recorded cost per run, USD                 |      0.000287 |      0.000363 |

**Experiment record.** V4 is `helix-rag-evaluation-v4-2569121d`. V6 is `helix-rag-evaluation-v6-64cfa9aa`. The operator confirmed that V6 used prompt v2, although its exported metadata says v3. Preserve the export and record this correction in comparisons. For future runs, derive the prompt version and content hash from the loaded prompt.

**Interpretation.** Eight chunks improved source coverage and CSM pass rate in this comparison. Faithfulness declined by 0.88 percentage points and average token use rose by 34.8%. These measurements come from one run per configuration. They do not establish production traffic levels or a repeatable causal effect.

**Release check.** Require a complete 50-question run, at least 38 CSM passes and a faithfulness gain of at least 0.05 over Module 1. The displayed baseline of 0.943 implies approximately 0.993. Before approval, recover the unrounded baseline and confirm matching judge, metric settings and dataset. If these differ, rescore both sets consistently. A quiet dashboard cannot waive this check.

## 3. Collection and routing

- **Per request** — Record a request ID, UTC timestamp, environment, release, model, prompt hash, namespace, reranker, candidate count, requested and returned chunk counts, status, error type and retry count. Link the LangSmith root run and Phoenix trace by request ID. Keep evaluation, pilot and ingestion traffic distinguishable.
- **Timing** — Measure from request receipt to the final response or terminal error. For stage timings, use the Phoenix Vector Search, Reranking and ChatOpenAI spans. Count nested embedding and completion spans only once. Compute p95 by sorting samples and taking rank `ceil(0.95 × n)`.
- **Privacy** — Send only aggregate counts, internal run IDs and restricted trace links in alerts. Exclude raw questions, ticket text, credentials, embeddings and personal identifiers. Restrict trace access to assigned reviewers. Before the pilot, verify redaction on both inputs and outputs and approve a trace retention period.
- **Warnings** — Create one ticket for the responsible owner. Acknowledge within four business hours. Escalate to the service owner if overdue.
- **Critical alerts** — Page the on-call engineer immediately. Escalate to the service owner after 10 minutes without acknowledgement. Notify the CSM lead when support answers or availability are affected. Stop the affected workflow and use manual documentation lookup if answers cannot be trusted.
- **Recovery** — Group alerts by environment, release, metric and affected provider. Update an open incident instead of paging for each request. Close live alerts after two consecutive healthy windows and a successful test query. For evaluation failures, require a complete passing rerun of the affected checks. Record the cause and action taken.

## 4. Quality monitoring

**Owner — AI engineer with CSM lead review.** Run the frozen dataset before each candidate release and weekly during a pilot, subject to quota checks. Score the same 50 IDs once each. Evaluate thresholds after each complete run. A critical threshold takes precedence over a warning.

| Signal and source                                                                                     | Warning                             | Critical                                                                               | Reason and first action                                                                                                                                            |
| ----------------------------------------------------------------------------------------------------- | ----------------------------------- | -------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Faithfulness · mean RAGAS score against the exact contexts sent to generation                         | Below 0.95                          | Below 0.93                                                                             | V6 is 0.9615. The warning catches a fall of just over one point. Inspect the five lowest scores and match individual claims to evidence before editing prompts.    |
| Custom CSM v2 · binary passes against reference answers, notes and contexts                           | 38–39 passes                        | 37 or fewer                                                                            | V6 passed 41. Two lost passes warrant review. Below 38 fails the assignment floor. Have the CSM lead classify omissions, policy errors and judge mistakes.         |
| Answer relevancy · mean RAGAS score against the question                                              | Below 0.72                          | Below 0.68                                                                             | Both limits sit below the observed V4–V6 range. Inspect off-topic details, refusals and ambiguous questions. Compare prompt versions on fixed contexts.            |
| Source recall@8 · mean fraction of unique expected paths found in the first eight chunks per question | Below 0.90                          | Below 0.85                                                                             | V6 reached 0.92. Compare the initial 15 candidates with the final eight. Check the namespace and ingestion coverage before adjusting ranking.                      |
| Evaluation completeness · distinct IDs with a successful answer and all three numeric scores          | Any missing score at run completion | Any failed target, duplicate ID or unresolved missing score after one recovery attempt | A previous run reached 50 iterations despite quota errors. Mark incomplete results invalid and hold release. Recover failed IDs only under the same configuration. |

For a different retrieval depth, record recall at that depth separately and recalibrate against its own reference run. Source matching cannot prove that the correct passage was present.

**Live quality review.** Each business day, sample up to 10 redacted pilot answers across billing, technical and incident questions. The CSM lead checks them against approved sources. Review every reported unsafe answer separately. Two incomplete answers in the daily sample trigger a warning. Any confirmed invented SLA, destructive instruction or privacy leak triggers an immediate critical alert and suspension of the affected workflow. These are proposed risk limits. Live requests lack gold labels, so keep this review separate from benchmark recall and CSM scores.

**Diagnosis examples**

- Q040 lost the ticket in the early run. V6 found the ticket but missed the passage about automatic replay. Check the actual text as well as the file name.
- Q039 contained the alert thresholds in context while the answer omitted them. Check generation and the completeness rubric.
- Q035 exposed a redaction issue when the public support address became `[EMAIL]`. Verify any proposed exception with the data owner and test that customer addresses remain masked.

## 5. System reliability and ingestion

**Owner — SRE on call.** Evaluate live rules every minute. For latency and rate rules, use the trailing 10 minutes with at least 20 eligible requests. Require the stated breach for 10 consecutive minutes for warnings and five for critical alerts. Below 20 requests, display the sample count and rely on the consecutive-failure rule. Quota, privacy and ingestion events use their own triggers.

| Signal and source                                                                                                          | Warning                                                                              | Critical                                                                                                            | Reason and first action                                                                                                                                                                                                                                             |
| -------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| End-to-end p95 · successful root runs                                                                                      | Above 8 s                                                                            | Above 12 s                                                                                                          | V6 p95 was 6.68 s. Compare search, reranking and generation spans before choosing a rollback.                                                                                                                                                                       |
| Retrieval p95 · per-request sum of search and reranking spans                                                              | Above 2 s                                                                            | Above 3 s                                                                                                           | The ten-question Phoenix sample had a retrieval p95 of 3.16 s, driven by Q001. This single observation exceeds the proposed critical threshold but does not meet the sustained traffic requirement. Compare embedding and Pinecone timing, retries and rate limits. |
| Generation p95 · ChatOpenAI span                                                                                           | Above 5 s                                                                            | Above 8 s                                                                                                           | Earlier Phoenix p95 was 3.78 s. Compare input tokens and model latency. Test a smaller context on fixed examples.                                                                                                                                                   |
| Request error rate · terminal failures or timeouts divided by all requests, counted once after retries                     | Above 2%                                                                             | Above 5% or three consecutive failures at any volume                                                                | V6 had zero terminal failures. Separate provider errors from application errors. Route affected requests to manual support.                                                                                                                                         |
| Empty retrieval · zero returned chunks divided by completed searches                                                       | Above 2%                                                                             | Above 5% or three consecutive empty searches                                                                        | V6 returned eight chunks per query. Check index, namespace, filters and latest ingestion. Suppress unsupported generation when context is empty.                                                                                                                    |
| Trace coverage · completed requests with a linked root trace divided by application completions, allowing 5 min for export | Below 95%                                                                            | Below 80%                                                                                                           | Missing traces can hide failures. Check exporter connectivity and compare application IDs with received spans.                                                                                                                                                      |
| Ingestion · Great Expectations reports and post-write reconciliation on each batch                                         | Missing report or unexpected change above 10% in chunk count for an unchanged corpus | Any failed check, empty batch, missing report at promotion, or unresolved mismatch between expected and indexed IDs | Stop promotion. Inspect OCR, required metadata, duplicate IDs, detected PII and 1,536-dimensional vectors. Keep the last verified namespace active.                                                                                                                 |

Phoenix timings came from 10 earlier traces covering ten distinct questions with the BGE reranker. With 10 observations, nearest-rank p95 equals the maximum. Treat stage thresholds as provisional until measured on the V6 configuration. The ingestion suite checks 11 chunk rules and two embedding rules. Matching record counts alone cannot detect stale IDs or guarantee PII removal.

### Reranker quota incident procedure

Check organization usage by model hourly and immediately before every evaluation. Record requests used, current allowance and remaining requests. During V3, Pinecone returned HTTP 429 with `RESOURCE_EXHAUSTED` after 500 monthly BGE reranks. Verify the active model's allowance separately.

1. **Warn** at 80% usage or when a planned run would consume the reserve. For 50 questions at one rerank each, reserve 60 calls including 10 for retries. Postpone the run if fewer than 60 remain.
2. **Page** at 95% usage or on the first confirmed monthly exhaustion error. Stop automated reranking jobs. A monthly quota error cannot be fixed by rapid retries.
3. **Protect support staff.** Show an explicit unavailable state and direct users to manual lookup. Enable a fallback only after separate evaluation and approval. Record its model and strategy and keep its results separate.
4. **Recover** after checking available capacity, running a known test question and verifying the expected source and trace. Record affected IDs and the incomplete experiment.

## 6. Cost monitoring

**Owner — AI service owner.** Use LangSmith root-run token and cost fields for trends. Reconcile provider billing daily for generation, embeddings, reranking, storage and evaluator jobs. Keep pilot, benchmarking and ingestion spending separate. Do not add a parent trace cost to its child costs. The V6 export recorded USD 0.01816 across 50 runs. It does not establish the full provider bill.

| Signal and window                                                                                                                                                         | Warning                               | Critical                                                      | Reason and first action                                                                                                            |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------- | ------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| Mean recorded tokens per successful request · latest 50 successes, checked every 10 min                                                                                   | Above 2,600                           | Above 3,200                                                   | V6 averaged 2,149. Check duplicated context, prompt growth and unnecessary output.                                                 |
| Recorded cost per successful answer · all recorded request costs including failed attempts divided by successes in the latest 50 completed requests, checked every 10 min | Above USD 0.00045                     | Above USD 0.00060                                             | V6 averaged USD 0.000363. Inspect retries, model selection, context size and cache behavior.                                       |
| Daily provider spend · cumulative USD since 00:00 UTC, checked hourly                                                                                                     | At least 80% of approved daily budget | At least 100%                                                 | Preserve room for support traffic. Pause optional evaluations and bulk ingestion first. Escalate any budget increase for approval. |
| Cost data completeness · latest 50 completed requests, checked every 10 min                                                                                               | Any missing cost or token field       | More than 10% missing or daily reconciliation overdue by 24 h | Missing prices can hide spend. Flag totals as incomplete and inspect metering before using them for approval.                      |

Evaluate windowed cost and token rules once the specified sample is available. If no request succeeds, mark unit cost undefined and trigger the availability procedure. The service owner must approve a daily budget in USD before the pilot. For an illustrative USD 5 daily cap, warning and critical levels would be USD 4 and USD 5. This example is not a spending authorization.

## 7. Review and acceptance

Before pilot access, the SRE and CSM lead should demonstrate the following in a test environment.

- Replay one successful request and link its application ID to a LangSmith run and Phoenix spans. Confirm no sensitive text enters the alert.
- Simulate monthly quota exhaustion, three consecutive failures and an empty retrieval. Verify the correct incident route, manual fallback and recovery checks.
- Inject a failed chunk check and a 768-dimensional embedding. Confirm the candidate namespace is never promoted.
- Remove one evaluation score and verify that the release check rejects the incomplete run. Confirm the actual prompt version matches its recorded metadata.
- Test the cost alerts with synthetic usage and confirm the owner has approved the daily cap and escalation contacts.

Review warning volume and missed incidents after two pilot weeks or 200 completed requests, whichever comes later. Record any revised thresholds with the supporting data, owner and date. Keep the homework release criteria fixed.
