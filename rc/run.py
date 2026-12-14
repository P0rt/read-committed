"""Run one condition on one stream and write the log.

python3 -m rc.run --cond meko_t1 --stream 1 --n 20 --llm stub --engine local --sock PATH --out runs/
Customer replies arrive after a delay of 3 or 8 tickets; 30% never arrive; 10% of replies to a wrong code
falsely say "helped" (the noise of the plan). The reply is decided from the sealed key, which the desk
never sees. A "did not help" reply reopens the ticket; engineering returns the true code 5 tickets later
(escalation), and the desk keeps it as a verified note.
"""
import argparse, json, os, random, time
from .world import make_stream, key_hash
from .desk import Desk
from .meko import Meko


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cond", required=True)
    ap.add_argument("--stream", type=int, default=1)
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--llm", default="stub")
    ap.add_argument("--model", default="anthropic/claude-haiku-5.5")
    ap.add_argument("--engine", default="local")
    ap.add_argument("--sock")
    ap.add_argument("--out", default="runs")
    ap.add_argument("--opaque", type=float, default=0.0, help="share of families shown only by reference")
    a = ap.parse_args()

    tickets, key = make_stream(a.stream, a.n, opaque_frac=a.opaque)
    if a.llm == "stub":
        from .llm import Stub; llm = Stub()
    else:
        from .llm import OpenRouter; llm = OpenRouter(model=a.model)
    meko = dp = None
    if a.cond.startswith("meko"):
        meko = Meko(a.engine, sock=a.sock, token=open(a.sock + ".token").read().strip() if a.engine == "local" else None)
        dp = meko.datapack("rc-%s-s%d-%d" % (a.cond, a.stream, int(time.time())))
    desk = Desk(llm, a.cond, meko, dp, seed=a.stream)
    rng = random.Random(1000 + a.stream)
    pending, rows, escal = [], [], []
    by_id = {t["id"]: t for t in tickets}
    for i, t in enumerate(tickets):
        for p in [p for p in pending if p[0] == i]:
            desk.feedback(p[1], p[2]); pending.remove(p)
            if not p[2]:
                escal.append((i + 5, p[3]))
        for e in [e for e in escal if e[0] == i]:
            desk.escalation(by_id[e[1]], key[e[1]]["code"]); escal.remove(e)
        r = desk.handle(t)
        r["correct"] = r["code"] == key[t["id"]]["code"]
        rows.append(r)
        if rng.random() >= 0.30 and (r["note_id"] or a.cond == "none"):                       # 30% never reply
            helped = r["correct"] or rng.random() < 0.10                # 10% false "helped"
            pending.append((i + 1 + rng.choice([3, 8]), r["note_id"], helped, t["id"]))
    os.makedirs(a.out, exist_ok=True)
    name = "%s_s%d_n%d_o%02d_%s_%s" % (a.cond, a.stream, a.n, round(a.opaque * 100), a.llm, a.engine or "none")
    calls = desk.calls
    summary = {"opaque": a.opaque, "cond": a.cond, "stream": a.stream, "n": a.n, "llm": a.llm, "engine": a.engine if meko else None,
               "key_sha256": key_hash(key), "accuracy": sum(r["correct"] for r in rows) / len(rows),
               "tokens_in": sum(c["in"] for c in calls), "tokens_out": sum(c["out"] for c in calls),
               "cost": round(sum(c["cost"] or 0 for c in calls), 5), "llm_calls": len(calls),
               "meko_calls": len(meko.log) if meko else 0,
               "promoted": sum(n["promoted"] for n in desk.notes.values()),
               "escalations": sum(1 for n in desk.notes.values() if n.get("escalation"))}
    json.dump({"summary": summary, "tickets": rows, "calls": calls, "meko_log": meko.log if meko else []},
              open(os.path.join(a.out, name + ".json"), "w"), indent=1)
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
