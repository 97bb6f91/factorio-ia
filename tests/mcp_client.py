"""MCP test client: starts the real server, then queries, builds, connects, and checks production using only the protocol."""
import json, re, subprocess, sys
from factorio_ia import config

class Client:
    def __init__(self): self.p = subprocess.Popen([sys.executable, str(config.ROOT_DIR / "ia.py"), "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8"); self.n = 0
    def request_action(self, method_name, **p):
        self.n += 1; self.p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method_name, "params": p}) + "\n"); self.p.stdin.flush(); l = self.p.stdout.readline()
        if not l: raise RuntimeError("the server closed: " + self.p.stderr.read()[-800:])
        r = json.loads(l)
        if r.get("id") != self.n or "error" in r: raise RuntimeError(l[:500])
        return r["result"]
    def usa(self, _n, **a): r = self.request_action("tools/call", name=_n, arguments=a); return r["content"][0]["text"], r["isError"]
    def close_session(self): self.p.stdin.close(); self.p.wait(20)

def pass_through(check_that, di=lambda t: None):
    c = Client()
    try:
        i = c.request_action("initialize", protocolVersion="2025-06-18", capabilities={}, clientInfo={"name": "test_case", "version": "0"}); c.p.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n'); check_that("live MCP: handshake", i["serverInfo"]["name"] == "factorio-ai-companion", i)
        check_that("real mcp: tools", {"status", "build", "connect"} <= {t["name"] for t in c.request_action("tools/list")["tools"]}); check_that("real mcp: prompt", "second player" in c.request_action("prompts/get", name="play")["messages"][0]["content"]["text"])
        def u(n, dice, **a):
            t, wrong_ones = c.usa(n, **a); di(f"{n} {json.dumps(a)[:120]} -> {t[:220]!r}"); check_that(f"real mcp: {n}", not wrong_ones and dice in t, t[-600:]); return t
        u("status", "Your constructions"); u("requirements", "BUILD: all of it fits", item="iron-gear-wheel", per_min=30, available=["iron-plate"])
        u("gather", "GATHERED", item="iron-ore", count=250); u("craft", "CRAFTED", item="iron-plate", count=250); u("gather", "GATHERED", item="wood", count=20)
        t = u("build", "PLACED on the map as", steps=[{"make": "iron-gear-wheel", "machine": "assembling-machine-1", "count": 1, "inputs": ["iron-plate"]}]); f = re.search(r"on the map as (F\d+)", t)[1]
        u("power", "CONNECTED", factory=f); u("connect", "CONNECTED", item="iron-plate", to=f); t = u("wait", "minutes passed", minutes=6); b = t[t.index(f"- {f}: "):]; m = re.search(r"iron-gear-wheel \d/1 working.*?(\d+) made so far", b); check_that("live mcp: the factory produces", m and int(m[1]) > 0 and "PROBLEM" not in b.split("\n- ")[0], b[:600]); di(b[:300])
        u("dismantle", "DISMANTLED", factory=f)
    finally: c.close_session()
