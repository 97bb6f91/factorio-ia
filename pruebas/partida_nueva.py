"""Una partida nueva sin mods, jugada de principio a fin con las mismas acciones que tiene la IA: de las manos vacías a la ciencia roja automática."""
A = "assembling-machine-1"

def pasa(J, mira):
    def h(a, bien=None, **k):
        r = J.ejecuta({"action": a, **k}); mira(f"nueva: {a} {' '.join(str(v) for v in k.values() if not isinstance(v, list))}".strip(), "TOOL ERROR" not in r and not r.startswith(("NOT ", "REPORT NOT")) and (bien is None or bien in r), r[-500:]); return r
    F = lambda c: [n for n, f in J.W.F.items() if f["clase"] == c][-1]
    def monta(item, q, hay, *pasos):
        h("requirements", "BUILD: all of it fits", item=item, per_min=q, available=hay); h("build", "PLACED on the map", steps=[{"make": a, "machine": m, "count": n, "inputs": i} for a, m, n, i in pasos]); n = F("factory"); h("power", "CONNECTED", factory=n); return n
    def mina(item, q): h("mine", "PLACED", item=item, per_min=q); h("power", "CONNECTED", factory=F("mine"))
    h("look", "Water: nearest", x=0, y=0)
    for i, n in (("stone", 210), ("coal", 400), ("iron-ore", 500), ("copper-ore", 400)): h("gather", f"GATHERED {n}", item=i, count=n)
    h("gather", item="wood", count=60); h("craft", item="stone-furnace", count=6); h("craft", "steam-power", item="iron-plate", count=500); h("craft", "electronics", item="copper-plate", count=380)
    h("power_plant", "PLACED", mw=1.8); h("labs", "automation-science-pack", count=2); luz = F("power"); h("power", factory=luz); h("feed", "FED", item="coal", count=50, to=luz); h("power", "CONNECTED", factory=F("labs"))
    h("gather", item="iron-ore", count=500); h("craft", item="iron-plate", count=500)
    h("craft", item="automation-science-pack", count=55); h("feed", "FED 55", item="automation-science-pack", count=55, to="labs"); h("research", "automation: queued", names=["automation", "electric-mining-drill", "logistics"]); h("feed", item="coal", count=40, to=luz); h("wait", minutes=14)
    h("gather", item="iron-ore", count=500); h("gather", item="iron-ore", count=500); h("gather", item="coal", count=150); h("craft", item="iron-plate", count=1000); h("feed", item="coal", count=50, to=luz)
    mina("iron-ore", 60); mina("copper-ore", 30); mina("coal", 60)
    s = monta("automation-science-pack", 6, ["iron-plate", "copper-plate"], ("iron-gear-wheel", A, 1, ["iron-plate"]), ("automation-science-pack", A, 1, ["iron-gear-wheel", "copper-plate"]))
    p = monta("iron-plate", 20, ["iron-ore"], ("iron-plate", "stone-furnace", 2, ["iron-ore"])); h("connect", "CONNECTED", item="iron-ore", to=p); h("connect", "CONNECTED", item="coal", to=p); h("connect", "CONNECTED", item="iron-plate", to=s)
    p = monta("copper-plate", 10, ["copper-ore"], ("copper-plate", "stone-furnace", 1, ["copper-ore"])); h("connect", "CONNECTED", item="copper-ore", to=p); h("connect", "CONNECTED", item="coal", to=p); h("connect", "CONNECTED", item="copper-plate", to=s)
    h("connect", "CONNECTED", item="automation-science-pack", to="labs"); h("connect", "CONNECTED", item="coal", to=luz); h("research", "queued", names=["logistic-science-pack"]); h("gather", item="coal", count=60); h("feed", item="coal", count=50, to=luz)      # a mano hasta que llega el de la cinta
    a = J.W.mod("medida"); h("wait", minutes=20); b = J.W.mod("medida"); mira("nueva: los laboratorios gastan ciencia hecha por la fábrica", (b["frascos"] or {}).get("automation-science-pack", 0) - (a["frascos"] or {}).get("automation-science-pack", 0) >= 40, (a, b)); mira("nueva: todo lo construido funciona", not {n: t for n, t in J.fallos().items() if J.W.F[n]["clase"] != "labs"}, J.fallos())
