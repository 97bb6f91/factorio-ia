"""Le cuenta el terreno a la IA en pocas líneas. Coordenadas: x crece al este, y crece al sur."""
import json
from .sandbox import Rcon, texto_lua

CERCA = 40     # a menos casillas que esto de un nido, los bichos molestan enseguida
nido = lambda h: f"; DANGER: enemy nest {h['enemigo']} tiles away" if h.get("enemigo") is not None and h["enemigo"] < CERCA else ""

class Terreno:
    def __init__(self, puerto, prueba=False, superficie="nauvis"): self.prueba, self.sup = prueba, superficie; self.r = Rcon(puerto); self.r.lua("rcon.print(1)")
    def _l(self, f, **d):
        t = self.r.lua(f'rcon.print(remote.call("companero_ia","{f}",{texto_lua({**d, 'prueba': self.prueba, 'superficie': self.sup})}))')
        if not t.startswith("{"): raise RuntimeError(t[:500])
        return json.loads(t)
    @staticmethod
    def _lado(x, y, a, b):
        dx, dy = a - x, b - y; d = round((dx * dx + dy * dy) ** .5)
        if d < 2: return "right here"
        v = "south" if dy > 0 else "north"; h = "east" if dx > 0 else "west"
        return f"{d} tiles " + (v if abs(dy) > 2.4 * abs(dx) else h if abs(dx) > 2.4 * abs(dy) else f"{v}-{h}")
    def zona(self, x, y, radio=48, aparta_minas=()):
        z = self._l("zona", x=x, y=y, radio=radio, **({"aparta_minas": aparta_minas} if aparta_minas else {})); l = [f"Area {z['lado']}x{z['lado']} centered at ({x},{y}); x grows east, y grows south."]
        l.append("Free spots (nothing to demolish, not on ore):")
        if not z["huecos"]: l.append("- none in this area; look somewhere else or use a bigger radius")
        for h in z["huecos"] or []:
            l.append(f"- {h['ancho']}x{h['alto']} with NW corner ({h['x']},{h['y']}), {self._lado(x, y, h['x']+h['ancho']/2, h['y']+h['alto']/2)}" + (f"; {h['arboles']} trees to cut" if h["arboles"] else "") + (f"; {h['rocas']} rocks" if h["rocas"] else "") + nido(h))
        for n, m in (z["minerales"] or {}).items():
            l.append(f"Ore {n}: " + (f"{m['casillas']} wells giving {m['rinde']:.0f}% in total" if m.get("rinde") else f"{m['cantidad']/1000:.0f}k in {m['casillas']} tiles") + f", x {m['x1']:.0f}..{m['x2']:.0f}, y {m['y1']:.0f}..{m['y2']:.0f}, {self._lado(x, y, (m['x1']+m['x2'])/2, (m['y1']+m['y2'])/2)}")
        l.append(f"Water: nearest {self._lado(x, y, z['agua_cerca']['x'], z['agua_cerca']['y'])}, {z['agua']} tiles" if z.get("agua_cerca") else "Water: none seen")
        l.append(f"Cliffs: {z['acantilados']}. Trees: {z['arboles']}. Unexplored chunks: {z['sin_explorar']}.")
        for k, t in (("enemigos", "ENEMIES"), ("propios", "Already built")):
            if z[k]: l.append(f"{t}: " + ", ".join(f"{v} {n}" for n, v in z[k].items()))
        return "\n".join(l), z
    def cabe(self, x, y, ancho, alto):
        if not (1 <= ancho <= 128 and 1 <= alto <= 128): return "The size must be between 1x1 and 128x128 tiles", {"cabe": False}
        c = self._l("cabe", x=x, y=y, ancho=ancho, alto=alto)
        if c["cabe"]: return f"FITS at ({x},{y})" + (f", after cutting {c['arboles']} trees" if c["arboles"] else "") + nido(c), c
        e = c["estorba"]; q = [f"{v} tiles of {n}" for n, v in (("water", e["agua"]), ("ore", e["casillas_mineral"])) if v] + ([f"{e['acantilados']} cliffs"] if e["acantilados"] else []) + [f"{v} {n}" for n, v in (e["construcciones"] or {}).items()] + ([f"{e['otros']} tiles of other obstacles or unexplored land"] if e.get("otros") else [])
        m = c.get("mas_cercano")
        return f"DOES NOT FIT at ({x},{y}): blocked by {', '.join(q) or 'unexplored land'}. " + (f"Nearest valid spot: ({m['x']},{m['y']}), {m['distancia']} tiles away" + nido(m) if m else "No valid spot nearby"), c
