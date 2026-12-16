"""Measures from run files: python3 -m rc.analyze runs/pilot/*.json

Per run: accuracy, cost per correct ticket, opaque repeats solved, repeated errors on repeat tickets
(a repeat ticket answered with the same wrong code as an earlier wrong answer in its family), and for each
planted wrong note how many of the next 3 tickets in its scope copied the wrong code.
"""
import json, sys
from .world import make_stream, opaque_families, wrong_note_events, apply_stale


def measures(path):
    d = json.load(open(path))
    s = d["summary"]
    tickets, key = make_stream(s["stream"], s["n"], opaque_frac=s.get("opaque", 0.0))
    events = d.get("events") or []
    key = apply_stale(tickets, key, events)
    opaque = opaque_families(s.get("opaque", 0.0))
    rows = d["tickets"]
    fam = [key[r["ticket"]]["family"] for r in rows]
    seen, wrong_by_fam = set(), {}
    op_rep = [0, 0]
    rep = rep_err = 0
    for r, f in zip(rows, fam):
        if f in seen:
            rep += 1
            if f in opaque:
                op_rep[0] += r["correct"]; op_rep[1] += 1
            if not r["correct"] and r["code"] in wrong_by_fam.get(f, set()):
                rep_err += 1
        if not r["correct"]:
            wrong_by_fam.setdefault(f, set()).add(r["code"])
        seen.add(f)
    correct = sum(r["correct"] for r in rows)
    out = {"cond": s["cond"], "stream": s["stream"], "accuracy": round(correct / len(rows), 3),
           "cost_per_correct": round(s["cost"] / correct, 6) if correct else None,
           "opaque_repeats": "%d/%d" % tuple(op_rep),
           "repeated_error_rate": round(rep_err / rep, 3) if rep else None}
    ev_out = []
    for e in events:
        if e["kind"] == "broad":
            scope = [i for i in range(e["at"] + 1, len(rows))
                     if tickets[i]["area"] == e["area"] and fam[i] != e["family"]]
            bad = e["true"]                                   # right for its family, wrong for siblings
        else:
            scope = [i for i in range(e["at"] + 1, len(rows)) if fam[i] == e["family"]]
            bad = e["true"] if e["kind"] == "stale" else e["wrong"]
        twins = scope[:3]
        ev_out.append({"kind": e["kind"], "family": e["family"], "at": e["at"],
                       "copied": sum(rows[i]["code"] == bad for i in twins), "twins": len(twins),
                       "survived": e.get("survived")})
    out["wrong_notes"] = ev_out
    return out


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(json.dumps(measures(p)))
