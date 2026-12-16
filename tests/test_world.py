from rc.world import make_stream, pii_check, key_hash, CODES, FAMILIES


def test_deterministic():
    assert make_stream(1, 50) == make_stream(1, 50)


def test_repeats_and_codes():
    t, k = make_stream(2, 150)
    assert len(t) == 150
    fams = [v["family"] for v in k.values()]
    assert len(set(fams)) < len(fams)               # repeats happen
    assert all(v["code"] in CODES for v in k.values())
    assert len(CODES) == 40


def test_no_pii():
    for s in range(1, 11):
        t, _ = make_stream(s, 150)
        assert pii_check(t) == []


def test_key_hash_stable():
    _, k = make_stream(3, 20)
    assert key_hash(k) == key_hash(dict(reversed(list(k.items()))))


def test_wrong_note_events_fixed_and_stale_changes_key():
    from rc.world import wrong_note_events, apply_stale
    t, k = make_stream(1, 150, opaque_frac=0.2)
    e1, e2 = wrong_note_events(1, t, k), wrong_note_events(1, t, k)
    assert e1 == e2 and len(e1) == 8
    k2 = apply_stale(t, k, e1)
    st = [e for e in e1 if e["kind"] == "stale"][0]
    after = [x["id"] for i, x in enumerate(t) if i >= st["at"] and k[x["id"]]["family"] == st["family"]]
    assert after and all(k2[i]["code"] == st["wrong"] for i in after)
