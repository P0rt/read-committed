import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(cond, out):
    subprocess.run([sys.executable, "-m", "rc.recall", "--cond", cond, "--stream", "1", "--n", "150",
                    "--opaque", "0.2", "--wrong", "--llm", "stub", "--out", out], cwd=ROOT, check=True,
                   capture_output=True)
    f = [x for x in os.listdir(out) if x.startswith(cond + "_s")][0]
    return json.load(open(os.path.join(out, f)))


def test_recall_off_has_no_recalls_and_on_recalls_used_notes():
    with tempfile.TemporaryDirectory() as d:
        off, on = run("plain", d), run("plain_recall", d)
        assert off["summary"]["recalls"] == 0 and off["summary"]["recheck_calls"] == 0
        assert on["summary"]["recalls"] > 0
        used = {m for r in on["tickets"] for m in r["used_ids"]}
        assert all(r["note"] in used for r in on["recalls"])
        # a recheck only follows a recall, and never touches the complaint ticket itself
        assert all(c["ticket"] != r["trigger"] for c in on["corrections"] for r in on["recalls"] if r["note"] == c["note"])


def test_same_first_answers_until_first_recall():
    with tempfile.TemporaryDirectory() as d:
        off, on = run("plain", d), run("plain_recall", d)
        first = min(r["at"] for r in on["recalls"])
        assert [r["code"] for r in off["tickets"][:first]] == [r["code"] for r in on["tickets"][:first]]


def test_warn_variant_runs_with_stub():
    with tempfile.TemporaryDirectory() as d:
        subprocess.run([sys.executable, "-m", "rc.recall2", "--cond", "plain_warn", "--stream", "1", "--n", "150",
                        "--opaque", "0.2", "--wrong", "--llm", "stub", "--out", d], cwd=ROOT, check=True,
                       capture_output=True)
        f = [x for x in os.listdir(d) if x.startswith("plain_warn_s")][0]
        s = json.load(open(os.path.join(d, f)))["summary"]
        assert s["cond"] == "plain_warn" and s["experiment"] == "R2" and s["recalls"] > 0


def test_check_flags_stale_and_refuted():
    import csv
    from rc.check import load, check
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, "t.csv")
        w = csv.writer(open(f, "w", newline=""))
        w.writerow(["id", "area", "code", "outcome", "notes"])
        w.writerows([["1", "a", "X", "helped", "n1"], ["2", "a", "X", "helped", "n1"], ["3", "a", "X", "not_helped", "n1"],
                     ["4", "a", "X", "not_helped", "n1"], ["5", "a", "X", "", "n1"], ["6", "b", "Y", "not_helped", "n2"]])
        del w
        res = {x["note"]: x for x in check(load(f))}
        assert res["n1"]["flags"] == ["stale"] and res["n1"]["recall_list"] == ["5"]
        assert res["n2"]["flags"] == ["refuted"]
