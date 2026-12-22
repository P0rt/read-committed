"""Score rc.check on our own runs with recall off: python3 -m rc.check_eval runs/r_grid/rep_*/meko_t1_s*.json ...

For each run: export to CSV (replies drawn again), run the checker, and count
  planted notes flagged, by kind (stale, broad, origin);
  flagged notes that were bad in fact: more than half of the answers that used them were wrong.
"""
import json, os, sys, tempfile
from collections import Counter
from .check import export, load, check

tot = Counter()
for p in sys.argv[1:]:
    d = json.load(open(p))
    used_ok = Counter(); used_all = Counter()
    for r in d["tickets"]:
        for n in r.get("used_ids") or []:
            used_all[n] += 1; used_ok[n] += r["correct"]
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, "t.csv")
        planted = export(p, f)
        res = check(load(f))
    for x in res:
        kind = planted.get(x["note"])
        if kind:
            tot["planted_used_" + kind] += 1
            tot["planted_flagged_" + kind] += bool(x["flags"])
        if x["flags"]:
            tot["flagged"] += 1
            tot["flagged_bad_in_fact"] += used_ok[x["note"]] * 2 < used_all[x["note"]]
        else:
            tot["unflagged"] += 1
            tot["unflagged_bad_in_fact"] += used_ok[x["note"]] * 2 < used_all[x["note"]]
        for fl in x["flags"]:
            tot["flag_" + fl] += 1
print(json.dumps(dict(sorted(tot.items())), indent=1))
