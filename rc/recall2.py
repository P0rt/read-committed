"""Experiment R2: recall that follows the claim, not the single note. Added 2026-12-22 after experiment R
(RESULTS_R.md). Experiment R's files (recall.py, analyze_recall.py) are imported, never changed.

What R showed: recall found and removed the stale note, but half of the later tickets of its family still
gave the old code, because the same claim lived in other notes (escalation and resolver notes written
before the product update). R2 changes one thing. On a "did not help" reply for ticket T, answered with
code C, the desk recalls the notes T used (as in R) and also searches its notes again with T's own triage
query, wider (top 10 instead of 4), and recalls every hit that gives the same code C. Those are copies of
the claim the customer just refuted for this kind of ticket. Confirmation and rechecks work as in R.

Conditions: meko_t1_claim, plain_claim (baselines meko_t1 and plain come from rc.recall, recall off).
Second variant, added after the claim pilot showed no gain: meko_t1_warn, plain_warn (see WarnDesk).

python3 -m rc.recall2 --cond meko_t1_claim --stream 1 --n 150 --opaque 0.2 --wrong --llm openrouter \
    --engine local --sock PATH --out runs/r2_pilot
"""
import json, os, sys
from . import recall as R
from .desk import bm25
from .meko import kb_texts

WIDE = 10


class ClaimRecallDesk(R.RecallDesk):
    def handle(self, ticket):
        r = super().handle(ticket)
        self.given = getattr(self, "given", {})
        self.given[ticket["id"]] = r["code"]
        return r

    def copies(self, tid):
        """Notes, found with tid's own query (top WIDE), that give the code tid was given."""
        code, q = self.given.get(tid), self.query.get(tid)
        if not code or not q:
            return []
        if self.cond == "plain":
            live = [(mid, n) for mid, n in self.notes.items() if n["promoted"]]
            sc = bm25(q, [n["text"] for _, n in live])
            hits = [mid for s_, (mid, n) in sorted(zip(sc, live), key=lambda x: (x[0], x[1][1]["text"]), reverse=True)[:WIDE]
                    if s_ > 0]
        else:
            res, _ = self.meko.search(self.dp, q, source="knowledge_base", agent="recall", limit=WIDE)
            hits = [h["id"] for h in kb_texts(res)]
        return [m for m in hits if m in self.notes and self.notes[m].get("code") == code]

    def complaint(self, tid, at, idx_of, complained):
        if self.recall_on:
            extra = [m for m in self.copies(tid) if m not in self.used.get(tid, [])]
            self.claim_extra = getattr(self, "claim_extra", 0) + len(extra)
            self.used[tid] = list(self.used.get(tid, [])) + extra
        super().complaint(tid, at, idx_of, complained)


class WarnDesk(R.RecallDesk):
    """Recall as in R, plus a warning in the escalation note: when the escalated ticket had been given a
    wrong code C, the verified note also says that C did not help for this kind of ticket. R showed that
    after a product update most wrong answers used no note at all (the model's own habit), so removing
    notes cannot fix them; a note that argues against the habit might."""

    def handle(self, ticket):
        r = super().handle(ticket)
        self.given = getattr(self, "given", {})
        self.given[ticket["id"]] = r["code"]
        return r

    def escalation(self, ticket, code):
        given = getattr(self, "given", {}).get(ticket["id"])
        if not self.recall_on or not given or given in (code, "NEEDS_MORE_INFO"):
            return super().escalation(ticket, code)
        text = ("Escalation confirmed: %s Resolution code %s. Warning: code %s was tried for this ticket and "
                "did not help; do not use %s for tickets like this one." % (ticket["text"], code, given, given))
        if self.cond.startswith("meko"):
            mid = self.meko.add(self.dp, text, "escalation")
            self.meko.promote(self.dp, [mid])
        else:
            self._nid = getattr(self, "_nid", 0) + 1
            mid = "n%d" % self._nid
        self.notes[mid] = {"text": text, "ticket": ticket["id"], "code": code, "promoted": True,
                           "helped": 1, "escalation": True, "warning": given}
        self.warnings = getattr(self, "warnings", 0) + 1
        return mid


KINDS = {"_claim": ClaimRecallDesk, "_warn": WarnDesk}


def main():
    argv = sys.argv[1:]
    i = argv.index("--cond")
    cond = argv[i + 1]
    suffix = next((k for k in KINDS if cond.endswith(k)), None)
    base = cond[: -len(suffix)] if suffix else None
    if base not in ("meko_t1", "plain"):
        raise SystemExit("--cond: meko_t1_claim, plain_claim, meko_t1_warn or plain_warn (baselines: rc.recall)")
    argv[i + 1] = base + "_recall"
    out = argv[argv.index("--out") + 1] if "--out" in argv else "runs"
    tmp = os.path.join(out, ".tmp_" + cond)
    if "--out" in argv:
        argv[argv.index("--out") + 1] = tmp
    else:
        argv += ["--out", tmp]
    R.RecallDesk = KINDS[suffix]
    sys.argv = ["rc.recall"] + argv
    R.main()
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(tmp):
        d = json.load(open(os.path.join(tmp, f)))
        d["summary"]["cond"] = cond
        d["summary"]["experiment"] = "R2"
        json.dump(d, open(os.path.join(out, f.replace(base + "_recall", cond)), "w"), indent=1)
        os.remove(os.path.join(tmp, f))
    os.rmdir(tmp)


if __name__ == "__main__":
    main()
