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
