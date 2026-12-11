"""One add, one memory search, one context search on a cloud probe datapack; prints shapes, never the key."""
import json, sys, time
sys.path.insert(0, ".")
from rc.meko import Meko, kb_texts
m = Meko("cloud")
dp = m.datapack("rc-probe-cloud")
t = time.time(); mid = m.add(dp, "Billing area: refunds stuck because the payout batch job failed; fix code BILL-07.", "resolver-1")
print("add id", bool(mid), round(time.time() - t, 1), "s")
for src in ("memory", None):
    t = time.time(); r, ts = m.search(dp, "refund stuck after payout", src, "resolver-2", 4)
    print("search", src, [(k, len(v or [])) for k, v in r.items()], "ts", ts, round(time.time() - t, 1), "s")
    print(json.dumps(kb_texts(r))[:300])
