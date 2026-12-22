# rc check: which notes in your support memory are dangerous

A small tool for any support team that keeps notes for its agents, with Meko or without. It needs no
model and no network: only a CSV of answered tickets, the notes each answer used, and the customer's
reply.

```
python3 -m rc.check tickets.csv                # a Markdown report
python3 -m rc.check tickets.csv --json         # every note, for your own scripts
```

## Input

One row per answered ticket, in the order they were answered:

| Column | What goes there |
|---|---|
| `id` | ticket id |
| `area` | product area or queue (optional) |
| `code` | the resolution given |
| `outcome` | `helped`, `not_helped`, or empty (no reply yet) |
| `notes` | ids of the notes the answer used, separated by `;` |

With Meko the note ids come for free: every knowledge-base hit carries the `memory_id` of the note and
the `agent_id` of its author, so a desk only has to log which hits an answer relied on.

## What it flags

- **refuted**: used, at least one "not helped", never "helped".
- **stale**: it used to help, then at least two "not helped" after the last "helped" (a product update
  often looks like this).
- **broad**: used in three or more areas and failed outside its main one.
- **mixed**: right for some tickets and wrong for others.

For each flagged note it lists the **recall list**: tickets that used the note after it last helped and
have no reply yet. Those customers may be holding the wrong fix right now.

## How well it works on our worlds

Scored on our own runs with recall off (24 runs of 150 tickets per world set; customer replies drawn
again with the runs' noise: 30% silent, 10% false "helped"). `python3 -m rc.check_eval FILES`.

| | Worlds 201-210 (development: `mixed` was designed on these) | Worlds 301-310 (scored once, after) |
|---|---|---|
| Planted stale notes flagged | 32 of 41 | 37 of 41 |
| Flagged notes that were in fact wrong for most of their uses | 108 of 130 | 136 of 155 |
| Unflagged notes that were in fact wrong for most of their uses | 31 of 1,576 | 24 of 1,458 |
| Planted broad notes flagged | 0 of 46 | 1 of 42 |

Broad notes went unflagged because in these runs they never produced a "not helped": every answer that
used one was a ticket of its own family. Tickets of other families that gave a broad note's code did not
have the note among their hits, so a log of used notes cannot tie those errors to it.

`examples/` holds one exported run (`tickets_s301.csv`) and its report.
