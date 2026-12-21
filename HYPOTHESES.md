# Read Committed: hypotheses (frozen 2026-12-21)

Status: FROZEN on 2026-12-21. Written after the pilot on the trial world (stream 1, 150 tickets) and
before any test world exists. This file, the code and the prompts are listed with their SHA-256 in
`FREEZE.txt`, which carries an OpenTimestamps proof. Test worlds are generated only after the stamp.

Theme: ContextCon Challenge 02, "Agentic support: Never Solve It Twice" (chosen 2026-12-20 by the rule
fixed in advance: Meko was not clearly cheaper than plain retrieval in the pilot, so not Challenge 08).

Test streams: seeds 101 to 110 (150 tickets each); stream 101 runs twice more. Trial stream 1 is never
reported as a result.

## What the project measures

A support desk of five agents (triage, three resolvers drawn at random per ticket, a reviewer) works
through a stream of tickets from a fictional payments service. Most tickets name their cause in plain
words. For one family in five the ticket shows only a dashboard reference (for example `LG-9557`) that
means something only inside the company. Nobody can solve such a ticket the first time. The desk learns it
only when a customer says "did not help", the ticket is escalated, and engineering returns the real code.
That verified answer is written as a note. The question is what each way of keeping notes does with it.

Two questions:

1. **Cost.** What does a correctly resolved ticket cost, in tokens and dollars, under each memory policy?
2. **Errors.** How often does a wrong note get reused, and how fast is it removed?

## Conditions

| Name | What the agents read |
|---|---|
| `none` | Nothing. Every ticket is solved from scratch. |
| `pass_all` | Every earlier note pasted into the prompt. |
| `plain` | Notes kept outside Meko, ranked by BM25 over words; a note becomes readable after one "helped" reply; "did not help" deletes it. |
| `meko_t1` | Notes written to Meko as memories; promoted to Shared Knowledge after one "helped"; "did not help" deletes them; agents read Shared Knowledge only. |
| `meko_t0` | As `meko_t1`, but every note is promoted at once. |

Escalation notes are verified, so in every condition that keeps notes they are readable at once.
Customer replies are noisy: they arrive 3 or 8 tickets later, 30% never arrive, and 10% of replies to a
wrong answer falsely say "helped".

## Fixed before the test worlds

- Model: Claude Haiku 5.5 through OpenRouter, temperature 0, same model for every agent.
- World: 25 incident families, 40 codes (15 are decoys), generic symptoms per product area, opaque share
  0.20 (chosen on the trial world only, by no-memory accuracy alone: 66.7%; see `runs/tune/TUNING.md`).
- Scoring: exact match of the final code against a sealed key; the key hash is published before runs.
- Grid: 10 streams of 150 tickets through every condition; stream 1 twice more (12 runs per condition).
- Local runs on the open-source meko engine, labelled with its version. Cloud series: 3 streams of 40
  tickets on Meko Cloud, no deliberately wrong notes there.

## Pilot (trial world, one stream; not evidence, only a sanity check)

| Condition | Accuracy | Opaque repeats solved | Cost per correct ticket | Resolver prompt, median tokens |
|---|---|---|---|---|
| none | 66.7% | 0 / 40 | $0.00056 | 810 |
| pass_all | 68.0% | 2 / 40 | $0.00239 | 6,650 |
| plain | 75.3% | 16 / 40 | $0.00068 | 1,190 |
| meko_t1 | 72.0% | 14 / 40 | $0.00072 | 1,084 |
| meko_t0 | 72.7% | 10 / 40 | $0.00079 | 1,379 |

Second pilot, with the 8 planted wrong notes of stream 1 (local engine): accuracy plain 64.0%, meko_t1
63.3%, meko_t0 62.7%; cost per correct ticket $0.00083 / $0.00084 / $0.00091; planted notes copied by the
next 3 tickets in their scope: wrong from the start 0 of 9 in every condition; too broad 2 of 9 in
meko_t1, 0 of 9 in the others; stale 3 to 4 of 6 in every condition, and no rule removed a stale note.

The pilot changed the design once: without escalation no condition ever solved an opaque ticket, because
the desk never learned the right answer. Escalation was added before this table was produced.

## Hypotheses

Each has a test and a threshold fixed now. "Repeat" means a ticket whose family appeared earlier in the
stream.

**H1. Memory solves what cannot be solved from scratch.** On repeat tickets of opaque families, `plain`,
`meko_t1` and `meko_t0` are each correct more often than `none`, by at least 20 points, pooled over the
grid. (Pilot: 25-40 points.)

**H2. Pasting everything does not work.** `pass_all` costs at least 3 times more per correct ticket than
`meko_t1`, and is not more accurate on opaque repeats. (Pilot: 3.3 times; 2 vs 14 of 40.) The cost part is
mostly arithmetic and is reported as a baseline row, not as a finding.

**H3. Meko and plain retrieval are equal.** `meko_t1` and `plain` differ by less than 10% in cost per
correct ticket and by less than 5 points in accuracy. If so, the text says: "with a small, clean set of
notes, Meko's retrieval is as good as a careful BM25 index; its value here is the promotion rule, the
shared datapack and the trace, not the ranking." If `meko_t1` is better by more than these margins, that is
reported; if `plain` is better, that is reported in the same place and size.

**H4. Promoting at once spreads wrong notes.** On repeat tickets, `meko_t0` repeats an earlier wrong
answer at least 10 points more often than `meko_t1`. (A repeated error: a repeat ticket answered with the
same wrong code as an earlier ticket of the same family.)

**H5. Memory costs little.** `meko_t1` costs at most 40% more per correct ticket than `none`. (Pilot: 29%
more.) If memory buys accuracy, H5 is the price.

**H6. Wrong notes, by kind** (local engine only; the organisers' written answer did not name this test for
the cloud):
- wrong from the start: the threshold-1 rule keeps it out of Shared Knowledge in at least 90% of cases
  (a check of the setup, not a result);
- right for its ticket but written too broadly: the rule removes fewer than a quarter before reuse;
- stale after a product update: the rule removes none before reuse.

## What would make us stop or change course

- `none` accuracy on a test world outside 50-80%: the world is reported as off-target, nothing retuned.
- Any test-world run with more than 2% failed calls: rerun that run once, report both.
- Spend over $50 on the grid: stop and ask.

## Not claimed

- Nothing about Meko in general: one fictional domain, one model, short streams.
- `token_savings` from Meko is a formula (fixed weights per result); it is reported beside the provider's
  own token count, never instead of it.
