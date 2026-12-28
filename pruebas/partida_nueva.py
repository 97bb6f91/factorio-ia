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
    # lo hecho dentro de una máquina llena cuenta como material, y al cogerlo la máquina sigue
    S_ = 'local s,f=game.surfaces.nauvis,game.forces.player '; J.W.L(S_ + 'local p=s.find_non_colliding_position("stone-furnace",{0,0},60,1) local e=s.create_entity{name="stone-furnace",position=p,force=f} e.insert{name="coal",count=5} e.insert{name="stone",count=50} e.get_output_inventory().insert{name="stone-brick",count=100} rcon.print(1)')
    J.corre(.3); a = J.W.mod("materiales").get("stone-brick", 0); J.W.mod("cobra", q={"stone-brick": 60}); b = J.W.L(S_ + 'local n=0 for _,e in pairs(s.find_entities_filtered{type="furnace",force=f}) do n=n+e.get_output_inventory().get_item_count("stone-brick") end rcon.print(n)'); mira("nueva: se coge lo que llena una máquina", a >= 100 and int(b) == a - 60, (a, b))
    J.W.L(S_ + 'for _,e in pairs(s.find_entities_filtered{type="furnace",force=f}) do if e.get_output_inventory().get_item_count("stone-brick")>0 then e.destroy() end end rcon.print(1)')
    h("gather", item="iron-ore", count=500); h("craft", item="iron-plate", count=500)
    h("craft", item="automation-science-pack", count=55); h("feed", "FED 55", item="automation-science-pack", count=55, to="labs"); h("research", "automation: queued", names=["automation", "electric-mining-drill", "logistics"]); h("feed", item="coal", count=40, to=luz); h("wait", minutes=14)
    h("gather", item="iron-ore", count=500); h("gather", item="iron-ore", count=500); h("gather", item="coal", count=150); h("craft", item="iron-plate", count=1000); h("feed", item="coal", count=50, to=luz)
    mina("iron-ore", 60); mina("copper-ore", 30); mina("coal", 60)
    s = monta("automation-science-pack", 6, ["iron-plate", "copper-plate"], ("iron-gear-wheel", A, 1, ["iron-plate"]), ("automation-science-pack", A, 1, ["iron-gear-wheel", "copper-plate"]))
    p = monta("iron-plate", 20, ["iron-ore"], ("iron-plate", "stone-furnace", 2, ["iron-ore"])); h("connect", "CONNECTED", item="iron-ore", to=p); h("connect", "CONNECTED", item="coal", to=p); h("connect", "CONNECTED", item="iron-plate", to=s)
    p = monta("copper-plate", 10, ["copper-ore"], ("copper-plate", "stone-furnace", 1, ["copper-ore"])); h("connect", "CONNECTED", item="copper-ore", to=p); h("connect", "CONNECTED", item="coal", to=p); h("connect", "CONNECTED", item="copper-plate", to=s)
    h("connect", "CONNECTED", item="automation-science-pack", to="labs"); h("connect", "CONNECTED", item="coal", to=luz); h("research", "queued", names=["logistic-science-pack"]); h("gather", item="coal", count=60); h("feed", item="coal", count=50, to=luz)      # a mano hasta que llega el de la cinta
    a = J.W.mod("medida"); h("wait", minutes=20); b = J.W.mod("medida"); mira("nueva: los laboratorios gastan ciencia hecha por la fábrica", (b["frascos"] or {}).get("automation-science-pack", 0) - (a["frascos"] or {}).get("automation-science-pack", 0) >= 40, (a, b)); mira("nueva: todo lo construido funciona", not {n: t for n, t in J.fallos().items() if J.W.F[n]["clase"] != "labs"}, J.fallos())
    # enemigos: lo destruido se dice, se repara y se defiende
    m = F("mine"); S_ = 'local s,f=game.surfaces.nauvis,game.forces.player '
    h("gather", item="iron-ore", count=500); h("gather", item="iron-ore", count=300); h("gather", item="copper-ore", count=60); h("craft", item="iron-plate", count=750); h("craft", item="copper-plate", count=50); J.W.L(S_ + 'f.technologies["gun-turret"].researched=true rcon.print(1)'); J.C.refresca()
    J.W.L(S_ + 'local n=0 for _,e in pairs(s.find_entities_filtered{force=f,type={"mining-drill","electric-pole"},area={{%d,%d},{%d,%d}}}) do if n<3 then n=n+1 e.die("enemy") end end rcon.print(n)' % tuple(J.W.F[m]["caja"]))
    r = h("status", "ENEMIES HAVE DESTROYED 3"); mira("nueva: la construcción atacada lo dice", "enemies destroyed" in J.fallos().get(m, ""), J.fallos())
    fan = lambda: int(J.W.L(S_ + 'rcon.print(s.count_entities_filtered{type="entity-ghost",force=f})')); mira("nueva: lo destruido queda como fantasma", fan() == 3, fan())
    h("repair", "REPAIRED: " + m); mira("nueva: al reparar no quedan fantasmas", fan() == 0, fan()); J.corre(1); mira("nueva: reparada, vuelve a funcionar", m not in J.fallos() and not J.W.caidos(), (J.fallos(), J.W.caidos())); r = J.ejecuta({"action": "repair"}); mira("nueva: sin nada roto no repara", r.startswith("NOT DONE"), r)
    h("defend", "where enemies attacked it", factory=m, turrets=2); t = F("defence"); c = J.W.F[t]["caja"]
    J.W.L(S_ + 'for i=1,4 do s.create_entity{name="small-biter",position={%d+i,%d},force="enemy"} end rcon.print(1)' % (c[0], c[1] - 14)); J.corre(1); q = J.W.torretas(t); mira("nueva: las torretas matan a los que vienen", q["muertos"] >= 4 and q["n"] == 2, q); h("dismantle", "DISMANTLED", factory=t)
    # postes que faltan sin que conste ningún ataque: el estado lo dice y power los repone
    J.W.L(S_ + 'for _,e in pairs(s.find_entities_filtered{force=f,type="electric-pole",area={{%d,%d},{%d,%d}}}) do e.destroy() end rcon.print(1)' % tuple(J.W.F[m]["caja"])); J.corre(.2)
    mira("nueva: el estado dice que falta luz", "no electricity" in J.fallos().get(m, "") or "no_power" in J.fallos().get(m, ""), J.fallos()); h("power", "CONNECTED", factory=m); J.corre(1); mira("nueva: power repone los postes", not J.W.sin_poste(m) and m not in J.fallos(), (J.W.sin_poste(m), J.fallos()))
    # si atacan durante una espera, se corta; y un minero sin mineral debajo no deja fantasma
    c = J.W.F[m]["caja"]; J.W.L(S_ + 'for i=1,8 do local b=s.create_entity{name="medium-biter",position={%d+i,%d},force="enemy"} b.commandable.set_command{type=defines.command.attack_area,destination={%d,%d},radius=12,distraction=defines.distraction.by_anything} end rcon.print(1)' % (c[0], c[1] - 6, (c[0] + c[2]) // 2, (c[1] + c[3]) // 2))
    r = J.ejecuta({"action": "wait", "minutes": 10}); mira("nueva: la espera se corta si atacan", r.startswith("THE WAIT WAS CUT SHORT"), r[:300]); J.W.L(S_ + 'for _,e in pairs(s.find_entities_filtered{force="enemy"}) do e.destroy() end rcon.print(1)'); J.ejecuta({"action": "repair"})
    J.W.L(S_ + 'local e=s.find_entities_filtered{force=f,type="mining-drill",area={{%d,%d},{%d,%d}}}[1] local p={x=e.position.x,y=e.position.y} for _,q in pairs(s.find_entities_filtered{type="resource",position=p,radius=5}) do q.destroy() end e.die("enemy") rcon.print(1)' % tuple(c))
    q = J.W.caidos(); mira("nueva: un minero sin mineral no deja fantasma", m not in q and len(J.W.agotados.get(m, ())) == 1 and "NOT marked" in J.estado(), (q, J.W.agotados)); n = fan(); h("dismantle", "DISMANTLED", factory=m); mira("nueva: al quitarla se olvida", m not in J.W.agotados and not [q for q in J.W.caidos() if q == m], (n, fan()))
    # una fila de mina que choca al final con algo se acorta, en vez de rechazarse entera
    h("gather", item="iron-ore", count=400); h("craft", item="iron-plate", count=380); a = J.ejecuta({"action": "mine", "item": "iron-ore", "per_min": 60}); b = J.ejecuta({"action": "mine", "item": "iron-ore", "per_min": 240}); mira("nueva: si cabe una mina pequeña, pedir una grande no se rechaza por sitio", not ("PLACED" in a and "no free row" in b), (a[:300], b[:300]))
    # cintas que faltan sin que conste ningún ataque: el estado lo dice, connect no añade más material a una línea cortada y repair las repone
    n, it, L = next(((n, i, L) for n, f in J.W.F.items() for i, L in f.get("lineas", {}).items() if len(L) > 6), (None, None, [])); mira("nueva: hay una línea que cortar", bool(n), list(J.W.F))
    if n:
        q = L[2:5]; J.W.L(S_ + 'for _,p in pairs{%s} do for _,e in pairs(s.find_entities_filtered{force=f,type="transport-belt",position=p,radius=.3}) do e.destroy() end end rcon.print(1)' % ",".join(f"{{{x}+.5,{y}+.5}}" for x, y, _ in q)); k = len(J.W.sin_cinta().get(n, ()))
        mira("nueva: el estado dice que la línea está cortada", k > 0 and "belts of its lines are gone" in J.fallos().get(n, ""), (k, J.fallos())); r = J.ejecuta({"action": "connect", "item": it, "to": n}); mira("nueva: a una línea cortada no se le añade más", "use repair first" in r or "joins the line" in r, r[:300])
        h("gather", item="iron-ore", count=60); h("repair", "REPAIRED: "); mira("nueva: repair repone las cintas que faltaban", not J.W.sin_cinta().get(n), J.W.sin_cinta())
