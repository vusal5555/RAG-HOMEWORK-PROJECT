# Helix support assistant — production readiness

2 January 2027

**HOLD the rollout to 40 customer success managers (CSMs).**

In each run, nine of 50 answers failed the support review. For example, a customer might
wait for missed webhook events to arrive after their endpoint recovers.
Helix does not resend them automatically. Both runs left that out.

Keep replies under human review until the team verifies the fixes below.

## What improved, and what still falls short?

- **Support quality passed.** The CSM judge checked whether each answer
  included the required facts and next steps. V6 and V7 each scored 82% (41/50).
  The minimum was 75% (38/50).
- **Faithfulness fell short.** This measures how well the retrieved text
  supports the answer's claims. V6 scored 0.9615 and V7 scored 0.9714.
  The target was about 0.993. Against the rounded baseline of 0.943,
  even the higher score gained only 0.0284.
  The requirement was a gain of 0.05.
- **Data checks passed.** All 11 chunk checks, both embedding checks and
  nine automated tests passed. Invalid chunks stop embedding. Invalid
  vector dimensions stop storage.

## Which answers should we review first?

In V7, 40 of 50 answers earned full credit for faithfulness. Start
with the seven lowest scores, in order from lowest to highest.

- Q050 (0.7778), Q043 and Q048 (0.8000 each)
- Q044 (0.8235), Q031 (0.8667), Q034 and Q046 (0.8750 each)

The average fell about 0.0216 short. If the six lowest scores rose
to 1.0 and all others stayed fixed, the average would reach 0.9926.
Raising all seven to 1.0 would bring it to 0.9951. These are examples.
Smaller gains across more answers could also reach the target.

For each answer, compare each claim with the passages the model saw.
If evidence was missing, check search and reranking. If the model
added an unsupported claim, test a prompt that asks it to state what
it cannot verify. If the evidence supports the claim, review the
judge's score. Repeat the full evaluation before claiming a gain.

## Did giving the model more evidence help?

With five passages (V4), the assistant found 88.33% of expected sources
on average. With eight (V6), it found 92%. Two more answers passed.

The trade-off was lower faithfulness (0.9703 to 0.9615) and 35% more
tokens per answer. The time to complete 95% of requests rose from
5.91 to 6.68 seconds. These figures compare V4 with V6 only.

Both runs used prompt v2. LangSmith incorrectly labeled V6 as v3.

## What happened when we repeated V6?

V7 retrieved the same passages for every question. Eight questions
failed both times. Q043 changed to a fail and Q049 to a pass.
The higher faithfulness score did not translate into more support
passes. Check disputed grading decisions before changing the model.

## Where did answers go wrong?

The [Phoenix review](../ops/phoenix/analysis.md) covered ten questions
before and after the retrieval changes.

- **Retrieval lost evidence (Q044).** Vector search ranked the
  authentication service degradation guide fifth. Reranking dropped it, leaving
  five passages from two documents. The newer run recovered it.
- **Generation skipped evidence (Q039).** The model saw the usage
  alerts at 80%, 100% and 125% but left them out of the answer.

In V6, redaction hid the public support address (Q035). The privacy
checks can catch exposed addresses but cannot detect over-redaction.

## What would change the decision to GO?

1. **Repeat the quality evaluation.** Score the baseline and candidate
   with the same judges. Use the unrounded baseline. Require all 50
   questions scored, at least 38 CSM passes and a faithfulness gain
   of at least 0.05.
2. **Verify the fixes.** Have the support lead review all ten questions
   that failed the support check in either run.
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
