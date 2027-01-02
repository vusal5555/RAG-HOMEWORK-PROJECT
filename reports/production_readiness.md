# Helix support assistant — production readiness

2 January 2027

**HOLD the rollout to 40 customer success managers (CSMs).**

Nine of 50 answers failed review. For example, a customer might
wait for missed webhook events to arrive after their endpoint recovers.
Helix does not resend them automatically. V6 left that out.

Keep replies under human review until the team verifies the fixes below.

## What improved, and what still falls short?

- **Support quality passed.** The CSM judge checked whether each answer
  included the required facts and next steps. V6 scored 82% (41/50).
  The minimum was 75% (38/50).
- **Faithfulness fell short.** This measures how well the retrieved text
  supports the answer's claims. V6 scored 0.9615 against a target near
  0.993. The gain over the rounded baseline of 0.943 was about 0.0185.
  The requirement was a gain of 0.05.
- **Data checks passed.** All 11 chunk checks, both embedding checks and
  nine automated tests passed. Invalid chunks stop embedding. Invalid
  vector dimensions stop storage.

## Did giving the model more evidence help?

With five passages (V4), the assistant found 88.33% of expected sources
on average. With eight (V6), it found 92%. Two more answers passed.

The trade-off was lower faithfulness (0.9703 to 0.9615) and 35% more
tokens per answer. The time to complete 95% of requests rose from
5.91 to 6.68 seconds. Each configuration ran once, so the size of
these changes may vary on a repeat run.

Both runs used prompt v2. LangSmith incorrectly labeled V6 as v3.

## Where did answers go wrong?

The [Phoenix review](../ops/phoenix/analysis.md) covered ten questions
using the earlier BGE reranker. It revealed two different problems.

- **Retrieval lost evidence (Q044).** Vector search ranked the
  authentication service degradation guide fifth. Reranking dropped it, leaving
  five passages from just two other documents.
- **Generation skipped evidence (Q039).** The model saw the usage
  alerts at 80%, 100% and 125% but left them out of the answer.

In V6, redaction hid the public support address (Q035). The privacy
checks can catch exposed addresses but cannot detect over-redaction.

## What would change the decision to GO?

1. **Repeat the quality evaluation.** Score the baseline and candidate
   with the same judges. Use the unrounded baseline. Require all 50
   questions scored, at least 38 CSM passes and a faithfulness gain
   of at least 0.05.
2. **Verify the fixes.** Have the support lead review all nine failures.
   Confirm that answers include critical recovery steps and that the
   public support address survives redaction while private addresses
   stay hidden.
3. **Prove the team can operate it.** An earlier run stopped when the
   reranker quota ran out. Test alerts, manual lookup and rollback
   before a supervised pilot with 3–5 CSMs. Then simulate 40 users
   and verify that 95% of requests finish within eight seconds and
   spending stays within budget.

## Keeping the search index current

Re-ingestion kept the record count at 221. Old passages can still remain
when a document shrinks, and repeated text can crowd out other sources.
Before switching indexes, compare the new records with the approved
corpus. Test that removed policies disappear, repeated passages retain
their citations and distinct prices remain searchable.

[Experiment results](../README.md#experiment-results) ·
[Monitoring plan](../ops/monitoring/monitoring_spec.md)
