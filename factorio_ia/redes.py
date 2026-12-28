"""Red de trenes: varias líneas comparten vías dobles y rotondas, con semáforos. Las reglas que evitan choques y atascos:
1. Dos vías, una por sentido y siempre por la derecha: nunca hay dos trenes de frente. Los semáforos solo dejan pasar en su sentido.
2. En cada tramo entre semáforos hay un tren como mucho, y los tramos miden más que un tren.
3. En una rotonda entra un tren cada vez: semáforo de cadena a la entrada y normal a la salida, así que solo entra si ya puede salir entero.
4. Cada estación cuelga de su propio brazo, de más de un tren de largo, y tiene cupo para dos: uno en el andén y otro esperando fuera de la rotonda.
5. La red es un árbol cuyas puntas son estaciones con sitio reservado: no puede haber un corro de trenes que se esperen entre ellos.
6. Antes de arrancar se recorre la red entera en el juego: vías, semáforos y trenes tienen que ser justo los previstos."""
import math
from collections import Counter
from .trenes import CASILLAS, GIROS, LARGO, PASOS, RAILES, VAGONES, caja_estacion, estacion, gira, traza

TRAMO, MEDIO = 34, 43      # entre semáforos (un tren mide 27) y del centro de la rotonda a la punta de un brazo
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
    """Uno cada TRAMO en cada sentido, donde quepan."""
    R, ult = [], 0
    for n, a, _ in S:
        if n - ult >= TRAMO and largo - n >= 2 and libre(a): R.append(a); ult = n
    ult = largo
    for n, _, b in reversed(S):
        if ult - (n - 2) >= TRAMO and n - 2 >= 2 and libre(b): R.append(b); ult = n - 2
    return R

def rotonda(c):
    """El anillo: cuatro esquinas y cuatro lados, en sentido contrario al reloj."""
    P = []
    for d in PASOS: p = _mas(c, gira(-15, 28, d)); h = (d + 4) % 16; P += recta(p, h, 15) + curva(_mas(c, gira(15, 28, d)), h, -1)[0]
    return P
def hueco_rotonda(c, brazos=PASOS):
    x, y = c; K = {(x + i, y + j) for i in range(-31, 31) for j in range(-31, 31)}
    for d in brazos: K |= {(math.floor(a), math.floor(b)) for i in range(-18, 18) for j in range(-MEDIO, -30) for a, b in [_mas(c, gira(i + .5, j + .5, d))]}
    return K
def brazo(c, d):
    """Un brazo hacia d: entrada con semáforo de cadena y salida con semáforo normal."""
    o = (d + 8) % 16; sale, entra = _mas(c, gira(2, -MEDIO + 2, d)), _mas(c, gira(-2, -MEDIO + 2, d)); E = curva(_mas(c, gira(15, -28, d)), (d + 12) % 16, 1)[0] + curva(entra, o, 1)[0] + recta(sale, d) + recta(entra, d)
    return E + [senal(_mas(sale, PASOS[d]), d, True), senal(_mas(entra, PASOS[d]), o, False, True)]
def punta(c, d, llega):
    """El punto de la vía derecha en la punta de un brazo, para el que llega a la rotonda o para el que sale de ella."""
    return _mas(c, gira(-2 if llega else 2, -MEDIO, d))
def desvio(x, y, s):
    """De la vía única de la estación a la vía doble, con sus semáforos. Devuelve (piezas, punto de la vía derecha al salir)."""
    p = (x, y); E = [{"name": "curved-rail-a", "x": a, "y": b, "dir": (k + s) % 16} for u, v, k in ((0, -2, 2), (2, -8, 10), (0, -2, 0), (-2, -8, 8)) for a, b in [_mas(p, gira(u, v, s))]]
    a, b = _mas(p, gira(2, -10, s)), _mas(p, gira(-2, -10, s)); fa, fb = _mas(a, PASOS[s]), _mas(b, PASOS[s])
    return E + recta(a, s) + recta(b, s) + [senal(fa, s, True), senal(fb, (s + 8) % 16, False)], fa
def caja_anden(x, y, s): X, Y, w, h = caja_estacion(x, y, s); return (X, Y, w + 11, h) if s == 4 else (X - 11, Y, w + 11, h)

class Redes:
    """La parte de Mundo que une varias líneas de tren en una red."""
    def _rotondas(self): return {n: f for n, f in self.F.items() if f["clase"] == "junction"}
    def _ruta(self, a, b):
        """Puntos de paso entre dos rotondas de la red, para llevar los postes."""
        R = self._rotondas()
        def cadena(n):
            L = [n]
            while R[L[-1]].get("padre"): L.append(R[L[-1]]["padre"])
            return L
        A, B = cadena(a), cadena(b); com = next(n for n in A if n in B); Q = []
        for n in A[:A.index(com)]: Q += [tuple(R[n]["centro"])] + [tuple(p) for p in reversed(R[n]["pasos"])]
        Q.append(tuple(R[com]["centro"]))
        for n in reversed(B[:B.index(com)]): Q += [tuple(p) for p in R[n]["pasos"]] + [tuple(R[n]["centro"])]
        return Q

    def linea_red(self, de, item, o, m, L, B, plano, nom, cinta, brazo_, fuel):
        """Una línea nueva que usa la red, con las rotondas que hagan falta."""
        from .mundo import E, NoSePuede
        f = self.F[de]; R = self._rotondas(); H = {n: {"c": tuple(r["centro"]), "libres": [d for d in PASOS if str(d) not in r["usa"]]} for n, r in R.items()}
        P = [c[:2] for c in L + B] + [h["c"] for h in H.values()]; x0, y0, x1, y1 = self._caja(*P, m=120); M = self.mapa((x0, y0, x1, y1)); malo = self._vetado((x0, y0, x1, y1)); dentro = lambda p: x0 + 8 < p[0] < x1 - 8 and y0 + 8 < p[1] < y1 - 8; llenas = set(M.lleno); muros, lineas_, bajo = self._pasos_de((x0, y0, x1, y1)); cruza = {**dict.fromkeys(muros), **lineas_}
        for h in H.values(): llenas |= hueco_rotonda(h["c"], h["libres"])      # los brazos libres se guardan para las líneas que vengan
        choca = lambda c: c in llenas and c not in cruza or malo(c)
        fijas = frozenset(llenas); zonas = []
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
            """Vía doble desde un punto hasta el mejor brazo libre. metas: {(rotonda, brazo): centro}."""
            quedan = {(*punta(c, d, True), d): (n, d) for (n, d), c in metas.items()}; quedan = {k: v for k, v in quedan.items() if zona(k) == zona(ini)}
            if not quedan: return None
            for _ in range(5):
                r = traza(ini, {k: 0 for k in quedan}, lambda c: choca(c) or c in extra, dentro, cruza, 100000, DOBLES)
                if not r: return None
                b, C = r; V, K, Q, S, n = piezas(C)
                if n >= TRAMO + 8 and len(set(K)) == len(K): return quedan[b], V, K, Q, semaforos(S, n, lambda s: (math.floor(s["x"]), math.floor(s["y"])) not in llenas and (math.floor(s["x"]), math.floor(s["y"])) not in set(K)), n
                quedan.pop(b)
                if not quedan: return None
        def apunta(K, S=()): llenas.update(K); llenas.update((math.floor(s["x"]), math.floor(s["y"])) for s in S)
        obras = []      # (clase, piezas, casillas de vía)
        ult = "no free ground for a roundabout (86x86 tiles) between the two places"; hub = None
        def busca_rotonda():
            s = self._libre(M)(llenas); cx, cy = (L[0][0] + B[0][0]) / 2, (L[0][1] + B[0][1]) / 2; C = []
            for x in range(x0 + 60 | 1, x1 - 60, 6):
                for y in range(y0 + 60 | 1, y1 - 60, 6):
                    if s(x - 31, y - 31, 62, 62) or s(x - 18, y - MEDIO, 36, 2 * MEDIO) or s(x - MEDIO, y - 18, 2 * MEDIO, 36): continue
                    k = abs(x - L[0][0]) + abs(y - L[0][1]) + 1.2 * (abs(x - B[0][0]) + abs(y - B[0][1])) + (min(abs(x - h["c"][0]) + abs(y - h["c"][1]) for h in H.values()) if H else 0) + 2 * max(0, 130 - math.dist((x, y), B[0][:2])); C.append((k, x, y))      # lejos de la descarga: allí hará falta sitio
            S = []
            for k, x, y in sorted(C):
                if any(malo(q) for q in ((x + i, y + j) for i in range(-MEDIO, MEDIO, 6) for j in range(-MEDIO, MEDIO, 6))): continue
                if all(abs(x - a) + abs(y - b) >= 30 for a, b in S): S.append((x, y))
                if len(S) == 4: break
            return S
        def intenta(c, comp=()):
            """El plan entero con una rotonda nueva en c, o sin ella si c es None. comp: las rotondas de la red a la que se une."""
            nonlocal ult; llenas0 = set(llenas); T = {n: dict(H[n], libres=list(H[n]["libres"])) for n in comp}; O = []
            try:
                if c:
                    llenas.update(hueco_rotonda(c)); nv = {"c": c, "libres": list(PASOS)}; enlace = None
                    if T:
                        for n, h in sorted(T.items(), key=lambda q: math.dist(q[1]["c"], c)):
                            for d in sorted(h["libres"], key=lambda d: math.dist(punta(h["c"], d, False), c)):
                                r = une((*punta(h["c"], d, False), d), {("nueva", k): c for k in PASOS})
                                if r: enlace = (n, d, r); break
                            if enlace: break
                        if not enlace: ult = "no free way for the double track between the roundabouts"; return None
                        n, d, r = enlace; T[n]["libres"].remove(d); nv["libres"].remove(r[0][1]); apunta(r[2], r[4]); nv["enlace"] = enlace
                    T["nueva"] = nv; O.append(nv)
                K_ = lambda q: {(X + i, Y + j) for X, Y, w, h in [caja_anden(*q)] for i in range(w) for j in range(h)}; elegidas = []
                for lista, carga in ((L, True), (B, False)):
                    for q in lista:
                        k = K_(q)
                        if k & llenas or any(malo(z) for z in k): continue
                        dv, ini = desvio(*q); r = une((*ini, q[2]), {(n, d): h["c"] for n, h in T.items() for d in h["libres"]}, k)
                        if r: break
                    else: ult = "no free way for the double track to a roundabout: water, cliffs, buildings, nests or other tracks close it"; return None
                    T[r[0][0]]["libres"].remove(r[0][1]); llenas.update(k); apunta(r[2], r[4]); elegidas.append((q, dv, r))
                return O, elegidas, set(llenas)
            finally:
                llenas.clear(); llenas.update(llenas0)
        # primero una red con brazos de sobra; luego ampliarla; luego gastar sus últimos brazos; y si no se llega a ninguna, otra red aparte
        redes = {}
        for n in R: redes.setdefault(self._raiz(n), []).append(n)
        redes = sorted(redes.values(), key=lambda q: min(math.dist(H[n]["c"], L[0][:2]) + math.dist(H[n]["c"], B[0][:2]) for n in q)); hay = lambda q: sum(len(H[n]["libres"]) for n in q); plan = sitios = None
        for modo in ("sobran", "amplia", "apura", "aparte"):
            if modo in ("amplia", "aparte") and sitios is None: sitios = busca_rotonda()
            for c, q in {"sobran": [(None, q) for q in redes if hay(q) >= 3], "amplia": [(c, q) for q in redes if hay(q) for c in (sitios or ())[:2]], "apura": [(None, q) for q in redes if hay(q) == 2], "aparte": [(c, ()) for c in sitios or ()]}[modo]:
                plan = intenta(c, q)
                if plan: hub = c; break
            if plan: break
        if not plan: raise NoSePuede(ult)
        O, ((a, da, ra), (b, db, rb)), ocupado = plan; pa, pb = plano(a, True), plano(b, False); ents_r, viasK = [], []
        centro = lambda n: hub if n == "nueva" else H[n]["c"]
        if hub:
            ents_r += rotonda(hub)
            if (en := O[0].get("enlace")): n0, d0, r0 = en; ents_r += brazo(centro(n0), d0) + brazo(hub, r0[0][1]) + r0[1] + r0[4]; viasK += r0[2]
        ents_l = da + db + ra[1] + rb[1] + ra[4] + rb[4] + brazo(centro(ra[0][0]), ra[0][1]) + brazo(centro(rb[0][0]), rb[0][1]); viasK += ra[2] + rb[2]
        # postes: de una estación a la otra, por dentro de las rotondas
        if hub: self.F["_nueva"] = {"clase": "junction", "centro": list(hub), "padre": O[0]["enlace"][0] if O[0].get("enlace") else None, "pasos": O[0]["enlace"][2][3] if O[0].get("enlace") else [], "usa": {}}
        try: nn = lambda n: "_nueva" if n == "nueva" else n; ruta = ra[3] + self._ruta(nn(ra[0][0]), nn(rb[0][0])) + rb[3][::-1]
        finally: self.F.pop("_nueva", None)
        # caben postes en lo que reservan las estaciones, los brazos usados y el centro de las rotondas, menos donde hay vías o semáforos
        celdas = lambda X, Y, w, h: {(X + i, Y + j) for i in range(w) for j in range(h)}; libera = set(); usados = [ra[0], rb[0]] + ([(O[0]["enlace"][0], O[0]["enlace"][1]), ("nueva", O[0]["enlace"][2][0][1])] if hub and O[0].get("enlace") else [])
        for q in (a, b): libera |= celdas(*caja_anden(*q)) - celdas(*caja_estacion(*q))
        for n, d in usados: libera |= hueco_rotonda(centro(n), [d]) - hueco_rotonda(centro(n), [])
        for c in [h["c"] for h in H.values()] + ([hub] if hub else []): libera |= celdas(c[0] - 24, c[1] - 24, 48, 48)
        ruta = self._rellena([a[:2], *ruta, b[:2]]); prohibidas = (ocupado - libera) | set(M.lleno) | set(viasK) | {(math.floor(e["x"]) + i, math.floor(e["y"]) + j) for e in ents_r + ents_l for i in (-2, -1, 0, 1) for j in (-2, -1, 0, 1)}
        postes, cables = self._postes_via(pa["poste"], pb["poste"], ruta, prohibidas, nom)
        if postes is None: raise NoSePuede("no room for the power poles along the track")
        V = [e for e in ents_r + ents_l if e["name"] in RAILES]; puertas, muro, tapan = self._cruces(V, viasK, muros, bajo); ents = ents_r + ents_l + puertas + pa["ents"] + pb["ents"] + postes
        largo = ra[5] + rb[5] + 2 * MEDIO + 30 * len(self._ruta_n(R, ra[0][0], rb[0][0])); stock = 40 * VAGONES * int(self.L(f'rcon.print(prototypes.item["{item}"].stack_size)')); brazos = len(pa["cofres"]) * (138 if brazo_ == "fast-inserter" else 50); viaje = 2 * (largo / 35 + 15) / 60
        tope = min({"transport-belt": 900, "fast-transport-belt": 1800}.get(cinta, 2700), brazos); uno = stock / (viaje + 2 * stock / max(1, brazos)); nt = 1 if uno >= min(f["por_min"], tope) else 2; p = min(f["por_min"], tope, uno * nt)
        self.paga(self._cuesta(ents) + Counter({"locomotive": 2 * nt, "cargo-wagon": VAGONES * nt, cinta: math.ceil(1.1 * (abs(o[0] - pa["puerta"][0]) + abs(o[1] - pa["puerta"][1])))}))
        nuevas = {id(e) for e in puertas}; r = self.mod("cabe_todo", ents=[e for e in ents if "signal" not in e["name"] and id(e) not in nuevas and not (e["name"] == "straight-rail" and {(e["x"] + i, e["y"] + j) for i in (-1, 0) for j in (-1, 0)} & tapan)])
        if r["mal"]: raise NoSePuede("the game refuses some pieces of the track around " + ", ".join(f"({x:.0f},{y:.0f})" for x, y in r["mal"][:3]))
        return self._pon_red(de, item, pa, pb, ents_r, ents_l + puertas + pa["ents"] + pb["ents"] + postes, cables, muro, hub, O, ra, rb, nt, p, largo, cinta, fuel, viasK, E)
    def _ruta_n(self, R, a, b): return [1] if a == b or "nueva" in (a, b) else [1, 1]
    @staticmethod
    def _rellena(Q):
        """Puntos cada 2 casillas, también donde la ruta va a saltos."""
        R = []
        for a, b in zip(Q, Q[1:]): n = max(1, round(math.dist(a, b) / 2)); R += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
        return R + [Q[-1]]
    def _raiz(self, n):
        """La primera rotonda de la red a la que pertenece una rotonda o una línea. Puede haber varias redes que no se tocan."""
        n = self.F[n]["brazos"][0][0] if self.F[n].get("red") else n
        while self.F[n].get("padre"): n = self.F[n]["padre"]
        return n
    def _previsto(self, raiz, *mas):
        """Lo que tiene que haber en esa red entera: raíles, semáforos y trenes."""
        T = [f for n, f in self.F.items() if (f["clase"] == "junction" or f.get("red")) and raiz and self._raiz(n) == raiz] + list(mas); return {k: sum(f.get(k, 0) for f in T) for k in ("railes", "semaforos", "trenes")}

    def _pon_red(self, de, item, pa, pb, ents_r, ents_l, cables, muro, hub, O, ra, rb, nt, p, largo, cinta, fuel, viasK, E):
        from .mundo import NoSePuede
        f = self.F[de]; todas = ents_r + ents_l; cuenta = lambda L: {"railes": sum(e["name"] in RAILES for e in L), "semaforos": sum("signal" in e["name"] for e in L)}
        if muro: self.mod("desmonta", piezas=[w[:3] for w in muro])
        try: gasto = Counter(self.construye(todas))
        except NoSePuede: self._muro(muro); raise
        def quita(por): self.mod("quita_tren", parada=pa["parada"], solo=True); self.mod("desmonta", piezas=self._lista(todas)); self._muro(muro); raise NoSePuede(por + ". Everything new was removed and is back in stock")
        try:
            self._cablea(cables); l, _ = self.lleva(item, [(pa["puerta"], E)], (tuple(f["sale"]["c"]), E), cinta); gasto.update(self.construye(l)); todas = todas + l; ents_l = ents_l + l
            g, cobra = self.paga({"locomotive": 2 * nt, "cargo-wagon": VAGONES * nt}); gasto.update(g); cobra()
        except NoSePuede as e: quita(str(e))
        base = max([int(k[1:]) for k in self.F] + [int(self.C.d.get("ultima", 0))]) + 1; nh = f"F{base}" if hub else None; n = f"F{base + bool(hub)}"; coches = lambda q: [["cargo-wagon" if 0 < i <= VAGONES else "locomotive", *t] for i, t in enumerate(q["tren"])]
        une = ra[0][0] if not hub else O[0]["enlace"][0] if O[0].get("enlace") else None
        r = self.mod("tren", red=self._previsto(self._raiz(une) if une else None, {**cuenta(todas), "trenes": 0}), item=item, fuel=fuel, carga={"xy": pa["parada"], "nombre": f"{n} {item} load"}, descarga={"xy": pb["parada"], "nombre": f"{n} {item} unload"}, coches=coches(pa), segundo=coches(pb) if nt > 1 else None, carbon=pa["carbon"], cofres=pa["cofres"] + pb["cofres"], limpia=[list(k) for k in viasK] + [[math.floor(e["x"]) + i, math.floor(e["y"]) + j] for e in todas if e["name"] in RAILES for i in (-1, 0) for j in (-1, 0)])
        if not r["ok"]:
            self.mod("quita_tren", parada=pa["parada"], solo=True); quita(f"the safety check of the network failed: {r['mal']}")
        gasto[fuel] += r["fuel"]; nom = lambda q: nh if q == "nueva" else q; t = ""
        if hub:
            en = O[0].get("enlace"); usa = {str(en[2][0][1]): en[0]} if en else {}
            self.nueva(clase="junction", item="railway", centro=list(hub), usa=usa, padre=en[0] if en else None, pasos=[list(q) for q in en[2][3]] if en else [], conectado=["power"], caja=[hub[0] - 31, hub[1] - 31, hub[0] + 31, hub[1] + 31], piezas=self._lista(ents_r), trenes=0, **cuenta(ents_r))
            if en: self.F[en[0]]["usa"][str(en[1])] = nh
            t = f"PLACED: {nh} is a railway roundabout {self.donde(nh)}{', joined to ' + en[0] if en else ''}; the next lines will join it by themselves. "
        k = self.nueva(clase="train", red=True, item=item, por_min=round(p), sale={"c": list(pb["puerta"]), "tipo": cinta}, caja=self._caja_de(pb["ents"]), piezas=self._lista(ents_l), parada=pa["parada"], origen=de, muro=[list(w) for w in muro], brazos=[[nom(ra[0][0]), ra[0][1]], [nom(rb[0][0]), rb[0][1]]], trenes=nt, **cuenta(ents_l))
        for h, d in self.F[k]["brazos"]: self.F[h]["usa"][str(d)] = k
        f["destino"] = k; self.guarda()
        return (t + f"PLACED: {k} is a train line for {item} on the shared railway network: it loads the output of {de} and unloads {self.donde(k)}, about {largo} tiles away, with {nt} train{'s' if nt > 1 else ''}. It can carry about {p:.0f}/min. " + self._cuenta_cruces(ents_l + ents_r)
                + f"Trains of different lines share the tracks and cannot collide: one track for each direction, signals, and only one train at a time in a roundabout; the program checked the whole network in the game. {k} needs power for its arms (its poles also reach {de}, so power {k} first and then {de}). Then use connect to take {item} from {k}: its belt ends at ({pb['puerta'][0]},{pb['puerta'][1]}). Its locomotives and the two chests that refill them hold {r['fuel']} {fuel}; the status warns when it runs low, and feed with \"to\":\"{k}\" fills the chests."), dict(gasto)
