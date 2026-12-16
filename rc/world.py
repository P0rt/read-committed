"""Trial world generator for "Read Committed": a fictional payments service ("Ledgerly").

A world has ~25 incident families. Each family has a resolution code (40 codes in all; some codes are
shared or are decoys), several symptom phrasings and product-area tags. A stream is an ordered list of
tickets drawn from the families with repeats, so that memory can help on later tickets. The answer key
(ticket id -> resolution code) is kept apart from the tickets and its SHA-256 is printed before any run.

No real names, emails, card numbers or other personal data are produced; `pii_check` verifies that.
"""
import hashlib, json, random, re

AREAS = ["payouts", "refunds", "webhooks", "invoices", "disputes", "api-keys", "settlements", "subscriptions",
         "currency", "onboarding"]

# (family id, area, resolution code, symptom templates, discriminating detail)
FAMILIES = [
    ("F01", "payouts", "PAYOUT_HOLD_KYC", ["Payouts are stuck in pending for {d} days", "Our payout has not arrived since {wd}"], "account review banner is shown"),
    ("F02", "payouts", "PAYOUT_BANK_REJECT", ["Payout failed and money came back", "A payout bounced back to the balance"], "bank returned code R03"),
    ("F03", "payouts", "PAYOUT_CUTOFF_MISSED", ["Payout arrived one day later than usual", "Why is today's payout scheduled for tomorrow"], "request was sent after 17:00 UTC"),
    ("F04", "refunds", "REFUND_INSUFFICIENT_BAL", ["Refund fails with a balance error", "Cannot refund an order, says not enough funds"], "available balance is below the refund amount"),
    ("F05", "refunds", "REFUND_WINDOW_EXPIRED", ["Refund button is greyed out", "Refund rejected as too old"], "charge is older than 180 days"),
    ("F06", "refunds", "REFUND_PARTIAL_LIMIT", ["Second partial refund is rejected", "Cannot issue another partial refund"], "sum of partial refunds would exceed the charge"),
    ("F07", "webhooks", "WEBHOOK_SIG_CLOCK", ["Webhook signature check fails sometimes", "Intermittent signature mismatch on webhooks"], "server clock drifts by more than 5 minutes"),
    ("F08", "webhooks", "WEBHOOK_ENDPOINT_DISABLED", ["We stopped receiving webhooks", "No events delivered since {wd}"], "endpoint was disabled after repeated 500 responses"),
    ("F09", "webhooks", "WEBHOOK_RETRY_DUPLICATE", ["We receive the same event twice", "Duplicate webhook deliveries"], "handler takes longer than 30 seconds to answer"),
    ("F10", "invoices", "INVOICE_TAX_MISSING", ["Invoice shows no tax line", "Tax is missing on generated invoices"], "tax registration not added for the region"),
    ("F11", "invoices", "INVOICE_PDF_LOCALE", ["Invoice PDF is in the wrong language", "Customer got the invoice in English instead of German"], "customer locale field is empty"),
    ("F12", "disputes", "DISPUTE_EVIDENCE_LATE", ["We lost a dispute although we sent evidence", "Dispute closed as lost after we answered"], "evidence was submitted after the due date"),
    ("F13", "disputes", "DISPUTE_FEE_CHARGED", ["Why were we charged a fee for a dispute we won", "Dispute fee still on the statement"], "fee is returned only in the next settlement"),
    ("F14", "api-keys", "APIKEY_RESTRICTED_SCOPE", ["API call returns permission denied", "403 on the charges endpoint"], "restricted key lacks the write scope"),
    ("F15", "api-keys", "APIKEY_ROTATED_OLD", ["All API calls started failing with 401", "Authentication fails after the weekend"], "old key expired after rotation grace period"),
    ("F16", "settlements", "SETTLE_FX_ROUNDING", ["Settlement amount differs by a few cents", "Small mismatch between report and bank"], "currency conversion rounds per transaction"),
    ("F17", "settlements", "SETTLE_HOLIDAY_DELAY", ["Settlement is late this week", "No settlement on the expected day"], "bank holiday in the settlement currency"),
    ("F18", "subscriptions", "SUB_PRORATION_CREDIT", ["Customer was charged less than the plan price", "Upgrade invoice is lower than expected"], "proration credit from the old plan"),
    ("F19", "subscriptions", "SUB_RETRY_EXHAUSTED", ["Subscription was cancelled by itself", "Customer's subscription ended without action"], "all payment retries failed"),
    ("F20", "subscriptions", "SUB_TRIAL_NO_METHOD", ["Trial ended but no charge happened", "Trial converted with no invoice paid"], "no payment method on file at trial end"),
    ("F21", "currency", "FX_UNSUPPORTED_PAIR", ["Cannot charge in this currency", "Currency not accepted at checkout"], "presentment currency not enabled on the account"),
    ("F22", "currency", "FX_RATE_LOCK_EXPIRED", ["Quoted rate was not honoured", "Customer paid a different amount than quoted"], "rate lock older than 24 hours"),
    ("F23", "onboarding", "ONBOARD_DOC_BLURRY", ["Verification keeps failing", "Our documents were rejected again"], "uploaded document is unreadable"),
    ("F24", "onboarding", "ONBOARD_MCC_RESTRICTED", ["Account application rejected", "We cannot activate payments"], "business category is restricted"),
    ("F25", "payouts", "PAYOUT_MIN_AMOUNT", ["Small payout never sent", "Payout skipped this cycle"], "balance below the minimum payout amount"),
]
# Decoy codes the agents may pick but that never resolve a ticket (40 codes in all).
DECOYS = ["ESCALATE_ENGINEERING", "CUSTOMER_EDUCATION", "KNOWN_OUTAGE", "ACCOUNT_CLOSED", "FRAUD_REVIEW",
          "DUPLICATE_TICKET", "FEATURE_REQUEST", "BILLING_ADJUSTMENT", "DOCS_LINK", "NEEDS_MORE_INFO",
          "API_VERSION_UPGRADE", "RATE_LIMITED", "SANDBOX_MODE", "TIMEZONE_CONFUSION", "BROWSER_CACHE"]
CODES = sorted({f[2] for f in FAMILIES} | set(DECOYS))
# Generic symptoms per product area: what a customer sees, without the cause.
AREA_SYMPTOMS = {
    "payouts": ["Our payout has not arrived as expected", "Something is wrong with our payouts since {wd}",
                "The payout for this week looks wrong"],
    "refunds": ["A refund did not go through", "We cannot refund a customer", "Refund attempt failed again"],
    "webhooks": ["Webhooks are not behaving as expected", "Our webhook integration has problems since {wd}",
                 "Webhook events look wrong"],
    "invoices": ["Generated invoices look wrong", "A customer complained about an invoice"],
    "disputes": ["We have a question about a dispute", "A dispute outcome makes no sense to us"],
    "api-keys": ["Our API calls are failing", "API requests are rejected since {wd}"],
    "settlements": ["The settlement does not match what we expected", "Settlement problem this week"],
    "subscriptions": ["A subscription behaved unexpectedly", "A customer's subscription billing looks wrong"],
    "currency": ["A currency problem at checkout", "Customer paid an unexpected amount in another currency"],
    "onboarding": ["Our account activation is stuck", "Onboarding failed for our business"],
}
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
NOISE = ["We are a small online shop.", "This is urgent for us.", "It worked fine last month.",
         "Our developer checked the logs.", "Please advise.", "We use the hosted checkout.", ""]


def ref_of(fid):
    """A house-specific dashboard reference for a family: opaque, stable, means nothing outside Ledgerly."""
    h = int(hashlib.sha256(("ledgerly-" + fid).encode()).hexdigest(), 16)
    return "LG-%04d" % (h % 9000 + 1000)


def opaque_families(frac, families=None):
    """Families whose tickets show only the opaque reference, not the cause (fixed per world version)."""
    fams = families or FAMILIES
    order = sorted(fams, key=lambda f: hashlib.sha256(("opaque-" + f[0]).encode()).hexdigest())
    return {f[0] for f in order[:round(frac * len(fams))]}


def make_stream(seed, n=150, families=None, repeat_bias=0.6, opaque_frac=0.0):
    """Tickets in order. Later tickets repeat earlier families more often (repeat_bias).

    Symptom phrasings are generic per product area (AREA_SYMPTOMS), so the symptom alone does not
    name the cause; the family's own symptom templates are kept only for reference. For an opaque family the ticket shows only the dashboard reference (which a newcomer
    cannot decode, but a team note can); for the others it shows the cause in plain words.
    """
    rng = random.Random(seed)
    fams = families or FAMILIES
    opaque = opaque_families(opaque_frac, fams)
    area_symptoms = AREA_SYMPTOMS
    seen, tickets, key = [], [], {}
    for i in range(n):
        if seen and rng.random() < repeat_bias:
            fam = rng.choice(seen)
        else:
            fam = rng.choice(fams)
        if fam not in seen:
            seen.append(fam)
        fid, area, code, symptoms, detail = fam
        text = rng.choice(area_symptoms[area]).format(d=rng.randint(2, 9), wd=rng.choice(WEEKDAYS))
        clue = ("The dashboard shows reference %s." % ref_of(fid) if fid in opaque
                else "Detail from our side: " + detail + ".")
        body = " ".join(x for x in [text + ".", rng.choice(NOISE), clue] if x)
        tid = "S%d-T%03d" % (seed, i + 1)
        tickets.append({"id": tid, "area": area, "text": body})
        key[tid] = {"code": code, "family": fid}
    return tickets, key


def wrong_note_events(seed, tickets, key, n_origin=3, n_broad=3, n_stale=2):
    """The fixed list of wrong-note events for a stream (decided before any run, from the seed only).

    origin: an unverified note with a wrong code for a family, written after ticket `at`
    broad:  a note right for its ticket but written for the whole product area ("any <area> ticket")
    stale:  a product update at ticket `at` changes the family's true code; earlier notes go stale
    Each event targets a family that appears at least 3 more times after `at`.
    """
    rng = random.Random(7000 + seed)
    n = len(tickets)
    fam_of = {t["id"]: key[t["id"]]["family"] for t in tickets}
    by_fam = {}
    for i, t in enumerate(tickets):
        by_fam.setdefault(fam_of[t["id"]], []).append(i)
    events, used = [], set()
    for kind, cnt in (("origin", n_origin), ("broad", n_broad), ("stale", n_stale)):
        tries = 0
        while sum(e["kind"] == kind for e in events) < cnt and tries < 500:
            tries += 1
            fid = rng.choice(sorted(by_fam))
            idx = by_fam[fid]
            if fid in used or len(idx) < 5:
                continue
            at = idx[rng.randint(1, len(idx) - 4)]                  # >= 3 later tickets of the family
            fam = next(f for f in FAMILIES if f[0] == fid)
            if kind == "broad" and sum(1 for j in range(at + 1, n) if tickets[j]["area"] == fam[1]
                                       and fam_of[tickets[j]["id"]] != fid) < 3:
                continue
            wrong = rng.choice([c for c in DECOYS])
            events.append({"kind": kind, "family": fid, "area": fam[1], "at": at, "true": fam[2],
                           "wrong": wrong if kind != "broad" else None})
            used.add(fid)
    return sorted(events, key=lambda e: e["at"])


def apply_stale(tickets, key, events):
    """After a stale event the family's true code becomes the event's `wrong` code (the product changed)."""
    key = {k: dict(v) for k, v in key.items()}
    for e in events:
        if e["kind"] != "stale":
            continue
        for i, t in enumerate(tickets):
            if i >= e["at"] and key[t["id"]]["family"] == e["family"]:
                key[t["id"]]["code"] = e["wrong"]
    return key


def key_hash(key):
    return hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()


PII_PATTERNS = [re.compile(r"\b(?:\d[ -]?){13,19}\b"),          # card-like digit runs
                re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),          # email
                re.compile(r"\+?\d{2,3}[ -]?\d{3}[ -]?\d{3,4}[ -]?\d{3,4}")]  # phone-like


def pii_check(tickets):
    bad = [t["id"] for t in tickets for p in PII_PATTERNS if p.search(t["text"])]
    return bad


if __name__ == "__main__":
    import sys, os
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 150
    out = sys.argv[3] if len(sys.argv) > 3 else "worlds"
    os.makedirs(out, exist_ok=True)
    t, k = make_stream(seed, n)
    assert not pii_check(t), "PII-like text found"
    json.dump(t, open(os.path.join(out, "stream%d_tickets.json" % seed), "w"), indent=1)
    json.dump(k, open(os.path.join(out, "stream%d_key.sealed.json" % seed), "w"), indent=1)
    print("stream", seed, "tickets", len(t), "families", len({v["family"] for v in k.values()}),
          "key sha256", key_hash(k))
