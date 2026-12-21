# Experiment R: results (2026-12-21)

Grid as frozen in `EXPERIMENT_R.md`: streams 201-210 plus stream 201 twice more, 12 runs of 150 tickets
per condition, local Meko engine, Haiku 5.5. No run failed. Spend about $3.7. Pooled numbers from
`python3 -m rc.pool_recall runs/r_grid/rep_*/*.json`.

| Condition | Accuracy | Bad copies (stale + broad) | Repeated-error rate | Cost per correct |
|---|---|---|---|---|
| meko_t1 | 77.3% | 67 / 356 (18.8%) | 18.2% | $0.000665 |
| meko_t1_recall | 79.1% | 63 / 356 (17.7%) | 16.2% | $0.000656 |
| plain | 80.2% | 73 / 356 (20.5%) | 15.5% | $0.000626 |
| plain_recall | 80.2% | 65 / 356 (18.3%) | 15.5% | $0.000638 |

## Hypotheses

- **R1 (bad copies at least 30% fewer): not supported.** 63 against 67, 6% fewer.
- **R2 (repeated-error rate at least 3 points lower): not supported.** 2.0 points lower.
- **R3 (no harm: accuracy within 2 points, cost within +10%): supported.** 1.8 points more accurate,
  1.4% cheaper per correct ticket.
- **R4 (plain control):** accuracy the same, bad copies 73 to 65, repeated errors the same.

## What happened (exploratory, not part of the frozen tests)

Recall found and removed the stale notes: 20 of 24 in `meko_t1_recall` and 20 of 24 in `plain_recall`,
a median of 15 and 15.5 tickets after the product update. No broad note was ever recalled (0 of 36).

Removing the note did not stop the error. After the stale note was recalled, 29 of 58 later tickets of
its family in `meko_t1_recall` (32 of 51 in `plain_recall`) still gave the old code. The old code lived
in other notes too: escalation notes and resolver notes written before the update, each a correct claim
at the time. Recall removes the one note a complaint points to, while the claim survives in its copies.
A recall that follows the claim (every note giving that code for that kind of ticket), not the single
note, is the next thing to test; it would need its own freeze and new worlds.

Rechecks were few and did not help on Meko: 24 rechecks, 1 fixed an answer, 3 broke one, 5 changed a
wrong answer to another wrong one (plain: 34 rechecks, 6 fixed, none broke).

Recall did not make Meko beat plain retrieval: `plain` stays the most accurate condition.
