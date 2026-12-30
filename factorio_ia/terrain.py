"""Summarize the terrain for the AI in a few lines. Coordinates: x increases eastward, y increases southward."""
import json
from .sandbox import Rcon, lua_text

NEARBY_HINT = 40     # within this many tiles of a nest, biters start causing trouble quickly
enemy_nest = lambda h: f"; DANGER: enemy nest {h['enemy_unit']} tiles away" if h.get("enemy_unit") is not None and h["enemy_unit"] < NEARBY_HINT else ""

class TerrainMap:
    def __init__(self, port_number, test_case=False, map_surface="nauvis"): self.test_case, self.sup = test_case, map_surface; self.r = Rcon(port_number); self.r.lua("rcon.print(1)")
    def _l(self, f, **d):
        t = self.r.lua(f'rcon.print(remote.call("companero_ia","{f}",{lua_text({**d, 'test_case': self.test_case, 'map_surface': self.sup})}))')
        if not t.startswith("{"): raise RuntimeError(t[:500])
        return json.loads(t)
    @staticmethod
    def _side(x, y, a, b):
        dx, dy = a - x, b - y; d = round((dx * dx + dy * dy) ** .5)
        if d < 2: return "right here"
        v = "south" if dy > 0 else "north"; h = "east" if dx > 0 else "west"
        return f"{d} tiles " + (v if abs(dy) > 2.4 * abs(dx) else h if abs(dx) > 2.4 * abs(dy) else f"{v}-{h}")
    def target_area(self, x, y, search_radius=48, move_mines_aside=()):
        z = self._l("target_area", x=x, y=y, search_radius=search_radius, **({"move_mines_aside": move_mines_aside} if move_mines_aside else {})); l = [f"Area {z['facing_side']}x{z['facing_side']} centered at ({x},{y}); x grows east, y grows south."]
        l.append("Free spots (nothing to demolish, not on ore):")
        if not z["open_gaps"]: l.append("- none in this area; look somewhere else or use a bigger radius")
        for h in z["open_gaps"] or []:
            l.append(f"- {h['span_width']}x{h['span_height']} with NW corner ({h['x']},{h['y']}), {self._side(x, y, h['x']+h['span_width']/2, h['y']+h['span_height']/2)}" + (f"; {h['tree_entities']} trees to cut" if h["tree_entities"] else "") + (f"; {h['rock_entities']} rocks" if h["rock_entities"] else "") + enemy_nest(h))
        for n, m in (z["ore_types"] or {}).items():
            l.append(f"Ore {n}: " + (f"{m['map_tiles']} wells giving {m['yield_percent']:.0f}% in total" if m.get("yield_percent") else f"{m['amount_needed']/1000:.0f}k in {m['map_tiles']} tiles") + f", x {m['x1']:.0f}..{m['x2']:.0f}, y {m['y1']:.0f}..{m['y2']:.0f}, {self._side(x, y, (m['x1']+m['x2'])/2, (m['y1']+m['y2'])/2)}")
        l.append(f"Water: nearest {self._side(x, y, z['nearby_water']['x'], z['nearby_water']['y'])}, {z['water_tiles']} tiles" if z.get("nearby_water") else "Water: none seen")
        l.append(f"Cliffs: {z['cliff_entities']}. Trees: {z['tree_entities']}. Unexplored chunks: {z['unexplored_area']}.")
        for k, t in (("enemy_entities", "ENEMIES"), ("own_items", "Already built")):
            if z[k]: l.append(f"{t}: " + ", ".join(f"{v} {n}" for n, v in z[k].items()))
        return "\n".join(l), z
    def fits_here(self, x, y, span_width, span_height):
        if not (1 <= span_width <= 128 and 1 <= span_height <= 128): return "The size must be between 1x1 and 128x128 tiles", {"fits_here": False}
        c = self._l("fits_here", x=x, y=y, span_width=span_width, span_height=span_height)
        if c["fits_here"]: return f"FITS at ({x},{y})" + (f", after cutting {c['tree_entities']} trees" if c["tree_entities"] else "") + enemy_nest(c), c
        e = c["obstructs"]; q = [f"{v} tiles of {n}" for n, v in (("water", e["water_tiles"]), ("ore", e["ore_tiles"])) if v] + ([f"{e['cliff_entities']} cliffs"] if e["cliff_entities"] else []) + [f"{v} {n}" for n, v in (e["built_sites"] or {}).items()] + ([f"{e['other_items']} tiles of other obstacles or unexplored land"] if e.get("other_items") else [])
        m = c.get("nearest_one")
        return f"DOES NOT FIT at ({x},{y}): blocked by {', '.join(q) or 'unexplored land'}. " + (f"Nearest valid spot: ({m['x']},{m['y']}), {m['distance']} tiles away" + enemy_nest(m) if m else "No valid spot nearby"), c
