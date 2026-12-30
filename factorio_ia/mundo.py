"""Manos en la partida: traza cintas, tubos y postes por el mapa real sin tocar lo que ya hay, y lo paga todo con materiales de la partida."""
import copy, heapq, json, math, time
from collections import Counter
from . import config
from .sandbox import Rcon, texto_lua
from .planoteca import Planoteca
from .planos import PUERTA
from .trenes import Trenes
from .unir import Plano, NoSeUne, PASO, SALTO, N, E, S, O
l_ = lambda x: x if isinstance(x, list) else []

POSTES = (("medium-electric-pole", 9, 3.5), ("small-electric-pole", 7.5, 2.5))      # nombre, largo del cable, zona que cubre
LANZALLAMAS = "flamethrower-turret"
TOPE_MANO = 900      # segundos máximos de trabajo a mano en una sola acción (15 min): evita bloqueos largos y timeouts
class Precio(Exception): pass      # corta una obra justo antes de pagarla, cuando solo se quiere saber lo que cuesta
class NoCabe(Exception): pass      # no hay sitio en esa cinta, pero puede haberlo en otra
class NoSePuede(Exception): mal = ()      # mal: las piezas que el juego no deja poner, si es por eso
def es_lanzallamas(f): return f.get("clase") == "defence" and f.get("item") == LANZALLAMAS
def es_campo(f): return f.get("clase") == "defence" and f.get("item") == "land-mine"

def distancia_caja(p, c):
    x, y = p; a, b, d, e = c
    return math.hypot(max(a - x, 0, x - d), max(b - y, 0, y - e))

class ZonaObra:
    def __init__(self, punto, borde=None): self.punto, self.borde = punto, borde
    def admite(self, caja):
        if self.borde is None: return True
        eje, lado = self.borde
        return lado * (caja[eje + (2 if lado < 0 else 0)] - self.punto[eje]) >= 0
    def orden(self, caja):
        return distancia_caja(self.punto, caja), math.dist(self.punto, ((caja[0] + caja[2]) / 2, (caja[1] + caja[3]) / 2))
    @staticmethod
    def comprueba(d=None, limite=150, en=None):
        if d is None: raise NoSePuede("there is no valid spot on the explored map for the requested area")
        if d > limite: raise NoSePuede(f"no valid spot within {limite} tiles of the requested point; the closest is {d:.0f} tiles away" + (f", around ({en[0]:.0f},{en[1]:.0f}). Send that point as near to use it, or leave near out for the best free spot anywhere" if en else ""))

LEE = '''local fl0=math.floor local s=game.surfaces.nauvis local A={{%d,%d},{%d,%d}} local propias=%s local o={b={},r={},t={},u={},q={},f={},m={},agua={},p={}}
local minas=%s local huella_mineral=%s
for _,e in pairs(s.find_entities_filtered{type="resource",area=A}) do
 if huella_mineral then local b=e.bounding_box for x=fl0(b.left_top.x+.01),math.ceil(b.right_bottom.x-.01)-1 do for y=fl0(b.left_top.y+.01),math.ceil(b.right_bottom.y-.01)-1 do o.m[#o.m+1]={x,y} end end
 else o.m[#o.m+1]={fl0(e.position.x),fl0(e.position.y)} end end
local libre={resource=1,character=1,unit=1,corpse=1,["item-entity"]=1,fish=1,tree=1,["simple-entity"]=1,["character-corpse"]=1,["highlight-box"]=1,["flying-text"]=1,["item-request-proxy"]=1,smoke=1,["smoke-with-trigger"]=1,fire=1,sticker=1,projectile=1,stream=1,explosion=1,["particle-source"]=1,["spider-leg"]=1,["logistic-robot"]=1,["construction-robot"]=1,["rail-remnants"]=1,["optimized-decorative"]=1,["deconstructible-tile-proxy"]=1,["tile-ghost"]=1}
local curva={["curved-rail-a"]=1,["curved-rail-b"]=1,["half-diagonal-rail"]=1,cliff=1}
local V={[0]={0,-1},[4]={1,0},[8]={0,1},[12]={-1,0}} local fl=math.floor
for _,e in pairs(s.find_entities(A)) do if not libre[e.type] and not (minas and (e.type=="land-mine" or e.type=="entity-ghost" and e.ghost_type=="land-mine") and minas[e.position.x..","..e.position.y] and e.force.name=="player") then local b=e.bounding_box
 if propias and e.force.name=="player" then o.p[#o.p+1]={fl(b.left_top.x+.05),fl(b.left_top.y+.05),fl(b.right_bottom.x-.05),fl(b.right_bottom.y-.05)} end
 if curva[e.type] or propias and (e.type:find("curved-rail",1,true) or e.type:find("half-diagonal-rail",1,true)) then for _,q in pairs{b,e.secondary_bounding_box} do o.r[#o.r+1]={q.left_top.x,q.left_top.y,q.right_bottom.x,q.right_bottom.y,q.orientation or 0,e.type=="cliff"} end
 else o.b[#o.b+1]={fl(b.left_top.x+.05),fl(b.left_top.y+.05),fl(b.right_bottom.x-.05),fl(b.right_bottom.y-.05)} end
 local v=V[e.direction]
 if (e.type=="transport-belt" or e.type=="loader" or e.type=="loader-1x1" or e.type=="splitter" or (e.type=="underground-belt" and e.belt_to_ground_type=="output")) and v then o.q[#o.q+1]={fl(e.position.x+v[1]),fl(e.position.y+v[2])} end
 if e.type=="inserter" then o.q[#o.q+1]={fl(e.drop_position.x),fl(e.drop_position.y)} end
 if e.type=="underground-belt" and e.belt_to_ground_type=="input" and e.underground_belt_neighbour then local n=e.underground_belt_neighbour o.u[#o.u+1]={0,fl(e.position.x),fl(e.position.y),fl(n.position.x),fl(n.position.y)} end
 if e.fluids_count and e.fluids_count>0 then for i=1,e.fluids_count do local ok,c=pcall(function() return e.get_fluid_box_pipe_connections(i) end) local x=e.get_fluid(i) for _,k in pairs(ok and c or {}) do
  if k.connection_type=="underground" then local n=k.target if n then o.u[#o.u+1]={1,fl(e.position.x),fl(e.position.y),fl(n.position.x),fl(n.position.y)} end elseif k.target_position and e.type~="pipe" and e.type~="pipe-to-ground" and e.type~="infinity-pipe" then o.f[#o.f+1]={fl(k.target_position.x),fl(k.target_position.y)} end end
  if e.type=="pipe" or e.type=="pipe-to-ground" or e.type=="infinity-pipe" then o.t[#o.t+1]={fl(e.position.x),fl(e.position.y),x and x.name or "?"} end end end end end
for _,t in pairs(s.find_tiles_filtered{area=A,collision_mask="water_tile"}) do o.agua[#o.agua+1]={t.position.x,t.position.y} end
rcon.print(helpers.table_to_json(o))'''

TIERRA = 8      # lo que pesa echar tierra en una casilla (50 de piedra) frente a una casilla de cinta

class Mapa(Plano):
    """Un trozo del mapa real como el papel del trazador."""
    def __init__(self, r, caja, propias=False, aparta=(), huella_mineral=False):
        super().__init__(); self.limites = caja; x0, y0, x1, y1 = caja
        minas = f"helpers.json_to_table({texto_lua({f'{x},{y}': True for x, y in aparta})})" if aparta else "nil"
        t = r.lua((LEE % (x0 - 2, y0 - 2, x1 + 3, y1 + 3, str(propias).lower(), minas, str(huella_mineral).lower())).replace("\n", " ")).strip()
        if not t.startswith("{"): raise RuntimeError(t[:400])
        d = json.loads(t); l = lambda k: d.get(k) or []
        for a, b, c, e in l("b"): self.lleno.update((x, y) for x in range(a, c + 1) for y in range(b, e + 1))
        self.propias = {(x, y) for a, b, c, e in l("p") for x in range(a, c + 1) for y in range(b, e + 1)}
        self.natural = {tuple(c) for c in l("agua")}; self.agua = self.natural - self.lleno; self.lleno |= self.natural; self.vias_curvas = set()
        for x1, y1, x2, y2, ori, acantilado in l("r"):
            cx, cy, hx, hy = (x1 + x2) / 2, (y1 + y2) / 2, (x2 - x1) / 2, (y2 - y1) / 2
            ang = ori * 2 * math.pi; ca, sa = math.cos(ang), math.sin(ang); rx, ry = abs(ca) * hx + abs(sa) * hy, abs(sa) * hx + abs(ca) * hy; th = .4; p = th * (abs(ca) + abs(sa))
            for x in range(math.floor(cx - rx - th), math.ceil(cx + rx + th)):
                for y in range(math.floor(cy - ry - th), math.ceil(cy + ry + th)):
                    dx, dy = x + .5 - cx, y + .5 - cy
                    if abs(dx) < rx + th and abs(dy) < ry + th and abs(dx * ca + dy * sa) < hx + p and abs(-dx * sa + dy * ca) < hy + p:
                        self.lleno.add((x, y)); (self.natural if acantilado else self.vias_curvas).add((x, y))
        self.fijo = set(self.lleno); self.delante = {tuple(c) for c in l("q")}; self.lleno |= self.delante
        for x, y, f in l("t"): self.tubos[x, y] = f
        self.agua -= self.delante; self.puertos = {tuple(c) for c in l("f")}; self.mineral = {tuple(c) for c in l("m")}
        for k, a, b, c, e in l("u"):
            (a, b), (c, e) = sorted(((a, b), (c, e))); q = {((4 if b == e else 0), (x, y)) for x in range(a, c + 1) for y in range(b, e + 1)}
            (self.tubo_bajo if k else self.tramos).update(q)
    relleno = frozenset()      # casillas de agua que se pueden pisar echando tierra
    def con_tierra(self):
        """Deja pisar el agua libre, a su precio: el trazador cruza por debajo todo lo que puede y solo sale en parches de dos casillas."""
        self.relleno = frozenset(self.agua & self.lleno); self.lleno -= self.relleno; self.fijo -= self.relleno
    def larga(self, desde, dire, meta, dir_meta, tipo, nom):
        """Como 'cinta', para distancias grandes: primero sin vigilar los cruces consigo misma, y si los hay, con cuidado."""
        salto = 0 if tipo in getattr(self, "sin_salto", ()) else SALTO[tipo]; h = lambda c: 1.15 * (abs(c[0] - meta[0]) + abs(c[1] - meta[1])); cola, coste, de, k, fin = [(h(desde), 0, 0, desde, dire)], {(desde, dire): 0}, {}, 0, None
        libre = lambda c: c == meta or c not in self.lleno and self.dentro(c); caro = {**dict.fromkeys(getattr(self, "mineral", ()), 3), **dict.fromkeys(self.relleno, TIERRA)}      # una cinta encima del mineral quita sitio a los taladros: mejor rodearlo o ir por debajo
        if abs(desde[0] - meta[0]) + abs(desde[1] - meta[1]) > 80 and (tope := self.llega(desde, meta, dir_meta, salto)):      # destino encerrado: sin esto se recorre medio mapa para nada
            self.paro = (tope, False); raise NoSeUne(nom)
        # el mismo recorrido de siempre, sin llamadas en el bucle: en una línea de 400 casillas se pasa por aquí millones de veces
        lleno, dentro, tramos, mete, saca, INF = self.lleno, self.dentro, self.tramos, heapq.heappush, heapq.heappop, 1e9; mx, my = meta; visto = {meta: True}
        giros = {d: [(d2, 1 + (d2 != d) * .8) for d2 in PASO if d2 != (d + 8) % 16] for d in PASO}
        def hueco(c):
            r = visto[c] = c not in lleno and dentro(c); return r
        while cola:
            _, g, _, c, d = saca(cola)
            if c == meta and d == dir_meta: fin = (c, d); break
            if g > coste[c, d] or c == meta: continue
            dx, dy = PASO[d]; nx, ny = n = (c[0] + dx, c[1] + dy)
            if not (visto[n] if n in visto else hueco(n)): continue
            t_n = caro.get(n, 0); hn = 1.15 * (abs(nx - mx) + abs(ny - my)); es = n == meta
            for d2, q in giros[d]:
                if es and d2 != dir_meta: continue
                g2 = g + (q + t_n); st = n, d2
                if g2 < coste.get(st, INF): coste[st] = g2; de[st] = (c, d, None); k += 1; mete(cola, (g2 + hn, g2, k, n, d2))
            if es or not salto: continue
            e8 = d % 8
            if (e8, n) in tramos or (e8, (nx + dx, ny + dy)) in tramos: continue
            for j in range(2, salto + 1):
                s = (nx + dx * j, ny + dy * j)
                if (e8, s) in tramos: break
                if s != meta and (visto[s] if s in visto else hueco(s)):
                    g2 = g + (6 + j * .6 + t_n + caro.get(s, 0)); st = s, d
                    if g2 < coste.get(st, INF): coste[st] = g2; de[st] = (c, d, (n, s)); k += 1; mete(cola, (g2 + 1.15 * (abs(s[0] - mx) + abs(s[1] - my)), g2, k, s, d))
        if not fin:
            self.paro = ((desde[0] + PASO[dire][0], desde[1] + PASO[dire][1]), True) if len(coste) == 1 else (min(coste, key=lambda st: abs(st[0][0] - meta[0]) + abs(st[0][1] - meta[1]))[0], False)
            raise NoSeUne(nom)
        P, st, pis = [], fin, [desde]
        while st in de:
            c, d, bajo = de[st]; P.append((st, d, bajo)); pis += list(bajo) if bajo else [st[0]]; st = (c, d)
        if len(set(pis)) < len(pis): return self.cinta(desde, dire, meta, dir_meta, tipo, nom, 10_000_000 if abs(desde[0] - meta[0]) + abs(desde[1] - meta[1]) > 80 else None)
        for st, d, bajo in P:
            if bajo:
                for z, boca in zip(bajo, ("input", "output")): self.pon({"name": tipo.replace("transport-belt", "underground-belt"), "x": z[0] + .5, "y": z[1] + .5, "dir": d, "boca": boca, "id": nom})
                (ax, ay), (bx, by) = sorted(bajo); self.tramos.update((d % 8, (x, y)) for x in range(ax, bx + 1) for y in range(ay, by + 1))
            else: self.pon({"name": tipo, "x": st[0][0] + .5, "y": st[0][1] + .5, "dir": st[1], "id": nom})
    def llega(self, desde, meta, dir_meta, salto):
        """¿Puede llegar una cinta a 'meta'? Va hacia atrás desde el destino, primero hacia donde está 'desde'. Con camino casi va derecho; si el destino está encerrado, se agota pronto en vez de recorrer medio mapa hacia delante. Devuelve None si llega (o no se sabe), o la casilla más cercana a 'desde' de la que no se pasa."""
        lleno, dentro, tramos = self.lleno, self.dentro, self.tramos; dx0, dy0 = desde; visto = {desde: True}
        def libre(c):
            r = visto.get(c)
            if r is None: r = visto[c] = c not in lleno and dentro(c)
            return r
        lejos = lambda c: abs(c[0] - dx0) + abs(c[1] - dy0); cola, vis, mejor = [(lejos(meta), 0, meta, dir_meta)], {(meta, dir_meta)}, meta; k = 0; antes = {e: [(d, *PASO[d]) for d in PASO if d != (e + 8) % 16] for e in PASO}
        while cola:
            _, _, m, e = heapq.heappop(cola); x, y = m
            if len(vis) > 400000: return None
            for d, dx, dy in antes[e]:
                L = [(x - dx, y - dy)]
                if d == e and m != meta and salto:
                    d8 = d % 8
                    if (d8, m) not in tramos and (d8, L[0]) not in tramos:
                        for q in range(2, salto + 1):
                            n = (x - dx * q, y - dy * q)
                            if (d8, n) in tramos: break
                            if libre(n): L.append((n[0] - dx, n[1] - dy))
                for c in L:
                    if (c, d) in vis or not libre(c): continue
                    if c == desde: return None
                    vis.add((c, d)); k += 1; z = lejos(c); heapq.heappush(cola, (z, k, c, d))
                    if z < lejos(mejor): mejor = c
        return mejor
    def llegan(self, meta, dir_meta, tipo):
        """Desde dónde puede llegar una cinta a 'meta': función (casilla, dirección) -> bool. Recorre una sola vez hacia atrás desde el destino; cuenta los tramos subterráneos ya ocupados, como hace larga."""
        salto = 0 if tipo in getattr(self, "sin_salto", ()) else SALTO[tipo]; libre = lambda c: c not in self.lleno and self.dentro(c); pila, vis = [(meta, dir_meta)], {(meta, dir_meta)}
        while pila:
            (x, y), e = pila.pop()
            for d, (dx, dy) in PASO.items():
                if d == (e + 8) % 16: continue
                antes = [(x - dx, y - dy)]
                if d == e and (x, y) != meta:
                    for j in range(1, salto + 1):
                        if (d % 8, (x - dx * j, y - dy * j)) in self.tramos or j == 1 and (d % 8, (x, y)) in self.tramos: break
                        if j > 1 and libre((x - dx * j, y - dy * j)): antes.append((x - dx * (j + 1), y - dy * (j + 1)))
                for c in antes:
                    if (c, d) not in vis and libre(c): vis.add((c, d)); pila.append((c, d))
        def desde(c, d):
            dx, dy = PASO[d]; n = (c[0] + dx, c[1] + dy)
            return n == meta and d in (dir_meta, (dir_meta + 4) % 16, (dir_meta + 12) % 16) or libre(n) and (any((n, d2) in vis for d2 in PASO if d2 != (d + 8) % 16) or any(((n[0] + dx * j, n[1] + dy * j), d) in vis and not any((d % 8, (n[0] + dx * i, n[1] + dy * i)) in self.tramos for i in range(j + 1)) for j in range(2, salto + 1)))
        return desde
    def sale(self, desde, dire, tipo, tapa=(), lejos=16):
        """¿Puede salir una cinta desde ahí al menos 'lejos' casillas (también bajo tierra)?"""
        salto = 0 if tipo in getattr(self, "sin_salto", ()) else SALTO[tipo]; libre = lambda c: c not in self.lleno and c not in tapa and self.dentro(c)
        pila, vis, pasos = [(desde, dire)], {(desde, dire)}, 0
        while pila and pasos < 2000:
            c, d = pila.pop(); pasos += 1; dx, dy = PASO[d]; n = (c[0] + dx, c[1] + dy)
            if not libre(n): continue
            if abs(n[0] - desde[0]) + abs(n[1] - desde[1]) >= lejos: return True
            ops = [(n, d2) for d2 in PASO if d2 != (d + 8) % 16 and d2 != d]
            for j in range(2, salto + 1):
                s = (n[0] + dx * j, n[1] + dy * j)
                if any((d % 8, (n[0] + dx * i, n[1] + dy * i)) in self.tramos for i in range(j + 1)): break
                if libre(s):
                    if abs(s[0] - desde[0]) + abs(s[1] - desde[1]) >= lejos: return True
                    ops.append((s, d))
            ops.append((n, d))
            for q in ops:
                if q not in vis: vis.add(q); pila.append(q)
        return False

class Mundo(Planoteca, Trenes):
    def __init__(self, C, T):
        """C: Consulta de la partida; T: Terreno de la partida."""
        self.r = Rcon(config.puerto("partida_rcon")); self.r.lua("rcon.print(1)"); self.C, self.T = C, T; self.F = json.loads(self.r.lua('rcon.print(remote.call("companero_ia","registro"))')); self.hechas_mano = Counter(); self.hechas_todo = Counter()
    def mod(self, f, **d):
        if self.presu is not None and f in self.CAMBIAN: raise Precio      # mirar precios no toca la partida
        t = self.r.lua(f'rcon.print(remote.call("companero_ia","{f}",{texto_lua(d)}))')
        if not t.startswith(("{", "[")): raise RuntimeError(t[:500])
        return json.loads(t)
    def L(self, c): return self.r.lua(c.replace("\n", " ")).strip()
    def J(self, c):
        t = self.L(c)
        if not t.startswith(("{", "[")): raise RuntimeError(t[:500])
        return json.loads(t)
    def sin_salto(self):
        """Cintas cuyo tramo subterráneo aún no está desbloqueado: con ellas se rodea por la superficie."""
        R = self.C.d.get("recetas", {}); return {t for t in SALTO if not R.get(t.replace("transport-belt", "underground-belt"), {"ok": True}).get("ok")}
    def _puestos_minas(self): return [p[1:3] for f in self.F.values() if es_campo(f) for p in f["piezas"]]
    def mapa(self, caja, salvo=None, propias=False, huella_mineral=False):
        """El mapa con las casillas que harán falta más tarde para lo que aún no está conectado. salvo: la entrada que se conecta ahora, que sí puede usar las suyas."""
        x0, y0, x1, y1 = caja; minas = [] if propias else [p for p in self._puestos_minas() if x0 - 2 <= p[0] <= x1 + 3 and y0 - 2 <= p[1] <= y1 + 3]
        M = Mapa(self.r, caja, propias, minas, huella_mineral); M.sin_salto = self.sin_salto()
        for f in self.F.values():
            for r in f.get("reserva", []):      # por donde entrará cada ciencia a un bloque de laboratorios
                if tuple(r[0]) != self.usa: M.lleno |= set(map(tuple, r))
            for b in f.get("bocas", ()) if f is not self.F.get(self.usa_plano) else ():      # por donde entrará cada cinta de un plano
                if not set(b["items"]) & set(f["conectado"]): M.lleno |= {(b["c"][0] - PASO[b["d"]][0] * i, b["c"][1] - PASO[b["d"]][1] * i) for i in range(3)}
            for e in f["entra"]:
                x, y = e["c"]
                if e is salvo: continue
                if "d" in e:
                    dx, dy = PASO[e["d"]]
                    if (x - dx, y - dy) != self.usa and not set(e["lados"].values()) & set(f["conectado"]): M.lleno |= {(x - i * dx, y - i * dy) for i in range(1, 4)}
                    continue
                if not e["mezcla"]: M.lleno |= {(x - i, y) for i in range(1, 5)}; continue
                for k, v in e["lados"].items():
                    if v not in f["conectado"]: s = -1 if k == "1" else 1; M.lleno |= {(e["mezcla"][0], e["mezcla"][1] + s), (e["mezcla"][0], e["mezcla"][1] + 2 * s)}
            if f["sale"] and f["sale"].get("tipo") != "pipe" and tuple(f["sale"]["c"]) != self.usa_sale and not f.get("destino") and "labs" not in f["conectado"]:
                dx, dy = PASO[f["sale"].get("d", E)]; M.lleno |= {(f["sale"]["c"][0] + dx * i, f["sale"]["c"][1] + dy * i) for i in (1, 2)}
        return M
    def guarda(self):
        if self.presu is None: self.r.lua(f'remote.call("companero_ia","registro",{texto_lua(self.F)})')
    def nueva(self, **f):
        """Apunta una construcción y le da nombre. Los nombres no se reutilizan."""
        n = f"F{max([int(k[1:]) for k in self.F] + [int(self.C.d.get('ultima', 0))]) + 1}"; self.C.d["ultima"] = int(n[1:])
        self.F[n] = {"clase": "factory", "item": None, "por_min": 0, "entra": [], "fluidos": [], "sale": None, "conectado": [], "piezas": [], **f}; self.guarda(); return n
    @staticmethod
    def _caja_de(ents): X, Y = [e["x"] for e in ents], [e["y"] for e in ents]; return [math.floor(min(X)) - 2, math.floor(min(Y)) - 2, math.ceil(max(X)) + 2, math.ceil(max(Y)) + 2]
    def fabrica(self, item, por_min, ents, dx, dy, tope=None, al_colocar=False):
        """Pone en el mapa una fábrica ya probada en el simulador, sin generador ni suministros de prueba. Devuelve (nombre, resultado de pagar)."""
        R, entra, flu, sale = [], [], [], None
        for e in ents:
            if e["name"] == "electric-energy-interface": continue
            q = {k: e[k] for k in ("name", "dir", "boca", "recipe", "pickup", "drop") if k in e}; q["x"], q["y"] = e["x"] + dx, e["y"] + dy
            if q["name"] == "infinity-pipe": q["name"] = "pipe"
            c = [math.floor(q["x"]), math.floor(q["y"])]; R.append(q)
            if e.get("source"): entra.append({"c": c, "tipo": e["name"], "lados": e["source"], "mezcla": None})
            if e.get("fuente"): flu.append({"c": c, "fluido": e["fuente"]})
            if e.get("sink") or e.get("sumidero"): sale = {"c": c, "tipo": q["name"]}
        g = self.construye(R, al_colocar=al_colocar); return self.nueva(item=item, por_min=por_min, **({"tope": tope} if tope else {}), entra=entra, fluidos=flu, sale=sale, caja=self._caja_de(R), piezas=self._lista(R)), g
    @staticmethod
    def _lista(ents): return [[e["name"], e["x"], e["y"], *([e["dir"]] if e["name"] in ("straight-rail", "gate", LANZALLAMAS, "pipe-to-ground") and "dir" in e else [])] for e in ents if not e.get("cambia")]

    # --- materiales: de la bolsa, los cofres y los inventarios; lo que falte se fabrica a mano con lo que haya, y eso lleva su tiempo
    def cuentas(self, cuenta, fundir=False, forzar=None, todo=False, tiempos=None):
        """Qué se gasta para tener esas cosas: (gasto, lo fabricado a mano, segundos, lo que falta). forzar: fabricarlas aunque ya las haya. todo: contar también lo que aún no está desbloqueado."""
        T = self.mod("materiales"); T = T if isinstance(T, dict) else {}; gasto, falta, hecho, seg = Counter(), Counter(), Counter(), 0.0
        hornos = min(8, sum(T.get(h, 0) for h in ("stone-furnace", "steel-furnace"))) if fundir else 0
        if todo: hornos = max(1, hornos)
        sobra = Counter()      # las recetas que dan varias piezas: lo que no se usa aquí vale para lo siguiente, y al final vuelve a la bolsa
        def coge(i, n, nivel=0, forzar=False):
            nonlocal seg
            if not forzar: ya = min(n, sobra[i]); sobra[i] -= ya; n -= ya
            hay = 0 if forzar else min(n, max(0, T.get(i, 0) - gasto[i])); gasto[i] += hay; n -= hay
            if n <= 0: return
            r = self.C.receta(i) if nivel < 9 else None; R = self.C.d["recetas"].get(r) if r else None
            funde = bool(R) and "smelting" in R["cat"] and hornos > 0
            if not R or not (R["ok"] or todo) or not ("crafting" in R["cat"] or funde) or any(g in self.C.d["fluidos"] for g in (*R["e"], *R["p"])): falta[i] += n; return
            v = math.ceil(n / R["p"][i] - 1e-9); s = v * R["s"] / (hornos if funde else 1); seg += s; hecho[i] += v * R["p"][i]; sobra[i] += v * R["p"][i] - n
            if tiempos is not None: tiempos[i] = tiempos.get(i, 0) + s
            for a, q in R["e"].items(): coge(a, v * q, nivel + 1)
            if funde: coge("coal", v * R["s"] * 0.0225, nivel + 1)       # un horno de piedra gasta 90 kW
        for i, n in cuenta.items(): coge(i, n, 0, fundir if forzar is None else forzar)
        self.sobra = {i: math.floor(n + 1e-9) for i, n in sobra.items() if n > 1 - 1e-9}
        return {i: math.ceil(n - 1e-9) for i, n in gasto.items() if n > 1e-9}, dict(hecho), seg, {i: math.ceil(n - 1e-9) for i, n in falta.items()}
    sobra, debe = {}, {}      # debe: lo que no se pudo cobrar al colocar algo; se cobra antes de lo siguiente
    segundos = mano_seg = mano_min = 0.0      # segundos pendientes de correr; segundos y minutos ya corridos en esta acción
    _corre = None      # lo enlaza Partida para correr el tiempo de fabricación a mano antes de colocar
    def _avanza(self, seg):
        self.segundos += seg
        if self._corre and self.segundos >= 1:
            s = self.segundos; self.segundos = 0.0; self.mano_seg += s; self.mano_min += self._corre(s / 60)
    @staticmethod
    def _aviso_hechas(hechas):
        return ". What was crafted stays in stock: " + ", ".join(f"{n:g} {i}" for i, n in hechas.items()) if hechas else ""
    presu = None      # un contador mientras solo se mira lo que costaría una obra
    CAMBIAN = {"piezas", "cobra", "desmonta"}
    def precio(self, obra):
        """Lo que costaría una obra, con el plano de verdad pero sin poner ni cobrar nada. None si no se puede hacer o si no hay nada que pagar."""
        antes, self.F, self.presu = self.F, copy.deepcopy(self.F), Counter(); seg, echada = (self.segundos, self.mano_seg, self.mano_min), self.echada
        try: obra()
        except Precio: return +self.presu or None
        except (NoSePuede, NoCabe): return None
        finally: self.F, self.presu, self.usa_plano, self.usa, self.usa_sale = antes, None, None, None, None; (self.segundos, self.mano_seg, self.mano_min), self.echada = seg, echada
        return None
    def por_pagar(self, n, tope=4):
        """[(qué, lo que cuesta)] de todo lo que le falta a una construcción para funcionar y se puede hacer ya."""
        f = self.F[n]; R = []; fin = time.time() + tope; flu = self.C.d["fluidos"]
        def mira(que, obra):
            if time.time() < fin and (c := self.precio(obra)): R.append((que, c))
        if "power" not in f["conectado"] and f["clase"] in ("factory", "mine", "labs", "power"): mira("power", lambda: self.luz(n))
        for i in self.entradas(f):
            if i not in f["conectado"] and i not in flu and f["clase"] in ("factory", "power"): mira(f"connect {i}", lambda: self.conecta(i, n))
        if f["clase"] in ("mine", "factory") and f["sale"] and f["item"] not in flu and not f.get("destino") and not f.get("ramas") and "labs" not in f["conectado"]:
            for k in [k for k, q in self.F.items() if k != n and q["clase"] in ("factory", "power") and f["item"] in self.entradas(q) and f["item"] not in q["conectado"]][:2]: mira(f"connect {f['item']} to {k}", lambda: self.conecta(f["item"], k, n))
            if f["item"].endswith("-science-pack") and any(q["clase"] == "labs" for q in self.F.values()): mira(f"connect {f['item']} to labs", lambda: self.conecta(f["item"], "labs", n))
        return R
    def texto_por_pagar(self, n, fallo=False):
        """Para recogerlo todo en un viaje en vez de descubrirlo paso a paso. Nada si el almacén ya llega, o si es lo mismo que acaba de decir el rechazo."""
        P = self.por_pagar(n)
        if not P or fallo and len(P) == 1: return ""
        tot = sum((c for _, c in P), Counter())
        if not self.cuentas(tot, fundir=True, forzar=False)[3]: return ""
        falta = self.a_mano(tot, "all of it").removeprefix(". ")
        return f" To get {n} working you still have to pay for: " + "; ".join(f"{q}: {', '.join(f'{v} {i}' for i, v in c.most_common(5))}" for q, c in P) + "." + (f" {falta}." if falta else "")
    def _paga(self, cuenta, tope=True, al_colocar=False, tanques=False, vuelta=0):
        if self.presu is not None:
            def nada(): return {}
            nada.hecho = False; return {}, nada, nada
        if self.debe: self.debe = self.mod("cobra", q=self.debe).get("falta") or {}
        if self.debe: raise NoSePuede("something already placed is not fully paid: first get " + ", ".join(f"{n} {i}" for i, n in self.debe.items()))
        c = {i: n for i, n in cuenta.items() if n > 0}
        tiempos = {}; g, hecho, seg, falta = self.cuentas(c, tiempos=tiempos); modo = {}
        if falta:                                  # con mineral en la bolsa y un horno, las placas también se hacen a mano
            tiempos.clear(); modo = {"fundir": True, "forzar": False}; g, hecho, seg, f2 = self.cuentas(c, tiempos=tiempos, **modo)
            if f2: raise NoSePuede("not enough materials: missing " + ", ".join(f"{n:g} {i}" + self._bloqueado(i) for i, n in falta.items()) + " (not in the chests and it cannot be made by hand from what there is)" + self.a_mano(c) + self._esperar(falta))
        tot = self.mano_seg + self.segundos + seg
        if tope and tot > TOPE_MANO:
            T = self.mod("materiales"); hornos = min(8, sum((T if isinstance(T, dict) else {}).get(h, 0) for h in ("stone-furnace", "steel-furnace")))
            funde = [i for i in hecho if "smelting" in (self.C.d["recetas"].get(self.C.receta(i) or "") or {"cat": ()})["cat"]]
            if falta: raise NoSePuede("not enough ready materials: missing " + ", ".join(f"{n:g} {i}" for i, n in falta.items()) + f"; making everything missing by hand would take {tot / 60:.0f} minutes (limit is {TOPE_MANO // 60} minutes per action" + (f", including smelting {', '.join(f'{hecho[i]:g} {i}' for i in funde)} in {hornos} furnace{'s' * (hornos != 1)} in stock; up to 8 stone/steel furnaces work in parallel" if funde else "") + ")" + self._esperar(falta))
            raise NoSePuede(f"making the missing pieces by hand would take {tot / 60:.0f} minutes (limit is {TOPE_MANO // 60} minutes per action; it would craft {', '.join(f'{n:g} {i}' for i, n in Counter(hecho).most_common(5))})" + (self._esperar(hecho) or f". Craft part of it first in other actions, or have a factory of {max(hecho, key=hecho.get)} fill stock" if hecho else ""))
        sobra = self.sobra
        sale = {i: v for i in set(c) | set(sobra) if (v := c.get(i, 0) + sobra.get(i, 0) - g.get(i, 0)) > 0}
        toma = {i: v for i in g if (v := g[i] - c.get(i, 0) - sobra.get(i, 0)) > 0}
        hechas_c = {i: min(v, c[i]) for i, v in sale.items() if i in c}
        def prepara():
            nonlocal seg, sobra
            if not hecho: return {}
            if al_colocar:      # el juego puede rechazar el sitio: se corre el tiempo, pero se cobra solo si las piezas quedan puestas
                self._avanza(seg); T = self.mod("materiales") or {}
                for _ in range(3):      # las máquinas cogen del almacén mientras se fabrica: se cuenta otra vez con lo que queda
                    if not any(T.get(i, 0) < n for i, n in g.items()): break
                    t2 = {}; g2, h2, s2, f2 = self.cuentas(c, tiempos=t2, **modo)
                    if f2 or self.mano_seg + self.segundos + max(0, s2 - seg) > TOPE_MANO: break
                    for viejo, nuevo in ((g, g2), (hecho, h2), (tiempos, t2)): viejo.clear(); viejo.update(nuevo)
                    sobra = self.sobra; mas, seg = max(0, s2 - seg), max(seg, s2); self._avanza(mas); T = self.mod("materiales") or {}
                if f_ := {i: n - T.get(i, 0) for i, n in g.items() if T.get(i, 0) < n}:
                    raise NoSePuede("while crafting, stock lost " + ", ".join(f"{n:g} {i}" for i, n in f_.items()) + ", so nothing was built")
                return {}
            if toma: r1 = self.mod("cobra", q=toma); self.debe = r1.get("falta") or {}
            self._avanza(seg)
            r2 = self.mod("cobra", q={}, sale=sale, cuenta=hecho, tiempos=tiempos); self.nuevas += r2["nuevas"] or []
            self.hechas_mano.update(hechas_c); self.hechas_todo.update(hechas_c)
            T = self.mod("materiales"); T = T if isinstance(T, dict) else {}
            if vuelta < 3 and any(T.get(i, 0) < n for i, n in c.items()):      # lo que las máquinas han cogido del almacén mientras tanto se fabrica también
                try:
                    g2, otra, _ = self._paga(c, tope, vuelta=vuelta + 1); mas = otra()
                    for i, n in g2.items():
                        if (v := n - c.get(i, 0)) > 0: g[i] = g.get(i, 0) + v
                    return {i: sale.get(i, 0) + mas.get(i, 0) for i in {**sale, **mas}}
                except NoSePuede: T = self.mod("materiales") or {}
            if (f_ := {i: n - T.get(i, 0) for i, n in c.items() if T.get(i, 0) < n}):
                raise NoSePuede("while crafting, stock lost " + ", ".join(f"{n:g} {i}" for i, n in f_.items()) + ", so nothing was built" + self._aviso_hechas(sale))
            return sale
        prepara.hecho = bool(hecho)
        def cobra_hecho():
            if not c: return
            extra = {"tanques": True} if tanques else {}
            if al_colocar and hecho:
                r = self.mod("cobra", q=g, sale=sobra, cuenta=hecho, tiempos=tiempos, **extra); self.debe = r.get("falta") or {}; self.nuevas += r["nuevas"] or []; self.hechas_todo.update(hechas_c); return r
            r = self.mod("cobra", q=dict(c), **extra); self.debe = r.get("falta") or {}
            for i, n in c.items():
                if self.hechas_mano.get(i):
                    self.hechas_mano[i] -= min(self.hechas_mano[i], n)
                    if not self.hechas_mano[i]: self.hechas_mano.pop(i, None)
            return r
        return g, prepara, cobra_hecho
    def paga(self, cuenta, tope=True):
        g, prepara, cobra_hecho = self._paga(cuenta, tope)
        def cobra(): prepara(); cobra_hecho()
        return g, cobra
    def _bloqueado(self, item):
        """Si la receta aún no está desbloqueada, con qué se desbloquea."""
        t = self.L('''local f=game.forces.player local o,o2="","" for _,r in pairs(f.recipes) do if not r.enabled then for _,p in pairs(r.products) do if p.name=="%s" then for n,t in pairs(f.technologies) do if o=="" then for _,e in pairs(t.prototype.effects) do if e.type=="unlock-recipe" and e.recipe==r.name then if not t.researched then o=n elseif o2=="" then o2=n end end end end end end end elseif r.enabled then for _,p in pairs(r.products) do if p.name=="%s" then rcon.print("") return end end end end rcon.print(o~="" and o or o2)''' % (item, item)).strip()
        if t and (q := self.abre_haciendo(t)): return f" [LOCKED: {q}]"
        return f" [LOCKED: research {t} first]" if t else ""
    def abre_haciendo(self, tec):
        """Cómo se abre una tecnología que no pide ciencia sino hacer algo, con lo que llevas; "" si se investiga con ciencia."""
        d = self.J('''local t=game.forces.player.technologies["%s"] local o={} if t and not t.researched and t.prototype.research_trigger then local g=t.prototype.research_trigger local h=remote.call("companero_ia","hecho") o={tipo=g.type,n=g.count or 1,que={},van=0,antes={}} for _,x in pairs(g.entities or {g.item or g.entity or g.fluid}) do local k=type(x)=="table" and x.name or tostring(x) o.que[#o.que+1]=k o.van=math.max(o.van,h[g.type..":"..k] or 0) end for p,q in pairs(t.prerequisites) do if not q.researched then o.antes[#o.antes+1]=p end end end rcon.print(helpers.table_to_json(o))''' % tec)
        if not isinstance(d, dict) or not d.get("tipo"): return ""
        que = " or ".join(d["que"]) if isinstance(d["que"], list) else ""; van, n = int(d["van"]), d["n"]; hace = {"craft-item": "craft", "mine-entity": "mine", "build-entity": "build", "craft-fluid": "make"}.get(d["tipo"], d["tipo"].replace("-", " "))
        antes = d["antes"] if isinstance(d["antes"], list) else []
        return f"{tec} takes no science, it unlocks by itself when you {hace} {n} {que}" + (f" in all, and you have made {van}: {n - van} more" if hace == "craft" and 0 < van < n else "") + (f", once {' and '.join(antes)} {'are' if len(antes) > 1 else 'is'} unlocked" if antes else "")
    def _sin_abrir(self, item):
        """Por qué no se puede usar todavía una cosa y qué hay que hacer."""
        t = self.C.tec.get(item); q = self.abre_haciendo(t) if t else ""
        return f"{item} is not unlocked yet" + (f": {q}" if q else f" (technology {t})" if t else "")
    def a_mano(self, cuenta, para="this"):
        """La lista entera de lo que hay que recoger para hacerlo todo a mano, o "" si hay algo que no se recoge."""
        if (b := [i for i in self.cuentas(cuenta, fundir=True, forzar=False)[3] if self._bloqueado(i)]): return f". {', '.join(b)} cannot be made until that research is done, whatever you gather"
        T = self.mod("materiales"); T = T if isinstance(T, dict) else {}; _, h_, s_, f_ = self.cuentas(cuenta, fundir=True, forzar=False, todo=True)
        funde = list(dict.fromkeys(i for i in (*h_, *f_) if "smelting" in (self.C.d["recetas"].get(self.C.receta(i) or "") or {"cat": ()})["cat"])); horno = not funde or any(T.get(h) for h in ("stone-furnace", "steel-furnace"))      # sin nada que fundir no hace falta horno
        if not horno: _, h_, s_, f_ = self.cuentas({**cuenta, "stone-furnace": cuenta.get("stone-furnace", 0) + 1}, fundir=True, forzar=False, todo=True)      # hace falta uno más, para fundir
        falta = {i: n for i, n in f_.items() if n > 0}
        if any(i != "wood" and (i not in self.C.d["crudos"] or i in self.C.d["fluidos"]) for i in falta) or not falta and horno: return ""
        qu = ", ".join(funde); pl = len(funde) != 1; hornos = min(8, sum(T.get(h, 0) for h in ("stone-furnace", "steel-furnace"))) if horno else 1
        R = self.C.d["recetas"]; lento = Counter({i: n / R[r]["p"][i] * R[r]["s"] / (hornos if i in funde else 1) / 60 for i, n in h_.items() if (r := self.C.receta(i))})
        largo = "; what takes longest is " + ", ".join(f"{h_[i]:g} {i} ({m:.0f} min)" for i, m in lento.most_common(3) if m >= .5) + ": craft some of it first in separate actions, or take it from a factory"
        tarde = f"; however, making it by hand would take {s_ / 60:.0f} minutes (over the {TOPE_MANO // 60}-minute limit per action" + (f" with {hornos} furnace{'s' * (hornos != 1)} in stock; up to 8 stone/steel furnaces work in parallel" if funde and hornos < 8 else "") + ")" + largo if s_ > TOPE_MANO else ""
        return (f". Everything still to gather by hand for {para}: " + ", ".join(f"{n} {i}" for i, n in falta.items()) + (" (the rest comes from what you already have in stock)" if any(T.get(i, 0) for i in {*funde, *(e for q in funde for e in (R.get(self.C.receta(q) or "") or {}).get("e") or ())}) else "") if falta else ". The ore for it is in stock") + ((f"; there is no furnace left to smelt {qu}: craft 1 stone-furnace, and then try this again" + tarde) if not horno else tarde if tarde else "" if not funde else f"; {qu} {'are' if pl else 'is'} then smelted on the spot, no need to craft {'them' if pl else 'it'}")
    def _sin_madera(self, ents):
        """Si no hay madera para los postes pequeños y los medianos se pueden pagar, van medianos en el mismo sitio: ocupan igual y llegan más lejos. Cambia las piezas que recibe."""
        P = [e for e in ents if e["name"] == "small-electric-pole"]
        if not P or not {"wood", "small-electric-pole"} & set(self.cuentas(self._cuesta(ents), fundir=True, forzar=False)[3]): return 0
        c = Counter(self._cuesta(ents)); del c["small-electric-pole"]; c["medium-electric-pole"] += len(P); f = self.cuentas(c, fundir=True, forzar=False)[3]
        if {"wood", "medium-electric-pole", "steel-plate"} & set(f): return 0
        for e in P: e["name"] = "medium-electric-pole"
        return len(P)
    def _con_tierra(self, ents):
        """Lo que cuestan unas piezas, con la tierra que haya que echar debajo."""
        n = sum(len(e.get("tierra", ())) for e in ents); self.echada = n or self.echada
        return Counter(self._cuesta(ents)) + Counter({"landfill": n}) if n else self._cuesta(ents)
    def construye(self, ents, quita=(), de=None, extra=None, ataque=False, antes=None, stock_de=None, al_colocar=False):
        """Fabrica a mano lo que falte (dejando pasar el tiempo), pone las piezas, o ninguna, y las cobra. 'de': la fábrica a la que pertenecen, para poder desmontarlas."""
        self._sin_madera(ents); c = self._cuesta(ents); tierra = [q for e in ents for q in e.get("tierra", ())]
        if tierra: c = Counter(c) + Counter({"landfill": len(tierra)}); self.echada = len(tierra)
        if extra: c.update(extra)
        if self.presu is not None:
            self.presu.update({i: v for i, v in c.items() if v > 0})
            if ents and all(e.get("id") == "mezcla" for e in ents): return dict(c)      # el tramo de la entrada: detrás viene la línea
            raise Precio
        gasto, prepara, cobra = self._paga(c, al_colocar=al_colocar); hechas = prepara()
        if antes: antes()
        if stock_de: self._quita_stock(stock_de)
        minas = self._puestos_minas() if any(e["name"] != "land-mine" for e in ents) else []
        r = self.mod("piezas", ents=ents, quita=[list(c) for c in quita], **({"ataque": True} if ataque else {}), **({"aparta_minas": minas} if minas else {}), **({"tierra": tierra} if tierra else {}))
        if not r["ok"]:
            aviso = ""
            if stock_de:
                try: self._stock(self.F[stock_de]["item"], stock_de)
                except NoSePuede as e: self.guarda(); aviso = f". {stock_de} no longer fills stock: {e}"
            e = NoSePuede("the game refuses these pieces, nothing was built: " + "; ".join(r["mal"][:8]) + (f" and {len(r['mal']) - 8} more" if len(r["mal"]) > 8 else "") + self._aviso_hechas(hechas) + aviso); e.mal = r["mal"]; raise e
        cobra(); self.nuevas += r.get("nuevas") or []
        if (M := {tuple(p) for p in l_(r.get("minas"))}):
            for f in self.F.values():
                if es_campo(f) and (P := [p for p in f["piezas"] if tuple(p[1:3]) not in M]) != f["piezas"]:
                    f.update(piezas=P, por_min=len(P))
                    if P: f["caja"] = self._caja_de([{"x": p[1], "y": p[2]} for p in P])
            k, m = self.minas_apartadas; self.minas_apartadas = k + r["recogidas"], m + len(M) - r["recogidas"]; self.guarda()
        if de: self.F[de]["piezas"] += self._lista(ents); self.guarda()      # apuntado en el acto: si el paso siguiente falla, siguen siendo suyas
        return gasto
    nuevas = []; usa = usa_sale = None      # usa: la entrada reservada que se está conectando ahora; usa_sale: la salida que se conecta ahora
    minas_apartadas = (0, 0)

    solo_normal = False      # mientras se repite con cinta normal una línea que no se podía pagar con la rápida
    def cintas_pagables(self):
        """Las cintas desbloqueadas, menos las que ni se hacen a mano ni están en el almacén."""
        C = tuple(self.C.cintas())
        if self.solo_normal: return ("transport-belt",)
        if not set(C) - {"transport-belt"}: return C
        T = self.mod("materiales") or {}
        return tuple(c for c in C if c == "transport-belt" or T.get(c, 0) >= 100 or c not in self.cuentas({c: 100}, forzar=False)[3])

    # --- de dónde se saca una cosa
    def tomas(self, item, cerca, fuente=None):
        """Cintas rectas y puras con ese objeto y con sitio al lado para un divisor, de la mejor a la peor. Si a la cinta le entra otra de lado no vale: a un divisor no le puede entrar nada de lado y se cortaría la línea."""
        f = self.F[fuente] if fuente else {}; salida = (f.get("salidas") or {}).get(item) or f.get("sale")
        t = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local V={[0]={0,-1},[4]={1,0},[8]={0,1},[12]={-1,0}} local it,cx,cy="%s",%d,%d local o={} local p=helpers.json_to_table(%s)
         local cintas=s.find_entities_filtered{force=f,type="transport-belt",name={%s}} local vis={}
         if p[1] then local b=s.find_entities_filtered{position={p[1]+.5,p[2]+.5},radius=.6,force=f,type={"transport-belt","underground-belt","splitter"}}[1] local cola,i={},1
           local function mete(e) if e and e.valid and e.force==f and not vis[e.unit_number] then cola[#cola+1]=e vis[e.unit_number]=true end end
           mete(b) while cola[i] and i<6000 do local e=cola[i] i=i+1 for _,q in pairs(e.belt_neighbours.inputs) do mete(q) end if e.type=="underground-belt" and e.belt_to_ground_type=="output" then mete(e.underground_belt_neighbour) end end
           local e,k=b,0 while e and e.valid and e.force==f and k<6000 do k=k+1 vis[e.unit_number]=true local z if e.type=="underground-belt" and e.belt_to_ground_type=="input" then z=e.underground_belt_neighbour else z=e.belt_neighbours.outputs[1] end e=z and #z.belt_neighbours.inputs<2 and not vis[z.unit_number] and z or nil end end
         for _,b in pairs(cintas) do if not p[1] or vis[b.unit_number] then local v=V[b.direction] local n=0 local puro=true for l=1,2 do local t=b.get_transport_line(l) local k=t.get_item_count(it) n=n+k if k<#t then puro=false end end
           if puro and n>0 and b.belt_shape=="straight" and #b.belt_neighbours.inputs==1 then local function c(k) local z=s.find_entities_filtered{position={b.position.x+k*v[1],b.position.y+k*v[2]},radius=0.3,type="transport-belt",force=f}[1] return z and z.direction==b.direction and z end
            if c(-1) and c(1) then o[#o+1]={math.floor(b.position.x),math.floor(b.position.y),b.direction,n,b.name,math.abs(b.position.x-cx)+math.abs(b.position.y-cy)} end end end end
          table.sort(o,function(p,q) return p[6]-(p[4]>=7 and 60 or 0)<q[6]-(q[4]>=7 and 60 or 0) end) local z={} for i=1,math.min(1500,#o) do z[i]=o[i] end rcon.print(helpers.table_to_json(z))''' % (item, *cerca, texto_lua(salida["c"] if salida else []), ",".join(f'"{x}"' for x in SALTO)))
        t = t if isinstance(t, list) else []; C = [f["caja"] for f in self.F.values() if not f.get("solar")]      # lo que llevan mis fábricas no es de la base
        if fuente:
            propias = {(math.floor(p[1]), math.floor(p[2])) for p in f["piezas"] if p[0] in SALTO}
            suyas = {(math.floor(p[1]), math.floor(p[2])) for q in (f.get("destino"), *(f.get("ramas") or ())) if q in self.F for p in self.F[q]["piezas"] if p[0] in SALTO}      # la línea que va de ella a donde entrega se apuntó a quien la recibe
            return [q for q in t if tuple(q[:2]) in propias or tuple(q[:2]) in suyas and not any(c[0] <= q[0] <= c[2] and c[1] <= q[1] <= c[3] for c in C)]
        # ni lo que va por el tramo donde se juntan dos materiales, aunque ahora mismo solo pase uno
        X = {tuple(c) for f in self.F.values() for e in f["entra"] if len(set(e["lados"].values())) > 1 for c in e.get("tramo") or ()}
        return [x for x in t if (x[0], x[1]) not in X and not any(c[0] <= x[0] <= c[2] and c[1] <= x[1] <= c[3] for c in C)][:400]
    def _pura(self, t, item):
        """¿Va sola también en las casillas de las que viene? (Más adelante puede mezclarse: no afecta a la toma.)"""
        return self.L('''local b=game.surfaces.nauvis.find_entities_filtered{position={%d+.5,%d+.5},radius=.3,type="transport-belt"}[1] local ok=b~=nil
         local function solo(e) for l=1,2 do local k=e.get_transport_line(l) if k.get_item_count("%s")<#k then return false end end return true end
         for _,lado in pairs{"inputs"} do local c={b} for paso=1,40 do local n={} for _,e in pairs(c) do for _,v in pairs(e.belt_neighbours[lado]) do if v.type=="transport-belt" then n[#n+1]=v if not solo(v) then ok=false end end end end if not ok or #n==0 or #n>4 then break end c=n end if not ok then break end end rcon.print(ok and 1 or 0)''' % (t[0], t[1], item)) == "1"

    def ajenos(self, t, item):
        """Qué otras cosas entran, por mucho que haya que subir, en la cinta t: con divisores, subterráneos y lo que ponen las máquinas aunque aún no haya llegado. Una sola que nadie gaste acaba tapando la línea."""
        r = self.J('''local s=game.surfaces.nauvis local it="%s" local b=s.find_entities_filtered{position={%d+.5,%d+.5},radius=.3,type="transport-belt"}[1] if not b then rcon.print("{}") return end
         local vis,cola,i,o={[b.unit_number]=true},{b},1,{} local x0,y0,x1,y1=b.position.x,b.position.y,b.position.x,b.position.y
         local function mete(q) if q and q.type~="entity-ghost" and not vis[q.unit_number] then local f=q.type=="splitter" and q.splitter_filter if f and (type(f.name)=="string" and f.name or f.name and f.name.name)==it then return end vis[q.unit_number]=true cola[#cola+1]=q local p=q.position x0,y0,x1,y1=math.min(x0,p.x),math.min(y0,p.y),math.max(x1,p.x),math.max(y1,p.y) end end
         while cola[i] and i<4000 do local e=cola[i] i=i+1 for l=1,e.get_max_transport_line_index() do for _,c in pairs(e.get_transport_line(l).get_contents()) do if c.name~=it then o[c.name]=(o[c.name] or 0)+c.count end end end for _,q in pairs(e.belt_neighbours.inputs) do mete(q) end if e.type=="underground-belt" and e.belt_to_ground_type=="output" then mete(e.underground_belt_neighbour) end end
         for _,e in pairs(s.find_entities_filtered{force="player",type="inserter",area={{x0-3,y0-3},{x1+3,y1+3}}}) do local d,p=e.drop_target,e.pickup_target if d and d.unit_number and vis[d.unit_number] and p and p.type=="assembling-machine" then local q=p.get_recipe() if q then for _,z in pairs(q.products) do if z.type=="item" and z.name~=it then o[z.name]=(o[z.name] or 0)+100 end end end end end
         rcon.print(helpers.table_to_json(o))''' % (item, t[0], t[1]))
        return sorted(k for k, n in r.items() if n > 3) if isinstance(r, dict) else []      # hasta 3 piezas perdidas no son una mezcla

    def caudal(self, t, item):
        """(por minuto como mucho, cuánto queda en cofres) de lo que alimenta la cinta t, siguiéndola hacia atrás. (0, 0): solo tiene restos."""
        r = self.J('''local s=game.surfaces.nauvis local it="%s" local b=s.find_entities_filtered{position={%d+.5,%d+.5},radius=.3,type="transport-belt"}[1] if not b then rcon.print("{}") return end
         local n={} for k,v in pairs(defines.entity_status) do n[v]=k end local vis,cola,i={[b.unit_number]=true},{b},1 local x0,y0,x1,y1=b.position.x,b.position.y,b.position.x,b.position.y local ritmo,cofre,visto=0,0,{}
         local function mete(q) if q and q.type~="entity-ghost" and not vis[q.unit_number] then vis[q.unit_number]=true cola[#cola+1]=q local p=q.position x0,y0,x1,y1=math.min(x0,p.x),math.min(y0,p.y),math.max(x1,p.x),math.max(y1,p.y) end end
         local cinta={["transport-belt"]=1,["underground-belt"]=1,splitter=1}
         for vuelta=1,4 do
          while cola[i] and i<6000 do local e=cola[i] i=i+1 for _,q in pairs(e.belt_neighbours.inputs) do mete(q) end if e.type=="underground-belt" and e.belt_to_ground_type=="output" then mete(e.underground_belt_neighbour) end end
          local antes=#cola
          for _,e in pairs(s.find_entities_filtered{force="player",type={"inserter","mining-drill"},area={{x0-6,y0-6},{x1+6,y1+6}}}) do local d=e.drop_target if d and d.unit_number and vis[d.unit_number] and not visto[e.unit_number] then
           if e.type=="mining-drill" then visto[e.unit_number]=true local m=e.mining_target if m and m.name==it and n[e.status]~="no_power" then ritmo=ritmo+60*e.prototype.mining_speed/m.prototype.mineable_properties.mining_time end
           else local p=e.pickup_target if p and p.unit_number then visto[e.unit_number]=true
            if cinta[p.type] then if p.type~="splitter" and p.get_item_count(it)>0 then mete(p) end
            elseif not visto[p.unit_number] then visto[p.unit_number]=true
             if p.type=="assembling-machine" or p.type=="furnace" then local q=p.get_recipe() or (p.type=="furnace" and p.previous_recipe and prototypes.recipe[type(p.previous_recipe.name)=="string" and p.previous_recipe.name or p.previous_recipe.name.name]) local z=n[p.status] if q and (z=="working" or z=="full_output" or z=="low_power") then for _,o in pairs(q.products) do if o.name==it then ritmo=ritmo+60*p.crafting_speed/q.energy*(o.amount or ((o.amount_min or 1)+(o.amount_max or 1))/2)*(o.probability or 1) end end end
             else cofre=cofre+p.get_item_count(it) end end end end end end
          if #cola==antes then break end end
         rcon.print(helpers.table_to_json{ritmo=ritmo,cofre=cofre})''' % (item, t[0], t[1]))
        ritmo, cofre = r.get("ritmo") or 0, r.get("cofre") or 0
        if cofre and any(f["clase"] == "train" and f["item"] == item for f in self.F.values()):
            ritmo += sum(self.F[k]["por_min"] for k in self._duenos(t, item) if self.F[k]["clase"] == "train")
        return round(ritmo, 1), round(cofre)

    @staticmethod
    def _misma(t, u):
        """¿Dos casillas seguidas de la misma recta de cinta?"""
        return t[2] == u[2] and (t[1] == u[1] and abs(t[0] - u[0]) < 12 if t[2] in (4, 12) else t[0] == u[0] and abs(t[1] - u[1]) < 12)

    def _toma(self, M, t, nom, lado=None):
        """Divisor en la cinta t (una toma). Devuelve (piezas, casilla de salida, dirección) o None si no hay sitio a los lados."""
        x, y, d, _, tipo, _ = t; dx, dy = PASO[d]
        for lx, ly in (lado,) if lado is not None else ((-dy, dx), (dy, -dx)):
            a, b = (x + lx, y + ly), (x + lx + dx, y + ly + dy)
            c = (b[0] + dx, b[1] + dy)
            if a in M.lleno or b in M.lleno or c in M.lleno: continue
            return [{"name": tipo.replace("transport-belt", "splitter"), "x": x + .5 + lx / 2, "y": y + .5 + ly / 2, "dir": d, "cambia": True, "id": nom}, {"name": tipo, "x": b[0] + .5, "y": b[1] + .5, "dir": d, "id": nom}], (a, b), d
        return None

    tierra = False; echada = 0      # si se puede echar tierra al agua en la conexión que se busca ahora, y cuánta lleva
    margen = 45      # casillas que se miran más allá de los dos extremos de una cinta
    def con_rodeo(self, f):
        """Hace una conexión buscando cerca, y solo si no hay camino, otra vez mirando mucho más lejos: un lago o un acantilado largo se rodean."""
        try: return f()
        except NoSePuede as e:
            if "no free path from the belts" not in str(e) or self.margen != 45: raise
            falta = ("not enough materials", "by hand would take"); corto = ""; self.margen = 160
            try:
                if self.C.d["recetas"].get("landfill", {}).get("ok") or (self.mod("materiales") or {}).get("landfill"):      # el camino más barato entre rodear el agua y cruzarla con parches de tierra
                    self.tierra = True; self.echada = 0
                    try:
                        t, g = f(); return t + (f" It crosses water on {self.echada} tiles of landfill, underground between them." if self.echada else ""), g
                    except NoSePuede as e2:
                        if self.echada and any(q in str(e2) for q in falta): corto = f" A shorter way across the water needs {self.echada} landfill (50 stone each), more than you can pay now."
                    finally: self.tierra = False
                r = f(); return (r[0] + corto, r[1]) if corto else r
            except NoSePuede as e2: raise (e2 if any(q in str(e2) for q in falta) else e) from None      # hay camino y lo que falta es material: eso es lo útil
            finally: self.margen = 45
    def _caja(self, *p, m=45): X, Y = [c[0] for c in p], [c[1] for c in p]; return (min(X) - m, min(Y) - m, max(X) + m, max(Y) + m)

    def _tapa_cinta(self, c, exacto=False):
        """Qué obstáculos cierran el paso de una cinta en la casilla c (o a su lado)."""
        x, y = c
        for r in ((0, 2) if exacto else (4,)):
            d = self.J('''local s=game.surfaces.nauvis local A={{%.1f,%.1f},{%.1f,%.1f}} local o={} local seen={}
             if s.count_tiles_filtered{area=A,collision_mask="water_tile",limit=1}>0 then o[#o+1]="water" end
             local lib={resource=1,character=1,unit=1,corpse=1,["item-entity"]=1,fish=1,tree=1,["simple-entity"]=1,["character-corpse"]=1,["highlight-box"]=1,["flying-text"]=1,["item-request-proxy"]=1,smoke=1,["smoke-with-trigger"]=1,fire=1,sticker=1,projectile=1,stream=1,explosion=1,["particle-source"]=1,["spider-leg"]=1,["logistic-robot"]=1,["construction-robot"]=1,["rail-remnants"]=1,["optimized-decorative"]=1,["deconstructible-tile-proxy"]=1,["tile-ghost"]=1}
             for _,e in pairs(s.find_entities(A)) do if not lib[e.type] then local k=e.type=="cliff" and "cliffs" or e.name if not seen[k] then seen[k]=true o[#o+1]=k end end end
             rcon.print(helpers.table_to_json(o))''' % (x - r + .1, y - r + .1, x + r + .9, y + r + .9))
            if isinstance(d, list) and d: return d[:4]
        return []

    def lleva(self, item, metas, origen=None, tipo="transport-belt", extra=(), quita=(), pide=0, tomas=None, a_labs=False):
        """Lleva 'item' a cada meta (casilla, dirección de llegada). origen: (casilla, dirección) de una cinta que ya acaba ahí; si no, se busca una cinta de la base."""
        if not origen and not self.hay_divisor(): raise NoSePuede(self.sin_divisor(item))
        nom = f"{item}"; prox = metas[0][0]; ult = "no belt carries it alone with room beside it for a splitter"
        cands = [None] if origen else self.tomas(item, prox) if tomas is None else tomas
        usados = []; rapidas = list(SALTO); juntas = a_labs and tomas is not None
        cintas_labs = {(x, y) for f in self.F.values() if f.get("bocas_labs") for x, y, _ in f["lineas"]["research"]} if a_labs and not origen else set()
        secas, sucias, mezcladas = [], [], {}
        def vivas():
            """Las cintas a las que sigue entrando material, después las que vacían un cofre. Las que solo tienen restos no valen."""
            restos, cofres, flojas = [], [], []; mira = 0       # flojas: dan menos de lo que se pide; solo si no hay otra mejor
            for t in cands:
                if not t: yield t; continue
                if tuple(t[:2]) in cintas_labs: continue      # aunque aún no llegue la segunda ciencia, no sacar una mezcla de esta cinta
                if not juntas and (any(abs(t[0] - u[0]) + abs(t[1] - u[1]) < 25 for u in usados) or any(self._misma(t, u) for u in restos + sucias + [f[1] for f in flojas])): continue
                if not self._pura(t, item): continue
                mira += 1
                if mira > (40 if flojas else 150): break
                if not (q := self.caudal(t, item))[0]:
                    restos.append(t)
                    if q[1]: cofres.append(t)
                    continue
                if x := self.ajenos(t, item): sucias.append(t); mezcladas.update(dict.fromkeys(x)); continue
                if q[0] < pide: flojas.append((q[0], t)); continue
                yield t
            yield from (t for _, t in sorted(flojas, key=lambda f: -f[0]))
            secas.extend(t for t in restos if t not in cofres); yield from (c for c in cofres if not self.ajenos(c, item))
        def intentos():
            for t in vivas():
                p = origen[0] if origen else (t[0], t[1])
                if not juntas and any(abs(p[0] - u[0]) + abs(p[1] - u[1]) < 25 for u in usados): continue
                if len(usados) >= 5: return
                base = t[4] if t and t[4] in SALTO else tipo; hay = self.cintas_pagables()
                if t and base not in hay: base = "transport-belt"      # de una cinta exprés se puede sacar un ramal con cinta normal
                # si no hay camino, otra vez con la cinta siguiente: sus tramos subterráneos son más largos
                for tp in [base] + [c for c in rapidas[rapidas.index(base) + 1:] if c in hay]:
                    yield t, p, tp
        paro = None
        for t, p, tp in intentos():
            self.usa_sale = tuple(origen[0]) if origen else None
            try:
                caja = self._caja(p, *[m[0] for m in metas], m=self.margen)
                M = self.mapa(caja)
                if self.tierra: M.con_tierra()
            finally: self.usa_sale = None
            M.lleno -= {tuple(c) for c in quita}
            for e in extra: M.pon(dict(e))
            for e, q in zip(extra, extra[1:]):      # por debajo tampoco se puede pasar en la misma dirección
                if e.get("boca") == "input" and q.get("boca") == "output": X, Y = sorted((math.floor(e["x"]), math.floor(q["x"]))), sorted((math.floor(e["y"]), math.floor(q["y"]))); M.tramos.update((e["dir"] % 8, (x, y)) for x in range(X[0], X[1] + 1) for y in range(Y[0], Y[1] + 1))
            for m, _ in metas:
                if tuple(m) in M.fijo: raise NoSePuede(f"something was built on the tile {m[0]},{m[1]} that this input needs")
            M.lleno = (M.lleno | {tuple(m[0]) for m in metas}) - ({(m[0] - PASO[dm][0], m[1] - PASO[dm][1]) for m, dm in metas} - M.fijo - getattr(M, "delante", set()) - {tuple(m[0]) for m in metas})      # la casilla de delante de cada entrada está guardada para esta misma cinta
            if origen:
                a, d = tuple(origen[0]), origen[1]; z = (a[0] + PASO[d][0], a[1] + PASO[d][1])
                if z not in M.fijo: M.lleno.discard(z)
            else:
                z = self._toma(M, t, nom)
                if not z: continue
                for e in z[0]: M.ents.append(e)
                M.lleno.update(z[1]); a, d = z[1][1], z[2]
            if p not in usados: usados.append(p)
            try:
                for i, (m, dm) in enumerate(metas):
                    m = tuple(m); n0 = len(M.ents)
                    if i == 0: M.larga(a, d, m, dm, tp, nom)
                    else:                      # las siguientes salen de lo recién trazado
                        B = {(math.floor(e["x"]), math.floor(e["y"])): e for e in M.ents if e.get("name") == tp and e["id"] == nom}; ok = False; puede, fallos = None, 0
                        for c, e in sorted(B.items(), key=lambda q: abs(q[0][0] - m[0]) + abs(q[0][1] - m[1])):
                            dx, dy = PASO[e["dir"]]; at, ad = B.get((c[0] - dx, c[1] - dy)), B.get((c[0] + dx, c[1] + dy))
                            if not at or not ad or at["dir"] != e["dir"] or ad["dir"] != e["dir"]: continue
                            z = self._toma(M, (*c, e["dir"], 8, tp, 0), nom)
                            if not z or puede and not puede(z[1][1], z[2]): continue
                            copia = (list(M.ents), set(M.lleno), set(M.tramos)); M.ents.remove(e); z[0][0].pop("cambia"); M.ents += z[0]; M.lleno.update(z[1])
                            try: M.larga(z[1][1], z[2], m, dm, tp, nom); ok = True; break
                            except NoSeUne:
                                M.ents, M.lleno, M.tramos = copia; fallos += 1
                                if fallos == 8: break
                                puede = puede or M.llegan(m, dm, tp)      # cada búsqueda fallida recorre medio mapa: desde aquí solo se prueban las casillas desde las que se llega
                        if not ok: raise NoSeUne(nom)
                L = [e for e in M.ents if e["name"] != "vieja"]
                for e in L if M.relleno else ():
                    w, h = ((2, 1) if e["dir"] % 8 == 0 else (1, 2)) if "splitter" in e["name"] else (1, 1)
                    if (c_ := [[x, y] for x in range(math.floor(e["x"] - w / 2 + .01), math.ceil(e["x"] + w / 2 - .01)) for y in range(math.floor(e["y"] - h / 2 + .01), math.ceil(e["y"] + h / 2 - .01)) if (x, y) in M.relleno]): e["tierra"] = c_
                return L, p
            except NoSeUne:
                ult = f"no free path from the belts at {p[0]},{p[1]}" + (". With underground-belt it could pass below what is in the way, but it is not unlocked:" + self._bloqueado("underground-belt") if tipo in M.sin_salto else "")
                if getattr(M, "paro", None): paro = (p, M.paro)
        if mezcladas and not usados: ult = f"the belts with it also carry {', '.join(list(mezcladas)[:4])}, and what nobody takes would block the line. Make {item} in a factory of yours"
        elif secas and not usados: ult = "the only belts with it hold leftovers: nothing is making it for them now. Make it in a factory"
        elif secas: ult += "; the other belts with it hold only leftovers"
        if paro and ult.startswith("no free path") and (que := self._tapa_cinta(*paro[1])):
            q, ex = paro[1]; ult = ult.replace(f"at {paro[0][0]},{paro[0][1]}", f"at {paro[0][0]},{paro[0][1]} (blocked {'at' if ex else 'around'} {q[0]},{q[1]} by {', '.join(que)})", 1)
        raise NoSePuede(f"cannot bring {item}: {ult}")

    # --- conexiones
    def mezclas(self, n):
        """Pone delante de cada entrada con materia prima un tramo corto donde cada material entra por su lado."""
        f = self.F[n]; gasto = Counter()
        try:
            for e in f["entra"]:
                if "d" in e or e["mezcla"]: continue
                try: gasto.update(self._mezcla(n, e, e))
                except NoSePuede:      # con lo que hay delante no se puede en llano: por debajo
                    if e["tipo"] in self.sin_salto() or e["mezcla"]: raise
                    gasto.update(self._mezcla(n, e, None))
        finally: self.guarda()
        return gasto
    def foto_mezclas(self, n):
        f = self.F.get(n); return ([list(p) for p in f["piezas"]], [(e.get("mezcla"), e.get("tramo")) for e in f.get("entra") or ()]) if f else None
    def deshaz_mezclas(self, n, foto):
        """La línea no se pudo hacer: el tramo que se puso delante de las entradas vuelve al almacén, y lo que quitó, a su sitio."""
        f = self.F.get(n)
        if not f or not foto or [e.get("mezcla") for e in f.get("entra") or ()] == [m for m, _ in foto[1]]: return
        k = lambda p: (p[0], p[1], p[2]); antes = {k(p) for p in foto[0]}; ahora = {k(p) for p in f["piezas"]}; quita = [p for p in f["piezas"] if k(p) not in antes]; pon = [p for p in foto[0] if k(p) not in ahora]
        dirs = {(e["c"][0] + .5, e["c"][1] + .5): e.get("d", E) for e in f["entra"]}
        if quita: self.mod("desmonta", piezas=quita)
        if pon: self.construye([{"name": p[0], "x": p[1], "y": p[2], "dir": dirs.get((p[1], p[2]), E)} for p in pon])
        f["piezas"] = foto[0]
        for e, (m, t) in zip(f["entra"], foto[1]):
            e["mezcla"] = m
            if t is None: e.pop("tramo", None)
            else: e["tramo"] = t
        self.guarda()
    def _mezcla(self, n, e, salvo):
        """El tramo de una entrada. salvo: ella misma, para poder usar las casillas que tiene reservadas delante."""
        x, y = e["c"]; seco = e["tipo"] in self.sin_salto(); M = self.mapa((x - 38, y - 30, x + 6, y + 30), salvo); mx, bajo, quita = x - 1, [], []
        if (mx, y) in M.lleno:                 # encajonada entre otras cintas: se entra por debajo
            j = next((j for j in range(2, SALTO[e["tipo"]] + 1) if not {(x - j, y), (x - j - 1, y)} & M.lleno and not any((4, (x - i, y)) in M.tramos for i in range(j + 1))), None)
            if not j: raise NoSePuede(f"the input at {x},{y} is walled in by other belts")
            if seco: raise NoSePuede(f"the input at {x},{y} is walled in, and underground-belt, which would pass below, is not unlocked:" + self._bloqueado("underground-belt"))
            u = e["tipo"].replace("transport-belt", "underground-belt"); mx, quita = x - j - 1, [(x + .5, y + .5)]
            bajo = [{"name": u, "x": x - j + .5, "y": y + .5, "dir": E, "boca": "input", "id": "mezcla"}, {"name": u, "x": x + .5, "y": y + .5, "dir": E, "boca": "output", "id": "mezcla"}]
            M.lleno.add((x - j, y)); M.tramos.update((4, (x - i, y)) for i in range(j + 1))
        M.lleno.add((mx, y))
        for q in sorted(((a, b) for a in range(mx - 26, mx - 3) for b in range(y - 24, y + 25)), key=lambda q: abs(q[0] - mx + 8) + abs(q[1] - y)):
            a, b = q
            if any((a + i, b + j) in M.lleno for i in range(-2, 3) for j in range(-2, 3)): continue
            M2 = Mapa.__new__(Mapa); M2.__dict__ = {**M.__dict__, "ents": [], "lleno": set(M.lleno), "tramos": set(M.tramos)}
            for i in (-1, 0): M2.pon({"name": e["tipo"], "x": a + i + .5, "y": b + .5, "dir": E, "id": "mezcla"})
            M2.lleno |= {(a, b - 1), (a, b + 1), (a, b - 2), (a, b + 2)}
            try: M2.larga((a, b), E, (mx, y), E, e["tipo"], "mezcla")
            except NoSeUne: continue
            g = self.construye(M2.ents + bajo, quita, n); e["mezcla"] = [a, b]; e["tramo"] = [[math.floor(z["x"]), math.floor(z["y"])] for z in M2.ents]; return g
        raise NoSePuede(f"no room in front of the input at {x},{y}")

    def _c_stock(self, n): return [(math.floor(p[1]), math.floor(p[2])) for p in self.F[n].get("stock", ())] if n else []
    def _quita_stock(self, n):
        """Quita el brazo y cofre de almacén de una salida libre, devolviendo todo a la bolsa."""
        f = self.F[n]; q = f.pop("stock", None)
        if not q: return
        self.mod("desmonta", piezas=q); s = {tuple(p[:3]) for p in q}; f["piezas"] = [p for p in f["piezas"] if tuple(p[:3]) not in s]
        if f.get("destino") == "stock": f.pop("destino")
    def _repone_stock(self, item, n, gasto):
        if not n: return "", gasto
        if self.F[n].get("cofre"): return f" {n} still fills stock with {item} beside its belt.", gasto
        try: t, g = self._cofre_al_lado(item, [n], repone=True)
        except NoSePuede as e: return f" {item} from {n} no longer goes to stock ({e}).", gasto
        aviso = f" {n} still fills stock with {item} beside its belt."
        if " WARNING: " in t: aviso = f" The stock chest for {item} beside {n}'s belt has an unpowered inserter ({t.partition(' WARNING: ')[2].rstrip('.')})."
        return aviso, dict(Counter(gasto) + Counter(g))
    def _libres(self, item, a=None):
        """Construcciones nuestras de 'item' con salida libre (sin destino, y después las que solo llenan un cofre), actualizando su cabo si quedó abierto."""
        sal = lambda f: (f.get("salidas") or {}).get(item) or (f["sale"] if f["item"] == item else None)
        C = [k for k, f in self.F.items() if sal(f) and k != a]
        L = [k for k in C if not self.F[k].get("destino") and "labs" not in self.F[k]["conectado"]] + [k for k in C if self.F[k].get("destino") == "stock" and self.F[k].get("stock") and "labs" not in self.F[k]["conectado"]]
        if any([self._cabo_sale(self.F[k]) for k in L if not self.F[k].get("destino")]): self.guarda()
        if a in self.F:
            z = self.F[a]["caja"]; d = lambda k: abs(sal(self.F[k])["c"][0] - (z[0] + z[2]) / 2) + abs(sal(self.F[k])["c"][1] - (z[1] + z[3]) / 2)
            C.sort(key=d); L.sort(key=lambda k: (bool(self.F[k].get("destino")), d(k)))
        return C, L
    def _solo_de(self, item, a, de):
        """Como _libres, pero solo con esa: si no hace el material o su salida ya va a otro sitio, lo dice en vez de traerlo de otra."""
        if de not in self.F: raise NoSePuede(f"unknown construction {de} in from")
        C, L = self._libres(item, a); f = self.F[de]
        if de == a: raise NoSePuede(f"{de} cannot feed itself")
        if de not in C: raise NoSePuede(f"{de} does not deliver {item}" + (f"; it delivers {f['item']}" if f["sale"] else ""))
        if a == "labs" or a in self.F and self.F[a]["clase"] == "labs": return [de], [de]
        if de not in L and a != "stock": raise NoSePuede(f"the output of {de} already goes to {f.get('destino') or 'the labs'}. Without from, connect looks for a branch of any belt that has {item} to spare")
        return [de], [de]
    def _stock(self, item, de=None):
        """Pone un brazo y un cofre al final de una salida libre para guardar ese material en el almacén."""
        if item in self.C.d["fluidos"]: raise NoSePuede(f"{item} is a fluid and cannot be stored in a chest")
        C = [k for k, f in self.F.items() if f["item"] == item and f["sale"] and f["sale"]["tipo"] in SALTO]
        L = [k for k in C if not (self.F[k].get("destino") or self.F[k].get("cofre")) and "labs" not in self.F[k]["conectado"] and de in (None, k)]
        if not L:
            if (ya := [k for k in C if self.F[k].get("destino") == "stock" and de in (None, k)]): raise NoSePuede(f"{ya[0]} already puts {item} into a stock chest")
            return self._cofre_al_lado(item, [k for k in C if de in (None, k)])
        if any([self._cabo_sale(self.F[k]) for k in L]): self.guarda()
        T = self.mod("materiales"); T = T if isinstance(T, dict) else {}; R = self.C.d["recetas"]
        cofre = next((c for c in ("steel-chest", "iron-chest", "wooden-chest") if T.get(c, 0) >= 1), "iron-chest" if R.get("iron-chest", {}).get("ok") else "wooden-chest")
        ult = ""
        for n in L:
            f = self.F[n]; sx, sy = f["sale"]["c"]; sd = f["sale"].get("d", E)
            brazo = "fast-inserter" if f.get("por_min", 0) > 45 and (T.get("fast-inserter", 0) >= 1 or R.get("fast-inserter", {}).get("ok") and not self.cuentas({"fast-inserter": 1}, fundir=True, forzar=False)[3]) else "inserter"
            self.usa_sale = (sx, sy)
            try: M = self.mapa((sx - 4, sy - 4, sx + 5, sy + 5))
            finally: self.usa_sale = None
            sitio = next((((sx + u, sy + v), (sx + 2 * u, sy + 2 * v), (k + 8) % 16) for k in (sd, (sd - 4) % 16, (sd + 4) % 16) for u, v in (PASO[k],) if (sx + u, sy + v) not in (M.fijo if k == sd else M.lleno) and (sx + 2 * u, sy + 2 * v) not in M.lleno), None)
            if not sitio: ult = f"no room for an inserter and a chest at the end of {n}'s belt ({sx},{sy})"; continue
            a, b, d = sitio; ents = [{"name": brazo, "x": a[0] + .5, "y": a[1] + .5, "dir": d}, {"name": cofre, "x": b[0] + .5, "y": b[1] + .5, "dir": 0, "tope": 11}]
            g = Counter(self.construye(ents, de=n)); f["destino"] = "stock"; f["stock"] = self._lista(ents); self.guarda(); self.instante(); luz = ""
            if "power" in f["conectado"] and self.sin_poste(n):
                try: g.update(self.luz(n)[1])
                except NoSePuede as e: luz = f" WARNING: its new inserter has no electricity: {e}."
            return f"CONNECTED: {n} now puts {item} into a {cofre} (up to 10 stacks) for stock.{luz}" + self.espera(n), dict(g)
        raise NoSePuede(ult)
    def _cofre_al_lado(self, item, C, repone=False):
        """Todas las salidas de ese material ya van a otro sitio: un brazo y un cofre junto a la cinta de una, que sigue sirviendo a los demás. Primero la que va sobrada."""
        C = [k for k in C if repone or "labs" not in self.F[k]["conectado"]]; libres = [k for k in C if not self.F[k].get("cofre")]
        if not C: raise NoSePuede(f"no factory or mine of yours whose output belt can fill stock makes {item}")
        if not libres: raise NoSePuede(f"{' and '.join(C)} already fill{'s' if len(C) == 1 else ''} a stock chest of {item} beside the belt")
        T = self.mod("materiales") or {}; R = self.C.d["recetas"]; cofre = next((c for c in ("steel-chest", "iron-chest", "wooden-chest") if T.get(c, 0) >= 1), "iron-chest" if R.get("iron-chest", {}).get("ok") else "wooden-chest"); ult = "its belt has no straight stretch with room beside it for an inserter and a chest"
        mezcla = {tuple(c) for f in self.F.values() for e in f["entra"] if len(set(e["lados"].values())) > 1 for c in e.get("tramo") or ()}
        for n in sorted(libres, key=lambda k: (not self._ociosa(k), -self.F[k].get("por_min", 0))):
            f = self.F[n]; sx, sy = f["sale"]["c"]
            r = l_(self.J('''local s=game.surfaces.nauvis local it="%s" local b=s.find_entities_filtered{position={%d+.5,%d+.5},radius=.3,type="transport-belt",force="player"}[1] local o,vis={},{}
             local function pura(e) for l=1,2 do local q=e.get_transport_line(l) if q.get_item_count(it)<#q then return false end end return true end
             local function mete(e) o[#o+1]={math.floor(e.position.x),math.floor(e.position.y),e.direction,e.name} end
             if %s and b then local e=b for j=1,40 do local q=e.belt_neighbours.inputs if #q~=1 or q[1].type~="transport-belt" or q[1].direction~=e.direction or q[1].belt_shape~="straight" or not pura(q[1]) then break end e=q[1] mete(e) end end
             while b and #o<40 and not vis[b.unit_number] and pura(b) do vis[b.unit_number]=true if b.type=="transport-belt" and b.belt_shape=="straight" then mete(b) end local q=nil if b.type=="underground-belt" and b.belt_to_ground_type=="input" then q=b.underground_belt_neighbour else q=b.belt_neighbours.outputs[1] end b=q and (q.type=="transport-belt" or %s and q.type=="underground-belt") and q or nil end rcon.print(helpers.table_to_json(o))''' % (item, sx, sy, *["true" if repone else "false"] * 2)))
            if not r: continue
            M = self.mapa(self._caja(*[q[:2] for q in r], m=6)); P = self.postes(self._caja(*[q[:2] for q in r], m=12)); S_ = []
            propias = {(math.floor(p[1]), math.floor(p[2])): k for k in dict.fromkeys([*f.get("ramas", ()), f.get("destino"), n]) if k in self.F for p in self.F[k]["piezas"] if p[0] in SALTO}      # si su cinta es corta, vale la línea que sale de ella
            for i, (x, y, d, tipo) in enumerate(r):
                if (x, y) in mezcla: continue
                dx, dy = PASO[d]
                for u, v in ((dy, -dx), (-dy, dx)):
                    rama = []
                    if repone:
                        # El divisor deja pasar material al consumidor aunque el brazo vacíe por completo su ramal.
                        if (x, y) == (sx, sy) or (x, y) not in propias or not (q := self._toma(M, (x, y, d, 0, tipo, 0), item, (u, v))): continue
                        rama, (_, (bx, by)), _ = q; a, b = (bx + dx, by + dy), (bx + 2 * dx, by + 2 * dy); giro = (d + 8) % 16
                    else: a, b = (x + u, y + v), (x + 2 * u, y + 2 * v); giro = next(k for k, w in PASO.items() if w == (-u, -v))
                    if a in M.lleno or a in M.fijo or b in M.lleno or b in M.fijo: continue
                    luz = any(max(abs(a[0] + .5 - p[0]), abs(a[1] + .5 - p[1])) <= p[4] for p in P if len(p) > 4 and isinstance(p[4], (int, float))); S_.append((not luz, i, a, b, giro, rama))
            for _, i, a, b, d, rama in sorted(S_, key=lambda q: q[:5])[:3]:
                ents = [{"name": "inserter", "x": a[0] + .5, "y": a[1] + .5, "dir": d}, {"name": cofre, "x": b[0] + .5, "y": b[1] + .5, "dir": 0, "tope": 11}]
                try: g = Counter(self.construye(rama + ents, de=n))
                except NoSePuede as e: ult = str(e); continue
                if rama:
                    x, y, _, tipo = r[i]; o = self.F[propias[x, y]]; o["piezas"] = [p for p in o["piezas"] if p[:3] != [tipo, x + .5, y + .5]]; o["piezas"].append([rama[0][k] for k in ("name", "x", "y")])
                f["cofre"] = self._lista(ents); self.guarda(); self.instante(); luz = ""
                if "power" in f["conectado"] and self.sin_poste(n):
                    try: g.update(self.luz(n)[1])
                    except NoSePuede as e: luz = f" WARNING: its new inserter has no electricity: {e}."
                va = [q for q in (f.get("destino"), *f.get("ramas", ()), "labs" if "labs" in f["conectado"] else None) if q]
                return f"CONNECTED: an inserter beside the belt of {n} now puts {item} into a {cofre} (up to 10 stacks) for stock; {n} still feeds {', '.join(va[:6])}{f' and {len(va) - 6} more' if len(va) > 6 else ''}, which get{'s' if len(va) == 1 else ''} less while the chest fills.{luz}", dict(g)
            if not S_: ult = f"the belt of {n} has no straight stretch with room for {'a stock branch' if repone else 'an inserter and a chest'}"
        raise NoSePuede(ult)
    def conecta(self, item, a, de=None, ramal=False):
        """Conecta un material o producto con una fábrica (F1...), con los laboratorios ('labs') o con el almacén ('stock'). de: la construcción nuestra de la que tiene que salir."""
        if (f := self.F.get(a)) and f.get("clase") == "wall": raise NoSePuede(f"{a} is a wall and takes no inputs")
        if f and es_lanzallamas(f):
            if not any(x["fluido"] == item for x in f["fluidos"]): raise NoSePuede(f"{a} takes {self.combustibles(f)} through a pipe")
            otros = (set(f["conectado"]) | set(self.torretas(a).get("fluidos") or ())) - {item}
            if otros: raise NoSePuede(f"{a} already has {', '.join(sorted(otros))}; connecting {item} would mix fluids in its pipe")
        if de in self.F and de != a and a in self.F and item in self.C.d["fluidos"]: ramal = True      # un tubo se ramifica donde sea: que otro fluido (o este) ya vaya a otra parte no lo impide
        if not ramal and de in self.F and de != a and a in self.F and self.F[a]["clase"] != "labs" and item not in self.F[a]["conectado"] and (self.F[de].get("destino") or "labs" in self.F[de]["conectado"]) and de in (q := self._libres(item, a))[0] and de not in q[1]:      # su cinta ya va a otra parte: se saca un ramal de ella
            try: return self.conecta(item, a, de, ramal=True)
            except NoSePuede as e: raise NoSePuede(f"the output of {de} already goes to {self.F[de].get('destino') or 'the labs'}, and no branch of its belt can be made: {e}. Without from, connect looks for a branch of any belt that has {item} to spare")
        if de and ramal:
            C, L = self._libres(item, a)
            if de not in C: raise NoSePuede(f"{de} does not deliver {item}")
            L = [de] if de in L else []
        elif de in self.F and a in self.F and de != a and self.F[a]["clase"] != "labs" and item in self.F[a]["conectado"] and item not in self.C.d["fluidos"] and de in (q := self._libres(item, a))[0] and de not in q[1]: return self._reparte(item, a, de)      # 'a' ya lo recibe: refuerzo con lo que le sobra a esa
        elif de: C, L = self._solo_de(item, a, de)
        if a == "stock": return self._stock(item, de)
        if not de: C, L = self._libres(item, a)
        if a == "labs" or a in self.F and self.F[a]["clase"] == "labs":
            bl = None if a == "labs" else a
            if not L and bl and self.F[bl].get("bocas_labs"): L = C
            if not L: return self._labs(item, None if bl else (C[0] if C else None), bl)
            mal = []
            for k in L:
                try: t, g = self._labs(item, k, bl); return t + (f" (skipped {', '.join(q for q, _ in mal)}, which could not reach the labs)" if mal else ""), g
                except NoSePuede as e:
                    if any(q in str(e) for q in ("do not take", "both lanes busy", "already connected", "no belt feeds", "no belt of its own")): raise
                    mal.append((k, str(e)))
            if bl:
                try: return self._labs(item, None, bl)
                except NoSePuede as e: mal.append(("base belts", str(e)))
            raise NoSePuede(mal[0][1] if len(mal) == 1 else "; ".join(f"{k}: {e}" for k, e in mal))
        if a not in self.F: raise NoSePuede(f"unknown destination {a}; use labs, stock, or one of {', '.join(self.F)}")
        f = self.F[a]
        if item in f["conectado"] and item not in self.C.d["fluidos"]:
            try: return self._mas(item, a, L)
            except NoSePuede as e:      # nada cabe junto a su línea: si al lado pasa otra cinta llena de lo mismo, un divisor a caballo las junta
                if (r := self._a_caballo(item, a, L)): return r
                raise
        if item in f["conectado"]:
            if L and (flu := [x for x in f["fluidos"] if x["fluido"] == item]): return self._refuerza_fluido(item, a, flu, L)
            raise NoSePuede(f"{item} is already connected to {a}. If it gets too little, {self.otra(item)}: its pipe can join the same network")
        flu = [x for x in f["fluidos"] if x["fluido"] == item]
        if flu: return self._fluido(item, a, flu, de if ramal else None)
        bocas = [b for b in f.get("bocas", ()) if item in b["items"] or b["items"] == ["?"]]
        if (q := next((b for b in bocas if len(b["items"]) > 1), None)): raise NoSePuede(f"the belt of {a} at {q['c'][0]},{q['c'][1]} carries {' and '.join(q['items'])} mixed; connect cannot do that, the player has to join it")
        if not bocas and not any(item in e["lados"].values() for e in f["entra"]): ent = sorted({v for e in f["entra"] for v in e["lados"].values()} | {x["fluido"] for x in f["fluidos"]} | set(self.entradas(f))); raise NoSePuede(f"{a} does not take {item}" + (f"; it takes {', '.join(ent)}" if ent else "; it takes no inputs"))
        if L:            # la cuenta entera antes de tocar nada: si no, primero falta para el tramo de la entrada y luego para la línea
            pag, err = [], None; lenta = {}      # lenta: las que no se pueden pagar con la cinta de su salida, pero sí con la normal
            for k in L:
                s = self.F[k]["sale"]; D_ = [abs(e["c"][0] - s["c"][0]) + abs(e["c"][1] - s["c"][1]) for e in f["entra"] if item in e["lados"].values()]; largo = max(D_, default=0) + 4 * len(D_)
                try: self.paga({s["tipo"]: math.ceil(largo * 1.05)}); pag.append(k)
                except NoSePuede as e:
                    if s["tipo"] in SALTO and s["tipo"] != "transport-belt":
                        try: self.paga({"transport-belt": math.ceil(largo * 1.05)}); pag.append(k); lenta[k] = s["tipo"]; continue
                        except NoSePuede as e2: e = e2
                    err = err or e
            if not pag: raise err
            L = pag
        if not L: lenta = {}
        directas = [((e["c"][0] - dx, e["c"][1] - dy), e["d"]) for e in f["entra"] if "d" in e and item in e["lados"].values() for dx, dy in (PASO[e["d"]],)]
        n0 = len(f["piezas"]); previo = self.mezclas(a); extra_p = len(f["piezas"]) - n0; metas = directas + [((e["mezcla"][0], e["mezcla"][1] + (-1 if k == "1" else 1)), S if k == "1" else N) for e in f["entra"] if "d" not in e for k, v in e["lados"].items() if v == item] + [(tuple(b["c"]), b["d"]) for b in bocas]
        pide = 0 if L else self.gasta(item, a)
        T = self.tomas(item, metas[0][0], fuente=de) if ramal and de and not L and metas else None
        vieja, cabos = self._linea_vieja(item, f)
        if vieja and not cabos and (D := self._duenos(vieja[0], item)):      # su línea sigue unida a otra de las nuestras: solo faltaba apuntarlo
            for k in D:
                if a not in self.F[k].setdefault("ramas", []): self.F[k]["ramas"].append(a)
            f["conectado"].append(item); self.guarda(); return f"CONNECTED: the {item} line that {a} already had still stands, and {', '.join(D)} feeds it. Nothing had to be built." + self.espera(a), dict(previo)
        if cabos:      # la línea de antes se quedó sin quien la llene: se alarga desde su principio, y revive también lo que sale de ella
            ult = ""
            for k in (L or [None]):
                for c in cabos:
                    try: return self._alarga(item, a, k, c, vieja, pide)
                    except NoSePuede as e:
                        if "not enough materials" in str(e) and len(L) <= 1: raise
                        ult = str(e)
            raise NoSePuede(f"{a} still has its old {item} line, which starts at {cabos[0][0][0]},{cabos[0][0][1]} and has nothing behind it, and it cannot be extended: {ult}")
        mal = []
        for k in (L or [None]):
            self.usa_plano = a if bocas else None; self.usa = directas[0][0] if directas else None
            try:
                ents, p = self.lleva(item, metas, ((self.F[k]["sale"]["c"][0], self.F[k]["sale"]["c"][1]), self.F[k]["sale"].get("d", E)) if k else None, "transport-belt" if not k or k in lenta else self.F[k]["sale"]["tipo"], quita=self._c_stock(k) if k else (), pide=pide, tomas=T)
                if k and k not in lenta and self.F[k]["sale"]["tipo"] != "transport-belt":      # el camino de verdad puede salir más largo que la cuenta de antes
                    try: self._paga(self._con_tierra(ents))
                    except NoSePuede: ents, p = self.lleva(item, metas, ((self.F[k]["sale"]["c"][0], self.F[k]["sale"]["c"][1]), self.F[k]["sale"].get("d", E)), "transport-belt", quita=self._c_stock(k), pide=pide); lenta[k] = self.F[k]["sale"]["tipo"]
                if k: self._paga(self._con_tierra(ents))      # si este camino no se puede pagar, se prueba con la fábrica siguiente
                n = k; break
            except NoSePuede as e: mal.append((k, str(e)))
            finally: self.usa_plano = self.usa = None
        else: raise NoSePuede(mal[0][1] if len(mal) == 1 else f"cannot bring {item} from any of {', '.join(k for k, _ in mal)}: " + "; ".join(f"{k} ({e})" for k, e in mal))
        flujo = "" if n else self._flujo(p, item, a, pide)
        if n and n in lenta and not any(e["name"] == lenta[n] for e in ents): flujo = f" It is laid with transport-belt (up to 450/min in each lane) because there are not enough materials for {lenta[n]}, the kind that leaves {n}."
        stock = n if n and self.F[n].get("stock") else None; g = dict(Counter(self.construye(ents, de=a, stock_de=stock)) + previo)
        for b in bocas: b["items"] = [item]
        if n: self.F[n]["destino"] = a
        else:
            for k in self._duenos(p, item):
                if a not in self.F[k].setdefault("ramas", []): self.F[k]["ramas"].append(a)
        f.setdefault("lineas", {})[item] = [[math.floor(e["x"]), math.floor(e["y"]), e["dir"]] for e in ents if e["name"] in SALTO]
        f["conectado"].append(item); self.guarda()
        aviso, g = self._repone_stock(item, stock, g)
        salto_aviso = f" (skipped {', '.join(k for k, _ in mal)}, which could not reach {a})" if mal else ""
        return f"CONNECTED: {item} now goes from the belt at {p[0]},{p[1]} to {len(metas)} input(s) of {a}, with {len(ents) + extra_p} pieces.{flujo}{salto_aviso}" + aviso + self.espera(a), g
    def _antes(self, puntos):
        """{casilla: a cuántas de esas entradas llega lo que pasa por ella}, siguiendo las cintas hacia atrás."""
        r = self.J('''local s=game.surfaces.nauvis local o={} for _,p in pairs{%s} do local b=s.find_entities_filtered{position={p[1]+.5,p[2]+.5},radius=.6,type={"transport-belt","splitter","underground-belt"}}[1] if b then local vis,cola,i={[b.unit_number]=true},{b},1
         local function mete(q) if q and q.type~="entity-ghost" and not vis[q.unit_number] then vis[q.unit_number]=true cola[#cola+1]=q end end
         while cola[i] and i<6000 do local e=cola[i] i=i+1 if e.type=="transport-belt" then local k=math.floor(e.position.x)..","..math.floor(e.position.y) o[k]=(o[k] or 0)+1 end for _,q in pairs(e.belt_neighbours.inputs) do mete(q) end if e.type=="underground-belt" and e.belt_to_ground_type=="output" then mete(e.underground_belt_neighbour) end end end end rcon.print(helpers.table_to_json(o))''' % ",".join(f"{{{x},{y}}}" for x, y in puntos))
        return {tuple(map(int, k.split(","))): n for k, n in r.items()} if isinstance(r, dict) else {}
    def _linea_vieja(self, item, f):
        """La línea que una construcción ya tuvo para ese material: (sus cintas que siguen en pie, [(casilla, dirección)] desde donde se puede volver a llenar)."""
        L = f.get("lineas", {}).get(item) or []
        if not L: return [], []
        r = self.J("""local s=game.surfaces.nauvis local b=s.find_entities_filtered{position={%d+.5,%d+.5},radius=.3,force="player",type={"transport-belt","underground-belt"}}[1] local o={} if b then local vis,cola,i={[b.unit_number]=true},{b},1
         while cola[i] and i<6000 do local e=cola[i] i=i+1 local I={} for _,q in pairs(e.belt_neighbours.inputs) do if q.type~="entity-ghost" then I[#I+1]=q end end if e.type=="underground-belt" and e.belt_to_ground_type=="output" then local q=e.underground_belt_neighbour if q and q.type~="entity-ghost" then I[#I+1]=q end end
          if #I==0 and e.type=="transport-belt" then o[#o+1]={math.floor(e.position.x),math.floor(e.position.y),e.direction} end for _,q in pairs(I) do if not vis[q.unit_number] then vis[q.unit_number]=true cola[#cola+1]=q end end end end rcon.print(helpers.table_to_json{pie=b~=nil,o=o})""" % tuple(L[0][:2]))
        if not r["pie"]: return [], []
        if self._duenos(L[0], item): return L, []
        mina = {(q[0], q[1]) for q in L}; C = []
        for x, y, d in sorted(r["o"] or [], key=lambda q: (q[0], q[1]) not in mina):
            dx, dy = PASO[d]; C += [((x - ex, y - ey), k) for k, (ex, ey) in PASO.items() if (ex, ey) != (-dx, -dy)]      # por detrás o por los lados
        return (L, C) if C else ([], [])
    def _alarga(self, item, a, n, cabo, vieja, pide):
        s = self.F[n]["sale"] if n else None; f = self.F[a]; ents, p = self.lleva(item, [cabo], (tuple(s["c"]), s.get("d", E)) if n else None, s["tipo"] if n else "transport-belt", quita=self._c_stock(n) if n else (), pide=pide); flujo = "" if n else self._flujo(p, item, a, pide)
        stock = n if n and self.F[n].get("stock") else None; g = self.construye(ents, de=a, stock_de=stock)
        if n: self.F[n]["destino"] = a
        else:
            for k in self._duenos(p, item):
                if a not in self.F[k].setdefault("ramas", []): self.F[k]["ramas"].append(a)
        f["lineas"][item] = vieja + [[math.floor(e["x"]), math.floor(e["y"]), e["dir"]] for e in ents if e["name"] in SALTO]; f["conectado"].append(item); self.guarda()
        otras = sorted(k for k, q in self.F.items() if k != a and item in self.entradas(q) and item not in q["conectado"] and (z := q.get("lineas", {}).get(item)) and set(self._duenos(z[0], item)) & set(self._duenos(vieja[0], item)))
        for k in otras:
            for d in self._duenos(vieja[0], item):
                if k not in self.F[d].setdefault("ramas", []): self.F[d]["ramas"].append(k)
            self.F[k]["conectado"].append(item)
        if otras: self.guarda()
        aviso, g = self._repone_stock(item, stock, g)
        return f"CONNECTED: {a} still had its old {item} line with nothing behind it; {len(ents)} pieces now join it to {n or f'the belt at {p[0]},{p[1]}'}." + (f" {', '.join(otras)}, fed from that same line, get{'s' if len(otras) == 1 else ''} {item} again too." if otras else "") + flujo + aviso + self.espera(a), g
    def _duenos(self, p, item):
        """Las construcciones nuestras cuya salida llega a la cinta p, siguiéndola hacia atrás."""
        S = {n: f["sale"]["c"] for n, f in self.F.items() if f["item"] == item and f["sale"]}
        r = self.J('''local s=game.surfaces.nauvis local b=s.find_entities_filtered{position={%d+.5,%d+.5},radius=.6,type={"transport-belt","splitter"}}[1] local o={} if b then local S={%s} local vis,cola,i={[b.unit_number]=true},{b},1
         local function mete(q) if q and q.type~="entity-ghost" and not vis[q.unit_number] then vis[q.unit_number]=true cola[#cola+1]=q end end
         while cola[i] and i<6000 do local e=cola[i] i=i+1 for k,c in pairs(S) do if math.abs(e.position.x-c[1]-.5)<=1 and math.abs(e.position.y-c[2]-.5)<=1 then o[k]=1 end end for _,q in pairs(e.belt_neighbours.inputs) do mete(q) end if e.type=="underground-belt" and e.belt_to_ground_type=="output" then mete(e.underground_belt_neighbour) end end end rcon.print(helpers.table_to_json(o))''' % (p[0], p[1], ",".join(f"{k}={{{x},{y}}}" for k, (x, y) in S.items())))
        return sorted(r) if isinstance(r, dict) else []
    def otra(self, item): return f"place pumpjacks on more {item} wells with mine" if item in self.C.d["crudos"] and item in self.C.d["fluidos"] and item != "water" else f"place another mine of {item} with mine" if item not in self.C.d["recetas"] and item not in self.C.d["fluidos"] and item not in (self.C.d.get("con_fluido") or {}) else f"build another factory of {item}"
    def _ociosa(self, n):
        """¿Está parada, porque nadie se lleva lo que hace, al menos la mitad de una construcción nuestra?"""
        f = self.F[n]
        if f["clase"] == "train":
            if "power" not in f["conectado"]: return False
            r = self._datos_tren(n)
            if r.get("mal") or r.get("roto") or r.get("seca") or r.get("estado") == "no_path" or not f.get("red") and (r.get("trenes", 0) > 1 or r.get("ajenas")): return False
            pila = r.get("pila") or 50
            return (r.get("descargado") or 0) >= min(16 * pila, max(2 * f["por_min"], 4 * pila))
        P = [q[1:3] for q in f.get("piezas", ()) if any(k in q[0] for k in ("mining-drill", "furnace", "assembling-machine", "chemical-plant", "centrifuge"))]
        r = self.J('''local s,e=game.surfaces.nauvis,defines.entity_status local n,k=0,0 for _,p in pairs{%s} do local m=s.find_entities_filtered{position=p,radius=.3,force="player",type={"mining-drill","furnace","assembling-machine"}}[1] if m then n=n+1 if m.status==e.waiting_for_space_in_destination or m.status==e.full_output then k=k+1 end end end rcon.print(helpers.table_to_json{n=n,k=k})''' % ",".join(f"{{{x},{y}}}" for x, y in P)) if P else {"n": 0, "k": 0}
        return r["n"] > 0 and r["k"] * 2 >= r["n"]
    def _reparte(self, item, a, de=None):
        """'a' ya tiene ese material pero le falta: lo que le sobra a otra mina o fábrica nuestra, que ya sirve a alguien, sale por un divisor hacia la línea de 'a'."""
        if (z := self.sin_cinta().get(a)): raise NoSePuede(f"{item} is already connected to {a}, but {len(z)} belts of its lines are gone, around ({z[0]['x']:.0f},{z[0]['y']:.0f}), so what comes after them gets nothing. More {item} would not help: use repair first")
        L = self.F[a].get("lineas", {}).get(item) or []; ya = set(self.alimenta(a, item)) | (set(self._duenos(L[-1], item)) if L else set())
        B = self._bocas(a, item); B = {tuple(c): set(self._duenos(c, item)) for c in B} if len(B) > 1 else {}      # entradas a las que no llega lo de una fábrica que ya sirve a 'a'
        D = [k for k, f in self.F.items() if f["item"] == item and f["sale"] and k != a and (k not in ya or any(k in q for q in B.values()) and not all(k in q for q in B.values())) and self._ociosa(k)]
        D.sort(key=lambda k: k not in ya)
        if de:
            if de not in D: raise NoSePuede(f"{item} is already connected to {a}, and " + (f"{de} already feeds all its inputs" if de in ya else f"the output of {de} already goes to {self.F[de].get('destino') or 'another place'}, with no {item} to spare now: everything it makes is being used") + (f"; {', '.join(D[:4])} has some to spare" if D else ""))
            D = [de]
        if not D: raise NoSePuede(f"{item} is already connected to {a}, and none of your other constructions has {item} to spare. If it gets too little, {self.otra(item)}, give it power and send this same connect again: it joins the line that {a} already has")
        ult = ""
        for n in D:
            f = self.F[n]; X = {(q[0], q[1]) for k in (f.get("destino"), *f.get("ramas", ())) if k in self.F for q in self.F[k].get("lineas", {}).get(item) or ()} | {(math.floor(p[1]), math.floor(p[2])) for p in f.get("piezas", ()) if p[0] in SALTO}
            T = [t for t in self.tomas(item, f["sale"]["c"]) if (t[0], t[1]) in X and n in self._duenos(t, item)] if X else []
            if not T: ult = f"the belt of {n} has no straight stretch with room beside it for a splitter"; continue
            try: return self._refuerza(item, a, n, T, [c for c, q in B.items() if n not in q] if n in ya else None)
            except NoSePuede as e:
                if "not enough materials" in str(e): raise
                ult = str(e)
        raise NoSePuede(f"{item} is already connected to {a}, and what {', '.join(D)} could spare cannot reach that line ({ult}). Instead, {self.otra(item)}, give it power and send this same connect again")
    def _mas(self, item, a, L):
        """Más de un material que 'a' ya recibe por cinta: las salidas libres L entran en su línea, o lo que le sobre a otra."""
        if not L: return self._reparte(item, a)
        mal = []
        for k in L:
            try: t, g = self._refuerza(item, a, k); return t + (f" (skipped {', '.join(q for q, _ in mal)}, which could not join)" if mal else ""), g
            except NoSePuede as e:
                if any(q in str(e) for q in ("cannot be extended", "no straight stretch")): raise
                mal.append((k, str(e)))
        if len(mal) == 1: raise NoSePuede(mal[0][1])
        raise NoSePuede(f"{item} is already connected to {a}, and none of {', '.join(k for k, _ in mal)} could join that line: " + "; ".join(f"{k} ({e.split('join that line: ')[-1]})" for k, e in mal))
    def _a_caballo(self, item, a, libres=()):
        """Un divisor sobre dos cintas paralelas y pegadas que llevan lo mismo en el mismo sentido: la línea de 'a', que va corta, y otra que va llena y parada. No necesita sitio."""
        R = {(x, y): d for x, y, d in self.F[a].get("lineas", {}).get(item) or []}; P = []
        for (x, y), d in R.items():
            dx, dy = PASO[d]
            if R.get((x - dx, y - dy)) == d == R.get((x + dx, y + dy)): P += [[x, y, d, lx, ly] for lx, ly in ((dy, -dx), (-dy, dx)) if (x + lx, y + ly) not in R]
        if not P: return None
        r = self.J('''local s=game.surfaces.nauvis local it="%s" local V={[0]={0,-1},[4]={1,0},[8]={0,1},[12]={-1,0}} local o={}
         local function en(x,y) return s.find_entities_filtered{position={x+.5,y+.5},radius=.3,type="transport-belt",force="player"}[1] end
         local function pura(b) local n=0 for l=1,2 do local q=b.get_transport_line(l) local k=q.get_item_count(it) if k<#q then return end n=math.max(n,k) end return n end
         for _,p in pairs(helpers.json_to_table(%s)) do local v=V[p[3]] local x,y=p[1]+p[4],p[2]+p[5] local b,c=en(p[1],p[2]),en(x,y)
          if b and c and b.name==c.name and b.direction==p[3] and c.direction==p[3] and #b.belt_neighbours.inputs==1 and #c.belt_neighbours.inputs==1 then
           local mia,suya=pura(b),pura(c) local bien=mia and suya and mia<=2 and suya>=4
           for _,k in pairs{-1,1} do for _,z in pairs{{p[1],p[2]},{x,y}} do local e=en(z[1]+k*v[1],z[2]+k*v[2]) if not e or e.direction~=p[3] or #e.belt_neighbours.inputs~=1 or not pura(e) then bien=false end end end
           if bien then o[#o+1]={p[1],p[2],p[3],p[4],p[5],b.name} end end end rcon.print(helpers.table_to_json(o))''' % (item, texto_lua(P)))
        z = self.F[a]["caja"]
        for x, y, d, lx, ly, tipo in sorted(l_(r), key=lambda q: -abs(q[0] - (z[0] + z[2]) / 2) - abs(q[1] - (z[1] + z[3]) / 2)):
            otra = (x + lx, y + ly); D = [k for k in self._duenos(otra, item) if k != a]
            if not D or set(D) <= set(self._duenos((x, y), item)): continue      # es la misma línea: no traería nada nuevo
            e = {"name": tipo.replace("transport-belt", "splitter"), "x": x + .5 + lx / 2, "y": y + .5 + ly / 2, "dir": d, "cambia": True, "id": item}
            try: g = self.construye([e], de=a)
            except NoSePuede as err: raise NoSePuede(f"{item} is already connected to {a}, and its line has no room beside it. A splitter over it and the full belt of {item} next to it, at {x},{y}, would share that belt, but {err}")
            va = sorted({k for k, f in self.F.items() if k != a and any((q[0], q[1]) == otra for q in f.get("lineas", {}).get(item) or ())})
            for f in self.F.values():
                f["piezas"] = [p for p in f.get("piezas") or [] if p[0] != tipo or (math.floor(p[1]), math.floor(p[2])) not in ((x, y), otra)]
                if (l := f.get("lineas", {}).get(item)): f["lineas"][item] = [q for q in l if (q[0], q[1]) not in ((x, y), otra)]
            self.F[a]["piezas"].append([e["name"], e["x"], e["y"]])
            for k in D:
                if a != self.F[k].get("destino") and a not in self.F[k].setdefault("ramas", []): self.F[k]["ramas"].append(a)
            self.guarda()
            return f"CONNECTED: the {item} line of {a} had no room beside it, so a splitter at {x},{y} now joins it with the full belt of {item} that runs next to it" + (f" towards {' and '.join(va)}" if va else "") + f", fed by {', '.join(D)}: they share it." + (f" The output of {', '.join(libres)} is still free." if libres else "") + self.espera(a), g
        return None
    def _bocas(self, a, item):
        """Las casillas por las que ese material entra en 'a', primero las que menos tienen ahora en su cinta."""
        E_ = [e for e in self.F[a]["entra"] if item in e["lados"].values()]
        if len(E_) < 2: return [e["c"] for e in E_]
        r = self.J('local s=game.surfaces.nauvis local o={} for i,P in ipairs(helpers.json_to_table(%s)) do local n=0 for _,p in pairs(P) do local e=s.find_entities_filtered{position={p[1]+.5,p[2]+.5},radius=.3,force="player",type={"transport-belt","underground-belt","splitter"}}[1] if e then n=n+e.get_item_count("%s") end end o[i]=n/#P end rcon.print(helpers.table_to_json(o))' % (texto_lua([[list(q) for q in e.get("tramo") or [e["c"]]] for e in E_]), item))
        return [e["c"] for _, e in sorted(zip(l_(r), E_), key=lambda q: q[0])]
    def _refuerza(self, item, a, n, tomas=None, bocas=None):
        """La salida de otra fábrica nuestra entra de lado en la línea que 'a' ya tiene o en la cinta de otra que solo la alimenta a ella, lo más cerca posible. tomas: las casillas de su cinta de donde sacar un ramal, si ya sirve a otra."""
        L = self.F[a].get("lineas", {}).get(item) or []; R = {(x, y): d for x, y, d in L}; tramos = [*([(None, R)] if R else []), *self._afluentes(a, item, n)]
        if not tramos: raise NoSePuede(f"{item} is already connected to {a}, and the line that brings it cannot be extended")
        solo = bool(bocas); bocas = bocas or self._bocas(a, item); V = [self._antes([c]) for c in bocas] if solo or len(bocas) > 1 else []
        try: return self._entra_de_lado(item, a, n, tramos, tomas, V, len(V))
        except NoCabe as e:
            if R and (T := self._tronco(a, item, n, R)):      # un ramal corto no tiene hueco: se entra antes, en la cinta de la que sale
                try: return self._entra_de_lado(item, a, n, [T], tomas, V, len(V))
                except NoCabe: pass
            if len(V) > 1:      # no cabe donde llegue a todas las entradas: al menos a una, primero la que menos tiene
                try: return self._entra_de_lado(item, a, n, tramos, tomas, V, 1)
                except NoCabe: pass
            raise NoSePuede(f"{item} is already connected to {a}, and {n} cannot join that line: {e}. The belt that it comes from has no room either")
    def _tronco(self, a, item, n, R):
        """(construcción, {casilla: dirección}) de la cinta de la que sale la línea de 'a', aguas arriba y solo donde lleva nada más que ese material; None si no hay."""
        de = [k for k in self.alimenta(a, item) if k != n]
        if not de: return None
        d = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local vis,cola,i,o={},{},1,{} local function mete(e) if e and e.valid and e.force==f and not vis[e.unit_number] then vis[e.unit_number]=true cola[#cola+1]=e end end
         for _,p in pairs(helpers.json_to_table(%s)) do mete(s.find_entities_filtered{position={p[1]+.5,p[2]+.5},radius=.3,force=f,type={"transport-belt","underground-belt","splitter"}}[1]) end local k=#cola
         while cola[i] and i<k+500 do local e=cola[i] local puro=true for l=1,e.get_max_transport_line_index() do local t=e.get_transport_line(l) if #t>t.get_item_count("%s") then puro=false end end
          if puro then if i>k and e.type=="transport-belt" then o[#o+1]={math.floor(e.position.x),math.floor(e.position.y),e.direction} end for _,q in pairs(e.belt_neighbours.inputs) do mete(q) end if e.type=="underground-belt" and e.belt_to_ground_type=="output" then mete(e.underground_belt_neighbour) end end i=i+1 end
         rcon.print(helpers.table_to_json(o))''' % (texto_lua([list(c) for c in R]), item))
        if not isinstance(d, list) or not d: return None
        T = {(x, y): z for x, y, z in d}; return max(de, key=lambda k: sum((math.floor(p[1]), math.floor(p[2])) in T for p in self.F[k]["piezas"])), T
    def _afluentes(self, a, item, menos):
        """[(construcción, {casilla: dirección})] de las cintas nuestras que solo llevan ese material a 'a'."""
        K = [k for k in self.alimenta(a, item) if k != menos and self.F[k].get("destino") == a and not self.F[k].get("ramas")]; r = []
        for k in K:
            f = self.F[k]; s = f.get("sale"); P = [p for p in f["piezas"] if p[0].endswith(("transport-belt", "underground-belt"))]
            if not P or not s: continue
            d = self.J('''local s=game.surfaces.nauvis local mio={} for _,p in pairs{%s} do for _,e in pairs(s.find_entities_filtered{position=p,radius=.3,force="player",type={"transport-belt","underground-belt"}}) do mio[e.unit_number]=true end end local b=s.find_entities_filtered{position={%d+.5,%d+.5},radius=.3,force="player",type={"transport-belt","underground-belt"}}[1] local o={} if b and mio[b.unit_number] then local vis,cola,i={[b.unit_number]=true},{b},1 local function mete(q) if q and mio[q.unit_number] and not vis[q.unit_number] then vis[q.unit_number]=true cola[#cola+1]=q end end while cola[i] and i<6000 do local e=cola[i] i=i+1 if e.type=="transport-belt" then o[#o+1]={math.floor(e.position.x),math.floor(e.position.y),e.direction} end for _,q in pairs(e.belt_neighbours.outputs) do mete(q) end if e.type=="underground-belt" and e.belt_to_ground_type=="input" then mete(e.underground_belt_neighbour) end if %s then for _,q in pairs(e.belt_neighbours.inputs) do mete(q) end if e.type=="underground-belt" and e.belt_to_ground_type=="output" then mete(e.underground_belt_neighbour) end end end end rcon.print(helpers.table_to_json(o))''' % (",".join(f"{{{p[1]},{p[2]}}}" for p in P), s["c"][0], s["c"][1], "true" if f["clase"] == "mine" else "false"))
            if isinstance(d, list) and d: r.append((k, {(x, y): z for x, y, z in d}))
        o = self.F[menos]["sale"]["c"]; return sorted(r, key=lambda q: min(abs(x - o[0]) + abs(y - o[1]) for x, y in q[1]))
    def _entra_de_lado(self, item, a, n, tramos, tomas, V=(), minimo=0):
        """V: por cada entrada de 'a', las casillas cuya carga llega a ella; minimo: a cuántas de esas entradas tiene que llegar."""
        s = self.F[n]["sale"]; o = s["c"]; ult = "its line has no straight stretch with room beside it"; desde = tomas or [o]
        # si la línea se reparte entre varias entradas, mejor unirse antes de la bifurcación: detrás solo le llegaría a una
        C = []; pocas = lambda c, dm: [q for q in V if (c[0] + PASO[dm][0], c[1] + PASO[dm][1]) in q]
        for via, R in tramos:
            self.usa_sale = None if tomas else tuple(o)
            try: M = self.mapa(self._caja(*R, m=3))
            finally: self.usa_sale = None
            for (x, y), d in R.items():
                dx, dy = PASO[d]
                if R.get((x - dx, y - dy)) != d or R.get((x + dx, y + dy)) != d or (k := sum((x, y) in q for q in V)) < minimo: continue
                for lx, ly in ((dy, -dx), (-dy, dx)):
                    c = (x + lx, y + ly)
                    if c not in M.fijo and c not in M.lleno: C.append(((-k, next((i for i, q in enumerate(V) if (x, y) in q), 0)), min(abs(c[0] - q[0]) + abs(c[1] - q[1]) for q in desde), via is not None, c, next(k for k, v in PASO.items() if v == (-lx, -ly)), via))
        usados, prob = {}, set()
        for _, _, _, c, dm, via in sorted(C):
            u = usados.setdefault(via, [])
            if (c, dm) in prob or len(u) >= 6 or any(abs(c[0] - p[0]) + abs(c[1] - p[1]) < 8 for p in u): continue
            u.append(c); prob.add((c, dm))
            try:
                ents, _ = self.lleva(item, [(c, dm)], None if tomas else (tuple(o), s.get("d", E)), s["tipo"], quita=() if tomas else self._c_stock(n), tomas=tomas and sorted(tomas, key=lambda q: abs(c[0] - q[0]) + abs(c[1] - q[1])))
                stock = n if not tomas and self.F[n].get("stock") else None; g = self.construye(ents, de=n, stock_de=stock)
            except NoSePuede as e:
                if "not enough materials" in str(e): raise NoSePuede(f"{n} can join {f'the belt of {via}, which goes to {a},' if via else f'the line of {a}'} with {len(ents)} pieces, but there are {e}")      # hay camino: lo que falta es material, y otro sitio más lejos costaría más
                ult = str(e); continue
            q_ = len(pocas(c, dm)); falta = f" It reaches only {q_} of the {len(V)} inputs where {a} takes {item}, because there was no room to join before they split. If {a} still lacks it once {n} has filled its belt, send this same connect again: it takes what {n} has to spare to the other input." if 0 < q_ < len(V) else ""
            if tomas and self.F[n].get("destino") == a:
                self.guarda(); return f"CONNECTED: {n} already fed {a}, but not all of its {item} inputs. A branch of its belt, with {len(ents)} pieces, now reaches the input that got nothing from it." + falta, g
            if tomas:
                if a not in self.F[n].setdefault("ramas", []): self.F[n]["ramas"].append(a)
                if via: self.F[n]["via"] = via
                self.guarda(); return f"CONNECTED: {n} had {item} to spare, and a branch of its belt now joins {f'the belt of {via}, which goes to {a}' if via else f'the line that {a} already had'}, with {len(ents)} pieces: {a} gets both supplies, and {n} still feeds the others." + falta, g
            self.F[n]["destino"] = a; self.F[n].update({"via": via} if via else {}); self.guarda()
            aviso, g = self._repone_stock(item, stock, g)
            return f"CONNECTED: {item} from {n} now joins {f'the belt of {via}, which goes to {a}' if via else f'the line that {a} already had'}, with {len(ents)} pieces: {a} gets both supplies." + falta + aviso + self.espera(n), g
        raise NoCabe(ult)
    def donde(self, n, zona=None):
        """El centro de una construcción, dicho siempre igual."""
        c = self.F[n]["caja"]; d = distancia_caja(zona.punto, c) if zona else 0
        return f"around ({(c[0] + c[2]) // 2},{(c[1] + c[3]) // 2})" + (f" ({d:.4g} tiles from the requested point)" if zona else "")
    def gasta(self, item, a):
        """Lo que consume por minuto una construcción nuestra con su producto final a pleno ritmo: cuentan los cuellos de botella de la cadena, los brazos y el límite medido en el simulador."""
        if (f := self.F[a]).get("silo"): return f["por_min"] * self.C.d["recetas"]["rocket-part"]["e"].get(item, 0)
        x0, y0, x1, y1 = self.F[a]["caja"]
        d = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local ci,co={},{} for _,e in pairs(s.find_entities_filtered{force=f,type="inserter",area={{%d,%d},{%d,%d}}}) do local r=e.prototype.get_inserter_rotation_speed(e.quality)*3600*e.inserter_target_pickup_count local d,p=e.drop_target,e.pickup_target if d and d.unit_number then ci[d.unit_number]=(ci[d.unit_number] or 0)+r end if p and p.unit_number then co[p.unit_number]=(co[p.unit_number] or 0)+r end end local o={} for _,m in pairs(s.find_entities_filtered{force=f,type={"assembling-machine","furnace"},area={{%d,%d},{%d,%d}}}) do local q=m.get_recipe() or (m.type=="furnace" and m.previous_recipe and prototypes.recipe[type(m.previous_recipe.name)=="string" and m.previous_recipe.name or m.previous_recipe.name.name]) if q then local z=o[q.name] or {n=0,e={},p={}} local c,ni,no=60*m.crafting_speed/q.energy,0,0 for _,i in pairs(q.ingredients) do z.e[i.name]=i.amount if i.type=="item" then ni=ni+i.amount end end for _,i in pairs(q.products) do local k=(i.amount or ((i.amount_min or 0)+(i.amount_max or 0))/2)*(i.probability or 1) z.p[i.name]=k if i.type=="item" then no=no+k end end local x,y=ci[m.unit_number],co[m.unit_number] if x and ni>0 then c=math.min(c,x/ni) end if y and no>0 then c=math.min(c,y/no) end z.n=z.n+c o[q.name]=z end end rcon.print(helpers.table_to_json{o=o,b=f.inserter_stack_size_bonus})''' % (x0 - 2, y0 - 2, x1 + 3, y1 + 3, x0, y0, x1 + 1, y1 + 1))
        t = d.get("o") if isinstance(d, dict) else {}; R = [(z["n"], dict(z["e"] or {}), dict(z["p"] or {})) for z in t.values()] if isinstance(t, dict) else []; todo = sum(n * e.get(item, 0) for n, e, _ in R)
        final = self.F[a]["item"]; F = [j for j, q in enumerate(R) if q[2].get(final)]
        if not F: return todo
        def cadena(j, cant, pila, uso):
            uso[j] = uso.get(j, 0) + cant; r = cant * R[j][1].get(item, 0)
            for i, c in R[j][1].items():
                if i != item and i not in pila and (k := next((k for k, q in enumerate(R) if q[2].get(i)), None)) is not None: r += cadena(k, cant * c / R[k][2][i], pila + (i,), uso)
            return r
        res = []
        for j in F:
            uso = {}; u = cadena(j, 1 / R[j][2][final], (final,), uso); res.append((min(R[k][0] / v for k, v in uso.items()), u))
        sal = sum(c for c, _ in res); tope = self.F[a].get("tope")
        k = min(1, tope / sal) if tope and sal and not d.get("b") else 1
        return min(todo, sum(c * u for c, u in res) * k)
    def _flujo(self, p, item, a, pide=0):
        r, cofre = self.caudal(p, item)
        if r: return f" What feeds that belt can make up to {r:.0f}/min, shared with whatever already uses it." + (f" {a} at full speed uses up to {pide:.0f}/min, so this belt is not enough for that, and no better one was found: to give it more, {self.otra(item)} and connect it to {a} too." if r < pide else "")
        return f" WARNING: nothing that makes {item} feeds that belt" + (f", only chests that hold {cofre} now" if cofre else ", it only has leftovers") + f"; {a} will stop when they run out. Making {item} in a factory of yours would last."

    def _tubos_propios(self, item, salvo=None):
        """({casilla de tubo: construcción}, {casillas de subterráneos}) de nuestras construcciones que sacan ese fluido."""
        mias, bajos = {}, set()
        for k, f in self.F.items():
            if k == salvo: continue
            if (s := (f.get("salidas") or {}).get(item)) and s.get("tipo") == "pipe":
                mias[tuple(s["c"])] = k
            elif f.get("item") == item and f.get("sale") and f["sale"]["tipo"] == "pipe":
                if f["clase"] == "train":      # solo el andén de descarga da fluido; los tubos de carga pertenecen a otra red
                    mias[tuple(f["sale"]["c"])] = k; continue
                for p in f.get("piezas", ()):
                    if p[0] == "pipe": mias[math.floor(p[1]), math.floor(p[2])] = k
                    elif p[0] == "pipe-to-ground": bajos.add((math.floor(p[1]), math.floor(p[2])))
                mias.setdefault(tuple(f["sale"]["c"]), k)
        return mias, bajos
    @staticmethod
    def _norm_caja(b): return (math.floor(b[0]), math.floor(b[1]), max(math.floor(b[0]) + 1, math.ceil(b[2])), max(math.floor(b[1]) + 1, math.ceil(b[3])))
    @staticmethod
    def _une_cajas(a, b): return b if a is None else a if b is None else (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))
    @staticmethod
    def _ext_caja(b): return 0 if b is None else max(b[2] - b[0], b[3] - b[1])
    def _caja_red(self, c):
        b = self.J('local e=game.surfaces.nauvis.find_entities_filtered{position={%d+.5,%d+.5},radius=.4,force="player",type={"pipe","pipe-to-ground","storage-tank"}}[1] local ok,b=pcall(function() return e and e.get_fluid_segment_extent_bounding_box(1) end) rcon.print(helpers.table_to_json(ok and b and {b.left_top.x,b.left_top.y,b.right_bottom.x,b.right_bottom.y} or {}))' % (c[0], c[1]))
        return self._norm_caja(b) if isinstance(b, list) and len(b) == 4 else (c[0], c[1], c[0] + 1, c[1] + 1)
    def _hay_bomba(self, n=1):
        if not hasattr(self, "C"): return False
        if self.C.d["recetas"].get("pump", {}).get("ok"): return True
        mat = self.mod("materiales"); return (mat if isinstance(mat, dict) else {}).get("pump", 0) >= n
    def _corta_tubo(self, M, trazo, item, lleno0, tubos0, bbox_ori, bbox_dest, tope):
        """Si la tubería supera el límite del juego, la corta en tramos rectos con el mínimo de bombas apuntando al destino."""
        def caja_t(B, ts):
            for x, y in ts: B = (x, y, x + 1, y + 1) if B is None else (min(B[0], x), min(B[1], y), max(B[2], x + 1), max(B[3], y + 1))
            return B
        if not trazo: return [], 0
        todo_b = self._une_cajas(bbox_ori, bbox_dest)
        for s, (u, v, b) in enumerate(trazo):
            if s > 0: todo_b = caja_t(todo_b, (u,))
            if b: todo_b = caja_t(todo_b, b[:2])
        if self._ext_caja(todo_b) <= tope: return list(M.ents), 0
        R_p = self.C.d["recetas"].get("pump", {}); mat = self.mod("materiales"); mat = mat if isinstance(mat, dict) else {}
        if not R_p.get("ok") and mat.get("pump", 0) < 1: raise NoSePuede(f"this {item} pipe is longer than {tope} tiles and needs pumps, but pump is not researched yet" + self._bloqueado("pump"))
        m = len(trazo); mios = {trazo[s][0] for s in range(1, m)} | {q for _, _, b in trazo if b for q in b[:2]}
        ajeno = lambda t: any(tubos0.get((t[0] + ax, t[1] + ay), item) != item for ax, ay in PASO.values())
        libre = lambda t, salvo=(): M.dentro(t) and t not in lleno0 and (t not in mios or t in salvo)
        dir_de = lambda a, b: next((d for d, (dx, dy) in PASO.items() if (a[0] + dx, a[1] + dy) == b), None)
        d_paso = lambda s: trazo[s][2][2] if trazo[s][2] else dir_de(trazo[s][0], trazo[s][1])
        tubo_e = lambda c: {"name": "pipe", "x": c[0] + .5, "y": c[1] + .5, "dir": N, "id": item}
        ptg_e = lambda c, d: {"name": "pipe-to-ground", "x": c[0] + .5, "y": c[1] + .5, "dir": d, "id": item}
        bomba_e = lambda t1, t2, d: {"name": "pump", "x": (t1[0] + t2[0] + 1) / 2, "y": (t1[1] + t2[1] + 1) / 2, "dir": d, "id": item}
        c_tubo, c_salto = {}, {}
        for s, (u, v, b) in enumerate(trazo):
            if b is None:
                if 1 <= s and s + 1 < m and (d := dir_de(u, v)) is not None and d_paso(s - 1) == d and d_paso(s + 1) == d:
                    dx, dy = PASO[d]; t_in, t_out = (u[0] - dx, u[1] - dy), (v[0] + dx, v[1] + dy)
                    if M.dentro(u) and M.dentro(v) and u not in lleno0 and v not in lleno0 and tubos0.get(t_in, item) == item and tubos0.get(t_out, item) == item and not any((q[0] + ax, q[1] + ay) in mios for q in (u, v) for ax, ay in ((-dy, dx), (dy, -dx))):
                        c_tubo[s] = {"paso": s, "nodos": (s, s + 1), "bomba": bomba_e(u, v, d), "antes": [], "despues": [], "ta": (), "td": ()}
                continue
            a, b_, d = b; dx, dy = PASO[d]; j = abs(b_[0] - a[0]) + abs(b_[1] - a[1]); T = [(a[0] + dx * i, a[1] + dy * i) for i in range(j + 1)]; ops = []
            for k in range(j):
                t1, t2 = T[k], T[k + 1]
                if not (libre(t1, {a}) and libre(t2, {b_})): continue
                t_in, t_out = u if k == 0 else T[k - 1], v if k == j - 1 else T[k + 2]
                if tubos0.get(t_in, item) != item or tubos0.get(t_out, item) != item: continue
                if k == 0: antes, ta = [], ()
                elif k == 1:
                    if ajeno(a) or any((a[0] + ax, a[1] + ay) in (mios - {u, a}) for ax, ay in PASO.values()): continue
                    antes, ta = [tubo_e(a)], (a,)
                else:
                    if not libre(T[k - 1]): continue
                    antes, ta = [ptg_e(a, (d + 8) % 16), ptg_e(T[k - 1], d)], (a, T[k - 1])
                if k == j - 1: despues, td = [], ()
                elif k == j - 2:
                    if ajeno(b_) or any((b_[0] + ax, b_[1] + ay) in (mios - {v, b_}) for ax, ay in PASO.values()): continue
                    despues, td = [tubo_e(b_)], (b_,)
                else:
                    if not libre(T[k + 2]): continue
                    despues, td = [ptg_e(T[k + 2], (d + 8) % 16), ptg_e(b_, d)], (T[k + 2], b_)
                ops.append({"paso": s, "nodos": (), "bomba": bomba_e(t1, t2, d), "antes": antes, "despues": despues, "ta": ta, "td": td})
            if ops: c_salto[s] = ops
        tramo_max = max(20, tope - 20); cortes = []; prev = None      # con margen si se puede; si no hay sitio (una red vieja que ya casi mide el máximo), hasta el límite del juego
        while True:
            if prev is None: B, s0, n0 = bbox_ori, 0, 1
            elif prev["nodos"]: B, s0, n0 = None, prev["paso"] + 1, prev["paso"] + 2
            else: B, s0, n0 = caja_t(None, prev["td"]), prev["paso"] + 1, prev["paso"] + 1
            mejor = None
            for s in range(s0, m):
                if s >= n0 and (c := c_tubo.get(s)) and self._ext_caja(B) <= tramo_max: mejor = c
                if s >= n0: B = caja_t(B, (trazo[s][0],))
                for c in c_salto.get(s, ()):
                    if self._ext_caja(caja_t(B, c["ta"])) <= tramo_max: mejor = c
                if trazo[s][2]: B = caja_t(B, trazo[s][2][:2])
            if self._ext_caja(self._une_cajas(B, bbox_dest)) <= tramo_max: break
            if mejor is None and tramo_max < tope: tramo_max, cortes, prev = tope, [], None; continue
            if mejor is None: raise NoSePuede(f"this {item} pipe is longer than {tope} tiles, and there is no free straight spot along its route for a pump")
            cortes.append(mejor); prev = mejor
        if not R_p.get("ok") and mat.get("pump", 0) < len(cortes): raise NoSePuede(f"this {item} pipe needs {len(cortes)} pumps (only {mat.get('pump', 0)} in stock), and pump is not researched yet" + self._bloqueado("pump"))
        quit_n = {i for c in cortes for i in c["nodos"]}; cort_s = {c["paso"]: c for c in cortes if not c["nodos"]}
        ents = [tubo_e(trazo[i][0]) for i in range(1, m) if i not in quit_n]
        for s, (_, _, b) in enumerate(trazo):
            if s in cort_s: c = cort_s[s]; ents += c["antes"] + [c["bomba"]] + c["despues"]
            elif b: ents += [ptg_e(b[0], (b[2] + 8) % 16), ptg_e(b[1], b[2])]
        ents += [c["bomba"] for c in cortes if c["nodos"]]
        return ents, len(cortes)
    def _luz_bombas(self, n, nb, g):
        """Si se pusieron bombas en una tubería, les lleva luz cuando la construcción ya la tiene, o avisa."""
        if not nb: return ""
        pl = nb != 1; self.instante()
        if es_lanzallamas(self.F[n]):
            if not self.sin_poste(n) and not self.sin_luz(n, {"pump"}): return ""
            try: g.update(self.luz(n, bombas=True)[1]); return ""
            except NoSePuede as e: return f" WARNING: the fuel line's pumps still need a working supply ({e})."
        if "power" not in self.F[n]["conectado"]: return f" Its pump{'s' * pl} will get electricity when you use power on {n}."
        if not self.sin_poste(n) and not self.sin_luz(n, {"pump"}): return f" The pump{'s' * pl} {'have' if pl else 'has'} power."
        try: g.update(self.luz(n)[1]); return f" The pump{'s' * pl} {'have' if pl else 'has'} power."
        except NoSePuede as e: return f" WARNING: the pump{'s' * pl} {'have' if pl else 'has'} no electricity yet ({e}): use power on {n}."
    def tubos_largos(self):
        """{construcción: por qué no le llega un líquido} cuando la red de su entrada pasa del límite del juego, que entonces la corta entera."""
        entradas = [[n, *x["c"], x["fluido"]] for n, f in self.F.items() for x in f.get("fluidos") or () if not es_lanzallamas(f) or x["fluido"] in f["conectado"]]
        r = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local o={} for _,q in pairs(helpers.json_to_table(%s)) do local e=s.find_entities_filtered{force=f,type="pipe",position={q[2]+.5,q[3]+.5},radius=.4}[1] if e and e.status==defines.entity_status.pipeline_overextended then local b=e.get_fluid_segment_extent_bounding_box(1) o[#o+1]={q[1],q[4],b and math.ceil(math.max(b.right_bottom.x-b.left_top.x,b.right_bottom.y-b.left_top.y)) or 0} end end rcon.print(helpers.table_to_json{l=o,tope=prototypes.utility_constants.default_pipeline_extent})''' % texto_lua(entradas)) if entradas else {}
        z = {}
        for n, flu, largo in (r.get("l") if isinstance(r.get("l"), list) else ()):
            L = sorted((k for k in self.alimenta(n, flu) if self.F[k]["clase"] == "mine"), key=lambda k: int(k[1:]) if k[1:].isdigit() else 0)
            z[n] = f"the {flu} pipe network that reaches it is {largo} tiles long, over the game's limit of {r['tope']}, so nothing flows in it: use repair, which puts a pump in it" + (f". If repair cannot, dismantle {L[-1]} (its pipeline goes with it), place it again and connect it to {n}" if L else "")
        return z
    def acorta_tubos(self):
        """Mete una bomba en cada red de tubos que pasa del límite del juego, donde la parte en dos que quepan: los pozos a un lado y lo que gasta al otro. Devuelve (textos, problemas, gasto)."""
        bien, mal, gasto = [], [], Counter()
        for _ in range(4):
            if not (z := self.tubos_largos()): break
            n = next(iter(z)); x = next(q for q in self.F[n]["fluidos"] if f"the {q['fluido']} pipe" in z[n]); flu = x["fluido"]; tope = int(self.L("rcon.print(prototypes.utility_constants.default_pipeline_extent)") or 320)
            d = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local e0=s.find_entities_filtered{force=f,type="pipe",position={%d+.5,%d+.5},radius=.4}[1] local red={["pipe"]=1,["pipe-to-ground"]=1,["storage-tank"]=1} local vis,cola,o={[e0.unit_number]=true},{e0},{} local i=1 while cola[i] do local e=cola[i] i=i+1 local ve,da,pide={},0,0 for _,c in pairs(e.get_fluid_box_pipe_connections(1) or {}) do local t=c.target if t then if red[t.type] then ve[#ve+1]=t.unit_number if not vis[t.unit_number] then vis[t.unit_number]=true cola[#cola+1]=t end else local k=(t.get_fluid_box_pipe_connections(c.target_fluidbox_index) or {})[c.target_pipe_connection_index] if k and k.flow_direction=="output" then da=1 else pide=1 end end end end local b=e.bounding_box o[#o+1]={e.unit_number,e.type,math.floor(e.position.x),math.floor(e.position.y),ve,da,pide,math.floor(b.left_top.x+.05),math.floor(b.left_top.y+.05),math.ceil(b.right_bottom.x-.05),math.ceil(b.right_bottom.y-.05)} end rcon.print(helpers.table_to_json(o))''' % tuple(x["c"]))
            pozos = {tuple(f["sale"]["c"]) for f in self.F.values() if f["clase"] in ("mine", "train") and f.get("item") == flu and f.get("sale")}; bocas = {tuple(q["c"]) for f in self.F.values() for q in f.get("fluidos") or () if q["fluido"] == flu}
            for q in d: q[5] = q[5] or (q[2], q[3]) in pozos; q[6] = q[6] or (q[2], q[3]) in bocas
            N = {q[0]: q for q in d}; ve = {k: list(q[4]) if isinstance(q[4], list) else [] for k, q in N.items()}; c_ = lambda k: (N[k][2], N[k][3])
            def lado(a, b):      # lo que queda del lado de 'a' al cortar entre a y b; None si no se separan
                V, C = {a}, [a]
                while C:
                    for w in ve[k := C.pop()]:
                        if (k, w) == (a, b): continue
                        if w == b: return None
                        if w not in V: V.add(w); C.append(w)
                return V
            mide = lambda V: max(max(N[k][9] for k in V) - min(N[k][7] for k in V), max(N[k][10] for k in V) - min(N[k][8] for k in V)); op = []
            for a in N:
                for b in ve[a]:
                    if N[a][1] not in ("pipe", "pipe-to-ground") or N[a][1] != N[b][1]: continue
                    (ax, ay), (bx, by) = c_(a), c_(b)
                    if ax != bx and ay != by: continue
                    j = abs(ax - bx) + abs(ay - by); dx, dy = (bx > ax) - (bx < ax), (by > ay) - (by < ay); D = next(k for k, p in PASO.items() if p == (dx, dy))
                    if N[a][1] == "pipe": sirve = j == 1 and sorted(c_(k) for k in ve[a]) == sorted([(ax - dx, ay - dy), (bx, by)]) and sorted(c_(k) for k in ve[b]) == sorted([(ax, ay), (bx + dx, by + dy)])
                    else: sirve = j >= 5
                    if not sirve or not (A := lado(a, b)): continue
                    B = set(N) - A
                    if any(N[k][5] for k in A) and any(N[k][6] for k in B) and max(mide(A), mide(B)) <= tope: op.append((any(N[k][6] for k in A), max(mide(A), mide(B)), a, b, D, j))
            puesta = False; ult = "no straight stretch of it leaves the wells on one side and what uses them on the other"
            for _, _, a, b, D, j in sorted(op)[:12]:
                (ax, ay), (dx, dy) = c_(a), PASO[D]; en = lambda i: (ax + dx * i + .5, ay + dy * i + .5); bomba = lambda i: {"name": "pump", "x": (en(i)[0] + en(i + 1)[0]) / 2, "y": (en(i)[1] + en(i + 1)[1]) / 2, "dir": D}
                due = lambda k: next((m for m, f in self.F.items() if any(p[0] == N[k][1] and (math.floor(p[1]), math.floor(p[2])) == c_(k) for p in f.get("piezas", ()))), None); k_ = due(a) or due(b) or n
                if N[a][1] == "pipe": viejas = [["pipe", *en(0)], ["pipe", *en(1)]]; planes = [[bomba(0)]]
                else: viejas = []; planes = [[{"name": "pipe-to-ground", "x": en(i)[0], "y": en(i)[1], "dir": D}, bomba(i + 1), {"name": "pipe-to-ground", "x": en(i + 3)[0], "y": en(i + 3)[1], "dir": (D + 8) % 16}] for i in range(1, j - 3)]
                for E_ in planes:
                    try:
                        if viejas: self.paga(Counter({"pump": 1})); self.mod("desmonta", piezas=viejas)
                        g = Counter(self.construye(E_, de=k_))
                    except NoSePuede as err:
                        if viejas: self.mod("piezas", ents=[{"name": "pipe", "x": p[1], "y": p[2], "dir": 0} for p in viejas])
                        ult = str(err)
                        if "not enough" in ult or "researched" in ult: break
                        continue
                    if viejas:
                        for f in self.F.values(): f["piezas"] = [p for p in f.get("piezas", ()) if list(p[:3]) not in viejas]
                    self.guarda(); self.instante(); luz = self._luz_bombas(k_, 1, g); gasto.update(g); puesta = True
                    bien.append(f"the {flu} pipe network of {n}, longer than {tope} tiles (1 pump at {E_[len(E_) // 2]['x']:.0f},{E_[len(E_) // 2]['y']:.0f}, so it flows again)." + luz); break
                else: continue
                break
            if not puesta: mal.append(f"the {flu} pipe network of {n} is longer than {tope} tiles and needs a pump: {ult}"); break
        return bien, mal, gasto
    def _red_arriba(self, item, a, dest):
        """Los tubos de la red que ya llega a 'dest', también los que quedan antes de sus bombas: lo que entre por cualquiera acaba en 'a'. Devuelve a cuáles se puede unir otro y todos."""
        r = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local sube={} for _,b in pairs(s.find_entities_filtered{force=f,type="pump"}) do local de,al for _,c in pairs(b.get_fluid_box_pipe_connections(1) or {}) do if c.target and c.target_fluidbox_index then local ok,g=pcall(function() return c.target.get_fluid_segment_id(c.target_fluidbox_index) end) if ok and g then if c.flow_direction=="input" then de=g elseif c.flow_direction=="output" then al=g end end end end if de and al then sube[al]=sube[al] or {} table.insert(sube[al],de) end end
         local vis,cola={},{} for _,q in pairs(helpers.json_to_table(%s)) do for _,e in pairs(s.find_entities_filtered{force=f,type="pipe",position={q[1]+.5,q[2]+.5},radius=.4}) do local g=e.get_fluid_segment_id(1) if g and not vis[g] then vis[g]=true cola[#cola+1]=g end end end local i=1 while cola[i] do for _,g in pairs(sube[cola[i]] or {}) do if not vis[g] then vis[g]=true cola[#cola+1]=g end end i=i+1 end
         local o={} for _,e in pairs(s.find_entities_filtered{force=f,type="pipe"}) do local g=e.get_fluid_segment_id(1) local x=e.get_fluid(1) if g and vis[g] and (not x or x.name=="%s") then o[#o+1]={math.floor(e.position.x),math.floor(e.position.y)} end end rcon.print(helpers.table_to_json(o))''' % (texto_lua([list(c) for c in dest]), item))
        cajas = [f["caja"] for k, f in self.F.items() if f.get("salidas") or k == a]
        toda = {(x, y) for x, y in (r if isinstance(r, list) else ())}
        return {(x, y) for x, y in toda if (x, y) in dest or not any(b[0] <= x <= b[2] and b[1] <= y <= b[3] for b in cajas)}, toda
    def _refuerza_fluido(self, item, a, flu, L):
        """Une la tubería de otra construcción nuestra del mismo fluido (pozos o fábrica) a la red que ya entra en 'a'."""
        dest = {tuple(x["c"]) for x in flu}; tope = int(self.L("rcon.print(prototypes.utility_constants.default_pipeline_extent)") or 320); ult = "no free path for a pipe"
        arriba, toda = self._red_arriba(item, a, dest)
        for k, cerca in [(k, v) for k in L for v in ((True, False) if arriba else (False,))]:      # primero, el tubo más cercano de la red; si no, hasta la entrada
            f = self.F[k]; s_it = (f.get("salidas") or {}).get(item) or (f["sale"] if f["clase"] == "train" else None)
            ori = {tuple(s_it["c"])} if s_it else {(math.floor(p[1]), math.floor(p[2])) for p in f["piezas"] if p[0] == "pipe"} or {tuple(f["sale"]["c"])}
            bajos = set() if s_it else {(math.floor(p[1]), math.floor(p[2])) for p in f["piezas"] if p[0] == "pipe-to-ground"}
            meta = arriba - ori if cerca else dest
            if not meta: continue
            if cerca: q0 = min(meta, key=lambda q: min(abs(q[0] - o[0]) + abs(q[1] - o[1]) for o in ori)); M = self.mapa(self._caja(*ori, q0, m=35)); meta = {q for q in meta if M.dentro(q)}
            else: M = self.mapa(self._caja(*ori, *dest, m=35))
            M.lleno |= M.puertos - set(M.tubos)
            for q in ori | meta: M.tubos[q] = item
            for q in bajos:
                if M.tubos.get(q) == "?": M.tubos[q] = item
            lleno0, tubos0 = set(M.lleno), dict(M.tubos)
            try: M.tubo(item, ori, meta, item)
            except NoSeUne: continue
            src = M.trazo[0][0] if M.trazo else next(iter(ori)); dst = M.trazo[-1][1] if M.trazo else next(iter(meta))
            try: ents, nb = self._corta_tubo(M, M.trazo, item, lleno0, tubos0, self._caja_red(src), self._caja_red(dst), tope)
            except NoSePuede as e:
                if "not researched" in str(e): raise
                ult = str(e); continue
            bom = [(e["x"], e["y"]) for e in ents if e["name"] == "pump"]; en_b = [min(range(len(M.trazo)), key=lambda s: abs(M.trazo[s][0][0] + .5 - x) + abs(M.trazo[s][0][1] + .5 - y)) for x, y in bom]
            # lo de antes de la última bomba no puede tocar la red vieja, ni lo de después de la primera los pozos: la bomba quedaría puenteada
            if nb and any((u[0] + ax, u[1] + ay) in (toda if s <= max(en_b) else set()) - ori or s > min(en_b) and (u[0] + ax, u[1] + ay) in ori for s, (u, _, _) in enumerate(M.trazo) if s for ax, ay in PASO.values()): ult = "the only free way touches the old pipe half way, which would leave its pumps useless"; continue
            g = Counter(self.construye(ents, de=k)); f["destino"] = a; self.guarda()
            luz = self._luz_bombas(k, nb, g); pb = f" ({nb} pump{'s' * (nb != 1)})" if nb else ""
            return f"CONNECTED: {item} from {k} now joins the pipe network of {a}, with {len(ents)} pieces{pb}.{luz}" + self.espera(k), dict(g)
        raise NoSePuede(f"{item} is already connected to {a}, and {L[0]} could not join that pipe network: {ult}")
    def _fluido(self, item, a, flu, de=None):
        # Factorio corta el fluido de una red entera si mide más de 'tope' casillas: las largas se cortan con bombas
        mias, bajos_m = self._tubos_propios(item, a); f = self.F[a]; fuego = es_lanzallamas(f)
        propias = {(math.floor(p[1]), math.floor(p[2])) for p in f["piezas"] if p[0] in ("pipe", "pipe-to-ground")} if fuego else set()
        d = self.J('''local mias={} for _,p in pairs(helpers.json_to_table(%s)) do mias[p[1]..","..p[2]]=true end local o,r={},{} for _,e in pairs(game.surfaces.nauvis.find_entities_filtered{force="player",type="pipe"}) do local fx,fy=math.floor(e.position.x),math.floor(e.position.y) local x=e.get_fluid(1) if (x and x.name=="%s" and x.amount>20) or (mias[fx..","..fy] and (not x or x.name=="%s")) then local k=tostring(e.get_fluid_segment_id(1) or ("p"..e.unit_number)) if not r[k] then local ok,b=pcall(function() return e.get_fluid_segment_extent_bounding_box(1) end) r[k]=ok and b and {b.left_top.x,b.left_top.y,b.right_bottom.x,b.right_bottom.y} or {e.position.x,e.position.y,e.position.x,e.position.y} end o[#o+1]={fx,fy,k} end end rcon.print(helpers.table_to_json{t=o,redes=r,tope=prototypes.utility_constants.default_pipeline_extent})''' % (texto_lua([list(c) for c in mias]), item, item))
        cajas_sal = [f["caja"] for k, f in self.F.items() if k != a and f.get("salidas")]
        x0, y0, x1, y1 = self.F[a]["caja"]; tope = d.get("tope") or 320; red = {(c[0], c[1]): c[2] for c in d["t"] or [] if (c[0], c[1]) in mias or not (x0 <= c[0] <= x1 and y0 <= c[1] <= y1) and not any(b[0] <= c[0] <= b[2] and b[1] <= c[1] <= b[3] for b in cajas_sal)}; T = list(red); g = Counter(); ps = []; fuentes = []; nb_tot = 0
        if de:
            redes = {red[q] for q, k in mias.items() if k == de and q in red}; T = [q for q in T if red[q] in redes]
            if not T: raise NoSePuede(f"no pipe from {de} carries {item} to connect to")
        if not T:
            if item != "water": raise NoSePuede(f"no pipe carries {item} yet; place pumpjacks on {item} wells with mine first" if item in self.C.d["crudos"] else f"no pipe of the base carries {item}")
            for x in flu: ents = self._agua(tuple(x["c"])); g.update(self.construye(ents, de=a)); ps.append(len(ents))
        for x in flu if T else ():
            if x.get("puesto") and not fuego: continue      # de un intento que se quedó a medias
            c = tuple(x["c"]); bbox_dest = self._caja_red(c)
            cerca = [q for q in T if self._ext_caja(self._une_cajas(self._norm_caja(d["redes"][red[q]]), bbox_dest)) <= tope]
            if not cerca and not self._hay_bomba(): raise NoSePuede(f"the pipe network of {item} would become longer than {tope} tiles and needs pumps, but pump is not researched yet" + (self._bloqueado("pump") if hasattr(self, "r") else ""))
            for objetivos in ([cerca, T] if cerca and len(cerca) < len(T) else [T]):
                objetivos.sort(key=lambda q: abs(q[0] - c[0]) + abs(q[1] - c[1])); ult = objetivos[0]
                M = self.mapa(self._caja(c, ult, m=35)); M.lleno |= M.puertos - set(M.tubos)
                if fuego and c not in M.tubos: raise NoSePuede(f"the fuel inlet of {a} is missing; repair puts it back")
                if fuego and M.tubos[c] not in ("?", item): raise NoSePuede(f"the fuel inlet of {a} holds {M.tubos[c]}; connecting {item} would mix fluids")
                M.tubos[c] = item
                for q in objetivos: M.tubos[q] = item
                for q in bajos_m | propias:
                    if M.tubos.get(q) == "?": M.tubos[q] = item
                lleno0, tubos0 = set(M.lleno), dict(M.tubos)
                try: M.tubo(item, {c}, {q for q in objetivos if M.dentro(q)}, item); break
                except NoSeUne: continue
            else: raise NoSePuede(f"no free path for a pipe of {item}")
            trazo = [(z, u, (b[1], b[0], (b[2] + 8) % 16) if b else None) for u, z, b in reversed(M.trazo)]
            src = trazo[0][0] if trazo else ult; P = [(math.floor(e["x"]), math.floor(e["y"])) for e in M.ents]
            toca = {q for q in objetivos if any(abs(q[0] - a_) + abs(q[1] - b_) <= 1 for a_, b_ in P)} | {src}
            bbox_ori = None
            for q in toca: bbox_ori = self._une_cajas(bbox_ori, self._norm_caja(d["redes"][red[q]]))
            ents, nb = self._corta_tubo(M, trazo, item, lleno0, tubos0, bbox_ori, bbox_dest, tope)
            g.update(self.construye(ents, de=a)); ps.append(len(ents)); nb_tot += nb; x["puesto"] = True
            if nb and len(flu) > 1: rk = f"nuevo{len(ps)}"; red[c] = rk; d["redes"][rk] = list(self._caja_red(c)); T.append(c)
            segs = {red[q] for q in ({src} if nb else toca)}
            for k in sorted({mias[q] for q in mias if q in red and red[q] in segs}):
                if k not in fuentes: fuentes.append(k)
                if not self.F[k].get("destino"): self.F[k]["destino"] = a
                elif self.F[k]["destino"] != a and a not in self.F[k].setdefault("ramas", []): self.F[k]["ramas"].append(a)
        self.F[a]["conectado"].append(item); self.guarda()
        luz = self._luz_bombas(a, nb_tot, g); pb = f" ({nb_tot} pump{'s' * (nb_tot != 1)})" if nb_tot else ""
        return f"CONNECTED: {item} pipe laid from {', '.join(fuentes) if fuentes else 'the base network'} to {a}, {sum(ps)} pieces{pb}.{luz}" + self.espera(a), dict(g)

    def _cintas_labs(self, item):
        # Carriles vacíos de las cintas de las que cogen los brazos de los laboratorios, siguiendo la cinta hacia atrás. Un laboratorio pasa los frascos al de al lado: cuentan todos los de la cadena.
        bocas = {f"{x},{y}": n for n, f in self.F.items() for x, y in f.get("bocas_labs", ())}
        propias = {(x, y): n for n, f in self.F.items() if f.get("bocas_labs") for x, y, _ in f["lineas"]["research"]}
        t = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local o={} local acepta=false local B=helpers.json_to_table(%s)
         for _,l in pairs(s.find_entities_filtered{force=f,type="lab"}) do for _,i in pairs(l.prototype.lab_inputs) do if i=="%s" then acepta=true end end end
         for _,i in pairs(s.find_entities_filtered{force=f,type="inserter"}) do local l=i.drop_target local b=i.pickup_target if l and l.type=="lab" and b and b.type=="transport-belt" then local x=b local k=0
           local bloque,boca local cam={} while x and k<120 do cam[#cam+1]=x k=k+1 local a,y=math.floor(x.position.x),math.floor(x.position.y) local q=x.belt_neighbours.inputs
             if B[a..","..y] then bloque,boca=B[a..","..y],{a,y} break end x=(#q==1 and q[1].type=="transport-belt") and q[1] or nil end
           local cab=cam[#cam].unit_number o[cab]=o[cab] or {labs={},cinta={},bloque=bloque,boca=boca} o[cab].labs[l.unit_number]=true if #cam>#o[cab].cinta then o[cab].cinta=cam end end end
         local pasa,tot,sin={},0,{} for _,i in pairs(s.find_entities_filtered{force=f,type="inserter"}) do local a,b=i.pickup_target,i.drop_target if a and b and a.type=="lab" and b.type=="lab" then local t=pasa[a.unit_number] or {} pasa[a.unit_number]=t t[#t+1]=b.unit_number end end
         for _,l in pairs(s.find_entities_filtered{force=f,type="lab"}) do tot=tot+1 if l.get_inventory(defines.inventory.lab_input).get_item_count("%s")==0 then sin[l.unit_number]=true end end local ns=0 for _ in pairs(sin) do ns=ns+1 end
         local z={} for _,g in pairs(o) do local nl,gs=0,0 local cola={} for u in pairs(g.labs) do cola[#cola+1]=u end
          local j,faltan=1,{} while cola[j] do for _,u in pairs(pasa[cola[j]] or {}) do if not g.labs[u] then g.labs[u]=true cola[#cola+1]=u end end j=j+1 end for u in pairs(g.labs) do nl=nl+1 if sin[u] then gs=gs+1 faltan[#faltan+1]=u end end local v={true,true} local ti=false for _,b in pairs(g.cinta) do if b.get_item_count("%s")>0 then ti=true end for l=1,2 do local q=b.get_transport_line(l) if #q>q.get_item_count("%s") then v[l]=false end end end
          local c={} for _,b in pairs(g.cinta) do c[#c+1]={math.floor(b.position.x),math.floor(b.position.y),b.direction,b.belt_shape} end z[#z+1]={labs=nl,sin=gs,faltan=faltan,vacio=v,cinta=c,tiene=ti,bloque=g.bloque,boca=g.boca} end rcon.print(helpers.table_to_json{acepta=acepta,g=z,tot=tot,sin=ns})''' % (texto_lua(bocas), item, item, item, item))
        for g in t["g"] or []:
            if not g.get("bloque") and (n := propias.get(tuple(g["cinta"][0][:2]))): g["bloque"] = n
        return t
    def _labs(self, item, n, bloque=None):
        """Lleva una ciencia a los laboratorios. bloque: solo a ese grupo nuestro, y entonces puede salir de una cinta de la base."""
        if item in self.C.d["fluidos"]: raise NoSePuede(f"the labs do not take {item}: it is a fluid")
        t = self._cintas_labs(item)
        if not t["acepta"]: raise NoSePuede(f"the labs do not take {item}")
        if not n and not bloque: raise NoSePuede(f"no factory of yours delivers {item}; build one first")
        f = self.F[n or bloque]
        otra = bool(n and ("labs" in f["conectado"] or f.get("destino") and not (f.get("destino") == "stock" and f.get("stock"))))      # la salida ya tiene dueño: otra línea, sacada de la cinta que ya lleva esa ciencia, a los laboratorios que aún no la tienen
        ya = bool(bloque and item in self.F[bloque]["conectado"])
        if ya and not n: raise NoSePuede(f"{item} is already connected to {bloque}" + self._llegan(item, bloque))
        s0 = (f.get("salidas") or {}).get(item) or f["sale"]; nada = f"every belt that feeds the labs lacking {item} has both lanes busy with other sciences. Use labs with how many more you want: they will be placed next to labs that have it or as a separate block with its own belts" if otra else "every belt that feeds the labs has both lanes busy with other sciences. Use labs with how many more you want: as this science has no room, they will be a separate block with its own belts, and it will be connected to them with the others"
        if not t["g"]: nada = "no belt feeds the labs; put the packs in by hand with feed, or build labs with the labs action"
        if bloque:
            x0, y0, x1, y1 = self.F[bloque]["caja"]; t["g"] = [g for g in t["g"] or [] if x0 <= g["cinta"][0][0] <= x1 and y0 <= g["cinta"][0][1] <= y1]
            t["g"] = [g for g in t["g"] if g.get("bloque") == bloque or not g.get("bloque") and not self.F[bloque].get("bocas_labs")]
            if not t["g"]: nada = f"{bloque} has no belt of its own: its labs take the packs from their neighbours"
        todos = t["g"] or []
        for g in todos: g["lleva"] = bool(g.get("tiene") or g.get("bloque") and item in self.F[g["bloque"]]["conectado"] and any(r["item"] == item and [list(c) for c in r["c"]][:1] == [list(g["cinta"][0][:2])] for f_ in self.F.values() for r in f_.get("carriles", [])))      # su cinta es la de esa ciencia, aunque ahora esté seca
        def refuerza(k, G, suelta=False):
            """k entra en la línea que ya lleva esa ciencia a los laboratorios de G que peor están y a los que aún no llega."""
            G = sorted((g for g in G if g["lleva"]), key=lambda g: -g["sin"]); G = [g for g in G if k not in self._duenos(g["cinta"][-1][:2], item)]
            if not G: raise NoSePuede(f"{k} already feeds them")
            T = None if suelta else [q for q in self.tomas(item, self.F[k]["sale"]["c"]) if k in self._duenos(q, item)][:12]
            if T == []: raise NoSePuede(f"the belt of {k} has no straight stretch with {item} and room for a splitter")
            return self._ramal_labs(item, k, G[0], T)
        if ya:
            try: return refuerza(n, todos, not otra)
            except NoSePuede as e: raise NoSePuede(f"{item} is already connected to {bloque}" + self._llegan(item, bloque) + f". {n} cannot join that line: {e}")
        servidos = {g["bloque"] for g in todos if g.get("bloque") and (g.get("tiene") or item in self.F[g["bloque"]]["conectado"])}
        t["g"] = [g for g in todos if g.get("bloque") not in servidos]
        if servidos and not t["g"] and not otra: nada = f"every lab block already has a line for {item}" + self._llegan(item, min(servidos))
        if otra:
            con = {tuple(c) for q in self.F.values() for r in q.get("carriles", []) if r["item"] == item for c in r["c"]}; t["g"] = [g for g in t["g"] if not g.get("tiene") and not con & {tuple(c[:2]) for c in g["cinta"]}]
            if not t["g"]:      # todas las cintas la llevan ya. Si a unos les falta y otra fábrica solo sirve a laboratorios que van sobrados, se saca de ella un ramal
                hacen = {k: [g for g in todos if k in self._duenos(g["cinta"][-1][:2], item)] for k, q in self.F.items() if q["item"] == item and "labs" in q["conectado"]}; pobres = [g for g in todos if g.get("sin")]; llegan = sorted({k for k, G in hacen.items() if any(g in pobres for g in G)})
                nada = f"every belt that feeds labs already has {item} or no room for it. To use more of it, build more labs" if not t.get("sin") else f"every belt that feeds labs already carries {item}, but {t['sin']} of {t['tot']} labs hold none at this moment. " + (f"Theirs comes only from {' and '.join(llegan)} (up to {sum(self.F[k]['por_min'] for k in llegan):.0f}/min, part of it may still be filling other belts), and they use it up as it arrives. " if llegan else f"Nothing that {' and '.join(hacen)} make{'s' if len(hacen) == 1 else ''} reaches their belts: its line may be cut, so look at it in the status. " if hacen else "") + f"More labs would not help. Wait some minutes if it was connected not long ago; if they still hold none, build another factory of {item} and connect it to labs: it goes first where more labs lack it"
                for k in [k for k, G in hacen.items() if pobres and G and not any(g in pobres for g in G)]:
                    if (T := [q for q in self.tomas(item, self.F[k]["sale"]["c"]) if k in self._duenos(q, item)][:12]):
                        try: return self._ramal_labs(item, k, max(pobres, key=lambda g: g["sin"]), T)
                        except NoSePuede as e: nada += f". A branch from {k}, whose labs have enough, was tried too: {e}"
        aviso = ""
        if n and not otra and not bloque:      # una fábrica nueva va primero a los que peor están, aunque su cinta ya lleve esa ciencia
            G = [g for g in todos if g["lleva"] and 2 * g.get("sin", 0) > g["labs"]]
            if G and max(g["sin"] for g in G) > max((g.get("sin", 0) for g in t["g"] if self._carriles(g, item)), default=0):
                try: return refuerza(n, G, True)
                except NoSePuede as e:
                    if "there are not enough materials" in str(e): raise
                    aviso = f" {max(g['sin'] for g in G)} labs of another line lack {item} more, but {n} could not join it: {e}."
        cerca = s0["c"] if n and not otra else None
        previstas = {tuple(r[0]) for q in self.F.values() for r in q.get("reserva", [])}
        for g in sorted(t["g"], key=lambda g: (-g.get("sin", 0), -g["labs"], math.dist(cerca, g["boca"]) if cerca and g.get("boca") else 0)):
            ancho = g.get("bloque"); dest = bloque or ancho
            if ancho and not g.get("boca"): nada = f"a belt of {ancho} is cut before its entrance: use repair"; continue
            if not (carriles := self._carriles(g, item)): continue
            M = self.mapa(self._caja(*[c[:2] for c in g["cinta"]], m=4)); rectas = {(c[0], c[1]): c[2] for c in g["cinta"]}
            for l in carriles:
                lado = lambda q: (q[0] + (PASO[q[2]][1] if l == 0 else -PASO[q[2]][1]), q[1] + (-PASO[q[2]][0] if l == 0 else PASO[q[2]][0]))
                bocas = g["cinta"][-1:] if ancho else sorted(reversed(g["cinta"][8:]), key=lambda q: lado(q) not in previstas)
                for x, y, d, forma in bocas:
                    dx, dy = PASO[d]; lx, ly = (dy, -dx) if l == 0 else (-dy, dx); c = (x + lx, y + ly)
                    if forma != "straight" or c in M.fijo or (c not in previstas if ancho else rectas.get((x - dx, y - dy)) != d): continue
                    dm = next(k for k, v in PASO.items() if v == (-lx, -ly))
                    self.usa = c; ramal = None
                    try:
                        try: ents, _ = self.lleva(item, [(c, dm)], (tuple(s0["c"]), s0.get("d", E)) if cerca else None, s0["tipo"] if cerca else "transport-belt", quita=self._c_stock(n) if cerca else (), a_labs=bool(ancho))
                        except NoSePuede as e:
                            if not ancho or not n or not (T := self.tomas(item, c, fuente=n)): raise
                            try: ents, ramal = self.lleva(item, [(c, dm)], tomas=T, a_labs=True)
                            except NoSePuede as e2: raise NoSePuede(f"{e}. An upstream branch from {n} also failed: {e2}") from e2
                    except NoSePuede as e: nada = str(e); break
                    finally: self.usa = None
                    stock = n if cerca and not ramal and f.get("stock") else None; gasto = self.construye(ents, de=n or dest, stock_de=stock)
                    if ramal:
                        f["piezas"] = [p for p in f["piezas"] if p[0] not in SALTO or (math.floor(p[1]), math.floor(p[2])) != tuple(ramal)]
                        f["piezas"] += [[e["name"], e["x"], e["y"]] for e in ents if e.get("cambia")]
                    if n and "labs" not in f["conectado"]: f["conectado"].append("labs")
                    if dest:
                        self.F[dest]["conectado"].append(item)
                        if n and dest not in f.setdefault("bloques", []): f["bloques"].append(dest)
                    f.setdefault("carriles", []).append({"item": item, "l": l, "c": [c[:2] for c in g["cinta"]], **({"bloque": ancho} if ancho else {})})
                    self.guarda(); n = n or bloque; guarda, gasto = self._repone_stock(item, stock, gasto)
                    return f"CONNECTED: {item} from {'a belt of the base' if n == bloque else n} joins a free lane of the belt that feeds {g['labs']} labs, {len(ents)} pieces of belt." + aviso + guarda + self.espera(n), gasto
        if otra and t["g"] and not t.get("sin"): nada = f"no lab lacks {item} at this moment, and the belts that do not carry it have both lanes busy with other sciences"
        if otra and t["g"] and (G := [g for g in todos if g["lleva"] and 2 * g.get("sin", 0) > g["labs"]]):      # a los demás no les cabe otra ciencia, pero hay cintas que ya la llevan y se quedan cortas
            for k in [n, *(q for q, h in self.F.items() if q != n and h["item"] == item and h["sale"] and "labs" in h["conectado"])]:
                R = [g for g in todos if k in self._duenos(g["cinta"][-1][:2], item)]
                if any(2 * g.get("sin", 0) > g["labs"] for g in R): continue      # la suya tampoco da abasto
                try: return refuerza(k, G)
                except NoSePuede as e: nada += f". A branch from {k}, whose labs have enough, was tried too: {e}"
            K = [k for k, h in self.F.items() if h["item"] == item and h["sale"] and "labs" in h["conectado"]]
            if "A branch from" not in nada: nada = f"{t['sin']} of {t['tot']} labs hold no {item}. The belts of {len({u for g in G for u in l_(g['faltan'])})} of them already carry it, but it is used up as it arrives, so more labs would not help: {' and '.join(K)} make{'s' if len(K) == 1 else ''} up to {sum(self.F[k]['por_min'] for k in K):.0f}/min in all. Another factory of {item}, connected to labs, goes first where more labs lack it. The other belts have both lanes busy with other sciences"
        raise NoSePuede(nada)

    def _ramal_labs(self, item, k, g, T):
        """De la cinta de la fábrica k, que solo sirve a laboratorios que van sobrados, un ramal que entra de lado en la línea que lleva esa ciencia a los del grupo g. Sin T, la fábrica es nueva y va su salida entera."""
        s = self.F[k]["sale"]; desde = T or [s["c"]]
        x, y = g["cinta"][0][:2]; suya = {tuple(c[:2]) for c in g["cinta"]}; carril = next((z["l"] for f in self.F.values() for z in f.get("carriles", []) if z["item"] == item and [x, y] in [list(q) for q in z["c"]]), None)
        r = self.J("""local s=game.surfaces.nauvis local it="%s" local b=s.find_entities_filtered{position={%d+.5,%d+.5},radius=.3,type="transport-belt"}[1] local o,vis,cola,i={},{},{b},1 while cola[i] and i<1500 do local e=cola[i] i=i+1 if e.type=="transport-belt" then local solo,hay=true,0 for l=1,2 do local q=e.get_transport_line(l) local c=q.get_item_count(it) hay=hay+c if c<#q then solo=false end end if solo then o[#o+1]={math.floor(e.position.x),math.floor(e.position.y),e.direction,hay} end end
          local I=e.belt_neighbours.inputs if e.type=="underground-belt" and e.belt_to_ground_type=="output" and e.underground_belt_neighbour then I[#I+1]=e.underground_belt_neighbour end for _,q in pairs(I) do if q.type~="splitter" and q.type~="entity-ghost" and not vis[q.unit_number] then vis[q.unit_number]=true cola[#cola+1]=q end end end rcon.print(helpers.table_to_json(o))""" % (item, x, y))
        otras = {tuple(c) for f in self.F.values() for z in f.get("carriles", []) if z["item"] != item for c in z["c"]}; H = {(a, b): (d, h) for a, b, d, h in (r if isinstance(r, list) else []) if (a, b) not in otras}; R = {c: d for c, (d, _) in H.items()}
        suyas = {q[:2] for q in ((math.floor(p[1]), math.floor(p[2])) for h, f in self.F.items() if f["item"] == item and h != k for p in f["piezas"] if p[0] in SALTO)}; de_labs = {(math.floor(p[1]), math.floor(p[2])) for f in self.F.values() if f["clase"] == "labs" for p in f["piezas"] if p[0] in SALTO} - suya - suyas
        # solo cintas de otra fábrica de lo mismo, no una vacía de otra cosa; las del propio bloque de laboratorios, si en ese tramo se ve pasar esa ciencia
        sig = {c: (c[0] + PASO[d][0], c[1] + PASO[d][1]) for c, d in R.items() if c in de_labs}; cab = {}
        def fin(c):
            v = []
            while c in sig and c not in cab and c not in v: v.append(c); c = sig[c]
            z = cab.get(c, c); cab.update({q: z for q in v}); return z
        lleva = {fin(c) for c in sig if H[c][1]}; ult_ = {sig[c]: c for c in sig if sig[c] not in sig}; lleva |= {z for z, c in ult_.items() if z not in lleva and self._duenos(c, item)}; R = {c: d for c, d in R.items() if c in suyas or c in sig and fin(c) in lleva}
        if not R: raise NoSePuede("the line that feeds those labs has no stretch to join")
        self.usa_sale = None if T else tuple(s["c"])
        try: M = self.mapa(self._caja(*R, m=3)); C = []
        finally: self.usa_sale = None
        for (a, b), d in R.items():
            dx, dy = PASO[d]
            if R.get((a - dx, b - dy)) != d or R.get((a + dx, b + dy)) != d: continue
            for l, (lx, ly) in enumerate(((dy, -dx), (-dy, dx))):
                c = (a + lx, b + ly)
                if (a, b) in suya and l != carril: continue      # en la cinta de los laboratorios, cada ciencia por su lado
                if c not in M.fijo and c not in M.lleno: C.append((min(abs(c[0] - q[0]) + abs(c[1] - q[1]) for q in desde), c, next(h for h, v in PASO.items() if v == (-lx, -ly))))
        usados = []; ult = "the line that feeds those labs has no room beside it"
        for _, c, d in sorted(C):
            if any(abs(c[0] - u[0]) + abs(c[1] - u[1]) < 8 for u in usados): continue
            if len(usados) == 4: break
            usados.append(c)
            try:
                if T: ents, _ = self.lleva(item, [(c, d)], tomas=sorted(T, key=lambda q: abs(c[0] - q[0]) + abs(c[1] - q[1])))
                else: ents, _ = self.lleva(item, [(c, d)], (tuple(s["c"]), s.get("d", E)), s["tipo"], quita=self._c_stock(k))
                stock = k if not T and self.F[k].get("stock") else None; g2 = self.construye(ents, de=k, stock_de=stock)
            except NoSePuede as e:
                if "not enough materials" in str(e): raise NoSePuede(f"it takes {len(ents)} pieces and there are {e}")
                ult = str(e); continue
            self.F[k].setdefault("carriles", []).append({"item": item, "l": carril or 0, "c": [q[:2] for q in g["cinta"]]}); self.guarda()
            if g.get("bloque"):
                self.F[k]["carriles"][-1]["bloque"] = g["bloque"]
                if g["bloque"] not in self.F[k].setdefault("bloques", []): self.F[k]["bloques"].append(g["bloque"])
            if not T:
                if "labs" not in self.F[k]["conectado"]: self.F[k]["conectado"].append("labs")
                self.guarda(); aviso, g2 = self._repone_stock(item, stock, g2)
                return f"CONNECTED: {item} from {k} joins, with {len(ents)} pieces, the line that already takes it to {g['labs']} labs{' of ' + g['bloque'] if g.get('bloque') else ''}, {g['sin']} of which had none: they get both supplies." + aviso + self.espera(k), g2
            self.guarda()
            return f"CONNECTED: {k} only fed labs that already had enough {item}; a branch of its belt, {len(ents)} pieces, now joins the line of {item} that goes to {g['labs']} labs, {g['sin']} of which had none. It takes some minutes to arrive.", g2
        raise NoSePuede(ult)
    def _carriles(self, g, item):
        """Lados (0, 1) de esa cinta por los que puede ir la ciencia. Un lado reservado para otra no vale aunque ahora esté vacío: puede que aún no le haya llegado nada."""
        C = {tuple(c[:2]) for c in g["cinta"]}; res = {l: {r["item"] for f in self.F.values() for r in f.get("carriles", []) if r["l"] == l and C & set(map(tuple, r["c"]))} for l in (0, 1)}
        return sorted((l for l, v in enumerate(g["vacio"]) if v and res[l] <= {item}), key=lambda l: item not in res[l])
    def _tapon(self, item, bloque):
        """Lo que hay en el lado de cinta de esa ciencia sin ser ella, o ""."""
        C = [(c, r["l"]) for f in self.F.values() for r in f.get("carriles", []) if r["item"] == item for c in r["c"]]; x0, y0, x1, y1 = self.F[bloque]["caja"]; C = [(c, l) for c, l in C if x0 <= c[0] <= x1 and y0 <= c[1] <= y1]
        if not C: return ""
        r = self.J("local o={} for _,c in pairs{%s} do local b=game.surfaces.nauvis.find_entities_filtered{position={c[1]+.5,c[2]+.5},radius=.3,type='transport-belt'}[1] if b then for _,i in pairs(b.get_transport_line(c[3]).get_contents()) do if i.name~='%s' then o[i.name]=(o[i.name] or 0)+i.count end end end end rcon.print(helpers.table_to_json(o))" % (",".join("{%d,%d,%d}" % (*c, l + 1) for c, l in C), item))
        return ", ".join(f"{n} {k}" for k, n in r.items()) if isinstance(r, dict) else ""
    def _llegan(self, item, bloque):
        """Si ya está conectada, lo que de verdad quiere saber es por qué no llega."""
        x0, y0, x1, y1 = self.F[bloque]["caja"]; suyos = [p[1:3] for p in self.F[bloque].get("piezas", ()) if p[0] == "lab"]      # en su caja puede haber laboratorios de un vecino
        d = self.J('''local s=game.surfaces.nauvis local a={{%d,%d},{%d,%d}} local n,t,c=0,0,0 local mios,hay={},false for _,p in pairs{%s} do mios[p[1]..","..p[2]]=true hay=true end for _,l in pairs(s.find_entities_filtered{name="lab",area=a}) do if not hay or mios[l.position.x..","..l.position.y] then t=t+1 local si=l.get_inventory(defines.inventory.lab_input).get_item_count("%s")>0 local r=game.forces.player.current_research if not si and r and (l.status==defines.entity_status.working or l.status==defines.entity_status.low_power) then for _,i in pairs(r.research_unit_ingredients) do if i.name=="%s" then si=true end end end if si then n=n+1 end end end
         for _,b in pairs(s.find_entities_filtered{type={"transport-belt","underground-belt"},area=a}) do for l=1,2 do c=c+b.get_transport_line(l).get_item_count("%s") end end rcon.print(helpers.table_to_json{n=n,t=t,c=c})''' % (x0, y0, x1 + 1, y1 + 1, ",".join(f"{{{x},{y}}}" for x, y in suyos), item, item, item))      # el que trabaja lleva dentro el último frasco que cogió
        if d["n"] == d["t"]: return f", and all its {d['t']} labs have it. If they are not working, they lack another science"
        if tapa := self._tapon(item, bloque): return f": but its line to {bloque} is BLOCKED by {tapa}, so waiting does not help. Dismantle {bloque} and build the labs again, or feed them by hand"
        return f": {d['n']} of its {d['t']} labs have it now, and there are {d['c']} on its belts. " + ("They are arriving; wait" if d["c"] > 4 * d["t"] else f"Few or none arrive: either the belt is still filling (wait a few minutes) or what feeds it does not give enough. Compare made and used of {item} in the status; if it falls short, build a factory of it and connect that to labs")

    def espera(self, n):
        """Lo que aún le falta a una fábrica para poder funcionar."""
        f = self.F[n]
        if f["clase"] == "wall": return ""
        if f.get("silo"): return " " + self.texto_silo(self.estado_silo(n)) + "."
        if f["clase"] == "defence":
            if es_campo(f): return " " + self.texto_minas(n) + "."
            if f["item"] == LANZALLAMAS: return " " + self.estado_combustible(f, self.torretas(n))[0] + "."
            if f["item"] != "laser-turret": return f" {n} needs ammunition."
            return f" {n} needs electricity." if "power" not in f["conectado"] or self.sin_poste(n) else f" {n} is on the electric network."
        fal = [i for i in self.entradas(f) if i not in f["conectado"]] + ([] if "power" in f["conectado"] else ["power"])
        if not fal and f["clase"] == "labs": return f" {n} is ready: its labs work while there is research in the queue and they hold every science it uses."
        if not fal and f.get("solar"): return f" {n} is on the electric network and needs no fuel."
        if not fal and f["clase"] == "mine" and not f.get("destino"):
            if f["sale"] and f["sale"]["tipo"] == "pipe": return f" {n} has power and pumps; its pipe goes nowhere yet: use connect to take its {f['item']} where it is needed."
            return f" {n} has power and digs; its belt goes nowhere yet: use connect to take its {f['item']} where it is needed."
        if not fal and f["clase"] in ("factory", "train") and f["sale"] and not f.get("destino") and "labs" not in f["conectado"]: return f" {n} has all its inputs and power, but its output goes nowhere yet: use connect to take its {f['item']} where it is needed."
        return f" {n} still needs: {', '.join(fal)}." if fal else f" {n} has everything it needs; wait and check that it produces."
    @staticmethod
    def entradas(f): return [] if f["clase"] in ("defence", "wall") else sorted({b["items"][0] for b in f.get("bocas", ()) if len(b["items"]) == 1 and b["items"] != ["?"]} | {v for e in f["entra"] for v in e["lados"].values()} | {x["fluido"] for x in f["fluidos"]})

    @staticmethod
    def combustibles(f): return " or ".join(x["fluido"] for x in f["fluidos"])

    def estado_combustible(self, f, q):
        if not (flu := next((x["fluido"] for x in f["fluidos"] if x["fluido"] in f["conectado"]), None)): return f"not connected: takes {self.combustibles(f)} through one pipe", True
        if q["vacias"]: return f"connected to {flu}, but {q['vacias']} of its turrets hold no fluid", True
        return f"connected to {flu}", False

    # --- electricidad
    def postes(self, caja, interfaces=False):
        """[x, y, red, cable, zona, ¿esa red tiene generadores?]"""
        P = self.J('''local s=game.surfaces.nauvis local g={} local tipos={"generator","solar-panel","burner-generator","reactor","fusion-generator"} if %s then tipos[#tipos+1]="electric-energy-interface" end
         for _,e in pairs(s.find_entities_filtered{force="player",type=tipos}) do local r=e.electric_network_id if r and (e.type~="electric-energy-interface" or e.power_production>0) then g[r]=(g[r] or 0)+1 end end
         local o={} for _,e in pairs(s.find_entities_filtered{force="player",type="electric-pole",area={{%d,%d},{%d,%d}}}) do o[#o+1]={e.position.x,e.position.y,e.electric_network_id,e.prototype.get_max_wire_distance(),e.prototype.get_supply_area_distance(),g[e.electric_network_id] or 0} end rcon.print(helpers.table_to_json(o))''' % (str(interfaces).lower(), *caja))
        return P if isinstance(P, list) else []
    def sin_poste(self, n=None):
        """Máquinas a las que no llega la zona de ningún poste: [x, y, medio ancho, medio alto, construcción]. Sin n, de todas las que ya tienen luz."""
        r = self.J('local s=game.surfaces.nauvis local o={} for _,q in pairs(helpers.json_to_table(%s)) do local e=s.find_entity(q[1],{q[2],q[3]}) if e and e.prototype.electric_energy_source_prototype and not e.electric_network_id then local b=e.bounding_box o[#o+1]={e.position.x,e.position.y,(b.right_bottom.x-b.left_top.x)/2,(b.right_bottom.y-b.left_top.y)/2,q[4]} end end rcon.print(helpers.table_to_json(o))' % texto_lua([[*p[:3], k] for k, f in self.F.items() if (k == n if n else "power" in f["conectado"]) for p in f["piezas"] if not any(z in p[0] for z in ("belt", "splitter", "pipe", "rail", "pole", "chest", "wall", "gate"))]))
        return r if isinstance(r, list) else []
    def poste(self):
        """El mejor poste que se puede poner: (nombre, cable, zona)."""
        T = self.mod("materiales"); T = T if isinstance(T, dict) else {}
        return next((p for p in POSTES if T.get(p[0], 0) > 20 or self.C.d["recetas"].get(p[0], {}).get("ok")), POSTES[-1])

    def _cablea(self, cables):
        """Une postes de dos en dos. Devuelve cuántos no se pudieron, como texto."""
        return self.L('''local s=game.surfaces.nauvis local id=defines.wire_connector_id.pole_copper local mal=0 for _,c in pairs(helpers.json_to_table(%s)) do local function p(x,y) return s.find_entities_filtered{position={x,y},radius=0.3,type="electric-pole",force="player"}[1] end local a,b=p(c[1],c[2]),p(c[3],c[4]) if not a or not b then mal=mal+1 else local u,v=a.get_wire_connector(id,true),b.get_wire_connector(id,true) if not u.is_connected_to(v) and not u.connect_to(v) then mal=mal+1 end end end rcon.print(mal)''' % texto_lua(cables))
    def sin_luz(self, n, solo=None):
        """Máquinas y brazos de esa construcción a los que no llega corriente, también los que están lejos de ella: [[x, y]...]."""
        P = [p[:3] for p in self.F[n]["piezas"] if (p[0] in solo if solo else not any(z in p[0] for z in ("belt", "splitter", "pipe", "rail", "pole", "chest", "wall", "gate")))]
        if not P: return []
        r = self.J('local s,e=game.surfaces.nauvis,defines.entity_status local o={} for _,q in pairs(helpers.json_to_table(%s)) do local m=s.find_entity(q[1],{q[2],q[3]}) if m and m.prototype.electric_energy_source_prototype and (not m.is_connected_to_electric_network() or m.type~="solar-panel" and m.type~="accumulator" and m.status==e.no_power) then o[#o+1]={q[2],q[3]} end end rcon.print(helpers.table_to_json(o))' % texto_lua(P))
        return r if isinstance(r, list) else []
    def _ya_con_luz(self, n):
        """¿Tiene ya electricidad toda esta construcción recién puesta, por postes vecinos?"""
        P = [p[:3] for p in self.F[n]["piezas"] if not any(z in p[0] for z in ("belt", "splitter", "pipe", "rail", "pole", "chest", "wall", "gate"))]
        if not P: return False
        self.instante()
        if not self.sin_luz(n): return True
        return self.L('local s=game.surfaces.nauvis local g={} for _,e in pairs(s.find_entities_filtered{force="player",type={"generator","solar-panel","burner-generator","reactor","fusion-generator","electric-energy-interface"}}) do local r=e.electric_network_id if r then g[r]=true end end local ok=false for _,q in pairs(helpers.json_to_table(%s)) do local m=s.find_entity(q[1],{q[2],q[3]}) if m and m.prototype.electric_energy_source_prototype then ok=true if not (m.electric_network_id and g[m.electric_network_id]) then rcon.print(0) return end end end rcon.print(ok and 1 or 0)' % texto_lua(P)) == "1"

    @staticmethod
    def _rodea(M, desde, b, cable, tope=40000):
        """El camino de postes más corto, rodeando lo que haya, desde alguno de 'desde' hasta el poste b: [poste de partida, (x, y)...], o None."""
        def pasos_(al): return [(i, j) for i in range(-int(al), int(al) + 1) for j in range(-int(al), int(al) + 1) if al - 1.6 <= math.hypot(i, j) <= al or al / 2 - .5 <= math.hypot(i, j) <= al / 2]
        al = cable - .1; P_ = pasos_(al); fin = min(cable, b[3]) - .1; h = lambda c: math.dist(c, b[:2]) / al * 1.1; Q = []; de = {}; g = {}
        for k, p in enumerate(desde):
            c = (p[0], p[1]); g[c] = 0; de[c] = None; heapq.heappush(Q, (h(c), k, c, p))
        k = len(desde); hechos = set()
        while Q and tope:
            _, _, c, p = heapq.heappop(Q)
            if c in hechos: continue
            hechos.add(c); tope -= 1
            if math.dist(c, b[:2]) <= (fin if p is None else min(p[3], b[3]) - .1):
                r = [c]
                while de[r[-1]]: r.append(de[r[-1]])
                r.reverse(); return [next(q for q in desde if (q[0], q[1]) == r[0]), *map(list, r[1:])]
            x, y = math.floor(c[0]), math.floor(c[1]); lim = al if p is None else min(p[3], cable) - .1
            for i, j in P_:
                q = (x + i, y + j); z = (q[0] + .5, q[1] + .5)
                if z in hechos or q in M.lleno or not M.dentro(q) or math.dist(z, c) > lim or g.get(z, 1e9) <= g[c] + 1: continue
                g[z] = g[c] + 1; de[z] = c; k += 1; heapq.heappush(Q, (g[z] + h(z), k, z, None))
        return None
    def luz(self, n, bombas=False):
        """Engancha una construcción a la red eléctrica de la base."""
        f = self.F[n]; laser = f["clase"] == "defence" and f["item"] == "laser-turret"
        if es_lanzallamas(f) and not bombas: raise NoSePuede(f"{n} runs on {self.combustibles(f)} through a pipe and needs no power")
        if f["clase"] in ("junction", "wall") or f["clase"] == "defence" and not (laser or bombas): raise NoSePuede(f"{n} needs no power")
        polos = (lambda caja: self.postes(caja, interfaces=True)) if laser or f["clase"] == "labs" or f.get("silo") else self.postes
        x0, y0, x1, y1 = f["caja"]; mis_p = {(p[1], p[2]) for p in f.get("piezas", ()) if "pole" in p[0] or p[0] == "substation"} if laser or f.get("solar") else set()
        den = (lambda p: (p[0], p[1]) in mis_p) if laser or mis_p else (lambda p: x0 <= p[0] <= x1 and y0 <= p[1] <= y1); nom, cable, zona = self.poste()
        for m in (60, 130, 260, 520):
            P = polos((x0 - m, y0 - m, x1 + m, y1 + m)); fuera = Counter({p[2]: p[5] for p in P if not den(p) and p[5]})
            if fuera: break
        mias = {p[2] for p in P if den(p)}; solas = self.sin_poste(n); sin_b = self.sin_luz(n, {"pump"}) if any(p[0] == "pump" for p in f["piezas"]) else []
        if laser:
            redes = self.J('local s=game.surfaces.nauvis local o={} for _,p in pairs(helpers.json_to_table(%s)) do local e=s.find_entity("laser-turret",p) if e and e.electric_network_id then o[#o+1]=e.electric_network_id end end rcon.print(helpers.table_to_json(o))' % texto_lua([p[1:3] for p in f["piezas"] if p[0] == "laser-turret"]))
            mias |= {p[2] for p in P} & set(l_(redes))
        if not fuera:
            if f["clase"] == "power":
                if len(mias) <= 1 and not solas: f["conectado"].append("power"); self.guarda(); return f"{n} is the first power plant, so its poles are now the base electric network.", {}
                if not mias: raise NoSePuede(f"{n} has no standing electric poles")
                red = max(mias, key=lambda r: sum(p[2] == r for p in P)); mias.discard(red)
            else: raise NoSePuede(f"no electric network with generators within {m} tiles; build a power_plant first")
        else: red = fuera.most_common(1)[0][0]; mias -= {red}
        caja = (x0 - m, y0 - m, x1 + m, y1 + m)
        if (lejos_p := [q[:2] for q in solas] + sin_b):
            caja2 = (min(caja[0], *(math.floor(q[0]) - 20 for q in lejos_p)), min(caja[1], *(math.floor(q[1]) - 20 for q in lejos_p)), max(caja[2], *(math.ceil(q[0]) + 20 for q in lejos_p)), max(caja[3], *(math.ceil(q[1]) + 20 for q in lejos_p)))
            if caja2 != caja: caja = caja2; P = polos(caja)
        if sin_b: mias |= {p[2] for p in P if p[2] != red and any(abs(p[0] - q[0]) < p[4] + 1 and abs(p[1] - q[1]) < p[4] + 1 for q in sin_b)}
        parte = ""
        if "power" in f["conectado"] and not mias and not solas and not sin_b:
            sin_l = f["clase"] != "power" and bool(self.sin_luz(n))
            if sin_l and (otras := [r for r in fuera if r != red]):      # la base se partió: su red tiene generadores, pero ahora no dan (paneles de noche, calderas sin carbón)
                mias = {max(otras, key=lambda r: fuera[r])}; parte = f" The base electric network was split in two, and the part of {n} gave no electricity: both parts are joined again."
            else: return f"CONNECTED: {n} is already on the base network." + (" WARNING: no electricity arrives, because the generators of its network give nothing now; the status says why." if sin_l else self.espera(n)), {}
        unidos = [p for p in P if p[2] == red]; base = unidos[0] if laser else None
        if m > 260 or caja[2] - caja[0] > 260 or caja[3] - caja[1] > 260:
            anclas = [*lejos_p, *(min((p for p in P if p[2] == r), key=lambda p: min(math.dist(p[:2], a[:2]) for a in unidos))[:2] for r in mias)] or [((x0 + x1) / 2, (y0 + y1) / 2)]
            pts = [*anclas, *(min(unidos, key=lambda a: math.dist(a[:2], q))[:2] for q in anclas)] + ([] if mis_p else [(x0, y0), (x1, y1)])
            caja = self._caja(*[(math.floor(px), math.floor(py)) for px, py in pts], m=45)
            unidos = [p for p in unidos if caja[0] <= p[0] <= caja[2] and caja[1] <= p[1] <= caja[3]]
        M = self.mapa(caja) if solas or mias else None; ents = []; cables = []
        # una máquina sin poste al lado (se perdió, o lo rompieron) no tiene luz aunque el resto la tenga: se le pone uno
        while solas:
            toca = lambda c, q: abs(c[0] - q[0]) < zona + q[2] - .1 and abs(c[1] - q[1]) < zona + q[3] - .1
            x, y, *_ = solas[0]; C = [(math.floor(x) + i + .5, math.floor(y) + j + .5) for i in range(-9, 10) for j in range(-9, 10)]; C = [c for c in C if toca(c, solas[0]) and (math.floor(c[0]), math.floor(c[1])) not in M.lleno and M.dentro((math.floor(c[0]), math.floor(c[1])))]
            if not C: raise NoSePuede(f"no room for a pole next to the machine at ({x:.0f},{y:.0f})")
            c = max(C, key=lambda c: (sum(toca(c, q) for q in solas), -min(math.dist(c, p[:2]) for p in unidos))); r = f"nuevo{len(ents)}"; P.append([*c, r, cable, zona, 0]); mias.add(r)
            ents.append({"name": nom, "x": c[0], "y": c[1], "dir": 0}); M.lleno.add((math.floor(c[0]), math.floor(c[1]))); solas = [q for q in solas if not toca(c, q)]
        while mias:
            a, b = min(((a, b) for a in unidos for b in P if b[2] in mias), key=lambda q: math.dist(q[0][:2], q[1][:2])); act = a; pasos = 0; lim_p = max(90, int(math.dist(a[:2], b[:2]) / 3)); antes_ = len(ents), len(cables), len(unidos); rodeo = None
            while math.dist(act[:2], b[:2]) > min(act[3], b[3]) - .1:
                al = min(act[3], cable) - .1; C = [(c[0] + .5, c[1] + .5) for c in ((math.floor(act[0]) + i, math.floor(act[1]) + j) for i in range(-9, 10) for j in range(-9, 10)) if c not in M.lleno and M.dentro(c)]
                C = [c for c in C if math.dist(c, act[:2]) <= al and math.dist(c, b[:2]) < math.dist(act[:2], b[:2]) - .5]; pasos += 1
                if not C or pasos > lim_p:      # en línea recta no se puede (agua, un acantilado, una fábrica): se deshace el tramo y se rodea
                    corte = act[:2]
                    for e in ents[antes_[0]:]: M.lleno.discard((math.floor(e["x"]), math.floor(e["y"])))
                    del ents[antes_[0]:], cables[antes_[1]:], unidos[antes_[2]:]
                    rodeo = self._rodea(M, unidos, b, cable)
                    if not rodeo:      # el lago puede ser más ancho que el trozo mirado
                        q_ = (math.floor(min(a[0], b[0])) - 170, math.floor(min(a[1], b[1])) - 170, math.ceil(max(a[0], b[0])) + 170, math.ceil(max(a[1], b[1])) + 170); M = self.mapa(q_); M.lleno |= {(math.floor(e["x"]), math.floor(e["y"])) for e in ents}; rodeo = self._rodea(M, unidos, b, cable)
                    if not rodeo: raise NoSePuede(f"the poles cannot reach {n}: there is no way over land for them from the network at ({a[0]:.0f},{a[1]:.0f}), {math.dist(a[:2], b[:2]):.0f} tiles away. Going straight they stop around ({corte[0]:.0f},{corte[1]:.0f}), at water, cliffs or buildings" + ("" if laser else f". Give {n} its own power_plant nearby and use power on both, or dismantle it and build it somewhere else"))
                    break
                c = min(C, key=lambda c: math.dist(c, b[:2])); cables.append([*act[:2], *c]); act = [*c, red, cable]; unidos.append(act); ents.append({"name": nom, "x": c[0], "y": c[1], "dir": 0}); M.lleno.add((math.floor(c[0]), math.floor(c[1])))
            if rodeo:
                act = rodeo[0]
                for c in rodeo[1:]: cables.append([*act[:2], *c]); act = [*c, red, cable]; unidos.append(act); ents.append({"name": nom, "x": c[0], "y": c[1], "dir": 0}); M.lleno.add((math.floor(c[0]), math.floor(c[1])))
            cables.append([*act[:2], *b[:2]]); unidos += [p for p in P if p[2] == b[2]]; mias.discard(b[2])
        g = self.construye(ents, de=n)
        # Cada tramo se une a mano: el juego no siempre tira el cable solo cuando un poste ya tiene otros cerca.
        mal = self._cablea(cables)
        hechos = {(e["x"], e["y"]) for e in ents}; cx = [x0, x1, *(math.floor(e["x"]) for e in ents)]; cy = [y0, y1, *(math.floor(e["y"]) for e in ents)]
        k = {p[2] for p in polos((min(cx) - 10, min(cy) - 10, max(cx) + 11, max(cy) + 11)) if den(p) or (p[0], p[1]) in hechos}      # los nuevos pueden quedar fuera de su cuadro
        cubre = lambda e: any(abs(p[0] - e[1]) < p[4] + 1 and abs(p[1] - e[2]) < p[4] + 1 for p in unidos)      # sin postes suyos, vale que la cubra uno de la red
        if mal != "0" or len(k) != 1 and (k or ents or not any(cubre(e) for e in f["piezas"])):
            if laser: raise NoSePuede(f"the poles could not join {n} to the base network ({mal} wires failed, {len(k)} pole networks)")
            raise NoSePuede(f"the {len(ents)} new poles are placed and belong to {n}, but {mal} wires could not be joined and its poles are in {len(k)} separate networks: use power on {n} again")
        if laser:
            self.instante()
            if self.L('local s=game.surfaces.nauvis local p=s.find_entities_filtered{type="electric-pole",position={%s,%s},radius=.3,force="player"}[1] local red=p and p.electric_network_id for _,q in pairs(helpers.json_to_table(%s)) do local e=s.find_entity("laser-turret",q) if e and (not red or e.electric_network_id~=red) then rcon.print(0) return end end rcon.print(1)' % (*base[:2], texto_lua([p[1:3] for p in f["piezas"] if p[0] == "laser-turret"]))) != "1":
                raise NoSePuede(f"the poles cannot reach every laser turret of {n}")
        if not bombas and "power" not in f["conectado"]: f["conectado"].append("power")
        self.guarda(); lejos = ""
        if f.get("silo"): self.instante()
        if f["clase"] == "train":      # su otra estación está lejos: que la corriente llegue también allí
            self.instante()
            if (z := self.sin_luz(n)): lejos = f" WARNING: {len(z)} of its {'pumps or arms' if f.get('tanques') else 'arms'}, around ({z[0][0]:.0f},{z[0][1]:.0f}), still get no electricity: a pole along its track is missing or cut, see repair."
        return f"CONNECTED: {n} is on the base electric network with {len(ents)} new poles." + parte + lejos + self.espera(n), g

    # --- sitio libre
    def centro(self):
        """El centro de la base: la media de sus máquinas, o el punto de salida si no hay nada."""
        return self.J('''local s,f=game.surfaces.nauvis,game.forces.player local x,y,n=0,0,0 for _,e in pairs(s.find_entities_filtered{force=f,type={"assembling-machine","furnace","lab","boiler"}}) do x=x+e.position.x y=y+e.position.y n=n+1 end if n==0 then local p=f.get_spawn_position(s) x,y,n=p.x,p.y,1 end rcon.print(helpers.table_to_json{math.floor(x/n),math.floor(y/n)})''')
    def borde_obra(self, eje, lado):
        p = self.centro(); i = eje + (2 if lado > 0 else 0)
        c = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local p={%d,%d} local b={p[1],p[2],p[1],p[2]} for _,e in pairs(s.find_entities_filtered{force=f,position=p,radius=450}) do if e.type~="character" and e.prototype.collision_mask and next(e.prototype.collision_mask.layers or {}) then local q=e.bounding_box b[1]=math.min(b[1],q.left_top.x) b[2]=math.min(b[2],q.left_top.y) b[3]=math.max(b[3],q.right_bottom.x) b[4]=math.max(b[4],q.right_bottom.y) end end rcon.print(helpers.table_to_json(b))''' % tuple(p))
        p = list(p); p[eje] = (max if lado > 0 else min)([c[i], *(f["caja"][i] for f in self.F.values())]) + lado
        return ZonaObra(tuple(p), (eje, lado))

    def _trozos_vistos(self):
        D = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local todo=remote.call("companero_ia","explorado") local o={} for c in s.get_chunks() do if todo or f.is_chunk_charted(s,{c.x,c.y}) then o[#o+1]={c.x,c.y} end end rcon.print(helpers.table_to_json(o))''')
        return set(map(tuple, l_(D)))

    def sitios_cerca(self, zona, hueco, caja, *, orillas=None, vistos=None):
        """Esquinas libres en orden de distancia a su caja, recorriendo el terreno conocido por bloques."""
        if vistos is None: vistos = self._trozos_vistos()
        en = self._enemigos(solo_vistos=False)
        a, b, c, d = hueco; i, j, k, l = caja; paso = 64
        bloques = {(x // 2 * paso, y // 2 * paso) for x, y in vistos}
        pendientes = []
        for x, y in bloques:
            envoltura = (x - a + i, y - b + j, x - a + paso - 1 + k, y - b + paso - 1 + l)
            if zona.borde:
                z = paso - 1 if zona.borde[1] > 0 else 0
                if not zona.admite((x - a + i + z, y - b + j + z, x - a + k + z, y - b + l + z)): continue
            cercanas = [sh for sh in orillas if distancia_caja(sh[3], envoltura) <= 320] if orillas is not None else ()
            if orillas is None or cercanas: pendientes.append((distancia_caja(zona.punto, envoltura), x, y, cercanas))
        pendientes.sort(reverse=True); cola = []
        while pendientes or cola:
            if cola and (not pendientes or cola[0][0] <= pendientes[-1][0]):
                dist, _, X, Y = heapq.heappop(cola); yield dist, X, Y; continue
            _, x, y, cercanas = pendientes.pop(); x1, y1 = x + paso + c - a - 2, y + paso + d - b - 2
            M = self.mapa((x, y, x1, y1), huella_mineral=True)
            mal = {(u, v) for u in range(x, x1 + 1) for v in range(y, y1 + 1) if (u // 32, v // 32) not in vistos}
            libre = self._libre(M)(M.lleno | M.mineral | M.puertos | mal)
            nidos = [(u, v) for u, v, *_ in en if x - 46 <= u <= x1 + 46 and y - 46 <= v <= y1 + 46]
            for X in range(x - a, x - a + paso):
                for Y in range(y - b, y - b + paso):
                    q = (X + i, Y + j, X + k, Y + l)
                    if zona.admite(q) and not libre(X + a, Y + b, c - a, d - b) and all(distancia_caja(e, q) >= 40 for e in nidos):
                        if orillas is None or any(distancia_caja(sh[3], q) <= 320 for sh in cercanas):
                            heapq.heappush(cola, (*zona.orden(q), X, Y))

    def sitios_en_zona(self, zona, hueco, caja):
        for dist, X, Y in self.sitios_cerca(zona, hueco, caja):
            zona.comprueba(dist, en=(X + (caja[0] + caja[2]) / 2, Y + (caja[1] + caja[3]) / 2)); yield X, Y
        zona.comprueba()
    def sitios(self, w, h, cerca=(), izq=22, centro=None, centrado=False, dist_nidos=40):
        """Esquinas para un bloque de w x h alrededor de 'centro' o de la base. 'cerca': puntos de los que se va a alimentar."""
        cx, cy = self.centro() if centro is None else centro; hue = {}; aw, ah = w + izq + 4, h + 8; ps = [(cx, cy), *cerca]; minas = self._puestos_minas()
        for x in {round((cx + i * 120) / 60) * 60 for i in range(-3, 4)}:
            for y in {round((cy + i * 120) / 60) * 60 for i in range(-3, 4)}:
                if abs(x - cx) + abs(y - cy) > 520: continue
                cerca_m = [p for p in minas if abs(p[0] - x) <= 64 and abs(p[1] - y) <= 64]
                for z in self.T.zona(x, y, 64, **({"aparta_minas": cerca_m} if cerca_m else {}))[1]["huecos"] or []:
                    if z["ancho"] >= aw and z["alto"] >= ah and (z.get("enemigo") is None or z["enemigo"] >= dist_nidos):
                        # dentro del hueco, la esquina que queda más cerca de los puntos de interés
                        a0, b0 = z["x"], z["y"]; a1, b1 = a0 + z["ancho"] - aw, b0 + z["alto"] - ah
                        for a in {a0, a1}:
                            for b in {b0, b1}: hue[a + izq, b + 4] = 1
                        if centrado: hue[min(max(round(cx - w / 2) - izq, a0), a1) + izq, min(max(round(cy - h / 2) - 4, b0), b1) + 4] = 1
        def coste(c): x, y = c[0] + w / 2, c[1] + h / 2; return sum(abs(x - a) + abs(y - b) for a, b in ps[1:]) + .5 * (abs(x - cx) + abs(y - cy))
        return sorted(hue, key=coste)
    def llevan(self):
        """Lo que ya llevan las cintas y los tubos de la base, para traerlo con connect en vez de fabricarlo."""
        t = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local o={} for _,b in pairs(s.find_entities_filtered{force=f,type="transport-belt",name={%s}}) do if b.belt_shape=="straight" then local a,c=b.get_transport_line(1),b.get_transport_line(2) local k for _,l in pairs{a,c} do for _,i in pairs(l.get_contents()) do if k and k~=i.name then k=false elseif k==nil then k=i.name end end end if k then o[k]=(o[k] or 0)+1 end end end
         for _,p in pairs(s.find_entities_filtered{force=f,type="pipe"}) do local x=p.get_fluid(1) if x then o[x.name]=(o[x.name] or 0)+2 end end rcon.print(helpers.table_to_json(o))''' % ",".join(f'"{x}"' for x in SALTO))
        return {i for i, n in t.items() if n >= 6} if isinstance(t, dict) else set()
    def traible(self, item):
        """¿Encontraría 'connect' de dónde sacarlo? Que una cinta lo lleve no basta: hace falta sitio para el divisor. "flows": le sigue entrando; "leftovers": solo hay restos o un cofre; "": no."""
        if item in self.C.d["fluidos"] or any(f["item"] == item and f["sale"] and (not f.get("destino") or f.get("destino") == "stock" and f.get("stock")) and "labs" not in f["conectado"] for f in self.F.values()): return "flows"
        if not self.hay_divisor(): return "splitter" if any(f["item"] == item and f["sale"] for f in self.F.values()) or self.tomas(item, self.centro()) else ""
        if any(f["item"] == item and f["sale"] for f in self.F.values()): return "flows"
        M = {}; restos = []
        for t in self.tomas(item, self.centro()):
            z = t[0] // 32 * 32, t[1] // 32 * 32
            if z not in M:
                if len(M) == 12: break
                M[z] = self.mapa((z[0] - 4, z[1] - 4, z[0] + 36, z[1] + 36))
            if any(self._misma(t, u) for u in restos): continue
            if self._toma(M[z], t, item) and self._pura(t, item):
                if self.caudal(t, item)[0] and not self.ajenos(t, item): return "flows"
                restos.append(t)
                if len(restos) == 8: break
        return "leftovers" if restos else ""
    def _esperar(self, falta):
        """Lo que falta y ya hace una fábrica propia: también vale esperar, salvo si su salida sin conectar ya está llena."""
        t = []
        for i in falta:
            F = [n for n, f in self.F.items() if f["item"] == i and f["clase"] == "factory" and {"power", *self.entradas(f)} <= set(f["conectado"])]
            if not F: continue
            llenas = [n for n in F if not self.F[n].get("destino") and "labs" not in self.F[n]["conectado"] and self._ociosa(n)]
            libres = [n for n in F if n not in llenas and not (self.F[n].get("destino") == "stock" and self._ociosa(n))]
            if libres: pl = len(libres) > 1; t.append(f". {', '.join(libres)} {'make' if pl else 'makes'} {i}: waiting also works, because what piles up in {'their' if pl else 'its'} machines, chests and unconnected belts counts as stock")
            elif llenas: pl = len(llenas) > 1; t.append(f". {', '.join(llenas)} {'make' if pl else 'makes'} {i}, but {'their unconnected output belts are' if pl else 'its unconnected output belt is'} full, so waiting will not add more: connect {i} to stock to store it in a chest")
        return "".join(t)
    def hay_divisor(self):
        """Sacar algo de una cinta que ya va a otro sitio pide un divisor: al principio de la partida no lo hay."""
        T = self.mod("materiales"); return any(self.C.d["recetas"].get(s, {}).get("ok") or (T if isinstance(T, dict) else {}).get(s) for s in ("splitter", "fast-splitter", "express-splitter"))
    def sin_divisor(self, item):
        return f"every belt with {item} already goes somewhere, and to branch it you need a splitter, not unlocked yet:{self._bloqueado('splitter')}. Until then, " + (f"place another mine of {item} and connect it" if item in self.C.d["crudos"] and item not in self.C.d["fluidos"] and item not in (self.C.d.get("con_fluido") or {}) else f"build another factory of {item} and connect it") + ", or put it in by hand with feed"
    def fuentes(self, items):
        """Dónde está lo más cercano de cada cosa: la salida libre de una fábrica nuestra o una cinta de la base."""
        c = self.centro(); r = []
        for i in items:
            s = next((f["salidas"][i] for f in self.F.values() if i in (f.get("salidas") or ())), None)
            if s: r.append(tuple(s["c"])); continue
            f = next((f for f in self.F.values() if f["item"] == i and f["sale"] and (not f.get("destino") or f.get("destino") == "stock")), None)
            if f: r.append(tuple(f["sale"]["c"])); continue
            if i in self.C.d["fluidos"]: continue
            t = self.tomas(i, c)
            if t: r.append((t[0][0], t[0][1]))
        return r

    # --- construcciones de una pieza: minas, central y laboratorios
    def _libre(self, M):
        """Función que cuenta casillas ocupadas en un rectángulo, rápida (sumas acumuladas)."""
        x0, y0, x1, y1 = M.limites; w, h = x1 - x0 + 1, y1 - y0 + 1
        def suma(C):
            A = [[0] * (w + 1) for _ in range(h + 1)]
            for y in range(h):
                f, a, b = 0, A[y], A[y + 1]
                for x in range(w): f += (x + x0, y + y0) in C; b[x + 1] = a[x + 1] + f
            def n(x, y, an, al):
                x -= x0; y -= y0
                if x < 0 or y < 0 or x + an > w or y + al > h: return 10 ** 6
                return A[y + al][x + an] - A[y][x + an] - A[y + al][x] + A[y][x]
            return n
        return suma

    def _huecos(self, item, V, ritmo, quiero, fila):
        """Taladros sueltos que descargan en una cinta de una mina nuestra que ya lleva ese mineral: aprovechan lo que queda de una veta ocupada. Solo si así caben más que en una fila nueva (fila)."""
        L = {}      # casilla -> mina dueña
        for n, f in self.F.items():
            if f["clase"] != "mine" or f["item"] != item: continue
            for p in f["piezas"]:
                if p[0] in SALTO: L[math.floor(p[1]), math.floor(p[2])] = n
            for x, y, _ in (self.F.get(f.get("destino") or "", {}).get("lineas") or {}).get(item, ()): L.setdefault((x, y), n)
        ven = {(x, y): a for x, y, a in V}; L = {c: n for c, n in L.items() if any((c[0] + i, c[1] + j) in ven for i in range(-5, 6) for j in range(-5, 6))}
        if fila >= quiero or not L: return None
        X, Y = [c[0] for c in L], [c[1] for c in L]; M = self.mapa((min(X) - 6, min(Y) - 6, max(X) + 6, max(Y) + 6)); otra = M.mineral - set(ven); T = "electric-mining-drill"; C = []
        for (x, y), n in L.items():
            for dx, dy, dr in ((0, -2, S), (0, 2, N), (-2, 0, E), (2, 0, O)):
                cx, cy = x + dx, y + dy; zona = {(cx + i, cy + j) for i in range(-2, 3) for j in range(-2, 3)}
                if any((cx + i, cy + j) in M.lleno for i in (-1, 0, 1) for j in (-1, 0, 1)) or zona & otra: continue
                if (q := len(zona & ven.keys())) >= 9: C.append((q, cx, cy, dr, n))
        puestos, usado, lleva = [], set(), Counter()
        while C and len(puestos) < quiero:      # el que alcanza más mineral que aún no tiene nadie
            q, cx, cy, dr, n = max(C); z = {(cx + i, cy + j) for i in (-1, 0, 1) for j in (-1, 0, 1)}
            if self.F[n]["por_min"] + (lleva[n] + 1) * ritmo <= 900: puestos.append((cx, cy, dr, n)); usado |= z; lleva[n] += 1
            C = [c for c in C if c[1:] != (cx, cy, dr, n) and not {(c[1] + i, c[2] + j) for i in (-1, 0, 1) for j in (-1, 0, 1)} & usado]
        if len(puestos) <= fila: return None
        ents = [{"name": T, "x": x + .5, "y": y + .5, "dir": dr} for x, y, dr, _ in puestos]; g = Counter(self.construye(ents)); t = []
        for n, k in lleva.items():
            f = self.F[n]; suyos = [e for e, p in zip(ents, puestos) if p[3] == n]; f["piezas"] += self._lista(suyos); f["por_min"] += round(k * ritmo); a, b = f["caja"], self._caja_de(suyos); f["caja"] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
            t.append(f"{k} at {n}" + (f", whose belt goes to {f['destino']}" if f.get("destino") else ""))
        self.guarda(); self.instante(); mal = ""
        for n in lleva:
            if "power" not in self.F[n]["conectado"] or not self.sin_poste(n): continue
            try: g.update(self.luz(n)[1])
            except NoSePuede as e: mal += f" WARNING: some of the new drills of {n} have no power: {e}."
        dist = math.dist((sum(x for x, _, _, _ in puestos) / len(puestos), sum(y for _, y, _, _ in puestos) / len(puestos)), self.centro()); lejos = f" ({dist:.0f} tiles from the base)" if dist > 150 else ""
        return f"PLACED: no free row holds that many, so {len(puestos)} electric drills went into the gaps of the {item} patch{lejos}, dropping onto belts that already carry it: {'; '.join(t)}. Up to {len(puestos) * ritmo:.0f}/min more on those belts." + (f" That is what fits of the {quiero * ritmo:.0f}/min needed." if len(puestos) < quiero else "") + mal + self._reparto(item, V)[:-1] + ".", dict(g)
    def _reparto(self, item, V):
        """Cuánto mineral conocido queda, cuánto tienen ya a su alcance los taladros puestos y si hay otra veta: lo que hace falta para decidir cuando no cabe otra mina."""
        A = self.J('local o={} for _,e in pairs(game.surfaces.nauvis.find_entities_filtered{type="mining-drill",force="player"}) do local a=e.mining_area o[#o+1]={a.left_top.x,a.left_top.y,a.right_bottom.x,a.right_bottom.y} end rcon.print(helpers.table_to_json(o))') or []
        N = {(x, y): n for x, y, n in V}; ya = {q for a, b, c, d in A for x in range(math.floor(a), math.ceil(c)) for y in range(math.floor(b), math.ceil(d)) if (q := (x, y)) in N}; vetas = []; faltan = set(N)
        while faltan:      # una veta: casillas a menos de 8 unas de otras
            pila = [faltan.pop()]; veta = list(pila)
            while pila: x, y = pila.pop(); c = {(x + i, y + j) for i in range(-8, 9) for j in range(-8, 9)} & faltan; faltan -= c; pila += c; veta += c
            vetas.append(veta)
        t = "; ".join(f"around ({sum(x for x, _ in v) // len(v)},{sum(y for _, y in v) // len(v)}) {sum(N[q] for q in v) / 1000:.0f}k left, {100 * sum(N[q] for q in v if q in ya) // sum(N[q] for q in v)}% of it already within reach of drills that stand there" for v in sorted(vetas, key=len, reverse=True)[:4])
        mas = "" if len(vetas) != 1 else (f" No other {item} patch is known: more would have to come from land that has not been explored yet, and a radar uncovers it." if next(iter(self._conocidos([tuple(c // 32 for c in self.centro())]).values()), 0) < 841 else f" No other {item} patch is known (all land within 450 tiles of the base is already explored).")
        return f" Known {item} patches: {t}." + mas

    BOCA_POZO = {N: (1, -2), E: (2, 1), S: (-1, 2), O: (-2, -1)}      # salida de tubo de una bomba extractora respecto a su centro
    def _pozos(self, item, por_min, zona=None):
        """Bombas extractoras sobre los pozos más cercanos con sitio, unidas por tubo en una sola red."""
        cx, cy = self.centro(); mal_cerca, vistos, V, seguros = None, set(), [], []; mejor = None
        def coloca(ents, puestos, red, omitidos):
            g = self.construye(ents); r = sum(q[2] for q in puestos); sal = list(min(red, key=lambda q: abs(q[0] - cx) + abs(q[1] - cy)))
            n = self.nueva(clase="mine", item=item, por_min=round(r), sale={"c": sal, "tipo": "pipe"}, caja=self._caja_de(ents), piezas=self._lista(ents)); k = len(puestos)
            ya_luz = self._ya_con_luz(n)
            if ya_luz: self.F[n]["conectado"].append("power"); self.guarda()
            c = self.F[n]["caja"]; dist = math.dist(((c[0] + c[2]) / 2, (c[1] + c[3]) / 2), (cx, cy)); lejos = f" ({dist:.0f} tiles from the base)" if dist > 150 else ""
            menos = f" (fewer than the {por_min:g}/min you asked: that is all the usable wells in this field)" if r < por_min * .98 else ""
            fuera = f" Left out {len(omitidos)} well{'s' * (len(omitidos) != 1)} that could not be joined by pipe." if omitidos else ""
            return f"PLACED: {n} puts {k} {T}{'s' * (k != 1)} on {item} wells {self.donde(n, zona)}{lejos}, joined by pipe: up to {r:.0f}/min{', and it already has power' if ya_luz else ' once powered'}{menos}.{fuera} Its pipe is at ({sal[0]},{sal[1]}); {'use connect' if ya_luz else 'give it power and use connect'} to take {item} to a factory.", g
        for rad in (450,) if zona else (450, 1000):
            filtro = "" if zona else f",position={{{cx},{cy}}},radius={rad}"
            d = self.J('''local todo=remote.call("companero_ia","explorado") local s,f=game.surfaces.nauvis,game.forces.player local it="%s" local rcat=nil
             for _,rp in pairs(prototypes.get_entity_filtered{{filter="type",type="resource"}}) do for _,q in pairs(rp.mineable_properties.products or {}) do if q.name==it then rcat=rp.resource_category end end end
             local p=prototypes.entity["pumpjack"] if not (p and p.resource_categories and rcat and p.resource_categories[rcat]) then p=nil for _,dp in pairs(prototypes.get_entity_filtered{{filter="type",type="mining-drill"}}) do if not dp.hidden and dp.resource_categories and rcat and dp.resource_categories[rcat] then p=dp break end end end
             local o={T=p and p.name or "",v={},n={}} local cats=p and p.resource_categories or {} local bon=1+f.mining_drill_productivity_bonus
             for _,e in pairs(s.find_entities_filtered{type={"unit-spawner","turret"},force="enemy",position={%d,%d},radius=%d}) do if todo or f.is_chunk_charted(s,{math.floor(e.position.x/32),math.floor(e.position.y/32)}) then o.n[#o.n+1]={e.position.x,e.position.y} end end
             for _,e in pairs(s.find_entities_filtered{type="resource"%s}) do local c={math.floor(e.position.x/32),math.floor(e.position.y/32)} if (todo or f.is_chunk_charted(s,c)) and cats[e.prototype.resource_category] then local m=e.prototype.mineable_properties local prod=0 for _,q in pairs(m.products or {}) do if q.name==it then prod=prod+(q.amount or ((q.amount_min or 0)+(q.amount_max or 0))/2)*(q.probability or 1) end end if prod>0 and not m.required_fluid and s.count_entities_filtered{type="mining-drill",position=e.position,radius=1.5,limit=1}==0 then local norm=e.prototype.normal_resource_amount or 1 local fac=norm>1 and (e.amount/norm) or 1 o.v[#o.v+1]={e.position.x,e.position.y,60*p.mining_speed/m.mining_time*prod*fac*bon} end end end
             rcon.print(helpers.table_to_json(o))''' % (item, cx, cy, rad + 50, filtro))
            if rad == 450:
                T = d.get("T") or ""
                if not T: raise NoSePuede(f"no extractor in this game can pump {item}")
                R = self.C.d["recetas"].get(T, {}); mat = self.mod("materiales"); mat = mat if isinstance(mat, dict) else {}
                if not R.get("ok") and mat.get(T, 0) < 1: raise NoSePuede(f"{T} is not researched yet" + self._bloqueado(T))
            V = d["v"] if isinstance(d.get("v"), list) else []; nidos = d["n"] if isinstance(d.get("n"), list) else []
            if zona: nidos = [e[:2] for e in self._enemigos(solo_vistos=False)]
            seguros = [w for w in V if all(math.hypot(w[0] - a, w[1] - b) >= 40 for a, b in nidos)]
            caja_pozo = lambda w: self._caja_de([{"x": w[0], "y": w[1]}])
            if zona: seguros = [w for w in seguros if zona.admite(caja_pozo(w)) and all(distancia_caja(e, caja_pozo(w)) >= 40 for e in nidos)]
            campos, quedan = [], list(seguros)
            while quedan:
                pila = [quedan.pop()]; campo = list(pila)
                while pila:
                    a = pila.pop(); vec = [w for w in quedan if math.hypot(w[0] - a[0], w[1] - a[1]) <= 40]
                    for w in vec: quedan.remove(w)
                    pila += vec; campo += vec
                campos.append(campo)
            campos.sort(key=lambda c: min(math.hypot(w[0] - cx, w[1] - cy) for w in c))
            for campo in campos:
                clave = frozenset((w[0], w[1]) for w in campo)
                if clave in vistos: continue
                vistos.add(clave)
                M = self.mapa(self._caja(*[(math.floor(w[0]), math.floor(w[1])) for w in campo], m=35)); M.lleno |= M.puertos - set(M.tubos)
                if zona: self._protege_zona(M, nidos)
                boca = lambda w, dr: (math.floor(w[0]) + self.BOCA_POZO[dr][0], math.floor(w[1]) + self.BOCA_POZO[dr][1])
                libre_b = lambda b, extra=(): b not in M.lleno and b not in extra and M.dentro(b) and not any(M.tubos.get((b[0] + a, b[1] + c), item) != item for a, c in PASO.values())
                huella = lambda w: {(math.floor(w[0]) + i, math.floor(w[1]) + j) for i in (-1, 0, 1) for j in (-1, 0, 1)}
                usables = [w for w in sorted(campo, key=lambda w: (*zona.orden(caja_pozo(w)), -w[2]) if zona else -w[2]) if not (huella(w) & M.lleno) and any(libre_b(boca(w, dr)) for dr in self.BOCA_POZO)]
                if not usables: continue
                sel, tot, piso = [], 0.0, set()
                for w in usables:
                    h = huella(w)
                    if h & piso or not all(any(libre_b(boca(u, dr), piso | h) for dr in self.BOCA_POZO) for u in (*sel, w)): continue
                    sel.append(w); piso |= h; tot += w[2]
                    if tot >= por_min: break
                M.lleno |= piso; w0 = sel[0]
                ops0 = [(dr, b) for dr in self.BOCA_POZO if libre_b(b := boca(w0, dr))]
                if not ops0: continue
                meta0 = (lambda b: min(abs(b[0] - math.floor(w[0])) + abs(b[1] - math.floor(w[1])) for w in sel[1:])) if len(sel) > 1 else (lambda b: abs(b[0] - cx) + abs(b[1] - cy))
                d0, b0 = min(ops0, key=lambda q: (meta0(q[1]), abs(q[1][0] - cx) + abs(q[1][1] - cy)))
                M.tubos[b0] = item; M.lleno.add(b0); red = {b0}; tubos = [{"name": "pipe", "x": b0[0] + .5, "y": b0[1] + .5, "dir": 0}]; puestos = [(w0[0], w0[1], w0[2], d0, b0)]; pend = list(sel[1:]); omitidos = []
                while pend:
                    w = min(pend, key=lambda w: min(abs(math.floor(w[0]) - q[0]) + abs(math.floor(w[1]) - q[1]) for q in red)); pend.remove(w)
                    ops = [(dr, b) for dr in self.BOCA_POZO if (b := boca(w, dr)) in red or libre_b(b)]
                    ops.sort(key=lambda q: (q[1] not in red, min(abs(q[1][0] - r[0]) + abs(q[1][1] - r[1]) for r in red)))
                    for dr, b in ops:
                        if b in red: puestos.append((w[0], w[1], w[2], dr, b)); break
                        snap = (len(M.ents), set(M.lleno), dict(M.tubos), set(M.tubo_bajo)); M.tubos[b] = item; M.lleno.add(b)
                        try: M.tubo(item, {b}, red, item)
                        except NoSeUne: del M.ents[snap[0]:]; M.lleno, M.tubos, M.tubo_bajo = snap[1], snap[2], snap[3]; continue
                        tubos.append({"name": "pipe", "x": b[0] + .5, "y": b[1] + .5, "dir": 0}); red.add(b)
                        red.update((math.floor(e["x"]), math.floor(e["y"])) for e in M.ents[snap[0]:] if e["name"] == "pipe")
                        puestos.append((w[0], w[1], w[2], dr, b)); break
                    else: omitidos.append(w)
                ents = [{"name": T, "x": wx, "y": wy, "dir": dr} for wx, wy, _, dr, _ in puestos] + tubos + M.ents
                if not zona: return coloca(ents, puestos, red, omitidos)
                c = self._caja_de(ents)
                if zona.admite(c) and all(distancia_caja(e, c) >= 40 for e in nidos):
                    orden = zona.orden(c)
                    if not mejor or orden < mejor[0]: mejor = orden, ents, puestos, red, omitidos
            if rad == 450 and V: mal_cerca = "nido" if not seguros else "sitio"
        if zona:
            zona.comprueba(mejor[0][0] if mejor else None, 250)
            return coloca(*mejor[1:])
        mal = mal_cerca or ("nada" if not V else "nido" if not seguros else "sitio")
        if mal == "nada": raise NoSePuede(f"no free {item} wells seen in the explored map")
        if mal == "nido": raise NoSePuede(f"the free {item} wells that are known are less than 40 tiles from an enemy nest: pumpjacks there would be attacked at once")
        raise NoSePuede(f"no free ground over the known {item} wells: other buildings or obstacles are in the way")

    def mina(self, item, por_min, zona=None):
        """Taladros eléctricos a los dos lados de una cinta, sobre la veta más cercana con sitio."""
        T = "electric-mining-drill"; R = self.C.d["recetas"].get(T, {})
        if item == "water": raise NoSePuede("water is a fluid, not an ore that electric drills can mine. connect brings water automatically from the nearest shore with an offshore pump when a factory needs it")
        if item in self.C.d["fluidos"] and item in self.C.d["crudos"]: return self._pozos(item, por_min, zona) if zona else self._pozos(item, por_min)
        if (req := (self.C.d.get("con_fluido") or {}).get(item)): raise NoSePuede(f"{item} needs {req} piped into the drills, and mine only places dry electric drills. No tool sets up fluid mining: the player has to place those drills and supply {req}" + (f" (or connect can take {item} from an existing belt of the base)" if item in self.llevan() else ""))
        if item not in self.C.d["crudos"] or item in self.C.d["fluidos"]: raise NoSePuede(f"{item} is not an ore that drills can mine" + ("; use requirements and build to make it in a factory" if self.C.recetas(item) else ""))
        if not R.get("ok") and self.mod("materiales").get(T, 0) < 2: raise NoSePuede(f"{T} is not researched yet; gather by hand meanwhile")
        cx, cy = self.centro()
        LLEVA = {"transport-belt": 900, "fast-transport-belt": 1800, "express-transport-belt": 2700}; hay_c = sorted(self.cintas_pagables(), key=LLEVA.get) if por_min > 900 else ["transport-belt"]
        cinta = next((c for c in hay_c if LLEVA[c] >= por_min), hay_c[-1]); tope = LLEVA[cinta]      # la más lenta que basta, y nunca una que no se pueda pagar
        vistos, mejor, mal_cerca, V, d, quiero, junta, junto, poco = {}, None, None, [], None, 1, False, False, None
        for rad in (450,) if zona else (450, 1000):
            filtro = "" if zona else f",position={{{cx},{cy}}},radius={rad}"
            d = self.J('''local todo=remote.call("companero_ia","explorado") local s,f=game.surfaces.nauvis,game.forces.player local it="%s" local o={v={},x={},n={},r=0} for _,e in pairs(s.find_entities_filtered{type={"unit-spawner","turret"},force="enemy",position={%d,%d},radius=%d}) do if todo or f.is_chunk_charted(s,{math.floor(e.position.x/32),math.floor(e.position.y/32)}) then o.n[#o.n+1]={e.position.x,e.position.y} end end local p=prototypes.entity["electric-mining-drill"] local mt=1
             for _,e in pairs(s.find_entities_filtered{type="resource"%s}) do local c={math.floor(e.position.x/32),math.floor(e.position.y/32)} if (todo or f.is_chunk_charted(s,c)) then local m=e.prototype.mineable_properties local es=false for _,q in pairs(m.products or {}) do if q.name==it then es=true end end
              if es and not m.required_fluid then mt=m.mining_time o.v[#o.v+1]={math.floor(e.position.x),math.floor(e.position.y),e.amount} elseif %s then o.x[#o.x+1]={math.floor(e.position.x),math.floor(e.position.y)} end end end
             o.r=60*p.mining_speed/mt*(1+f.mining_drill_productivity_bonus) rcon.print(helpers.table_to_json(o))''' % (item, cx, cy, rad + 50, filtro, str(not zona).lower()))
            nidos = d["n"] if isinstance(d["n"], list) else []; junto = False
            if zona: nidos = [e[:2] for e in self._enemigos(solo_vistos=False)]; seco = {(x, y) for x, y, _ in d["v"] or []}
            V = [v for v in (d["v"] or []) if v[2] >= 100]
            if not V: continue
            quiero = max(1, math.ceil(min(por_min, tope) / d["r"])); G = {}
            junta = cinta not in self.sin_salto() and quiero > 2      # con cintas subterráneas, los taladros van pegados y los postes en la misma línea, sobre los tramos enterrados
            for x, y, n in V: G.setdefault((x // 60, y // 60), set()).add((x, y))
            X = {tuple(c) for c in d["x"] or []}; todo = {(x, y) for x, y, _ in V}
            def borde(g): x, y = g[0] * 60, g[1] * 60; return distancia_caja(zona.punto, (x - 7, y - 7, x + 114, y + 114))
            cands = [g for g in sorted(G, key=borde if zona else lambda g: math.hypot(g[0] * 60 + 30 - cx, g[1] * 60 + 30 - cy)) if len(G[g]) > vistos.get(g, 0) and (len(G[g]) >= 9 or sum((x, y) in todo for x in range(g[0] * 60 - 5, g[0] * 60 + 66) for y in range(g[1] * 60 - 5, g[1] * 60 + 66)) >= 9)]
            for g in cands if zona else cands[:8 if rad == 450 else 14]:
                if zona and mejor and borde(g) > (mejor[0][1] if mejor[0][0] == 0 else max(250, mejor[0][1])): break
                vistos[g] = len(G[g])
                c = (g[0] * 60 - 20, g[1] * 60 - 20, g[0] * 60 + 110, g[1] * 60 + 110); M = self.mapa(c); s = self._libre(M)
                if zona: M.lleno |= self._no_vistos(c); X = M.mineral - seco
                normal = s(M.lleno), s(todo), s(X)
                en_c = [(a, b) for a, b in nidos if c[0] - 45 <= a <= c[2] + 45 and c[1] - 45 <= b <= c[3] + 45] if zona else nidos
                for de_pie in (False, True):      # filas de oeste a este y, si caben más taladros, de norte a sur: x e y se cambian
                  if not zona and mejor and mejor[0][0] >= quiero: break
                  lleno, veta, otra = [(lambda x, y, w=1, h=1, f=f: f(y, x, h, w)) for f in normal] if de_pie else normal; g0, g1, c0, c1 = (g[1], g[0], cy, cx) if de_pie else (g[0], g[1], cx, cy); cerca = [(b, a) for a, b in en_c] if de_pie else en_c
                  for y in range(g1 * 60 - 3, g1 * 60 + 63):
                    for x0 in range(g0 * 60 - 3, g0 * 60 + 60):
                        D = []; i = 0
                        while len(D) < quiero and i < 24:
                            x = x0 + i * 3 if junta else x0 + i * 7 // 2 if i % 2 == 0 else x0 + (i // 2) * 7 + 3; k = 0
                            for yy, dr in ((y - 3, S), (y + 1, N)):
                                if len(D) < quiero and not lleno(x, yy, 3, 3) and veta(x - 1, yy - 1, 5, 5) >= 9 and not otra(x - 1, yy - 1, 5, 5): D.append((x, yy, dr)); k += 1
                            if not k: break
                            i += 1
                        while D:      # si la cinta o los postes chocan con algo, la fila se acorta hasta donde quepa
                            fin = max(q[0] for q in D) + 6
                            if not lleno(x0 - 1, y, fin - x0 + 4, 1) and not (de_pie and lleno(fin, y, 1, 4)) if junta else not lleno(x0, y, fin - x0 + 3, 1) and not (de_pie and lleno(fin, y, 1, 4)) and not any(lleno(x0 + j, y - 1, 1, 1) for j in range(-1, fin - x0, 7)): break
                            D = [q for q in D if q[0] < fin - 6]
                        if not D: continue
                        if not zona and any(math.hypot(max(x0 - a, 0, a - fin), y - b) < 40 for a, b in cerca): junto = True; continue      # como el resto de construcciones: lejos de los nidos
                        while D:
                            n = (min(len(D), quiero), lleno(x0, y - 4, fin - 3 - x0, 1) + lleno(x0, y + 4, fin - 3 - x0, 1) if junta else 0, -(fin - x0), -abs(x0 - c0) - abs(y - c1))
                            if zona:
                                y0 = y - (4 if any(yy < y for _, yy, _ in D) else 2 if junta else 3); y1 = y + (5 if any(yy > y for _, yy, _ in D) else 3)
                                caja = (y0, x0 - 3, y1, fin + 3) if de_pie else (x0 - 3, y0, fin + 3, y1)
                                if not zona.admite(caja) or any(distancia_caja(e, caja) < 40 for e in en_c):
                                    D = [q for q in D if q[0] < fin - 6]; fin = max(q[0] for q in D) + 6 if D else 0; continue
                                dist, centro = zona.orden(caja); n = (int(len(D) < quiero or dist > 250), dist, -len(D), centro, -n[1], -n[2])
                            if mejor and (n >= mejor[0] if zona else n <= mejor[0]): break
                            tapa = {(a, b) for x, yy, _ in D for a in range(x, x + 3) for b in range(yy, yy + 3)} | {(x, y) for x in range(x0, fin + 1)} | ({(x0 - 1, y)} if junta else {(x0 + j, y - 1) for j in range(-1, fin - x0, 7) if x0 + j <= fin - 2})
                            if not (de_pie and lleno(fin, y, 1, 4)) and M.sale((y, fin) if de_pie else (fin, y), E, cinta, {(b, a) for a, b in tapa} if de_pie else tapa): mejor = (n, D, x0, y, fin, de_pie); break
                            D = [q for q in D if q[0] < fin - 6]; fin = max(q[0] for q in D) + 6 if D else 0
                if not zona and mejor and mejor[0][0] >= quiero: break
            if zona: break
            hay = mejor[0][0] if mejor else 0; mitad = math.ceil(quiero / 2)
            if rad == 450 and hay < mitad:      # cerca no cabe ni la mitad: antes de poner una mina de un taladro se mira si hay otra veta más lejos
                if (h := self._huecos(item, V, d["r"], quiero, mitad - 1)): return h
                poco = mejor; mal_cerca = "" if mejor else "nido" if junto else "sitio"; continue
            if poco and hay < mitad: mejor = poco; hay = poco[0][0]
            if (h := self._huecos(item, V, d["r"], quiero, hay)): return h
            if mejor: break
        if zona: zona.comprueba(mejor[0][1] if mejor else None, 250)
        if not V: raise NoSePuede(f"no {item} seen in the explored map")
        if not mejor:
            if (mal_cerca or ("nido" if junto else "sitio")) == "nido": raise NoSePuede(f"the free {item} ore that is known is less than 40 tiles from an enemy nest: a mine there would be attacked at once")
            raise NoSePuede(f"no free row over the {item} ore: other buildings are in the way or it is mixed with another ore." + self._reparto(item, V)[:-1])
        _, D, x0, y, fin, de_pie = mejor; ult = max(q[0] for q in D) + 3
        ents = [{"name": T, "x": x + 1.5, "y": yy + 1.5, "dir": dr} for x, yy, dr in D] + [{"name": cinta, "x": x + .5, "y": y + .5, "dir": E} for x in range(x0, fin + 1)] + [{"name": "small-electric-pole", "x": x0 + j + .5, "y": y - .5, "dir": 0} for j in range(-1, fin - x0, 7) if x0 + j <= ult + 1]
        if junta:
            U = cinta.replace("transport-belt", "underground-belt"); K = (ult - x0) // 3; H = range(4, 3 * K, 6)      # el segundo taladro de cada par descarga en la boca de entrada; tras dos casillas enterradas, el siguiente en la de salida
            linea = {x: (cinta, None) for x in range(x0, fin + 1)}
            for h in H: linea[x0 + h] = (U, "input"); linea[x0 + h + 3] = (U, "output"); linea.pop(x0 + h + 1); linea.pop(x0 + h + 2)
            ents = [e for e in ents if e["name"] == T] + [{"name": a, "x": x + .5, "y": y + .5, "dir": E, **({"boca": b} if b else {})} for x, (a, b) in sorted(linea.items())] + [{"name": "small-electric-pole", "x": x0 + h + .5, "y": y + .5, "dir": 0} for h in (-1, *(h + 1 for h in H))]
        sal = [fin, y]
        if de_pie:      # se gira todo, y la última cinta tuerce al este: por ahí salen todas las construcciones
            for e in ents: e["x"], e["y"] = e["y"], e["x"]; e["dir"] = {S: E, N: O, E: S}[e["dir"]] if e["name"] != "small-electric-pole" else 0
            sal = [y, fin]; next(e for e in ents if e["name"] == cinta and (e["x"], e["y"]) == (y + .5, fin + .5))["dir"] = E
        g = self.construye(ents); r = sum(min(tope / 2, sum(q[2] == k for q in D) * d["r"]) for k in (S, N)); n = self.nueva(clase="mine", item=item, por_min=round(r), sale={"c": sal, "tipo": cinta}, caja=self._caja_de(ents), piezas=self._lista(ents))
        ya_luz = self._ya_con_luz(n)
        if ya_luz: self.F[n]["conectado"].append("power"); self.guarda()
        c = self.F[n]["caja"]; dist = math.dist(((c[0] + c[2]) / 2, (c[1] + c[3]) / 2), (cx, cy)); lejos = f" ({dist:.0f} tiles from the base{'' if dist <= 450 or not mal_cerca and not poco else ', because there is no room for a mine of that size nearer; train is an alternative to a belt that long'})" if dist > 150 else ""
        return f"PLACED: {n} is a mine of {item} with {len(D)} electric drills {self.donde(n, zona)}{lejos}: up to {r:.0f}/min{', and it already has power' if ya_luz else ' once it has power'}" + (f" (fewer than the {por_min:g}/min you asked: that is what fits in the best free row or belt; call mine again to add another row, if there is room)" if r < por_min * .98 else "") + ("" if r >= por_min * .98 else "." + self._reparto(item, V)[:-1]) + f". Its belt ends at ({sal[0]},{sal[1]}); use connect to take the {item} to a factory. {self.texto_reserva(next(iter(self.reservas().get(n, {}).values()), []))}.", g

    def _no_vistos(self, caja):
        """Casillas dentro de 'caja' que caen en bloques aún sin explorar."""
        x0, y0, x1, y1 = caja
        nc = self.J('local todo=remote.call("companero_ia","explorado") local s,f=game.surfaces.nauvis,game.forces.player local o={} for a=%d,%d do for b=%d,%d do local c={a,b} if not (f.is_chunk_charted(s,c) or (todo and s.is_chunk_generated(c))) then o[#o+1]={a,b} end end end rcon.print(helpers.table_to_json(o))' % (x0 // 32, x1 // 32, y0 // 32, y1 // 32))
        return {(x, y) for a, b in (nc if isinstance(nc, list) else ()) for x in range(max(x0, a * 32), min(x1 + 1, a * 32 + 32)) for y in range(max(y0, b * 32), min(y1 + 1, b * 32 + 32))}
    def _protege_zona(self, M, nidos, mineral=False):
        x0, y0, x1, y1 = M.limites; mal = self._no_vistos(M.limites)
        if mineral: mal |= M.mineral
        for a, b in nidos:
            mal.update((x, y) for x in range(max(x0, math.floor(a - 40)), min(x1, math.ceil(a + 40)) + 1) for y in range(max(y0, math.floor(b - 40)), min(y1, math.ceil(b + 40)) + 1) if distancia_caja((a, b), (x, y, x + 1, y + 1)) < 40)
        M.fijo |= mal; M.lleno |= mal
    def _bombas_en(self, cerca, r1, r0=0, lim=12, paso=14, todas=False):
        """Orillas seguras donde cabe una bomba en el anillo (r0, r1]: ([[x, y, dir, [zx, zy]]], orillas_junto_a_nido)."""
        r = self.J('''local todo=remote.call("companero_ia","explorado") local s,f=game.surfaces.nauvis,game.forces.player local cx,cy,r0,r1,lim,paso=%d,%d,%d,%d,%d,%d local todas=%s
         local en={} for _,e in pairs(s.find_entities_filtered{type={"unit-spawner","turret"},force="enemy",position={cx,cy},radius=r1+50}) do if todo or f.is_chunk_charted(s,{math.floor(e.position.x/32),math.floor(e.position.y/32)}) then en[#en+1]={e.position.x,e.position.y} end end
         local function vis(x,y) local c={math.floor(x/32),math.floor(y/32)} return f.is_chunk_charted(s,c) or (todo and s.is_chunk_generated(c)) end
         local function seg(x,y) if todas then return s.count_entities_filtered{type={"unit-spawner","turret"},force="enemy",position={x,y},radius=40,limit=1}==0 end for _,q in pairs(en) do if (x-q[1])^2+(y-q[2])^2<1600 then return false end end return true end
         local b,r02={},r0*r0
         local function orilla(l) local w={} for _,t in ipairs(l) do w[t.position.x..","..t.position.y]=true end
          for _,t in ipairs(l) do local tx,ty=t.position.x,t.position.y local d2=(tx-cx)^2+(ty-cy)^2 if (r0==0 or d2>r02) and vis(tx,ty) and (not w[(tx+1)..","..ty] or not w[(tx-1)..","..ty] or not w[tx..","..(ty+1)] or not w[tx..","..(ty-1)]) then b[#b+1]={tx,ty,d2} end end end
         if todas then
          for c in s.get_chunks() do if todo or f.is_chunk_charted(s,{c.x,c.y}) then local x,y=c.x*32,c.y*32 orilla(s.find_tiles_filtered{area={{x,y},{x+32,y+32}},collision_mask="water_tile"}) end end
         else orilla(s.find_tiles_filtered{position={cx,cy},radius=r1,collision_mask="water_tile"}) end
         table.sort(b,function(a,c) return a[3]<c[3] end) local o,ni,rejilla={},{},{}
         local function celda(x,y) return x..","..y end
         for _,t in ipairs(b) do if not todas and #o>=lim then break end local x,y=t[1]+.5,t[2]+.5 local lejos=true if not todas then for _,q in pairs(o) do if math.abs(q[1]-x)+math.abs(q[2]-y)<paso then lejos=false break end end end
          if todas then for i=-1,1 do for j=-1,1 do for _,q in pairs(rejilla[celda(math.floor(x/paso)+i,math.floor(y/paso)+j)] or {}) do if math.abs(q[1]-x)+math.abs(q[2]-y)<paso then lejos=false break end end end end end
          if lejos then local mal_n=false for _,q in pairs{{0,1},{-1,0},{0,-1},{1,0}} do local p={x+q[1],y+q[2]}
           if lejos and vis(p[1],p[2]) and not s.get_tile(p[1],p[2]).collides_with("water_tile") then
            if not seg(p[1],p[2]) then mal_n=true else for d=0,12,4 do
             if lejos and s.can_place_entity{name="offshore-pump",position=p,direction=d,force=f,build_check_type=defines.build_check_type.manual_ghost,forced=true} and s.count_entities_filtered{position=p,radius=.9,type="cliff",limit=1}==0 then
              local e=s.create_entity{name="offshore-pump",position=p,direction=d,force=f} if e then local k=e.get_fluid_box_pipe_connections(1)[1] if k then local c=k.target_position
               if vis(c.x,c.y) and s.can_place_entity{name="pipe",position=c,force=f,build_check_type=defines.build_check_type.manual_ghost,forced=true} and s.count_entities_filtered{position=c,radius=.6,type="cliff",limit=1}==0 then lejos=false o[#o+1]={e.position.x,e.position.y,d,{math.floor(c.x),math.floor(c.y)}} if todas then local k=celda(math.floor(o[#o][1]/paso),math.floor(o[#o][2]/paso)) rejilla[k]=rejilla[k] or {} table.insert(rejilla[k],o[#o]) end end end e.destroy() end end end end end end
           if lejos and mal_n and #ni<10 then local ok=true for _,q in pairs(ni) do if math.abs(q[1]-x)+math.abs(q[2]-y)<paso then ok=false break end end if ok then ni[#ni+1]={x,y} end end end end
         rcon.print(helpers.table_to_json{o=o,nido=#ni})''' % (int(cerca[0]), int(cerca[1]), r0, r1, lim, paso, str(todas).lower()))
        return (r["o"] if isinstance(r, dict) and isinstance(r.get("o"), list) else []), (r.get("nido", 0) if isinstance(r, dict) else 0)
    def _tubo_agua(self, sh, c, obra, bbox_dest, tope, M=None, limite=15000):
        """Bomba de agua en 'sh' y tubería hasta 'c', cortada con bombas si supera 'tope'. Devuelve (piezas, n_bombas, atrapada)."""
        sx, sy, sd, z = sh; z = tuple(z)
        if M is None:
            bx = self._caja(z, c, (bbox_dest[0], bbox_dest[1]), (bbox_dest[2], bbox_dest[3]), m=30)
            M = self.mapa(bx); M.lleno |= self._no_vistos(bx)
        M2 = Mapa.__new__(Mapa)
        M2.__dict__ = {**M.__dict__, "ents": [], "lleno": set(M.lleno) | (M.puertos - set(M.tubos)), "tubos": {k: ("water_old" if v == "water" else v) for k, v in M.tubos.items()}, "tubo_bajo": set(M.tubo_bajo)}
        for e in obra: M2.lleno.update(self._ocupa(e))
        M2.lleno |= {(math.floor(e["x"]), math.floor(e["y"]) - 3) for e in obra if e["name"] == "steam-engine"}
        M2.lleno |= {(c[0] - i, c[1] + 2) for i in range(2, 6)}      # paso libre delante de la cinta de carbón
        if z != c and (z in M2.lleno or any((v := M2.tubos.get((z[0] + ax, z[1] + ay))) is not None and v != "water_old" for ax, ay in PASO.values())): return None, 0, True
        bbox_ori = (min(math.floor(sx), z[0]), min(math.floor(sy), z[1]), max(math.floor(sx) + 1, z[0] + 1), max(math.floor(sy) + 1, z[1] + 1))
        for ax, ay in PASO.values():
            nb = (z[0] + ax, z[1] + ay)
            if M2.tubos.get(nb) == "water_old": bbox_ori = self._une_cajas(bbox_ori, self._caja_red(nb))
        if z == c:
            if self._ext_caja(self._une_cajas(bbox_ori, bbox_dest)) <= tope: return [{"name": "offshore-pump", "x": sx, "y": sy, "dir": sd}], 0, False
            return None, 0, False
        M2.lleno |= {(math.floor(sx), math.floor(sy))} - {z}; M2.tubos[z] = M2.tubos[c] = "water"; M2.lleno.add(z)
        lleno0, tubos0 = set(M2.lleno), dict(M2.tubos)
        try: M2.tubo("water", {z}, {c}, "water", limite=limite)
        except NoSeUne: return None, 0, getattr(M2, "pasos", limite) < 250
        ents_t, nb = self._corta_tubo(M2, M2.trazo, "water", lleno0, tubos0, bbox_ori, bbox_dest, tope)
        return [{"name": "offshore-pump", "x": sx, "y": sy, "dir": sd}, {"name": "pipe", "x": z[0] + .5, "y": z[1] + .5, "dir": 0}] + ents_t, nb, False
    def _bombas(self, cerca):
        """Orillas donde cabe una bomba: [x, y, dirección, casilla del tubo], de cerca a lejos."""
        for radio in (70, 160, 320):
            t = self.J('''local todo=remote.call("companero_ia","explorado") local s,f=game.surfaces.nauvis,game.forces.player local cx,cy=%d,%d local l=s.find_tiles_filtered{position={cx,cy},radius=%d,collision_mask="water_tile"} table.sort(l,function(a,b) return (a.position.x-cx)^2+(a.position.y-cy)^2<(b.position.x-cx)^2+(b.position.y-cy)^2 end) local o={}
             for _,t in ipairs(l) do if #o>=10 then break end local x,y=t.position.x+.5,t.position.y+.5 local lejos=true for _,q in pairs(o) do if math.abs(q[1]-x)+math.abs(q[2]-y)<14 then lejos=false end end
              if lejos and (todo or f.is_chunk_charted(s,{math.floor(x/32),math.floor(y/32)})) then for _,q in pairs{{0,1},{-1,0},{0,-1},{1,0}} do for d=0,12,4 do local p={x+q[1],y+q[2]}
               if lejos and not s.get_tile(p[1],p[2]).collides_with("water_tile") and s.can_place_entity{name="offshore-pump",position=p,direction=d,force=f,build_check_type=defines.build_check_type.manual} then
                local e=s.create_entity{name="offshore-pump",position=p,direction=d,force=f} if e then local k=e.get_fluid_box_pipe_connections(1)[1] if k then local c=k.target_position if s.can_place_entity{name="pipe",position=c,force=f} then lejos=false o[#o+1]={e.position.x,e.position.y,d,{math.floor(c.x),math.floor(c.y)}} end end e.destroy() end end end end end end
             rcon.print(helpers.table_to_json(o))''' % (*cerca, radio))
            if isinstance(t, list) and t: return t
        raise NoSePuede("no shore for a water pump in the explored map near there")
    def _agua(self, c, obra=()):
        """Bomba nueva y tubo hasta la casilla c, donde ya hay (o habrá) un tubo."""
        for x, y, d, z in self._bombas(c):
            z = tuple(z); M = self.mapa(self._caja(c, z, m=30)); M.lleno |= M.puertos - set(M.tubos)
            for e in obra: M.pon(dict(e), self._ocupa(e))
            # la boca libre de cada máquina de vapor: un tubo de agua ahí mezcla agua y vapor, y el juego bloquea la tubería entera
            M.lleno |= {(math.floor(e["x"]), math.floor(e["y"]) - 3) for e in obra if e["name"] == "steam-engine"}
            n0 = len(M.ents)
            if z in M.lleno: continue
            M.lleno |= {(math.floor(x) + i, math.floor(y) + j) for i in (-1, 0, 1) for j in (-1, 0, 1)} - {z}; M.tubos[z] = M.tubos[c] = "water"; M.lleno.add(z)
            try: M.tubo("water", {z}, {c}, "water")
            except NoSeUne: continue
            return [{"name": "offshore-pump", "x": x, "y": y, "dir": d}, {"name": "pipe", "x": z[0] + .5, "y": z[1] + .5, "dir": 0}] + M.ents[n0:]
        raise NoSePuede("no free path for a water pipe from the shore")
    TAM = {"boiler": (3, 2), "steam-engine": (3, 5), "lab": (3, 3), "electric-mining-drill": (3, 3), "pumpjack": (3, 3)}
    def _ocupa(self, e):
        w, h = self.TAM.get(e["name"], (1, 1)); return [(math.floor(e["x"] - w / 2 + a + 1e-6), math.floor(e["y"] - h / 2 + b + 1e-6)) for a in range(w) for b in range(h)]

    def _solar(self, mw, zona_obra=None):
        """Parque solar de al menos 'mw' de media (0.042 MW/panel), con acumuladores (0.84/panel) si se pueden pagar."""
        R = self.C.d["recetas"]; T = self.mod("materiales"); T = T if isinstance(T, dict) else {}
        n_pan = max(1, math.ceil(mw / 0.042 - 1e-9)); c_pan = math.ceil(n_pan / 4)
        if not R.get("solar-panel", {}).get("ok") and T.get("solar-panel", 0) < 1:
            raise NoSePuede("solar-panel is not researched yet" + self._bloqueado("solar-panel"))
        n_acc_q = math.ceil(n_pan * 0.84 - 1e-9); c_acc_q = math.ceil(n_acc_q / 6)
        p0 = self.poste(); polos = [p0] + [p for p in POSTES if p[0] != p0[0] and (T.get(p[0], 0) > 0 or R.get(p[0], {}).get("ok"))]
        p_nom, n_acc, sin_acc, err_p = None, 0, "", None
        for nom, cable, zona in polos:
            if cable < 7 or zona < 2.5: continue
            try: self.paga({"solar-panel": n_pan, "accumulator": n_acc_q, nom: c_pan + c_acc_q}); p_nom, n_acc = nom, n_acc_q; break
            except NoSePuede:
                try:
                    self.paga({"solar-panel": n_pan, nom: c_pan}); p_nom, n_acc = nom, 0
                    sin_acc = "accumulator is not researched" if not R.get("accumulator", {}).get("ok") and T.get("accumulator", 0) < n_acc_q else "not enough materials or hand-crafting time for accumulators"
                    break
                except NoSePuede as ep: err_p = err_p or ep
        if not p_nom:
            falta_p = max(0, n_pan - T.get("solar-panel", 0))
            pref = f"need {n_pan} solar-panel for {mw:g} MW average (have {T.get('solar-panel', 0)}, missing {falta_p}): " if falta_p else ""
            raise NoSePuede(pref + str(err_p or "no suitable electric pole is available"))
        c_acc = math.ceil(n_acc / 6) if n_acc else 0; tot = c_pan + c_acc; CW, CH, MG = 7, 6, 4; cx, cy = self.centro(); en = self._enemigos(); res = set()
        for f in self.F.values():
            for r_ in f.get("reserva", []): res.update(map(tuple, r_))
            for b in f.get("bocas", ()):
                if not set(b["items"]) & set(f["conectado"]): res |= {(b["c"][0] - PASO[b["d"]][0] * i, b["c"][1] - PASO[b["d"]][1] * i) for i in range(3)}
            for e in f["entra"]:
                x_, y_ = e["c"]
                if "d" in e:
                    u, v = PASO[e["d"]]
                    if not set(e["lados"].values()) & set(f["conectado"]): res |= {(x_ - i * u, y_ - i * v) for i in range(1, 4)}
                elif not e["mezcla"]: res |= {(x_ - i, y_) for i in range(1, 5)}
                else:
                    for k_, v_ in e["lados"].items():
                        if v_ not in f["conectado"]: s_ = -1 if k_ == "1" else 1; res |= {(e["mezcla"][0], e["mezcla"][1] + s_), (e["mezcla"][0], e["mezcla"][1] + 2 * s_)}
            if f["sale"] and f["sale"].get("tipo") != "pipe" and not f.get("destino") and "labs" not in f["conectado"]:
                dx_, dy_ = PASO[f["sale"].get("d", E)]; res |= {(f["sale"]["c"][0] + dx_ * i, f["sale"]["c"][1] + dy_ * i) for i in (1, 2)}
        def poda(B):
            B = sorted((b for b in dict.fromkeys(B) if b[2] - b[0] >= CW and b[3] - b[1] >= CH), key=lambda b: -(b[2] - b[0]) * (b[3] - b[1])); out = []
            for b in B:
                if not any(a[0] <= b[0] and a[1] <= b[1] and a[2] >= b[2] and a[3] >= b[3] for a in out): out.append(b)
            return out
        def corta(B, x0, y0, x1, y1):
            out = []
            for a0, b0, a1, b1 in B:
                if a1 <= x0 or a0 >= x1 or b1 <= y0 or b0 >= y1: out.append((a0, b0, a1, b1)); continue
                if a0 < x0: out.append((a0, b0, x0, b1))
                if a1 > x1: out.append((x1, b0, a1, b1))
                if b0 < y0: out.append((a0, b0, a1, y0))
                if b1 > y1: out.append((a0, y1, a1, b1))
            return poda(out)
        def segura(bx):
            B = [bx]
            for ex, ey, *_ in en:
                if ex + 41 <= bx[0] or ex - 41 >= bx[2] or ey + 41 <= bx[1] or ey - 41 >= bx[3]: continue
                nuevo = []
                for a0, b0, a1, b1 in B:
                    if math.hypot(max(a0 - ex, 0, ex - a1), max(b0 - ey, 0, ey - b1)) >= 40: nuevo.append((a0, b0, a1, b1))
                    else:
                        for q in ((a0, b0, math.floor(ex - 40.5), b1), (math.ceil(ex + 40.5), b0, a1, b1), (a0, b0, a1, math.floor(ey - 40.5)), (a0, math.ceil(ey + 40.5), a1, b1)):
                            if q[2] - q[0] >= CW and q[3] - q[1] >= CH: nuevo.append(q)
                B = poda(nuevo)
                if not B: break
            return B
        formas = lambda n: [(c_, r_) for c_ in range(1, n + 1) if (c_ - 1) * (r_ := math.ceil(n / c_)) < n]
        def piezas(picked):
            celdas = [(X + c_ * CW, Y + r_ * CH) for X, Y, mc, mr, k in picked for idx, (r_, c_) in enumerate((r_, c_) for r_ in range(mr) for c_ in range(mc)) if idx < k]
            ents = []; qp, qa = n_pan, n_acc
            for ox, oy in celdas:
                ents.append({"name": p_nom, "x": ox + 3.5, "y": oy + 3.5, "dir": 0})
                if qp > 0:
                    for dx, dy in ((1.5, 1.5), (5.5, 1.5), (1.5, 4.5), (5.5, 4.5))[:min(4, qp)]: ents.append({"name": "solar-panel", "x": ox + dx, "y": oy + dy, "dir": 0})
                    qp -= min(4, qp)
                elif qa > 0:
                    for dx, dy in ((2, 1), (5, 1), (2, 3), (5, 3), (2, 5), (5, 5))[:min(6, qa)]: ents.append({"name": "accumulator", "x": ox + dx, "y": oy + dy, "dir": 0})
                    qa -= min(6, qa)
            return ents
        def verifica(X, Y, w, h_):
            if any(X <= rx < X + w and Y <= ry < Y + h_ for rx, ry in res): return False
            caja = (X - 2, Y - 2, X + w + 2, Y + h_ + 2)
            M = self.mapa(caja, huella_mineral=True) if zona_obra else self.mapa(caja)
            if zona_obra: self._protege_zona(M, [e[:2] for e in en])
            return not any((x_, y_) in M.lleno or (x_, y_) in M.mineral for x_ in range(X, X + w) for y_ in range(Y, Y + h_))
        def mejor_uno(B, n):
            cand = []
            for c_, r_ in formas(n):
                w, h_ = c_ * CW, r_ * CH
                for a0, b0, a1, b1 in B:
                    if a1 - a0 < w or b1 - b0 < h_: continue
                    X = min(max(round(cx - w / 2), a0), a1 - w); Y = min(max(round(cy - h_ / 2), b0), b1 - h_)
                    if any(X <= rx < X + w and Y <= ry < Y + h_ for rx, ry in res): continue
                    cand.append((math.hypot(X + w / 2 - cx, Y + h_ / 2 - cy), abs(w - h_) * .05, X, Y, c_, r_))
            cand.sort(); vistos = set()
            for d_, _, X, Y, c_, r_ in cand[:16]:
                if (X, Y, c_, r_) in vistos: continue
                vistos.add((X, Y, c_, r_))
                if verifica(X, Y, c_ * CW, r_ * CH): return d_, (X, Y, c_, r_, n)
            return None
        anillos = [
            [(cx, cy)],
            [(cx + i * 120, cy + j * 120) for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j],
            [(cx + i * 120, cy + j * 120) for i in range(-2, 3) for j in range(-2, 3) if max(abs(i), abs(j)) == 2 and abs(i) + abs(j) <= 3],
            [(cx + i * 120, cy + j * 120) for i in range(-3, 4) for j in range(-3, 4) if max(abs(i), abs(j)) == 3 and abs(i) + abs(j) <= 4 or abs(i) == 2 and abs(j) == 2],
        ]
        cajas, elegido, lejano = [], None, None
        if zona_obra:
            vistos = self._trozos_vistos()
            if not vistos: zona_obra.comprueba()
            xs, ys = zip(*vistos); ancho_visto = (max(xs) - min(xs) + 1) * 32; alto_visto = (max(ys) - min(ys) + 1) * 32
            for mc, mr in sorted(formas(tot), key=lambda q: abs(q[0] * CW - q[1] * CH)):
                w, h = mc * CW, mr * CH
                if w + 2 * MG > ancho_visto or h + 2 * MG > alto_visto: continue
                caja = self._caja_de(piezas([(0, 0, mc, mr, tot)]))
                u = next(self.sitios_cerca(zona_obra, (-MG, -MG, w + MG, h + MG), caja, vistos=vistos), None)
                if u is None: continue
                dist, X, Y = u
                if lejano is None or dist < lejano: lejano = dist
                if dist <= 150 and (not elegido or dist < elegido[0]): elegido = dist, (X, Y, mc, mr, tot)
                if dist == 0: break
        if zona_obra and not elegido:
            px, py = map(round, zona_obra.punto)
            anillos = [[(px + i * 120, py + j * 120) for i in (-1, 0, 1) for j in (-1, 0, 1)]] if any(abs(x * 32 - px) <= 240 and abs(y * 32 - py) <= 240 for x, y in vistos) else []
            cx, cy = zona_obra.punto; en = self._enemigos(solo_vistos=False)
        for idx, pts in enumerate(anillos if not elegido else ()):
            pts.sort(key=lambda p: math.hypot(p[0] - cx, p[1] - cy))
            for px, py in pts:
                for z in self.T.zona(px, py, 80)[1]["huecos"] or []:
                    bx = (z["x"] + MG, z["y"] + MG, z["x"] + z["ancho"] - MG, z["y"] + z["alto"] - MG)
                    if bx[2] - bx[0] >= CW and bx[3] - bx[1] >= CH: cajas += segura(bx)
            cajas = poda(cajas)
            if not zona_obra and (u := mejor_uno(cajas, tot)):
                if not elegido or u[0] < elegido[0]: elegido = u
                if elegido[0] <= (idx + 1) * 120 - 80: break
        picked = [elegido[1]] if elegido else []
        if not picked:
            rem, cur = tot, list(cajas)
            while rem > 0 and cur:
                if not zona_obra and (u := mejor_uno(cur, rem)): picked.append(u[1]); rem = 0; break
                opc = []
                for a0, b0, a1, b1 in cur:
                    mc, mr = (a1 - a0) // CW, (b1 - b0) // CH; k = min(rem, mc * mr)
                    if k < 1: continue
                    if zona_obra:
                        mc = min(mc, k); mr = math.ceil(k / mc)
                    w, h_ = mc * CW, mr * CH; X = min(max(round(cx - w / 2), a0), a1 - w); Y = min(max(round(cy - h_ / 2), b0), b1 - h_)
                    if zona_obra and zona_obra.borde:
                        eje, lado = zona_obra.borde
                        if eje == 0: X = max(X, math.ceil(cx) + 2) if lado > 0 else min(X, math.floor(cx) - w - 2)
                        else: Y = max(Y, math.ceil(cy) + 2) if lado > 0 else min(Y, math.floor(cy) - h_ - 2)
                    if zona_obra and (not (a0 <= X <= a1 - w and b0 <= Y <= b1 - h_) or distancia_caja(zona_obra.punto, (X, Y, X + w, Y + h_)) > 150): continue
                    opc.append((math.hypot(X + w / 2 - cx, Y + h_ / 2 - cy) / (k ** .5), -k, X, Y, mc, mr, k, (a0, b0, a1, b1)))
                opc.sort(); puesto = False
                for _, _, X, Y, mc, mr, k, bx in opc[:12]:
                    w, h_ = mc * CW, mr * CH
                    if verifica(X, Y, w, h_):
                        picked.append((X, Y, mc, mr, k)); rem -= k; cur = corta(cur, X - MG, Y - MG, X + w + MG, Y + h_ + MG); puesto = True; break
                    cur = [b for b in cur if b != bx]
                if not puesto: break
            if rem > 0:
                if zona_obra: zona_obra.comprueba(lejano)
                raise NoSePuede(f"no free ground near the base (away from ore and enemy nests) for {n_pan} solar panels" + (f" and {n_acc} accumulators" if n_acc else "") + f" ({tot} cells of 7x6 tiles; only {tot - rem} cells fit)")
        ents = piezas(picked)
        if zona_obra:
            caja = self._caja_de(ents); zona_obra.comprueba(distancia_caja(zona_obra.punto, caja))
            if not zona_obra.admite(caja): zona_obra.comprueba()
        g = self.construye(ents); mw_real = round(n_pan * 0.042, 2); mw_pico = round(n_pan * 0.06, 2); n_pol = tot
        n = self.nueva(clase="power", item="electricity", solar=True, por_min=mw_real, conectado=[], caja=self._caja_de(ents), piezas=self._lista(ents))
        partes = f" in {len(picked)} separate blocks" if len(picked) > 1 else ""
        if n_acc: txt = f"PLACED: {n} is a solar power plant of {mw_real:g} MW average ({mw_pico:g} MW at midday) {self.donde(n, zona_obra)}{partes}: {n_pan} solar panels and {n_acc} accumulators ({n_acc * 5} MJ to carry the average through the night), with {n_pol} {p_nom}. Needs no fuel or water. Use power on {n} to join it to the base electric network."
        else: txt = f"PLACED: {n} is a solar power plant of {mw_real:g} MW average ({mw_pico:g} MW at midday) {self.donde(n, zona_obra)}{partes}: {n_pan} solar panels and 0 accumulators ({sin_acc}), with {n_pol} {p_nom}. Needs no fuel or water, but without accumulators it gives nothing at night, so steam has to cover it. Use power on {n} to join it to the base electric network."
        return txt, g

    @staticmethod
    def _ents_vapor(X, Y, k):
        ents, fin = [], X
        for j in range(k):
            a = X + 1 + (j // 2) * 7 + (j % 2) * 3; fin = a + 3
            ents += [{"name": "steam-engine", "x": a + 1.5, "y": Y + 3.5, "dir": N}, {"name": "steam-engine", "x": a + 1.5, "y": Y + 8.5, "dir": N}, {"name": "boiler", "x": a + 1.5, "y": Y + 12, "dir": N}, {"name": "burner-inserter", "x": a + 1.5, "y": Y + 13.5, "dir": S}]
            if j % 2 and j < k - 1: ents.append({"name": "pipe", "x": a + 3.5, "y": Y + 12.5, "dir": 0})
            if j % 2 or j == k - 1: ents.append({"name": "small-electric-pole", "x": a + 3.5, "y": Y + 5.5, "dir": 0})
        ents += [{"name": "small-electric-pole", "x": X + .5, "y": Y + 5.5, "dir": 0}, {"name": "pipe", "x": X + .5, "y": Y + 12.5, "dir": 0}] + [{"name": "transport-belt", "x": a + .5, "y": Y + 14.5, "dir": E} for a in range(X - 1, fin)]
        return ents, fin
    @staticmethod
    def _plano_refineria(R, poste, hueco=0):
        """Diseño relativo de un complejo de R refinerías avanzadas (1..6) con craqueo, 3 tanques, 2 bombas con circuito y postes."""
        n_pes, n_lig = math.ceil(R / 4), math.ceil(0.85 * R)
        x_ref = [i * 7 for i in range(R)]; x_hp = [j * 5 for j in range(n_pes)]; x_l0 = x_hp[-1] + 8 + hueco; x_lp = [x_l0 + j * 5 for j in range(n_lig)]
        x_th, x_tl, x_tg = 0, x_l0, max(x_l0 + 8, x_lp[-1]); x_ph, x_pl = x_th - 1, x_tl - 1
        x_left, x_right, y_top, y_bot = -6, max(x_ref[-1] + 5, x_tg + 4, x_lp[-1] + 4), -35, 8
        P = Plano(); P.limites = (x_left, y_top, x_right, y_bot); red = {}; E = []
        def cuerpo(cx, cy, w, h): P.lleno.update((x, y) for x in range(cx - w // 2, cx - w // 2 + w) for y in range(cy - h // 2, cy - h // 2 + h))
        def boca(x, y, r):
            if r is None: P.lleno.add((x, y)); return
            if (x, y) not in red.setdefault(r, []): red[r].append((x, y))
        def pone(n, x, y, d=0, rec=None, par=0):
            e = {"name": n, "x": x + (0 if par == 1 else .5), "y": y + (0 if par == 2 else .5), "dir": d}
            if rec: e["recipe"] = rec
            E.append(e)
        for x in x_ref:
            pone("oil-refinery", x, 0, 0, "advanced-oil-processing"); cuerpo(x, 0, 5, 5)
            for a, b, r in ((-1, 3, "W"), (1, 3, "C"), (-2, -3, "H"), (0, -3, "L"), (2, -3, "G")): boca(x + a, b, r)
        for x in x_hp:
            pone("chemical-plant", x, -28, 8, "heavy-oil-cracking"); cuerpo(x, -28, 3, 3)
            for a, b, r in ((1, 2, "W"), (-1, 2, "H2"), (1, -2, "L"), (-1, -2, "L")): boca(x + a, -28 + b, r)
        for x in x_lp:
            pone("chemical-plant", x, -28, 8, "light-oil-cracking"); cuerpo(x, -28, 3, 3)
            for a, b, r in ((1, 2, "W"), (-1, 2, "L2"), (1, -2, "G"), (-1, -2, "G")): boca(x + a, -28 + b, r)
        pone("storage-tank", x_th, -14); cuerpo(x_th, -14, 3, 3)
        boca(x_th - 1, -16, "H"); boca(x_th + 1, -12, "H"); boca(x_th - 2, -15, "H"); boca(x_th + 2, -13, None)
        pone("storage-tank", x_tl, -14); cuerpo(x_tl, -14, 3, 3)
        boca(x_tl - 1, -16, "L"); boca(x_tl + 1, -12, "L"); boca(x_tl + 2, -13, None); boca(x_tl - 2, -15, None)
        pone("storage-tank", x_tg, -14); cuerpo(x_tg, -14, 3, 3)
        boca(x_tg - 1, -16, "G"); boca(x_tg + 1, -12, "G"); boca(x_tg + 2, -13, "G"); boca(x_tg - 2, -15, None)
        for x, r in ((x_ph, "H"), (x_pl, "L")):
            pone("pump", x, -20, 0, None, par=2); P.lleno |= {(x, -21), (x, -20)}; boca(x, -19, r); boca(x, -22, r + "2")
        p_w, p_c, p_h, p_l, p_g = (-4, y_bot), (4, y_bot), (x_left, -15), (1, y_top), (x_right, -13)
        for p, r, lado in ((p_w, "W", ((-1, 0), (1, 0))), (p_c, "C", ((-1, 0), (1, 0))), (p_h, "H", ((0, -1), (0, 1))), (p_l, "L", ((-1, 0), (1, 0))), (p_g, "G", ((0, -1), (0, 1)))):
            boca(p[0], p[1], r)
            for ax, ay in lado: P.lleno.add((p[0] + ax, p[1] + ay))
        p_ref = [(x + 3, 0) for x in x_ref]; p_esp = [(3, -7), (3, -14), (1, -20), (2, -24)]
        p_cra = [(x + 2, -28) for x in x_hp] + [(x_hp[-1] + 5, -28)] + [(x + 2, -28) for x in x_lp]
        p_bl = [(x_l0 + 2, -24), (x_l0 + 1, -20)]
        for px, py in p_ref + p_esp + p_cra + p_bl: pone(poste, px, py); P.lleno.add((px, py))
        cables_p = [[a[0] + .5, a[1] + .5, b[0] + .5, b[1] + .5] for L_ in (p_ref, [p_ref[0], *p_esp, p_cra[0]], p_cra, [(x_l0 + 2, -28), *p_bl]) for a, b in zip(L_, L_[1:])]
        for r, L in red.items():
            for c in L: P.tubos[c] = r; P.lleno.add(c)
        hubs = {"H": {(x_th - 1, -16), (x_th + 1, -12), (x_th - 2, -15)}, "L": {(x_tl - 1, -16), (x_tl + 1, -12)}, "G": {(x_tg - 1, -16), (x_tg + 1, -12), (x_tg + 2, -13)}}
        for r in ("H2", "L2", "H", "L", "G", "C", "W"):
            L = red[r]; junto = set(hubs.get(r, (L[0],))); pend = [c for c in L if c not in junto]
            while pend:
                c = min(pend, key=lambda q: min(abs(q[0] - a) + abs(q[1] - b) for a, b in junto)); pend.remove(c); n0 = len(P.ents)
                P.tubo(r, junto, {c}, r); junto |= {(math.floor(e["x"]), math.floor(e["y"])) for e in P.ents[n0:] if e["name"] == "pipe"} | {c}
        tub = [{"name": "pipe", "x": c[0] + .5, "y": c[1] + .5, "dir": 0} for L in red.values() for c in L] + [{"name": e["name"], "x": e["x"], "y": e["y"], "dir": e["dir"]} for e in P.ents]
        info = {
            "n_pes": n_pes, "n_lig": n_lig, "cables_p": cables_p,
            "fluidos": [{"c": list(p_w), "fluido": "water"}, {"c": list(p_c), "fluido": "crude-oil"}],
            "salidas": {"heavy-oil": {"c": list(p_h), "tipo": "pipe"}, "light-oil": {"c": list(p_l), "tipo": "pipe"}, "petroleum-gas": {"c": list(p_g), "tipo": "pipe"}},
            "tanques": {"heavy-oil": [x_th + .5, -13.5], "light-oil": [x_tl + .5, -13.5], "petroleum-gas": [x_tg + .5, -13.5]},
            "bombas": [{"fluido": "heavy-oil", "c": [x_ph + .5, -20.0], "tanque": [x_th + .5, -13.5]}, {"fluido": "light-oil", "c": [x_pl + .5, -20.0], "tanque": [x_tl + .5, -13.5]}],
        }
        return E + tub, x_left, y_top, x_right - x_left + 1, y_bot - y_top + 1, info
    def _cablea_refineria(self, n=None):
        """Une con cable rojo cada bomba de craqueo con su tanque y pone la condición '> 10000'."""
        L = [[*b["c"], *b["tanque"], b["fluido"]] for k, f in self.F.items() if (n is None or k == n) and f.get("refineria") for b in f["refineria"].get("bombas") or ()]
        if not L: return 0
        return int(self.L('''local s,f,w=game.surfaces.nauvis,game.forces.player,defines.wire_connector_id.circuit_red local mal=0 for _,q in pairs(helpers.json_to_table(%s)) do local b=s.find_entities_filtered{name="pump",position={q[1],q[2]},radius=.4,force=f}[1] local t=s.find_entities_filtered{name="storage-tank",position={q[3],q[4]},radius=.6,force=f}[1] if b then local c=b.get_or_create_control_behavior() c.circuit_enable_disable=true c.circuit_condition={first_signal={type="fluid",name=q[5]},comparator=">",constant=10000} if t then local u,v=b.get_wire_connector(w,true),t.get_wire_connector(w,true) if not u.is_connected_to(v) and not u.connect_to(v) then mal=mal+1 end end end end rcon.print(mal)''' % texto_lua(L)) or 0)
    def estado_refineria(self, n):
        """Niveles de los tres tanques y qué bombas de craqueo están cerradas por circuito."""
        r = self.F[n].get("refineria")
        if not r: return {}
        return self.J('''local s,f,e=game.surfaces.nauvis,game.forces.player,defines.entity_status local d=helpers.json_to_table(%s) local o={tanques={},cerradas={}} for k,p in pairs(d.tanques) do local t=s.find_entities_filtered{name="storage-tank",position=p,radius=.6,force=f}[1] if t then local q=t.get_fluid(1) local ok,cap=pcall(function() return t.fluidbox.get_capacity(1) end) cap=ok and cap or 25000 o.tanques[k]={q and q.name==k and math.floor(q.amount) or 0,math.floor(cap)} end end for _,b in pairs(d.bombas) do local p=s.find_entities_filtered{name="pump",position=b.c,radius=.4,force=f}[1] if p and (p.status==e.disabled_by_control_behavior or (o.tanques[b.fluido] and o.tanques[b.fluido][1]<=10000)) then o.cerradas[#o.cerradas+1]=b.fluido end end rcon.print(helpers.table_to_json(o))''' % texto_lua(r))
    def refineria(self, R, zona=None):
        """Complejo de refinería avanzada con craqueo, 3 tanques y 2 bombas con circuito para que no se atasque."""
        if isinstance(R, bool) or not isinstance(R, int) or not 1 <= R <= 6: raise NoSePuede("refineries must be an integer between 1 and 6")
        self.C.refresca(); R_ = self.C.d["recetas"]
        faltan = [r for r in ("oil-refinery", "chemical-plant", "storage-tank", "pump", "advanced-oil-processing", "heavy-oil-cracking", "light-oil-cracking") if not R_.get(r, {}).get("ok")]
        if faltan:
            tecs = list(dict.fromkeys(self.C.tec.get(r) for r in faltan if self.C.tec.get(r)))
            raise NoSePuede(f"cannot build a refinery yet: {', '.join(faltan)} {'are' if len(faltan) > 1 else 'is'} locked" + (f" (research {', '.join(tecs)} first)" if tecs else ""))
        nom_p, _, _ = self.poste(); plano = None
        for hueco in range(5):      # con 3 y 4 refinerías las tuberías no caben con los craqueos tan juntos
            try: plano = self._plano_refineria(R, nom_p, hueco); break
            except NoSeUne: continue
        if not plano: raise NoSePuede(f"no pipe layout was found for {R} refineries: ask for another number")
        ents0, x0_r, y0_r, w, h, info = plano
        if zona:
            a, b, c, d = self._caja_de(ents0)
            sitios = self.sitios_en_zona(zona, (-4, -4, w + 4, h + 4), (a - x0_r, b - y0_r, c - x0_r, d - y0_r))
        else:
            self._paga(self._cuesta(ents0)); sitios = self._sitios_refineria(w, h)
        ult = "could not place refinery"
        for X, Y in sitios:
            dx, dy = X - x0_r, Y - y0_r
            ents = [{**e, "x": e["x"] + dx, "y": e["y"] + dy} for e in ents0]
            try: g = self.construye(ents); break
            except NoSePuede as e:
                if "the game refuses these pieces" in str(e): ult = str(e); continue
                raise
        else: raise NoSePuede(ult)
        self._cablea([[a + dx, b + dy, c + dx, d + dy] for a, b, c, d in info["cables_p"]])
        flu = [{"c": [q["c"][0] + dx, q["c"][1] + dy], "fluido": q["fluido"]} for q in info["fluidos"]]
        sal = {k: {"c": [v["c"][0] + dx, v["c"][1] + dy], "tipo": "pipe"} for k, v in info["salidas"].items()}
        ref_d = {"R": R, "tanques": {k: [v[0] + dx, v[1] + dy] for k, v in info["tanques"].items()}, "bombas": [{"fluido": b["fluido"], "c": [b["c"][0] + dx, b["c"][1] + dy], "tanque": [b["tanque"][0] + dx, b["tanque"][1] + dy]} for b in info["bombas"]]}
        n = self.nueva(clase="factory", item="petroleum-gas", por_min=1170 * R, entra=[], fluidos=flu, sale=dict(sal["petroleum-gas"]), salidas=sal, refineria=ref_d, caja=self._caja_de(ents), piezas=self._lista(ents))
        self._cablea_refineria(n); ya_luz = self._ya_con_luz(n)
        if ya_luz: self.F[n]["conectado"].append("power"); self.guarda()
        return f"PLACED: {n} is an advanced refinery {self.donde(n, zona)} ({R} oil refineries, {info['n_pes']} heavy-oil-cracking, {info['n_lig']} light-oil-cracking, 3 storage tanks, 2 circuit-controlled pumps > 10000): up to {1170 * R}/min petroleum-gas, keeping ~10000 heavy-oil and light-oil ready for connect." + (" It already has power." if ya_luz else "") + self.espera(n), g

    def _sitios_refineria(self, w, h):
        MG = 4; aw, ah = w + 2 * MG, h + 2 * MG; cx, cy = self.centro(); en = self._enemigos()
        def poda(B):
            B = sorted((b for b in dict.fromkeys(B) if b[2] - b[0] >= aw and b[3] - b[1] >= ah), key=lambda b: -(b[2] - b[0]) * (b[3] - b[1])); out = []
            for b in B:
                if not any(a[0] <= b[0] and a[1] <= b[1] and a[2] >= b[2] and a[3] >= b[3] for a in out): out.append(b)
            return out
        def segura(bx):
            B = [bx]
            for ex, ey, *_ in en:
                if ex + 41 <= bx[0] or ex - 41 >= bx[2] or ey + 41 <= bx[1] or ey - 41 >= bx[3]: continue
                nuevo = []
                for a0, b0, a1, b1 in B:
                    if math.hypot(max(a0 + MG - ex, 0, ex - (a1 - MG)), max(b0 + MG - ey, 0, ey - (b1 - MG))) >= 40: nuevo.append((a0, b0, a1, b1))
                    else:
                        for q in ((a0, b0, math.floor(ex - 40.5) + MG, b1), (math.ceil(ex + 40.5) - MG, b0, a1, b1), (a0, b0, a1, math.floor(ey - 40.5) + MG), (a0, math.ceil(ey + 40.5) - MG, a1, b1)):
                            if q[2] - q[0] >= aw and q[3] - q[1] >= ah: nuevo.append(q)
                B = poda(nuevo)
                if not B: break
            return B
        anillos = [
            [(cx, cy)],
            [(cx + i * 120, cy + j * 120) for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j],
            [(cx + i * 120, cy + j * 120) for i in range(-2, 3) for j in range(-2, 3) if max(abs(i), abs(j)) == 2 and abs(i) + abs(j) <= 3],
            [(cx + i * 120, cy + j * 120) for i in range(-3, 4) for j in range(-3, 4) if max(abs(i), abs(j)) == 3 and abs(i) + abs(j) <= 4 or abs(i) == 2 and abs(j) == 2],
        ]
        cajas, probados, cands = [], set(), []
        for idx, pts in enumerate(anillos):
            pts.sort(key=lambda p: math.hypot(p[0] - cx, p[1] - cy))
            for px, py in pts:
                for z in self.T.zona(px, py, 80)[1]["huecos"] or []:
                    bx = (z["x"], z["y"], z["x"] + z["ancho"], z["y"] + z["alto"])
                    if bx[2] - bx[0] >= aw and bx[3] - bx[1] >= ah: cajas += segura(bx)
            cajas = poda(cajas); nuevos = []
            for a0, b0, a1, b1 in cajas:
                X = min(max(round(cx - w / 2), a0 + MG), a1 - w - MG); Y = min(max(round(cy - h / 2), b0 + MG), b1 - h - MG)
                for q in ((X, Y), (a0 + MG, b0 + MG), (a1 - w - MG, b1 - h - MG)):
                    if q not in probados: nuevos.append((math.hypot(q[0] + w / 2 - cx, q[1] + h / 2 - cy), q))
            nuevos.sort()
            for dist_, (X, Y) in nuevos[:12]:
                if (X, Y) in probados: continue
                probados.add((X, Y))
                if any(math.hypot(max(X - ex, 0, ex - (X + w)), max(Y - ey, 0, ey - (Y + h))) < 40 for ex, ey, *_ in en): continue
                bx = (X - MG, Y - MG, X + w + MG, Y + h + MG); M = self.mapa(bx); nv = self._no_vistos(bx)
                if any((x_, y_) in M.lleno or (x_, y_) in M.mineral or (x_, y_) in nv for x_ in range(X - MG, X + w + MG) for y_ in range(Y - MG, Y + h + MG)): continue
                cands.append((dist_, X, Y))
            cands.sort()
            if cands and cands[0][0] <= (idx + 1) * 120 - 80: break
        if not cands: raise NoSePuede(f"no free spot of {aw}x{ah} tiles near the base (not on ore, on explored land, and at least 40 tiles from enemy nests)")
        return [(X, Y) for _, X, Y in cands[:6]]

    def silo(self, zona=None):
        """Pone un silo con una cinta y un brazo por ingrediente."""
        self.C.refresca(); R = self.C.d["recetas"].get("rocket-part"); maq = self.C.d["maquinas"].get("rocket-silo")
        if not R or not maq: raise NoSePuede("there is no rocket silo recipe or machine in this game")
        poste, _, _ = self.poste()
        brazo = "fast-inserter" if not self.cuentas({"fast-inserter": 3}, fundir=True, forzar=False)[3] else "inserter"
        cinta = "transport-belt"; I = sorted(R["e"]); filas = (1, 4, 7)
        plano = [{"name": "rocket-silo", "x": 6.5, "y": 4.5}]
        plano += [{"name": k, "x": x, "y": y + .5, "dir": d} for y in filas for k, x, d in ((cinta, .5, E), (brazo, 1.5, O))]
        plano += [{"name": poste, "x": 1.5, "y": y + .5} for y in (2, 6)]
        ult = "no free spot for a rocket silo on explored land, off ore and at least 40 tiles from enemy nests"
        if zona: sitios = self.sitios_en_zona(zona, (-4, -4, 15, 13), (-2, -2, 13, 11))
        else:
            self._paga(self._cuesta(plano)); en = self._enemigos(solo_vistos=False); sitios = self.sitios(11, 9, izq=4, centrado=True, dist_nidos=0)
        for X, Y in sitios:
            if not zona:
                if any(math.hypot(max(X - ex, 0, ex - X - 11), max(Y - ey, 0, ey - Y - 9)) < 40 for ex, ey, *_ in en): continue
                M = self.mapa((X - 4, Y, X + 11, Y + 9))
                if any((x, y) in M.lleno for x in range(X - 4, X + 11) for y in range(Y, Y + 9)): continue
            ents = [{**e, "x": X + e["x"], "y": Y + e["y"]} for e in plano]
            try: g = self.construye(ents); break
            except NoSePuede as e:
                if "the game refuses these pieces" not in str(e): raise
                ult = str(e)
        else: raise NoSePuede(ult)
        c = [X + 6.5, Y + 4.5]; entra = [{"c": [X, Y + y], "tipo": cinta, "lados": {"1": i}, "d": E} for y, i in zip(filas, I)]
        n = self.nueva(item="rocket-part", por_min=60 * maq["v"] / R["s"], entra=entra, silo={"c": c, "piezas": ents}, caja=[X - 2, Y - 2, X + 13, Y + 11], piezas=self._lista(ents))
        if self._ya_con_luz(n): self.F[n]["conectado"].append("power"); self.guarda()
        return f"PLACED: {n} is a rocket silo {self.donde(n, zona)} with three belt inputs." + self.espera(n), g

    def estado_silo(self, n, lanza=False):
        c = self.F[n]["silo"]["c"]
        return self.J('''local s,f=game.surfaces.nauvis,game.forces.player local e=s.find_entities_filtered{name="rocket-silo",force=f,position={%s,%s},radius=.3}[1]
         local o={lanzados=f.rockets_launched} if e then local st,rs=defines.entity_status,defines.rocket_silo_status local r=e.rocket_silo_status
         o.partes=e.rocket_parts o.total=e.prototype.rocket_parts_required o.listo=r==rs.rocket_ready o.cohete=r~=rs.building_rocket or o.partes>=o.total
         o.sin_luz=not e.is_connected_to_electric_network() or e.status==st.no_power o.parado=e.status~=st.working and e.status~=st.low_power
         if not o.cohete then o.faltan={} local inv=e.get_inventory(defines.inventory.crafter_input) o.pide={} o.ritmo=f.get_item_production_statistics(s).get_flow_count{name="rocket-part",category="input",precision_index=defines.flow_precision_index.ten_minutes,count=false} for _,i in pairs(prototypes.recipe["rocket-part"].ingredients) do local k=(o.total-o.partes)*i.amount/(1+e.productivity_bonus)-(inv and inv.get_item_count(i.name) or 0) if k>0 then o.pide[i.name]=math.ceil(k) end if (inv and inv.get_item_count(i.name) or e.get_item_count(i.name))<i.amount then o.faltan[#o.faltan+1]=i.name end end end
         if %s and o.listo then o.lanzando=e.launch_rocket() end end rcon.print(helpers.table_to_json(o))''' % (*c, str(lanza).lower()))

    @staticmethod
    def texto_silo(q):
        if "partes" not in q: return "the rocket silo is missing"
        t = f"rocket parts {q['total'] if q['cohete'] else q['partes']}/{q['total']}"
        if not q["cohete"] and q.get("pide"):
            v = q.get("ritmo") or 0; quedan = q["total"] - q["partes"]
            t += f"; the {quedan} left still need {', '.join(f'{k} {i}' for i, k in sorted(q['pide'].items(), key=lambda z: -z[1])) or 'nothing more'}" + (f"; {v:.1f} parts a minute in the last 10 min, so about {quedan / v:.0f} min more" if v >= .05 else "; none made in the last 10 min")
        if q["listo"]: t += "; the rocket is ready: use launch"
        elif q["cohete"]: t += "; the silo is preparing or launching the rocket"
        elif q.get("faltan"): t += "; missing " + ", ".join(sorted(q["faltan"]))
        else: t += "; the silo is making rocket parts" if not q["parado"] else "; the silo is waiting to make rocket parts"
        return t + ("; no power" if q["sin_luz"] else "")

    def central(self, mw, kind="steam", zona=None):
        """Calderas y máquinas de vapor junto al agua o en terreno libre con tubería; o solar."""
        try: mw = float(mw)
        except (TypeError, ValueError): raise NoSePuede("mw must be a positive number")
        if not math.isfinite(mw) or mw <= 0: raise NoSePuede("mw must be above 0")
        tipo = str(kind or "steam").strip().lower()
        if tipo == "solar": return self._solar(mw, zona) if zona else self._solar(mw)
        if tipo != "steam": raise NoSePuede('kind must be "steam" or "solar"')
        for t in ("offshore-pump", "boiler", "steam-engine"):
            if not self.C.d["recetas"].get(t, {}).get("ok") and not self.mod("materiales").get(t): raise NoSePuede(self._sin_abrir(t))
        k = max(1, min(20, math.ceil(mw / 1.8))); an_de = lambda j: j * 3 + (j + 1) // 2 + 2
        ancho, alto = an_de(k), 15; cx, cy = self.centro(); en = self._enemigos()
        tope = int(self.L("rcon.print(prototypes.utility_constants.default_pipeline_extent)") or 320)
        salva = lambda X, Y, an, en_l: not en_l or all(math.hypot(max(X - 1 - ex, 0, ex - (X + an)), max(Y - ey, 0, ey - (Y + alto))) >= 40 for ex, ey in en_l)
        def coloca(X, Y, sh, ents, agua, nb, primer_lago, en_orilla):
            todo = ents + agua; g = Counter(self.construye(todo))
            n = self.nueva(clase="power", item="electricity", por_min=round(k * 1.8, 1), entra=[{"c": [X - 1, Y + 14], "tipo": "transport-belt", "lados": {"1": "coal"}, "mezcla": None}], conectado=["water"], caja=self._caja_de(ents), piezas=self._lista(todo))
            dist_a = round(math.hypot(X - sh[0], Y + 12 - sh[1]))
            if primer_lago and en_orilla and not nb and dist_a <= 65:
                return f"PLACED: {n} is a power plant of {k * 1.8:.1f} MW {self.donde(n, zona)} with its own water pump. It burns up to {k * 27} coal/min: connect coal to {n}, or put coal in by hand with feed. Then use power on {n}, which joins it to the network that the rest will use.", dict(g)
            pb = f" ({nb} pump{'s' * (nb != 1)} on the pipe)" if nb else ""
            ag = f"with water piped from a shore {dist_a} tiles away{pb}" if dist_a > 60 or not en_orilla or nb else "with its own water pump"
            luz_b = (self._luz_bombas(n, nb, g) + f" Water will not reach the boilers until its pump{'s' * (nb != 1)} {'have' if nb > 1 else 'has'} electricity from the base network (a plant without water cannot start itself).") if nb else ""
            return f"PLACED: {n} is a power plant of {k * 1.8:.1f} MW {self.donde(n, zona)} {ag}.{luz_b} It burns up to {k * 27} coal/min: connect coal to {n}, or put coal in by hand with feed. Then use power on {n}, which joins it to the network that the rest will use.", dict(g)
        if zona:
            for dist, X, Y, sh, ents, agua, nb in self._vapor_cerca(k, ancho, alto, tope, zona):
                zona.comprueba(dist, en=(X, Y))
                try: return coloca(X, Y, sh, ents, agua, nb, True, math.dist((X, Y + 12), sh[3]) <= 60)
                except NoSePuede as e:
                    if not e.mal: raise
            zona.comprueba()
        cajas_base, sin_exp_base = None, False
        def carga_base():
            nonlocal cajas_base, sin_exp_base
            if cajas_base is not None: return
            def poda(B):
                B = sorted((b for b in dict.fromkeys(B) if b[2] - b[0] >= 14 and b[3] - b[1] >= 18), key=lambda b: -(b[2] - b[0]) * (b[3] - b[1])); out = []
                for b in B:
                    if not any(a[0] <= b[0] and a[1] <= b[1] and a[2] >= b[2] and a[3] >= b[3] for a in out): out.append(b)
                return out
            def segura(bx):
                B = [bx]
                for ex, ey, *_ in en:
                    if ex + 41 <= bx[0] or ex - 41 >= bx[2] or ey + 41 <= bx[1] or ey - 41 >= bx[3]: continue
                    nuevo = []
                    for a0, b0, a1, b1 in B:
                        if math.hypot(max(a0 - ex, 0, ex - a1), max(b0 - ey, 0, ey - b1)) >= 40: nuevo.append((a0, b0, a1, b1))
                        else:
                            for q in ((a0, b0, math.floor(ex - 40.5), b1), (math.ceil(ex + 40.5), b0, a1, b1), (a0, b0, a1, math.floor(ey - 40.5)), (a0, math.ceil(ey + 40.5), a1, b1)):
                                if q[2] - q[0] >= 14 and q[3] - q[1] >= 18: nuevo.append(q)
                    B = poda(nuevo)
                    if not B: break
                return B
            B = []
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    z_ = self.T.zona(cx + i * 112, cy + j * 112, 96)[1]
                    if z_.get("sin_explorar"): sin_exp_base = True
                    for h in z_["huecos"] or []:
                        bx = (h["x"], h["y"], h["x"] + h["ancho"], h["y"] + h["alto"])
                        if bx[2] - bx[0] >= 14 and bx[3] - bx[1] >= 18: B += segura(bx)
            cajas_base = poda(B)
        tot_orillas = tot_nido = max_k_orilla = 0; primer_lago = True; ult = ""; hay_tubo_mal = False; hay_bomba = self._hay_bomba()
        for r0, r1, paso in ((0, 70, 14), (70, 160, 16), (160, 320, 20)):
            orillas, n_ni = self._bombas_en((cx, cy), r1, r0, 12, paso); tot_nido += n_ni
            if not orillas: continue
            tot_orillas += len(orillas)
            # 1. Junto a una orilla de este anillo (agrupando orillas cercanas en un solo mapa)
            grupos = []
            for sh in orillas:
                z = sh[3]
                g_ = next((g for g in grupos if max(max(q[3][0] for q in g), z[0]) - min(min(q[3][0] for q in g), z[0]) <= 90 and max(max(q[3][1] for q in g), z[1]) - min(min(q[3][1] for q in g), z[1]) <= 90), None)
                (g_.append(sh) if g_ is not None else grupos.append([sh]))
            muertas = set()
            for gr in grupos:
                xs, ys = [q[3][0] for q in gr], [q[3][1] for q in gr]
                c_box = (min(xs) - 60, min(ys) - 60, max(xs) + 60, max(ys) + 60)
                M = self.mapa(c_box); nv = self._no_vistos(c_box); M.lleno |= nv; lleno = self._libre(M)(M.lleno | M.mineral)
                en_c = [(ex, ey) for ex, ey, *_ in en if c_box[0] - 42 <= ex <= c_box[2] + 42 and c_box[1] - 42 <= ey <= c_box[3] + 42]
                for sh in gr:
                    z = sh[3]
                    x_a, x_b = max(c_box[0] + 14, z[0] - 46), min(c_box[2] - ancho - 4, z[0] + 60 - ancho - 4)
                    y_a, y_b = max(c_box[1] + 4, z[1] - 56), min(c_box[3] - alto - 4, z[1] + 60 - alto - 4)
                    S_ = sorted(((X, Y) for X in range(x_a, x_b) for Y in range(y_a, y_b) if not lleno(X - 12, Y - 2, ancho + 14, alto + 4) and salva(X, Y, ancho, en_c)), key=lambda q: abs(q[0] - z[0]) + abs(q[1] + 12 - z[1]))
                    if not S_ and k > 1 and max_k_orilla < k - 1:
                        lo, hi = max_k_orilla + 1, k - 1
                        while lo <= hi:
                            mid = (lo + hi) // 2; am = an_de(mid)
                            if any(not lleno(X - 12, Y - 2, am + 14, alto + 4) and salva(X, Y, am, en_c) for X in range(x_a, min(c_box[2] - am - 4, z[0] + 60 - am - 4), 2) for Y in range(y_a, y_b, 2)): max_k_orilla = mid; lo = mid + 1
                            else: hi = mid - 1
                    for X, Y in S_[:1] + S_[60:61] + S_[400:401]:
                        ents, fin = self._ents_vapor(X, Y, k)
                        try: agua, nb, atrap = self._tubo_agua(sh, (X, Y + 12), ents, (X, Y + 11, fin, Y + 13), tope, M=M)
                        except NoSePuede as e: ult = str(e); hay_tubo_mal = True; continue
                        if not agua:
                            hay_tubo_mal = True; ult = "no free path for a water pipe from the shore"
                            if atrap: muertas.add((sh[0], sh[1])); break
                            continue
                        try: return coloca(X, Y, sh, ents, agua, nb, primer_lago, True)
                        except NoSePuede as e:
                            if "the game refuses these pieces" in str(e): ult = str(e); continue
                            raise
            # 2. Terreno libre cerca de la base (hasta ~200 casillas), con agua por tubería desde una orilla de este anillo
            carga_base()
            vivas = [sh for sh in orillas if (sh[0], sh[1]) not in muertas]
            cands = []
            for idx, (a0, b0, a1, b1) in enumerate(cajas_base):
                izq, mt = (12, 2) if a1 - a0 >= ancho + 14 and b1 - b0 >= alto + 4 else (6, 1) if a1 - a0 >= ancho + 8 and b1 - b0 >= alto + 3 else (0, 0)
                if not izq: continue
                xa, xb = a0 + izq, a1 - ancho - 2; ya, yb = b0 + mt, b1 - alto - 2
                for sh in vivas:
                    z = sh[3]
                    X = min(max(round((cx - ancho / 2 + .8 * z[0]) / 1.8), xa), xb)
                    Y = min(max(round((cy - alto / 2 + .8 * (z[1] - 12)) / 1.8), ya), yb)
                    db = math.hypot(X + ancho / 2 - cx, Y + alto / 2 - cy)
                    if db > 225:
                        X = min(max(round(cx - ancho / 2), xa), xb); Y = min(max(round(cy - alto / 2), ya), yb)
                        db = math.hypot(X + ancho / 2 - cx, Y + alto / 2 - cy)
                        if db > 225: continue
                    da = abs(X - z[0]) + abs(Y + 12 - z[1])
                    pide_b = max(abs(X - z[0]) + ancho, abs(Y + 12 - z[1]) + 2) > tope
                    cands.append((pide_b and not hay_bomba, db + .8 * da, idx, X, Y, izq, mt, sh))
            cands.sort(key=lambda q: (q[0], q[1]))
            prob_rect_sh, prob_sh, mal_rect = set(), Counter(), set()
            for _, _, idx, X0, Y0, izq, mt, sh in cands:
                sk = (sh[0], sh[1])
                if sk in muertas or idx in mal_rect or (idx, sk) in prob_rect_sh or prob_sh[sk] >= 3: continue
                if len(prob_rect_sh) >= 12: break
                prob_rect_sh.add((idx, sk)); prob_sh[sk] += 1
                a0, b0, a1, b1 = cajas_base[idx]; z = sh[3]
                xa, xb = a0 + izq, a1 - ancho - 2; ya, yb = b0 + mt, b1 - alto - 2
                bx = self._caja(z, (X0, Y0), (X0 + ancho, Y0 + alto), m=30)
                M = self.mapa(bx); nv = self._no_vistos(bx); M.lleno |= nv; lleno = self._libre(M)(M.lleno | M.mineral)
                en_c = [(ex, ey) for ex, ey, *_ in en if bx[0] - 42 <= ex <= bx[2] + 42 and bx[1] - 42 <= ey <= bx[3] + 42]
                X, Y = X0, Y0
                if lleno(X - izq, Y - mt, ancho + izq + 2, alto + mt + 2) or not salva(X, Y, ancho, en_c):
                    rx0, rx1 = max(xa, bx[0] + izq), min(xb, bx[2] - ancho - 2)
                    ry0, ry1 = max(ya, bx[1] + mt), min(yb, bx[3] - alto - 2)
                    alt = min(((abs(x_ - X0) + abs(y_ - Y0), x_, y_) for x_ in range(rx0, rx1 + 1, 2) for y_ in range(ry0, ry1 + 1, 2) if not lleno(x_ - izq, y_ - mt, ancho + izq + 2, alto + mt + 2) and salva(x_, y_, ancho, en_c)), default=None)
                    if not alt:
                        if rx0 == xa and rx1 == xb and ry0 == ya and ry1 == yb: mal_rect.add(idx)
                        continue
                    X, Y = alt[1], alt[2]
                ents, fin = self._ents_vapor(X, Y, k)
                try: agua, nb, atrap = self._tubo_agua(sh, (X, Y + 12), ents, (X, Y + 11, fin, Y + 13), tope, M=M)
                except NoSePuede as e: ult = str(e); hay_tubo_mal = True; continue
                if not agua:
                    hay_tubo_mal = True; ult = "no free path for a water pipe from the shore"
                    if atrap: muertas.add(sk)
                    continue
                try: return coloca(X, Y, sh, ents, agua, nb, primer_lago, False)
                except NoSePuede as e:
                    if "the game refuses these pieces" in str(e): ult = str(e); continue
                    raise
            primer_lago = False
        carga_base()
        max_k_base = max((j for j in range(k - 1, 0, -1) if any(b[2] - b[0] >= an_de(j) + 8 and b[3] - b[1] >= alto + 3 and math.hypot(min(max(cx, b[0]), b[2]) - cx, min(max(cy, b[1]), b[3]) - cy) <= 220 for b in cajas_base)), default=0)
        max_k = max(max_k_orilla, max_k_base) if tot_orillas and not (hay_tubo_mal and any(b[2] - b[0] >= ancho + 8 and b[3] - b[1] >= alto + 3 for b in cajas_base)) else max_k_orilla
        mat = self.mod("materiales"); mat = mat if isinstance(mat, dict) else {}
        sin_exp = sin_exp_base or next(iter(self._conocidos([(cx // 32, cy // 32)]).values()), 841) < 841
        if not tot_orillas:
            motivo = f"no safe shore for a water pump in the explored map within 320 tiles of the base (0 safe shores found; {tot_nido} shore{'s' * (tot_nido != 1)} within 40 tiles of an enemy nest)" if tot_nido else "no shore for a water pump in the explored map within 320 tiles of the base (0 shores found)"
        elif hay_tubo_mal:
            motivo = f"tried {tot_orillas} shore{'s' * (tot_orillas != 1)} up to 320 tiles from the base and free ground up to 200 tiles away, but could not bring water by pipe ({ult})"
        else:
            motivo = f"tried {tot_orillas} shore{'s' * (tot_orillas != 1)} up to 320 tiles from the base and free ground up to 200 tiles away: no free ground of {ancho}x{alto} tiles (not on ore and at least 40 tiles from enemy nests)"
        ops = []
        if max_k: ops.append(f"try fewer mw (up to {max_k * 1.8:.1f} MW fits)")
        if self.C.d["recetas"].get("solar-panel", {}).get("ok") or mat.get("solar-panel", 0) > 0: ops.append('use solar (power_plant with kind "solar")')
        else: ops.append("research solar-energy to use solar power_plant")
        if sin_exp: ops.append("place a radar to uncover unexplored land")
        raise NoSePuede(motivo + ". You can " + (", ".join(ops[:-1]) + ", or " + ops[-1] if len(ops) > 1 else ops[0]))

    def _vapor_cerca(self, k, ancho, alto, tope, zona):
        orillas, _ = self._bombas_en(self.centro(), 0, todas=True)
        if not orillas: return
        caja = self._caja_de(self._ents_vapor(0, 0, k)[0]); nidos = [e[:2] for e in self._enemigos(solo_vistos=False)]; hay_bomba = self._hay_bomba()
        mapas = {}
        for dist, X, Y in self.sitios_cerca(zona, (-6, -1, ancho + 2, alto + 2), caja, orillas=orillas):
            c = (X, Y + 12); ents, fin = self._ents_vapor(X, Y, k); destino = (X, Y + 11, fin, Y + 13)
            for sh in sorted(orillas, key=lambda sh: abs(c[0] - sh[3][0]) + abs(c[1] - sh[3][1])):
                z = sh[3]
                if distancia_caja(z, (X + caja[0], Y + caja[1], X + caja[2], Y + caja[3])) > 320: continue
                if not hay_bomba and self._ext_caja(self._une_cajas((*z, z[0] + 1, z[1] + 1), destino)) > tope: continue
                g = (X // 64 * 64, Y // 64 * 64); clave = (*g, *z)
                if clave not in mapas:
                    if len(mapas) >= 4: mapas.pop(next(iter(mapas)))
                    M = mapas[clave] = self.mapa(self._caja(z, g, (g[0] + 63 + ancho, g[1] + 63 + alto), m=30), huella_mineral=True); self._protege_zona(M, nidos, mineral=True)
                else: M = mapas[clave]
                p = (math.floor(sh[0]), math.floor(sh[1]))
                if p in M.mineral or any(distancia_caja(e, (*p, p[0] + 1, p[1] + 1)) < 40 for e in nidos): continue
                try: agua, nb, _ = self._tubo_agua(sh, c, ents, destino, tope, M=M)
                except NoSePuede: continue
                if agua: yield dist, X, Y, sh, ents, agua, nb; break

    def _ciencias_labs(self):
        """Ciencias que la base hace, ha desbloqueado o ya tiene en los laboratorios."""
        d = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local o={acepta={},hace={},abiertas={},usan={}}
         for _,i in pairs(prototypes.entity.lab.lab_inputs) do local r,t=f.recipes[i],f.technologies[i] o.acepta[i]=true if (r and r.enabled) or (t and t.researched) then o.abiertas[i]=true end end
         for _,e in pairs(s.find_entities_filtered{force=f,type={"assembling-machine","furnace"}}) do local q=e.get_recipe() or (e.type=="furnace" and e.previous_recipe and e.previous_recipe.name) q=q and prototypes.recipe[q.name or q] if q then for _,p in pairs(q.products) do if o.acepta[p.name] then o.hace[p.name]=true end end end end
         for _,e in pairs(s.find_entities_filtered{force=f,type="lab"}) do for _,i in pairs(e.get_inventory(defines.inventory.lab_input).get_contents()) do if o.acepta[i.name] then o.usan[i.name]=true end end end
         rcon.print(helpers.table_to_json(o))''')
        if not isinstance(d, dict): return set(), set(), set()
        hechas = {i for f in self.F.values() if f["clase"] == "factory" for i in [*(f.get("salidas") or {}), f["item"]] if i in d["acepta"]}
        puestas = {r["item"] for f in self.F.values() for r in f.get("carriles", []) if r["item"] in d["acepta"]}
        return hechas | set(d["hace"]), set(d["abiertas"]), set(d["usan"]) | puestas

    def _mapa_labs(self, caja, enemigos):
        M = self.mapa(caja); x0, y0, x1, y1 = caja
        mal = self._no_vistos(caja) | M.mineral
        for ex, ey, _, _, _ in enemigos:
            mal.update((x, y) for x in range(max(x0, math.floor(ex - 40)), min(x1, math.ceil(ex + 40)) + 1) for y in range(max(y0, math.floor(ey - 40)), min(y1, math.ceil(ey + 40)) + 1) if math.hypot(x + .5 - ex, y + .5 - ey) < 41)
        M.fijo |= mal; M.lleno |= mal
        return M

    def laboratorios(self, cuantos, corre=None, zona_obra=None):
        """Más laboratorios encadenados a los que hay, o un bloque propio con sitio para las ciencias de la base."""
        if not self.C.d["recetas"].get("lab", {}).get("ok") and not self.mod("materiales").get("lab"): raise NoSePuede(self._sin_abrir("lab"))
        cuantos = max(1, min(20, int(cuantos))); L = self.J('''local o={} for _,e in pairs(game.surfaces.nauvis.find_entities_filtered{force="player",name="lab"}) do local k={} for _,c in pairs(e.get_inventory(defines.inventory.lab_input).get_contents()) do k[#k+1]=c.name end o[#o+1]={e.position.x,e.position.y,k} end rcon.print(helpers.table_to_json(o))''')
        L = L if isinstance(L, list) else []; nom, cable, zona = self.poste()
        args_zona = (zona_obra,) if zona_obra else ()
        if not L: t, g, cabe = self._labs_que_quepan(cuantos, nom, *args_zona); return t + self._otros_labs(cuantos, cabe), g
        hechas, _, puestas = self._ciencias_labs(); usan = hechas | puestas | {i for l in L for i in l_(l[2])}
        # Al lado de los que hay solo si el vecino tiene todas las ciencias: cada uno recibe nada más que lo que tenga su vecino.
        llenos = [l for l in L if usan <= set(l_(l[2]))]
        ents, hechos = self._junto(L, llenos, cuantos, nom, cable, zona) if llenos and not zona_obra else ([], 0); t, gasto = [], Counter()
        if hechos:
            gasto.update(self.construye(ents)); n = self.nueva(clase="labs", item="research", por_min=hechos, conectado=["power"], caja=self._caja_de(ents), piezas=self._lista(ents))
            t.append(f"PLACED: {n} adds {hechos} labs next to the ones there were; arms pass them the science packs of their neighbour" + (f" ({', '.join(sorted(usan))})" if usan else "") + ". They have power.")
        if hechos < cuantos:              # los demás, en un bloque aparte con todas las ciencias
            try:
                pide = cuantos - hechos; _, g, cabe = self._labs_que_quepan(pide, nom, *args_zona); gasto.update(g); n = next(reversed(self.F)); van, no = [], []
                try: gasto.update(self.luz(n)[1]); luz = "with power"
                except NoSePuede as e: luz = f"WITHOUT power ({e})"
                self.instante()
                def trae(i):
                    o = next((k for k, f in self.F.items() if ((f.get("salidas") or {}).get(i) or f["item"] == i and f["sale"]) and (not f.get("destino") or f["destino"] == "stock" and f.get("stock")) and "labs" not in f["conectado"]), None)
                    try: _, g = self._labs(i, o, n)
                    except NoSePuede:
                        if not o and not self.F[n].get("bocas_labs"): raise
                        _, g = self.conecta(i, n)
                    gasto.update(g); van.append(i)
                corrido = 0
                for i in sorted(usan):
                    try: trae(i)
                    except NoSePuede as e: no.append((i, e))
                if corre and any(f["item"] == i and "power" in f["conectado"] for i, _ in no for f in self.F.values()):      # la cinta de una fábrica nuestra recién puesta sigue vacía: se la deja llenar
                    corrido = corre(3); otra, no = no, []
                    for i, _ in otra:
                        try: trae(i)
                        except NoSePuede as e: no.append((i, e))
                no = [f"{i} ({e})" for i, e in no]; luz += f" ({corrido:.0f} minutes passed to fill the belts)" if corrido else ""
                cintas = self.F[n].get("bocas_labs", ())
                sitio = " " + self.donde(n, zona_obra) if zona_obra else ""
                t.append(f"PLACED: {n} is a separate block of {cabe} labs{sitio}, {luz}" + (f", with room for {2 * len(cintas)} sciences" if cintas else "") + f". Sciences connected to it: {', '.join(van) or 'none'}." + (f" NOT connected: {'; '.join(no)}. Its labs cannot research technologies that need them until they arrive. Use connect to {n} for those packs." if no else "") + self._otros_labs(pide, cabe))
            except NoSePuede as e:
                if zona_obra: raise
                t.append(f"{'The other ' if hechos else ''}{cuantos - hechos} labs could not be placed: {str(e).rstrip('.')}" + ("." if hechos else ""))
        if not gasto: raise NoSePuede(" ".join(t) or "no free ground next to the labs with power in reach")
        return " ".join(t), dict(gasto)

    def instante(self, tics=10):
        """Deja pasar unos tics con el juego en pausa: un brazo recién puesto no sabe de dónde coge hasta que el juego avanza."""
        fin = int(self.L(f"if game.tick_paused then game.ticks_to_run={tics} end rcon.print(game.tick)")) + tics; t0 = time.time()
        while int(self.L("rcon.print(game.tick)")) < fin and time.time() - t0 < 5: time.sleep(.05)

    def _junto(self, L, desde, cuantos, nom, cable, zona):
        """Sitios pegados a los laboratorios 'desde', con su brazo y la luz al alcance. Devuelve (piezas, cuántos caben)."""
        X, Y = [l[0] for l in L], [l[1] for l in L]; caja = (math.floor(min(X)) - 30, math.floor(min(Y)) - 30, math.ceil(max(X)) + 30, math.ceil(max(Y)) + 30)
        M = self._mapa_labs(caja, self._enemigos()); P = [p for p in self.postes(caja, interfaces=True) if p[5]]; cola = [(-len(l_(l[2])), 0, l[0], l[1]) for l in desde]; heapq.heapify(cola); ents = []; hechos = 0
        cubre = lambda p, x, y, r: abs(p[0] - x) < p[4] + r and abs(p[1] - y) < p[4] + r
        while cola and hechos < cuantos:
            k, hondo, x, y = heapq.heappop(cola)
            for d, (dx, dy) in PASO.items():
                for l in (0, 1, -1):
                    nx, ny = x + 4 * dx + l * (dy != 0), y + 4 * dy + l * (dx != 0); ix, iy = x + 2 * dx, y + 2 * dy
                    cel = {(math.floor(nx) + a, math.floor(ny) + b) for a in (-1, 0, 1) for b in (-1, 0, 1)}; ci = (math.floor(ix), math.floor(iy))
                    if hechos >= cuantos or hondo >= 3 or ci in M.lleno or cel & M.lleno or not all(map(M.dentro, cel)): continue
                    po = [] if any(cubre(p, nx, ny, 1.5) for p in P) and any(cubre(p, ix, iy, .5) for p in P) else None
                    if po is None:
                        C = [(a + .5, b + .5) for a in range(math.floor(nx) - 5, math.floor(nx) + 6) for b in range(math.floor(ny) - 5, math.floor(ny) + 6) if M.dentro((a, b)) and (a, b) not in M.lleno and (a, b) not in cel and (a, b) != ci]
                        C = [c for c in C if cubre((*c, 0, 0, zona), nx, ny, 1.5) and cubre((*c, 0, 0, zona), ix, iy, .5) and any(math.dist(c, p[:2]) <= min(cable, p[3]) - .2 for p in P)]
                        if not C: continue
                        c = min(C, key=lambda c: math.dist(c, (ix, iy))); po = [{"name": nom, "x": c[0], "y": c[1], "dir": 0}]; P.append([*c, 0, cable, zona, 1]); M.lleno.add((math.floor(c[0]), math.floor(c[1])))
                    ents += [{"name": "lab", "x": nx, "y": ny, "dir": 0}, {"name": "inserter", "x": ix, "y": iy, "dir": (d + 8) % 16}] + po; M.lleno |= cel | {ci}; hechos += 1; heapq.heappush(cola, (k, hondo + 1, nx, ny)); break
        return ents, hechos

    @staticmethod
    def _otros_labs(pide, cabe): return f" Only {cabe} of the {pide} fit together: send labs again for the other {pide - cabe}, and they go to another place." if cabe < pide else ""
    def _labs_que_quepan(self, pide, nom, zona=None):
        """El bloque pedido o, si juntos no caben, el más grande que quepa: (texto, gasto, cuántos)."""
        tallas = [pide] if zona or pide <= 4 else [pide, *sorted({max(4, pide * k // 4) for k in (3, 2, 1)} - {pide}, reverse=True)]
        for cabe in tallas:
            try: return (*self._bloque_labs(cabe, nom, *((zona,) if zona else ())), cabe)
            except NoSePuede as e:
                if zona or "no free ground" not in str(e): raise
                if cabe == tallas[-1]: raise NoSePuede(f"{e}, not even for {cabe} lab{'s' * (cabe != 1)}. Send labs with near (a point, a side of the base or a construction) to try farther away, or dismantle something to make room") from None

    def _bloque_labs(self, cuantos, nom, zona=None):
        """Dos filas de laboratorios con sus cintas en medio. La segunda cinta llega desde abajo: así las dos tienen libres sus dos lados y caben cuatro ciencias."""
        k = math.ceil(cuantos / 2); largo = self.C.d["recetas"].get("long-handed-inserter", {}).get("ok") or self.mod("materiales").get("long-handed-inserter", 0) >= cuantos
        if len(set.union(*self._ciencias_labs())) > 4:
            if not largo: raise NoSePuede("long-handed-inserter is not unlocked yet: the labs need it to reach more than four sciences")
            return self._bloque_labs_ancho(cuantos, nom, zona) if zona else self._bloque_labs_ancho(cuantos, nom)
        en = self._enemigos()
        h = 16 if largo else 10 if cuantos > 1 else 7
        sitios = self.sitios_en_zona(zona, (-26, -4, 3 * k + 5, 18), (-22, -1, 3 * k + 2, h)) if zona else self.sitios(3 * k + 1, 14, izq=26)[:4]
        for X, Y in sitios:
            ents = [{"name": "transport-belt", "x": x + .5, "y": Y + b + .5, "dir": E} for x in range(X - 20, X + 3 * k) for b in (4,)] + ([{"name": "transport-belt", "x": X - 7.5, "y": Y + b + .5, "dir": N} for b in range(13, 5, -1)] + [{"name": "transport-belt", "x": x + .5, "y": Y + 5.5, "dir": E} for x in range(X - 8, X + 3 * k)] if largo else [])
            for j in range(cuantos):
                x, s = X + 3 * (j // 2), j % 2; fila, lab, d = (Y + 5.5 + bool(largo), Y + 7.5 + bool(largo), N) if s else (Y + 3.5, Y + 1.5, S)
                ents += [{"name": "lab", "x": x + 1.5, "y": lab, "dir": 0}, {"name": "inserter", "x": x + .5, "y": fila, "dir": d}, {"name": "small-electric-pole", "x": x + 2.5, "y": fila, "dir": 0}] + ([{"name": "long-handed-inserter", "x": x + 1.5, "y": fila, "dir": d}] if largo else [])
            if not zona:
                M = self._mapa_labs((X - 20, Y, X + 3 * k - 1, Y + 13), en)
                if self._libre(M)(M.lleno)(X - 20, Y, 20 + 3 * k, 14): continue
            try: g = self.construye(ents)
            except NoSePuede as e:
                if zona and not e.mal: raise
                ult = e; continue
            res = [[[X - 17, Y + b] for b in q] for q in ((3, 2, 1), (5, 6, 7))] + ([[[X + a, Y + 11] for a in q] for q in ((-9, -10, -11), (-7, -6, -5))] if largo else [])
            n = self.nueva(clase="labs", item="research", por_min=cuantos, reserva=res, caja=self._caja_de(ents), piezas=self._lista(ents))
            return f"PLACED: {n} is a block of {cuantos} labs {self.donde(n, zona)} with {'two belts for up to 4 sciences' if largo else 'one belt for up to 2 sciences (long-handed-inserter is not unlocked)'}. Use power on {n}; then connect science packs to labs, or put them in by hand with feed: labs do not make science packs, they use them up to research.", g
        raise NoSePuede(str(ult) if "ult" in locals() else "no free ground for the labs")

    def _bloque_labs_ancho(self, cuantos, nom, zona=None):
        """Una fila de laboratorios y cintas abiertas en abanico para dejar sitio a las entradas."""
        en = self._enemigos(); largo = self.C.d["recetas"].get("long-handed-inserter", {}).get("ok")
        cuatro = largo or self.mod("materiales").get("long-handed-inserter", 0) >= 2 * cuantos
        filas = ((-12, -4), (-4, -3), (4, 3), (12, 4))
        def candidatos(cintas):
            y0, y1 = cintas[0][0] - 3, cintas[-1][0] + 3; w, h = 3 * cuantos, y1 - y0 + 1
            if zona: sitios = self.sitios_cerca(zona, (-21, -4, w + 4, h + 4), (-21, 1, w + 2, h - 1))
            else: sitios = ((0, X, Y) for X, Y in self.sitios(w, h, izq=21)[:8])
            for dist, X, Y in sitios: yield dist, X, Y - y0, cintas, y0, y1, w, h
        opciones = [candidatos(c) for c in ((filas, filas[1:]) if cuatro else (filas[1:],))]
        sitios = heapq.merge(*opciones, key=lambda q: q[0]) if zona else (q for c in opciones for q in c)
        for dist, X, Y, cintas, y0, y1, w, h in sitios:
            if zona: zona.comprueba(dist, en=(X + w / 2, Y + (y0 + y1) / 2))
            else:
                caja = (X - 19, Y + y0, X + w - 1, Y + y1); M = self._mapa_labs(caja, en)
                if self._libre(M)(M.lleno)(X - 19, Y + y0, w + 19, h): continue
            ents, res, bocas = [], [], []
            def pon(n, x, y, d=0): ents.append({"name": n, "x": x + .5, "y": y + .5, "dir": d})
            for a, b in cintas:
                c = X - (4 if abs(b) == 4 else 8); d, paso = (S, 1) if a < b else (N, -1)
                for x in range(X - 19, c): pon("transport-belt", x, Y + a, E)
                for y in range(Y + a, Y + b, paso): pon("transport-belt", c, y, d)
                for x in range(c, X + w): pon("transport-belt", x, Y + b, E)
                bocas.append([X - 16, Y + a])
                res += [[[X - 16, Y + a + l * k] for k in (1, 2, 3)] for l in (-1, 1)]
            for x in range(X, X + w, 3):
                pon("lab", x + 1, Y)
                for l, d in ((-1, N), (1, S)):      # el brazo apunta a donde recoge, hacia la cinta
                    pon("inserter", x, Y + 2 * l, d); pon(nom, x + 2, Y + 2 * l)
                    if (12 * l, 4 * l) in cintas: pon("long-handed-inserter", x + 1, Y + 2 * l, d)
            try: g = self.construye(ents)
            except NoSePuede as e:
                if zona and not e.mal: raise
                ult = e; continue
            lineas = {"research": [[math.floor(e["x"]), math.floor(e["y"]), e["dir"]] for e in ents if e["name"] == "transport-belt"]}
            n = self.nueva(clase="labs", item="research", por_min=cuantos, reserva=res, bocas_labs=bocas, lineas=lineas, caja=self._caja_de(ents), piezas=self._lista(ents))
            return f"PLACED: {n} is a block of {cuantos} labs {self.donde(n, zona)} with {len(cintas)} belts for up to {2 * len(cintas)} sciences. Use power on {n}; then connect science packs to labs, or put them in by hand with feed: labs do not make science packs, they use them up to research.", g
        if zona: zona.comprueba()
        raise NoSePuede(str(ult) if "ult" in locals() else "no free ground for a lab block with at least three belts")

    def _enemigos(self, solo_vistos=True):
        """Nidos y gusanos conocidos: [(x, y, radio_seguro, alcance_gusano, nombre)]."""
        Q = self.J('local todo=%s or remote.call("companero_ia","explorado") local s,f=game.surfaces.nauvis,game.forces.player local o={} for _,e in pairs(s.find_entities_filtered{type={"unit-spawner","turret"},force="enemy"}) do if todo or f.is_chunk_charted(s,{math.floor(e.position.x/32),math.floor(e.position.y/32)}) then local r=0 if e.type=="turret" then local ok,v=pcall(function() return e.prototype.attack_parameters and e.prototype.attack_parameters.range end) r=ok and v or 25 end o[#o+1]={e.position.x,e.position.y,r,e.name} end end rcon.print(helpers.table_to_json(o))' % str(not solo_vistos).lower())
        return [(q[0], q[1], max(26, (q[2] or 0) + 4), q[2] or 0, q[3]) for q in (Q if isinstance(Q, list) else [])]
    @staticmethod
    def _en_peligro(x, y, en, torreta=False):
        """El nido o gusano cuyo alcance cubre (x, y), o None: (distancia, alcance, nombre)."""
        mal = None
        for ex, ey, _, r, nom in en:
            d = math.dist((x, y), (ex, ey))
            if r > 0 and d <= r + 2.5 or r == 0 and d <= (22 if torreta else 16):
                if not mal or d < mal[0]: mal = (d, r, nom)
        return mal
    def peligro_caidos(self, C):
        """{construcción: (distancia, alcance, nombre, cuántas)} para construcciones con piezas caídas dentro del alcance de un nido o gusano."""
        if not C or not any("x" in e and "y" in e for L in C.values() for e in L): return {}
        en = self._enemigos(); r = {}
        for n, L in C.items():
            if (P := [q for e in L if "x" in e and "y" in e and (q := self._en_peligro(e["x"], e["y"], en, e.get("tipo") in ("ammo-turret", "electric-turret") or "turret" in e["name"]))]): r[n] = (*min(P), len(P))
        return r
    @staticmethod
    def municion(stock, k): return "piercing-rounds-magazine" if stock.get("piercing-rounds-magazine", 0) >= k else "firearm-magazine"
    def _lanzallamas(self, M, C, k, centro, ataque, nido):
        p = self.J('''local p=prototypes.entity["flamethrower-turret"] local a=p.attack_parameters local o={w=p.tile_width,h=p.tile_height,r=p.turret_range,min=a.min_range,arco=a.turn_range,acepta={},bocas={}}
         for _,f in pairs(a.fluids) do local t=f.type or f.fluid o.acepta[#o.acepta+1]=type(t)=="string" and t or t.name end
         for _,b in pairs(p.fluidbox_prototypes) do for _,c in pairs(b.pipe_connections) do local t={} for i,q in ipairs(c.positions) do t[i]={q.x or q[1],q.y or q[2],(c.direction+(i-1)*4)%16} end o.bocas[#o.bocas+1]=t end end rcon.print(helpers.table_to_json(o))''')
        cx, cy = centro; ax, ay = ataque or centro; avance = (ax - cx, ay - cy); objetivo = nido if avance == (0, 0) else None
        def rumbo(dx, dy): return max(PASO, key=lambda d: dx * PASO[d][0] + dy * PASO[d][1])
        def geometria(q):
            x, y = q; d = rumbo(*(avance if avance != (0, 0) else (objetivo[0] - x, objetivo[1] - y) if objetivo else (x - cx, y - cy)))
            w, h = (p["h"], p["w"]) if d % 8 else (p["w"], p["h"]); x, y = x + w % 2 / 2, y + h % 2 / 2
            huella = {(i, j) for i in range(math.floor(x - w / 2), math.ceil(x + w / 2)) for j in range(math.floor(y - h / 2), math.ceil(y + h / 2))}
            bocas = {(math.floor(x + u + PASO[b][0]), math.floor(y + v + PASO[b][1])) for t in p["bocas"] for u, v, b in [t[d // 4]]}
            return {"name": LANZALLAMAS, "x": x, "y": y, "dir": d}, huella, bocas
        def orden(q):
            e, _, _ = q; x, y, d = e["x"], e["y"], e["dir"]
            if objetivo:
                dx, dy = objetivo[0] - x, objetivo[1] - y; r = math.hypot(dx, dy); vx, vy = PASO[d]
                return (r < p["min"] or dx * vx + dy * vy < r * math.cos(math.pi * p["arco"]), max(0, r - p["r"], p["min"] - r), r)
            return (False, 0, math.dist((x, y), (ax, ay)))
        M.lleno |= M.puertos; T, B = [], []; red = LANZALLAMAS
        for e, huella, bocas in sorted(map(geometria, C), key=orden):
            if (huella | bocas) & M.lleno or any((x + dx, y + dy) in M.tubos and M.tubos[x + dx, y + dy] != red for x, y in bocas for dx, dy in PASO.values()): continue
            T.append(e); M.lleno |= huella | bocas; B.append(bocas)
            for c in bocas: M.tubos[c] = red
            if len(T) == k: break
        if len(T) != k: raise NoSePuede(f"there is room for only {len(T)} flamethrower turrets with pipe connections")
        red_c = B.pop(0); todas = set(red_c).union(*B)
        while B:
            for b in sorted(B, key=lambda b: min(math.dist(c, q) for c in b for q in red_c)):
                i = len(M.ents)
                try: M.tubo(red, b, red_c, red)
                except NoSeUne: continue
                red_c |= b | {(math.floor(e["x"]), math.floor(e["y"])) for e in M.ents[i:] if e["name"] == "pipe"}; B.remove(b); break
            else: raise NoSePuede("there is no free path to join the flamethrower turrets with pipes")
        opciones = {q for q in red_c if any((q[0] + dx, q[1] + dy) not in M.lleno for dx, dy in PASO.values())}
        if not opciones: raise NoSePuede("there is no room for an inlet to the flamethrower turrets' pipes")
        c = min(opciones, key=lambda q: (math.dist(q, centro), q)); E = T + [{"name": "pipe", "x": x + .5, "y": y + .5, "dir": 0} for x, y in sorted(todas)] + M.ents
        return E, [{"c": list(c), "fluido": i} for i in sorted(p["acepta"])], p["min"]
    def _campo(self, n, k, centro, caja, ataque):
        """Un campo de minas entre lo que se protege y el nido más cercano; si al lado no cabe, se busca el doble de lejos."""
        try: return self._campo_a(n, k, centro, caja, ataque, 16)
        except NoSePuede as e:
            if "there is room for only" not in str(e): raise
        return self._campo_a(n, k, centro, caja, ataque, 32)
    def _campo_a(self, n, k, centro, caja, ataque, R):
        x0, y0, x1, y1 = caja; cx, cy = centro; ax, ay = ataque or centro
        en = self._enemigos()
        if en: ex, ey = min(en, key=lambda e: math.dist(e[:2], (ax, ay)))[:2]; frente = ex - ax, ey - ay      # la caja puede quedar muy lejos de la cinta atacada: manda el nido más cercano al ataque
        else: frente = (ax - cx, ay - cy) if ataque and (ax, ay) != (cx, cy) else (1, 0)
        eje = max(range(2), key=lambda i: abs(frente[i])); signo = 1 if frente[eje] >= 0 else -1
        if ataque: x0 = x1 = ax; y0 = y1 = ay
        borde = (x1, y1)[eje] if signo > 0 else (x0, y0)[eje]
        limites = (math.floor(x0) - R - 2, math.floor(y0) - R - 2, math.ceil(x1) + R + 2, math.ceil(y1) + R + 2)
        def segura():
            M = self.mapa(limites, propias=True); ocupado = self._libre(M)(M.propias | M.vias_curvas)
            en = [e for e in self._enemigos(solo_vistos=False) if max(x0 - e[0], e[0] - x1, y0 - e[1], e[1] - y1) < R + e[2]]
            return lambda x, y: (x, y) not in M.lleno and (x, y) not in M.mineral and not ocupado(x - 2, y - 2, 5, 5) and all(math.dist((x + .5, y + .5), e[:2]) >= e[2] for e in en)
        cabe = segura()
        C = [(x + .5, y + .5) for x in range(math.floor(x0) - R, math.ceil(x1) + R) for y in range(math.floor(y0) - R, math.ceil(y1) + R)
             if signo * ((x + .5, y + .5)[eje] - borde) > 0 and 4 <= max(x0 - x - .5, x + .5 - x1, y0 - y - .5, y + .5 - y1) <= R and cabe(x, y)]
        C.sort(key=lambda q: (math.dist(q, (ax, ay)), abs(q[1 - eje] - (ax, ay)[1 - eje])))
        if C:
            V = self.J('local s,f=game.surfaces.nauvis,game.forces.player local o={} for i,p in ipairs(helpers.json_to_table(%s)) do if s.can_place_entity{name="land-mine",position=p,force=f,build_check_type=defines.build_check_type.manual_ghost,forced=true} then o[#o+1]=i end end rcon.print(helpers.table_to_json(o))' % texto_lua(C)); C = [C[i - 1] for i in l_(V)]
        def separa(L):
            S = []
            for q in L:
                if all(math.dist(q, p) >= 3 for p in S): S.append(q)
                if len(S) == k: break
            return S
        S = separa(C)
        if len(S) < k:      # una cuadrícula desplazada puede aprovechar mejor un hueco irregular
            S = max([S, *(separa(sorted(C, key=lambda q: (math.floor(q[0]) % 3, math.floor(q[1]) % 3) != (i, j))) for i in range(3) for j in range(3))], key=len)
        if len(S) < k: raise NoSePuede(f"there is room for only {len(S)} land mines next to {n}")
        ini = self.mano_seg
        def vigila():
            if self.mano_seg != ini:
                cabe = segura(); quedan = sum(cabe(math.floor(x), math.floor(y)) for x, y in S)
                if quedan < k: raise NoSePuede(f"only {quedan} of the chosen spots are still safe after crafting")
        E = [{"name": "land-mine", "x": x, "y": y, "dir": 0} for x, y in S]; gasto = self.construye(E, al_colocar=True, antes=vigila)
        t = self.nueva(clase="defence", item="land-mine", por_min=k, destino=n, caja=self._caja_de(E), piezas=self._lista(E))
        return f"PLACED: {t} is a field of {k} land mines that protect {n}, {self.donde(t)}. They need no power or ammunition.", gasto
    def defiende(self, n, k, tipo=None):
        """Torretas con munición donde han atacado hace poco a una construcción; si no la han atacado, a su lado, hacia el nido más cercano (nunca dentro de su alcance ni avanzando al reforzar una defensa)."""
        if tipo is None: tipo = "gun-turret"
        minas = tipo == "land-mine"
        if tipo not in ("gun-turret", "laser-turret", LANZALLAMAS, "land-mine"): raise NoSePuede(f"kind must be gun-turret, laser-turret, {LANZALLAMAS} or land-mine")
        if not 1 <= k <= (50 if minas else 12): raise NoSePuede("between 1 and 50 land mines or between 1 and 12 turrets, depending on kind")
        f = self.F[n]; T = self.mod("materiales") or {}; es_def = f["clase"] == "defence"; laser = tipo == "laser-turret"; fuego = tipo == LANZALLAMAS
        if minas or T.get(tipo, 0) < k:
            self.C.refresca()
            if not self.C.d["recetas"].get(tipo, {}).get("ok"): raise NoSePuede(f"{tipo} is not unlocked yet (technology {self.C.tec.get(tipo)})")
        mias = {(q[1], q[2]) for q in f["piezas"]}; A = self.mod("caidos").get("ataques") or []; A = [q[:2] for q in A if (q[0], q[1]) in mias][-12:] if isinstance(A, list) else []
        x0, y0, x1, y1 = (int(v) for v in f["caja"])
        centro = ((x0 + x1) / 2, (y0 + y1) / 2)
        if minas: return self._campo(n, k, centro, f["caja"], A[-1] if A else None)
        if A: a = A[-1]; A = [q for q in A if math.dist(q, a) < 12]; x0, y0, x1, y1 = (int(g(q[i] for q in A)) for g, i in ((min, 0), (min, 1), (max, 0), (max, 1)))
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; lim = 12 if es_def else 9; en = self._enemigos()
        pts = A or [(e["x"], e["y"]) for e in self.caidos().get(n, ()) if "x" in e and "y" in e] or ([p[1:3] for p in f["piezas"]] if es_def and f.get("piezas") else [(cx, cy)])
        if (mal := min((p for q in pts if (p := self._en_peligro(q[0], q[1], en, es_def))), default=None)):
            d, r, nom = mal; raise NoSePuede(f"{n} is within range of an enemy nest or worm ({nom} {d:.0f} tiles away{f', range {r:.0f} plus a margin of 2.5' if r else ''}): turrets placed safely outside its range cannot protect {n}; use clear_nests near {n}" + (f" or dismantle {n}" if es_def else ""))
        M = self.mapa((x0 - 16, y0 - 16, x1 + 16, y1 + 16)); lleno = self._libre(M)(M.lleno); N = sorted(en, key=lambda q: math.dist(q[:2], (cx, cy)))[:1]
        cerca = [e for e in en if max(x0 - e[0], e[0] - x1, y0 - e[1], e[1] - y1) < e[2] + lim + 2]
        lejos = lambda x, y: max(x0 - x, x - x1, y0 - y, y - y1); C0 = [(x, y) for x in range(x0 - lim, x1 + lim + 1) for y in range(y0 - lim, y1 + lim + 1) if 2 <= lejos(x, y) <= lim and not lleno(x - 2, y - 2, 4, 4)]
        C = [q for q in C0 if all(math.dist(q, e[:2]) >= e[2] for e in cerca)]; peligro = len(C) < len(C0)
        if es_def and N: d0 = math.dist((cx, cy), N[0][:2]); C = [q for q in C if math.dist(q, N[0][:2]) >= d0]
        if fuego:
            if len(C) < k and peligro: raise NoSePuede(f"only {len(C)} safe spots next to {n}, outside the range of {N[0][3]}")
            nido = min(en, key=lambda e: (bool(e[3]), math.dist(e[:2], centro)), default=None)
            E_, flu, minimo = self._lanzallamas(M, C, k, centro, (cx, cy) if A else None, nido[:2] if nido else None)
            gasto = self.construye(E_); t = self.nueva(clase="defence", item=tipo, por_min=k, destino=n, fluidos=flu, caja=self._caja_de(E_), piezas=self._lista(E_))
            return f"PLACED: {t} is a group of {k} flamethrower turrets that protect {n}, {self.donde(t)}. They share one pipe connection and need {self.combustibles(self.F[t])}, with no ammunition or electricity. They fire in front of them and cannot shoot targets closer than {minimo:g} tiles.", gasto
        C.sort(key=(lambda q: math.dist(q, (cx, cy))) if es_def or not N else (lambda q: math.dist(q, N[0][:2]) + 1.6 * lejos(q[0], q[1]))); S = []
        for q in C:
            if all(math.dist(q, p) >= 4 for p in S): S.append(q)
            if len(S) == k: break
        pedidas = k; k = min(k, len(S)); corto = "" if k == pedidas else f" You asked for {pedidas}: there is room for only {k} there" + (", because the rest is within range of an enemy nest or worm." if peligro else ".")
        if not S: raise NoSePuede(f"no safe spot for turrets next to {n}: the rest are within range of an enemy nest or worm (turrets placed there would be destroyed at once)" if peligro else f"there is no room for turrets next to {n}")
        bala = None if laser else self.municion(T, 10 * k)
        kw = float(self.L('rcon.print(prototypes.entity["laser-turret"].electric_energy_source_prototype.drain * 60 / 1000)')) if laser else 0
        E = [{"name": tipo, "x": x, "y": y, "dir": 0} for x, y in S]; gasto = Counter(self.construye(E, extra={bala: 10 * k} if bala else None))
        caja = [min(x for x, _ in S) - 1, min(y for _, y in S) - 1, max(x for x, _ in S) + 1, max(y for _, y in S) + 1]
        t = self.nueva(clase="defence", item=tipo if laser else "firearm-magazine", por_min=k, conectado=[] if laser else ["power"], destino=n, caja=caja, piezas=self._lista(E))
        if laser:
            try: _, g = self.luz(t); gasto.update(g)
            except NoSePuede:
                self.mod("desmonta", piezas=self.F[t]["piezas"], deshacer=True); self.F.pop(t); self.guarda(); raise
            nota = f"They need electricity all the time ({kw:g} kW each at rest, {kw * k:g} kW total) and no ammunition."
        else:
            r = self.mod("mete", objeto=bala, cantidad=10 * k, tipos=["ammo-turret"], en=[list(q) for q in S], pagado=True)
            nota = f"Loaded {r['n']} {bala} ({r['n'] // k} each). They need no power."
        return f"PLACED: {t} is a group of {k} {tipo.replace('-', ' ')}s next to {n}, {self.donde(t)}, " + ("on the safe side of where enemies attacked it in the last 20 minutes" if A and es_def and N else "where enemies attacked it or its belts in the last 20 minutes" if A else "reinforcing it on the safe side (away from the nearest known enemy nest)" if N and es_def else "on the side of the nearest known enemy nest" if N else "there is no known enemy nest") + ". " + nota + corto, gasto
    def amuralla(self, n, capas):
        if type(capas) is not int or not 1 <= capas <= 3: raise NoSePuede("layers must be an integer from 1 to 3")
        if es_campo(self.F[n]): raise NoSePuede(f"{n} is a land mine field and needs an open approach")
        if (m := next((k for k, f in self.F.items() if f["clase"] == "wall" and f.get("destino") == n), None)):
            faltan = len(self.caidos().get(m, ())); raise NoSePuede(f"{n} already has wall {m}" + (f", with {faltan} missing pieces; repair puts them back" if faltan else ""))
        f = self.F[n]; P = f["piezas"]
        if not P: raise NoSePuede(f"{n} has no pieces to surround")
        b = self.J('''local s=game.surfaces.nauvis local x0,y0,x1,y1=math.huge,math.huge,-math.huge,-math.huge
         for _,q in pairs(helpers.json_to_table(%s)) do local p=prototypes.entity[q[1]] local e=s.find_entity(q[1],{q[2],q[3]}) local w,h=p.tile_width/2-.05,p.tile_height/2-.05 local d=q[4] or 0 if d%%8==4 then w,h=h,w end
          local b=e and e.bounding_box local a,c,x,y=q[2]-w,q[3]-h,q[2]+w,q[3]+h if b then a,c,x,y=b.left_top.x+.05,b.left_top.y+.05,b.right_bottom.x-.05,b.right_bottom.y-.05 end
          x0,y0,x1,y1=math.min(x0,a),math.min(y0,c),math.max(x1,x),math.max(y1,y) end rcon.print(helpers.table_to_json{math.floor(x0),math.floor(y0),math.floor(x1),math.floor(y1)})''' % texto_lua(P))
        caja = self._caja(b[:2], b[2:], m=16); M = self.mapa(caja)
        d = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local o={v={},l={},o={}} local A={{%d,%d},{%d,%d}} local fl=math.floor
         local function tiles(e,t,k) local b=e.bounding_box for x=fl(b.left_top.x+.05),fl(b.right_bottom.x-.05) do for y=fl(b.left_top.y+.05),fl(b.right_bottom.y-.05) do t[#t+1]={x,y,k} end end end
         for _,e in pairs(s.find_entities_filtered{area=A,force=f,type={"transport-belt","underground-belt","splitter","loader","loader-1x1","pipe","pipe-to-ground","infinity-pipe","straight-rail"}}) do
          if e.type=="straight-rail" then tiles(e,o.v,e.direction%%8) else tiles(e,o.l,e.type:find("pipe") and "pipes" or "belts") end end
         for _,e in pairs(s.find_entities_filtered{area=A,type={"wall","gate","electric-pole","train-stop","rail-signal","rail-chain-signal"}}) do tiles(e,o.o) end rcon.print(helpers.table_to_json(o))''' % caja)
        vias = {(x, y): v for x, y, v in d["v"] or []}; ocup = {(x, y): l for x, y, l in d["l"] or []}; pasos = set(vias) | M.vias_curvas | M.natural | ocup.keys()
        trabas = (M.fijo - pasos) | set(map(tuple, d["o"] or ())); E, G, huecos = [], [], Counter()
        def rodea(abierto):
            """El anillo y su caja. abierto: no se aparta de los edificios vecinos, y donde están ellos no hay muro."""
            x0, y0, x1, y1 = b[0] - 2, b[1] - 2, b[2] + 2, b[3] + 2; anillo, tapado, largas = set(), set(), set()
            for _ in range(capas):
                x0, y0, x1, y1 = x0 - 1, y0 - 1, x1 + 1, y1 + 1
                while True:
                    lados = [{(x0, y) for y in range(y0, y1 + 1)}, {(x, y0) for x in range(x0, x1 + 1)}, {(x1, y) for y in range(y0, y1 + 1)}, {(x, y1) for x in range(x0, x1 + 1)}]
                    if abierto:
                        for l, d_v in zip(lados, (N, 4, N, 4)): tapado |= l & trabas; largas |= {q for q in l if vias.get(q) == d_v}
                        break
                    a, c, u, v = (bool(l & trabas) or any(vias.get(q) == d_v for q in l) for l, d_v in zip(lados, (N, 4, N, 4)))
                    if not any((a, c, u, v)): break
                    x0, y0, x1, y1 = x0 - a, y0 - c, x1 + u, y1 + v
                    if not (M.dentro((x0, y0)) and M.dentro((x1, y1))): return None
                anillo |= set.union(*lados)
            return anillo, tapado, largas, [x0, y0, x1, y1]
        anillo, tapado, largas, (x0, y0, x1, y1) = rodea(False) or rodea(True)      # cerrado si se puede; si no, el que quepa
        for x, y in sorted(anillo - M.natural):
            c = x, y; e = {"name": "stone-wall", "x": x + .5, "y": y + .5, "dir": 0}
            if c in tapado: huecos["other buildings"] += 1
            elif c in largas: huecos["rails"] += 1
            elif c in ocup: huecos[ocup[c]] += 1
            elif c in vias and vias[c] in PUERTA and c not in M.vias_curvas: G.append({**e, "name": "gate", "dir": PUERTA[vias[c]]})
            elif c in pasos: huecos["rails"] += 1
            else: E.append(e)
        if G:
            stock = (self.mod("materiales") or {}).get("gate", 0); hay = len(G) if self.C.d["recetas"].get("gate", {}).get("ok") else stock
            if hay > stock and self.cuentas(self._cuesta(E + G), fundir=True, forzar=False)[3] and not self.cuentas(self._cuesta(E + G[:stock]), fundir=True, forzar=False)[3]: hay = stock
            huecos["rails without gates"] += max(0, len(G) - hay); E += G[:hay]
        if not E: raise NoSePuede(f"no room for wall pieces around {n}")
        en = self._enemigos()
        if (mal := min((p for e in E if (p := self._en_peligro(e["x"], e["y"], en))), default=None)):
            d, r, nom = mal; raise NoSePuede(f"the wall around {n} would be within range of an enemy nest or worm ({nom} {d:.0f} tiles away{f', range {r:.0f} plus a margin of 2.5' if r else ''})")
        gasto = self.construye(E); m = self.nueva(clase="wall", item="stone-wall", destino=n, caja=[x0, y0, x1, y1], piezas=self._lista(E), huecos=dict(+huecos))
        o = huecos.pop("other buildings", 0); h = sum(huecos.values()); o_t = f" It is not a closed ring: other buildings of yours stand in the line, so there is no wall at those {o} tiles and enemies can attack those buildings directly; wall or defend them too." if o else ""
        return f"PLACED: {m}: {self.texto_muro(m)}.{o_t}" + (f" Enemies can walk in through the openings, {100 * h // (h + len(E))}% of the ring." if h else ""), gasto

    def texto_muro(self, n, faltan=0):
        f = self.F[n]; puertas = sum(p[0] == "gate" for p in f["piezas"]); h = f.get("huecos") or {}
        return f"wall around {f['destino']}, {len(f['piezas'])} pieces ({puertas} gates), {sum(h.values())} openings" + (" where " + ", ".join(f"{k} pass ({v})" for k, v in h.items()) if h else "") + (f", {faltan} pieces missing" if faltan else "")
    def _sitios_ola(self, tx, ty, cx, cy, k, mal=()):
        """Posiciones de una oleada de hasta k torretas (filas de 4, cada 2.2 casillas) a 15 casillas de (tx, ty) hacia (cx, cy), probando 12..17 y lados si falta suelo."""
        x0, y0, x1, y1 = math.floor(tx) - 28, math.floor(ty) - 28, math.ceil(tx) + 28, math.ceil(ty) + 28
        M = self.mapa((x0, y0, x1, y1)); M.lleno |= set(mal)
        nc = self.J('local todo=remote.call("companero_ia","explorado") local s,f=game.surfaces.nauvis,game.forces.player local o={} if not todo then for a=%d,%d do for b=%d,%d do if not f.is_chunk_charted(s,{a,b}) then o[#o+1]={a,b} end end end end rcon.print(helpers.table_to_json(o))' % (x0 // 32, x1 // 32, y0 // 32, y1 // 32))
        for a, b in (nc if isinstance(nc, list) else ()): M.lleno |= {(x, y) for x in range(max(x0, a * 32), min(x1 + 1, a * 32 + 32)) for y in range(max(y0, b * 32), min(y1 + 1, b * 32 + 32))}
        lleno = self._libre(M)(M.lleno); vx, vy = cx - tx, cy - ty; ang0 = math.atan2(vy, vx) if math.hypot(vx, vy) > 1e-6 else math.pi
        nrows = math.ceil(k / 4); mejor = []
        for ang_d in (0, 25, -25, 50, -50, 75, -75, 100, -100, 125, -125, 150, -150, 180):
            a = ang0 + math.radians(ang_d); ux, uy = math.cos(a), math.sin(a); px, py = -uy, ux
            for dist in (15, 14, 16, 13, 17, 12):
                S = []
                for i in range(k):
                    r, c = divmod(i, 4); nr = min(4, k - 4 * r)
                    lat = (c - (nr - 1) / 2) * 2.2; rad = dist + (r - (nrows - 1) / 2) * 2.2
                    fx, fy = tx + ux * rad + px * lat, ty + uy * rad + py * lat; bx, by = round(fx), round(fy)
                    lim = 18.0 if r == 0 else 20.5; pos = None
                    for dx, dy in sorted(((dx, dy) for dx in range(-2, 3) for dy in range(-2, 3)), key=lambda q: (bx + q[0] - fx) ** 2 + (by + q[1] - fy) ** 2):
                        x, y = bx + dx, by + dy
                        if lleno(x - 1, y - 1, 2, 2): continue
                        if any(abs(x - qx) < 2 and abs(y - qy) < 2 for qx, qy in S): continue
                        if 4 <= math.hypot(x - tx, y - ty) <= lim: pos = (x, y); break
                    if pos: S.append(pos)
                if not any(math.hypot(x - tx, y - ty) <= 18.0 for x, y in S): continue
                if len(S) == k: return S
                if len(S) > len(mejor): mejor = S
        return mejor
    def _ataque_tanques(self, k, corre, caja, grupo, lejos, max_min):
        estado = lambda: self.mod("estado_ataque", tanques=True)
        if estado().get("fase") == "ataque": raise NoSePuede("a tank attack is already running")
        def plan():
            st = self.mod("plan_tanques", k=k, caja=caja, grupo=grupo, lejos=lejos)
            if st.get("error"): raise NoSePuede(st["error"])
            corre(10 / 60, lambda: estado().get("fase") != "plan")
            st = estado()
            if st.get("error"): raise NoSePuede(st["error"])
            if st.get("fase") != "listo": raise NoSePuede("no tank route to the enemy group")
            return st
        try:
            st = plan(); T = self.mod("materiales") or {}; energia = st["combustibles"]
            primero = {"rocket-fuel": 0, "solid-fuel": 1, "coal": 2}
            orden = sorted(energia, key=lambda i: (primero.get(i, 3), -energia[i], i))
            disponible = {i: T.get(i, 0) for i in orden}; combustible, deficits = [], []
            for largo in st["largos"]:
                falta = 600_000 * (60 * max_min + max(30, largo / 8)); carga = {}
                for i in orden:
                    q = min(disponible[i], math.ceil(falta / energia[i]))
                    if q: carga[i] = q; disponible[i] -= q; falta = max(0, falta - q * energia[i])
                    if not falta: break
                combustible.append(carga); deficits.append(falta)
            normal, explosiva = "cannon-shell", "explosive-cannon-shell"
            bala = next((b for minimo in (60, 20) for b in (normal, explosiva) if T.get(b, 0) >= minimo * k), normal)
            hay = T.get(bala, 0); cantidades = (min(60 * k, hay),) if hay >= 20 * k else (60 * k, 20 * k)
            fuentes = [i for i in ("coal", "solid-fuel", "rocket-fuel", "wood") if i in orden] if any(deficits) else [None]
            if not fuentes: raise NoSePuede("not enough burnable fuel for the tank trip")
            ultimo = None
            for total in cantidades:
                for fuel in fuentes:
                    cargas = [dict(c) for c in combustible]
                    for c, falta in zip(cargas, deficits):
                        if falta: c[fuel] = c.get(fuel, 0) + math.ceil(falta / energia[fuel])
                    pide = Counter({"tank": k, bala: total})
                    for c in cargas: pide.update(c)
                    try: gasto, prepara, cobra = self._paga(pide, al_colocar=True, tanques=True)
                    except NoSePuede as e: ultimo = e; continue
                    break
                else: continue
                break
            else: raise ultimo
            prepara()
            if prepara.hecho: plan()
            T = self.mod("materiales") or {}
            if any(T.get(i, 0) < q for i, q in gasto.items()): raise NoSePuede("stock changed while preparing the tank attack")
            r = self.mod("coloca_tanques", bala=bala, cargas=cargas, combustible=orden, municion=[total // k + (i < total % k) for i in range(k)])
            if r.get("error"): raise NoSePuede(r["error"])
            pago = cobra()
            self.mod("activa_tanques", salud=pago.get("salud") or [], limite=round(max_min * 3600))
            corre(max_min + 2, lambda: estado().get("fase") != "ataque")
            return estado()
        finally:
            self.mod("recoge_ataque", tanques=True, fin=True)
    def limpia_nidos(self, n, k, corre, tanques=False):
        """Destruye un grupo de nidos y gusanos conocidos cerca de la construcción n, avanzando con oleadas de k torretas que se recogen al terminar."""
        maximo = 4 if tanques else 20
        if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= maximo: raise NoSePuede(f"{'tanks' if tanques else 'turrets'} must be an integer between 1 and {maximo}")
        if tanques and (t := self._bloqueado("tank")): raise NoSePuede("tank is not unlocked yet" + t)
        punto = None if n in self.F else tuple(int(v) for v in n.split(",")); alcance = 60 if punto else 150      # un punto del mapa: solo lo que hay allí
        x0, y0, x1, y1 = punto * 2 if punto else self.F[n]["caja"]; cx, cy = self.centro() if punto else ((x0 + x1) / 2, (y0 + y1) / 2)
        dist_c = lambda x, y: math.hypot(max(x0 - x, 0, x - x1), max(y0 - y, 0, y - y1))
        en0 = self._enemigos(); lejos_de = (lambda x, y: math.dist((x, y), (cx, cy))) if punto else dist_c      # a un punto se llega desde la base
        # primero los que impiden reponer lo que le destruyeron, aunque estén lejos de su centro: es a lo que manda repair
        tapa = [(math.dist(e[:2], (q["x"], q["y"])), e, q) for q in self.caidos().get(n, ()) for e in en0 if self._en_peligro(q["x"], q["y"], [e], q.get("tipo") in ("ammo-turret", "electric-turret") or "turret" in q["name"])]
        if tapa:
            _, seed, q = min(tapa, key=lambda z: z[0]); cx, cy = q["x"], q["y"]; malos = {e[:2] for _, e, _ in tapa}; lejos_de = lambda x, y: ((x, y) not in malos, math.dist((x, y), (cx, cy)))
        else: seed = min((e for e in en0 if dist_c(e[0], e[1]) <= alcance), key=lambda e: dist_c(e[0], e[1]), default=None)
        if not seed: raise NoSePuede(f"no known enemy nest or worm within {alcance} tiles of {n}")
        grupo, resto, pila = [seed], [e for e in en0 if e is not seed], [seed]
        while pila:
            a = pila.pop(); vec = [e for e in resto if math.dist(e[:2], a[:2]) < 30]
            for e in vec: resto.remove(e)
            pila += vec; grupo += vec
        es_de = lambda e, L: any(e[4] == g[4] and math.dist(e[:2], g[:2]) < .5 for g in L)
        quedan = lambda en: [g for g in grupo if es_de(g, en)]
        MAX_MIN = 6.0; ataque_min = 0.0
        quienes = lambda L: ", ".join(f"{c} {nom}" for nom, c in Counter(e[4] for e in L).most_common())
        if tanques:
            orden = sorted(grupo, key=lambda e: lejos_de(*e[:2])); hasta = lambda c: math.hypot(max(c[0] - seed[0], 0, seed[0] - c[2]), max(c[1] - seed[1], 0, seed[1] - c[3]))
            sale = min([f["caja"] for f in self.F.values()] or [list(self.centro()) * 2], key=hasta) if punto else self.F[n]["caja"]; lejos = hasta(sale)      # a un punto van desde lo más cercano que haya
            st = self._ataque_tanques(k, corre, sale, orden, lejos > 150, MAX_MIN)
            vivos = quedan(self._enemigos()); bajas = [e for e in grupo if e not in vivos]
            resultado = "CLEARED:" if not vivos else "STOPPED:"
            salud = ", ".join(f"{s:.1%}" for s in st.get("salud") or []) or "none"
            return (f"{resultado} destroyed {quienes(bajas) or 'none'} near {n} ({st['ticks'] / 3600:.1f} min). "
                    f"Still standing: {quienes(vivos) or 'none'}. Lost {st['perdidos']} tank{'s' if st['perdidos'] != 1 else ''}, used {st['tiros']} {st['bala']}. "
                    f"Returned tank health: {salud}. {st['motivo']}." + (f" There were up to {st['bichos']} biters and spitters around a tank at once: that many destroy tanks in seconds, and waves of many gun turrets hold better against them." if st["perdidos"] and (st.get("bichos") or 0) >= 20 else ""))
        vivos, saltados, olas, sin_baja, perdidas, usadas = list(grupo), set(), 0, 0, 0, Counter()
        motivo, ult_bala, bichos = "", "firearm-magazine", 0
        # una reserva para varias oleadas antes de empezar: si se para a fabricar entre una y otra, el nido se rehace y se pierde lo ganado
        T = self.mod("materiales"); T = T if isinstance(T, dict) else {}
        for j in range(min(3, 1 + len(grupo) // 4), 1, -1):
            pide = {"gun-turret": j * k, "firearm-magazine": 0 if T.get("piercing-rounds-magazine", 0) >= 10 * j * k else 10 * j * k}
            if all(T.get(i, 0) >= n for i, n in pide.items()): break
            try: _, prepara, _ = self._paga(pide)
            except NoSePuede: continue
            prepara(); break
        try:
            while vivos:
                if MAX_MIN - ataque_min <= .05: motivo = "reached the 6-minute limit"; break
                cands = sorted((g for g in vivos if g[:2] not in saltados), key=lambda g: lejos_de(g[0], g[1]))
                if not cands:
                    if not olas: raise NoSePuede(f"no free ground within reach of the enemy group near {n}")
                    motivo = "no free ground within reach of the remaining targets"; break
                t = cands[0]; tx, ty = t[0], t[1]; mal_s = set(); S = None
                for _ in range(3):
                    S = self._sitios_ola(tx, ty, cx, cy, k, mal_s)
                    if not S: break
                    m = len(S); T = self.mod("materiales"); T = T if isinstance(T, dict) else {}
                    bala = ult_bala = self.municion(T, 10 * m)
                    try: self.construye([{"name": "gun-turret", "x": x, "y": y, "dir": 0} for x, y in S], extra={bala: 10 * m}, ataque=True); break
                    except NoSePuede as e:
                        if "the game refuses these pieces" in str(e):
                            mal_s |= {(x + dx, y + dy) for x, y in S for dx in (-1, 0) for dy in (-1, 0)}; S = None; continue
                        if not olas: raise
                        motivo = f"ran out of turrets or ammunition ({e})"; S = None; break
                if motivo: break
                if not S: saltados.add(t[:2]); continue
                olas += 1; m = len(S); cargadas = 0
                bichos = int(self.L('rcon.print(game.surfaces.nauvis.count_entities_filtered{type="unit",force="enemy",position={%f,%f},radius=50})' % (sum(q[0] for q in S) / m, sum(q[1] for q in S) / m)) or 0)
                try:
                    cargadas = self.mod("mete", objeto=bala, cantidad=10 * m, tipos=["ammo-turret"], en=[list(q) for q in S], pagado=True)["n"]
                    st = {"v": m, "cb": m, "r": 1, "u": 0}
                    for _ in range(8):
                        if (q := MAX_MIN - ataque_min) <= 0: break
                        ataque_min += corre(min(5 / 60, q)); st = self.mod("estado_ataque")
                        if not st["v"] or (not st["r"] and not st["u"]) or (not st["cb"] and not st["u"]): break
                    while st["v"] and st["u"] and (q := MAX_MIN - ataque_min) > 0:
                        ataque_min += corre(min(5 / 60, q)); st = self.mod("estado_ataque")
                finally:
                    rec = self.mod("recoge_ataque")
                    dev = rec.get("devuelto") if isinstance(rec.get("devuelto"), dict) else {}
                    perdidas += max(0, m - dev.get("gun-turret", 0))
                    usadas[bala] += max(0, cargadas - dev.get(bala, 0))
                en_now = self._enemigos(); nuevos_v = quedan(en_now)
                if len(nuevos_v) < len(vivos): sin_baja = 0; saltados.clear()
                else: sin_baja += 1
                vivos = nuevos_v
                if vivos and sin_baja >= 2: motivo = "2 waves in a row destroyed nothing"; break
        finally:
            self.mod("recoge_ataque", fin=True)
        el = ataque_min; en_fin = self._enemigos(); vivos = quedan(en_fin)
        bal_txt = ", ".join(f"{c} {b}" for b, c in usadas.items() if c) or f"0 {ult_bala}"
        otros = [e for e in en_fin if not es_de(e, grupo) and dist_c(e[0], e[1]) <= alcance]
        mas = f" ({len(otros)} more known enemy nests or worms remain within {alcance} tiles of {n}.)" if otros else ""
        if not vivos:
            return f"CLEARED: destroyed {quienes(grupo)} near {n} in {olas} wave{'s' * (olas != 1)} ({el:.1f} min). Lost {perdidas} gun-turret, used {bal_txt}.{mas}"
        pocas = ""
        if perdidas and olas and bichos:
            hay_p = (self.mod("materiales") or {}).get("piercing-rounds-magazine", 0)
            pocas = f" There were {bichos} biters and spitters around the last wave of {k} turrets: they destroy a wave that cannot kill them fast enough." + (f" It used {ult_bala}; piercing-rounds-magazine hits much harder and is used by itself when stock has {10 * k} for a wave (there are {hay_p}{', and ' + ' and '.join(hace) + ' makes it: connect it to stock' if (hace := [q for q, g in self.F.items() if g['item'] == 'piercing-rounds-magazine' and g['sale'] and g['clase'] == 'factory' and not g.get('cofre') and g.get('destino') != 'stock'][:2]) else ''})." if ult_bala != "piercing-rounds-magazine" else "") + (" More turrets per wave (up to 20) also kill faster." if k < 20 else "")
        return f"STOPPED: {motivo or 'attack ended'}; destroyed {len(grupo) - len(vivos)} of {len(grupo)} near {n} in {olas} wave{'s' * (olas != 1)} ({el:.1f} min). Still standing: {quienes(vivos)}. Lost {perdidas} gun-turret, used {bal_txt}.{pocas}{mas}"
    def _conocidos(self, chunks):
        """{(cx, cy): cuántos de los 841 bloques (29x29) alrededor de cada bloque ya son conocidos}."""
        L = sorted(set(chunks))
        if not L: return {}
        r = self.J('local s,f=game.surfaces.nauvis,game.forces.player local todo=remote.call("companero_ia","explorado") local m,o={},{} local function ok(a,b) local k=a*100000+b local z=m[k] if z==nil then local c={a,b} z=f.is_chunk_charted(s,c) or (todo and s.is_chunk_generated(c)) or false m[k]=z end return z end for _,q in pairs(helpers.json_to_table(%s)) do local a,b,v=q[1],q[2],0 for i=-14,14 do for j=-14,14 do if ok(a+i,b+j) then v=v+1 end end end o[#o+1]=v end rcon.print(helpers.table_to_json(o))' % texto_lua([list(c) for c in L]))
        return dict(zip(L, r)) if isinstance(r, list) else {}
    def radar(self, hacia):
        """Un radar con luz en el borde de la base que mira hacia ese lado."""
        T = self.mod("materiales"); T = T if isinstance(T, dict) else {}
        if not self.C.d["recetas"].get("radar", {}).get("ok") and not T.get("radar"): raise NoSePuede("radar is not unlocked yet:" + self._bloqueado("radar"))
        dirs = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0), "base": (0, 0)}
        if hacia not in dirs: raise NoSePuede("toward is north, south, east, west or base")
        cx, cy = self.centro(); P = self.postes((cx - 400, cy - 400, cx + 400, cy + 400)); luz = Counter({p[2]: p[5] for p in P if p[5]})
        if not luz: raise NoSePuede("a radar needs electricity and there is no network with generators; build a power_plant first")
        red = luz.most_common(1)[0][0]
        N = self.J('local todo=remote.call("companero_ia","explorado") local o={} for _,e in pairs(game.surfaces.nauvis.find_entities_filtered{type={"unit-spawner","turret"},force="enemy"}) do if todo or game.forces.player.is_chunk_charted(game.surfaces.nauvis,{math.floor(e.position.x/32),math.floor(e.position.y/32)}) then o[#o+1]={e.position.x,e.position.y} end end rcon.print(helpers.table_to_json(o))'); N = N if isinstance(N, list) else []
        seg = [p for p in P if p[2] == red and all(math.dist(p[:2], q) >= 60 for q in N)]
        if not seg: raise NoSePuede("no free spot for a radar near the poles of that side of the base" + (" that is far enough from the enemy nests" if N else ""))
        def en_lado(h):
            dx, dy = dirs[h]
            if h == "base": d0 = min(math.dist(p[:2], (cx, cy)) for p in seg); return sorted((p for p in seg if math.dist(p[:2], (cx, cy)) <= d0 + 120), key=lambda p: math.dist(p[:2], (cx, cy)))
            b = max(p[0] * dx + p[1] * dy for p in seg); return sorted((p for p in seg if b - (p[0] * dx + p[1] * dy) <= 120 or (p[0] - cx) * dx + (p[1] - cy) * dy >= 0), key=lambda p: (-(p[0] * dx + p[1] * dy), math.dist(p[:2], (cx, cy))))
        ch = lambda p: {(a, b) for a in {(math.floor(p[0]) - 10) // 32, (math.floor(p[0]) + 10) // 32} for b in {(math.floor(p[1]) - 10) // 32, (math.floor(p[1]) + 10) // 32}}
        lado = en_lado(hacia); K = self._conocidos({c for p in seg for c in ch(p)}); tope = 841 - 15
        vistos, mejor_v, sin_sitio = [], 841, False
        for p in lado:
            if any(math.dist(p[:2], q) < 12 for q in vistos): continue
            if (mv := min(K[c] for c in ch(p))) > tope: mejor_v = min(mejor_v, mv); continue
            vistos.append(p[:2]); x0, y0 = math.floor(p[0]), math.floor(p[1]); M = self.mapa((x0 - 14, y0 - 14, x0 + 14, y0 + 14))
            C0 = [(x, y) for x in range(x0 - 10, x0 + 11) for y in range(y0 - 10, y0 + 11) if not any((x + i, y + j) in M.lleno or (x + i, y + j) in M.mineral for i in range(-2, 3) for j in range(-2, 3))]
            C = [(x, y) for x, y in C0 if K[x // 32, y // 32] <= tope]
            if C: break
            if C0: mejor_v = min(mejor_v, *(K[x // 32, y // 32] for x, y in C0))
            else: sin_sitio = True
            if len(vistos) == 30: raise NoSePuede("no free spot for a radar near the poles of that side of the base")
        else:
            if sin_sitio: raise NoSePuede("no free spot for a radar near the poles of that side of the base" + (" that is far enough from the enemy nests" if N else ""))
            otros = [h for h in ("north", "south", "east", "west") if h != hacia and any(min(K[c] for c in ch(p)) <= tope for p in en_lado(h))]
            donde = "around the base" if hacia == "base" else f"on the {hacia} side of the base"
            fin = f"; unexplored land remains within reach on the {', '.join(otros)} side{'s' if len(otros) > 1 else ''}" if otros else "; the rest of the base is also explored within reach of its poles"
            raise NoSePuede(f"{'all land' if mejor_v >= 841 else 'almost all land'} within reach of the poles {donde} is already explored ({mejor_v} of 841 pieces of land known{'' if mejor_v >= 841 else f', only {841 - mejor_v} left'}), so a radar there would uncover {'nothing new' if mejor_v >= 841 else 'almost nothing'}{fin}")
        x, y = min(C, key=lambda c: math.dist(c, p[:2])); v = K[x // 32, y // 32]; E_ = [{"name": "radar", "x": x + .5, "y": y + .5, "dir": 0}]; g = Counter(self.construye(E_)); n = self.nueva(clase="radar", item="radar", por_min=0, conectado=[], caja=self._caja_de(E_), piezas=self._lista(E_)); self.instante()
        try: g.update(self.luz(n)[1]); t = " It has power."
        except NoSePuede as e: t = f" But it has no power yet: {e}. Use power on {n}."
        return f"PLACED: {n} is a radar {self.donde(n)}.{t} {v} of the 841 pieces of land (32x32 tiles) within its reach are already known; {'once powered, ' if 'no power' in t else ''}it uncovers the other {841 - v} at about one every half minute; wait and look at the status.", dict(g)
    def explora(self, n):
        """Cómo va un radar: lo que ha descubierto y lo que le queda a su alcance."""
        x, y = self.F[n]["piezas"][0][1:3]
        r = self.J('local s,f=game.surfaces.nauvis,game.forces.player local todo=remote.call("companero_ia","explorado") local e=s.find_entity("radar",{%s,%s}) local a,b=math.floor(%s/32),math.floor(%s/32) local v=0 for i=-14,14 do for j=-14,14 do local c={a+i,b+j} if f.is_chunk_charted(s,c) or (todo and s.is_chunk_generated(c)) then v=v+1 end end end rcon.print(helpers.table_to_json{v=v,w=e and e.status==defines.entity_status.working or false,p=e and e.energy>0 or false,e=e~=nil})' % (x, y, x, y))
        est = "is NOT exploring, because the radar itself is gone" if not r["e"] else ("has no electricity" if r["v"] >= 841 else "is NOT exploring, for lack of electricity") if not (r["w"] or r["p"]) else "has finished exploring (nothing new left within its reach)" if r["v"] >= 841 else "is exploring"
        return f" It {est}: {r['v']} of the 841 pieces of land (32x32 tiles) within its reach are known."
    def taladros(self):
        """[[x, y, mena, mineral que le toca, lo que gasta por minuto, lo que saca por minuto], ...] de cada taladro. El mineral al que llegan varios se reparte entre ellos."""
        d = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local T,U={},{}
         for _,e in pairs(s.find_entities_filtered{type="mining-drill",force=f}) do local P=e.prototype local c=P.resource_categories or {} if not c["basic-fluid"] then local L,Q,V={},{},{} for _,m in pairs(s.find_entities_filtered{type="resource",area=e.mining_area}) do local mp=m.prototype.mineable_properties if c[m.prototype.resource_category] and not m.prototype.infinite_resource then local k=m.position.x..","..m.position.y U[k]=(U[k] or 0)+1 L[#L+1]={k,m.amount,m.name,mp.mining_time} Q[m.name]=(Q[m.name] or 0)+m.amount end end
          local it,n="",0 for k,v in pairs(Q) do if v>n then it,n=k,v end end local mt=1 for _,q in pairs(L) do if q[3]==it then mt=q[4] end end local vel=60*P.mining_speed*(1+(e.speed_bonus or 0))/mt local ok,g=pcall(function() return P.resource_drain_rate_percent end) T[#T+1]={e.position.x,e.position.y,it,vel*(ok and g or 100)/100,vel*(1+(e.productivity_bonus or 0)),L} end end
         local o={} for _,t in pairs(T) do local a=0 for _,q in pairs(t[6]) do if q[3]==t[3] then a=a+q[2]/U[q[1]] end end o[#o+1]={t[1],t[2],t[3],a,t[4],t[5]} end rcon.print(helpers.table_to_json(o))''')
        return d if isinstance(d, list) else []
    def reservas(self):
        """Lo mismo, por minas: {mina, o None para los taladros sueltos: {mena: [[mineral, gasto, saca], ...]}}."""
        de = {(p[1], p[2]): n for n, f in self.F.items() if f["clase"] == "mine" for p in f["piezas"] if "mining-drill" in p[0]}; r = {}
        for x, y, it, a, g, v in self.taladros():
            n = de.get((x, y)); r.setdefault(n, {}).setdefault(it or (self.F[n]["item"] if n else ""), []).append([a, g, v])
        return r
    @staticmethod
    def ritmo_en(L, h):
        """Lo que sacan por minuto esos taladros dentro de h horas de juego sin parar."""
        return sum(v for a, g, v in L if a > 0 and a >= g * 60 * h)
    @staticmethod
    def dura(L):
        """(horas hasta quedarse en la mitad, horas hasta el final) trabajando sin parar."""
        H = sorted((a / g / 60, v) for a, g, v in L if a > 0 and g > 0); tot = sum(v for _, v in H); fuera = 0
        for h, v in H:
            fuera += v
            if fuera >= tot / 2: return h, H[-1][0]
        return 0, 0
    def texto_reserva(self, L):
        """Lo que queda bajo los taladros de una mina y cuánto dura, para la IA."""
        q = sum(a for a, _, _ in L)
        if q < 1: return "Nothing is left under its drills: dismantle it, which returns its pieces"
        m, f = self.dura(L); t = lambda h: f"{h * 60:.0f} min" if h < 1 else f"{h:.1f} h" if h < 10 else f"{h:.0f} h"; s = sum(a <= 0 for a, _, _ in L)
        return f"About {f'{q / 1000:.{0 if q >= 10000 else 1}f}k' if q >= 1000 else f'{q:.0f}'} ore left under its drills: without pause it " + (f"runs out in {t(f)} of game" if f <= m * 1.05 else f"gives half of what it gives now in {t(m)} of game, and nothing in {t(f)}") + (f". {s} of its {len(L)} drills already have none" if s else "")
    def veta(self, *minas):
        """La veta de una o varias minas: cuánto queda en toda ella, a cuánto no llega ningún taladro y cuántos más caben."""
        item = self.F[minas[0]]["item"]; K = [self.F[n]["caja"] for n in minas]; a, b = (min(k[i] for k in K) for i in (0, 1)); c, e = (max(k[i] for k in K) for i in (2, 3)); R = 160
        d = self.J('''local todo=remote.call("companero_ia","explorado") local s,f=game.surfaces.nauvis,game.forces.player local o={v={},a={}} local A={{%d,%d},{%d,%d}}
         for _,e in pairs(s.find_entities_filtered{type="resource",area=A}) do local es=false for _,q in pairs(e.prototype.mineable_properties.products or {}) do if q.name=="%s" then es=true end end if es and (todo or f.is_chunk_charted(s,{math.floor(e.position.x/32),math.floor(e.position.y/32)})) then o.v[#o.v+1]={math.floor(e.position.x),math.floor(e.position.y),e.amount} end end
         for _,e in pairs(s.find_entities_filtered{type="mining-drill",area=A,force=f}) do local a=e.mining_area o.a[#o.a+1]={a.left_top.x,a.left_top.y,a.right_bottom.x,a.right_bottom.y} end rcon.print(helpers.table_to_json(o))''' % (a - R, b - R, c + R, e + R, item))
        N = {(x, y): q for x, y, q in (d["v"] if isinstance(d["v"], list) else [])}; faltan = set(N); pila = [q for q in N if any(k[0] - 8 <= q[0] <= k[2] + 8 and k[1] - 8 <= q[1] <= k[3] + 8 for k in K)]; faltan -= set(pila); veta = set(pila)
        while pila: x, y = pila.pop(); k = {(x + i, y + j) for i in range(-3, 4) for j in range(-3, 4)} & faltan; faltan -= k; veta |= k; pila += k
        if not veta: return ""
        ya = {q for x0, y0, x1, y1 in (d["a"] if isinstance(d["a"], list) else []) for x in range(math.floor(x0), math.ceil(x1)) for y in range(math.floor(y0), math.ceil(y1)) if (q := (x, y)) in veta}; sin = {q for q in veta - ya if N[q] >= 100}; k = 0
        if sin:
            X, Y = [q[0] for q in sin], [q[1] for q in sin]; lleno = set(self.mapa((min(X) - 4, min(Y) - 4, max(X) + 4, max(Y) + 4)).lleno)
            for y in range(min(Y) - 2, max(Y) + 1):
                for x in range(min(X) - 2, max(X) + 1):
                    z = {(x + i, y + j) for i in range(3) for j in range(3)}
                    if not z & lleno and sum((x + i, y + j) in sin for i in range(-1, 4) for j in range(-1, 4)) >= 9: k += 1; lleno |= z
        fuera = sum(N[q] for q in veta - ya); otra = (getattr(self, "veta_cerca", None) or {}).get(item)
        return f"Its whole patch has {sum(N[q] for q in veta) / 1000:.0f}k {item} left, {fuera / 1000:.0f}k of it out of reach of your drills. " + (f"There is ground for {k} more drills at most, and their belts need some of it" if k else f"No more drills fit on it, so more {item} means another patch") + (f". Free patch nearest to the base: {otra}" if otra else f". No free patch of {item} is known" if not k else "") + "."
    def vetas_libres(self, separa=False):
        """Vetas conocidas sin taladros y pozos libres, hasta 1000 casillas de la base: textos (o (minables, otras) si separa=True)."""
        cx, cy = self.centro()
        d = self.J('''local todo=remote.call("companero_ia","explorado") local s,f=game.surfaces.nauvis,game.forces.player local cats=prototypes.entity["electric-mining-drill"].resource_categories or {} local o={} local m={}
         for _,e in pairs(s.find_entities_filtered{type="mining-drill",force=f}) do local ec=e.prototype.resource_categories or {} for c in pairs(cats) do if ec[c] then m[math.floor(e.position.x/32).." "..math.floor(e.position.y/32)]=true end end end
         for _,e in pairs(s.find_entities_filtered{type="resource",position={%d,%d},radius=1000}) do local x,y=math.floor(e.position.x/32),math.floor(e.position.y/32) if todo or f.is_chunk_charted(s,{x,y}) then local mp=e.prototype.mineable_properties local fl=e.prototype.resource_category=="basic-fluid" if not fl then for _,pr in pairs(mp.products or {}) do if pr.type=="fluid" then fl=true end end end
          if not fl or s.count_entities_filtered{type="mining-drill",position=e.position,radius=1.5,limit=1}==0 then local k=e.name.." "..x.." "..y local q=o[k] if q==nil then q={n=e.name,x=x,y=y,a=0,c=0,sx=0,sy=0,t=not fl and (m[x.." "..y] or false) or false,ok=cats[e.prototype.resource_category] and not mp.required_fluid or false,rf=mp.required_fluid,fl=fl} o[k]=q end q.a=q.a+e.amount q.c=q.c+1 q.sx=q.sx+e.position.x q.sy=q.sy+e.position.y end end end
         local z={} for _,q in pairs(o) do z[#z+1]=q end rcon.print(helpers.table_to_json(z))''' % (cx, cy)); T = {(q["n"], q["x"], q["y"]): q for q in d} if isinstance(d, list) else {}; r, otras = [], []
        while T:
            k = next(iter(T)); pila = [k]; v = [T.pop(k)]
            while pila: i, x, y = pila.pop(); c = [z for a in (-1, 0, 1) for b in (-1, 0, 1) if (z := (i, x + a, y + b)) in T]; v += [T.pop(z) for z in c]; pila += c
            if any(q["t"] for q in v): continue
            c = sum(q["c"] for q in v); a = sum(q["a"] for q in v); x, y = round(sum(q["sx"] for q in v) / c), round(sum(q["sy"] for q in v) / c); fl = v[0].get("fl") or k[0] in self.C.d["fluidos"]; req = v[0].get("rf")
            (r if v[0].get("ok") and not fl else otras).append((a, f"{k[0]}, {c} wells around ({x},{y})" if fl else f"{v[0]['n']} {a / 1000:.0f}k{f' (needs {req})' if req else ''} around ({x},{y})", math.dist((x, y), (cx, cy))))
        fmt = lambda L: [f"{t}, {d:.0f} tiles away" for _, t, d in sorted(L, key=lambda q: q[2])[:10]]; self.veta_cerca = {}
        for _, t, u in sorted(r, key=lambda q: q[2]): self.veta_cerca.setdefault(t.split(" ")[0], f"{t.split(' ', 1)[1]}, {u:.0f} tiles away")
        return (fmt(r), fmt(otras)) if separa else fmt(r + otras)
    def torretas(self, n): f = self.F[n]; en = [p[1:3] for p in f.get("piezas", ()) if "turret" in p[0]]; return self.mod("torretas", tipo={"laser-turret": "electric-turret", LANZALLAMAS: "fluid-turret"}.get(f["item"], "ammo-turret"), **({"en": en} if en else {"area": [f["caja"][:2], f["caja"][2:]]}))
    def minas_vivas(self, n):
        P = [p[1:3] for p in self.F[n]["piezas"] if p[0] == "land-mine"]
        return self.mod("torretas", tipo="land-mine", en=P)["n"] if P else 0
    def texto_minas(self, n, vivas=None):
        f = self.F[n]; k = self.minas_vivas(n) if vivas is None else vivas; protege = f" that protect {f['destino']}" if f.get("destino") else ""
        return f"{k} of {f['por_min']} land mines left{protege}. The repair action lays spent mines again"
    agotados = {}; usa_plano = None      # usa_plano: el que se está conectando, que sí puede usar sus casillas reservadas
    def sitios_atacados(self, S):
        """[(construcción, ataques separados, piezas)] de los sitios donde el enemigo ha vuelto en las últimas 3 horas, de más a menos."""
        S = {tuple(int(v) for v in k.split(",")): L for k, L in S or []}; r = {}
        if not S: return []
        C = {k: Counter() for k in S}
        for n, f in self.F.items():
            for q in f["piezas"]:
                if (k := (math.floor(q[1] / 32), math.floor(q[2] / 32))) in C: C[k][n] += 1
        for k, c in C.items():
            if c: r.setdefault(c.most_common(1)[0][0], []).extend(S[k])
        o = []
        for n, L in r.items():      # el mismo ataque puede romper en dos trozos del mapa a la vez
            a, fin = 0, None
            for q in sorted(L): a += fin is None or q[0] - fin >= 18000; fin = max(fin or 0, q[1])
            if a > 1: o.append((n, a, sum(q[2] for q in L)))
        return sorted(o, key=lambda q: (-q[1], -q[2]))
    def caidos(self, gastadas=False):
        """Piezas que siguen faltando. Las minas gastadas solo se incluyen al reponerlas."""
        m = self.mod("caidos"); L = m["l"] or []; de = {(q[1], q[2]): n for n, f in self.F.items() for q in f["piezas"] if q[0] != "land-mine"}; r = {}
        campos = {n: f for n, f in self.F.items() if es_campo(f)}
        protegidas = {n: f for n, f in self.F.items() if f.get("clase") == "wall" or es_lanzallamas(f)}
        exactas = {(q[0], q[1], q[2]): n for n, f in {**protegidas, **campos}.items() for q in f["piezas"]}
        for q in L if isinstance(L, list) else []:
            n = exactas.get((q["name"], q["x"], q["y"]))
            if q["name"] == "land-mine":
                if not q.get("enemigo") and not (gastadas and n in campos): continue
            elif n is None: n = de.get((q["x"], q["y"]))
            r.setdefault(n, []).append(q)
        ya = {(q["x"], q["y"]) for piezas in r.values() for q in piezas}
        P = [(n, e) for n, f in self.F.items() if f.get("silo") for e in f["silo"]["piezas"] if (e["x"], e["y"]) not in ya]
        ya_n = {(e["name"], e["x"], e["y"]) for L in r.values() for e in L}
        P += [(n, {"name": p[0], "x": p[1], "y": p[2], "dir": p[3] if len(p) > 3 else 0}) for n, f in protegidas.items() for p in f["piezas"] if (f["clase"] == "wall" or p[0] in (LANZALLAMAS, "pipe", "pipe-to-ground")) and tuple(p[:3]) not in ya_n]
        if gastadas: P += [(n, {"name": p[0], "x": p[1], "y": p[2], "dir": 0}) for n, f in campos.items() for p in f["piezas"] if tuple(p[:3]) not in ya_n]
        if P:
            V = self.J('local s=game.surfaces.nauvis local o={} for i,p in ipairs(helpers.json_to_table(%s)) do if s.count_entities_filtered{name=p.name,position={p.x,p.y},radius=.3,force="player",limit=1}==0 then o[#o+1]=i end end rcon.print(helpers.table_to_json(o))' % texto_lua([e for _, e in P]))
            for i in l_(V):
                n, e = P[i - 1]; r.setdefault(n, []).append({**e, "tipo": e["name"], "tick": 0})
        self.agotados = {}      # lo que no vale la pena reponer: ya no queda mineral debajo
        for q in (m.get("inutiles") or []) if isinstance(m.get("inutiles"), list) else []: self.agotados.setdefault(de.get((q["x"], q["y"])), []).append(q)
        return r
    def sin_cinta(self):
        """{construcción: cintas suyas que ya no están y de las que no consta ningún ataque}: rotas antes de que el mod mirara, o quitadas por el jugador. Con su dirección, si se sabe."""
        P = [(n, q) for n, f in self.F.items() for q in f["piezas"] if q[0].endswith(("transport-belt", "underground-belt"))]; r = {}
        if not P: return r
        V = self.J('local s=game.surfaces.nauvis local o={} for i,p in pairs(helpers.json_to_table(%s)) do if s.count_entities_filtered{position=p,radius=.6,type={"transport-belt","underground-belt","splitter"},limit=1}==0 then o[#o+1]=i end end rcon.print(helpers.table_to_json(o))' % texto_lua([q[1:3] for _, q in P]))
        if not isinstance(V, list) or not V: return r
        m = self.mod("caidos"); ya = set(); bajo = {k: {(w[1], w[2]) for w in f.get("muro", ())} for k, f in self.F.items() if f.get("muro")}
        for k in ("l", "inutiles"):
            for q in (m.get(k) if isinstance(m.get(k), list) else ()):
                if q["name"] == "land-mine": continue
                ya.add((q["x"], q["y"]))
                if q.get("tipo") == "splitter" or q["name"].endswith("splitter"): dx, dy = (0, .5) if q.get("dir", 0) % 8 == 4 else (.5, 0); ya |= {(q["x"] - dx, q["y"] - dy), (q["x"] + dx, q["y"] + dy)}
        for n, q in (P[i - 1] for i in V):
            if (q[1], q[2]) in ya or any(k != n and (q[1], q[2]) in z for k, z in bajo.items()): continue
            R = {(x, y): d for L in self.F[n].get("lineas", {}).values() for x, y, d in L}; x, y = math.floor(q[1]), math.floor(q[2]); e = {"name": q[0], "x": q[1], "y": q[2]}
            if q[0].endswith("transport-belt"):
                if (x, y) in R: e["dir"] = R[x, y]
            else:      # la boca de un subterráneo: la cinta que sigue sale de ella, o la de antes entra
                for d, (dx, dy) in PASO.items():
                    if (x + dx, y + dy) in R and R[x + dx, y + dy] != (d + 8) % 16 and R.get((x - dx, y - dy)) != d: e.update(dir=d, boca="output"); break
                    if R.get((x - dx, y - dy)) == d and (x + dx, y + dy) not in R: e.update(dir=d, boca="input"); break
            r.setdefault(n, []).append(e)
        return r
    def atascos(self, n, items=None, limpia=False):
        """Las entradas de una fábrica taponadas por cosas que ella no gasta: [(material, entrada, {cosa: cuántas}, fugas)]."""
        r = []
        for e in self.F[n].get("entra") or ():
            V = set(e["lados"].values())
            if items is not None and not V & set(items): continue
            q = self.mod("atasco", x=e["c"][0], y=e["c"][1], vale=sorted({v for z in self.F[n]["entra"] for v in z["lados"].values()} | {self.F[n]["item"]}), caja=self.F[n].get("caja"), **({"limpia": True} if limpia else {}))
            if isinstance(q.get("hay"), dict) and q["hay"]: r.append((" and ".join(sorted(V)), e["c"], q["hay"], q["fugas"] if isinstance(q["fugas"], list) else []))
        return r
    def manda_fluido(self, n, fluido):
        """Las construcciones cuyas máquinas echan ese fluido a los tubos de la entrada de n."""
        c = next((x["c"] for x in self.F[n].get("fluidos") or () if x["fluido"] == fluido), None)
        L = self.mod("quien_fluido", x=c[0], y=c[1], fluido=fluido)["l"] if c else []
        return [k for k, f in self.F.items() if k != n and (b := f.get("caja")) and any(b[0] <= x <= b[2] and b[1] <= y <= b[3] for x, y in (L if isinstance(L, list) else []))]
    def restos(self, n, limpia=False):
        """Entradas de fluido de una fábrica ocupadas por otro fluido: [{quiere, hay, cuanto, poco, limpio}]."""
        B = [[*x["c"], x["fluido"]] for x in self.F[n].get("fluidos") or () if x["fluido"] in self.F[n]["conectado"]]
        r = self.mod("restos", bocas=B, **({"limpia": True} if limpia else {}))["l"] if B else []; return r if isinstance(r, list) else []
    def _desatasca(self):
        """Corta las fugas que meten cosas ajenas en la cinta de una fábrica parada y limpia esa cinta a mano."""
        bien, mal, poco = [], [], {}
        for n, f in list(self.F.items()):
            if f["clase"] != "factory": continue
            for z in self.restos(n, limpia=True):
                if z["limpio"]: bien.append(f"{n}: flushed {z['cuanto']} {z['hay']} left in its {z['quiere']} pipe, which kept the {z['quiere']} out")
                else: mal.append(f"the {z['quiere']} pipe of {n} is full of {z['hay']} ({z['cuanto']}): something puts it there, so the program does not empty it")
            for que, c, hay, fugas in self.atascos(n) if f.get("entra") else ():
                cortes = []; dentro = lambda z: any(g["clase"] == "factory" and (b := g.get("caja")) and b[0] <= math.floor(z["x"]) <= b[2] and b[1] <= math.floor(z["y"]) <= b[3] for g in self.F.values())
                for z in fugas:
                    if z["brazo"] or not dentro(z): mal.append(f"the {que} belt of {n} gets {' and '.join(z['que'])}, which it does not use, from a belt at {z['x']:.0f},{z['y']:.0f} that other things may need, so the program does not cut it: look there"); continue
                    self.mod("desmonta", piezas=[[z["name"], z["x"], z["y"]]]); cortes.append(f"{z['x']:.0f},{z['y']:.0f}")
                    for g in self.F.values(): g["piezas"] = [p for p in g.get("piezas") or [] if (p[1], p[2]) != (z["x"], z["y"])]
                if len(cortes) < len(fugas): continue
                self.atascos(n, limpia=True); self.guarda()
                if not cortes and sum(hay.values()) < 20: poco[n] = poco.get(n, 0) + sum(hay.values()); continue
                bien.append(f"{n}: took {', '.join(f'{k} {i}' for i, k in hay.items())} off its {que} belt, which it does not use" + (f", and cut the belt end at {' and '.join(cortes)} that was putting them there" if cortes else ""))
        if poco: bien.append(f"took {sum(poco.values())} stray things that nothing used off the input belts of {', '.join(poco)}")
        return bien, mal
    def repara(self):
        """Repone lo destruido y pone bombas en las redes de tubos que se han hecho demasiado largas."""
        err = None
        try: t, g = self._repone()
        except NoSePuede as e: t, g, err = "", {}, e
        bt, mt, gt = self._repone_trenes()
        b, m, g2 = self.acorta_tubos()
        ba, ma = self._desatasca(); b = bt + b + ba; m = mt + m + ma
        if err and not b: raise NoSePuede(str(err) + "".join(f". {q}" for q in m)) if m else err
        return " ".join([*([t] if t else []), *(f"REPAIRED: {q}" for q in b), *(f"Still wrong: {q}." for q in m)]), dict(Counter(g) + g2 + gt)
    def _repone(self):
        """Vuelve a poner lo destruido, construcción por construcción: lo que se pueda pagar."""
        C = self.caidos(gastadas=True) if self._puestos_minas() else self.caidos()
        for n, L in self.sin_cinta().items():
            if (L := [e for e in L if "dir" in e]): C.setdefault(n, []).extend(L)
        if not C: raise NoSePuede("nothing is missing: enemies have destroyed none of your pieces, or they are already back")
        en = self._enemigos()
        def usa_horno(L): g, h, _, _ = self.cuentas(self._cuesta(L), fundir=True, forzar=False); return g.get("stone-furnace", 0) + h.get("stone-furnace", 0) - self.sobra.get("stone-furnace", 0) + g.get("steel-furnace", 0) > 0
        orden = {n: usa_horno(L) for n, L in C.items()} if len(C) > 1 and any(self.cuentas(self._cuesta(L))[3] for L in C.values()) else {}      # si algo necesita fundir, lo que gasta hornos va después
        bien, mal, gasto, faltan, torr, laseres, avisos = [], [], Counter(), [], [], [], []
        es_t = lambda e: e.get("tipo") == "ammo-turret" or e["name"] == "gun-turret"; hay_t = {n: any(map(es_t, L)) for n, L in C.items()}; quiere = 10 * sum(map(es_t, sum(C.values(), [])))
        def carga():      # las torretas repuestas se cargan con 10 cargadores cada una, como al ponerlas con defend; si no alcanza, se avisa
            if not torr: return
            normal = "firearm-magazine"; carg = []; stock = self.mod("materiales") or {}
            for i, n, T in torr:
                v = self.mod("mete", objeto=normal, cantidad=10 * len(T), tipos=["ammo-turret"], en=T, mira=True); k = v["caben"]; m = min(10 * k, v["hueco"])
                bala = self.municion(stock, 10 * k) if k and not self.debe else normal
                if bala != normal:
                    self.mod("cobra", q={bala: m}); stock[bala] -= m; gasto[bala] += m
                carg.append((i, n, T, k, m, bala))
            meta = sum(m for _, _, _, _, m, b in carg if b == normal); lo = 0
            if meta and not self.debe:
                try: g, cobra = self.paga({normal: meta}); cobra(); lo = meta
                except NoSePuede:
                    a, b = 0, meta - 1
                    while a < b:
                        m = (a + b + 1) // 2
                        if (q := self.cuentas({normal: m}, fundir=True, forzar=False))[3] or self.mano_seg + self.segundos + q[2] > TOPE_MANO: b = m - 1
                        else: a = m
                    if a:
                        try: g, cobra = self.paga({normal: a}); cobra(); lo = a
                        except NoSePuede: pass
                if lo: gasto.update(g)
            queda, por = lo, meta
            for i, n, T, k, m, bala in carg:
                c = m
                if bala == normal:
                    c = min(queda, math.ceil(queda * m / por)) if por else 0; queda -= c; por -= m
                r = self.mod("mete", objeto=bala, cantidad=c, tipos=["ammo-turret"], en=T, pagado=True, por_torreta=10); p = r["n"]; perdidas = len(T) - r["presentes"]
                notas = [f"{perdidas} destroyed again before it could be loaded"] if perdidas else []
                k = min(k, r["presentes"]); m = min(m, 10 * k)
                if r["presentes"] and m:
                    notas.append(f"loaded {p // k} {bala}{' each' if k > 1 else ''}" if p >= m and p % k == 0 else f"loaded {p} {bala}" if p >= m else f"loaded only {p} {bala}" if p else "0 magazines")
                if notas: bien[i] = bien[i][:-1] + ", " + ", ".join(notas) + ")"
                if p < m:
                    es_def = n in self.F and self.F[n]["clase"] == "defence"
                    avisos.append(f"rebuilt turrets of {n or 'the rest of the base'} " + (f"got only {p} of {m} {bala}" if p else f"have 0 magazines (not enough materials for {bala})") + (f": feed {bala} to {n}" if es_def else ""))
            torr.clear()
        ini = self.mano_seg; medianos = []; antes = {(q["name"], q["x"], q["y"], q.get("tick")) for L in C.values() for q in L}
        cola = sorted(C.items(), key=lambda q: (self.F.get(q[0], {}).get("clase") != "defence" and not hay_t[q[0]], self.F.get(q[0], {}).get("clase") == "wall", q[0] is None, orden.get(q[0], False), not hay_t[q[0]], len(q[1])))      # las defensas van antes que los muros
        for i_, (n, L) in enumerate(cola):
            if not hay_t[n]: carga()
            if bien and self.mano_seg - ini > 300 and (rotas := sorted({k or "the rest of the base" for k, Q in self.caidos().items() if any(q.get("enemigo") and (q["name"], q["x"], q["y"], q.get("tick")) not in antes for q in Q)})):      # como wait: no se sigue trabajando a ciegas mientras rompen cosas
                mal.append(f"REPAIR WAS CUT SHORT after {(self.mano_seg - ini) / 60:.0f} minutes of hand work because enemies have destroyed pieces of {', '.join(rotas)} meanwhile; not started: {', '.join(k or 'the rest of the base' for k, _ in cola[i_:])}. Send repair again to go on"); break
            riesgo = [(e, p) for e in L if (p := self._en_peligro(e["x"], e["y"], en, e.get("tipo") in ("ammo-turret", "electric-turret") or "turret" in e["name"]))]
            if riesgo:
                L = [e for e in L if not self._en_peligro(e["x"], e["y"], en, e.get("tipo") in ("ammo-turret", "electric-turret") or "turret" in e["name"])]
                d, r, nom = min(p for _, p in riesgo); qr = f"{n or 'the rest of the base'} ({', '.join(f'{k} {i}' for i, k in Counter(e['name'] for e, _ in riesgo).most_common())})"
                mal.append(f"{qr}: inside range of an enemy nest or worm ({nom} {d:.0f} tiles away{f', range {r:.0f} plus a margin of 2.5' if r else ''}); rebuilding there would lose it again at once" + (f" (use clear_nests near {n} or dismantle {n})" if n else " (use clear_nests near a nearby construction)"))
                if not L: continue
            q = f"{n or 'the rest of the base'} ({', '.join(f'{k} {i}' for i, k in Counter(e['name'] for e in L).most_common())})"
            try:
                minas = es_campo(self.F.get(n, {})); 
                def pon(L):
                    P = [{**{k: v for k, v in e.items() if k not in ("tipo", "tick", "enemigo", "id", "calidad")}, **({"cambia": True} if e.get("tipo") == "splitter" or e["name"].endswith("splitter") else {})} for e in L]
                    gasto.update(self.construye(P, **({"al_colocar": True} if minas else {})))
                    M = {(p["x"], p["y"]) for p, e in zip(P, L) if p["name"] == "medium-electric-pole" != e["name"]}
                    for f in self.F.values() if M else ():      # van medianos donde había pequeños: apuntado, para poder quitarlos o reponerlos después
                        for z in f["piezas"]:
                            if z[0] == "small-electric-pole" and (z[1], z[2]) in M: z[0] = "medium-electric-pole"
                    if M: self.guarda(); medianos.append(len(M))
                try: pon(L)
                except NoSePuede as e:      # unas piezas que no caben no dejan sin reponer a las demás
                    import re; no = {(m[1], float(m[2]), float(m[3])) for t in e.mal if (m := re.match(r"(\S+) (-?[\d.]+),(-?[\d.]+) \(", t))}; caben = [q_ for q_ in L if (q_["name"], q_["x"], q_["y"]) not in no]
                    if not no or not caben or len(caben) == len(L): raise
                    pon(caben); k_ = len(L) - len(caben); L = caben; q = f"{n or 'the rest of the base'} ({', '.join(f'{k} {i}' for i, k in Counter(e['name'] for e in L).most_common())})"
                    mal.append(f"{n or 'the rest of the base'}: {k_} piece{'s' * (k_ > 1)} the game refuses: " + "; ".join(e.mal[:6]) + (f" and {len(e.mal) - 6} more" if len(e.mal) > 6 else ""))
                T = [[e["x"], e["y"]] for e in L if es_t(e)]
                if n in self.F and self.F[n]["clase"] == "defence" and self.F[n]["item"] == "laser-turret": laseres.append(n)
                bien.append(f"{n} ({len(L)} land mine{'s' * (len(L) != 1)} laid again)" if minas else q)
                if T:
                    torr.append((len(bien) - 1, n, T)); M_ = self.mod("materiales") or {}
                    if M_.get("firearm-magazine", 0) >= quiere or M_.get("piercing-rounds-magazine", 0) >= 10 * len(T): carga()      # hay de sobra: en el mismo instante en que se ponen. Si no, se reparte al final entre todas
                    quiere -= 10 * len(T)
            except NoSePuede as e:
                mal.append(f"{q}: {e}")
                if "not enough materials" in str(e): faltan.append(self._cuesta(L))
        if laseres: self.instante()
        for n in laseres:
            try: _, g = self.luz(n); gasto.update(g)
            except NoSePuede as e: mal.append(f"{n}: {e}")
        carga()
        tot = self.a_mano(sum(faltan, Counter()), "all of them together") if len(faltan) > 1 else ""
        if len(faltan) > 1:      # la cuenta de todas juntas va al final: no se repite en cada una
            import re; mal = [re.sub(r" \(not in the chests and it cannot be made by hand from what there is\)|\. Everything still to gather by hand for this: [^.;]*", "", t) for t in mal]
        if not bien: raise NoSePuede("; ".join(mal) + tot)
        self._cablea_refineria()
        return "REPAIRED: " + "; ".join(bien) + "." + (f" There was no wood for {sum(medianos)} small-electric-pole, so medium-electric-pole took their places." if medianos else "") + (" WARNING: " + "; ".join(avisos) + "." if avisos else "") + (" Still missing: " + "; ".join(mal) + tot + "." if mal else ""), gasto
    def alimenta(self, n, item):
        """Las construcciones nuestras que le llevan ese material."""
        return [k for k, q in self.F.items() if q.get("clase") not in ("wall", "defence") and (q.get("item") == item or item in (q.get("salidas") or ())) and (q.get("destino") == n or n in q.get("ramas", ()))]
    def _postes_de_otros(self, piezas):
        """De los postes que se van a quitar, los que hay que dejar: sin ellos se partiría la red o se quedaría sin luz algo que no se quita."""
        mios = [p for p in piezas if "pole" in p[0] or p[0] == "substation"]
        if not mios: return []
        r = self.J("""local s=game.surfaces.nauvis local W=defines.wire_connector_id.pole_copper local suyas,fuera={},{} for _,p in pairs(helpers.json_to_table(%s)) do for _,e in pairs(s.find_entities_filtered{name=p[1],position={p[2],p[3]},radius=.3,force="player"}) do fuera[e.unit_number or 0]=true if e.type=="electric-pole" then suyas[#suyas+1]=e end end end
         local vis,cola,i={},{},1 for _,e in pairs(suyas) do if not vis[e.unit_number] then vis[e.unit_number]=true cola[#cola+1]=e end end local R={}
         while cola[i] do local e=cola[i] i=i+1 local v={} local c=e.get_wire_connector(W,false) for _,q in pairs(c and c.connections or {}) do local t=q.target.owner if t.valid and t.type=="electric-pole" then v[#v+1]=t.unit_number if not vis[t.unit_number] then vis[t.unit_number]=true cola[#cola+1]=t end end end R[#R+1]={e.unit_number,v} end
         local U,ya={},{} for _,p in pairs(suyas) do local d=p.prototype.get_supply_area_distance(p.quality) local P=p.position
          for _,e in pairs(s.find_entities_filtered{area={{P.x-d,P.y-d},{P.x+d,P.y+d}},force="player"}) do if e.unit_number and not fuera[e.unit_number] and not ya[e.unit_number] and e.type~="electric-pole" and e.prototype.electric_energy_source_prototype then ya[e.unit_number]=true local b=e.bounding_box local c={}
           for _,q in pairs(s.find_entities_filtered{type="electric-pole",area={{b.left_top.x-10,b.left_top.y-10},{b.right_bottom.x+10,b.right_bottom.y+10}},force="player"}) do local k=q.prototype.get_supply_area_distance(q.quality) local z=q.position if z.x+k>b.left_top.x and z.x-k<b.right_bottom.x and z.y+k>b.left_top.y and z.y-k<b.right_bottom.y then c[#c+1]=q.unit_number end end U[#U+1]=c end end end
         local M={} for _,e in pairs(suyas) do M[#M+1]={e.unit_number,e.name,e.position.x,e.position.y} end rcon.print(helpers.table_to_json{R=R,U=U,M=M})""" % texto_lua([p[:3] for p in piezas]))
        V = {k: set(v) for k, v in (r["R"] or [])}; U = [set(c) for c in r["U"] or []]; M = {q[0]: q[1:] for q in r["M"] or []}; ajenos = set(V) - set(M)
        def trozos(V, de):      # en cuántas redes quedan repartidos
            falta, k = set(de), 0
            while falta:
                k += 1; pila = [falta.pop()]; vis = set(pila)
                while pila:
                    for q in V.get(pila.pop(), ()):
                        if q in V and q not in vis: vis.add(q); pila.append(q)
                falta -= vis
            return k
        # un poste mío que da luz a algo ajeno cuenta como ajeno: tiene que seguir unido
        for k in list(M):
            if len(V[k]) > 0 or any(k in c for c in U):
                W2 = {a: b for a, b in V.items() if a != k}; U2 = [c - {k} for c in U]; anclas = ajenos | {next(iter(c)) for c in U if c and not c & ajenos}
                if all(U2) and trozos(W2, (anclas - {k}) & set(W2)) <= trozos(V, anclas & set(V)): V, U = W2, U2
            else: V.pop(k)
        return [M[k] for k in M if k in V]
    def _cabo_sale(self, q):
        """Si la cinta que salía de q quedó abierta por otro extremo suyo, mueve 'sale' allí para poder reconectarla sin chocar con su propia cinta."""
        s = q.get("sale"); P = [p[1:3] for p in q.get("piezas", ()) if p[0].endswith(("transport-belt", "underground-belt"))]
        if not s or s.get("tipo") == "pipe" or not P: return False
        r = self.J('''local s=game.surfaces.nauvis local mio={} for _,p in pairs(helpers.json_to_table([=[%s]=])) do for _,e in pairs(s.find_entities_filtered{position=p,radius=.3,force="player",type={"transport-belt","underground-belt"}}) do mio[e.unit_number]=true end end
         local b0=s.find_entities_filtered{position={%d+.5,%d+.5},radius=.3,force="player",type={"transport-belt","underground-belt"}}[1] local ult=nil
         if b0 then local cola,vis,i={b0},{[b0.unit_number]=true},1 local function mete(q) if q and mio[q.unit_number] and not vis[q.unit_number] then vis[q.unit_number]=true cola[#cola+1]=q end end
          while cola[i] do local b=cola[i] i=i+1 if b~=b0 and b.type=="transport-belt" and #b.belt_neighbours.outputs==0 then ult=b break end
           if b.type=="underground-belt" and b.belt_to_ground_type=="input" then mete(b.underground_belt_neighbour)
           else for _,e in pairs(b.belt_neighbours.outputs) do if e.type=="splitter" then for _,e2 in pairs(e.belt_neighbours.outputs) do mete(e2) end else mete(e) end end end end end
         rcon.print(helpers.table_to_json(ult and {math.floor(ult.position.x),math.floor(ult.position.y),ult.direction,ult.name} or {}))''' % (json.dumps(P), s["c"][0], s["c"][1]))
        if isinstance(r, list) and len(r) == 4 and r[3] in SALTO: s["c"], s["d"], s["tipo"] = [r[0], r[1]], r[2], r[3]; return True
        return False
    def desmonta(self, n):
        """Quita una construcción nuestra con todas sus cintas y postes, y recupera los materiales."""
        f = self.F[n]
        if f.get("silo") and ((q := self.estado_silo(n)).get("partes") or q.get("cohete")): raise NoSePuede(f"{n} has rocket parts or a rocket in its silo ({self.texto_silo(q)})")
        self.C.d["ultima"] = max(int(self.C.d.get("ultima", 0)), *(int(k[1:]) for k in self.F))
        if f["clase"] == "junction" and (u := sorted(set(f["usa"].values()), key=lambda k: int(k[1:]))) and u != [f.get("padre")]: raise NoSePuede(f"{', '.join(k for k in u if k != f.get('padre'))} still use this junction; dismantle them first")
        if f["clase"] == "train" and self.mod("quita_tren", parada=f["parada"], nombre=n, mira=not f.get("red")).get("ajeno"): raise NoSePuede(f"a train that is not of {n} stands on its track: take it away first")
        self.F.pop(n)
        for q in self._cruces_red().values(): q["usa"] = {d: k for d, k in q["usa"].items() if k != n}
        deja = {(q[1], q[2]) for q in self._postes_de_otros(f["piezas"])}; quita = [p for p in f["piezas"] if (p[1], p[2]) not in deja or not ("pole" in p[0] or p[0] == "substation")]; r = self.mod("desmonta", piezas=quita); muro = ""
        if deja:      # pasan a otra de las nuestras que tenga luz, para que se reparen y se quiten con ella
            c = f["caja"]; h = min((k for k, q in self.F.items() if "power" in q["conectado"]), key=lambda k: abs(self.F[k]["caja"][0] - c[0]) + abs(self.F[k]["caja"][1] - c[1]), default=None)
            if h: self.F[h]["piezas"] += [p for p in f["piezas"] if (p[1], p[2]) in deja and p not in quita]
            muro += f" {len(deja)} of its electric poles stay, because other machines get their electricity through them."
        if f.get("muro"):
            try: self._muro(f["muro"]); muro += " The wall it crossed is closed again."
            except Exception as e: muro += f" WARNING: the wall it crossed is now OPEN around ({f['muro'][0][1]:.0f},{f['muro'][0][2]:.0f}): {e}."
        for k, q in self.F.items():
            if q.get("destino") == n:
                if q.get("clase") == "wall": muro += f" Wall {k} around {n} stays in place."
                else: q.pop("destino"); self._cabo_sale(q)
            if n in q.get("ramas", ()): q["ramas"].remove(n)
            if n in q.get("bloques", ()): q["bloques"].remove(n)
            if any(r.get("bloque") == n for r in q.get("carriles", ())):
                q["carriles"] = [r for r in q["carriles"] if r.get("bloque") != n]
                if not q["carriles"] and not q.get("bloques") and "labs" in q["conectado"]:
                    q["conectado"].remove("labs"); self._cabo_sale(q)
        cortas = {n}
        while mas := [k for k, q in self.F.items() if q.get("via") in cortas and k not in cortas]:
            for k in mas:
                q = self.F[k]; q.pop("via"); cortas.add(k)
                if q.get("destino") == f.get("destino"): q.pop("destino", None); self._cabo_sale(q)
                elif f.get("destino") in q.get("ramas", ()): q["ramas"].remove(f["destino"])
                muro += f" {k} used its belt, so the {q['item']} of {k} no longer arrives: connect it again."
        for it in (() if f["clase"] in ("wall", "defence") else list(f["salidas"]) if f.get("salidas") else [f["item"]]):
            quedan = []
            for k in dict.fromkeys([f.get("destino"), *f.get("ramas", ())]):      # quien vivía de ella se queda sin ese material, si no se lo da también otra
                if k in self.F and it in self.F[k]["conectado"] and not self.alimenta(k, it): self.F[k]["conectado"].remove(it); quedan.append(k)
            if quedan: muro += f" {', '.join(quedan)} took {it} from it and now {'have' if len(quedan) > 1 else 'has'} none coming: use connect to give {'them' if len(quedan) > 1 else 'it'} {it} from another place."
        for k in f.get("bloques", ()):      # los laboratorios que recibían su ciencia
            if k in self.F and f["item"] in self.F[k]["conectado"] and not any(q["item"] == f["item"] and k in q.get("bloques", ()) for q in self.F.values()): self.F[k]["conectado"].remove(f["item"])
        self.guarda(); que = "poles" if f.get("solar") else "pipes" if f["sale"] and f["sale"]["tipo"] == "pipe" else "belts"
        fuera = f"{n} is gone" if f["clase"] in ("defence", "wall") else f"{n} and its {que} are gone"
        return f"DISMANTLED: {fuera}, {r['quitadas']} pieces are back in stock{f", {r['rotas']} were lost" if r['rotas'] else ''}." + muro
