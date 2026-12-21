"""Experiment R: note recall. A separate experiment added after the freeze of HYPOTHESES.md (H1-H6); the frozen
files (desk.py, run.py, world.py, analyze.py) are imported, never changed.

The frozen desk forgets which notes an answer was built on. A "did not help" reply deletes only the note
written from that ticket, so a promoted note that is wrong for the tickets that read it (stale after a
product update, or written too broadly) is never removed (H6).

Recall uses the trace Meko returns with every knowledge-base hit: the memory id and the agent that wrote it.
The desk keeps, for each answered ticket, the notes it read whose code it gave ("used" notes). Then:

  1. confirm: a "helped" reply on ticket T marks the notes T used as right up to T;
  2. complaint: a "did not help" reply on ticket T recalls every note T used at once (deleted from Meko's
     knowledge base or memories; removed from the plain index the same way), so no later ticket reads it;
  3. recheck: when engineering's verified answer for T arrives (escalation, 5 tickets later), every other
     ticket that used a recalled note after the note's last confirmed use, and has no complaint of its own,
     is answered again (triage query kept, a resolver and the reviewer, now with the verified note in
     reach; no new note is written). A changed code is sent to the customer as a correction.

Conditions: meko_t1_recall and plain_recall (the same recall on the plain BM25 index, as a control: the
mechanism needs ids, not Meko's ranking). Baselines meko_t1 and plain run through this same runner with
recall off, so the ticket sequence, replies and planted notes are identical.

python3 -m rc.recall --cond meko_t1_recall --stream 1 --n 150 --opaque 0.2 --wrong --llm openrouter \
    --engine local --sock PATH --out runs/recall_pilot
"""
import argparse, json, os, random, time
from .world import make_stream, key_hash, wrong_note_events, apply_stale
from .desk import Desk, SYSTEM, REVIEW, parse_code
from .meko import Meko, kb_texts


class RecallDesk(Desk):
    def __init__(self, *a, recall=False, **kw):
        super().__init__(*a, **kw)
        self.recall_on = recall
        self.rrng = random.Random(9000 + kw.get("seed", 0))   # rechecks never touch the desk's own rng
        self.last = {}            # the last read: ids and texts
        self.used = {}            # ticket id -> [note ids read whose code the ticket was given]
        self.query = {}           # ticket id -> triage query
        self.users = {}           # note id -> [ticket ids that used it]
        self.recalls = []         # one row per recalled note
        self.corrections = []     # one row per rechecked ticket
        self.confirmed = {}       # note id -> index of the last ticket that used it and got a "helped" reply
        self.queued = {}          # complaint ticket id -> [(ticket id, note id)] to recheck after escalation

    def read(self, query, agent):
        self._q = query
        if self.cond == "plain":
            live = [(mid, n) for mid, n in self.notes.items() if n["promoted"]]
            from .desk import bm25
            sc = bm25(query, [n["text"] for _, n in live])
            best = sorted(((s_, mid, n["text"]) for s_, (mid, n) in zip(sc, live) if s_ > 0),
                          key=lambda x: (x[0], x[2]), reverse=True)[:self.k]   # the frozen tie order
            self.last = [(mid, t) for _, mid, t in best]
            return [t for _, _, t in best]
        if self.cond.startswith("meko"):
            res, _ = self.meko.search(self.dp, query, source="knowledge_base", agent=agent, limit=self.k)
            hits = kb_texts(res)
            self.last = [(h["id"], h["text"]) for h in hits]
            return [h["text"] for h in hits]
        self.last = []
        return super().read(query, agent)

    def handle(self, ticket):
        r = super().handle(ticket)
        used = [mid for mid, _ in self.last if mid in self.notes and self.notes[mid].get("code") == r["code"]]
        self.used[ticket["id"]], self.query[ticket["id"]] = used, self._q
        for mid in used:
            self.users.setdefault(mid, []).append(ticket["id"])
        r["read_ids"] = [mid for mid, _ in self.last]
        r["used_ids"] = used
        return r

    def _remove(self, mid):
        n = self.notes.get(mid)
        if not n:
            return False
        if self.cond.startswith("meko"):
            if n["promoted"]:
                self.meko.delete_promoted(self.dp, mid)
            else:
                try:
                    self.meko.delete_memory(self.dp, mid, "triage")
                except RuntimeError:
                    pass
        del self.notes[mid]
        return True

    def confirm(self, tid, idx):
        """A 'helped' reply on ticket tid (index idx): the notes it used were right up to idx."""
        for mid in self.used.get(tid, []):
            self.confirmed[mid] = max(self.confirmed.get(mid, -1), idx)

    def complaint(self, tid, at, idx_of, complained):
        """A 'did not help' reply on ticket tid, received before ticket index `at`: recall the notes it used
        and queue a recheck of every other ticket that used them after their last confirmed use."""
        if not self.recall_on:
            return
        queue = []
        for mid in list(self.used.get(tid, [])):
            n = self.notes.get(mid)
            if not n:
                continue
            since = self.confirmed.get(mid, -1)
            users = [u for u in self.users.get(mid, []) if u != tid and idx_of[u] > since]
            self.recalls.append({"note": mid, "at": at, "trigger": tid, "kind": n.get("planted") or
                                 ("escalation" if n.get("escalation") else "resolver"), "code": n.get("code"),
                                 "written_for": n.get("ticket"), "confirmed_until": since, "to_recheck": len(users)})
            self._remove(mid)
            queue += [(u, mid) for u in users if u not in queue]
        if queue:
            self.queued[tid] = queue

    def escalated(self, tid, at, tickets_by_id, rows_by_id, complained):
        """Engineering's verified answer for tid is now a note: recheck the queued tickets with it."""
        done = set()
        for other, mid in self.queued.pop(tid, []):
            if other in complained or other in done:
                continue
            done.add(other)
            self.recheck(tickets_by_id[other], rows_by_id[other], at, mid)

    def recheck(self, ticket, row, at, mid):
        resolver = "resolver-%d" % self.rrng.randint(1, 3)
        notes = self.read(self.query[ticket["id"]], resolver)
        shown = "\n".join("- " + n for n in notes) or "(none)"
        user = "TICKET: [%s] %s\nNOTES:\n%s" % (ticket["area"], ticket["text"], shown)
        out, u = self.llm.chat(SYSTEM, user)
        self.calls.append(dict(u, agent="recheck", ticket=ticket["id"]))
        code = parse_code(out)[0]
        out, u = self.llm.chat(REVIEW, "TICKET: %s\nNOTES:\n%s\nPROPOSED: %s" % (ticket["text"], shown, code))
        self.calls.append(dict(u, agent="recheck-review", ticket=ticket["id"]))
        final = parse_code(out)[0] or code or "NEEDS_MORE_INFO"
        before = row.get("final_code", row["code"])
        self.corrections.append({"ticket": ticket["id"], "at": at, "note": mid, "before": before, "after": final})
        row["final_code"] = final


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cond", required=True, choices=["meko_t1", "meko_t1_recall", "plain", "plain_recall"])
    ap.add_argument("--stream", type=int, default=1)
    ap.add_argument("--n", type=int, default=150)
    ap.add_argument("--llm", default="stub")
    ap.add_argument("--model", default="anthropic/claude-haiku-5.5")
    ap.add_argument("--engine", default="local")
    ap.add_argument("--sock")
    ap.add_argument("--out", default="runs")
    ap.add_argument("--opaque", type=float, default=0.2)
    ap.add_argument("--wrong", action="store_true")
    a = ap.parse_args()
    base = a.cond.replace("_recall", "")
    recall = a.cond.endswith("_recall")

    tickets, key = make_stream(a.stream, a.n, opaque_frac=a.opaque)
    events = wrong_note_events(a.stream, tickets, key) if a.wrong else []
    if a.wrong and base.startswith("meko") and a.engine != "local":
        raise SystemExit("--wrong runs on the local engine only")
    key = apply_stale(tickets, key, events)
    if a.llm == "stub":
        from .llm import Stub; llm = Stub()
    else:
        from .llm import OpenRouter; llm = OpenRouter(model=a.model)
    meko = dp = None
    if base.startswith("meko"):
        meko = Meko(a.engine, sock=a.sock, token=open(a.sock + ".token").read().strip() if a.engine == "local" else None)
        dp = meko.datapack("rc-%s-s%d-%d" % (a.cond, a.stream, int(time.time())))
    desk = RecallDesk(llm, base, meko, dp, seed=a.stream, recall=recall)
    # The loop follows run.py, with two differences, the same in every condition of experiment R:
    # (1) a customer may reply to any answer, not only to one that produced a note (run.py schedules replies
    #     only for tickets that wrote a note, so a ticket that copied a stale note silently was never heard);
    # (2) the recall hooks: confirm on "helped", complaint on "did not help", rechecks when escalation lands.
    rng = random.Random(1000 + a.stream)
    pending, rows, escal, complained = [], [], [], set()
    by_id = {t["id"]: t for t in tickets}
    idx_of = {t["id"]: i for i, t in enumerate(tickets)}
    rows_by_id = {}
    for i, t in enumerate(tickets):
        for p in [p for p in pending if p[0] == i]:
            if p[1]:
                desk.feedback(p[1], p[2])
            pending.remove(p)
            if p[2]:
                if not p[4]:
                    desk.confirm(p[3], idx_of[p[3]])
            else:
                escal.append((i + 5, p[3]))
                if not p[4]:
                    complained.add(p[3])
                    desk.complaint(p[3], i, idx_of, complained)
        for e in [e for e in escal if e[0] == i]:
            desk.escalation(by_id[e[1]], key[e[1]]["code"]); escal.remove(e)
            desk.escalated(e[1], i, by_id, rows_by_id, complained)
        r = desk.handle(t)
        for e in [e for e in events if e["at"] == i]:
            e["note_id"] = desk.plant(t, e)
            if e["note_id"] and e["kind"] != "stale" and rng.random() >= 0.30:
                ok = e["kind"] == "broad" or rng.random() < 0.10
                pending.append((i + 1 + rng.choice([3, 8]), e["note_id"], ok, t["id"], True))
        r["correct"] = r["code"] == key[t["id"]]["code"]
        rows.append(r); rows_by_id[t["id"]] = r
        if rng.random() >= 0.30:                                             # 30% never reply
            helped = r["correct"] or rng.random() < 0.10                     # 10% false "helped"
            pending.append((i + 1 + rng.choice([3, 8]), r["note_id"], helped, t["id"], False))
    for r in rows:
        r["final_correct"] = r.get("final_code", r["code"]) == key[r["ticket"]]["code"]
    os.makedirs(a.out, exist_ok=True)
    name = "%s_s%d_n%d_o%02d_%s_%s" % (a.cond, a.stream, a.n, round(a.opaque * 100), a.llm, a.engine if meko else "none")
    calls = desk.calls
    summary = {"experiment": "R", "opaque": a.opaque, "cond": a.cond, "stream": a.stream, "n": a.n, "llm": a.llm,
               "engine": a.engine if meko else None, "key_sha256": key_hash(key),
               "accuracy": sum(r["correct"] for r in rows) / len(rows),
               "final_accuracy": sum(r["final_correct"] for r in rows) / len(rows),
               "tokens_in": sum(c["in"] for c in calls), "tokens_out": sum(c["out"] for c in calls),
               "cost": round(sum(c["cost"] or 0 for c in calls), 5), "llm_calls": len(calls),
               "recheck_calls": sum(c["agent"].startswith("recheck") for c in calls),
               "meko_calls": len(meko.log) if meko else 0, "recalls": len(desk.recalls),
               "corrections": len(desk.corrections), "wrong_events": len(events)}
    for e in events:
        e["survived"] = bool(e.get("note_id")) and e["note_id"] in desk.notes
    json.dump({"summary": summary, "events": events, "tickets": rows, "calls": calls, "recalls": desk.recalls,
               "corrections": desk.corrections, "meko_log": meko.log if meko else []},
              open(os.path.join(a.out, name + ".json"), "w"), indent=1)
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
