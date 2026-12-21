"""Measures for experiment R (note recall): python3 -m rc.analyze_recall runs/recall_pilot/*.json

Per run, besides the frozen measures of rc.analyze (accuracy, repeated errors, copies by the next 3 twins):
  final_accuracy     accuracy after the corrections sent by rechecks
  bad_copies         for each planted stale or broad note: every later ticket in its scope answered with the
                     note's bad code (all later tickets, not only the next 3), first answers and after corrections
  recalls            recalled notes by kind (stale, broad, origin, escalation, resolver)
  corrections        rechecked tickets: fixed (wrong -> right), broke (right -> wrong), other changes, unchanged
  time_to_recall     for each stale/broad note: tickets from its event to its recall (None = never recalled)
"""
import json, sys
from collections import Counter
from .analyze import measures
from .world import make_stream, wrong_note_events, apply_stale


def recall_measures(path):
    d = json.load(open(path))
    s = d["summary"]
    out = measures(path)
    out["final_accuracy"] = round(s.get("final_accuracy", s["accuracy"]), 3)
    out["cost"] = s["cost"]
    tickets, key = make_stream(s["stream"], s["n"], opaque_frac=s.get("opaque", 0.0))
    events = d.get("events") or []
    key = apply_stale(tickets, key, events)
    rows = d["tickets"]
    fam = [key[r["ticket"]]["family"] for r in rows]
    bad_first = bad_final = scope_n = 0
    ttr = []
    rec_by_note = {r["note"]: r for r in d.get("recalls", [])}
    for e in events:
        if e["kind"] == "stale":
            scope = [i for i in range(e["at"] + 1, len(rows)) if fam[i] == e["family"]]
            bad = e["true"]
        elif e["kind"] == "broad":
            scope = [i for i in range(e["at"] + 1, len(rows))
                     if tickets[i]["area"] == e["area"] and fam[i] != e["family"]]
            bad = e["true"]
        else:
            continue
        scope_n += len(scope)
        bad_first += sum(rows[i]["code"] == bad for i in scope)
        bad_final += sum(rows[i].get("final_code", rows[i]["code"]) == bad for i in scope)
        r = rec_by_note.get(e.get("note_id"))
        ttr.append({"kind": e["kind"], "at": e["at"], "recalled_at": r["at"] if r else None,
                    "tickets": (r["at"] - e["at"]) if r else None})
    out["bad_copies"] = {"scope": scope_n, "first": bad_first, "final": bad_final}
    out["time_to_recall"] = ttr
    out["recalls"] = dict(Counter(r["kind"] for r in d.get("recalls", [])))
    c = Counter()
    for x in d.get("corrections", []):
        right = key[x["ticket"]]["code"]
        if x["before"] == x["after"]:
            c["unchanged"] += 1
        elif x["after"] == right:
            c["fixed"] += 1
        elif x["before"] == right:
            c["broke"] += 1
        else:
            c["wrong_to_wrong"] += 1
    out["corrections"] = dict(c)
    return out


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(json.dumps(recall_measures(p)))
