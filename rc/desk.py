"""The support desk: triage -> resolver (one of three, drawn per ticket) -> reviewer, with a memory policy.

Conditions (week 1 builds the first two end to end; the others share the same hooks):
  none      no memory at all
  meko_t1   Meko: resolvers write notes as memories; a note is promoted to the knowledge base after one
            "helped" reply; a "did not help" reply deletes it; reads come from the knowledge base only
  meko_t0   as meko_t1 but every note is promoted at once ("did not help" still deletes it)
  pass_all  every earlier note is pasted into the prompt (capped near 95,000 tokens)
  plain     plain retrieval without Meko (same embedding model and cut-off), built in week 2
"""
import json, random, re
from .world import CODES

SYSTEM = ("You are a support agent at Ledgerly, a payments service. Choose ONE resolution code for the ticket "
          "from this list: " + ", ".join(CODES) + ". Use the team notes when they match the ticket. Answer as JSON: "
          '{"code": "...", "note": "one sentence a colleague could reuse: symptom, cause, code"}')
REVIEW = ("You review a colleague's resolution at Ledgerly. If the code fits the ticket, repeat it; otherwise "
          "choose a better one from: " + ", ".join(CODES) + '. Answer as JSON: {"code": "..."}')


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
        self.notes = {}        # memory id -> {"text", "ticket", "promoted", "helped"}
        self.calls = []        # every LLM call: agent, ticket, tokens, cost, ms

    # ---- memory reads
    def read(self, ticket, agent):
        if self.cond == "none":
            return []
        if self.cond == "pass_all":
            return [n["text"] for n in self.notes.values()][-400:]
        if self.cond.startswith("meko"):
            from .meko import kb_texts
            res, _ = self.meko.search(self.dp, ticket["text"], source="knowledge_base", agent=agent, limit=self.k)
            return [r["text"] for r in kb_texts(res)]
        raise ValueError(self.cond)

    def _ask(self, agent, tid, system, user):
        out, u = self.llm.chat(system, user)
        self.calls.append(dict(u, agent=agent, ticket=tid))
        return out

    # ---- one ticket
    def handle(self, ticket):
        resolver = "resolver-%d" % self.rng.randint(1, 3)
        notes = self.read(ticket, resolver)
        user = "TICKET: [%s] %s\nNOTES:\n%s" % (ticket["area"], ticket["text"],
                                                "\n".join("- " + n for n in notes) or "(none)")
        code, note = parse_code(self._ask(resolver, ticket["id"], SYSTEM, user))
        rv = parse_code(self._ask("reviewer", ticket["id"], REVIEW,
                                  "TICKET: %s\nPROPOSED: %s" % (ticket["text"], code)))[0]
        final = rv or code or "NEEDS_MORE_INFO"
        mid = None
        if self.cond != "none" and note:
            text = note if "code" in note.lower() else "%s (code %s)" % (note, final)
            if self.cond.startswith("meko"):
                mid = self.meko.add(self.dp, text, resolver)
                if self.cond == "meko_t0":
                    self.meko.promote(self.dp, [mid])
            else:
                mid = "n%d" % len(self.notes)
            self.notes[mid] = {"text": text, "ticket": ticket["id"], "code": final,
                               "promoted": self.cond == "meko_t0", "helped": 0}
        return {"ticket": ticket["id"], "resolver": resolver, "n_notes_read": len(notes), "code": final,
                "note_id": mid}

    # ---- customer reply for an earlier ticket
    def feedback(self, mid, helped):
        n = self.notes.get(mid)
        if not n or not self.cond.startswith("meko"):
            return
        if helped:
            n["helped"] += 1
            if self.cond == "meko_t1" and not n["promoted"] and n["helped"] >= 1:
                self.meko.promote(self.dp, [mid])
                n["promoted"] = True
        else:
            if n["promoted"]:
                self.meko.delete_promoted(self.dp, mid)
            else:
                try:
                    self.meko.delete_memory(self.dp, mid, "triage")
                except RuntimeError:
                    pass
            del self.notes[mid]
