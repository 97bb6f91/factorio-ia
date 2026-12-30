"""Líneas de tren: poner, vigilar y reparar. Los planos y sus reglas están en planos.py; la red compartida, en redes.py."""
import math
from collections import Counter
from .planos import *
from .redes import Redes, caja_anden
class Trenes(Redes):
    redes_ = True      # las pruebas lo quitan para probar líneas sueltas
    """La parte de Mundo que pone y vigila las líneas de tren."""
    def _brazo(self, hay, meta, tengo=lambda i: 0, puestos=BRAZOS):
        """El brazo que llena la cinta (o mueve 'meta' por minuto) con lo investigado: uno que ya haya en el almacén o, si no, el más barato; y si ninguno llega, el que más mueve. Devuelve su nombre y lo que mueve una estación entera por minuto."""
        n, g = map(int, self.L('local f=game.forces.player rcon.print((1+f.inserter_stack_size_bonus).." "..(1+f.bulk_inserter_capacity_bonus))').split())
        L = [(b, min(puestos * v * (g if b == "bulk-inserter" else n), 1550 if b == "inserter" else 9999)) for b, v in VUELTAS.items() if b == "inserter" or hay(b, 2 * puestos)]
        meta = .95 * (CINTAS.get(meta, 2700) if isinstance(meta, str) else meta); B = [q for q in L if q[1] >= meta]
        return next((q for q in B if tengo(q[0]) >= 2 * puestos), B[0]) if B else max(L, key=lambda q: q[1])
    def _orden(self, des, s): return sorted(des, key=lambda d: self.F[d]["sale"]["c"][1], reverse=s != 4)      # la que está más hacia fuera va a la fila de fuera: así sus cintas no se cruzan
    def _minas(self, des, item, pa):
        """Las entradas de la estación, pensadas a la vez y sin construir nada."""
        from .mundo import E, NoSePuede, NoSeUne, PASO
        from .unir import SALTO_TUBO
        if pa.get("tanques"):
            a, b = tuple(self.F[des[0]]["sale"]["c"]), pa["puerta"]; caja = self._caja(a, b, m=35); M = self.mapa(caja)
            nombre = f"the {item} pipe from {des[0]} to the loading station"
            if a not in M.tubos or M.tubos[a] not in (item, "?"): raise NoSePuede(f"{des[0]} has no usable {item} pipe at its outlet")
            r = self.J('''local s=game.surfaces.nauvis local tipos={"pipe","pipe-to-ground","infinity-pipe"}
             local function seg(x,y) local e=s.find_entities_filtered{position={x+.5,y+.5},radius=.4,type=tipos}[1] return e and e.get_fluid_segment_id(1) end
             local a,b=seg(%d,%d),seg(%d,%d) local o={m={},u={}} local fl=math.floor for _,e in pairs(s.find_entities_filtered{type=tipos,area={{%d,%d},{%d,%d}}}) do local g=e.get_fluid_segment_id(1) local x,y=fl(e.position.x),fl(e.position.y)
              if g and (g==a or g==b) then o.m[#o.m+1]={x,y} elseif e.type=="pipe-to-ground" then o.u[#o.u+1]={x,y,e.direction} end end rcon.print(helpers.table_to_json(o))''' % (*a, *b, *caja))
            propios = {a, b} | {tuple(q) for q in r["m"] or []}
            M.lleno |= M.puertos - set(M.tubos); M.tubos = {q: item if q in propios and v in (item, "?") else "?" for q, v in M.tubos.items()}
            for x, y, d in r["u"] or []:
                dx, dy = PASO[(d + 8) % 16]; M.tubo_bajo.update((d % 8, (x + dx * i, y + dy * i)) for i in range(1, SALTO_TUBO + 1))
            lleno, tubos = set(M.lleno), dict(M.tubos)
            try: M.tubo(item, {a}, {b}, item)
            except NoSeUne: raise NoSePuede(f"no free path for {nombre}")
            tope = int(self.L("rcon.print(prototypes.utility_constants.default_pipeline_extent)") or 320)
            ents, _ = self._corta_tubo(M, M.trazo, item, lleno, tubos, self._caja_red(a), self._caja_red(b), tope)
            return [ents]
        va = lambda d, p, extra=(): self.lleva(item, [(p, E)], (tuple(self.F[d]["sale"]["c"]), self.F[d]["sale"].get("d", E)), self.F[d]["sale"]["tipo"], extra=extra)[0]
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
        """Línea nueva: lleva la salida de 'de' cerca de 'cerca' o del centro de la base."""
        from .mundo import E, NoSePuede
        des = [de] if isinstance(de, str) else list(dict.fromkeys(de)); de = des[0]
        fluido = any((self.F[d]["sale"] or {}).get("tipo") == "pipe" for d in des); vagon = "fluid-wagon" if fluido else "cargo-wagon"
        if fluido and len(des) > 1: raise NoSePuede("a fluid train needs exactly one source: it cannot take two pipe outputs or mix a pipe and a belt")
        if len(des) > 2: raise NoSePuede("one line takes the output of one or two constructions, a wagon for each: build another line for the rest; it joins the same network")
        f = self.F[de]; item = f["item"]; R = self.C.d["recetas"]; T = self.mod("materiales"); T = T if isinstance(T, dict) else {}; hay = lambda i, n=1: R.get(i, {}).get("ok") or T.get(i, 0) >= n
        for d in des:
            q = self.F[d]
            if not q["sale"] or q["sale"]["tipo"] not in (*CINTAS, "pipe") or q["clase"] not in ("mine", "factory"): raise NoSePuede(f"{d} has no output {'pipe' if fluido else 'belt'}: a train line starts at a mine or a factory of yours")
            if q.get("destino") or "labs" in q["conectado"]: raise NoSePuede(f"the output of {d} already goes to {q.get('destino') or 'the labs'}; a train line needs a mine or factory whose output is still free")
            if q["item"] != item: raise NoSePuede(f"{de} makes {item} and {d} makes {q['item']}: a train line carries a single material. Build one line for each")
        if any([self._cabo_sale(self.F[d]) for d in des]): self.guarda()
        base = ("rail", "locomotive", vagon, "train-stop"); abierto = lambda i: R.get(i, {}).get("ok")
        if (b := [i for i in (*base, "pump", "storage-tank", "pipe", "pipe-to-ground", "inserter", "small-electric-pole", "iron-chest", *(("rail-signal", "rail-chain-signal") if self.redes_ else ())) if not abierto(i)] if fluido else [i for i in base if not hay(i)]): raise NoSePuede("trains cannot be made yet:" + "".join(f" {i}{self._bloqueado(i)}" for i in b))
        fuel = next((i for i in ("coal", "solid-fuel", "rocket-fuel", "wood") if T.get(i, 0) >= 40), "coal")
        o = tuple(f["sale"]["c"]); q = self.F[cerca]["caja"] if cerca else None; m = ((q[0] + q[2]) // 2, (q[1] + q[3]) // 2) if q else tuple(self.centro()); recto = abs(o[0] - m[0]) + abs(o[1] - m[1])
        if recto < 150: raise NoSePuede(f"the output of {de} is only {recto} tiles from there: a {'pipe' if fluido else 'belt'} with connect is simpler and cheaper. Trains are for more than 150 tiles")
        if len(des) > 1 and (l := sum(abs(a - b) for a, b in zip(self.F[des[1]]["sale"]["c"], o))) > 150: raise NoSePuede(f"the outputs of {de} and {des[1]} are {l} tiles apart: one station cannot take both. Build one line for each")
        nom, _, zona = self.poste(); cofre = "steel-chest" if hay("steel-chest", 24) else "iron-chest"; self._aviso_carril = ""
        if fluido:
            total, cinta, mueve = f["por_min"], "pipe", VAGONES * BOMBEO; brazo = "fast-inserter" if abierto("fast-inserter") and T.get("fast-inserter", 0) >= 2 else "inserter"
            if not abierto(nom): nom, zona = "small-electric-pole", 2.5
            if not abierto(cofre): cofre = "iron-chest"
            plano = lambda c, carga: estacion(*c, carga, cinta, brazo, nom, zona, cofre)
        else:
            total = sum(min(self.F[d]["por_min"], CINTAS[self.F[d]["sale"]["tipo"]]) for d in des); tipos = [self.F[d]["sale"]["tipo"] for d in des]
            # la cinta de descarga lleva lo de todas las minas, si ya hay una que llegue
            cinta = max(tipos, key=CINTAS.get); cinta = cinta if CINTAS[cinta] >= total else next((c for c in CINTAS if CINTAS[c] >= total and hay(c, 80)), max([c for c in CINTAS if c == cinta or hay(c, 80)], key=CINTAS.get)); div = {"transport-belt": "splitter"}.get(cinta, cinta.replace("transport-belt", "splitter")); div = div if T.get(div, 0) or hay(div) and not any(q > 0 for q in self.cuentas({div: 1}, fundir=True, forzar=False, todo=True)[3].values()) else ""
            if not div: self._aviso_carril = " There was no splitter for its unload belt, so if only one lane of that belt is used, one wagon stays full: use both lanes."
            brazo, mueve = self._brazo(hay, max(CINTAS[cinta], sum(CINTAS[c] for c in tipos)), lambda i: T.get(i, 0), puestos(zona)); tipo_ = lambda c, i: self.F[self._orden(des, c[2])[i]]["sale"]["tipo"]; plano = lambda c, carga: estacion(*c, carga, tipo_(c, 0) if carga else cinta, brazo, nom, zona, cofre, tipo_(c, 1) if carga and len(des) > 1 else "", div)
        # sitio para las dos estaciones: la de carga, cuanto más cerca de la salida, mejor
        salidas = [self.F[d]["sale"]["c"] for d in des]; M = self.mapa((o[0] - 90, o[1] - 70, o[0] + 90, o[1] + 70)); lleno = self._libre(M)(M.lleno); A = []
        if fluido and M.tubos.get(o) not in (item, "?"): raise NoSePuede(f"{de} has no usable {item} pipe at its outlet")
        for x in range(o[0] - 58 & ~1, o[0] + 60, 2):
            for y in range((o[1] - 50) | 1, o[1] + 50, 2):
                for s in (4, 12):
                    X, Y, w, h = caja_estacion(x, y, s)
                    if lleno(X, Y, w, h) or fluido and not sitio_cisterna(M, x, y, s): continue
                    p = boca_cisterna(x, y, s) if fluido else (x - 26, y + 4) if s == 4 else (x + 6, y - 5)
                    if len(des) > 1 and max(q[0] for q in salidas) > p[0] - 8: continue      # dos cintas necesitan sitio para llegar por la izquierda
                    A.append((bool(lleno(*caja_anden(x, y, s))), max(abs(p[0] - q[0]) + abs(p[1] - q[1]) for q in salidas) + (0 if fluido or p[0] > o[0] else 30) + abs(x - m[0]) * .3 + abs(y - m[1]) * .3, (x, y, s)))
        sitios = self.sitios(34, 12, izq=0, centro=m) if fluido else self.sitios(34, 12, [m], izq=0)
        B = [((c[0] + 33) & ~1, (c[1] + 4) | 1, 4) for c in sitios[:40]]; B += [(x - 30, y, 12) for x, y, _ in B]; B.sort(key=lambda c: abs(c[0] - m[0]) + abs(c[1] - m[1]) + .5 * (abs(c[0] - o[0]) + abs(c[1] - o[1])))
        # si el sitio libre queda tan lejos como la propia mina, el tren no ahorra nada
        cerca_ = [abs(c[0] - m[0]) + abs(c[1] - m[1]) for c in B]; B0 = [c for c, l in zip(B, cerca_) if recto - l >= 90]
        b4, b12 = [c for c in B0 if c[2] == 4][:12], [c for c in B0 if c[2] == 12][:12]; B = [c for q in zip(b4, b12) for c in q] + b4[len(b12):] + b12[len(b4):]
        if cerca_ and not B: raise NoSePuede(f"the nearest free ground for a station (32x10 tiles) is {min(cerca_)} tiles from there, so a train would save almost nothing: use connect")
        if not A: raise NoSePuede(f"no free ground of 32x10 tiles for a station near the output of {de}")
        if not B: raise NoSePuede("no free ground of 32x10 tiles for a station there")
        malo0 = self._vetado((o[0] - 90, o[1] - 70, o[0] + 90, o[1] + 70)); por = {4: [], 12: []}
        vet = lambda c, fn: any(malo0((X + i, Y + j)) for X, Y, w, h in [fn(*c)] for i in range(0, w, 2) for j in range(0, h, 2))
        for paso in (True, False):      # primero donde también cabe el desvío a vía doble; en los dos sentidos, por si un lado está tapado
            for an, sc, c in sorted(A):
                q = por[c[2]]
                if paso and an or len(q) == 4 or any(abs(c[0] - k[0]) + abs(c[1] - k[1]) <= 12 for _, k in q) or vet(c, caja_anden if paso else caja_estacion): continue
                q.append((sc, c))
        d1, d2 = sorted((por[4], por[12]), key=lambda q: q[0][0] if q else 1e9)
        L = [c for a, b in zip(d1, d2) for _, c in (a, b)] + [c for _, c in d1[len(d2):] + d2[len(d1):]]
        if not L: raise NoSePuede(f"the free ground for a station near the output of {de} is too close to {', '.join(q for q in self._que_tapa(*o, 60) if q in ('enemy nests', 'other tracks', 'unexplored land')) or 'enemy nests, other tracks or unexplored land'}")
        # todas comparten red desde la primera: una red en árbol nunca parte el mapa en dos. Si no hay sitio o material, va suelta
        red = ""
        if self.redes_:
            try: return self.linea_red(des, total, item, o, m, L, B, plano, nom, cinta, mueve, fuel)
            except NoSePuede as e: red = f" It has its own separate track, because it could not join a shared network: {e}."
        L = L[:6]
        x0, y0, x1, y1 = self._caja(*[c[:2] for c in L + B], m=90); M = self.mapa((x0, y0, x1, y1)); malo = self._vetado((x0, y0, x1, y1)); ult = "no free way for the track between the two places: water, cliffs, buildings, nests or other tracks close it"
        dentro = lambda p: x0 + 2 < p[0] < x1 - 2 and y0 + 2 < p[1] < y1 - 2; llenas = set(M.lleno)
        muros, lineas_, bajo = self._pasos_de((x0, y0, x1, y1)); cruza = {**dict.fromkeys(muros), **lineas_}
        def hueco(c, borde=1): X, Y, w, h = caja_estacion(*c); return {(X + i, Y + j) for i in range(-borde, w + borde) for j in range(-borde, h + borde)}
        boca = lambda c: {(c[0] + (i if c[2] == 4 else -1 - i), c[1] + j) for i in (0, 1) for j in (-1, 0)}
        metas = {b: 1.5 * (abs(b[0] - m[0]) + abs(b[1] - m[1])) for b in B if not hueco(b, 0) & llenas and not any(malo(k) for k in hueco(b, 0)) and (not fluido or sitio_cisterna(M, *b))}      # cuanto más cerca del destino, mejor
        mejor = None
        for a in L:
            Ka = hueco(a) - boca(a); quedan = dict(metas)
            if any(malo(k) for k in Ka): continue
            for _ in range(8):      # si el juego rechaza alguna pieza, se rodea ese punto
                Q = {b: k for b, k in quedan.items() if not hueco(b, 0) & Ka}
                if not Q: break
                v = set(); r = traza(a, Q, lambda c: c in llenas and c not in cruza or c in Ka or malo(c), dentro, cruza, visto=v)
                if not r:
                    if v:
                        p = min(v, key=lambda q: abs(q[0] - m[0]) + abs(q[1] - m[1]))
                        if not mejor or abs(p[0] - m[0]) + abs(p[1] - m[1]) < abs(mejor[0] - m[0]) + abs(mejor[1] - m[1]): mejor = p
                    break
                b, C = r; K = Ka | (hueco(b) - boca(b))
                V, casillas, pasos = piezas(C)
                if K & set(casillas): quedan.pop(b); continue      # el camino pasa por encima de la propia estación
                if len(set(casillas)) < len(casillas): ult = "the only track found crosses itself"; quedan.pop(b); continue
                pa, pb = plano(a, True), plano(b, False); lineas, cables = self._postes_via(pa["poste"], pb["poste"], pasos, llenas | set(casillas) | K | {(i + u, j + v) for i, j in casillas for u in (-1, 0, 1) for v in (-1, 0, 1)}, nom)
                if lineas is None: ult = "no room for the power poles along the track"; quedan.pop(b); continue
                puertas, muro, tapan = self._cruces(V, casillas, muros, bajo)
                ents = V + puertas + pa["ents"] + pb["ents"] + lineas; largo = 2 * len(C) + 18 * sum(t[0] == "c" for t in C)
                self.paga(Counter(self._cuesta(ents)) + Counter({"locomotive": 2, vagon: VAGONES, fuel: 40, **({cinta: math.ceil(1.1 * (abs(o[0] - pa["puerta"][0]) + abs(o[1] - pa["puerta"][1])))} if not fluido else {})}))      # la cuenta antes de tocar nada
                r = self.mod("cabe_todo", ents=[e for e in ents if e not in puertas and not (e["name"] == "straight-rail" and {(e["x"] + i, e["y"] + j) for i in (-1, 0) for j in (-1, 0)} & tapan)])
                if r["mal"]: llenas |= {(math.floor(i) + u, math.floor(j) + v) for i, j in r["mal"] for u in (-1, 0) for v in (-1, 0)}; ult = "the game refuses some pieces of the track"; continue
                t, g = self._pon_tren(des, total, item, pa, pb, ents, cables, casillas, largo, cinta, mueve, fuel, E, muro); return t + red, g
        if ult.startswith("no free way") and (p := mejor or (B[0] if not metas else L[0])):
            if (que := self._que_tapa(p[0], p[1])): ult = f"no free way for the track between the two places: blocked around ({p[0]},{p[1]}) by {', '.join(que)}" + (self._nido_en_medio(p[0], p[1], cerca) if "enemy nests" in que else "")
        raise NoSePuede(ult)

    def _nido_en_medio(self, x, y, cerca=None):
        """Qué nido cierra el paso a la vía y qué se puede hacer: la vía no pasa a menos de unas 40 casillas de ninguno."""
        N = sorted((math.dist((x, y), e[:2]), *e[:2]) for e in self._enemigos())
        if not N: return ""
        _, a, b = N[0]; F = sorted((math.dist((a, b), (min(max(a, q[0]), q[2]), min(max(b, q[1]), q[3]))), n) for n, f in self.F.items() if (q := f.get("caja")))
        haz = f"clear_nests near {F[0][1]} attacks it" if F and F[0][0] <= 150 else f'clear_nests with "near":"{a:.0f},{b:.0f}" attacks it, and other nests further along may block the way too'
        return f". Tracks keep about 40 tiles away from nests and worms, and the nearest one is around ({a:.0f},{b:.0f}): {haz}" + ('; or try another destination, such as "near":"base"' if cerca else "")

    def _pon_tren(self, des, total, item, pa, pb, ents, cables, casillas, largo, cinta, mueve, fuel, E, muro=()):
        from .mundo import NoSePuede
        fluido = cinta == "pipe"; vagon = "fluid-wagon" if fluido else "cargo-wagon"; todas = list(ents); abierto = []
        try: gasto = Counter(self.construye(ents, antes=lambda: (self.mod("desmonta", piezas=[w[:3] for w in muro]), abierto.append(1))) if muro else self.construye(ents))
        except NoSePuede:
            if abierto: self._muro(muro)
            raise
        def quita(por): self.mod("quita_tren", parada=pa["parada"]); self.mod("desmonta", piezas=self._lista(todas)); self._muro(muro); raise NoSePuede(por + ". Everything new was removed and is back in stock")
        try:
            self._cablea(cables)
            for l in self._minas(des, item, pa): gasto.update(self.construye(l)); todas += l
            c = {"locomotive": 2, vagon: VAGONES}; g, cobra = self.paga(c, tope=False); gasto.update(g); cobra()
        except NoSePuede as e: quita(str(e))
        n = f"F{max([int(k[1:]) for k in self.F] + [int(self.C.d.get('ultima', 0))]) + 1}"
        r = self.mod("tren", item=item, fluido=fluido, fuel=fuel, carga={"xy": pa["parada"], "nombre": f"{n} {item} load"}, descarga={"xy": pb["parada"], "nombre": f"{n} {item} unload"}, coches=[[vagon if 0 < i <= VAGONES else "locomotive", *t] for i, t in enumerate(pa["tren"])], carbon=pa["carbon"], cofres=pa["cofres"] + pb["cofres"], limpia=[list(k) for k in casillas], railes=sum(e["name"] in RAILES for e in ents))
        if not r["ok"]:
            self.mod("cobra", q={}); quita(f"the safety check of the track failed: {r['mal']}")
        gasto[fuel] += r["fuel"]; stock = VAGONES * (CISTERNA if fluido else r["pila"] * r["huecos"]); brazos = mueve
        # un viaje: ida y vuelta a unos 40 por segundo, con arranque y frenada, y lo que tardan los brazos en llenar y vaciar
        viaje = 2 * (largo / 40 + 12) / 60; cap = min(CINTAS.get(cinta, brazos), brazos, stock / (viaje + 2 * stock / max(1, brazos))); p = min(total, cap)
        k = self.nueva(clase="train", item=item, por_min=p if fluido else round(p), sale={"c": list(pb["puerta"]), "tipo": cinta}, caja=self._caja_de(pb["ents"]), piezas=self._lista(todas), parada=pa["parada"], fuel=fuel, carbon=pa["carbon"], cofres=pb["cofres"], origen=" and ".join(des), muro=[list(w) for w in muro], **({"tanques": pb["tanques"]} if fluido else {}))
        for d in des: self.F[d]["destino"] = k
        self.guarda()
        return (f"PLACED: {k} is a train line for {item}: it loads the output of {self.F[k]['origen']}{" (a wagon for each)" if len(des) > 1 else ""} and unloads {self.donde(k)}, {largo} tiles of its own track with one train ({VAGONES} wagons, a locomotive at each end). It can carry about {p:.0f}/min. "
                + self._cuenta_cruces(ents) + f"No collision is possible: no other train or track touches this one, and the program checked the whole track in the game. {k} needs power for its {'pumps and fuel arms' if fluido else 'arms'} (its poles also reach the load station, so power {k} first and then {self.F[k]['origen']}). Then use connect to take {item} from {k}: its {'pipe' if fluido else 'belt'} ends at ({pb['puerta'][0]},{pb['puerta'][1]}). "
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
    def _que_tapa(self, x, y, r=28):
        """Qué obstáculos concretos hay alrededor de (x, y) cuando no se encuentra paso para la vía."""
        d = self.J('''local todo=remote.call("companero_ia","explorado") local s,f=game.surfaces.nauvis,game.forces.player local A={{%d,%d},{%d,%d}} local o={}
         if s.count_tiles_filtered{area=A,collision_mask="water_tile",limit=1}>0 then o[#o+1]="water" end
         if s.count_entities_filtered{area=A,type="cliff",limit=1}>0 then o[#o+1]="cliffs" end
         if s.count_entities_filtered{area={{%d,%d},{%d,%d}},force="enemy",type={"unit-spawner","turret"},limit=1}>0 then o[#o+1]="enemy nests" end
         if s.count_entities_filtered{area=A,type={"straight-rail","half-diagonal-rail","curved-rail-a","curved-rail-b","legacy-straight-rail","legacy-curved-rail","rail-ramp"},limit=1}>0 then o[#o+1]="other tracks" end
         if s.count_entities_filtered{area=A,force=f,limit=1}>0 then o[#o+1]="buildings" end
         for cx=math.floor(A[1][1]/32),math.floor(A[2][1]/32) do for cy=math.floor(A[1][2]/32),math.floor(A[2][2]/32) do if not s.is_chunk_generated({cx,cy}) or not (todo or f.is_chunk_charted(s,{cx,cy})) then o[#o+1]="unexplored land" break end end if o[#o]=="unexplored land" then break end end
         rcon.print(helpers.table_to_json(o))''' % (x - r, y - r, x + r, y + r, x - r - 40, y - r - 40, x + r + 40, y + r + 40))
        return d if isinstance(d, list) else []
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
    def _repone_trenes(self):
        from .mundo import NoSePuede
        lineas, redes, bien, mal, gasto = {}, {}, [], [], Counter()
        for n, f in self.F.items():
            if f["clase"] != "train": continue
            a = f["parada"]; b = next((p[1:3] for p in f["piezas"] if p[0] == "train-stop" and list(p[1:3]) != list(a)), None)
            v = "fluid-wagon" if f.get("tanques") else "cargo-wagon"; nt = f.get("trenes", 1)
            raiz = self._raiz(n) if f.get("red") else None
            if raiz and raiz not in redes: redes[raiz] = self._previsto(raiz)
            lineas[n] = dict(parada=a, cantidad=nt, vagon=v, vagones=VAGONES, railes=sum(p[0] in RAILES for p in f["piezas"]), item=f["item"], fuel=f.get("fuel", "coal"), **({"descarga": b} if b else {}), **({"red": raiz} if raiz else {}))
        if not lineas: return bien, mal, gasto
        for n, r in (self.mod("repara_trenes", lineas=lineas, redes=redes) or {}).items():
            if r.get("mal"):
                if (rotas := self.caidos().get(n)): mal.append(f"{n} (its train cannot be put back yet: {', '.join(f'{k} {i}' for i, k in Counter(q['name'] for q in rotas).most_common())} of it {'is' if len(rotas) == 1 else 'are'} missing, not repaired or broken again during this repair. Send repair again)")
                else: mal.append(f"{n} ({r['mal']})")
                continue
            d = lineas[n]; fuel = d["fuel"]; faltan = r["faltan"] or {}; cuenta = {**faltan, fuel: (40 if fuel in ("coal", "wood") else 8) * r["cantidad"]}
            try: g, cobra = self.paga(cuenta); cobra()
            except NoSePuede as e: mal.append(f"{n} (its train: {e})"); continue
            if self.debe:
                self.mod("cobra", q={}, sale=dict(Counter(cuenta) - Counter(self.debe)))
                mal.append(f"{n} (its train: missing {', '.join(f'{k} {i}' for i, k in self.debe.items())})"); self.debe = {}; continue
            carga, descarga = (puestos_tren(*xy, dir_) for xy, dir_ in zip((d["parada"], d["descarga"]), r["dirs"]))
            coches = [[[d["vagon"] if 0 < i <= VAGONES else "locomotive", *p] for i, p in enumerate(t)] for t in (carga, descarga)]
            rr = self.mod("repara_trenes", lineas=lineas, redes=redes, nombre=n, coches=coches, dirs=r["dirs"], faltan=faltan, cantidad=r["cantidad"], fuel=cuenta[fuel])
            if not rr.get("ok"):
                self.mod("cobra", q={}, sale=cuenta); mal.append(f"{n} ({rr['mal']})"); continue
            piezas = ", ".join(f"{faltan[i]} {i}" for i in ("locomotive", d["vagon"]) if i in faltan)
            gasto.update(g); bien.append(f"{n} (its train{': ' + piezas if piezas else ' reassembled'})." + (" Fluid in its remaining wagons was lost." if rr.get("fluido") else ""))
        return bien, mal, gasto

    def _datos_tren(self, n):
        f = self.F[n]; fuel = f.get("fuel", "coal")
        return self.mod("revisa_tren", parada=f["parada"], nombre=n, item=f["item"], fuel=fuel, cantidad=f.get("trenes", 1), vagon="fluid-wagon" if f.get("tanques") else "cargo-wagon", vagones=VAGONES, **{k: f[k] for k in ("carbon", "cofres", "tanques") if f.get(k)}, **({"red": self._previsto(self._raiz(n))} if f.get("red") else {}))
    def _quema(self, n, r):
        """Cuánto combustible gasta esa línea por hora de juego, medido entre dos miradas separadas al menos 20 minutos: (por hora o None). Si entre medias se le echó más, se vuelve a empezar a contar."""
        f = self.F[n]; q = f.get("quema"); t, u = r["tick"], r["unidades"]
        if not q or t < q[0] or u > q[1] + 1: f["quema"] = [t, u, q[2] if q else None]; self.guarda()
        elif t - q[0] >= 72000: f["quema"] = [t, u, (q[1] - u) * 216000 / (t - q[0])]; self.guarda()
        k = f["quema"][2]; return k if k and k >= 1 else None
    def revisa_tren(self, n):
        """Cómo va la línea: (texto para el estado, problema o "")."""
        f = self.F[n]; fuel = f.get("fuel", "coal"); r = self._datos_tren(n); o = f.get("origen")
        if r.get("mal"): return r["mal"], r["mal"]
        t = f"train {r['estado']}, carrying {r['lleva']} {f['item']}{f" and {r['otros']} other things that block its wagons" if r['otros'] else ''}; {r['descargado']} waiting in the unloading {'tanks' if f.get('tanques') else 'chests'}; fuel left: {r['fuel']}/{r['cap']} in the locomotives, {r['reserva']} in the two chests that refill them"
        k = self._quema(n, r); dura = f"; it burns about {k:.0f} {fuel} an hour, so that lasts {r['unidades'] / k:.1f} h, and the chests have room for {r['cabe']} more" if k else ""; t += dura
        echa = f"feed {fuel} to {n}" + (f". It burns about {k:.0f} an hour and its chests have room for {r['cabe']}: {min(r['cabe'], 50 * math.ceil(k * 10 / 50))} would last {min(r['cabe'], 50 * math.ceil(k * 10 / 50)) / k:.0f} h" if k and r["cabe"] else f". Its chests have room for {r['cabe']}, so a big load saves feeding it again soon" if r["cabe"] >= 400 else "")
        if f.get("red") and r["roto"]: return t, f"DANGER of collision: the shared network is not as the program built it ({r['roto']}). The program stopped its trains; put it back or dismantle this line"
        if not f.get("red") and (r["trenes"] > 1 or r["ajenas"]): return t, "DANGER of collision: another train or another track was joined to this line. The program stopped its train; remove what was joined"
        if f.get("tanques") and (z := self.sin_luz(n, {"pump"})): return t, f"{len(z)} of its pumps, around ({z[0][0]:.0f},{z[0][1]:.0f}), get no electricity: use power on {n} and check its poles and generators"
        falta = r["bajo"] or r["poco"] and r["res_min"] < r["min"]
        return t, (f"low on fuel ({r['fuel']}/{r['cap']} in the locomotives, {r['reserva']} in its fuel chests; without fuel its trains stay in the station): {echa}" if falta else f"a locomotive is out of fuel ({r['fuel']}/{r['cap']} in the locomotives, {r['reserva']} in its fuel chests): {echa}") if falta or r["seca"] else "the train finds no path: its track is broken" if r["estado"] == "no_path" else f"{' and '.join(ya)} no longer exists, so {'nothing loads the train' if len(ya) == len(o.split(' and ')) else 'one of its wagons gets nothing'}" if o and (ya := [d for d in o.split(" and ") if d not in self.F]) else ""
