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
CISTERNA, BOMBEO = 50000, 50000 * 60 / 17      # capacidad por vagón y caudal por bomba por minuto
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

def boca_cisterna(x, y, sale): return (x - 31, y + 3) if sale == 4 else (x + 30, y - 4)
def sitio_cisterna(M, x, y, s):
    X, Y, w, h = caja_estacion(x, y, s)
    return not any((i, j) in M.tubos or (i, j) in M.puertos for i in range(X - 1, X + w + 1) for j in range(Y - 1, Y + h + 1))

def puestos_tren(px, py, lejos):
    s = 1 if lejos == 12 else -1; x, y = px + 29 * s, py + 2 * s
    return [(x + (-26 + 7 * k) * s, y, lejos) for k in range(VAGONES + 1)] + [(x - 5 * s, y, (lejos + 8) % 16)]

def estacion(x, y, sale, carga, cinta, brazo, poste, zona, cofre, dos="", divisor=""):
    """Plano de una estación. (x,y): por donde sale la vía, hacia el este (4) o el oeste (12). La cinta va siempre hacia el este. Devuelve piezas, cofres, puestos del tren, puerta de la cinta y caja.
    dos: tipo de una segunda cinta de carga; entonces cada una llena un vagón. divisor: al descargar, mezcla los dos carriles, para que no se quede un vagón lleno si después solo se gasta un carril."""
    g = (lambda a, b: (x + a, y + b)) if sale == 4 else (lambda a, b: (x - a, y - b)); lejos = (sale + 8) % 16
    P = [{"name": "straight-rail", "x": g(-1 - 2 * i, 0)[0], "y": y, "dir": 4} for i in range(LARGO)]; px, py = g(-29, -2); P.append({"name": "train-stop", "x": px, "y": py, "dir": lejos})
    postes = [-22.5, -15.5, -8.5]; C = []; lado = 8 if (sale == 4) == carga else 0      # el brazo mira a donde coge: a la cinta al cargar, al tren al descargar
    for i in (*postes, -1.5): a, b = g(i, 2.5); P.append({"name": poste, "x": a, "y": b, "dir": 0})
    for i in [*range(-22, -16), *range(-15, -9)] if cinta != "pipe" else ():
        i += .5
        if min(abs(i - p) for p in postes) >= zona + .5: continue
        for b in (1.5, 3.5): u, v = g(i, b); P.append({"name": brazo, "x": u, "y": v, "dir": lado})
        u, v = g(i, 2.5); P.append({"name": cofre, "x": u, "y": v, "dir": 0}); C.append([u, v])
    F = []      # en la de carga, un cofre de combustible para cada locomotora: si una se quedara parada en la vía, pararía a todas
    for i in (-24.5, -6.5) if carga else ():
        a, b = g(i, 1.5); P.append({"name": brazo, "x": a, "y": b, "dir": 8 if sale == 4 else 0}); u, v = g(i, 2.5); P.append({"name": cofre, "x": u, "y": v, "dir": 0}); F.append([u, v])
    t = puestos_tren(px, py, lejos)
    r = {"ents": P, "cofres": C, "carbon": F, "tren": t, "caja": caja_estacion(x, y, sale), "parada": [px, py], "poste": g(-1.5, 2.5), "sale": (x, y, sale)}
    if cinta == "pipe":
        # Cada bomba toca la boca norte de su tanque; el tubo une la boca este del primero con la oeste del segundo.
        T = []; d = 0 if (sale == 4) == carga else 8
        for i in (-20.5, -13.5):
            a, b = g(i, 2); P.append({"name": "pump", "x": a, "y": b, "dir": d})
            a, b = g(i + 1, 4.5); P.append({"name": "storage-tank", "x": a, "y": b, "dir": 0}); T.append([a, b])
        for i, j in [(i + .5, 3.5) for i in range(-31, -21)] + [(i + .5, 5.5) for i in range(-18, -14)] + [(-14.5, 4.5), (-14.5, 3.5)]:
            a, b = g(i, j); P.append({"name": "pipe", "x": a, "y": b, "dir": 0})
        return {**r, "puerta": boca_cisterna(x, y, sale), "puerta2": None, "tanques": T}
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
    return {**r, "puerta": puerta, "puerta2": puerta2}
def puestos(zona):
    """Cuántos brazos de una estación alcanza la luz de sus postes."""
    return sum(min(abs(i + .5 - p) for p in (-22.5, -15.5, -8.5)) < zona + .5 for i in [*range(-22, -16), *range(-15, -9)])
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
