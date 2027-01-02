# Helix RAG · Phoenix trace analysis
28 December 2026 · checkpoint-3 · gpt-6-luna · bge-reranker-v2-m3

**The final selection lost relevant sources.** On ten distinct questions, the first five vector matches covered 16 of 21 expected question–document pairs (76.2%). The five reranked chunks covered 14 of 21 (66.7%). The difference came from Q017 and Q044. This small sample was selected to investigate known issues. It cannot establish whether reranking helps across all 50 questions.

## What reached the model

| Question | Evidence | Interpretation |
| --- | --- | --- |
| Q001 · Workflow limit | The workflow creation guide moved from fifth to first. The answer correctly stated the 100-step limit. | Reranking improved the position of the evidence. Both sets of five contained it. |
| Q040 · Failed webhook | Ticket 1212 appeared at ranks 6, 7, 10 and 13. Zero ticket chunks reached the final five, which contained three distinct documents. The answer gave the retry limit and owner notification but omitted the no-backfill rule. | Reranking failed to promote the ticket. Simply disabling reranking would also miss it. The candidate span records paths only, so we cannot prove which chunk contained the rule. |
| Q044 · Production 401s | The auth-service degradation runbook ranked fifth and disappeared. Three final chunks came from ticket 1189 and two from a rate-limit runbook. Authentication and audit-log docs were absent from all 15 candidates. | Both initial coverage and ranking need investigation. This is the clearest example of losing an expected source already in the top five. |
| Q017 · HTTP 401 | The authentication guide was fifth and dropped out. | Source coverage fell from 2/2 to 1/2. That alone does not prove an incorrect answer. |
| Q032 · Mobile editing | The final prompt included the read-and-approve limitation. The reply said editing is web-only but omitted the design explanation. | Generation omitted available evidence. |
| Q039 · Pro overages | The prompt included the 80%, 100% and 125% alerts. The answer gave the price without the alerts. | Generation missed a required condition even with both expected sources present. |
| Q043 · Audit history | The selected trace and a separate repeat received identical context. Only the repeat (43ae9ae8) explicitly recommended upgrading to Enterprise and scheduling exports together. | The same evidence yielded different levels of completeness. Repeat this case when testing a prompt change. |

## Timing and usage

The sample includes one trace per question, each with nine spans and no recorded errors. For Q043, the later execution (e59892f5) is included. The earlier repeat is excluded from all statistics. P95 uses nearest rank, so with ten runs it equals the observed maximum. These timings are diagnostic estimates.

| Stage | Mean ms | P95 ms |
| --- | ---: | ---: |
| Vector search including embedding | 667.3 | 2,433.1 |
| Reranking | 512.9 | 726.3 |
| Generation (ChatOpenAI) | 2,532.4 | 3,783.3 |
| End to end | 3,747.1 | 5,017.6 |
| Embedding within search | 339.0 | 1,330.0 |
| Search + reranking | 1,180.2 | 3,159.4 |

Generation used 12,096 input and 1,749 output tokens (13,845 total). Query embeddings used another 134 tokens. ChatCompletion is nested inside ChatOpenAI and counted once. Search includes embedding time. Combined retrieval is the per-trace sum of search and reranking.

## Trace evidence

Each coverage column counts distinct expected source paths found out of the required paths for that question. The first five are taken from the recorded candidate order. They simulate skipping the reranker without a second model call. This comparison measures source coverage, not answer quality or a deployed improvement. The source order in every final prompt matched the reranking span.

| ID | Trace prefix | First 15 | First 5 | Reranked 5 | Search ms | Rerank ms | LLM ms | Total ms | LLM tokens |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Q001 | 4f4190c0 | 1/1 | 1/1 | 1/1 | 2433 | 726 | 1803 | 5018 | 1241 |
| Q017 | aa2b71be | 2/2 | 2/2 | 1/2 | 980 | 618 | 993 | 2623 | 1281 |
| Q018 | 1e6f59ea | 1/1 | 1/1 | 1/1 | 544 | 485 | 2251 | 3304 | 1396 |
| Q029 | e3f61931 | 2/2 | 2/2 | 2/2 | 434 | 583 | 2943 | 3991 | 1585 |
| Q032 | 3228cba8 | 2/2 | 2/2 | 2/2 | 363 | 533 | 2964 | 3887 | 1061 |
| Q037 | 2b7f5bf4 | 1/1 | 1/1 | 1/1 | 356 | 635 | 3070 | 4091 | 1509 |
| Q039 | 415b4a9a | 2/2 | 2/2 | 2/2 | 329 | 365 | 1502 | 2253 | 1454 |
| Q040 | e2a81246 | 2/2 | 1/2 | 1/2 | 439 | 352 | 3783 | 4606 | 1305 |
| Q043 | e59892f5 | 2/4 | 2/4 | 2/4 | 385 | 353 | 3028 | 3791 | 1481 |
| Q044 | e5edb084 | 2/4 | 2/4 | 1/4 | 410 | 479 | 2987 | 3906 | 1532 |

## Q044 · Evidence from the same request

Trace `e5edb084990df736e5591c89ffa2ddaf` ran on 28 December 2026. The two screenshots show where the authentication runbook disappeared.

1. [Vector search](q044-vector-search.png) returned 15 candidates. The fifth result, `documents.4`, was `runbooks/incident-response/auth-service-degradation.pdf`.
2. [Reranking](q044-reranking.png) kept three chunks from ticket 1189 and two from the rate-limit runbook. The authentication runbook was absent. Coverage fell from two of four expected sources in the first five vector results to one of four after reranking.

The trace identifies a ranking failure for this request. It does not establish whether the omitted chunk contained every required fact.

## Follow-up evaluation

After a reranker quota failure, the team switched to `pinecone-rerank-v0`. On the same 50 questions, increasing the final context from five chunks (V4) to eight (V6) raised mean source recall from 88.33% to 92% and the CSM pass rate from 78% to 82%. Faithfulness fell from 0.9703 to 0.9615. Q044 passed the CSM check in V6 with the same expected-source coverage as V4. The additional chunks alone cannot explain that change.

The operator confirmed prompt v2 for both experiments. V6 metadata incorrectly lists v3. These later LangSmith runs used a different reranker and namespace from the original Phoenix trace.
