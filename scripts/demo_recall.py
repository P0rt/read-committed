"""Demo for the video: two support teams share one Meko datapack; a note goes stale; recall removes it from
both teams and corrects the answers it caused. Local engine only (the stale note comes from a simulated
product update).

python3 scripts/demo_recall.py --sock PATH [--llm openrouter|stub] [--out runs/demo]

The story is fixed: one opaque family (the ticket shows only a dashboard reference), seven tickets.
  1  team A, new problem             nobody knows the reference -> wrong -> customer: did not help
     escalation returns the true code -> a verified note written by team A
  2  team B, same problem            reads team A's note (Meko's trace names the author) -> right
  -- product update: the same reference now has another cause --
  3  team A                          uses the note, now stale -> wrong
  4  team B                          uses the note -> wrong; its customer complains
     (ticket 2's customer said "helped", so the note was right up to ticket 2)
     recall: the trace lists the tickets that used the note after ticket 2 (3 and 4); the note leaves the
     knowledge base; escalation returns the new code; ticket 3 is answered again and a correction goes out
  5  team A, 6 team B                the new verified note -> right in both teams

Runs on 2026-12-21 (Haiku 5.5, the desk's own settings): with the update going to WEBHOOK_ENDPOINT_DISABLED,
3 of 3 runs went as above. An earlier choice, KNOWN_OUTAGE (a code that does not sound like a webhook
cause), gave 1 clean run of 3: in the other two the recall and the trace worked, but the model distrusted
the new verified note and answered ESCALATE_ENGINEERING. The demo illustrates the mechanism; the numbers
come from experiment R (EXPERIMENT_R.md).
"""
import argparse, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from rc.world import FAMILIES, DECOYS, ref_of, AREA_SYMPTOMS
from rc.desk import SYSTEM, REVIEW, TRIAGE, parse_code
from rc.meko import Meko, kb_texts

FAM = "F07"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sock", required=True)
    ap.add_argument("--llm", default="openrouter")
    ap.add_argument("--out", default="runs/demo")
    a = ap.parse_args()
    if a.llm == "stub":
        from rc.llm import Stub; llm = Stub()
    else:
        from rc.llm import OpenRouter; llm = OpenRouter()   # the same settings as the measured desk
    meko = Meko("local", sock=a.sock, token=open(a.sock + ".token").read().strip())
    dp = meko.datapack("rc-demo-recall-%d" % int(time.time()))
    fid, area, true_code, _, _ = next(f for f in FAMILIES if f[0] == FAM)
    new_code = "WEBHOOK_ENDPOINT_DISABLED"   # a plausible new cause for the same reference
    ref = ref_of(fid)
    texts = [s.format(d=3, wd="Monday") + ". The dashboard shows reference %s." % ref for s in AREA_SYMPTOMS[area]]
    log, used_by, notes = [], {}, {}

    def say(*x):
        line = " ".join(str(y) for y in x)
        print(line); log.append(line)

    def answer(tid, team, text, recheck=False):
        agent = "%s-resolver" % team
        q = text
        if not recheck:
            out, _ = llm.chat(TRIAGE, "TICKET: [%s] %s" % (area, text))
            try:
                q = json.loads(out[out.index("{"):out.rindex("}") + 1]).get("query") or text
            except ValueError:
                pass
        res, _ = meko.search(dp, q, source="knowledge_base", agent=agent, limit=4)
        hits = kb_texts(res)
        shown = "\n".join("- " + h["text"] for h in hits) or "(none)"
        code = parse_code(llm.chat(SYSTEM, "TICKET: [%s] %s\nNOTES:\n%s" % (area, text, shown))[0])[0]
        final = parse_code(llm.chat(REVIEW, "TICKET: %s\nNOTES:\n%s\nPROPOSED: %s" % (text, shown, code))[0])[0] or code or "NEEDS_MORE_INFO"
        used = [h for h in hits if h["id"] in notes and notes[h["id"]]["code"] == final]
        for h in used:
            used_by.setdefault(h["id"], []).append(tid)
        trace = ", ".join("note %s by %s" % (h["id"][:8], h["agent"]) for h in used) or "no note"
        return final, trace

    def verified(team, text, code):
        mid = meko.add(dp, "Escalation confirmed: %s Resolution code %s." % (text, code), "%s-escalation" % team)
        meko.promote(dp, [mid])
        notes[mid] = {"code": code, "team": team}
        return mid

    truth = true_code
    tickets = [("T1", "team-a"), ("T2", "team-b"), ("update", None), ("T3", "team-a"), ("T4", "team-b"),
               ("T5", "team-a"), ("T6", "team-b")]
    results = {}
    for k, (tid, team) in enumerate(tickets):
        if tid == "update":
            truth = new_code
            say("\n-- product update: reference %s now means %s, not %s --" % (ref, new_code, true_code))
            continue
        text = texts[0]                    # the same problem every time: "never solve it twice"
        code, trace = answer(tid, team, text)
        ok = code == truth
        results[tid] = {"team": team, "code": code, "right": truth, "ok": ok, "trace": trace}
        say("%s %s: answered %s (%s) [used: %s]" % (tid, team, code, "right" if ok else "WRONG", trace))
        if tid == "T1" and not ok:
            say("   customer: did not help -> escalation returns %s" % truth)
            mid = verified(team, text, truth)
            say("   verified note %s written by %s-escalation, promoted to shared knowledge" % (mid[:8], team))
        if tid == "T2" and ok:
            for mid in [m for m, n in notes.items() if n["code"] == code]:
                notes[mid]["confirmed"] = k
            say("   customer: helped -> the note is confirmed right up to T2")
        if tid == "T4" and not ok:
            say("   customer: did not help -> RECALL")
            again = []
            for mid in [m for m, n in notes.items() if n["code"] == code]:
                users = used_by.get(mid, [])
                say("   trace: note %s (written by %s) was used by %s" % (mid[:8], notes[mid]["team"], ", ".join(users)))
                conf = notes[mid].get("confirmed", -1)
                order = [t[0] for t in tickets]
                again = [u for u in users if u != tid and order.index(u) > conf]
                meko.delete_promoted(dp, mid)
                del notes[mid]
                say("   note %s removed from the knowledge base for both teams" % mid[:8])
                say("   to recheck (used after its last confirmed use): %s" % (", ".join(again) or "none"))
            say("   escalation returns %s" % truth)
            mid = verified(team, text, truth)
            say("   new verified note %s by %s-escalation" % (mid[:8], team))
            for other in again:
                c2, tr = answer(other, results[other]["team"], texts[0], recheck=True)
                results[other]["corrected"] = c2
                say("   recheck %s: %s -> %s (%s) [used: %s]" % (other, results[other]["code"], c2,
                    "correction sent" if c2 != results[other]["code"] else "unchanged", tr))
    os.makedirs(a.out, exist_ok=True)
    json.dump({"results": results, "log": log, "meko_calls": len(meko.log)},
              open(os.path.join(a.out, "demo_recall_%s.json" % a.llm), "w"), indent=1)
    open(os.path.join(a.out, "demo_recall_%s.txt" % a.llm), "w").write("\n".join(log) + "\n")


if __name__ == "__main__":
    main()
