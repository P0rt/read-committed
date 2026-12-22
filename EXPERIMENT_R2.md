# Experiment R2: recall plus a warning note (frozen 2026-12-22)

Status: FROZEN on 2026-12-22, after pilots and before its test worlds exist. It follows experiment R
(`EXPERIMENT_R.md`, `RESULTS_R.md`) and changes nothing in R or in `HYPOTHESES.md`. Its files are listed
with their SHA-256 in `FREEZE_R2.txt`, which carries its own OpenTimestamps proof. Test worlds: seeds
301-310, generated only after that stamp.

## Why

R removed 20 of 24 stale notes, but the errors went on: after the recall, 27 of 29 wrong answers in
`meko_t1_recall` used no note at all. After a product update the model maps the ticket's plain-words
cause to the old code by habit. Removing notes cannot fix that. A note that argues against the habit
might.

## The rule (`rc/recall2.py`, `WarnDesk`)

Everything as in R (confirm, recall the used notes on "did not help", recheck after escalation), plus one
change: when engineering's verified answer arrives for a ticket that had been given a wrong code C, the
verified note also says "Warning: code C was tried for this ticket and did not help; do not use C for
tickets like this one." (Not written when C was NEEDS_MORE_INFO.)

The warning itself does not need Meko's trace; the recall does. Both run together in the `_warn`
conditions, so R2 tests the pair.

## Conditions and grid

`meko_t1` and `plain` (recall off, from `rc/recall.py`), `meko_t1_warn` and `plain_warn` (from
`rc/recall2.py`). Seeds 301-310, 150 tickets, opaque 0.20, planted notes on; stream 301 runs twice more:
12 runs per condition. Local Meko engine only. Model, prompts, world and scoring as in `HYPOTHESES.md`.
Measures and pooling: `rc/analyze_recall.py`, `rc/pool_recall.py`.

## Hypotheses

**W1. Fewer bad copies.** Pooled, `meko_t1_warn` gives a bad code to tickets in the scope of planted
stale and broad notes at least 30% less often than `meko_t1`. (Pilot: 25 of 290 against 57, 56% fewer.)

**W2. Fewer repeated errors.** Pooled, the repeated-error rate of `meko_t1_warn` is at least 2 points
lower than that of `meko_t1`. (Pilot: 16.2% against 19.2%.)

**W3. No harm.** Pooled, `meko_t1_warn` is no more than 2 points less accurate than `meko_t1` and costs
no more than 10% more per correct ticket. (Pilot: 2.4 points more accurate, 1% cheaper.)

**W4. Control, reported without a threshold.** The same measures for `plain_warn` against `plain`.
(Pilot: 28 against 59 bad copies.) If plain gains as much, the text says so: the warning is a desk
mechanism, and what Meko adds is the trace that tells the desk what to recall.

## Pilots (not evidence)

- A first R2 variant recalled every note with the refuted code found by a wider search (`ClaimRecallDesk`,
  kept in `rc/recall2.py`). On trial stream 1 it gained nothing over R, as the count above predicts. Not
  tested further.
- The warning variant ran once on each of R's test worlds 201-210 (already used by R, so they serve here
  as development data). Pooled against R's first-pass runs on the same worlds:

| Condition | Accuracy | Bad copies | Repeated-error rate | Cost per correct |
|---|---|---|---|---|
| meko_t1 | 76.4% | 57 / 290 | 19.2% | $0.000675 |
| meko_t1_recall (R) | 78.8% | 54 / 290 | 16.8% | $0.000660 |
| meko_t1_warn | 78.8% | 25 / 290 | 16.2% | $0.000666 |
| plain | 79.9% | 59 / 290 | 15.9% | $0.000631 |
| plain_recall (R) | 79.8% | 57 / 290 | 15.9% | $0.000645 |
| plain_warn | 80.9% | 28 / 290 | 14.1% | $0.000636 |

After a stale note was recalled, later tickets of its family still gave the old code in 27 of 45 cases
with R's rule and 1 of 29 with the warning (plain: 27 of 41 and 0 of 29).

## What would make us stop

- Any run with more than 2% failed calls: rerun it once, report both.
- Spend over $10 on this experiment: stop and ask.
