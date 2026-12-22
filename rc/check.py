"""rc check: find dangerous notes in someone else's support history. No model, no network, no Meko needed.

python3 -m rc.check tickets.csv [--json] [--out report.md]
python3 -m rc.check --export RUN.json --csv tickets.csv      # turn one of our run files into that format

Input: a CSV, one row per answered ticket, in the order they were answered. Columns (header required):
  id        ticket id
  area      product area or queue (optional; used to spot notes reused across areas)
  code      the resolution the desk gave
  outcome   helped | not_helped | (empty: no reply yet)
  notes     ids of the notes the answer used, separated by ";" (with Meko: the memory_id of each
            knowledge-base hit the answer relied on)

For every note it reports how often it was used and how its answers ended, and flags:
  refuted   used, at least one "not_helped", never "helped"
  stale     at least one "helped", then at least 2 "not_helped" after the last "helped"
  broad     used in 3 or more areas, with at least one "not_helped" outside its most common area
  mixed     at least 2 "not_helped" and a "helped" after the first of them: right for some tickets, wrong
            for others (a note written too broadly inside one area looks like this). Added on 2026-12-22
            after a first score on worlds 201-210 found almost no broad notes; scored again on 301-310.
and, for each flagged note, the recall list: answered tickets that used it after its last "helped"
and have no reply yet (the customers who may have the wrong fix right now).

The rules are simple on purpose. They need only what any desk can log: which notes an answer used and
how the customer replied. Thresholds are fixed here and were not tuned on the test worlds.
"""
import argparse, csv, json, random, sys
from collections import Counter, defaultdict


def load(path):
    rows = list(csv.DictReader(open(path, newline="")))
    for i, r in enumerate(rows):
        r["_i"] = i
        r["notes"] = [n for n in (r.get("notes") or "").replace(",", ";").split(";") if n.strip()]
        r["outcome"] = (r.get("outcome") or "").strip().lower().replace(" ", "_")
    return rows


def check(rows):
    use = defaultdict(list)
    for r in rows:
        for n in r["notes"]:
            use[n.strip()].append(r)
    out = []
    for n, rs in use.items():
        helped = [r for r in rs if r["outcome"] == "helped"]
        bad = [r for r in rs if r["outcome"] == "not_helped"]
        last_ok = max((r["_i"] for r in helped), default=-1)
        bad_after = [r for r in bad if r["_i"] > last_ok]
        areas = Counter(r.get("area") or "" for r in rs)
        main_area = areas.most_common(1)[0][0] if areas else ""
        flags = []
        if bad and not helped:
            flags.append("refuted")
        if helped and len(bad_after) >= 2:
            flags.append("stale")
        if len([a for a in areas if a]) >= 3 and any((r.get("area") or "") != main_area for r in bad):
            flags.append("broad")
        first_bad = min((r["_i"] for r in bad), default=None)
        if (helped and len(bad) >= 2 and first_bad is not None and last_ok > first_bad
                and "stale" not in flags):
            flags.append("mixed")
        recall = [r["id"] for r in rs if r["_i"] > last_ok and not r["outcome"]] if flags else []
        out.append({"note": n, "code": Counter(r.get("code") for r in rs).most_common(1)[0][0], "uses": len(rs), "helped": len(helped), "not_helped": len(bad),
                    "not_helped_after_last_helped": len(bad_after), "areas": len(areas), "flags": flags,
                    "first_bad_after_last_helped": bad_after[0]["id"] if bad_after else None,
                    "recall_list": recall})
    out.sort(key=lambda x: (-len(x["flags"]), -x["not_helped_after_last_helped"], -x["uses"]))
    return out


def report(res, rows):
    flagged = [x for x in res if x["flags"]]
    lines = ["# rc check", "", "%d tickets, %d notes used, %d flagged." % (len(rows), len(res), len(flagged)), ""]
    if flagged:
        lines += ["| Note | Code | Flags | Uses | Helped | Not helped | After last helped | Recall list |", "|---|---|---|---|---|---|---|---|"]
        for x in flagged:
            rl = ", ".join(x["recall_list"][:8]) + (" ..." if len(x["recall_list"]) > 8 else "")
            lines.append("| %s | %s | %s | %d | %d | %d | %d | %s |" % (x["note"][:8], x["code"], ", ".join(x["flags"]), x["uses"], x["helped"],
                                                             x["not_helped"], x["not_helped_after_last_helped"], rl or "-"))
    return "\n".join(lines) + "\n"


def export(run_path, csv_path, seed=0):
    """One of our run files -> the CSV above. Our runs do not store the customer replies, so outcomes are
    drawn again with the same noise as the runs (30% no reply, 10% false 'helped'); planted notes' ids are
    kept so a checker can be scored against them."""
    d = json.load(open(run_path))
    s = d["summary"]
    from .world import make_stream, apply_stale
    t, k = make_stream(s["stream"], s["n"], opaque_frac=s.get("opaque", 0.0))
    k = apply_stale(t, k, d.get("events") or [])
    area = {x["id"]: x["area"] for x in t}
    rng = random.Random(seed)
    w = csv.writer(open(csv_path, "w", newline=""))
    w.writerow(["id", "area", "code", "outcome", "notes"])
    for r in d["tickets"]:
        if rng.random() < 0.30:
            outcome = ""
        else:
            outcome = "helped" if r["correct"] or rng.random() < 0.10 else "not_helped"
        w.writerow([r["ticket"], area[r["ticket"]], r["code"], outcome, ";".join(r.get("used_ids") or [])])
    return {e["note_id"]: e["kind"] for e in d.get("events") or [] if e.get("note_id")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv", nargs="?")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--export")
    a = ap.parse_args()
    if a.export:
        planted = export(a.export, a.csv)
        print(json.dumps({"written": a.csv, "planted": planted}))
        return
    rows = load(a.csv)
    res = check(rows)
    text = json.dumps(res, indent=1) if a.json else report(res, rows)
    if a.out:
        open(a.out, "w").write(text)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
