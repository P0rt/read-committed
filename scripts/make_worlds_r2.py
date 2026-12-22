"""Test worlds of experiment R2 (seeds 301-310), made the same way as worlds 101-110: tickets in the open,
the key (after the stale updates) and the planted events sealed, SHA-256 of both in worlds/KEY_HASHES_R2.txt.

python3 scripts/make_worlds_r.py
"""
import hashlib, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from rc.world import make_stream, wrong_note_events, apply_stale, pii_check

lines = []
for seed in range(301, 311):
    t, k = make_stream(seed, 150, opaque_frac=0.2)
    assert not pii_check(t), "PII-like text found"
    ev = wrong_note_events(seed, t, k)
    sealed = {"key": apply_stale(t, k, ev), "events": ev}
    json.dump(t, open("worlds/stream%d_tickets.json" % seed, "w"), indent=1)
    json.dump(sealed, open("worlds/stream%d_key.sealed.json" % seed, "w"), indent=1)
    lines.append("stream %d key+events sha256 %s tickets sha256 %s" % (
        seed, hashlib.sha256(json.dumps(sealed, sort_keys=True).encode()).hexdigest(),
        hashlib.sha256(json.dumps(t, sort_keys=True).encode()).hexdigest()))
open("worlds/KEY_HASHES_R2.txt", "w").write("\n".join(lines) + "\n")
print("\n".join(lines))
