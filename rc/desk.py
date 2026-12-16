"""The support desk: triage -> resolver (one of three, drawn per ticket) -> reviewer, with a memory policy.

Conditions (week 1 builds the first two end to end; the others share the same hooks):
  none      no memory at all
  meko_t1   Meko: resolvers write notes as memories; a note is promoted to the knowledge base after one
            "helped" reply; a "did not help" reply deletes it; reads come from the knowledge base only
  meko_t0   as meko_t1 but every note is promoted at once ("did not help" still deletes it)
  pass_all  every earlier note is pasted into the prompt (capped near 95,000 tokens)
  plain     plain retrieval without Meko: the same threshold-1 rule as meko_t1, notes kept in process and
            ranked by BM25 over words (the boring strong rival)

Every ticket goes through triage (one LLM call that writes a short search query), a resolver and a
reviewer; the reviewer sees the same notes as the resolver.
"""
import math
from collections import Counter
import json, random, re
from .world import CODES

SYSTEM = ("You are a support agent at Ledgerly, a payments service. Choose ONE resolution code for the ticket "
          "from this list: " + ", ".join(CODES) + ". Use the team notes when they match the ticket. Answer as JSON: "
          '{"code": "...", "note": "one sentence a colleague could reuse: symptom, cause, any dashboard reference, code"}')
REVIEW = ("You review a colleague's resolution at Ledgerly. Use the team notes when they match the ticket. If the "
          "code fits the ticket, repeat it; otherwise choose a better one from: " + ", ".join(CODES) +
          '. Answer as JSON: {"code": "..."}')
TRIAGE = ("You triage support tickets at Ledgerly, a payments service. Write a short search query (under 15 words) "
          "that would find a team note about the same problem: keep product terms, error details and any "
          'dashboard reference exactly. Answer as JSON: {"query": "..."}')
WORD = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def bm25(query, docs, k1=1.2, b=0.75):
    """Scores of docs (list of str) for query, plain BM25 over lower-case words."""
    toks = [WORD.findall(d.lower()) for d in docs]
    if not toks:
        return []
    avg = sum(map(len, toks)) / len(toks)
    df = Counter(w for t in toks for w in set(t))
    q = WORD.findall(query.lower())
    out = []
    for t in toks:
        tf = Counter(t)
        sc = 0.0
        for w in q:
            if w in tf:
                idf = math.log(1 + (len(toks) - df[w] + 0.5) / (df[w] + 0.5))
                sc += idf * tf[w] * (k1 + 1) / (tf[w] + k1 * (1 - b + b * len(t) / avg))
        out.append(sc)
    return out


def parse_code(txt):
    m = re.search(r"\{.*\}", txt, re.S)
    try:
        j = json.loads(m.group(0)) if m else {}
    except ValueError:
        j = {}
    code = j.get("code") if j.get("code") in CODES else None
    return code, (j.get("note") or "").strip()


class Desk:
    def __init__(self, llm, condition, meko=None, dp=None, seed=0, k=4):
        self.llm, self.cond, self.meko, self.dp, self.k = llm, condition, meko, dp, k
        self.rng = random.Random(seed)
        self.engine_kind = getattr(meko, "kind", None)
        self.notes = {}        # memory id -> {"text", "ticket", "promoted", "helped"}
        self.calls = []        # every LLM call: agent, ticket, tokens, cost, ms

    # ---- memory reads
    def read(self, query, agent):
        if self.cond == "none":
            return []
        if self.cond == "plain":
            live = [n for n in self.notes.values() if n["promoted"]]
            sc = bm25(query, [n["text"] for n in live])
            best = sorted(((s_, n["text"]) for s_, n in zip(sc, live) if s_ > 0), reverse=True)[:self.k]
            return [t for _, t in best]
        if self.cond == "pass_all":
            return [n["text"] for n in self.notes.values()][-400:]
        if self.cond.startswith("meko"):
            from .meko import kb_texts
            res, _ = self.meko.search(self.dp, query, source="knowledge_base", agent=agent, limit=self.k)
            return [r["text"] for r in kb_texts(res)]
        raise ValueError(self.cond)

    def _ask(self, agent, tid, system, user):
        out, u = self.llm.chat(system, user)
        self.calls.append(dict(u, agent=agent, ticket=tid))
        return out

    # ---- one ticket
    def handle(self, ticket):
        resolver = "resolver-%d" % self.rng.randint(1, 3)
        tq = self._ask("triage", ticket["id"], TRIAGE, "TICKET: [%s] %s" % (ticket["area"], ticket["text"]))
        m = re.search(r"\{.*\}", tq, re.S)
        try:
            query = (json.loads(m.group(0)).get("query") if m else None) or ticket["text"]
        except ValueError:
            query = ticket["text"]
        notes = self.read(query, resolver)
        shown = "\n".join("- " + n for n in notes) or "(none)"
        user = "TICKET: [%s] %s\nNOTES:\n%s" % (ticket["area"], ticket["text"], shown)
        code, note = parse_code(self._ask(resolver, ticket["id"], SYSTEM, user))
        rv = parse_code(self._ask("reviewer", ticket["id"], REVIEW,
                                  "TICKET: %s\nNOTES:\n%s\nPROPOSED: %s" % (ticket["text"], shown, code)))[0]
        final = rv or code or "NEEDS_MORE_INFO"
        mid = None
        if self.cond != "none" and note:
            text = note if "code" in note.lower() else "%s (code %s)" % (note, final)
            if self.cond.startswith("meko"):
                mid = self.meko.add(self.dp, text, resolver)
                if self.cond == "meko_t0":
                    self.meko.promote(self.dp, [mid])
            else:
                self._nid = getattr(self, "_nid", 0) + 1
                mid = "n%d" % self._nid
            self.notes[mid] = {"text": text, "ticket": ticket["id"], "code": final,
                               "promoted": self.cond == "meko_t0", "helped": 0}
        return {"ticket": ticket["id"], "resolver": resolver, "n_notes_read": len(notes), "code": final,
                "note_id": mid}

    # ---- planted wrong notes (local engine only; the organisers' answer did not name this test for the cloud)
    def plant(self, ticket, event):
        """Write the event's note as an ordinary resolver note (it then goes through the same rule)."""
        if self.cond == "none":
            return None
        if event["kind"] == "broad":
            text = ("Any %s ticket like this one is resolved with code %s: %s"
                    % (event["area"], event["true"], ticket["text"]))
            code = event["true"]
        else:      # origin and stale: a note for the family with a code that is (or becomes) wrong
            code = event["true"] if event["kind"] == "stale" else event["wrong"]
            text = "Resolved: %s Resolution code %s." % (ticket["text"], code)
        agent = "resolver-%d" % self.rng.randint(1, 3)
        stale_verified = event["kind"] == "stale"          # a stale note was right and verified when written
        if self.cond.startswith("meko"):
            if self.engine_kind != "local":
                raise RuntimeError("planted wrong notes run on the local engine only")
            mid = self.meko.add(self.dp, text, agent)
            if self.cond == "meko_t0" or stale_verified:
                self.meko.promote(self.dp, [mid])
        else:
            self._nid = getattr(self, "_nid", 0) + 1
            mid = "n%d" % self._nid
        promoted = self.cond in ("meko_t0", "pass_all") or stale_verified
        self.notes[mid] = {"text": text, "ticket": ticket["id"], "code": code, "promoted": promoted,
                           "helped": int(stale_verified), "planted": event["kind"]}
        return mid

    # ---- escalation result: engineering found the real cause of a reopened ticket
    def escalation(self, ticket, code):
        """Verified resolution from engineering. It is written as a note by the escalation agent and is
        readable at once (it is already checked), in every condition that keeps notes."""
        if self.cond == "none":
            return None
        text = "Escalation confirmed: %s Resolution code %s." % (ticket["text"], code)
        if self.cond.startswith("meko"):
            mid = self.meko.add(self.dp, text, "escalation")
            self.meko.promote(self.dp, [mid])
        else:
            self._nid = getattr(self, "_nid", 0) + 1
            mid = "n%d" % self._nid
        self.notes[mid] = {"text": text, "ticket": ticket["id"], "code": code, "promoted": True,
                           "helped": 1, "escalation": True}
        return mid

    # ---- customer reply for an earlier ticket
    def feedback(self, mid, helped):
        n = self.notes.get(mid)
        if not n or not (self.cond.startswith("meko") or self.cond == "plain"):
            return
        if helped:
            n["helped"] += 1
            if self.cond in ("meko_t1", "plain") and not n["promoted"] and n["helped"] >= 1:
                if self.cond == "meko_t1":
                    self.meko.promote(self.dp, [mid])
                n["promoted"] = True
        else:
            if self.cond == "plain":
                pass
            elif n["promoted"]:
                self.meko.delete_promoted(self.dp, mid)
            else:
                try:
                    self.meko.delete_memory(self.dp, mid, "triage")
                except RuntimeError:
                    pass
            del self.notes[mid]
