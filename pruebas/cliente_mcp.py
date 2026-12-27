"""Cliente MCP de prueba: arranca el servidor de verdad y, solo con el protocolo, consulta, construye, conecta y comprueba que produce."""
import json, re, subprocess, sys
from factorio_ia import config

class Cliente:
    def __init__(self): self.p = subprocess.Popen([sys.executable, str(config.RAIZ / "ia.py"), "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8"); self.n = 0
    def pide(self, metodo, **p):
        self.n += 1; self.p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": metodo, "params": p}) + "\n"); self.p.stdin.flush(); l = self.p.stdout.readline()
        if not l: raise RuntimeError("el servidor se cerró: " + self.p.stderr.read()[-800:])
        r = json.loads(l)
        if r.get("id") != self.n or "error" in r: raise RuntimeError(l[:500])
        return r["result"]
    def usa(self, _n, **a): r = self.pide("tools/call", name=_n, arguments=a); return r["content"][0]["text"], r["isError"]
    def cierra(self): self.p.stdin.close(); self.p.wait(20)

def pasa(mira, di=lambda t: None):
    c = Cliente()
    try:
        i = c.pide("initialize", protocolVersion="2025-06-18", capabilities={}, clientInfo={"name": "prueba", "version": "0"}); c.p.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n'); mira("mcp real: saludo", i["serverInfo"]["name"] == "companero-factorio", i)
        mira("mcp real: herramientas", {"status", "build", "connect"} <= {t["name"] for t in c.pide("tools/list")["tools"]}); mira("mcp real: prompt", "second player" in c.pide("prompts/get", name="jugar")["messages"][0]["content"]["text"])
        def u(n, dice, **a):
            t, mal = c.usa(n, **a); di(f"{n} {json.dumps(a)[:120]} -> {t[:220]!r}"); mira(f"mcp real: {n}", not mal and dice in t, t[-600:]); return t
        u("status", "Your constructions"); u("requirements", "BUILD: all of it fits", item="iron-gear-wheel", per_min=30, available=["iron-plate"])
        u("gather", "GATHERED", item="iron-ore", count=250); u("craft", "CRAFTED", item="iron-plate", count=250); u("gather", "GATHERED", item="wood", count=20)
        t = u("build", "PLACED on the map as", steps=[{"make": "iron-gear-wheel", "machine": "assembling-machine-1", "count": 1, "inputs": ["iron-plate"]}]); f = re.search(r"on the map as (F\d+)", t)[1]
        u("power", "CONNECTED", factory=f); u("connect", "CONNECTED", item="iron-plate", to=f); t = u("wait", "minutes passed", minutes=6); b = t[t.index(f"- {f}: "):]; m = re.search(r"iron-gear-wheel \d/1 working.*?(\d+) made so far", b); mira("mcp real: la fábrica produce", m and int(m[1]) > 0 and "PROBLEM" not in b.split("\n- ")[0], b[:600]); di(b[:300])
        u("dismantle", "DISMANTLED", factory=f)
    finally: c.cierra()
