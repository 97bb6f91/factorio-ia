"""Los yacimientos que se están explotando: su nombre, cuánto les queda y el aviso cuando se acaban. El juego no da nombre a las vetas, así que se lo da este módulo y lo guarda en la partida."""
import json, math
from .sandbox import texto_lua

POCO, SECOS, POZO = 10, 20, 30      # avisa con un 10 % del mineral, o con más del 20 % de los taladros secos, o si los pozos rinden menos del 30 % (nunca bajan del 20 %)
TRAMO = 7200                        # instantes de juego entre dos revisiones: dos minutos

# Desde los taladros, sigue cada veta bloque a bloque mientras quede mineral: no hace falta mirar el mapa entero.
CENSO = '''local s,f=game.surfaces.nauvis,game.forces.player local fl=math.floor local pila,ya,o={},{},{c={},t={},h=game.tick/216000}
 for _,e in pairs(s.find_entities_filtered{type="mining-drill",force=f}) do local x,y=fl(e.position.x/32),fl(e.position.y/32) local m=e.mining_target local fluido=e.prototype.resource_categories and e.prototype.resource_categories["basic-fluid"] or false
  o.t[#o.t+1]={e.position.x,e.position.y,m and m.name or "",fluido} for i=-1,1 do for j=-1,1 do pila[#pila+1]={x+i,y+j} end end end
 while #pila>0 do local p=table.remove(pila) local k=p[1]..","..p[2] if not ya[k] then ya[k]=true if remote.call("companero_ia","explorado") or f.is_chunk_charted(s,p) then local q,hay={},false
  for _,e in pairs(s.find_entities_filtered{type="resource",area={{p[1]*32,p[2]*32},{p[1]*32+32,p[2]*32+32}}}) do hay=true local r=q[e.name] or {0,0,0,0,0} q[e.name]=r local a=e.amount r[1]=r[1]+a r[2]=r[2]+1 r[3]=r[3]+e.position.x r[4]=r[4]+e.position.y if e.prototype.infinite_resource then r[5]=r[5]+(e.initial_amount or a) end end
  for n,r in pairs(q) do o.c[#o.c+1]={n,p[1],p[2],r[1],r[2],r[3],r[4],r[5]} end if hay then for i=-1,1 do for j=-1,1 do pila[#pila+1]={p[1]+i,p[2]+j} end end end end end end
 rcon.print(helpers.table_to_json(o))'''

def _rumbo(x, y, cx, cy):
    if math.dist((x, y), (cx, cy)) < 60: return "center"
    return ("east", "south-east", "south", "south-west", "west", "north-west", "north", "north-east")[round(math.atan2(y - cy, x - cx) / (math.pi / 4)) % 8]

def censo(W):
    """{nombre: yacimiento} de los que tienen algún taladro o bomba nuestros. Los nombres y la cantidad con la que se vieron por primera vez se guardan en la partida."""
    d = W.J(CENSO); L = lambda k: d[k] if isinstance(d.get(k), list) else []
    antes = json.loads(W.r.lua('rcon.print(remote.call("companero_ia","yacimientos"))').strip() or "{}"); antes = antes if isinstance(antes, dict) else {}
    B = {(n, x, y): q for n, x, y, *q in L("c")}; grupos = []
    while B:
        k = next(iter(B)); g = {k: B.pop(k)}; pila = [k]
        while pila:
            n, x, y = pila.pop()
            for z in [(n, x + i, y + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]:
                if z in B: g[z] = B.pop(z); pila.append(z)
        grupos.append(g)
    dueno = {(p[1], p[2]): n for n, f in W.F.items() if f["clase"] == "mine" for p in f["piezas"] if "mining-drill" in p[0] or p[0] == "pumpjack"}
    centro = W.centro(); Y, libres = {}, dict(antes)
    for g in sorted(grupos, key=lambda g: -sum(q[1] for q in g.values())):
        n = next(iter(g))[0]; C = {(x, y) for _, x, y in g}; a, c, sx, sy, ini = (sum(q[i] for q in g.values()) for i in range(5))
        nom = max((k for k, v in libres.items() if v["item"] == n and C & {tuple(z) for z in v["c"]}), key=lambda k: len(C & {tuple(z) for z in libres[k]["c"]}), default=None)
        v = libres.pop(nom) if nom else {"item": n, "desde": round(d["h"], 1), "nivel": 0, "ini": 0}
        Y[nom or (n, sx / c, sy / c)] = {**v, "x": round(sx / c), "y": round(sy / c), "a": a, "ini": ini or max(v["ini"], a), "pozo": bool(ini), "c": sorted(C | {tuple(z) for z in v.get("c", ())})}
    for k, v in libres.items(): Y[k] = {**v, "a": 0}      # ya no queda nada de mineral, pero puede haber taladros encima
    for k in [k for k in Y if isinstance(k, tuple)]:
        v = Y.pop(k); nom = b = f"{k[0]}-{_rumbo(k[1], k[2], *centro)}"; i = 2
        while nom in Y: nom = f"{b}-{i}"; i += 1
        Y[nom] = v
    for v in Y.values(): v["T"] = []; v["C"] = {tuple(z) for z in v["c"]}
    for x, y, m, fluido in L("t"):      # un taladro seco no dice de qué era: lo dice su mina, o la veta en la que está
        n = dueno.get((x, y)); item = W.F[n]["item"] if n else ""; b = (math.floor(x / 32), math.floor(y / 32))
        cerca = [(max(abs(b[0] - z[0]), abs(b[1] - z[1])), math.dist((x, y), (v["x"], v["y"])), k) for k, v in Y.items() if (v["item"] == m if m else (not item or v["item"] == item) and v["pozo"] == bool(fluido)) for z in v["C"] if max(abs(b[0] - z[0]), abs(b[1] - z[1])) <= (1 if m else 3)]
        if cerca: Y[min(cerca)[2]]["T"].append((x, y, bool(m), n))
        elif item:      # su veta desapareció antes de tener nombre
            nom = b_ = f"{item}-{_rumbo(x, y, *centro)}"; i = 2
            while nom in Y: nom = f"{b_}-{i}"; i += 1
            Y[nom] = {"item": item, "desde": round(d["h"], 1), "nivel": 0, "ini": 0, "a": 0, "x": round(x), "y": round(y), "pozo": bool(fluido), "c": [b], "C": {b}, "T": [(x, y, False, n)]}
    Y = {k: v for k, v in Y.items() if v["T"]}
    for v in Y.values(): v["secos"] = sum(not t[2] for t in v["T"]); v["minas"] = list(dict.fromkeys(t[3] for t in v["T"] if t[3])); v["queda"] = 100 * v["a"] / v["ini"] if v["ini"] else 0
    return Y

def guarda(W, Y):
    W.r.lua('remote.call("companero_ia","yacimientos",%s)' % texto_lua({k: {c: v[c] for c in ("item", "desde", "nivel", "ini", "c", "x", "y", "pozo")} for k, v in Y.items()}))

def nivel(v):
    """0: va bien. 1: avisa. 2: a la mitad de los taladros secos o al 3 % del mineral. 3: agotado."""
    s = 100 * v["secos"] / len(v["T"])
    if s >= 100: return 3
    if v["pozo"]: return int(v["queda"] < POZO or s > SECOS)
    return 2 if s >= 50 or v["queda"] <= 3 else 1 if s > SECOS or v["queda"] <= POCO else 0

def _pc(q): return "less than 1%" if 0 < q < 1 else f"{q:.0f}%"
def _queda(v): return f"{_pc(v['queda'])} of its ore is left" if v["queda"] < 99.5 else f"{v['a'] / 1000:.0f}k of ore is left in the patch"      # contado desde tarde, un 100 % engañaría
def corto(k, v):
    quien = f" ({', '.join(v['minas'][:4])}{' and more' if len(v['minas']) > 4 else ''})" if v["minas"] else ""
    if v["secos"] == len(v["T"]): return f"{k}{quien}: all its {len(v['T'])} drills are dry"
    return f"{k}{quien}: " + (f"its wells give {_pc(v['queda'])} of what they gave at first" if v["pozo"] else (f"{v['secos']} of its {len(v['T'])} drills are dry, " if v["secos"] else "") + f"{_queda(v)}")

def aviso(W, siempre=False):
    """El aviso que sale solo, una vez por cada nivel al que baja un yacimiento."""
    t = int(W.L("rcon.print(game.tick)"))
    if not siempre and getattr(W, "yac_visto", None) is not None and 0 <= t - W.yac_visto < TRAMO: return ""
    W.yac_visto = t; Y = censo(W); N = []
    for k, v in Y.items():
        n = nivel(v)
        if n > v["nivel"]: N.append((-n, k))
        v["nivel"] = n
    guarda(W, Y); N = [k for _, k in sorted(N)]
    return f" ORE WARNING: {'; '.join(corto(k, Y[k]) for k in N[:5])}{f'; and {len(N) - 5} more sites' if len(N) > 5 else ''}. ore_left says how long each one lasts and whether more drills fit." if N else ""

def tabla(W, cual=None):
    """Lo que queda en cada yacimiento, para la IA. cual: uno solo, con el sitio que hay para más taladros."""
    Y = censo(W); guarda(W, Y)
    if not Y: return "No ore site yet: none of your drills or pumpjacks stands on ore."
    filas = {(x, y): (a, g, v) for x, y, _, a, g, v in W.taladros()}
    def linea(k):
        v = Y[k]; n = len(v["T"]); q = f"{len(v['T'])} {'pumpjack' if v['pozo'] else 'drill'}{'s' * (n != 1)}"
        s = f"- {k}, around ({v['x']},{v['y']})" + (f", {', '.join(v['minas'])}" if v["minas"] else "") + ": "
        if v["pozo"]: return s + (f"its wells give {_pc(v['queda'])} of what they gave at first; {q}. Wells never run out: they fall to 20% and stay there." if v["ini"] else f"{q}, none on a well.")
        L = [filas[t[0], t[1]] for t in v["T"] if (t[0], t[1]) in filas]
        if v["secos"] == n: return s + f"{'WORKED OUT' if not v['a'] else 'all its drills are dry'}, {q} with no ore under {'it' if n == 1 else 'them'}" + (f"; {v['a'] / 1000:.0f}k of the patch is left out of their reach" if v["a"] else "") + ". dismantle returns their pieces."
        r = [round(W.ritmo_en(L, h)) for h in (0, 2, 10)]
        return s + f"{v['a'] / 1000:.0f}k left" + (f", {_pc(v['queda'])} of what it had" + (f" at hour {v['desde']:g}" if v["desde"] > 1 else "") if v["queda"] < 99.5 else "") + f"; {q}" + (f", {v['secos']} dry" if v["secos"] else "") + f". They can give {r[0]}/min now, {r[1]} in 2 h, {r[2]} in 10 h."
    if cual:
        q = str(cual).strip().lower(); k = next((k for k in Y if k.lower() == q), None) or next((k for k, v in Y.items() if q.upper() in v["minas"]), None)
        if not k: return f"NOT DONE: there is no ore site called {cual}. They are: {', '.join(Y)}."
        W.vetas_libres(True); m = [n for n in Y[k]["minas"] if W.F[n]["sale"] and W.F[n]["sale"]["tipo"] != "pipe"]; return linea(k) + (f" {W.veta(*m)}" if m else "")
    O = sorted(Y, key=lambda k: (-nivel(Y[k]), -Y[k]["secos"] / len(Y[k]["T"]), Y[k]["queda"]))
    return "Ore sites you are mining, the worst first (hours of game, with the drills working without pause). With the name of one, ore_left also says whether more drills fit there:\n" + "\n".join(linea(k) for k in O[:40]) + (f"\nAnd {len(O) - 40} more sites, in better state." if len(O) > 40 else "")
