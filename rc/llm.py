"""LLM backends. OpenRouter (real runs) and Stub (plumbing tests without any spend).

OpenRouter: OPENROUTER_API_KEY from the environment, never printed. The model and provider are pinned per
run; usage (prompt and completion tokens, cost) is taken from the response.
Stub: a deterministic keyword matcher. It is NOT a model and its accuracy means nothing; it exists so that
the desk, the memory paths and the scoring can be tested end to end for free.
"""
import json, os, re, time, urllib.request, urllib.error

OR_URL = "https://openrouter.ai/api/v1/chat/completions"


class OpenRouter:
    def __init__(self, model="anthropic/claude-haiku-5.5", provider=None, temperature=0.0, max_tokens=400):
        # The key may come from the environment or be added by the session's network proxy
        # (then no Authorization header is sent from here).
        self.key = os.environ.get("OPENROUTER_API_KEY")
        self.model, self.provider, self.temperature, self.max_tokens = model, provider, temperature, max_tokens

    def chat(self, system, user):
        body = {"model": self.model, "temperature": self.temperature, "max_tokens": self.max_tokens,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "usage": {"include": True}}
        if self.provider:
            body["provider"] = {"order": [self.provider], "allow_fallbacks": False}
        req = urllib.request.Request(OR_URL, json.dumps(body).encode(), method="POST",
                                     headers=dict({"Content-Type": "application/json"},
                                                  **({"Authorization": "Bearer " + self.key} if self.key else {})))
        for attempt in range(3):
            t = time.perf_counter()
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    j = json.loads(r.read())
                break
            except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError):
                if attempt == 2:
                    raise
                time.sleep(5 * (attempt + 1))
        u = j.get("usage") or {}
        return j["choices"][0]["message"]["content"] or "", {
            "in": u.get("prompt_tokens", 0), "out": u.get("completion_tokens", 0), "cost": u.get("cost", 0.0),
            "ms": round((time.perf_counter() - t) * 1000), "model": j.get("model")}


WORD = re.compile(r"[a-z0-9]+")


def _toks(s):
    return set(WORD.findall(s.lower())) - {"the", "a", "is", "of", "to", "and", "in", "on", "our", "we", "for", "code"}


class Stub:
    """Picks the code whose note (or, without notes, whose code name) shares most words with the ticket."""

    def chat(self, system, user):
        tin = len(system + user) // 4
        ticket = user.split("TICKET:", 1)[-1].split("NOTES:", 1)[0]
        notes = re.findall(r"- (.*?code ([A-Z_]+).*)", user)
        best, score = "NEEDS_MORE_INFO", 0
        for text, code in notes:
            s = len(_toks(ticket) & _toks(text))
            if s > score:
                best, score = code, s
        if score < 3:   # no useful note: guess from code names listed in the prompt
            for code in re.findall(r"\b([A-Z][A-Z_]{5,})\b", system):
                s = len(_toks(ticket) & _toks(code.replace("_", " ")))
                if s > score:
                    best, score = code, s
        out = json.dumps({"code": best, "note": "%s: code %s" % (ticket.strip()[:120], best)})
        return out, {"in": tin, "out": len(out) // 4, "cost": 0.0, "ms": 0, "model": "stub"}
