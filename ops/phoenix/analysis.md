# Helix RAG — What changed in Phoenix?

**V6 found more of the expected sources, but answers took about
one second longer.** Some answers still missed important details.

I compared the same 10 questions on 28 December and 2 January.
Both runs started with 15 passages. The first kept five using
`bge-reranker-v2-m3`. V6 kept eight using `pinecone-rerank-v0`.

## What improved?

- **Q044 — Login failures.** In December, [vector search][search]
  ranked the authentication service runbook fifth. [Reranking][rank]
  dropped it. In V6, it ranked third. The answer now covered both
  a deleted API key and a possible service outage.
- **Q017 — HTTP 401.** The authentication guide ranked seventh
  in V6. Keeping eight passages let the model see it.
- **Q032 — Mobile editing.** Both answers said editing requires
  the web app. V6 also explained what users can do on mobile.

## What still went wrong?

**Q040 — Missing evidence.** V6 retrieved ticket 1212. The passages
described a support agent replaying missed webhooks. They did not
explicitly say that Helix never replays them automatically after
recovery. The answer left out that rule. Finding the right file
doesn't guarantee that the right paragraph reaches the model.

**Q039 — Missed detail.** Both times, the model saw the 80%, 100%
and 125% billing alerts. Both times, it gave the price without
mentioning the alerts. The evidence was there.

## Results across the 10 questions

- Average source recall rose from **77.5% to 90%**. Each question
  counts equally. Repeated passages from one file count once.
- Average response time rose from **3.75 to 4.82 seconds**.
  Search and reranking took 1.64 seconds in V6. Generating the
  answer took 3.14 seconds.
- Average model usage rose from **1,385 to 2,171 tokens** per
  request, counting the prompt and reply.

The new reranker already found the missing sources for Q040 and
Q044 in its first five results. Only Q017 needed the extra slots
to recover a missing source. Several settings changed, so this
sample cannot tell us how much each change helped.

See the [50-question evaluation](../../README.md#experiment-results)
for the broader comparison. The linked screenshots are from December.

[search]: q044-vector-search.png
[rank]: q044-reranking.png
