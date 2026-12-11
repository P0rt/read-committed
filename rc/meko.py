"""Thin Meko client: the same calls for the local engine and for Meko Cloud.

Local: the engine runs offline in its own network namespace (see scripts/local_engine.sh) and is reached
through a Unix socket that a small relay inside the namespace forwards to its loopback port. Nothing in the
engine's namespace can reach the internet.
Cloud: https://api.mekodata.ai with MEKO_API_KEY (read from the environment, never printed).

Every call is logged (method, path, status, ms, token_savings when present) so runs can be counted.
"""
import http.client, json, os, socket, time, urllib.error, urllib.parse, urllib.request

CLOUD_HOST = "api.mekodata.ai"
CLOUD_MCP = "https://mcp.mekodata.ai/mcp"  # cloud REST has no add-memory or search route


class _UnixConn(http.client.HTTPConnection):
    def __init__(self, path, timeout=120):
        super().__init__("127.0.0.1", 17801, timeout=timeout)
        self._path = path

    def connect(self):
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(self.timeout)
        s.connect(self._path)
        self.sock = s


class Meko:
    def __init__(self, kind="local", sock=None, token=None, log=None, timeout=120):
        self.kind, self.sock, self.timeout = kind, sock, timeout
        if kind == "cloud":
            # Either MEKO_API_KEY in the environment, or the session's network proxy adds the header.
            token = token or os.environ.get("MEKO_API_KEY")
        self._token = token
        self.conv = str(__import__("uuid").uuid4())  # one conversation id per client (MCP memory calls need one)
        self.log = log if log is not None else []

    def _conn(self):
        if self.kind == "local":
            return _UnixConn(self.sock, self.timeout)
        return http.client.HTTPSConnection(CLOUD_HOST, timeout=self.timeout)

    def call(self, method, path, body=None):
        hdr = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        if self._token:
            hdr["Authorization"] = "Bearer " + self._token
        data = None if body is None else json.dumps(body).encode()
        t = time.perf_counter()
        if self.kind == "local":
            c = self._conn()
            c.request(method, path, data, hdr)
            r = c.getresponse()
            raw, st = r.read(), r.status
            c.close()
        else:  # urllib honours the HTTPS proxy of the session
            req = urllib.request.Request("https://" + CLOUD_HOST + path, data, hdr, method=method)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    raw, st = r.read(), r.status
            except urllib.error.HTTPError as e:
                raw, st = e.read(), e.code
        ms = (time.perf_counter() - t) * 1000
        try:
            j = json.loads(raw)
        except ValueError:
            j = raw.decode(errors="replace")
        ts = (j.get("data") or {}).get("token_savings") if isinstance(j, dict) and isinstance(j.get("data"), dict) else None
        self.log.append({"m": method, "p": path.split("?")[0], "st": st, "ms": round(ms, 1), "token_savings": ts})
        if st >= 400:
            raise RuntimeError("Meko %s %s -> %s: %s" % (method, path, st, str(j)[:300]))
        return j

    # ---- datapacks
    def datapack(self, name, description="read-committed"):
        data = self.call("GET", "/api/v1/datapacks?limit=100")["data"]
        for d in (data.get("items", []) if isinstance(data, dict) else data):  # cloud pages, local lists
            if d["datapack_name"] == name:
                return d["datapack_id"]
        return self.call("POST", "/api/v1/datapacks", {"name": name, "description": description})["data"]["datapack_id"]

    # ---- memories
    def add(self, dp, text, agent):
        if self.kind == "cloud":
            r = self.mcp("memory_add", {"datapack_id": dp, "text": text, "agent_id": agent,
                                        "conversation_id": self.conv})
            res = (r.get("results") if isinstance(r, dict) else None) or []
            return res[0].get("id") if res else (r.get("id") if isinstance(r, dict) else None)
        res = (self.call("POST", f"/api/v1/datapacks/{dp}/memories", {"text": text, "agent_id": agent})
               .get("data") or {}).get("results") or []
        return res[0]["id"] if res else None

    def search(self, dp, query, source=None, agent="reader", limit=5):
        body = {"query": query, "agent_id": agent, "limit": limit}
        if source:
            body["force_source"] = source
        if self.kind == "cloud":
            body.update(datapack_id=dp, conversation_id=self.conv)
            d = self.mcp("context_search", body)
            d = d if isinstance(d, dict) else {}
            return d.get("results") or {}, d.get("token_savings")
        d = self.call("POST", f"/api/v1/datapacks/{dp}/search", body).get("data") or {}
        return d.get("results") or {}, d.get("token_savings")

    def promote(self, dp, ids):
        return self.call("POST", "/api/v1/promote-memories", {"datapack_id": dp, "memory_ids": list(ids)})

    def delete_promoted(self, dp, mid):
        return self.call("DELETE", f"/api/v1/promoted-memories/{urllib.parse.quote(mid)}?datapack_id={dp}")

    def delete_memory(self, dp, mid, agent):
        return self.mcp("memory_delete_by_id", {"datapack_id": dp, "memory_id": mid, "agent_id": agent})

    def _mcp_cloud(self, payload, notify=False):
        hdr = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        if self._token:
            hdr["Authorization"] = "Bearer " + self._token
        if getattr(self, "_sid", None):
            hdr["Mcp-Session-Id"] = self._sid
        t = time.perf_counter()
        req = urllib.request.Request(CLOUD_MCP, json.dumps(payload).encode(), hdr, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                raw, st, sid = r.read().decode(), r.status, r.headers.get("Mcp-Session-Id")
        except urllib.error.HTTPError as e:
            raw, st, sid = e.read().decode(errors="replace"), e.code, None
        self.log.append({"m": "MCP", "p": payload.get("params", {}).get("name") or payload["method"], "st": st,
                         "ms": round((time.perf_counter() - t) * 1000, 1), "token_savings": None})
        if st >= 400:
            raise RuntimeError("Meko MCP %s -> %s: %s" % (payload["method"], st, raw[:300]))
        if sid:
            self._sid = sid
        if notify or not raw.strip():
            return None
        if raw.lstrip().startswith("{"):
            return json.loads(raw)
        datas = [l[5:].strip() for l in raw.splitlines() if l.startswith("data:")]
        return json.loads(datas[-1]) if datas else None

    def _mcp_init(self):
        if getattr(self, "_sid", None) is not None:
            return
        self._sid = ""
        self._mcp_cloud({"jsonrpc": "2.0", "id": 0, "method": "initialize",
                         "params": {"protocolVersion": "2025-03-26", "capabilities": {},
                                    "clientInfo": {"name": "read-committed", "version": "0.1"}}})
        self._mcp_cloud({"jsonrpc": "2.0", "method": "notifications/initialized"}, notify=True)

    def mcp(self, name, args):
        msg = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}}
        if self.kind == "cloud":
            self._mcp_init()
            j = self._mcp_cloud(msg)
        else:
            j = self.call("POST", "/mcp", msg)
        if not isinstance(j, dict) or "result" not in j:
            raise RuntimeError("MCP %s failed: %s" % (name, str(j)[:300]))
        txt = j["result"]["content"][0]["text"]
        try:
            return json.loads(txt)
        except ValueError:
            return txt


def kb_texts(results):
    """Flatten search results into dicts: id (memory id), text, source, agent."""
    out = []
    for src, items in (results or {}).items():
        if not isinstance(items, list):  # cloud: conversation is {"hits", "thread"}
            items = (items or {}).get("hits") or [] if isinstance(items, dict) else []
        for it in items:
            if not isinstance(it, dict):
                continue
            meta = it.get("metadata_filters") or it.get("metadata") or {}
            out.append({"id": meta.get("memory_id") or it.get("id"), "entry_id": it.get("id"),
                        "text": it.get("chunk_text") or it.get("memory") or it.get("text") or "",
                        "source": src, "agent": meta.get("agent_id") or it.get("agent_id")})
    return out
