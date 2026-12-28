"""Líneas de tren con planos fijos. Las reglas hacen imposible un choque entre trenes:
1. Cada línea tiene su propia vía y un solo tren, con una locomotora en cada punta: va y vuelve sin dar la vuelta.
2. Esa vía no cruza ni toca ninguna otra, ni a sí misma: se deja un margen alrededor de las que ya haya.
3. Solo se usan las piezas de estos planos: recta, curva de 90 grados y estación.
4. Una muralla se cruza solo en recto, y cada trozo de muro que se atraviesa se cambia por una puerta: no queda ningún hueco. Una cinta o un tubo rectos pasan por debajo de la vía.
5. Antes de arrancar se recorre la vía entera en el juego: si hay otro tren, otra vía o una pieza de más, se quita todo."""
import heapq, math
from collections import Counter

# Curva de 90 grados saliendo hacia el norte desde (0,0): piezas (nombre, x, y, dirección), casillas y salida. 1: a la derecha; -1: a la izquierda.
CURVA = {1: ((("curved-rail-a", 0, -2, 2), ("curved-rail-b", 2, -7, 2), ("curved-rail-b", 6, -11, 12), ("curved-rail-a", 11, -13, 12)), (13, -13)),
         -1: ((("curved-rail-a", 0, -2, 0), ("curved-rail-b", -2, -7, 0), ("curved-rail-b", -6, -11, 6), ("curved-rail-a", -11, -13, 6)), (-13, -13))}
_F = {-1: (-1, 0), -2: (-1, 0), -3: (-1, 0), -4: (-1, 1), -5: (0, 1), -6: (0, 2), -7: (1, 2), -8: (1, 3), -9: (2, 4), -10: (3, 5), -11: (4, 7), -12: (5, 9), -13: (7, 12), -14: (9, 12)}      # fila: (primera, última) casilla de la curva a la derecha
CASILLAS = {1: [(x, y) for y, (a, b) in _F.items() for x in range(a, b + 1)]}; CASILLAS[-1] = [(-x - 1, y) for x, y in CASILLAS[1]]
RAILES = {"straight-rail": 1, "curved-rail-a": 3, "curved-rail-b": 3}      # raíles que cuesta cada pieza
VAGONES, LARGO = 2, 15      # vagones del tren y tramos rectos de una estación
BRAZOS = 12      # los que llenan o vacían un tren a la vez
VUELTAS = {"inserter": 51, "fast-inserter": 149, "bulk-inserter": 149}      # viajes por minuto de cada brazo, medidos en el juego con este mismo plano; cada viaje lleva lo que permita la mejora investigada (los normales no pasan de 1575 al coger de una cinta)
CINTAS = {"transport-belt": 900, "fast-transport-belt": 1800, "express-transport-belt": 2700}
PUERTA = {0: 4, 4: 0}      # dirección de la puerta según la de la vía
PASOS = {0: (0, -2), 4: (2, 0), 8: (0, 2), 12: (-2, 0)}

def gira(x, y, d):
    """Punto girado de 'mirando al norte' a la dirección d."""
    for _ in range(d // 4): x, y = -y, x
    return x, y
def casilla(x, y, d): a, b = gira(x + .5, y + .5, d); return math.floor(a), math.floor(b)
GIROS = {(d, l): ([(n, *gira(x, y, d), (k + d) % 16) for n, x, y, k in CURVA[l][0]], [casilla(x, y, d) for x, y in CASILLAS[l]], gira(*CURVA[l][1], d), (d + 4 * l) % 16) for d in PASOS for l in (1, -1)}

def estacion(x, y, sale, carga, cinta, brazo, poste, zona, cofre, dos="", divisor=""):
    """Plano de una estación. (x,y): por donde sale la vía, hacia el este (4) o el oeste (12). La cinta va siempre hacia el este. Devuelve piezas, cofres, puestos del tren, puerta de la cinta y caja.
    dos: tipo de una segunda cinta de carga; entonces cada una llena un vagón. divisor: al descargar, mezcla los dos carriles, para que no se quede un vagón lleno si después solo se gasta un carril."""
    g = (lambda a, b: (x + a, y + b)) if sale == 4 else (lambda a, b: (x - a, y - b)); lejos = (sale + 8) % 16
    P = [{"name": "straight-rail", "x": g(-1 - 2 * i, 0)[0], "y": y, "dir": 4} for i in range(LARGO)]; px, py = g(-29, -2); P.append({"name": "train-stop", "x": px, "y": py, "dir": lejos})
    postes = [-22.5, -15.5, -8.5]; C = []; lado = 8 if (sale == 4) == carga else 0      # el brazo mira a donde coge: a la cinta al cargar, al tren al descargar
    for i in (*postes, -1.5): a, b = g(i, 2.5); P.append({"name": poste, "x": a, "y": b, "dir": 0})
    for i in [*range(-22, -16), *range(-15, -9)]:
        i += .5
        if min(abs(i - p) for p in postes) >= zona + .5: continue
        for b in (1.5, 3.5): u, v = g(i, b); P.append({"name": brazo, "x": u, "y": v, "dir": lado})
        u, v = g(i, 2.5); P.append({"name": cofre, "x": u, "y": v, "dir": 0}); C.append([u, v])
    F = []      # en la de carga, un cofre de combustible para cada locomotora: si una se quedara parada en la vía, pararía a todas
    for i in (-24.5, -6.5) if carga else ():
        a, b = g(i, 1.5); P.append({"name": brazo, "x": a, "y": b, "dir": 8 if sale == 4 else 0}); u, v = g(i, 2.5); P.append({"name": cofre, "x": u, "y": v, "dir": 0}); F.append([u, v])
    B = sorted(g(i + .5, 4.5) for i in range(-26, -6)); puerta = (math.floor(B[0][0]), math.floor(B[0][1])) if carga else (math.floor(B[-1][0]), math.floor(B[-1][1]))
    v = 1 if sale == 4 else -1; fila = B[0][1]; puerta2 = None
    if carga and dos:      # la segunda va por la fila de fuera y entra entre los dos vagones; la primera acaba justo antes
        w = g(-15.5, 0)[0]; puerta2 = (puerta[0], math.floor(fila + v)); sube = 0 if v > 0 else 8
        Q = [(a, b, 4) for a, b in B[1:] if a < w - 1] + [(w - 1, fila, sube)]
        P += [{"name": dos, "x": a, "y": b, "dir": k} for a, b, k in [(a, b + v, 4) for a, b in B[1:] if a < w] + [(w, fila + v, sube)] + [(a, b, 4) for a, b in B if a >= w]]
    elif carga: Q = [(a, b, 4) for a, b in B[1:]]
    else:      # los brazos solo llenan el carril de enfrente: la cinta del primer vagón da la vuelta y entra por el otro carril
        w = min(math.floor(g(i, 0)[0]) for i in (-21.5, -9.5))
        Q = [(w + i + .5, fila, 12) for i in range(6)] + [(w - .5, fila, 8 if v > 0 else 0)] + [(w + i + .5, fila + v, 4) for i in range(-1, 6)] + [(w + 6.5, fila + v, 0 if v > 0 else 8)] + [(a, b, 4) for a, b in B if a > w + 6]
    if divisor and not carga:      # un divisor, y sus dos ramas entran de lado en la salida, una por cada carril
        a, b = B[-1]; P.append({"name": divisor, "x": a + 1, "y": b + v / 2, "dir": 4}); al, de_ = (0, 8) if v > 0 else (8, 0)
        Q += [(a + 2, b, al), (a + 2, b - v, 4), (a + 2, b + v, 4), (a + 3, b - v, de_), (a + 3, b + v, al), (a + 3, b, 4)]; puerta = (puerta[0] + 3, puerta[1])
    P += [{"name": cinta, "x": a, "y": b, "dir": k} for a, b, k in Q]
    t = [(*g(-26, 0), lejos), *((*g(-26 + 7 * (k + 1), 0), lejos) for k in range(VAGONES)), (*g(-5, 0), sale)]
    return {"ents": P, "cofres": C, "carbon": F, "tren": t, "puerta": puerta, "puerta2": puerta2, "caja": caja_estacion(x, y, sale), "parada": [px, py], "poste": g(-1.5, 2.5), "sale": (x, y, sale)}
def caja_estacion(x, y, sale): return (x - 31, y - 4, 32, 10) if sale == 4 else (x - 1, y - 6, 32, 10)

FIN = (-10 ** 9, 0, 0)
def traza(ini, metas, choca, dentro, cruza={}, tope=250000, doble=None, visto=None):
    """Sin metas dice si desde ahí se puede ir a algún sitio: False si es un rincón sin salida. Camino de vía desde la salida de una estación hasta la mejor de varias. metas: {(x, y, salida): coste añadido}. Devuelve (meta, tramos): tramos rectos ('r', x, y, dir) y curvas ('c', x, y, dir, lado); o None."""
    x0, y0, d0 = ini; fin = {(x, y, (s + 8) % 16): ((x, y, s), k) for (x, y, s), k in (metas or {}).items()}; F = [(x, y, k) for (x, y, _), (_, k) in fin.items()]; h = (lambda x, y: 0) if not metas else lambda x, y: min(abs(x - a) + abs(y - b) + k for a, b, k in F)
    cola, de, g = [(h(x0, y0), 0, (x0, y0, d0))], {}, {(x0, y0, d0): 0}; hecho = set()
    while cola and tope:
        f, c, s = heapq.heappop(cola)
        if s == FIN: s = de[FIN]; m = fin[s][0]; P = []; break
        if s in hecho: continue
        hecho.add(s); tope -= 1
        if s in fin and c + fin[s][1] < g.get(FIN, 1e9): g[FIN] = c + fin[s][1]; de[FIN] = s; heapq.heappush(cola, (g[FIN], c, FIN))
        x, y, d = s; dx, dy = PASOS[d]; a, b = x + dx // 2, y + dy // 2; K = ((a - 1, b - 1), (a, b - 1), (a - 1, b), (a, b))
        if doble: u, v = gira(-4, 0, d); K += tuple((p + u, q + v) for p, q in K)
        T = [((x + dx, y + dy, d), 2, ("r", x, y, d), K)]
        for l in (1, -1): _, K, (fx, fy), nd = (doble or GIROS)[d, l]; T.append(((x + fx, y + fy, nd), 60 if doble else 34, ("c", x, y, d, l), [(x + i, y + j) for i, j in K]))      # más cara que lo que mide: pocas curvas
        for n, k, t, K in T:
            if cruza and (z := [cruza[q] for q in K if q in cruza]):
                if t[0] == "c" or any(e not in (None, d % 8) for e in z): continue
                k += 4
            if n in hecho or not dentro(n[:2]) or c + k >= g.get(n, 1e9) or any(map(choca, K)): continue
            g[n] = c + k; de[n] = (s, t); heapq.heappush(cola, (c + k + h(*n[:2]), c + k, n))
    else:
        if visto is not None: visto |= hecho
        return None if metas else not tope
    while s in de: s, t = de[s]; P.append(t)
    return m, P[::-1]
def piezas(camino):
    """(piezas, casillas, puntos de paso) de un camino."""
    P, K, Q = [], [], []
    for t in camino:
        x, y, d = t[1:4]; Q.append((x, y))
        if t[0] == "r": a, b = x + PASOS[d][0] // 2, y + PASOS[d][1] // 2; P.append({"name": "straight-rail", "x": a, "y": b, "dir": d % 8}); K += [(a - 1, b - 1), (a, b - 1), (a - 1, b), (a, b)]
        else: G = GIROS[d, t[4]]; P += [{"name": n, "x": x + i, "y": y + j, "dir": k} for n, i, j, k in G[0]]; K += [(x + i, y + j) for i, j in G[1]]; Q += [(x + i, y + j) for _, i, j, _ in G[0]]
    return P, K, Q

from .redes import Redes      # aquí abajo porque usa los planos de arriba
class Trenes(Redes):
    redes_ = True      # las pruebas lo quitan para probar líneas sueltas
    """La parte de Mundo que pone y vigila las líneas de tren."""
    def _brazo(self, hay, meta, tengo=lambda i: 0):
        """El brazo que llena la cinta (o mueve 'meta' por minuto) con lo investigado: uno que ya haya en el almacén o, si no, el más barato; y si ninguno llega, el que más mueve. Devuelve su nombre y lo que mueve una estación entera por minuto."""
        n, g = map(int, self.L('local f=game.forces.player rcon.print((1+f.inserter_stack_size_bonus).." "..(1+f.bulk_inserter_capacity_bonus))').split())
        L = [(b, min(BRAZOS * v * (g if b == "bulk-inserter" else n), 1550 if b == "inserter" else 9999)) for b, v in VUELTAS.items() if b == "inserter" or hay(b, 2 * BRAZOS)]
        meta = .95 * (CINTAS.get(meta, 2700) if isinstance(meta, str) else meta); B = [q for q in L if q[1] >= meta]
        return next((q for q in B if tengo(q[0]) >= 2 * BRAZOS), B[0]) if B else max(L, key=lambda q: q[1])
    def _orden(self, des, s): return sorted(des, key=lambda d: self.F[d]["sale"]["c"][1], reverse=s != 4)      # la que está más hacia fuera va a la fila de fuera: así sus cintas no se cruzan
    def _minas(self, des, item, pa):
        """Las cintas de las minas a sus entradas de la estación, pensadas a la vez y sin construir nada. Se prueban los dos repartos si las cintas son iguales."""
        from .mundo import E, NoSePuede
        va = lambda d, p, extra=(): self.lleva(item, [(p, E)], (tuple(self.F[d]["sale"]["c"]), E), self.F[d]["sale"]["tipo"], extra=extra)[0]
        if len(des) == 1: return [va(des[0], pa["puerta"])]
        a, b = self._orden(des, pa["sale"][2]); p, q = pa["puerta"], pa["puerta2"]; mal = None; igual = self.F[a]["sale"]["tipo"] == self.F[b]["sale"]["tipo"]
        for d, x, e, y in [(a, p, b, q), (b, q, a, p)] + ([(b, p, a, q), (a, q, b, p)] if igual else []):
            tapa = [{"name": "wooden-chest", "x": y[0] + .5 - i, "y": y[1] + .5, "dir": 0, "id": "reserva"} for i in (0, 1)]      # la entrada de la otra se guarda
            try:
                l = [z for z in va(d, x, tapa) if z.get("id") != "reserva"]; ya = {(z["name"], z["x"], z["y"]) for z in l}
                return [l, [z for z in va(e, y, l) if (z["name"], z["x"], z["y"]) not in ya]]
            except NoSePuede as err: mal = mal or err
        raise mal
    def tren(self, de, cerca=None):
        """Línea nueva: carga donde acaba la cinta de 'de', descarga cerca de 'cerca' (o del centro de la base) y deja una cinta con el material, como la de una fábrica."""
        from .mundo import E, NoSePuede
        des = [de] if isinstance(de, str) else list(dict.fromkeys(de)); de = des[0]
        if len(des) > 2: raise NoSePuede("one line takes the output of one or two constructions, a wagon for each: build another line for the rest; it joins the same network")
        f = self.F[de]; item = f["item"]; R = self.C.d["recetas"]; T = self.mod("materiales"); T = T if isinstance(T, dict) else {}; hay = lambda i, n=1: R.get(i, {}).get("ok") or T.get(i, 0) >= n
        for d in des:
            q = self.F[d]
            if not q["sale"] or q["clase"] not in ("mine", "factory"): raise NoSePuede(f"{d} has no output belt: a train line starts at a mine or a factory of yours")
            if q.get("destino") or "labs" in q["conectado"]: raise NoSePuede(f"the output of {d} already goes to {q.get('destino') or 'the labs'}; a train line needs a mine or factory whose output is still free")
            if q["item"] != item: raise NoSePuede(f"{de} makes {item} and {d} makes {q['item']}: a train line carries a single material. Build one line for each")
        if (b := [i for i in ("rail", "locomotive", "cargo-wagon", "train-stop") if not hay(i)]): raise NoSePuede("trains cannot be made yet:" + "".join(f" {i}{self._bloqueado(i)}" for i in b))
        fuel = next((i for i in ("coal", "solid-fuel", "rocket-fuel", "wood") if T.get(i, 0) >= 40), None)
        if not fuel: raise NoSePuede("the locomotives need fuel: have at least 40 coal in stock")
        o = tuple(f["sale"]["c"]); q = self.F[cerca]["caja"] if cerca else None; m = ((q[0] + q[2]) // 2, (q[1] + q[3]) // 2) if q else tuple(self.centro()); recto = abs(o[0] - m[0]) + abs(o[1] - m[1])
        if recto < 150: raise NoSePuede(f"the output of {de} is only {recto} tiles from there: a belt with connect is simpler and cheaper. Trains are for more than 150 tiles")
        if len(des) > 1 and (l := sum(abs(a - b) for a, b in zip(self.F[des[1]]["sale"]["c"], o))) > 150: raise NoSePuede(f"the outputs of {de} and {des[1]} are {l} tiles apart: one station cannot take both. Build one line for each")
        total = sum(min(self.F[d]["por_min"], CINTAS.get(self.F[d]["sale"]["tipo"], 2700)) for d in des); tipos = [self.F[d]["sale"]["tipo"] for d in des]
        # la cinta de descarga lleva lo de todas las minas, si ya hay una que llegue
        sal = max(tipos, key=CINTAS.get); sal = sal if CINTAS[sal] >= total else next((c for c in CINTAS if CINTAS[c] >= total and hay(c, 80)), max([c for c in CINTAS if c == sal or hay(c, 80)], key=CINTAS.get)); div = {"transport-belt": "splitter"}.get(sal, sal.replace("transport-belt", "splitter")); div = div if T.get(div, 0) or hay(div) and not any(q > 0 for q in self.cuentas({div: 1}, fundir=True, forzar=False, todo=True)[3].values()) else ""
        self._aviso_carril = "" if div else " There was no splitter for its unload belt, so if only one lane of that belt is used, one wagon stays full: use both lanes."
        nom, _, zona = self.poste(); brazo, mueve = self._brazo(hay, max(CINTAS[sal], sum(CINTAS[c] for c in tipos)), lambda i: T.get(i, 0)); cofre = "steel-chest" if hay("steel-chest", 24) else "iron-chest"; cinta = sal; tipo_ = lambda c, i: self.F[self._orden(des, c[2])[i]]["sale"]["tipo"]; plano = lambda c, carga: estacion(*c, carga, tipo_(c, 0) if carga else sal, brazo, nom, zona, cofre, tipo_(c, 1) if carga and len(des) > 1 else "", div)
        # sitio para las dos estaciones: la de carga, cuanto más cerca de la cinta, mejor
        salidas = [self.F[d]["sale"]["c"] for d in des]; M = self.mapa((o[0] - 90, o[1] - 70, o[0] + 90, o[1] + 70)); lleno = self._libre(M)(M.lleno); A = []
        for x in range(o[0] - 58 & ~1, o[0] + 60, 2):
            for y in range((o[1] - 50) | 1, o[1] + 50, 2):
                for s in (4, 12):
                    X, Y, w, h = caja_estacion(x, y, s)
                    if lleno(X, Y, w, h): continue
                    p = (x - 26, y + 4) if s == 4 else (x + 6, y - 5)
                    if len(des) > 1 and max(q[0] for q in salidas) > p[0] - 8: continue      # dos cintas necesitan sitio para llegar por la izquierda
                    A.append((max(abs(p[0] - q[0]) + abs(p[1] - q[1]) for q in salidas) + (0 if p[0] > o[0] else 30) + abs(x - m[0]) * .3 + abs(y - m[1]) * .3, (x, y, s)))
        B = [((c[0] + 33) & ~1, (c[1] + 4) | 1, 4) for c in self.sitios(34, 12, [m], izq=0)[:40]]; B += [(x - 30, y, 12) for x, y, _ in B]; B.sort(key=lambda c: abs(c[0] - m[0]) + abs(c[1] - m[1]) + .5 * (abs(c[0] - o[0]) + abs(c[1] - o[1])))
        # si el sitio libre queda tan lejos como la propia mina, el tren no ahorra nada
        cerca_ = [abs(c[0] - m[0]) + abs(c[1] - m[1]) for c in B]; B = [c for c, l in zip(B, cerca_) if recto - l >= 90][:24]
        if cerca_ and not B: raise NoSePuede(f"the nearest free ground for a station (32x10 tiles) is {min(cerca_)} tiles from there, so a train would save almost nothing: use connect")
        if not A: raise NoSePuede(f"no free ground of 32x10 tiles for a station near the output of {de}")
        if not B: raise NoSePuede("no free ground of 32x10 tiles for a station there")
        L = []
        for _, c in sorted(A):
            if all(abs(c[0] - k[0]) + abs(c[1] - k[1]) > 12 or c[2] != k[2] for k in L): L.append(c)
            if len(L) == 8: break
        # todas comparten red desde la primera: una red en árbol nunca parte el mapa en dos. Si no hay sitio o material, va suelta
        red = ""
        if self.redes_:
            try: return self.linea_red(des, total, item, o, m, L, B, plano, nom, cinta, mueve, fuel)
            except NoSePuede as e: red = f" It has its own separate track, because it could not join a shared network: {e}."
        L = L[:4]
        x0, y0, x1, y1 = self._caja(*[c[:2] for c in L + B], m=90); M = self.mapa((x0, y0, x1, y1)); malo = self._vetado((x0, y0, x1, y1)); ult = "no free way for the track between the two places: water, cliffs, buildings, nests or other tracks close it"
        dentro = lambda p: x0 + 2 < p[0] < x1 - 2 and y0 + 2 < p[1] < y1 - 2; llenas = set(M.lleno)
        muros, lineas_, bajo = self._pasos_de((x0, y0, x1, y1)); cruza = {**dict.fromkeys(muros), **lineas_}
        def hueco(c, borde=1): X, Y, w, h = caja_estacion(*c); return {(X + i, Y + j) for i in range(-borde, w + borde) for j in range(-borde, h + borde)}
        boca = lambda c: {(c[0] + (i if c[2] == 4 else -1 - i), c[1] + j) for i in (0, 1) for j in (-1, 0)}
        metas = {b: 1.5 * (abs(b[0] - m[0]) + abs(b[1] - m[1])) for b in B if not hueco(b, 0) & llenas and not any(malo(k) for k in hueco(b, 0))}      # cuanto más cerca del destino, mejor
        for a in L:
            Ka = hueco(a) - boca(a); quedan = dict(metas)
            if any(malo(k) for k in Ka): continue
            for _ in range(8):      # si el juego rechaza alguna pieza, se rodea ese punto
                r = traza(a, {b: k for b, k in quedan.items() if not hueco(b, 0) & Ka}, lambda c: c in llenas and c not in cruza or c in Ka or malo(c), dentro, cruza)
                if not r: break
                b, C = r; K = Ka | (hueco(b) - boca(b))
                V, casillas, pasos = piezas(C)
                if K & set(casillas): quedan.pop(b); continue      # el camino pasa por encima de la propia estación
                if len(set(casillas)) < len(casillas): ult = "the only track found crosses itself"; quedan.pop(b); continue
                pa, pb = plano(a, True), plano(b, False); lineas, cables = self._postes_via(pa["poste"], pb["poste"], pasos, llenas | set(casillas) | K | {(i + u, j + v) for i, j in casillas for u in (-1, 0, 1) for v in (-1, 0, 1)}, nom)
                if lineas is None: ult = "no room for the power poles along the track"; quedan.pop(b); continue
                puertas, muro, tapan = self._cruces(V, casillas, muros, bajo)
                ents = V + puertas + pa["ents"] + pb["ents"] + lineas; largo = 2 * len(C) + 18 * sum(t[0] == "c" for t in C)
                self.paga(Counter(self._cuesta(ents)) + Counter({"locomotive": 2, "cargo-wagon": VAGONES, cinta: math.ceil(1.1 * (abs(o[0] - pa["puerta"][0]) + abs(o[1] - pa["puerta"][1])))}))      # la cuenta entera antes de tocar nada
                r = self.mod("cabe_todo", ents=[e for e in ents if e not in puertas and not (e["name"] == "straight-rail" and {(e["x"] + i, e["y"] + j) for i in (-1, 0) for j in (-1, 0)} & tapan)])
                if r["mal"]: llenas |= {(math.floor(i) + u, math.floor(j) + v) for i, j in r["mal"] for u in (-1, 0) for v in (-1, 0)}; ult = "the game refuses some pieces of the track"; continue
                t, g = self._pon_tren(des, total, item, pa, pb, ents, cables, casillas, largo, cinta, mueve, fuel, E, muro); return t + red, g
        raise NoSePuede(ult)

    def _pon_tren(self, des, total, item, pa, pb, ents, cables, casillas, largo, cinta, mueve, fuel, E, muro=()):
        from .mundo import NoSePuede
        todas = list(ents)
        if muro: self.mod("desmonta", piezas=[w[:3] for w in muro])
        try: gasto = Counter(self.construye(ents))
        except NoSePuede: self._muro(muro); raise
        def quita(por): self.mod("quita_tren", parada=pa["parada"]); self.mod("desmonta", piezas=self._lista(todas)); self._muro(muro); raise NoSePuede(por + ". Everything was removed and is back in stock")
        try:
            self._cablea(cables)
            for l in self._minas(des, item, pa): gasto.update(self.construye(l)); todas += l
            c = {"locomotive": 2, "cargo-wagon": VAGONES}; g, cobra = self.paga(c); gasto.update(g); cobra()
        except NoSePuede as e: quita(str(e))
        n = f"F{max([int(k[1:]) for k in self.F] + [int(self.C.d.get('ultima', 0))]) + 1}"
        r = self.mod("tren", item=item, fuel=fuel, carga={"xy": pa["parada"], "nombre": f"{n} {item} load"}, descarga={"xy": pb["parada"], "nombre": f"{n} {item} unload"}, coches=[["cargo-wagon" if 0 < i <= VAGONES else "locomotive", *t] for i, t in enumerate(pa["tren"])], carbon=pa["carbon"], cofres=pa["cofres"] + pb["cofres"], limpia=[list(k) for k in casillas], railes=sum(e["name"] in RAILES for e in ents))
        if not r["ok"]:
            self.mod("cobra", q={}); quita(f"the safety check of the track failed: {r['mal']}")
        gasto[fuel] += r["fuel"]; stock = r["pila"] * r["huecos"] * VAGONES; brazos = mueve
        # un viaje: ida y vuelta a unos 40 por segundo, con arranque y frenada, y lo que tardan los brazos en llenar y vaciar
        viaje = 2 * (largo / 40 + 12) / 60; cap = min(CINTAS.get(cinta, 2700), brazos, stock / (viaje + 2 * stock / max(1, brazos))); p = min(total, cap)
        k = self.nueva(clase="train", item=item, por_min=round(p), sale={"c": list(pb["puerta"]), "tipo": cinta}, caja=self._caja_de(pb["ents"]), piezas=self._lista(todas), parada=pa["parada"], origen=" and ".join(des), muro=[list(w) for w in muro])
        for d in des: self.F[d]["destino"] = k
        self.guarda()
        return (f"PLACED: {k} is a train line for {item}: it loads the output of {self.F[k]['origen']}{" (a wagon for each)" if len(des) > 1 else ""} and unloads {self.donde(k)}, {largo} tiles of its own track with one train ({VAGONES} wagons, a locomotive at each end). It can carry about {p:.0f}/min. "
                + self._cuenta_cruces(ents) + f"No collision is possible: no other train or track touches this one, and the program checked the whole track in the game. {k} needs power for its arms (its poles also reach the load station, so power {k} first and then {self.F[k]['origen']}). Then use connect to take {item} from {k}: its belt ends at ({pb['puerta'][0]},{pb['puerta'][1]}). "
                f"Its locomotives and the two chests that refill them hold {r['fuel']} {fuel}; the status warns when it runs low, and feed with \"to\":\"{k}\" fills the chests." + self._aviso_carril), dict(gasto)

    @staticmethod
    def _cuenta_cruces(ents):
        p, b = sum(e["name"] == "gate" for e in ents), sum(e.get("boca") == "input" or e["name"] == "pipe-to-ground" and e["dir"] in (0, 12) for e in ents)
        return (f"It crosses the wall of the base through {p} gates, which open only when the train or a player comes, so the wall stays closed. " if p else "") + (f"It passes over {b} belts or pipes of the base, which now go underground at that point and keep working. " if b else "")
    def _pasos_de(self, caja):
        """Muros, y cintas y tubos rectos: lo que una vía puede atravesar."""
        muros = {tuple(w[:2]): w[2:] for w in self.J('''local o={} for _,e in pairs(game.surfaces.nauvis.find_entities_filtered{force="player",type={"wall","gate"},area={{%d,%d},{%d,%d}}}) do o[#o+1]={math.floor(e.position.x),math.floor(e.position.y),e.name,e.direction} end rcon.print(helpers.table_to_json(o))''' % tuple(caja)) or []} if self.C.d["recetas"].get("gate", {}).get("ok") or self.mod("materiales").get("gate", 0) >= 40 else {}
        return (muros, *self._cruzables(caja))
    @staticmethod
    def _cruces(V, casillas, muros, bajo):
        """(puertas y tramos subterráneos que hay que poner, lo que se quita, casillas tapadas ahora)."""
        dv = {(e["x"] + i, e["y"] + j): e["dir"] for e in V if e["name"] == "straight-rail" for i in (-1, 0) for j in (-1, 0)}; paso = [c for c in casillas if c in muros]; tapan = set(paso)
        puertas = [{"name": "gate", "x": x + .5, "y": y + .5, "dir": PUERTA[dv[x, y]]} for x, y in paso]; muro = [[muros[c][0], c[0] + .5, c[1] + .5, muros[c][1]] for c in paso]
        for c in casillas:
            if c in bajo and c not in muros: tapan.add(c); q = bajo[c]; puertas += [e for e in q[0] if e not in puertas]; muro += [e for e in q[1] if e not in muro]
        return puertas, muro, tapan
    def _cruzables(self, caja):
        """Cintas y tubos rectos que pueden pasar por debajo de una vía: ({casilla: dirección de la vía que la cruza}, {casilla: (tramos subterráneos, lo que se quita)})."""
        from .unir import SALTO
        d = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local A={{%d,%d},{%d,%d}} local fl=math.floor local o={b={},t={},m={}}
         for _,b in pairs(s.find_entities_filtered{force=f,type="transport-belt",area=A}) do if b.belt_shape=="straight" and #b.belt_neighbours.inputs==1 then o.b[#o.b+1]={fl(b.position.x),fl(b.position.y),b.direction,b.name} end end
         for _,p in pairs(s.find_entities_filtered{force=f,type="pipe",area=A}) do local v,n=0,0 for _,k in pairs(p.get_fluid_box_pipe_connections(1)) do if k.target then n=n+1 if math.abs(k.target_position.x-p.position.x)<.5 then v=v+1 end end end if n==2 and v~=1 then o.t[#o.t+1]={fl(p.position.x),fl(p.position.y),v==2 and 0 or 4,p.name} end end
         for _,i in pairs(s.find_entities_filtered{force=f,type="inserter",area=A}) do for _,c in pairs{i.pickup_position,i.drop_position} do o.m[#o.m+1]={fl(c.x),fl(c.y)} end end rcon.print(helpers.table_to_json(o))''' % tuple(caja))
        T = self.mod("materiales"); T = T if isinstance(T, dict) else {}; hay = lambda i: self.C.d["recetas"].get(i, {}).get("ok") or T.get(i, 0) >= 8
        M = {tuple(c) for c in d["m"] or []}; ejes, bajo = {}, {}
        for L, tubo in ((d["b"] or [], False), (d["t"] or [], True)):
            G = {(x, y): (k, n) for x, y, k, n in L}
            for (x, y), (k, n) in G.items():
                u = "pipe-to-ground" if tubo else n.replace("transport-belt", "underground-belt")
                if (tubo and n != "pipe") or (not tubo and n not in SALTO) or not hay(u): continue
                este = k % 8 == 4; v = x if este else y; X = v if v % 2 else v + 1; P = [(X + i, y) if este else (x, X + i) for i in (-2, -1, 0, 1)]      # la vía ocupa las dos del medio
                if any(G.get(p) != (k, n) for p in P) or M & set(P): continue
                a, b = P[0], P[3]; pon = lambda c, d_, **q: {"name": u, "x": c[0] + .5, "y": c[1] + .5, "dir": d_, **q}
                if tubo: E_ = [pon(a, 12 if este else 0), pon(b, 4 if este else 8)]
                else: E_ = [pon(a, k, boca="input" if k in (4, 8) else "output"), pon(b, k, boca="output" if k in (4, 8) else "input")]
                ejes[x, y] = 0 if este else 4; bajo[x, y] = (E_, [[n, p[0] + .5, p[1] + .5, k if not tubo else 0] for p in P])
        return ejes, bajo
    def _muro(self, muro):
        """Vuelve a poner el trozo de muralla que quitó una línea."""
        if muro: self.construye([{"name": n, "x": x, "y": y, "dir": d} for n, x, y, d in muro])
    @staticmethod
    def _cuesta(ents):
        c = Counter()
        for e in ents: c["rail" if e["name"] in RAILES else e["name"]] += RAILES.get(e["name"], 1)
        return c
    def _vetado(self, caja, salvo=()):
        """Casillas por las que no debe pasar una vía aunque estén libres: sin explorar, cerca de un nido o pegadas a otra vía."""
        d = self.J('''local todo=remote.call("companero_ia","explorado") local s,f=game.surfaces.nauvis,game.forces.player local A={{%d,%d},{%d,%d}} local o={x={},n={},v={}}
         for x=math.floor(A[1][1]/32),math.floor(A[2][1]/32) do for y=math.floor(A[1][2]/32),math.floor(A[2][2]/32) do if not s.is_chunk_generated({x,y}) or not (todo or f.is_chunk_charted(s,{x,y})) then o.x[#o.x+1]={x,y} end end end
         for _,e in pairs(s.find_entities_filtered{type={"unit-spawner","turret"},force="enemy",area=A}) do o.n[#o.n+1]={math.floor(e.position.x/8),math.floor(e.position.y/8)} end
         for _,e in pairs(s.find_entities_filtered{type={"straight-rail","half-diagonal-rail","curved-rail-a","curved-rail-b","legacy-straight-rail","legacy-curved-rail","rail-ramp"},area=A}) do o.v[#o.v+1]={math.floor(e.position.x),math.floor(e.position.y),e.type:find("curved") and 5 or 4} end rcon.print(helpers.table_to_json(o))''' % tuple(caja))
        X = {tuple(c) for c in d["x"] or []}; N = {(a + i, b + j) for a, b in d["n"] or [] for i in range(-5, 6) for j in range(-5, 6)}; V = {(a + i, b + j) for a, b, r in d["v"] or [] for i in range(-r, r) for j in range(-r, r)} - set(salvo)
        return lambda c: (c[0] // 32, c[1] // 32) in X or (c[0] // 8, c[1] // 8) in N or c in V
    def _postes_via(self, a, b, pasos, llenas, nom):
        """Postes al lado de la vía que unen las dos estaciones: (piezas, cables), o (None, None) si no caben."""
        T = self.mod("materiales"); T = T if isinstance(T, dict) else {}; grande = self.C.d["recetas"].get("big-electric-pole", {}).get("ok") or T.get("big-electric-pole", 0) >= len(pasos) // 12 + 4
        d = self.J('''local o={} for _,n in pairs{"big-electric-pole","%s"} do o[n]=prototypes.entity[n].get_max_wire_distance() end rcon.print(helpers.table_to_json(o))''' % nom); tipos = [(n, d[n], k) for n, k in ((("big-electric-pole", 2),) if grande else ()) + ((nom, 1),)]
        act, al, i, P, W, usadas = a, d[nom], 0, [], [], set(); fin = len(pasos) - 1; mira = [(u, v) for u in range(-7, 8) for v in range(-7, 8) if 2 <= max(abs(u), abs(v))]; mira.sort(key=lambda q: abs(q[0]) + abs(q[1]))
        for _ in range(400):
            if math.dist(act, b) <= min(al, d[nom]) - .2: W.append([*act, *b]); return P, W
            mejor = None
            for n, la, k in tipos:
                r = min(al, la) - .2
                for j in range(min(fin, i + int(r) // 2 + 6), i - 1, -1):
                    for u, v in mira:
                        x, y = int(pasos[j][0]) + u, int(pasos[j][1]) + v; c = (x + k / 2, y + k / 2)
                        if math.dist(act, c) > r or any((x + p, y + q) in llenas or (x + p, y + q) in usadas for p in range(k) for q in range(k)): continue
                        m = (j, -math.dist(c, b)); 
                        if not mejor or m > mejor[0]: mejor = (m, c, n, la, k, j, (x, y))
                        break
                    if mejor and mejor[0][0] >= j: break
            if not mejor or mejor[5] <= i and math.dist(mejor[1], b) >= math.dist(act, b) - .5: return None, None
            _, c, n, la, k, i, (x, y) = mejor; W.append([*act, *c]); P.append({"name": n, "x": c[0], "y": c[1], "dir": 0}); usadas |= {(x + p, y + q) for p in range(k) for q in range(k)}; act, al = c, la
        return None, None
    def revisa_tren(self, n):
        """Cómo va la línea: (texto para el estado, problema o "")."""
        f = self.F[n]; r = self.mod("revisa_tren", parada=f["parada"], **({"red": self._previsto(self._raiz(n))} if f.get("red") else {})); o = f.get("origen")
        if r.get("mal"): return r["mal"], r["mal"]
        t = f"train {r['estado']}, carrying {r['lleva']} {f['item']}; {r['descargado']} waiting in the unloading chests; fuel left: {r['fuel']} in the locomotives, {r['reserva']} in the two chests that refill them"
        if f.get("red") and r["roto"]: return t, f"DANGER of collision: the shared network is not as the program built it ({r['roto']}). The program stopped its trains; put it back or dismantle this line"
        if not f.get("red") and (r["trenes"] > 1 or r["ajenas"]): return t, "DANGER of collision: another train or another track was joined to this line. The program stopped its train; remove what was joined"
        return t, (f"its fuel chests are almost empty; without fuel its trains stay in the station: feed coal to {n}" if r["reserva"] < 40 else "a locomotive is almost out of fuel: feed it coal") if r["poco"] or r["reserva"] < 40 else "the train finds no path: its track is broken" if r["estado"] == "no_path" else f"{' and '.join(ya)} no longer exists, so {'nothing loads the train' if len(ya) == len(o.split(' and ')) else 'one of its wagons gets nothing'}" if o and (ya := [d for d in o.split(" and ") if d not in self.F]) else ""
