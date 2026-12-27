"""Revisión completa de un diseño ANTES de simular: de dónde coge y dónde suelta cada brazo, y todos los errores juntos."""
import json, math
from .sandbox import compilar, DisenoInvalido, MAQUINAS, MATERIAS, Rcon, probar
from .esquema import esquema
RITMO = {"inserter": 50, "long-handed-inserter": 70, "fast-inserter": 140}
VEL = {"stone-furnace": 1, "steel-furnace": 2, "electric-furnace": 2, "assembling-machine-1": .5, "assembling-machine-2": .75, "assembling-machine-3": 1.25, "chemical-plant": 1, "oil-refinery": 1}
ALIAS, _con = {}, {}      # objeto -> receta que lo hace, cuando no se llaman igual (lo rellena Consulta)

def conexiones(maquina, rec):
    """Dónde conecta cada fluido, según el juego: {"0": [{"fluido", "sitios": [{"x", "lado", "flujo"}]}], "8": ...}."""
    if (maquina, rec) not in _con: _con[maquina, rec] = json.loads(Rcon().llama("conexiones", {"maquina": maquina, "receta": rec}))
    return _con[maquina, rec]

_rec = {}

def receta(n):
    """Receta sacada del juego: segundos, lo que entra, lo que sale, los fluidos aparte ('fin' y 'fout') y en qué máquinas se hace ('maq')."""
    if not isinstance(n, str): return None
    if n not in _rec:
        real = ALIAS.get(n, n); t = Rcon().llama("docs", [real])
        if not t.startswith(("{", "[")): raise RuntimeError("el simulador respondió: " + t[:300])
        r = (json.loads(t) or {}).get(real) if t.startswith("{") else None
        _rec[n] = {"s": r["segundos"], "r": real, **{k: {x["name"]: x["amount"] for x in l or [] if (x["type"] == "fluid") == f} for k, l, f in (("in", r["entra"], False), ("out", r["sale"], False), ("fin", r["entra"], True), ("fout", r["sale"], True))},
                   "fl": {x["name"] for l in (r["entra"], r["sale"]) for x in l or [] if x["type"] == "fluid"}, "maq": list(r["maquinas"] or []), "funde": r["funde"]} if r else None
    return _rec[n]

def revisar(d, objetivo, por_min=0):
    """Devuelve (texto, graves). 'graves' impide simular."""
    try: ents = compilar(d)
    except DisenoInvalido as e: return f"DESIGN NOT BUILT: {e}".replace("capa", "layer") + (". Two layers put an inserter in the same place: keep only one of them" if "choca" in str(e) else ""), True
    C, prob, graves = d["capas"], [], False; objetivo_fluido = any(t["fluido"] == objetivo and t["flujo"] == "output" for c in C for t in c.get("tubos", []))
    for i, c in enumerate(C, 1):
        if c["tipo"] == "maquinas" and "furnace" not in c["maquina"] and not receta(c["receta"]):
            prob.append(f"layer{i}: recipe {c['receta']!r} does not exist"); graves = True
        for k, l in (("carril_norte", "north_lane"), ("carril_sur", "south_lane")):
            if c["tipo"] == "cinta" and c.get(k) and c[k] not in MATERIAS[objetivo]:
                prob.append(f"layer{i}: {l} is {c[k]!r} but only {list(MATERIAS[objetivo])} can enter from outside. Use null: what machines make arrives through inserters"); graves = True
    if graves: return "PROBLEMS:\n- " + "\n- ".join(prob) + "\n" + esquema(d), True

    def rec(c, llega=()):
        if c.get("producto"): return c["producto"], receta(c["producto"])
        if "furnace" in c["maquina"]:
            n = next((p for p in ("iron-plate", "copper-plate", "stone-brick", "steel-plate") if set(receta(p)["in"]) & set(llega)), objetivo)
            return n, receta(n)
        return c["receta"], receta(c["receta"])
    # Brazos por capa: (capa de la que coge, capa en la que suelta, tipo, carril). Los índices empiezan en 1.
    brazos = []
    for i, c in enumerate(C, 1):
        for b in (c.get("insertadores", []) if c["tipo"] == "maquinas" else []):
            paso = -1 if b["lado"] == "norte" else 1; v = i + paso
            if b.get("tipo") == "long-handed-inserter" or b.get("alcance") == 2:
                v = i + 2 * paso if 1 <= i + 2 * paso <= len(C) and C[v - 1]["tipo"] == "cinta" and C[i + 2 * paso - 1]["tipo"] == "cinta" else None
            carril = "south" if (paso == 1) != (b.get("carril") == "cerca") else "north"
            brazos.append((i, v, b, carril))
            if v is None or not 1 <= v <= len(C):
                prob.append(f"layer{i}: the {b['lado'].replace('norte','north').replace('sur','south')} {b.get('tipo','inserter')} reaches nothing"); brazos.pop()
    # Qué circula por cada cinta (material de fuera + lo que sueltan las máquinas).
    lleva = {i: {"north": {c["carril_norte"]} if c.get("carril_norte") else set(), "south": {c["carril_sur"]} if c.get("carril_sur") else set()} for i, c in enumerate(C, 1) if c["tipo"] == "cinta"}
    fuera = {i: {k: set(s) for k, s in v.items()} for i, v in lleva.items()}
    llega = lambda i: {x for j, v, b, _ in brazos if j == i and b["sentido"] == "entra" and v in lleva for s in lleva[v].values() for x in s} | \
                      {o for j, v, b, _ in brazos if b["sentido"] == "sale" and v == i for o in rec(C[j - 1], ())[1]["out"]} | \
                      {o for j, v, b, _ in brazos if j == i and b["sentido"] == "entra" and v not in lleva for o in rec(C[v - 1])[1]["out"]}
    for _ in C:
        for j, v, b, _c in brazos:
            if b["sentido"] == "sale" and v in lleva:
                lleva[v][_c] |= set(rec(C[j - 1], llega(j))[1]["out"])
    l = ["What each arm does (per machine):"]
    for j, v, b, _c in brazos:
        c = C[j - 1]; n, r = rec(c, llega(j)); fuel = {"coal"} if c["maquina"] in ("stone-furnace", "steel-furnace") else set()
        lado = {"norte": "north", "sur": "south"}[b["lado"]]; t = b.get("tipo", "inserter")
        if b["sentido"] == "sale":
            dest = f"belt layer{v} {_c} lane" if v in lleva else f"machines layer{v}"
            l.append(f"- layer{j} {lado} {t}: takes {', '.join(r['out'])} from the machine -> {dest}")
            if v not in lleva and not set(r["out"]) & set(rec(C[v - 1])[1]["in"]):
                prob.append(f"layer{j}: gives {', '.join(r['out'])} to layer{v}, which does not use it")
        else:
            hay = set().union(*lleva[v].values()) if v in lleva else set(rec(C[v - 1])[1]["out"])
            util = hay & (set(r["in"]) | fuel)
            l.append(f"- layer{j} {lado} {t}: takes {', '.join(sorted(util)) or 'NOTHING USEFUL'} from layer{v} -> machine")
            if not util:
                prob.append(f"layer{j}: its {lado} arm is 'in' but layer{v} carries {', '.join(sorted(hay)) or 'nothing'}; it is useless there" + (" (probably reversed: should be 'out')" if v in lleva and C[v - 1].get("salida") else ""))
    for i, c in enumerate(C, 1):
        if c["tipo"] != "maquinas": continue
        n, r = rec(c, llega(i)); fuel = {"coal"} if c["maquina"] in ("stone-furnace", "steel-furnace") else set()
        falta = (set(r["in"]) | fuel) - llega(i)
        if falta: prob.append(f"layer{i} ({n}): never receives {', '.join(sorted(falta))}")
        # Un brazo de salida suyo, o uno de entrada de la capa vecina que coge de estas máquinas.
        if r["out"] and not any((j == i and b["sentido"] == "sale") or (v == i and b["sentido"] == "entra") for j, v, b, _c in brazos):
            prob.append(f"layer{i} ({n}): no arm takes its product out")
        ciclos = 60 / r["s"] * VEL[c["maquina"]]
        cap_e = sum(RITMO[b.get("tipo", "inserter")] for j, v, b, _c in brazos if (j == i and b["sentido"] == "entra") or (v == i and b["sentido"] == "sale"))
        cap_s = sum(RITMO[b.get("tipo", "inserter")] for j, v, b, _c in brazos if (j == i and b["sentido"] == "sale") or (v == i and b["sentido"] == "entra"))
        ne, ns = ciclos * sum(r["in"].values()), ciclos * sum(r["out"].values())
        l.append(f"- layer{i} each {n} machine at full speed: needs {ne:.0f}/min in (arms can move ~{cap_e}), makes {ns:.0f}/min (arms can move ~{cap_s})")
    for i, s in lleva.items():
        l.append(f"- belt layer{i}: north lane {', '.join(sorted(s['north'])) or 'empty'}; south lane {', '.join(sorted(s['south'])) or 'empty'}" + ("; OUTPUT" if C[i - 1].get("salida") else ""))
        for k in ("north", "south"):
            if fuera[i][k] and s[k] - fuera[i][k]: prob.append(f"belt layer{i} {k} lane: machines drop {', '.join(sorted(s[k]-fuera[i][k]))} on a lane already full of {', '.join(fuera[i][k])}; it will jam")
        if C[i - 1].get("salida") and (x := (s["north"] | s["south"]) - {objetivo}): prob.append(f"belt layer{i} is the output but also carries {', '.join(sorted(x))}")
    if not objetivo_fluido and not any(C[i - 1].get("salida") and objetivo in s["north"] | s["south"] for i, s in lleva.items()): prob.append(f"no output belt receives {objetivo}")
    p2, l2 = caudal(d, ents, objetivo, por_min, lambda i: rec(C[i - 1], llega(i)))
    prob += p2; l += l2
    return ("PROBLEMS:\n- " + "\n- ".join(prob) if prob else "PROBLEMS: none found") + "\n" + "\n".join(l), False

def caudal(d, ents, objetivo, por_min, rec):
    """Caudal máximo según las casillas reales: las cintas van al este, así que un brazo solo alcanza lo que cae en su columna o más al oeste."""
    C, en, ins, maq = d["capas"], {}, [], {}
    for e in ents:
        if e.get("kind") == "inserter": ins.append(e)
        elif e.get("kind") in ("belt", "machine"):
            w = MAQUINAS.get(e["name"], 1)
            for a in range(w):
                for b in range(w): en[(int(e["x"] - w / 2 + a), int(e["y"] - w / 2 + b))] = e
            if e["kind"] == "machine": maq[e["id"]] = {"r": rec(int(e["id"].split(".")[0][4:])), "e": e, "in": [], "out": []}
    capa = lambda e: int(e["id"].split(".")[0][4:])
    prob, l = [], []
    for e in ins:
        x, y, k, s = int(e["x"] - .5), int(e["y"] - .5), 2 if "long" in e["name"] else 1, -1 if e["dir"] == 0 else 1
        de, al = (x, y + s * k), (x, y - s * k)
        if "pickup" in e: de, al = ((math.floor(e["x"] + v[0]), math.floor(e["y"] + v[1])) for v in (e["pickup"], e["drop"]))
        if "pickup" in e: x = al[0] if al[0] != x else de[0]          # cuenta la columna de la cinta, no la del brazo
        a = {"x": x, "de": en.get(de), "a": en.get(al), "cap": RITMO[e["name"]], "id": e["id"].replace("capa", "layer").replace("norte", "north").replace("sur", "south").split("(")[0]}
        for t, z in (("take from", a["de"]), ("drop into", a["a"])):
            if z is None: prob.append(f"{a['id']}: at column {x} there is nothing to {t}")
        if a["a"] and a["a"]["kind"] == "machine": maq[a["a"]["id"]]["in"].append(a)
        if a["de"] and a["de"]["kind"] == "machine": maq[a["de"]["id"]]["out"].append(a)
    sale = lambda m: set(m["r"][1]["out"])
    fuel = lambda m: {"coal"} if m["e"]["name"] in ("stone-furnace", "steel-furnace") else set()
    todos = [(m, a) for m in maq.values() for a in m["in"]]
    def trae(a):   # lo que hay al alcance de un brazo de entrada
        z = a["de"]
        if z is None: return set()
        if z["kind"] == "machine": return sale(maq[z["id"]])
        c = C[capa(z) - 1]
        return {c[k] for k in ("carril_norte", "carril_sur") if c.get(k)} | {o for m in maq.values() for b in m["out"] if b["a"] and b["a"]["id"] == z["id"] and b["x"] <= a["x"] for o in sale(m)}
    total = {}
    for i, m in maq.items():
        n, r = m["r"]; ciclos = 60 / r["s"] * VEL[m["e"]["name"]]; top, causa = ciclos, "machine speed"
        ing = list(r["in"])
        for q in range(1, 2 ** len(ing)):
            S = {g for j, g in enumerate(ing) if q >> j & 1}
            v = sum(a["cap"] for a in m["in"] if trae(a) & S) / sum(r["in"][g] for g in S)
            if v < top: top, causa = v, f"arms bringing {' + '.join(sorted(S))}"
        cap = 0
        for a in m["out"]:
            z = a["a"]
            if z and z["kind"] == "belt" and not C[capa(z) - 1].get("salida"):
                quien = [b["x"] for k, b in todos if b["de"] and b["de"]["id"] == z["id"] and sale(m) & (set(k["r"][1]["in"]) | fuel(k))]
                if quien and max(quien) < a["x"]:
                    prob.append(f"{a['id']}: drops {', '.join(sale(m))} at column {a['x']}, but the arms that use it are at column {', '.join(map(str, sorted(set(quien))))}, further west. Belts only move east, so it is never used. Put the consumer further east (more consumer machines, or its arm later in the list) or connect the layers directly")
                    continue
                if not quien: continue
            cap += a["cap"]
        v = cap / sum(r["out"].values()) if r["out"] else top
        if v < top: top, causa = v, "arms taking its product out"
        for o, k in {**r["out"], **r["fout"]}.items():
            t = total.setdefault(o, [0, {}]); t[0] += top * k; t[1][causa] = t[1].get(causa, 0) + 1
    if por_min:
        falta = {}
        def baja(o, q, hondo=0):              # un mismo objeto puede alimentar a varios: se suma lo de todos
            falta[o] = falta.get(o, 0) + q; m = next((m for m in maq.values() if o in sale(m) or o in m["r"][1]["fout"]), None)
            for g, k in (m["r"][1]["in"].items() if m and hondo < 12 else ()):
                if g in total: baja(g, q * k / {**m["r"][1]["out"], **m["r"][1]["fout"]}[o], hondo + 1)
        baja(objetivo, por_min)
        for o, q in falta.items():
            if o not in total: continue
            t, c = total[o]; lim = max(c, key=c.get)
            l.append(f"- total {o}: this design can make at most ~{t:.0f}/min, needs {q:.0f}/min; limited by {lim}")
            if t < q * .97: prob.append(f"too little {o}: at most ~{t:.0f}/min, needs {q:.0f}/min; limited by {lim}")
    return prob, l

def probar_con_revision(d, objetivo, n):
    t, graves = revisar(d, objetivo, n)
    if graves: return {"ok": False, "conseguido": 0, "informe": t}
    r = probar(d, objetivo, n); r["informe"] = t + "\n\nSIMULATION:\n" + r["informe"]; return r
