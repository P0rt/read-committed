# Experiment R: recalling a note through Meko's trace (frozen 2026-12-21)

Status: FROZEN on 2026-12-21, after a pilot on trial stream 1 and before its test worlds exist. Added
after the freeze of `HYPOTHESES.md`. It changes nothing there: H1-H6, their code, prompts, conditions and
test streams 101-110 stay as frozen. The files of this experiment are listed with their SHA-256 in
`FREEZE_R.txt`, which carries its own OpenTimestamps proof. Its test worlds (seeds 201-210) are generated
only after that stamp.

## Why

The pilot of H6 showed a hole in every memory policy we froze. A note that was right when written and
went stale after a product update is copied by most later tickets of its family, and no rule removes it.
A "did not help" reply deletes only the note written from that ticket, never the note the wrong answer
came from. The desk forgets which notes an answer was built on.

Meko returns, with every knowledge-base hit, the memory id and the agent that wrote it. That is enough to
know, for each answer, which notes it used. Experiment R tests whether using that trace fixes the hole.

## The rule (`rc/recall.py`)

For each answered ticket the desk keeps the notes it read whose code it gave ("used" notes).

1. **Confirm.** A "helped" reply on a ticket marks the notes it used as right up to that ticket.
2. **Recall.** A "did not help" reply on a ticket removes every note it used at once: from Meko's
   knowledge base (`DELETE /promoted-memories`) or its memories, so no agent of any team reads it again.
3. **Recheck.** When engineering's verified answer for that ticket arrives (escalation, 5 tickets later),
   every other ticket that used a recalled note after the note's last confirmed use, and has no complaint
   of its own, is answered again with the verified note in reach. A changed code goes to the customer as a
   correction. No new note is written by a recheck.

## Conditions

| Name | What it is |
|---|---|
| `meko_t1` | The frozen `meko_t1` policy, run through `rc/recall.py` with recall off. |
| `meko_t1_recall` | `meko_t1` plus the rule above. |
| `plain` | The frozen `plain` policy (BM25), recall off. |
| `plain_recall` | `plain` plus the same rule, with ids kept by our own index. A control: it tells whether the effect needs Meko or only needs ids. |

One difference from `rc/run.py`, the same in all four: a customer may reply to any answer, not only to an
answer that produced a note. In `rc/run.py` a ticket that silently copied a stale note was never heard
from, so no rule could ever learn from it. Everything else (ticket order, reply delays, 30% silence, 10%
false "helped", escalation, the 8 planted notes per stream) is the frozen setup. An earlier version of
this runner, with the reply rule of `rc/run.py` and recall off, gave the same answers as `rc/run.py` on
stream 1 (stub model, `plain` and `meko_t1`).

## Fixed before the test worlds

- Model, world, prompts, scoring: as in `HYPOTHESES.md`. Local Meko engine only: the planted notes are
  deliberately wrong or go stale, and the organisers' written answer did not name that test for the cloud.
- Test streams: seeds 201-210, 150 tickets, opaque share 0.20, planted notes on (`--wrong`); stream 201
  runs twice more, so 12 runs per condition. Trial stream 1 is never reported as a result.
- Measures: `rc/analyze_recall.py` (it adds to the frozen `rc/analyze.py`).
  - *bad copies*: later tickets in the scope of a planted stale or broad note (stale: its family after
    the update; broad: other families of its product area) answered with the note's bad code. Counted
    on first answers.
  - *repeated-error rate*: the frozen measure of H4.
  - accuracy (first answers), cost per correct ticket (rechecks included).

## Hypotheses

**R1. Recall stops the spread of stale and broad notes.** Pooled over the 12 runs, `meko_t1_recall`
gives a bad code to tickets in the scope of planted stale and broad notes at least 30% less often than
`meko_t1`. (Pilot: 4 of 40 against 15 of 40.)

**R2. Fewer repeated errors.** Pooled, the repeated-error rate of `meko_t1_recall` is at least 3 points
lower than that of `meko_t1`. (Pilot: 21.4% against 27.8%.)

**R3. Recall does no harm.** Pooled, `meko_t1_recall` is no more than 2 points less accurate than
`meko_t1`, and costs no more than 10% more per correct ticket. (Pilot: 7.3 points more accurate, 9%
cheaper.)

**R4. Control, reported without a threshold.** The same three measures for `plain_recall` against
`plain`. If recall helps plain retrieval as much, the text says so: recall is a desk mechanism that needs
an id for every hit; Meko's trace gives that id and the author out of the box, while the plain index has
it only because we built it.

Reported for every recall run, without a threshold: how many stale and broad notes were recalled and how
many tickets after their event; how many recalled notes were right for their own tickets (escalation
notes lost); rechecks that fixed an answer, broke one, or changed nothing.

## Pilot (trial stream 1, one run each; not evidence)

| Condition | Accuracy | Bad copies (stale + broad) | Repeated-error rate | Cost per correct |
|---|---|---|---|---|
| meko_t1 | 66.7% | 15 / 40 | 27.8% | $0.00081 |
| meko_t1_recall | 74.0% | 4 / 40 | 21.4% | $0.00074 |
| plain | 74.7% | 5 / 40 | 20.6% | $0.00071 |
| plain_recall | 72.7% | 6 / 40 | 22.2% | $0.00071 |

What the pilot showed besides the table: one of two stale notes was recalled in `meko_t1_recall` (25
tickets after the update), both in `plain_recall` (13 and 36 tickets); no broad note was recalled in
either; 5 and 2 rechecks ran, one fixed an answer, none broke one. The first version of the rule
rechecked at once, without the verified note and without confirmations; its rechecks changed nothing in
18 cases and it never recalled a stale note, because tickets that copied it silently never got a reply.
The rule above is the second version; no other version was tried.

The pilot also showed one stream varies a lot between runs of the same condition (plain: 65.3% in the
first pilot, 74.7% here, with the reply change). One stream proves nothing either way.

## Known limitation (found 2026-12-21, not changed)

About a third of resolver calls and a fifth of reviewer calls in the memory conditions reach the frozen
400-token cap; Haiku 5.5 spends part of it on reasoning, and the reply is cut. The desk then falls back
to the reviewer's or the resolver's code. A check on trial stream 1 with a 1,500-token cap moved accuracy
by less than one point (`meko_t1` 72.0% to 72.7%, `none` 66.7% to 67.3%) and raised cost by about 13%.
The cap stays as frozen, in both experiments.

## What would make us stop

- Any run with more than 2% failed calls: rerun it once, report both.
- Spend over $15 on this experiment: stop and ask.
