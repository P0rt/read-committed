"""Pooled results of experiment R over the grid: python3 -m rc.pool_recall runs/r_grid/rep_*/*.json"""
import json, sys
from collections import defaultdict
from .analyze_recall import recall_measures
from .world import make_stream, apply_stale


def rep_counts(path):
    d = json.load(open(path)); s = d["summary"]
    t, k = make_stream(s["stream"], s["n"], opaque_frac=s["opaque"]); k = apply_stale(t, k, d["events"])
    seen, wrong, rep, err = set(), {}, 0, 0
    for r in d["tickets"]:
        f = k[r["ticket"]]["family"]
        if f in seen:
            rep += 1
            err += (not r["correct"]) and r["code"] in wrong.get(f, set())
        if not r["correct"]:
            wrong.setdefault(f, set()).add(r["code"])
        seen.add(f)
    return rep, err


P = defaultdict(lambda: defaultdict(float))
per = defaultdict(dict)
for p in sys.argv[1:]:
    d = json.load(open(p)); s = d["summary"]; m = recall_measures(p)
    c = P[s["cond"]]
    c["runs"] += 1; c["n"] += s["n"]; c["correct"] += round(s["accuracy"] * s["n"])
    c["final_correct"] += round(s["final_accuracy"] * s["n"]); c["cost"] += s["cost"]
    c["scope"] += m["bad_copies"]["scope"]; c["bad"] += m["bad_copies"]["first"]
    r, e = rep_counts(p); c["rep"] += r; c["rep_err"] += e
    for k_, v in m["recalls"].items():
        c["recall_" + k_] += v
    for k_, v in m["corrections"].items():
        c["corr_" + k_] += v
    c["stale_recalled"] += sum(1 for x in m["time_to_recall"] if x["kind"] == "stale" and x["tickets"] is not None)
    c["broad_recalled"] += sum(1 for x in m["time_to_recall"] if x["kind"] == "broad" and x["tickets"] is not None)
    c["stale_total"] += sum(1 for x in m["time_to_recall"] if x["kind"] == "stale")
    c["broad_total"] += sum(1 for x in m["time_to_recall"] if x["kind"] == "broad")
    per[(p.split("/")[-2], s["stream"])][s["cond"]] = (s["accuracy"], m["bad_copies"]["first"])
out = {}
for cond, c in sorted(P.items()):
    out[cond] = dict(c, accuracy=round(c["correct"] / c["n"], 4), final_accuracy=round(c["final_correct"] / c["n"], 4),
                     bad_rate=round(c["bad"] / c["scope"], 4), rep_err_rate=round(c["rep_err"] / c["rep"], 4),
                     cost_per_correct=round(c["cost"] / c["correct"], 6))
print(json.dumps(out, indent=1))
for key in sorted(per):
    print(key, {k: v for k, v in sorted(per[key].items())})
