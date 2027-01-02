# Helix support assistant · Production readiness

**Decision on 2 January 2027 — HOLD rollout to all 40 senior CSMs.**

V6 is the strongest candidate for a supervised pilot by support pass rate. Nine answers still failed review, including a missing webhook recovery limitation and a masked support address. A prior provider quota incident interrupted evaluation. Keep customer replies under human control and defer pilot access until contact handling, alerts and manual fallback have been verified.

## Evidence for the decision

| Release check                   | Evidence                                                                                                           | Verdict                   |
| ------------------------------- | ------------------------------------------------------------------------------------------------------------------ | ------------------------- |
| Custom CSM v2 ≥ 0.75            | 41 of 50 passed, above the minimum of 38                                                                           | Pass                      |
| Faithfulness improves by ≥ 0.05 | Module 1 baseline approximately 0.943. V6 achieved 0.961498, a nominal gain of 0.0185 against a target near 0.993. | Unmet                     |
| Ingestion and automated checks  | Reported 11/11 chunk expectations, 2/2 embedding expectations and nine passing tests                               | Pass for the tested cases |
| Operational resilience          | Monthly reranker quota exhausted in an earlier run. No live alert or realistic concurrent-load evidence.           | Unverified                |

The faithfulness comparison uses the rounded Module 1 baseline. Before approval, verify the unrounded result and judge configuration or rescore both sets under the same rubric. None of the three completed configurations reached the approximate target. A faithfulness score is a measure of support in retrieved context, not a percentage of fully correct answers.

## What changed in the experiments

[LangSmith V6](https://aws.smith.langchain.com/o/4731ab6d-b0a9-42db-93c2-f662224cdb49/datasets/fabddbfe-b91e-4381-ac5a-5504eaf3f437/compare?selectedSessions=3d3786f9-f5e8-45ef-a466-938560f965f9) · dataset `helix-rag-v1.0` · 50 distinct questions with all three evaluator scores in each completed run.

| Experiment | Prompt | Chunks | CSM passes | Faithfulness | Relevancy | Source recall | Mean latency |
| ---------- | ------ | -----: | ---------: | -----------: | --------: | ------------: | -----------: |
| V4         | v2     |      5 |         39 |       0.9703 |    0.7631 |        88.33% |       3.66 s |
| V5         | v3     |      5 |         40 |       0.9586 |    0.7400 |        88.33% |       3.91 s |
| V6         | v2     |      8 |         41 |       0.9615 |    0.7511 |        92.00% |       3.70 s |

All three used `gpt-6-luna`, `checkpoint-3-v2` and `pinecone-rerank-v0` over 15 candidates. The owner confirmed that V6 used prompt v2 despite the stale v3 metadata label. Preserve that correction with the original export. Record a prompt hash, a clean revision and evaluator versions on the next run.

V5 used stricter grounding instructions with the same passages as V4. Faithfulness fell. V6 retained V4's first five passages and added three. The CSM judge changed Q032, Q043 and Q044 to passes and Q049 to a failure. Q049 recovered an expected source yet still omitted the no-backfill rule. More sources alone cannot ensure a complete answer.

V6 recovered every expected path for 43 questions, up from 39. Both runs found at least one expected path for 49 questions. Mean token use rose from 1,594 to 2,149. P95 latency rose from 5.91 to 6.68 seconds. Recorded mean cost rose from USD 0.000287 to USD 0.000363 per run. These estimates exclude any charges absent from the trace. The small sample and single run per configuration limit confidence in the size of each change.

## Phoenix evidence

The [Phoenix review](../ops/phoenix/analysis.md) covers ten distinct questions. In Q001, reranking promoted the workflow guide from fifth to first and the answer correctly reported the 100-step limit.

In Q044, [vector search](../ops/phoenix/q044-vector-search.png) ranked the authentication degradation runbook fifth. [BGE reranking](../ops/phoenix/q044-reranking.png) removed it. Three ticket passages and two rate-limit passages remained. Expected-source coverage fell from two of four to one of four. The authentication guide and audit-log guide were absent from all 15 candidates. The trace shows failures in both candidate selection and reranking.

Q039 illustrates a different problem. The retrieved material included the 80%, 100% and 125% usage alerts. The answer omitted them. Inspect the exact context before deciding whether to change retrieval or generation. These Phoenix examples predate the switch to the V6 reranker.

## Data quality and operational risk

**Data quality verdict — pass for the checked batch, with residual privacy and freshness risks.** The [chunk](../ops/data_quality/results/chunk_validation.json) and [embedding](../ops/data_quality/results/embedding_validation.json) suites guard metadata, IDs, chunk lengths, residual PII patterns and embedding dimensions. The two negative tests verify that invalid chunks stop embedding and invalid dimensions stop storage. Q035 shows a false positive in redaction. Review a narrow exception for the verified public support address and test private addresses alongside it. Keep the broader redaction controls.

**Provider capacity.** V3 encountered HTTP 429 after the BGE organization's 500 monthly requests were consumed. Exclude incomplete runs from quality comparisons. Before a 50-question evaluation, verify capacity for 60 calls including a retry reserve. Stop on confirmed monthly exhaustion and direct CSMs to manual lookup. The [monitoring plan](../ops/monitoring/monitoring_spec.md) proposes quota warnings at 80% and paging at 95% or on confirmed exhaustion. No deployment or successful recovery drill has been demonstrated.

## Three conditions for changing HOLD to GO

1. **Comparable quality evidence.** The AI engineer reproduces the full evaluation with matched judges and an unrounded baseline. Require all 50 scored answers, at least 38 CSM passes and a faithfulness gain of at least 0.05.
2. **Support and privacy review.** The CSM lead reviews the nine failed cases (Q029, Q035, Q037, Q039, Q040, Q045, Q046, Q049 and Q050). Confirm fixes for critical omissions, resolve ambiguous scoring notes in a versioned dataset and demonstrate correct public-contact handling without leaking private addresses.
3. **Operational evidence.** After safeguards are in place, run a supervised pilot with 3–5 CSMs and a separate load test representative of 40 users. Demonstrate manual fallback and rollback during quota and data-quality failures. Verify receiving alerts, p95 within the proposed eight-second warning threshold and spend within an approved budget.

## Engineering notes · Index maintenance

### What repeated ingestion established

The ingestion run loaded 102 document objects and produced 221 chunks. The reported record count in the `checkpoint-3` namespace stayed at 221 after reingestion. Each vector ID combines the relative source path and a zero-based chunk position within that source. Repeating a write to the same position replaces the existing record.

A stable count alone cannot establish that every record is current or that the text is unique. The following controls are proposals for future work.

### 1. Stale content after edits or deletions

If a five-chunk policy shrinks to three chunks, ingestion overwrites positions 0–2. Positions 3 and 4 remain searchable. Removing a whole file leaves all its previous records behind. An assistant could faithfully cite a discontinued discount and still give the customer incorrect advice.

**Preferred control for this corpus.** Build each approved corpus snapshot in a fresh Pinecone namespace. Compare the stored IDs against a manifest of expected source paths and chunk IDs. Review unexpected removals, validate data quality and run the evaluation suite before switching retrieval to the new namespace. Keep the previous approved version for rollback, then retire it. A failed build leaves the active namespace unchanged.

For incremental updates, upsert and verify replacements first. Then remove obsolete IDs using the difference between the prior and current manifests. Only infer file deletions from a complete, validated snapshot.

**Acceptance test.** Shorten one fixture from five chunks to three and remove a second fixture. Check that the active index contains exactly the expected IDs and that a query about the retired discount cannot retrieve the removed policy.

### 2. Duplicate and redundant chunks

Two positions can contain identical text and still have different IDs. Repeated passages can occupy several of the eight retrieval slots, crowding out other evidence.

| Case              | Proposed control                                                                                                                                                                                  | Acceptance test                                                                                                         |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| Exact repeats     | Compare normalized text before embedding, using a content hash for lookup. Preserve all source paths and positions for citations. Only merge records with compatible access and version metadata. | Repeat a passage at two positions. Confirm one copy reaches the prompt and both references remain available.            |
| Similar wording   | Test a diversity-aware selection method such as maximal marginal relevance on the 15 candidates before selecting eight. Compare it with the current reranker on the same questions.               | Check whether redundant passages decrease while expected-source coverage and answer correctness hold steady or improve. |
| Conflicting facts | Keep differing prices, dates, plan names and policy versions distinguishable. Resolve conflicts using authoritative version and effective-date metadata. Escalate unresolved conflicts.           | Use two near-identical fixtures with different prices. Verify that similarity alone never discards the current price.   |

## Appendix · Earlier judge calibration

[LangSmith experiment](https://aws.smith.langchain.com/o/4731ab6d-b0a9-42db-93c2-f662224cdb49/datasets/fabddbfe-b91e-4381-ac5a-5504eaf3f437/compare?selectedSessions=71a2abc4-2514-4da2-b3f7-6ea236f1d207) · helix-rag-v1.0 · 50 saved answers · reranking enabled. Evidence comes from the paired LangSmith CSV exports and the Helix v1.0 scoring notes.

| Measure                |   Result | Interpretation                                                                                                                                     |
| ---------------------- | -------: | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| RAGAS faithfulness     | 0.949142 | About +0.006 against the reported 0.943 baseline. Confirm identical judge settings and corpus before claiming a gain. The requested gain is +0.05. |
| RAGAS answer relevancy | 0.740196 | Measures alignment with the question. A relevant reply can still omit critical caveats.                                                            |
| CSM v1                 |    32/50 | Evaluated against the question, reference answer and notes.                                                                                        |
| CSM v2                 |    37/50 | Added retrieved passages to check supplementary claims.                                                                                            |

Eight verdicts changed from fail to pass and three from pass to fail. The remaining 29 passes and 10 failures were unchanged. Only the evaluator changed. The 10 percentage point increase measures a change in grading. Independent human labels are still needed to estimate judge accuracy.

### Human review and error analysis

The reviewer identified recurring omissions. Five of the six cases below failed both judges. Q029 passed v1 and failed v2. These selected cases illustrate failure modes and do not estimate their frequency.

| Case                     | Evidence from the saved answer and passages                                                                                                     | Diagnosis and next check                                                                                               |
| ------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| Q032 · Mobile editing    | The answer correctly says editing is web-only. The retrieved passage explains the read-and-approve design.                                      | Generation omission. Check whether the supporting sentence reached the final prompt.                                   |
| Q040 · Webhook delivery  | The reply covers three retries. The final five chunks omit the explicit no-backfill rule and the expected ticket 1212.                          | Retrieval gap. The ticket appeared at ranks 6, 7, 10 and 13. Check the exact passages before attributing the omission. |
| Q044 · Production 401s   | Three final chunks concern the deleted-key ticket. The auth-service degradation runbook is absent.                                              | Retrieval gap. The Phoenix trace above confirms the loss.                                                              |
| Q043 · Audit history     | The reply mentions 365 days and recurring exports. The retrieved ticket offers an upgrade or scheduled exports. The notes demand both together. | Partial answer and possible rubric mismatch. Check whether policy requires the combined recommendation.                |
| Q029 · Deletion          | The notes require the 30-day window and recommend mentioning irreversibility. V2 also demanded record-handling details from the reference.      | Review the rubric. Decide which details are mandatory and distinguish workspace deletion from individual deletion.     |
| Q037 · Webhook direction | The wording suggests sending events to a custom URL. The reference expects an inbound trigger.                                                  | Ambiguous benchmark. Test inbound and outbound questions separately in a future version. Preserve the original score.  |

Q018 illustrates why v2 can help. The retrieved overview explicitly supported HTTP integrations, which the reference omitted. V1 penalized this detail and v2 accepted it.
