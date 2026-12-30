"""Une varias fábricas ya diseñadas: las apila y lleva cada producto de la que lo hace a las que lo usan, con cintas, divisores, subterráneas y tubos."""
import heapq, math, time
from .sandbox import CINTAS, MAQUINAS, compilar, simular

N, E, S, O = 0, 4, 8, 12
PASO = {N: (0, -1), E: (1, 0), S: (0, 1), O: (-1, 0)}
SALTO = {"transport-belt": 5, "fast-transport-belt": 7, "express-transport-belt": 9}      # de boca a boca
SALTO_TUBO = 10

class NoSeUne(Exception): pass

def _casillas(e):
    w = 2 if e["name"] == "electric-energy-interface" else MAQUINAS.get(e["name"], 1)
    return [(math.floor(e["x"] - w / 2 + a + 1e-6), math.floor(e["y"] - w / 2 + b + 1e-6)) for a in range(w) for b in range(w)]

class Plano:
    def __init__(self):
        self.ents, self.lleno, self.tubos, self.tramos, self.limites = [], set(), {}, set(), None      # tubos: casilla -> red; tramos: (eje, casilla) ya usados bajo tierra
        self.tubo_bajo = set()
    def pon(self, e, casillas=None):
        self.ents.append(e); self.lleno.update(casillas or _casillas(e))
    def dentro(self, c): x0, y0, x1, y1 = self.limites; return x0 <= c[0] <= x1 and y0 <= c[1] <= y1

    def cinta(self, desde, dire, meta, dir_meta, tipo, nom, tope=None):
        """Traza una cinta: sale de la casilla 'desde' mirando a 'dire' y su última pieza está en 'meta' mirando a 'dir_meta'. tope: casillas repasadas antes de rendirse (cada paso repasa todo su camino)."""
        salto, nombre = 0 if tipo in getattr(self, "sin_salto", ()) else SALTO[tipo], tipo.replace("transport-belt", "underground-belt")
        h = lambda c: abs(c[0] - meta[0]) + abs(c[1] - meta[1]); agua = getattr(self, "relleno", ())
        libre = lambda c: self.dentro(c) and (c not in self.lleno or c == meta)
        cola, coste, de, k, hecho = [(h(desde), 0, desde, dire, 0)], {(desde, dire): 0}, {}, 0, 0
        while cola:
            _, g, c, d, _ = heapq.heappop(cola)
            if c == meta and d == dir_meta: break
            if g > coste[c, d] or c == meta: continue
            dx, dy = PASO[d]; n = (c[0] + dx, c[1] + dy); ops = []
            if libre(n):
                ops = [(n, d2, 1 + (d2 != d) * .6 + (8 if n in agua else 0), None) for d2 in PASO if d2 != (d + 8) % 16 and (n != meta or d2 == dir_meta)]
                if n != meta:
                    for j in range(2, salto + 1):
                        s = (n[0] + dx * j, n[1] + dy * j); eje = d % 8
                        if any((eje, (n[0] + dx * i, n[1] + dy * i)) in self.tramos for i in range(j + 1)): break
                        if libre(s) and (s != meta or d == dir_meta): ops.append((s, d, 5 + j * .5 + 8 * ((n in agua) + (s in agua)), (n, s)))
            mias, bajo_mio, z = {desde}, set(), (c, d)                  # por dónde ha pasado ya este camino: no puede pisarse a sí mismo
            while z in de:
                mias.add(z[0]); a0, a1, b = de[z]
                if b: mias.update(b); (ax, ay), (bx, by) = sorted(b); bajo_mio.update((a1 % 8, (x, y)) for x in range(ax, bx + 1) for y in range(ay, by + 1))
                z = (a0, a1)
            hecho += len(mias)
            if tope and hecho > tope: raise NoSeUne(nom)
            for c2, d2, q, bajo in ops:
                if c2 in mias or bajo and (mias & set(bajo) or any((d % 8, x) in bajo_mio for x in bajo)): continue
                if g + q < coste.get((c2, d2), 1e9):
                    coste[c2, d2] = g + q; de[c2, d2] = (c, d, bajo); k += 1; heapq.heappush(cola, (g + q + h(c2), g + q, c2, d2, k))
        else: raise NoSeUne(nom)
        st = (meta, dir_meta)
        while st in de:
            c, d, bajo = de[st]
            if bajo:
                for z, boca in zip(bajo, ("input", "output")): self.pon({"name": nombre, "x": z[0] + .5, "y": z[1] + .5, "dir": d, "boca": boca, "id": nom})
                (ax, ay), (bx, by) = sorted(bajo); self.tramos.update((d % 8, (x, y)) for x in range(ax, bx + 1) for y in range(ay, by + 1))
            else: self.pon({"name": tipo, "x": st[0][0] + .5, "y": st[0][1] + .5, "dir": st[1], "id": nom})
            st = (c, d)

    def tubo(self, red, desde, hasta, nom, limite=0, veta=frozenset()):
        """Une con tubos el conjunto de casillas 'desde' con cualquiera de 'hasta' (las dos son tubos de la misma red)."""
        ajeno = lambda c: any(self.tubos.get((c[0] + a, c[1] + b), red) != red for a, b in PASO.values())
        libre = lambda c: self.dentro(c) and c not in self.lleno and not ajeno(c)
        xs, ys = [c[0] for c in hasta], [c[1] for c in hasta]
        h = lambda c: max(min(xs) - c[0], 0, c[0] - max(xs)) + max(min(ys) - c[1], 0, c[1] - max(ys))
        cola, coste, de, k = [(h(c), 0, i, c) for i, c in enumerate(sorted(desde))], {c: 0 for c in desde}, {}, len(desde); fin = None; pasos = 0
        heapq.heapify(cola)
        while cola:
            _, g, _, c = heapq.heappop(cola)
            if c in hasta: fin = c; break
            if g > coste[c]: continue
            pasos += 1
            if limite and pasos > limite: break
            propias, z, i = set(), c, 0          # lo que el propio camino acaba de ocupar: no puede volver a pisarlo
            while z in de and i < 14:
                propias.add(z); z, b = de[z]; i += 1
                if b: propias.update(b[:2])
            for d, (dx, dy) in PASO.items():
                n = (c[0] + dx, c[1] + dy); ops = [(n, 1, None)] if n not in propias and (n in hasta or libre(n)) else []
                if self.dentro(n) and n not in self.lleno and n not in propias:
                    for j in range(2, SALTO_TUBO + 1):
                        if any((d % 8, (n[0] + dx * i, n[1] + dy * i)) in self.tubo_bajo for i in range(j + 1)): break
                        s = (n[0] + dx * j, n[1] + dy * j); z = (s[0] + dx, s[1] + dy)
                        if self.dentro(s) and s not in self.lleno and s not in propias and z not in propias and (z in hasta or libre(z)) and (n, s) not in veta: ops.append((z, 5 + j * .3, (n, s, d)))
                for z, q, bajo in ops:
                    if g + q < coste.get(z, 1e9):
                        coste[z] = g + q; de[z] = (c, bajo); k += 1; heapq.heappush(cola, (g + q + h(z), g + q, k, z))
        self.pasos = pasos
        if fin is None: raise NoSeUne(nom)
        # al abaratar una casilla cambia por dónde se llega a ella, y lo que salía de ahí puede acabar pisando el camino nuevo: dos piezas en la misma casilla cortan el tubo. Se busca otra vez sin ese salto
        z, pisa, bajo_mio, saltos, vis = fin, {fin}, set(), [], set()
        while z in de and z not in vis:
            vis.add(z); c, b = de[z]; nuevas = [c, *(b[:2] if b else ())]
            if b: saltos.append(b)
            eje = {(b[2] % 8, (x, y)) for (ax, ay), (bx, by) in (sorted(b[:2]),) for x in range(ax, bx + 1) for y in range(ay, by + 1)} if b else set()
            if len(set(nuevas)) < len(nuevas) or pisa & set(nuevas) or eje & bajo_mio:
                choca = [q for q in saltos if set(q[:2]) & (pisa & set(nuevas)) or q is b]
                if not choca or len(veta) >= 60: raise NoSeUne(nom)
                return self.tubo(red, desde, hasta, nom, limite, veta | {q[:2] for q in choca})
            pisa.update(nuevas); bajo_mio |= eje; z = c
        trazo = []
        z = fin
        while z in de:
            c, bajo = de[z]; trazo.append((c, z, bajo))
            if z != fin: self.pon({"name": "pipe", "x": z[0] + .5, "y": z[1] + .5, "dir": N, "id": nom}); self.tubos[z] = red
            if bajo:
                a, b, d = bajo
                self.pon({"name": "pipe-to-ground", "x": a[0] + .5, "y": a[1] + .5, "dir": (d + 8) % 16, "id": nom}); self.pon({"name": "pipe-to-ground", "x": b[0] + .5, "y": b[1] + .5, "dir": d, "id": nom})
                self.tubos[a] = self.tubos[b] = red
                (ax, ay), (bx, by) = sorted((a, b)); self.tubo_bajo.update((d % 8, (x, y)) for x in range(ax, bx + 1) for y in range(ay, by + 1))
            z = c
        trazo.reverse(); self.trazo = trazo

def _monta(F, objetivo, hueco, orden):
    """F: [{sale, diseno}] de lo básico al producto final. Devuelve (entidades, resumen). Lanza NoSeUne si algún tramo no encuentra camino."""
    P, hace, y = Plano(), {f["sale"]: i for i, f in enumerate(F)}, 0
    salidas, entradas, trunc = {}, [], {}                         # belts que salen; carriles que hay que alimentar; tubos generales
    crudos, x1 = {}, 0
    for i, f in enumerate(F):
        ents = compilar(f["diseno"]); C = [c for e in ents for c in _casillas(e)]; oy = y - min(c[1] for c in C); y += max(c[1] for c in C) - min(c[1] for c in C) + 1 + hueco
        fin = max(c[0] for c in C); x1 = max(x1, fin); capas = f["diseno"]["capas"]; mezclas = []
        for e in ents:
            e = {**e, "y": e["y"] + oy, "id": f"{f['sale']}: {e['id']}"}; c0 = (math.floor(e["x"]), math.floor(e["y"]))
            if e.get("kind") == "belt":
                capa = capas[int(e["id"].split("capa")[1]) - 1]
                if e.get("source"):
                    prod = {k: v for k, v in e["source"].items() if v in hace}; crudo = {k: v for k, v in e["source"].items() if v not in hace}
                    for v in crudo.values(): crudos[v] = crudos.get(v, 0) + 1
                    if prod: del e["source"]; mezclas.append((c0, e["name"], prod, crudo))
                if c0[0] == fin: P.lleno.add((fin + 1, c0[1]))      # al final de cada cinta no puede pasar otra: se le caerían objetos encima
                if e.get("sink") and f["sale"] != objetivo: del e["sink"]; salidas[f["sale"]] = (c0, e["name"])
            if "pipe" in e["name"]:
                fl = e["id"].split("tubo general ")[1] if "tubo general" in e["id"] else e["id"].split("tubo ")[1].split(" capa")[0]
                une = fl in hace and (fl == f["sale"] or not e["id"].count("nada") and any(t["fluido"] == fl and t["flujo"] == "input" for c in capas for t in c.get("tubos", [])))
                red = fl if une and not (fl == f["sale"] == objetivo) else f"{fl}@{i}"
                if red == fl:
                    if e.pop("fuente", None): e["name"] = "pipe"
                    e.pop("sumidero", None)
                elif e.get("fuente"): crudos[fl] = crudos.get(fl, 0) + 1
                P.tubos[c0] = red
                if e["name"] != "pipe-to-ground": trunc.setdefault(red, {}).setdefault(i, set()).add(c0)
            P.pon(e)
        # Los tubos que bajan de cada máquina ocupan su columna bajo tierra.
        col = {}
        for e in ents:
            if e["name"] == "pipe-to-ground": col.setdefault((e["id"], math.floor(e["x"])), []).append(math.floor(e["y"]) + oy)
        for (_, x), v in col.items(): P.tubo_bajo.update((0, (x, z)) for z in range(min(v), max(v) + 1))
        # Mezclador: una cinta que recibe un material por cada lado, para que cada uno vaya en su carril.
        medio = sum(c[1] for c, *_ in mezclas) / max(1, len(mezclas))
        for j, (c0, tipo, prod, crudo) in enumerate(mezclas):
            entradas.append({"f": i, "boca": c0, "tipo": tipo, "prod": prod, "crudo": crudo, "m": (-14, round(medio + (j - (len(mezclas) - 1) / 2) * 6))})
    P.limites = (-40, -14, x1 + 40, y + 14); tramos = []
    pide = {}
    for e in entradas:
        mx, my = e["m"]; nom = f"mezcla para {F[e['f']]['sale']}"
        P.pon({"name": e["tipo"], "x": mx - .5, "y": my + .5, "dir": E, "id": nom, "kind": "belt", **({"source": e["crudo"]} if e["crudo"] else {})})
        P.pon({"name": e["tipo"], "x": mx + .5, "y": my + .5, "dir": E, "id": nom})
        P.lleno.update({(mx + 1, my), (e["boca"][0] - 1, e["boca"][1])})
        tramos.append(("cinta", nom, (mx, my), E, (e["boca"][0] - 1, e["boca"][1]), E, e["tipo"], (mx + 1, my)))
        for k, v in e["prod"].items():
            t = (mx, my - 1) if k == "1" else (mx, my + 1); P.lleno.add(t); pide.setdefault(v, []).append((t, S if k == "1" else N, e["tipo"]))
    for v, L in pide.items():
        (x, yy), tipo = salidas[v]; tipo = max([tipo] + [t[2] for t in L], key=CINTAS.get); L.sort(key=lambda t: -abs(t[0][1] - yy)); divisor = tipo.replace("transport-belt", "splitter")
        nom = f"{v} a las que lo usan"; x += 1; P.pon({"name": tipo, "x": x + .5, "y": yy + .5, "dir": E, "id": nom})
        for j, t in enumerate(L[:-1]):
            otra = yy + 1 if j % 2 == 0 else yy - 1
            for _ in range(2): x += 1; P.pon({"name": tipo, "x": x + .5, "y": yy + .5, "dir": E, "id": nom})
            x += 1; P.pon({"name": divisor, "x": x + .5, "y": max(yy, otra), "dir": E, "id": nom}, [(x, yy), (x, otra)])
            P.lleno.add((x + 1, otra)); tramos.append(("cinta", nom, (x, otra), E, *t[:2], tipo, (x + 1, otra)))
        P.lleno.add((x + 1, yy)); tramos.append(("cinta", nom, (x, yy), E, *L[-1][:2], tipo, (x + 1, yy)))
    for red, por in trunc.items():
        if len(por) > 1:
            o = hace[red]
            for i in por:
                if i != o: tramos.append(("tubo", f"{red} a {F[i]['sale']}", red, por[o], por[i]))
    clave = lambda t: (t[1], str(t[2:5])); tramos.sort(key=lambda t: (orden.get(clave(t), 0), t[0] == "cinta"))
    for t in tramos:
        try:
            if t[0] == "tubo": P.tubo(t[2], t[3], t[4], t[1])
            else: P.lleno.discard(t[7]); P.cinta(t[2], t[3], t[4], t[5], t[6], t[1])
        except NoSeUne: orden[clave(t)] = min(orden.values(), default=0) - 1; raise      # la próxima vez, el que falló va primero
    _abre(P)
    return P.ents, {"crudos": crudos, "ancho": x1, "alto": y}

def _abre(P):
    """Cada entrada que viene de fuera tiene que poder alcanzarse desde la izquierda del bloque: si las cintas que unen las fábricas la encierran, se saca hasta el borde."""
    izq = min(c[0] for e in P.ents for c in _casillas(e)); borde = izq - 3; fuera = [e for e in P.ents if e.get("source")]; usadas, tapadas = [], []
    for e in fuera:
        x, y = math.floor(e["x"]), math.floor(e["y"]); via = {(a, y) for a in range(izq - 1, x)}
        if via & P.lleno: tapadas.append(e)
        else: P.lleno |= via; usadas.append(y)
    P.limites = (borde, *P.limites[1:])
    for e in sorted(tapadas, key=lambda e: e["x"]):
        x, y = math.floor(e["x"]), math.floor(e["y"]); probadas = 0
        for b in sorted(range(P.limites[1] + 2, P.limites[3] - 1), key=lambda b: abs(b - y)):
            if (borde, b) in P.lleno or any(abs(b - u) < 3 for u in usadas): continue
            if probadas >= 12: break
            probadas += 1; copia = (list(P.ents), set(P.lleno), set(P.tramos)); P.ents = [z for z in P.ents if z is not e]      # la pieza de la entrada se cambia por el final del tramo nuevo
            P.pon({"name": e["name"], "x": borde + .5, "y": b + .5, "dir": E, "id": "entrada", "kind": "belt", "source": e["source"]})
            try: P.cinta((borde, b), E, (x, y), E, e["name"], "entrada")
            except NoSeUne: P.ents, P.lleno, P.tramos = copia; continue
            usadas.append(b); break
        else: raise NoSeUne("entrada encerrada")
        if any(z is e for z in P.ents): raise NoSeUne("entrada encerrada")

def une(F, objetivo, por_min, limite=40):
    """Devuelve el resultado de probar todas las fábricas unidas, alimentadas solo con lo que ninguna de ellas fabrica."""
    t0, falla = time.time(), ""
    for hueco in (6, 9, 13, 18):
        orden = {}
        for _ in range(6):
            if time.time() - t0 > limite: break
            try: ents, res = _monta(F, objetivo, hueco, orden)
            except NoSeUne as e: falla = str(e); continue
            res["trazado"] = round(time.time() - t0, 1); salen = {t["fluido"] for f in F for c in f["diseno"]["capas"] for t in c.get("tubos", []) if t["flujo"] == "output"}
            lento = 3600 / max(por_min, .05); calentar = round(max(72000, 30 * lento)); medir = round(max(18000, 10 * lento)); r = simular(ents, objetivo, por_min, calentar, medir, salen)
            if not r["ok"] and r["conseguido"] >= .5 * por_min: r = simular(ents, objetivo, por_min, 5 * calentar, 2 * medir, salen)      # las cadenas largas tardan en llenarse
            return {**r, **res, "ents": ents}
    return {"ok": False, "conseguido": 0, "informe": f"sin camino para: {falla}", "ents": None}
