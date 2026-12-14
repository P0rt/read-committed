from rc.desk import Desk, parse_code
from rc.llm import Stub
from rc.world import make_stream


def test_parse_code():
    assert parse_code('x {"code": "PAYOUT_MIN_AMOUNT", "note": "n"}') == ("PAYOUT_MIN_AMOUNT", "n")
    assert parse_code('{"code": "NOT_A_CODE"}')[0] is None
    assert parse_code("garbage")[0] is None


def test_no_memory_desk_runs():
    t, k = make_stream(1, 10)
    d = Desk(Stub(), "none")
    rows = [d.handle(x) for x in t]
    assert len(rows) == 10 and all(r["n_notes_read"] == 0 for r in rows)
    assert len(d.calls) == 30                      # triage + resolver + reviewer per ticket


def test_pass_all_reads_earlier_notes():
    t, _ = make_stream(2, 5)
    d = Desk(Stub(), "pass_all")
    rows = [d.handle(x) for x in t]
    assert rows[0]["n_notes_read"] == 0 and rows[-1]["n_notes_read"] == 4


def test_plain_reads_only_helped_notes_and_bm25():
    from rc.desk import bm25
    sc = bm25("reference LG-9557 refund", ["refund failed, reference LG-9557, code X", "payout late"])
    assert sc[0] > 0 and sc[1] == 0
    t, _ = make_stream(3, 4, opaque_frac=1.0)
    d = Desk(Stub(), "plain")
    r0 = d.handle(t[0])
    assert d.read(t[0]["text"], "resolver-1") == []          # not helped yet -> not readable
    d.feedback(r0["note_id"], True)
    assert d.read(t[0]["text"], "resolver-1")                 # helped once -> readable
    d.feedback(r0["note_id"], False)
    assert r0["note_id"] not in d.notes
