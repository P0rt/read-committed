# Experiment R2: results (2026-12-22)

Grid as frozen in `EXPERIMENT_R2.md`: streams 301-310 plus stream 301 twice more, 12 runs of 150 tickets
per condition, local Meko engine, Haiku 5.5. No run failed. Spend about $3.7. Pooled numbers from
`python3 -m rc.pool_recall runs/r2_grid/rep_*/*.json`.

| Condition | Accuracy | Bad copies (stale + broad) | Repeated-error rate | Cost per correct |
|---|---|---|---|---|
| meko_t1 | 75.5% | 103 / 369 (27.9%) | 19.8% | $0.000687 |
| meko_t1_warn | 77.9% | 51 / 369 (13.8%) | 16.0% | $0.000682 |
| plain | 77.4% | 107 / 369 (29.0%) | 18.4% | $0.000642 |
| plain_warn | 78.0% | 43 / 369 (11.7%) | 16.3% | $0.000677 |

## Hypotheses

- **W1 (bad copies at least 30% fewer): supported.** 51 against 103, 50% fewer.
- **W2 (repeated-error rate at least 2 points lower): supported.** 3.9 points lower.
- **W3 (no harm: accuracy within 2 points, cost within +10%): supported.** 2.4 points more accurate,
  0.7% cheaper per correct ticket.
- **W4 (plain control):** bad copies 107 to 43 (60% fewer), repeated errors 2.2 points lower, accuracy
  0.6 points higher, cost per correct 5.5% higher. The warning works on plain retrieval too: it is a desk
  mechanism. What Meko adds is the trace (memory id and author on every hit) that tells the desk which
  note to recall; the plain index has that only because we built it.

## Also measured (no threshold)

- Stale notes recalled: 19 of 24 (Meko), 18 of 24 (plain). Broad notes recalled: 0 of 36 in both.
- After a stale note was recalled, later tickets of its family gave the old code in 9 of 56 cases on
  Meko (R's rule without the warning, on R's worlds: 29 of 58) and 10 of 60 on plain.
- Rechecks hurt: on Meko 36 rechecks fixed 2 answers and broke 4; on plain 46 rechecks fixed 4 and broke
  14, which brings plain's final accuracy back to 77.4%. The gain comes from recall plus the warning, not
  from rechecking old tickets. A desk that used this rule should drop rechecks or send them to a person.
