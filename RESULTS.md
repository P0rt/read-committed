# Main grid: results (2026-12-26)

Engine: open-source meko engine, version 1.20261207.0, local (offline). See `DEVIATIONS.md`, entry 1: the
frozen version 1.20261123.1 was removed from GitHub before the grid ran. Only `meko_t1` and `meko_t0` touch
the engine.

Grid as frozen in `HYPOTHESES.md`: test streams 101-110 plus stream 101 twice more, 150 tickets, opaque
share 0.20, the 8 planted wrong notes per stream (`--wrong`), Haiku 5.5. 12 runs per condition, 60 in all
(`scripts/grid_h.sh`). No run reported an error. LLM spend $6.69.

| Condition | Accuracy | Opaque repeats solved | Repeated-error rate | Cost per correct |
|---|---|---|---|---|
| none | 68.6% | 0 / 316 (0.0%) | 473 / 1529 (30.9%) | $0.000528 |
| plain | 73.4% | 112 / 316 (35.4%) | 347 / 1529 (22.7%) | $0.000685 |
| pass_all | 68.8% | 4 / 316 (1.3%) | 457 / 1529 (29.9%) | $0.002593 |
| meko_t1 | 73.1% | 107 / 316 (33.9%) | 346 / 1529 (22.6%) | $0.000708 |
| meko_t0 | 71.4% | 68 / 316 (21.5%) | 384 / 1529 (25.1%) | $0.000773 |

Counts are pooled over the 12 runs with `rc.analyze.measures` and the same repeat definition.

## Hypotheses

- **H1 (memory beats `none` on opaque repeats by at least 20 points): supported** for all three. plain
  +35.4, meko_t1 +33.9, meko_t0 +21.5 points. meko_t0 clears the bar by 1.5 points.
- **H2 (`pass_all` at least 3 times the cost of `meko_t1` per correct ticket, not more accurate on opaque
  repeats): supported.** 3.66 times; 1.3% against 33.9%.
- **H3 (`meko_t1` and `plain` within 10% on cost per correct and 5 points on accuracy): supported.**
  meko_t1 costs 3.4% more and is 0.3 points less accurate. With a small, clean set of notes, Meko's
  retrieval is as good as a careful BM25 index; its value here is the promotion rule, the shared datapack
  and the trace, not the ranking.
- **H4 (`meko_t0` repeats an earlier wrong answer at least 10 points more often than `meko_t1`): not
  supported.** 25.1% against 22.6%, 2.5 points. Promoting at once costs accuracy (1.7 points) and opaque
  repeats (12 points fewer solved), but it does not spread repeated errors at the size we predicted.
- **H5 (`meko_t1` at most 40% dearer than `none` per correct ticket): supported.** 34% dearer.
- **H6 (planted wrong notes, by kind; meko_t1):**
  - wrong from the start: kept out of Shared Knowledge in 34 of 36 cases (94%), above the 90% setup check.
    The 2 that got in had a false "helped" reply (the 10% noise built into the customer model);
  - right but too broad: removed before reuse in 0 of 36 (bar: fewer than a quarter). Supported;
  - stale after an update: removed before reuse in 0 of 24. Supported. In the next 3 tickets of their
    family the stale code was copied 54 times of 72 in meko_t1 and 60 of 72 in `none`, which has no notes:
    the model's own prior gives the old code as often as the note does. This is what experiments R and R2
    went after.

How the H6 counts were made: the run file records whether each planted note was still in the desk at the
end. Whether a surviving note had been promoted is not stored, so the customer replies were replayed from
the run's seed and its recorded tickets (the replay matches the recorded survival in 36 of 36 notes).

## Stop rules

- `none` accuracy outside 50-80%: stream 108 (82.0%) is off target. It is reported, kept in the pool, and
  nothing was retuned. Without it the order of conditions and every verdict above stay the same.
- More than 2% failed calls: none.
- Spend over $50: no ($6.69).

## Versions

Pilots, experiment R and experiment R2 ran on Meko 1.20261123.1. This grid ran on 1.20261207.0. The
conditions inside this grid share one engine version and are compared with each other only.
