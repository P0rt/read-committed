# Read Committed (ContextCon, work in progress)

A support desk of five agents (triage, three resolvers drawn per ticket, a reviewer) on Meko shared memory,
plus a measurement kit. State: week 1 (December 9 to 13, 2026).

- `rc/world.py`: trial world of a fictional payments service (25 incident families, 40 codes, streams of
  tickets with repeats, sealed answer key and its SHA-256, a check that no ticket holds personal data).
- `rc/meko.py`: thin client, the same calls for the local open-source engine and for Meko Cloud.
- `scripts/local_engine.sh`: starts the open-source engine offline (own network namespace, unprivileged
  user, scrubbed environment) and exposes it on a Unix socket.
- `rc/llm.py`: OpenRouter backend and a free deterministic stub used only to test the plumbing.
- `rc/desk.py`, `rc/run.py`: the desk, the memory conditions (none, meko_t0, meko_t1, pass_all; plain
  retrieval next), noisy customer replies, run logs.

Local numbers are labelled "open-source meko engine, version 1.20261123.1, local". Stub runs measure nothing.

    unshare --net -- bash scripts/local_engine.sh rc_dev /var/lib/meko-sandbox/run/rc_dev.sock &
    python3 -m rc.run --cond meko_t1 --stream 1 --n 20 --sock /var/lib/meko-sandbox/run/rc_dev.sock
    python3 -m pytest -q tests
