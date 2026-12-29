"""La IA decide QUÉ fabricar, con qué máquinas y cuántas; el código decide el orden y coloca cintas, carriles y brazos.
Plan: {"steps":[{"make":"copper-cable","machine":"assembling-machine-1","count":2,"inputs":["copper-plate"]}, ...]}"""
import itertools, json, math, time
from .sandbox import CINTAS, MAQUINAS, MATERIAS, probar, ventana
from .revision import conexiones, receta, revisar, VEL

MAX = 48            # máquinas por fila
LLENO = .97         # parte de un carril que se da por aprovechable

class PlanInvalido(Exception): pass

def _brazos(q, lejos, ajustes=()):
    """Brazos mínimos para mover q objetos/min, o None si no caben."""
    if lejos and "alcance" not in ajustes and "sin_largo" in ajustes: return None
    if lejos and "alcance" not in ajustes: return ["long-handed-inserter"] * math.ceil(q / 66) if q <= 132 else None
    if q <= 47: return ["inserter"]
    if "sin_rapido" in ajustes: return ["inserter"] * 2 if q <= 94 else None
    if q <= 132: return ["fast-inserter"]
    return ["fast-inserter"] * 2 if q <= 264 else None

poco = lambda x: f"{math.floor(x * 100) / 100:g}" if x < 10 else f"{math.floor(x)}"      # redondea siempre a la baja, para que lo aconsejado quepa

def _pasos(plan):
    """Los pasos del plan con los tipos ya arreglados ("2" -> 2, "iron-plate" -> ["iron-plate"])."""
    P = plan.get("steps") if isinstance(plan, dict) else plan
    if isinstance(P, dict): P = [P]
    if not isinstance(P, list) or not P: raise PlanInvalido("'steps' is missing or empty")
    sal = []
    for i, p in enumerate(P, 1):
        if not isinstance(p, dict) or not isinstance(p.get("make"), str): raise PlanInvalido(f"step {i}: it needs \"make\": the item to produce")
        try: k = int(float(p.get("count", 1)))
        except (TypeError, ValueError, OverflowError): raise PlanInvalido(f"step {i}: \"count\" must be a whole number")
        if k < 1: raise PlanInvalido(f"step {i}: \"count\" must be 1 or more")
        ent = p.get("inputs"); ent = [ent] if isinstance(ent, str) else ent
        if ent is not None and not (isinstance(ent, list) and all(isinstance(x, str) for x in ent)): raise PlanInvalido(f"step {i}: \"inputs\" must be a list of items")
        sal.append((i, p["make"], p.get("machine"), k, ent))
    return sal

def analiza(plan, objetivo, por_min, materias):
    """Comprueba el plan con las recetas del juego. Devuelve (filas en orden, material de fuera por minuto, avisos)."""
    if not por_min > 0: raise PlanInvalido("the rate per minute must be above 0")
    fallos, hechos, avisos, P = [], {}, [], _pasos(plan)
    # Un paso que no lleva al producto final no estropea el plan: se quita, aunque esté mal.
    hace, util, cola = {p[1] for p in P}, set(), [objetivo]
    while cola:
        x = cola.pop()
        if x in util or x not in hace: continue
        util.add(x); r = receta(x) or {"in": {}, "fin": {}}; cola += [g for g in {**r["in"], **r["fin"]} if g not in materias]
    for i, n, m, k, dadas in P:
        if util and n not in util and n not in materias: avisos.append(f"nothing uses {n}, so its step was skipped"); continue
        r = receta(n)
        if n in materias and n != objetivo: avisos.append(f"{n} is already available, so its step was skipped"); continue
        if not r: fallos.append(f"step {i}: there is no recipe for {n!r}; it can only come from outside"); continue
        if n in r["fout"] and n != objetivo: fallos.append(f"step {i}: {n} is a fluid, and each fluid is made in its own factory. Take this step out: here {n} comes from outside through a pipe"); continue
        if n not in r["out"] and n not in r["fout"]: fallos.append(f"step {i}: {n!r} is a recipe, not an item; use one of {sorted(r['out'])}"); continue
        if len(r["out"]) + bool(r["fout"]) > 1: fallos.append(f"step {i}: {n} comes out mixed with {', '.join(sorted({*r['out'], *r['fout']} - {n}))} and the placer cannot separate them; {n} must come from outside"); continue
        puede = [x for x in r["maq"] if x in MAQUINAS]
        if not puede: fallos.append(f"step {i}: {n} is made in {' or '.join(r['maq']) or 'no machine'}, which the placer cannot use yet; {n} must come from outside"); continue
        if m not in puede: fallos.append(f"step {i}: {n} is made in {' or '.join(puede)}, not in {m!r}"); continue
        if len(r["in"]) > 6: fallos.append(f"step {i}: {n} takes {len(r['in'])} different ingredients and at most 6 fit around a machine; it must be made by hand or come from outside"); continue
        if n in hechos and hechos[n]["m"] == m: hechos[n]["k"] += k; avisos.append(f"{n} was in two steps, so they were joined"); continue
        if n in hechos: fallos.append(f"{n} is made in two steps with different machines; use one step"); continue
        quema = m in ("stone-furnace", "steel-furnace"); ciclos = 60 / r["s"] * VEL[m]
        ent = {**r["in"], **({"coal": 90000 * 60 / 4e6 / ciclos} if quema else {})}
        if dadas is not None and set(dadas) | {"coal"} != {*ent, *r["fin"], "coal"}: avisos.append(f"{n} is made from {' + '.join(sorted({*ent, *r['fin']}))}, not from {' + '.join(sorted(dadas)) or 'nothing'}; the real recipe was used")
        hechos[n] = {"m": m, "k": k, "in": ent, "fin": r["fin"], "fout": r["fout"], "r": r["r"], "out": (sale := {**r["out"], **r["fout"]}[n]), "max": ciclos * sale}
    if objetivo not in hechos and not fallos: raise PlanInvalido(f"no step makes {objetivo}, which is what was ordered")
    # Árbol desde el producto final. Lo que alimenta a dos pasos se fabrica en dos filas: una junto a cada uno.
    pide, copias, falta, raiz = {}, {}, {}, None
    def nodo(n, q, pila):
        if n in pila: raise PlanInvalido(f"{n} needs itself")
        h = hechos[n]; c = copias.setdefault(n, []); s = {"id": n if not c else f"{n}#{len(c) + 1}", "n": n, "m": h["m"], "in": {}, "out": h["out"], "max": h["max"], "pide": q, "hijos": [], "fin": h["fin"], "fout": h["fout"], "r": h["r"]}
        c.append(s)
        for g, k in h["in"].items():
            x = q * k / h["out"]
            if g in hechos and g != "coal": hijo = nodo(g, x, pila + (n,)); s["hijos"].append(hijo); s["in"][hijo["id"]] = k
            else:
                s["in"][g] = k; pide[g] = pide.get(g, 0) + x
                if g not in materias: falta[g] = n
        falta.update({g: n for g in h["fin"] if g not in materias})
        return s
    if objetivo in hechos: raiz = nodo(objetivo, por_min, ())
    if falta:
        t = f"{', '.join(sorted(falta))} {'is' if len(falta) == 1 else 'are'} needed (for {', '.join(sorted(set(falta.values())))}), but no step makes {'it' if len(falta) == 1 else 'them'}. Only these come from outside: {', '.join(sorted(materias))}"
        fallos.append(t + "".join(f". Note: {a}" for a in avisos if "real recipe" in a) + (". An electric-furnace needs no coal" if set(falta) == {"coal"} else ""))
    for n, c in copias.items():
        for s in c: s["min"] = math.ceil(s["pide"] / s["max"] - 1e-6)
        k, justo, reparto = hechos[n]["k"], math.ceil(sum(s["pide"] for s in c) / hechos[n]["max"] - 1e-6), sum(s["min"] for s in c)
        if k < justo: fallos.append(f"{n}: {k} machines are not enough, {justo} needed for {sum(s['pide'] for s in c):.0f}/min"); continue
        if max(s["min"] for s in c) > MAX: fallos.append(f"{n}: it needs {justo} machines and one block holds {MAX}; build several smaller factories of at most {poco(por_min * MAX / justo)}/min of {objetivo}"); continue
        for s in c: s["k"] = min(MAX, max(s["min"], k * s["min"] // reparto))
        if len(c) > 1: avisos.append(f"{n} feeds {len(c)} steps, so it is made in {len(c)} rows ({' + '.join(str(s['k']) for s in c)} machines)")
    if fallos: raise PlanInvalido("; ".join(dict.fromkeys(fallos)))
    avisos += [f"nothing uses {n}, so its step was skipped" for n in hechos if n not in copias]
    # Cada fila solo toca a sus dos vecinas, así que el árbol tiene que poder estirarse en una línea.
    for c in copias.values():
        for s in c:
            if len(s["hijos"]) > (2 if s is raiz else 1):
                raise PlanInvalido(f"{s['n']} takes {' + '.join(h['n'] for h in s['hijos'])} from other steps, and here it can only touch {'two' if s is raiz else 'one'} of them. Build one of them as a separate factory first, then it comes from outside")
    def rama(s): return [s] + (rama(s["hijos"][0]) if s["hijos"] else [])
    h = raiz["hijos"]; linea = (rama(h[0])[::-1] if h else []) + [raiz] + (rama(h[1]) if len(h) > 1 else [])
    # Los tubos salen por el borde de la fábrica, así que solo llegan a la primera y a la última fila.
    if raiz["fout"] and len(linea) > 1: raise PlanInvalido(f"{objetivo} is a fluid, so its factory can only have that step. Make {' and '.join(x['n'] for x in h)} in a separate factory first, then it comes from outside")
    for s in linea[1:-1]:
        if s["fin"]: raise PlanInvalido(f"{s['n']} uses fluids and its pipes only fit in the first or the last row, but it is between other steps. Make one of its neighbours in a separate factory first: {' or '.join(x['n'] for x in linea if x in s['hijos'] or s in x['hijos'])}")
    return linea, pide, avisos

def _tubos(s, lado=None):
    """(giro de la máquina, tubos por máquina), con todos en 'lado' si se pide. None si no se puede."""
    if not s["fin"] and not s["fout"]: return 0, []
    for giro in (0, 8):
        T = []
        for f in conexiones(s["m"], s["r"]).get(str(giro)) or []:
            ops = [x for x in f["sitios"] if lado in (None, x["lado"]) and (x["lado"], x["x"]) not in {(t["lado"], t["x"]) for t in T}]
            if ops: T.append({**ops[0], "fluido": f["fluido"], "flujo": "output" if f["fluido"] in s["fout"] and f["fluido"] not in s["fin"] else "input"})
        if {t["fluido"] for t in T} == {*s["fin"], *s["fout"]}: return giro, T
    return None

def _huecos(s, T):
    """Brazos que caben al norte y al sur de una máquina: uno queda para el poste y cada tubo quita otro."""
    return {l: MAQUINAS[s["m"]] - 1 - sum(t["lado"] == l for t in T) for l in ("norte", "sur")}

def _caben(s, ajustes):
    """¿Hay sitio alrededor de una máquina para los brazos que necesita? Cada lado tiene dos cintas, la de cerca y la de lejos, y cada cinta trae hasta dos cosas."""
    req, hijos = s["pide"] / s["out"] / s["k"], {h["id"] for h in s["hijos"]}
    t = _tubos(s, "norte") or _tubos(s)
    if not t: return False
    ta, tb = _huecos(s, t[1]).values()
    cosas = sorted(((q * req, x in hijos) for x, q in s["in"].items()), reverse=True)
    def coste(q, lejos): return len(_brazos(q, lejos, ajustes) or [0] * 99)
    def pon(i, cintas):          # cintas: 4 sitios [norte cerca, norte lejos, sur cerca, sur lejos]: (caudal, cuántas cosas, trae algo hecho aquí)
        if sum(coste(c[0], False) for c in cintas[:2] if c) > ta or sum(coste(c[0], False) for c in cintas[2:] if c) > tb: return False
        if i == len(cosas):
            return all(sum(coste(c[0], j == 1) for j, c in enumerate(l) if c) <= tope for l, tope in ((cintas[:2], ta), (cintas[2:], tb)))
        q, hecho = cosas[i]
        for j, c in enumerate(cintas):
            if c is None: n = (q, 1, hecho)
            elif c[1] == 1 and not (c[2] and hecho): n = (c[0] + q, 2, c[2] or hecho)
            else: continue
            if pon(i + 1, cintas[:j] + [n] + cintas[j + 1:]): return True
        return False
    sale = (req * s["out"], 9, False)
    if s["fout"]: return pon(0, [None] * 4)
    return any(pon(0, [sale if j == h else None for j in range(4)]) for h in range(4))

def _variantes(l, ajustes):
    """Formas de poner los mismos brazos usando diagonales y el carril cercano (mod bobinserters)."""
    ops = []
    for b in l:
        o = [b]
        if ("diagonal" if b.get("alcance", 1) == 1 and "long" not in b["tipo"] else "diagonal2") in ajustes: o += [{**b, "alcance": 2 if "long" in b["tipo"] else b.get("alcance", 1), "desvio": x} for x in (1, -1)]
        if "cerca" in ajustes and b["sentido"] == "sale": o += [{**x, "carril": "cerca"} for x in o]
        ops.append(o)
    return [list(x) for x in itertools.product(*ops)]

def candidatos(S, pide, objetivo, ajustes=(), fino=False, cinta="transport-belt", fin=float("inf")):
    """Genera diseños de menos a más cintas, hasta la hora 'fin'. Avanza hueco a hueco: cada fila solo depende de las cintas que tiene encima y debajo."""
    tope, n = CINTAS[cinta] * LLENO, len(S); fluido = any(objetivo in s["fout"] for s in S)
    tubos = [_tubos(s, None if n == 1 else "norte" if i == 0 else "sur") for i, s in enumerate(S)]
    if None in tubos: return
    cabe = [_huecos(s, t[1]) for s, t in zip(S, tubos)]
    hechos = {s["id"] for s in S}; crudos = sorted({g for s in S for g in s["in"]} - hechos)
    def cosas(p): return {objetivo} if p[0] == "out" else {x for x in p[1:] if x}
    # Qué cintas puede haber en cada hueco: solo las que una fila vecina usa o llena.
    huecos = []
    for i in range(n + 1):
        vec = S[max(0, i - 1):i + 1]; usan = sorted({x for s in vec for x in s["in"]} & set(crudos)); hacen = {s["id"] for s in vec}
        medio = [s["id"] for s in vec if any(s["id"] in o["in"] for o in vec)]      # lo que una vecina le pasa a la otra
        cin = [("raw", a, None) for a in usan] + [("raw", a, a) for a in usan if pide[a] > tope] + [("raw", *p) for p in itertools.combinations(usan, 2)]     # a los brazos les da igual el carril
        cin += [("mid", m, *l) for m in medio for l in [(None, None)] + [x for a in usan for x in ((a, None), (None, a))]] + ([("out",)] if objetivo in hacen and not fluido else [])
        ops = [c for k in ((1, 2) if 0 < i < n else (0, 1, 2)) for c in itertools.product(cin, repeat=k)
               if sum(p[0] == "mid" for p in c) == len(medio) and sum(p[0] == "out" for p in c) <= 1]
        # Una cinta que repite lo que ya trae la otra del mismo hueco solo sirve si con una no basta.
        ops = [c for c in ops if len(c) < 2 or all(pide[x] > tope for x in set(c[0][1:]) & set(c[1][1:]) if x in pide)]
        # Un carril libre solo se deja si ya no queda nada útil que poner en él: lo que sobre se quita al final.
        ops = [c for c in ops if set(usan) <= {x for p in c for x in p[1:]} or not any(p[0] == "raw" and p[2] is None for p in c)]
        huecos.append([(c, frozenset().union(*map(cosas, c)), any(p[0] == "out" for p in c)) for c in ops])
    pide_fila = [frozenset(s["in"]) | ({s["id"]} if not fluido else set()) for s in S]
    hecho = {}
    def resume(p, s):
        """La cinta tal como la ve una fila: sin lo que no le sirve. Así muchas combinaciones resultan ser la misma."""
        if p[0] == "out": return p if s["id"] == objetivo else ("nada",)
        util = sorted(x for x in p[1:] if x and x in s["in"] and (p[0] == "raw" or x != p[1]))
        return (p[0], *([p[1]] if p[0] == "mid" else []), *util)
    def fila(i, arr, aba):
        """Formas de poner los brazos de la fila i con esas cintas al norte y al sur: [(brazos, lo que gasta de cada cinta)]."""
        arr, aba = tuple(resume(p, S[i]) for p in arr), tuple(resume(p, S[i]) for p in aba)
        if (i, arr, aba) in hecho: return hecho[i, arr, aba]
        s, cerca = S[i], arr[::-1]                                    # el primero es el más cercano
        sitios = [("norte", j, p) for j, p in enumerate(cerca)] + [("sur", j, p) for j, p in enumerate(aba)]
        cual = lambda l, j: (i, len(arr) - 1 - j) if l == "norte" else (i + 1, j)     # qué cinta es, contada desde el norte
        req = s["pide"] / s["out"] / s["k"]
        nec = [("entra", x, req * q) for x, q in s["in"].items()] + ([("sale", s["id"], req * s["out"])] if not fluido else [])
        donde = [[(l, j) for l, j, p in sitios if x in cosas(p) and (f == "entra" or p[0] == "out" and x == objetivo or p[0] == "mid" and p[1] == x)] for f, x, _ in nec]
        ops = []
        for e in itertools.product(*donde):
            gr, carga = {}, {}
            for (l, j), (f, x, q) in zip(e, nec):
                gr[(l, j, f)] = gr.get((l, j, f), 0) + q
                if f == "entra" and x in pide: carga[(cual(l, j), x)] = q * s["k"]
            if any(q > tope * (arr if h == i else aba)[j][1:].count(x) for ((h, j), x), q in carga.items()): continue      # no cabe en su carril
            lados, ok = {"norte": [], "sur": []}, True
            for (l, j, f), q in gr.items():
                b = _brazos(q, j == 1, ajustes)
                if not b: ok = False; break
                lados[l] += [{"lado": l, "sentido": f, "tipo": t, **({"alcance": 2} if j == 1 and "long" not in t else {})} for t in b]
            if ok and all(len(v) <= cabe[i][l] for l, v in lados.items()):
                for a in sorted({json.dumps(x) for x in itertools.permutations(lados["norte"])}):
                    for b in sorted({json.dumps(x) for x in itertools.permutations(lados["sur"])}):
                        j2 = json.loads(a) + json.loads(b)
                        for v in (_variantes(j2, ajustes) if fino else [j2]):
                            # Lo que sueltan los brazos no puede pasar de lo que lleva un carril.
                            out = [x for x in v if x["sentido"] == "sale"]; sur = sum((x["lado"] == "sur") != (x.get("carril") == "cerca") for x in out)
                            if not out or max(sur, len(out) - sur) / len(out) * s["pide"] <= tope: ops.append((v, carga))
        hecho[i, arr, aba] = sorted(ops, key=lambda o: (len(o[0]), json.dumps(o[0])))
        return hecho[i, arr, aba]
    muertos = set()
    def baja(i, puestas, sale, quedan, trae=frozenset()):
        """Rellena el hueco i; 'quedan' son las cintas que aún hay que gastar."""
        if i > n:
            if sale and not quedan: yield puestas
            return
        clave = (i, puestas[-1] if puestas else None, sale, quedan)
        if clave in muertos or time.time() > fin: return
        alguna, minimo = False, max(0, n - 1 - i)                      # cada hueco interior que falta lleva al menos una
        for c, tiene, o in huecos[i]:
            if len(c) > quedan - minimo or o and sale or i and not (pide_fila[i - 1] <= trae | tiene and fila(i - 1, puestas[-1], c)): continue
            if time.time() > fin: return
            for x in baja(i + 1, puestas + (c,), sale or o, quedan - len(c), tiene): alguna = True; yield x
        if not alguna and time.time() <= fin: muertos.add(clave)
    ancho = [MAQUINAS[s["m"]] * s["k"] for s in S]; largo = max(ancho)
    # Las cintas van al este: quien usa algo tiene que estar a la altura de quien lo hace, o más al este.
    cascada, padre = [0] * n, {h["id"]: s["id"] for s in S for h in s["hijos"]}
    def corre(i):
        h = [j for j in range(n) if padre.get(S[j]["id"]) == S[i]["id"]]
        cascada[i] = max((corre(j) + ancho[j] - 1 for j in h), default=0); return cascada[i]
    corre(next(i for i in range(n) if S[i]["id"] == objetivo))
    juntas = [sorted({0, largo - a, largo - a + 1}) for a in ancho]
    if n <= 3: lugares = list(itertools.product(*juntas)) + [tuple(cascada)]
    else: lugares = list(dict.fromkeys([(0,) * n, tuple(largo - a for a in ancho), tuple(cascada)]))
    for total in range(0 if fluido else 1, 2 * (n + 1) + 1):
        for B in baja(0, (), fluido, total):
            por_fila = [fila(i, B[i], B[i + 1]) for i in range(n)]
            if n > 3: por_fila = [list({(json.dumps(sorted(map(json.dumps, o[0]))), str(o[1])): o for o in reversed(f)}.values())[:4] for f in por_fila]   # con muchas filas, el orden de los brazos no compensa
            for comb in itertools.product(*por_fila):
                if time.time() > fin: return
                lleva = {}
                for _, carga in comb:
                    for k, q in carga.items(): lleva[k] = lleva.get(k, 0) + q
                if any(q > tope * B[h][j][1:].count(x) for ((h, j), x), q in lleva.items()): continue
                usa = lambda h, j, x: x if ((h, j), x) in lleva else None        # los carriles que nadie usa se dejan vacíos
                if any(p[0] == "raw" and not any(usa(h, j, x) for x in p[1:]) for h, b in enumerate(B) for j, p in enumerate(b)): continue
                for off in lugares:
                    C = []
                    for i in range(n + 1):
                        for j, p in enumerate(B[i]):
                            l = [usa(i, j, x) for x in ((None, None) if p[0] == "out" else p[2:] if p[0] == "mid" else p[1:])]
                            C.append({"tipo": "cinta", "carril_norte": l[0], "carril_sur": l[1], "salida": p[0] == "out", **({"cinta": cinta} if cinta != "transport-belt" else {})})
                        if i < n:
                            s = S[i]; C.append({"tipo": "maquinas", "maquina": s["m"], "receta": None if "furnace" in s["m"] else s["r"], **({"tubos": tubos[i][1], "dir": tubos[i][0]} if tubos[i][1] else {}), "producto": s["n"], "cantidad": s["k"], "columna": off[i], "insertadores": comb[i][0]})
                    yield {"capas": C}

def coloca(plan, objetivo, por_min, materias, limite=20, ajustes=(), cintas=("transport-belt",), mirar=False):
    """Devuelve (resultado, info). Prueba en Factorio hasta 4 diseños que pasen la revisión. 'limite': segundos buscando (sin contar las pruebas).
    'mirar': solo comprueba si cabe, sin construir."""
    MATERIAS[objetivo] = tuple(materias); t0 = time.time(); info = {"mirados": 0, "simulados": 0, "total": 0}
    no = lambda t: ({"ok": False, "conseguido": 0, "informe": t, "avisos": []}, info)
    try: S, pide, avisos = analiza(plan, objetivo, por_min, materias)
    except PlanInvalido as e: return no(f"PLAN REJECTED: {e}")
    doble = 2 if "cerca" in ajustes else 1          # con el carril cercano se llenan los dos lados de la cinta
    validas = [c for c in sorted(cintas, key=CINTAS.get) if all(s["fout"] or s["pide"] <= CINTAS[c] * LLENO * doble for s in S)]
    if not validas:
        s = max(S, key=lambda s: s["pide"]); m = CINTAS[max(cintas, key=CINTAS.get)] * LLENO * doble
        return no(f"PLAN REJECTED: {s['pide']:.0f}/min of {s['n']} does not fit on one belt (at most {m:.0f}/min). Build several smaller factories of at most {poco(por_min * m / s['pide'])}/min of {objetivo}")
    # Una máquina puede dar el ritmo y aun así no tener sitio para tantos brazos: entonces se reparten entre más máquinas.
    antes = {s["id"]: s["k"] for s in S}
    for s in S:
        while not _caben(s, ajustes) and s["k"] < MAX: s["k"] += 1
        if not _caben(s, ajustes): return no(f"NO ROOM: the arms cannot feed {s['n']} at this rate even with {MAX} machines. Build smaller factories: try {poco(por_min / 2)}/min of {objetivo}" + ("; faster arms (fast-inserter) are not researched yet" if "sin_rapido" in ajustes else ""))
    mejor = {"ok": False, "conseguido": 0, "informe": ""}; reloj = {"fin": t0 + limite}
    def rondas():
        for vuelta in range(5):
            for c in validas:
                for fino in ((False, True) if set(ajustes) - {"alcance", "sin_rapido", "sin_largo"} else (False,)):   # diagonales y carril cercano, antes que gastar en más máquinas
                    for o in ([S, S[::-1]] if len(S) > 1 else [S]):
                        # Cada intento tiene su parte del tiempo, para que uno muy grande no se lo coma todo.
                        yield from candidatos(o, pide, objetivo, ajustes, fino, c, min(reloj["fin"], time.time() + limite / 4))
                    if info["simulados"]: return
            for s in S: s["k"] = min(MAX, s["k"] + max(1, s["k"] // 2))
    for d in rondas():
        if time.time() > reloj["fin"]: break
        info["mirados"] += 1
        t, grave = revisar(d, objetivo, por_min)
        if grave or "none found" not in t: continue
        info.setdefault("busca", round(time.time() - t0, 2)); t1 = time.time()
        if mirar: return {"ok": True, "conseguido": 0, "informe": "", "avisos": []}, info
        r = probar(d, objetivo, por_min)
        if not r["ok"] and r["conseguido"] >= .8 * por_min:      # se queda cerca: si va justo, tarda en llenarse. Se le da más tiempo
            c, m = ventana(d, objetivo, por_min); r = probar(d, objetivo, por_min, 5 * c, 2 * m)
        info["simulados"] += 1; reloj["fin"] += time.time() - t1
        if r["conseguido"] > mejor["conseguido"] or r["ok"] or not mejor["informe"]: mejor = {**r, "diseno": d}
        if r["ok"] or info["simulados"] == 4: break
    info["total"] = round(time.time() - t0, 2)
    if not mejor["ok"]:
        if info["simulados"]: mejor["informe"] = f"PLACED, BUT TOO SLOW: it delivers {mejor['conseguido']}/min of {objetivo} and {por_min:g}/min were ordered. Use more machines or split the order into smaller factories\n" + mejor["informe"]
        else:
            t = f"NO ROOM: {len(S)} rows at {por_min:g}/min need more belts and arms than fit around the machines. "
            cabe = None if mirar else next((q for q in (por_min / 2, por_min / 4) if coloca(plan, objetivo, q, materias, 3, ajustes, cintas, True)[0]["ok"]), None)
            mejor["informe"] = t + (f"It does fit at {poco(cabe)}/min: build {math.ceil(por_min / cabe)} smaller factories like that" if cabe else "Make one of the ingredients in a separate factory first, then it comes from outside")
    mas = [f"{s['n']} x{s['k']}" for s in S if s["k"] != antes[s["id"]]]
    if mejor.get("subproductos"): avisos.append("it also gives " + ", ".join(f"{v:g}/min {k}" for k, v in mejor["subproductos"].items()) + ": use or store it, or the machines stop" + (" (for advanced-oil-processing without stalling, use the refinery action)" if any(s["r"] == "advanced-oil-processing" for s in S) else ""))
    mejor["avisos"] = avisos + (["more machines were used so that enough arms fit: " + ", ".join(mas)] if mas and mejor["ok"] else [])
    return mejor, info

HOLGURA, HOLGURA_FINAL = 1.15, 1.05
def coloca_parte(plan, sale, por_min, entra, limite, ajustes, cintas, final):
    """Una fábrica que alimenta a otras. Se diseña con holgura: si va justa, lo que se retrasa al arrancar no se recupera nunca. El plan de la IA se juzga con el ritmo normal."""
    h = HOLGURA_FINAL if final else HOLGURA
    try: analiza(plan, sale, por_min, entra); P = [{"make": n, "machine": m, "count": min(MAX, math.ceil(k * h - 1e-6)), **({"inputs": e} if e else {})} for _, n, m, k, e in _pasos(plan)]
    except PlanInvalido: P = None
    if P:
        r, i = coloca({"steps": P}, sale, por_min * h, entra, limite, ajustes, cintas)
        if r["ok"]: return r, i
    return coloca(plan, sale, por_min, entra, limite, ajustes, cintas)
