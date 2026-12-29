"""Red de trenes: varias líneas comparten vías dobles unidas por cruces, con semáforos. Las reglas que evitan choques y atascos:
1. Dos vías, una por sentido y siempre por la derecha: nunca hay dos trenes de frente. Los semáforos solo dejan pasar en su sentido.
2. En cada tramo entre semáforos hay un tren como mucho, y los tramos miden más que un tren.
3. En un cruce entra un tren cada vez: semáforo de cadena a la entrada y normal a la salida, así que solo entra si ya puede salir entero.
   Vale para los cruces donde se cambia de línea (cuatro brazos) y para los sitios donde dos vías dobles solo se atraviesan, siempre en recto. Pueden ser de redes distintas: el juego junta los tramos de las dos.
4. Cada estación cuelga de su propio brazo, de más de un tren de largo, y tiene cupo para dos: uno en el andén y otro esperando fuera del cruce.
5. La red es un árbol cuyas puntas son estaciones con sitio reservado: no puede haber un corro de trenes que se esperen entre ellos.
6. Antes de arrancar se recorre la red entera en el juego: vías, semáforos y trenes tienen que ser justo los previstos."""
import math
from collections import Counter
from .planos import CASILLAS, CINTAS, CISTERNA, GIROS, LARGO, PASOS, RAILES, VAGONES, caja_estacion, estacion, gira, sitio_cisterna, traza

TRAMO, NUDO, MEDIO = 34, 17, 27      # entre semáforos (un tren mide 27); del centro de un cruce a su borde, y a la punta de un brazo
def _mas(p, *v):
    for a, b in v: p = (p[0] + a, p[1] + b)
    return p
def senal(p, d, antes, cadena=False):
    """Semáforo para los trenes que pasan por el punto p hacia d. antes: junto a la vía de antes del punto; si no, junto a la de después."""
    x, y = _mas(p, gira(1.5, .5 if antes else -.5, d)); return {"name": "rail-chain-signal" if cadena else "rail-signal", "x": x, "y": y, "dir": (d + 8) % 16}
def recta(p, d, n=1): return [{"name": "straight-rail", "x": x, "y": y, "dir": d % 8} for i in range(n) for x, y in [_mas(p, gira(0, -1 - 2 * i, d))]]
def casillas(ents):
    """Las casillas de unas vías rectas."""
    return [(e["x"] + i, e["y"] + j) for e in ents if e["name"] == "straight-rail" for i in (-1, 0) for j in (-1, 0)]
def curva(p, d, l): P, K, f, _ = GIROS[d, l]; return [{"name": n, "x": p[0] + x, "y": p[1] + y, "dir": k} for n, x, y, k in P], [(p[0] + x, p[1] + y) for x, y in K], _mas(p, f)
def _doble(d, l):
    """Curva de la vía doble. El punto es siempre el de la vía derecha; la izquierda va a 4 casillas y en sentido contrario."""
    f, iz, nd = gira(0, -4, d), gira(-4, 0, d), (d + 4 * l) % 16; g = gira(0, -4, nd); E, K = [], []
    for p, rodeo in (((0, 0), l < 0), (iz, l > 0)):      # la que va por fuera anda 4 casillas rectas antes y después
        a = recta(p, d, 2) if rodeo else []; q = _mas(p, f) if rodeo else p; c, k, z = curva(q, d, l); b = recta(z, nd, 2) if rodeo else []; E += a + c + b; K += casillas(a + b) + k
        if p == (0, 0): fin = _mas(z, g) if rodeo else z
    return [(e["name"], e["x"], e["y"], e["dir"]) for e in E], K, fin, nd
DOBLES = {(d, l): _doble(d, l) for d in PASOS for l in (1, -1)}

def piezas(camino):
    """Vía doble de un camino: (piezas, casillas, puntos de paso, sitios para semáforos [(distancia, el de la derecha, el de la izquierda)], largo)."""
    P, K, Q, S, n = [], [], [], [], 0
    for t in camino:
        x, y, d = t[1:4]; Q.append((x, y)); iz = _mas((x, y), gira(-4, 0, d))
        if t[0] == "r": r = recta((x, y), d) + recta(iz, d); P += r; K += casillas(r); n += 2; S.append((n, senal(_mas((x, y), PASOS[d]), d, True), senal(iz, (d + 8) % 16, True)))
        else: G = DOBLES[d, t[4]]; P += [{"name": m, "x": x + i, "y": y + j, "dir": k} for m, i, j, k in G[0]]; K += [(x + i, y + j) for i, j in G[1]]; Q += [(x + i, y + j) for m, i, j, _ in G[0] if m != "straight-rail"]; n += 26
    return P, K, Q, S, n
def semaforos(S, largo, libre):
    """Uno cada TRAMO en cada sentido, donde quepan. También el último tramo es más largo que un tren: el que espera ante un cruce no estorba en el anterior."""
    R, ult = [], 0
    for n, a, _ in S:
        if n - ult >= TRAMO and largo - n >= TRAMO and libre(a): R.append(a); ult = n
    ult = largo
    for n, _, b in reversed(S):
        if ult - (n - 2) >= TRAMO and n - 2 >= TRAMO and libre(b): R.append(b); ult = n - 2
    return R

def cruce(c):
    """Cruce de cuatro brazos: por cada entrada se sigue recto o se gira a los dos lados. Mide 34x34."""
    P = []
    for d in PASOS: p = punta(c, d, True, NUDO); h = (d + 8) % 16; P += recta(p, h, NUDO) + curva(_mas(p, gira(0, -2, h)), h, 1)[0] + curva(_mas(p, gira(0, -6, h)), h, -1)[0]
    return P
def hueco_cruce(c, brazos=PASOS):
    """Lo que ocupa, y el sitio que se guarda delante de sus brazos para las líneas que vengan."""
    x, y = c; K = {(x + i, y + j) for i in range(-17, 17) for j in range(-17, 17)}
    for d in brazos: K |= {(math.floor(a), math.floor(b)) for i in range(-8, 8) for j in range(-MEDIO, -17) for a, b in [_mas(c, gira(i + .5, j + .5, d))]}
    return K
def brazo(c, d):
    """Un brazo hacia d: sus dos vías, la entrada con semáforo de cadena y la salida con semáforo normal."""
    o, n = (d + 8) % 16, (MEDIO - NUDO) // 2; sale, entra = punta(c, d, False, NUDO), punta(c, d, True, NUDO); return recta(sale, d, n) + recta(punta(c, d, True), o, n) + [senal(sale, d, False), senal(entra, o, True, True)]
def punta(c, d, llega, m=MEDIO):
    """El punto de la vía derecha en la punta de un brazo, para el que llega al cruce o para el que sale de él."""
    return _mas(c, gira(-2 if llega else 2, -m, d))
def rodea(c, a, b):
    """Puntos de paso de los postes alrededor de un cruce, del brazo a al b: por dentro todo son vías."""
    L = 18; V = [(0, -L), (L, -L), (L, 0), (L, L), (0, L), (-L, L), (-L, 0), (-L, -L)]; i, j = a // 2, b // 2; n = (j - i) % 8; paso, n = (1, n) if n <= 4 else (-1, 8 - n)
    return [_mas(c, V[(i + paso * k) % 8]) for k in range(n + 1)]
def desvio(x, y, s):
    """De la vía única de la estación a la vía doble, con sus semáforos. Devuelve (piezas, punto de la vía derecha al salir)."""
    p = (x, y); E = [{"name": "curved-rail-a", "x": a, "y": b, "dir": (k + s) % 16} for u, v, k in ((0, -2, 2), (2, -8, 10), (0, -2, 0), (-2, -8, 8)) for a, b in [_mas(p, gira(u, v, s))]]
    a, b = _mas(p, gira(2, -10, s)), _mas(p, gira(-2, -10, s)); fa, fb = _mas(a, PASOS[s]), _mas(b, PASOS[s])
    return E + recta(a, s) + recta(b, s) + [senal(fa, s, True), senal(fb, (s + 8) % 16, False)], fa
def caja_anden(x, y, s): X, Y, w, h = caja_estacion(x, y, s); return (X, Y, w + 11, h) if s == 4 else (X - 11, Y, w + 11, h)

class Redes:
    """La parte de Mundo que une varias líneas de tren en una red."""
    def _cruces_red(self): return {n: f for n, f in self.F.items() if f["clase"] == "junction"}
    def _ruta(self, a, b):
        """Puntos de paso entre dos brazos (cruce, dirección) de la red, para llevar los postes."""
        R = self._cruces_red(); hacia = lambda n, k: next(int(d) for d, v in R[n]["usa"].items() if v == k)
        def cadena(n):
            L = [n]
            while R[L[-1]].get("padre"): L.append(R[L[-1]]["padre"])
            return L
        A, B = cadena(a[0]), cadena(b[0]); com = next(n for n in A if n in B); N = A[:A.index(com) + 1] + B[:B.index(com)][::-1]; Q, ent = [], a[1]
        for n, k in zip(N, N[1:] + [None]):
            sal = hacia(n, k) if k else b[1]; Q += rodea(R[n]["centro"], ent, sal)
            if k: ent = hacia(k, n); Q += [tuple(p) for p in (R[k]["pasos"] if R[k].get("padre") == n else R[n]["pasos"][::-1])]
        return Q
    def _vias(self, caja, muros, reserva):
        """Dónde puede una vía doble nueva atravesar en recto otra de la red: ({casilla: dirección de la nueva}, las de los raíles, los centros de esos raíles)."""
        d = self.J('''local A={{%d,%d},{%d,%d}} local o={r={},c={},s={}} for _,e in pairs(game.surfaces.nauvis.find_entities_filtered{type={"straight-rail","half-diagonal-rail","curved-rail-a","curved-rail-b","rail-signal","rail-chain-signal"},area=A}) do local k=e.type=="straight-rail" and o.r or e.type:find("signal") and o.s or o.c k[#k+1]={math.floor(e.position.x),math.floor(e.position.y),e.direction} end rcon.print(helpers.table_to_json(o))''' % tuple(caja))
        P = {(q[1], q[2], q[3]) for n, f in self.F.items() if f.get("red") or f["clase"] == "junction" for q in f["piezas"] if q[0] == "straight-rail" and len(q) > 3}; T = {tuple(q) for q in d["r"] or []}; vale, mal, rail, cen = {}, set(reserva), set(), set()
        cerca = lambda x, y, r: {(x + i, y + j) for i in range(-r, r) for j in range(-r, r)}
        for x, y, _ in d["c"] or []: mal |= cerca(x, y, 5)
        for x, y, _ in d["s"] or []: mal |= cerca(x, y, 5)
        for x, y, k in T:
            par = [(x + a, y + b, k) for a, b in (((4, 0), (-4, 0)) if k == 0 else ((0, 4), (0, -4)))]
            if (x, y, k) not in P or not any(q in T for q in par): mal |= cerca(x, y, 4); continue
            for u in range(-4, 4):
                for i in (-1, 0):
                    q = (x + u, y + i) if k == 0 else (x + i, y + u); n = 4 if k == 0 else 0
                    if vale.setdefault(q, n) != n or q in muros: mal.add(q)
            rail |= cerca(x, y, 1); cen.add((x, y))
        vale = {q: v for q, v in vale.items() if q not in mal}; return vale, rail & set(vale), cen

    def linea_red(self, des, total, item, o, m, L, B, plano, nom, cinta, mueve, fuel):
        """Una línea nueva que usa la red, con los cruces que hagan falta."""
        from .mundo import E, NoSePuede
        fluido = cinta == "pipe"; vagon = "fluid-wagon" if fluido else "cargo-wagon"
        R = self._cruces_red(); H = {n: {"c": tuple(r["centro"]), "libres": [d for d in PASOS if str(d) not in r["usa"]]} for n, r in R.items()}; gasta = set()
        P = [c[:2] for c in L + B] + [h["c"] for h in H.values()]; x0, y0, x1, y1 = self._caja(*P, m=120)
        if (V := [q[1:3] for g in self.F.values() if g.get("red") or g["clase"] == "junction" for q in g["piezas"] if q[0] == "straight-rail"]): u = self._caja(*V, m=60); x0, y0, x1, y1 = min(x0, u[0]), min(y0, u[1]), max(x1, u[2]), max(y1, u[3])      # hasta donde llegan las vías que hay: por allí se puede pasar
        M = self.mapa((x0, y0, x1, y1)); dentro = lambda p: x0 + 8 < p[0] < x1 - 8 and y0 + 8 < p[1] < y1 - 8; llenas = set(M.lleno); muros, lineas_, bajo = self._pasos_de((x0, y0, x1, y1)); reserva = set().union(*(hueco_cruce(h["c"], h["libres"]) for h in H.values()))      # los brazos libres se guardan para las líneas que vengan
        vias, rail, centros = self._vias((x0, y0, x1, y1), muros, reserva); llenas |= reserva; cruza = {**dict.fromkeys(muros), **lineas_, **vias}; malo = self._vetado((x0, y0, x1, y1), vias)
        def choca(c):
            """¿Estorba algo en esa casilla? Lo que se puede atravesar no estorba, y las vías de este mismo plan guardan distancia entre ellas."""
            return c in gasta or c in llenas and c not in (rail if c in vias else cruza) or malo(c)
        fijas = frozenset(llenas); zonas, fallos = [], []      # fallos: (a dónde no se llegó, todo lo que se recorrió)
        def zona(p):
            """En qué zona comunicada del mapa queda la salida de una vía: buscar camino entre dos zonas separadas es tirar el tiempo."""
            q = _mas(p[:2], gira(0, -6, p[2])); q = (q[0] // 2 * 2, q[1] // 2 * 2)
            for i, z in enumerate(zonas):
                if q in z: return i
            z, cola = {q}, [q]
            while cola:
                x, y = cola.pop()
                for n in ((x + 2, y), (x - 2, y), (x, y + 2), (x, y - 2)):
                    if n not in z and dentro(n) and not ((n in fijas and n not in cruza) or malo(n)): z.add(n); cola.append(n)
            zonas.append(z); return len(zonas) - 1
        def une(ini, metas, extra=()):
            """Vía doble desde un punto hasta el mejor brazo libre. metas: {(cruce, brazo): centro}."""
            quedan = {(*punta(c, d, True), d): (n, d) for (n, d), c in metas.items()}; quedan = {k: v for k, v in quedan.items() if zona(k) == zona(ini)}
            sale = lambda p: traza(p, None, lambda c: choca(c) or c in extra, dentro, cruza, 4000, DOBLES)      # un brazo tapado se descubre antes desde el propio brazo que buscándolo por todo el mapa
            quedan = {k: v for k, v in quedan.items() if sale((*punta(metas[v[0], v[1]], v[1], False), v[1]))} if quedan and sale(ini) else {}
            if not quedan: return None
            for _ in range(5):
                delante = {(ini[0] + PASOS[ini[2]][0] * i + a, ini[1] + PASOS[ini[2]][1] * i + b) for i in range(5, 12) for a in range(-6, 7, 2) for b in range(-6, 7, 2)}; F_ = [v for k, v in fallos if set(quedan) <= k]
                if len(F_) >= 4 or any(delante & v for v in F_): return None      # desde aquí se pasa por donde ya se buscó en vano
                v = set(); r = traza(ini, {k: 0 for k in quedan}, lambda c: choca(c) or c in extra, dentro, cruza, 200000, DOBLES, v)
                if not r: fallos.append((set(quedan), {q[:2] for q in v})); return None
                b, C = r; V, K, Q, S, n = piezas(C)
                if n >= TRAMO + 8 and len(set(K)) == len(K): return quedan[b], V, K, Q, semaforos(S, n, lambda s, K=set(K): (q := (math.floor(s["x"]), math.floor(s["y"]))) not in llenas and q not in K and q not in vias), n
                quedan.pop(b)
                if not quedan: return None
        def apunta(K, S=()): gasta.update((x + i, y + j) for x, y in K for i in range(-3, 4) for j in range(-3, 4)); llenas.update(K); llenas.update((math.floor(s["x"]), math.floor(s["y"])) for s in S)
        obras = []      # (clase, piezas, casillas de vía)
        ult = "no free ground for a junction (36x36 tiles) between the two places"; hub = None
        def busca_cruce():
            s = self._libre(M)(llenas); cx, cy = (L[0][0] + B[0][0]) / 2, (L[0][1] + B[0][1]) / 2; C = []
            for x in range(x0 + 40 | 1, x1 - 40, 6):
                for y in range(y0 + 40 | 1, y1 - 40, 6):
                    if s(x - 17, y - 17, 34, 34) or s(x - 8, y - MEDIO, 16, 2 * MEDIO) or s(x - MEDIO, y - 8, 2 * MEDIO, 16): continue
                    k = abs(x - L[0][0]) + abs(y - L[0][1]) + 1.2 * (abs(x - B[0][0]) + abs(y - B[0][1])) + (min(abs(x - h["c"][0]) + abs(y - h["c"][1]) for h in H.values()) if H else 0) + 2 * max(0, 90 - math.dist((x, y), B[0][:2])); C.append((k, x, y))      # lejos de la descarga: allí hará falta sitio
            S = []
            for k, x, y in sorted(C):
                if any(malo(q) for q in ((x + i, y + j) for i in range(-17, 18, 4) for j in range(-17, 18, 4))): continue
                if all(abs(x - a) + abs(y - b) >= 30 for a, b in S): S.append((x, y))
                if len(S) == 4: break
            return S
        def intenta(c, comp=()):
            """El plan entero con un cruce nuevo en c, o sin ella si c es None. comp: los cruces de la red a la que se une."""
            nonlocal ult; llenas0 = set(llenas); gasta.clear(); fallos.clear(); T = {n: dict(H[n], libres=list(H[n]["libres"])) for n in comp}; O = []
            try:
                if c:
                    llenas.update(hueco_cruce(c)); nv = {"c": c, "libres": list(PASOS)}; enlace = None
                    if T:
                        for n, h in sorted(T.items(), key=lambda q: math.dist(q[1]["c"], c)):
                            for d in sorted(h["libres"], key=lambda d: math.dist(punta(h["c"], d, False), c)):
                                r = une((*punta(h["c"], d, False), d), {("nueva", k): c for k in PASOS})
                                if r: enlace = (n, d, r); break
                            if enlace: break
                        if not enlace: ult = "no free way for the double track between the junctions"; return None
                        n, d, r = enlace; T[n]["libres"].remove(d); nv["libres"].remove(r[0][1]); apunta(r[2], r[4]); nv["enlace"] = enlace
                    T["nueva"] = nv; O.append(nv)
                K_ = lambda q: {(X + i, Y + j) for X, Y, w, h in [caja_anden(*q)] for i in range(w) for j in range(h)}; elegidas = []
                for lista, carga in ((L, True), (B, False)):
                    for q in lista:
                        k = K_(q)
                        if k & llenas or any(malo(z) for z in k) or fluido and not sitio_cisterna(M, *q): continue
                        dv, ini = desvio(*q); r = une((*ini, q[2]), {(n, d): h["c"] for n, h in T.items() for d in h["libres"]}, k)
                        if r: break
                    else: ult = "no free way for the double track to a junction: water, cliffs, buildings, nests or other tracks close it"; return None
                    T[r[0][0]]["libres"].remove(r[0][1]); llenas.update(k); apunta(r[2], r[4]); elegidas.append((q, dv, r))
                return O, elegidas, set(llenas)
            finally:
                llenas.clear(); llenas.update(llenas0)
        # primero una red con brazos de sobra; luego ampliarla; luego gastar sus últimos brazos; y si no se llega a ninguna, otra red aparte
        redes = {}
        for n in R: redes.setdefault(self._raiz(n), []).append(n)
        redes = sorted(redes.values(), key=lambda q: min(math.dist(H[n]["c"], L[0][:2]) + math.dist(H[n]["c"], B[0][:2]) for n in q)); hay = lambda q: sum(len(H[n]["libres"]) for n in q); plan = sitios = None
        for modo in ("sobran", "amplia", "apura", "aparte"):
            if modo in ("amplia", "aparte") and sitios is None: sitios = busca_cruce()
            for c, q in {"sobran": [(None, q) for q in redes if hay(q) >= 3], "amplia": [(c, q) for q in redes if hay(q) for c in (sitios or ())[:2]], "apura": [(None, q) for q in redes if hay(q) == 2], "aparte": [(c, ()) for c in sitios or ()]}[modo]:
                plan = intenta(c, q)
                if plan: hub = c; break
            if plan: break
        if not plan: raise NoSePuede(ult)
        O, ((a, da, ra), (b, db, rb)), ocupado = plan; pa, pb = plano(a, True), plano(b, False); ents_r, viasK = [], []
        centro = lambda n: hub if n == "nueva" else H[n]["c"]
        if hub:
            ents_r += cruce(hub)
            if (en := O[0].get("enlace")): n0, d0, r0 = en; ents_r += brazo(centro(n0), d0) + brazo(hub, r0[0][1]) + r0[1] + r0[4]; viasK += r0[2]
        ents_l = da + db + ra[1] + rb[1] + ra[4] + rb[4] + brazo(centro(ra[0][0]), ra[0][1]) + brazo(centro(rb[0][0]), rb[0][1]); viasK += ra[2] + rb[2]
        # postes: de una estación a la otra, rodeando los cruces
        en = O[0].get("enlace") if hub else None
        if hub: self.F["_nueva"] = {"clase": "junction", "centro": list(hub), "padre": en and en[0], "pasos": en[2][3] if en else [], "usa": {str(en[2][0][1]): en[0]} if en else {}}
        if en: self.F[en[0]]["usa"][str(en[1])] = "_nueva"
        try: nn = lambda q: ("_nueva" if q[0] == "nueva" else q[0], q[1]); ruta = ra[3] + self._ruta(nn(ra[0]), nn(rb[0])) + rb[3][::-1]
        finally:
            self.F.pop("_nueva", None)
            if en: self.F[en[0]]["usa"].pop(str(en[1]))
        # caben postes en lo que reservan las estaciones y los cruces, menos donde hay vías o semáforos
        libera = set()
        for q in (a, b): X, Y, w, h = caja_anden(*q); libera |= {(X + i, Y + j) for i in range(w) for j in range(h)}
        for q in (a, b): X, Y, w, h = caja_estacion(*q); libera -= {(X + i, Y + j) for i in range(w) for j in range(h)}
        for c in [h["c"] for h in H.values()] + ([hub] if hub else []): libera |= hueco_cruce(c)
        ruta = self._rellena([a[:2], *ruta, b[:2]]); prohibidas = (ocupado - libera) | set(M.lleno) | set(viasK) | {(math.floor(e["x"]) + i, math.floor(e["y"]) + j) for e in ents_r + ents_l for i in (-2, -1, 0, 1) for j in (-2, -1, 0, 1)}
        postes, cables = self._postes_via(pa["poste"], pb["poste"], ruta, prohibidas, nom)
        if postes is None: raise NoSePuede("no room for the power poles along the track")
        V = [e for e in ents_r + ents_l if e["name"] in RAILES]; enlace = en[2][2] if en else []      # lo que atraviesa la vía entre cruces es del cruce: esa vía sigue ahí cuando se quita la línea
        pr, muro_r, tr = self._cruces(V, enlace, muros, bajo); puertas, muro, tapan = self._cruces(V, [k for k in viasK if k not in set(enlace)], muros, bajo); puertas = [e for e in puertas if e not in pr]; muro = [w for w in muro if w not in muro_r]; tapan |= tr; ents_r += pr; ents = ents_r + ents_l + puertas + pa["ents"] + pb["ents"] + postes
        largo = round(sum(math.dist(p, q) for p, q in zip(ruta, ruta[1:]))); stock = VAGONES * (CISTERNA if fluido else 40 * int(self.L(f'rcon.print(prototypes.item["{item}"].stack_size)'))); brazos = mueve; viaje = 2 * (largo / 35 + 15) / 60
        tope = min(CINTAS.get(cinta, brazos), brazos); uno = stock / (viaje + 2 * stock / max(1, brazos)); nt = 1 if fluido or uno >= min(total, tope) else 2; p = min(total, tope, uno * nt)
        self.paga(self._cuesta(ents) + Counter({"locomotive": 2 * nt, vagon: VAGONES * nt, fuel: 40, **({cinta: math.ceil(1.1 * (abs(o[0] - pa["puerta"][0]) + abs(o[1] - pa["puerta"][1])))} if not fluido else {})}))
        nuevas = {id(e) for e in puertas + pr}; r = self.mod("cabe_todo", ents=[e for e in ents if "signal" not in e["name"] and id(e) not in nuevas and not (e["name"] == "straight-rail" and {(e["x"] + i, e["y"] + j) for i in (-1, 0) for j in (-1, 0)} & tapan)])
        if r["mal"]: raise NoSePuede("the game refuses some pieces of the track around " + ", ".join(f"({x:.0f},{y:.0f})" for x, y in r["mal"][:3]))
        return self._pon_red(des, item, pa, pb, ents_r, ents_l + puertas + pa["ents"] + pb["ents"] + postes, cables, muro, muro_r, hub, O, ra, rb, nt, p, largo, cinta, fuel, viasK, [(e["x"], e["y"]) for e in V if e["name"] == "straight-rail" and (e["x"], e["y"]) in centros], E)
    def _cadenas(self, cortes, ents, pon=True):
        """Donde dos vías se atraviesan, el semáforo que hay antes pasa a ser de cadena: nadie se queda parado encima. pon=False: lo deshace."""
        if not cortes: return {}
        if pon:
            self._cambiadas = []; r = self.mod("semaforos_antes", puntos=[list(c) for c in cortes]); S = list(r["s"] or [])
            if r["faltan"]: from .mundo import NoSePuede; raise NoSePuede("a crossing would have no signal before it")
            if S and hasattr(self, "_paga"): g, prepara, cobra = self._paga({"rail-chain-signal": len(S)}); prepara()
            else: g, cobra = self.paga({"rail-chain-signal": len(S)}) if S else ({}, None)
        else: S, g, cobra = self._cambiadas, {}, None
        if not S: return {}
        a, b = ("rail-signal", "rail-chain-signal") if pon else ("rail-chain-signal", "rail-signal"); H = list(self.mod("cambia_semaforos", s=[list(q) for q in S], nombre=b, paga=not pon)["hechas"] or [])
        if pon and len(H) != len(S): g, cobra = self.paga({"rail-chain-signal": len(H)}) if H else ({}, None)      # solo se paga lo cambiado de verdad
        if cobra: cobra()
        self._cambiadas = H if pon else []; K = {tuple(q[:2]) for q in H}
        for e in ents:
            if e["name"] == a and (e["x"], e["y"]) in K: e["name"] = b
        for f in self.F.values():
            if f.get("red") or f["clase"] == "junction": f["piezas"] = [[b, *q[1:]] if q[0] == a and (q[1], q[2]) in K else q for q in f["piezas"]]
        if pon and len(H) != len(S): from .mundo import NoSePuede; raise NoSePuede("the game refused a chain signal before a crossing")
        return g
    _cambiadas = ()
    @staticmethod
    def _rellena(Q):
        """Puntos cada 2 casillas, también donde la ruta va a saltos."""
        R = []
        for a, b in zip(Q, Q[1:]): n = max(1, round(math.dist(a, b) / 2)); R += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
        return R + [Q[-1]]
    def _raiz(self, n):
        """El primer cruce de la red a la que pertenece un cruce o una línea. Puede haber varias redes que no se tocan."""
        n = self.F[n]["brazos"][0][0] if self.F[n].get("red") else n
        while self.F[n].get("padre"): n = self.F[n]["padre"]
        return n
    def _previsto(self, raiz, *mas):
        """Lo que tiene que haber en esa red entera: raíles, semáforos y trenes."""
        N = [n for n, f in self.F.items() if (f["clase"] == "junction" or f.get("red")) and raiz and self._raiz(n) == raiz]; T = [self.F[n] for n in N] + list(mas); tr = [n for n in N if self.F[n].get("red")]
        return {**{k: sum(f.get(k, 0) for f in T) for k in ("railes", "semaforos", "trenes")}, "cadenas": [q[1:3] for f in T for q in f.get("piezas", ()) if q[0] == "rail-chain-signal"], "paradas": [self.F[n]["parada"] for n in tr], "nombres": tr, "cortes": [c for f in [*self.F.values(), *mas] for c in f.get("cortes", ())]}

    def _pon_red(self, des, item, pa, pb, ents_r, ents_l, cables, muro, muro_r, hub, O, ra, rb, nt, p, largo, cinta, fuel, viasK, cortes, E):
        from .mundo import NoSePuede
        self._cambiadas = []      # lo que cambiara una obra anterior no se deshace con esta
        fluido = cinta == "pipe"; vagon = "fluid-wagon" if fluido else "cargo-wagon"; todas = ents_r + ents_l; cuenta = lambda L: {"railes": sum(e["name"] in RAILES for e in L), "semaforos": sum("signal" in e["name"] for e in L)}
        abre = muro + muro_r; abierto = []
        try: gasto = Counter(self.construye(todas, antes=lambda: (self.mod("desmonta", piezas=[w[:3] for w in abre]), abierto.append(1))) if abre else self.construye(todas))
        except NoSePuede:
            if abierto: self._muro(abre)
            raise
        def quita(por): self.mod("quita_tren", parada=pa["parada"]); self._cadenas(cortes, todas, False); self.mod("desmonta", piezas=self._lista(todas)); self._muro(abre); raise NoSePuede(por + ". Everything new was removed and is back in stock")
        try:
            self._cablea(cables)
            for l in self._minas(des, item, pa): gasto.update(self.construye(l)); todas = todas + l; ents_l = ents_l + l
            gasto.update(self._cadenas(cortes, todas)); g, cobra = self.paga({"locomotive": 2 * nt, vagon: VAGONES * nt}, tope=False); gasto.update(g); cobra()      # el tren, lo último: si algo falla antes, no se ha cobrado
        except NoSePuede as e: quita(str(e))
        base = max([int(k[1:]) for k in self.F] + [int(self.C.d.get("ultima", 0))]) + 1; nh = f"F{base}" if hub else None; n = f"F{base + bool(hub)}"; coches = lambda q: [[vagon if 0 < i <= VAGONES else "locomotive", *t] for i, t in enumerate(q["tren"])]
        une = ra[0][0] if not hub else O[0]["enlace"][0] if O[0].get("enlace") else None
        r = self.mod("tren", red=self._previsto(self._raiz(une) if une else None, {**cuenta(todas), "trenes": 0, "piezas": self._lista(todas), "cortes": [list(c) for c in cortes]}), item=item, fluido=fluido, fuel=fuel, carga={"xy": pa["parada"], "nombre": f"{n} {item} load"}, descarga={"xy": pb["parada"], "nombre": f"{n} {item} unload"}, coches=coches(pa), segundo=coches(pb) if nt > 1 else None, carbon=pa["carbon"], cofres=pa["cofres"] + pb["cofres"], limpia=[list(k) for k in viasK] + [[math.floor(e["x"]) + i, math.floor(e["y"]) + j] for e in todas if e["name"] in RAILES for i in (-1, 0) for j in (-1, 0)])
        if not r["ok"]:
            self.mod("quita_tren", parada=pa["parada"]); quita(f"the safety check of the network failed: {r['mal']}")
        gasto[fuel] += r["fuel"]; suyos = {(e["x"], e["y"]) for e in ents_r if e["name"] == "straight-rail"}; nom = lambda q: nh if q == "nueva" else q; t = ""
        if hub:
            en = O[0].get("enlace"); usa = {str(en[2][0][1]): en[0]} if en else {}
            self.nueva(clase="junction", item="railway", centro=list(hub), usa=usa, padre=en[0] if en else None, pasos=[list(q) for q in en[2][3]] if en else [], conectado=["power"], caja=[hub[0] - 17, hub[1] - 17, hub[0] + 17, hub[1] + 17], piezas=self._lista(ents_r), muro=[list(w) for w in muro_r], cortes=[list(c) for c in cortes if c in suyos], trenes=0, **cuenta(ents_r))
            if en: self.F[en[0]]["usa"][str(en[1])] = nh
            t = f"PLACED: {nh} is a railway junction with four arms {self.donde(nh)}{', joined to ' + en[0] if en else ''}; the next lines will join it by themselves. "
        k = self.nueva(clase="train", red=True, item=item, por_min=p if fluido else round(p), sale={"c": list(pb["puerta"]), "tipo": cinta}, caja=self._caja_de(pb["ents"]), piezas=self._lista(ents_l), parada=pa["parada"], fuel=fuel, carbon=pa["carbon"], cofres=pb["cofres"], origen=" and ".join(des), muro=[list(w) for w in muro], cortes=[list(c) for c in cortes if c not in suyos], brazos=[[nom(ra[0][0]), ra[0][1]], [nom(rb[0][0]), rb[0][1]]], trenes=nt, **cuenta(ents_l), **({"tanques": pb["tanques"]} if fluido else {}))
        for h, d in self.F[k]["brazos"]: self.F[h]["usa"][str(d)] = k
        for d in des: self.F[d]["destino"] = k
        self.guarda()
        return (t + f"PLACED: {k} is a train line for {item} on the shared railway network: it loads the output of {self.F[k]['origen']}{" (a wagon for each)" if len(des) > 1 else ""} and unloads {self.donde(k)}, about {largo} tiles away, with {nt} train{'s' if nt > 1 else ''}. It can carry about {p:.0f}/min. " + self._cuenta_cruces(ents_l + ents_r) + (f"It crosses other tracks of the network at {len(cortes) // 4} places, on the level and with signals. " if cortes else "")
                + f"Trains of different lines share the tracks and cannot collide: one track for each direction, signals, and only one train at a time in a junction; the program checked the whole network in the game. {k} needs power for its {'pumps and fuel arms' if fluido else 'arms'} (its poles also reach the load station, so power {k} first and then {self.F[k]['origen']}). Then use connect to take {item} from {k}: its {'pipe' if fluido else 'belt'} ends at ({pb['puerta'][0]},{pb['puerta'][1]}). Its locomotives and the two chests that refill them hold {r['fuel']} {fuel}; the status warns when it runs low, and feed with \"to\":\"{k}\" fills the chests." + self._aviso_carril), dict(gasto)
