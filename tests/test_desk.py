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
    assert len(d.calls) == 20                      # resolver + reviewer per ticket


def test_pass_all_reads_earlier_notes():
    t, _ = make_stream(2, 5)
    d = Desk(Stub(), "pass_all")
    rows = [d.handle(x) for x in t]
    assert rows[0]["n_notes_read"] == 0 and rows[-1]["n_notes_read"] == 4
