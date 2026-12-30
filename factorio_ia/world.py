"""Routes belts, pipes, and power poles on the live map around existing entities, and pays for everything with in-game materials."""
import copy, heapq, json, math, time
from collections import Counter
from . import config
from .sandbox import Rcon, lua_text
from .blueprint_library import BlueprintLibrary
from .station_blueprints import GATE
from .trains import TrainManager
from .belt_router import Blueprint, CannotJoin, STEP_DELTA, CROSSING, N, E, S, O
l_ = lambda x: x if isinstance(x, list) else []

POWER_POLES = (("medium-electric-pole", 9, 3.5), ("small-electric-pole", 7.5, 2.5))      # name_text, wire reach, supply area
FLAMETHROWERS = "flamethrower-turret"
HANDCRAFT_LIMIT = 900      # maximum seconds of handcrafting in one action (15 min): avoids long stalls and timeouts
class Price(Exception): pass      # stop a build just before paying when only its cost is needed
class DoesNotFit(Exception): pass      # this belt has no room, but another one might
class CannotDo(Exception): wrong_ones = ()      # wrong_ones: entities the game refuses to place, if that caused the failure
def is_flamethrower(f): return f.get("site_kind") == "defence" and f.get("item") == FLAMETHROWERS
def is_field(f): return f.get("site_kind") == "defence" and f.get("item") == "land-mine"

def box_distance(p, c):
    x, y = p; a, b, d, e = c
    return math.hypot(max(a - x, 0, x - d), max(b - y, 0, y - e))

class BuildArea:
    def __init__(self, map_point, border_tile=None): self.map_point, self.border_tile = map_point, border_tile
    def allows(self, area_box):
        if self.border_tile is None: return True
        eje, facing_side = self.border_tile
        return facing_side * (area_box[eje + (2 if facing_side < 0 else 0)] - self.map_point[eje]) >= 0
    def sort_order(self, area_box):
        return box_distance(self.map_point, area_box), math.dist(self.map_point, ((area_box[0] + area_box[2]) / 2, (area_box[1] + area_box[3]) / 2))
    @staticmethod
    def check_result(d=None, limit_value=150, en=None):
        if d is None: raise CannotDo("there is no valid spot on the explored map for the requested area")
        if d > limit_value: raise CannotDo(f"no valid spot within {limit_value} tiles of the requested point; the closest is {d:.0f} tiles away" + (f", around ({en[0]:.0f},{en[1]:.0f}). Send that point as near to use it, or leave near out for the best free spot anywhere" if en else ""))

LEE = '''local fl0=math.floor local s=game.surfaces.nauvis local A={{%d,%d},{%d,%d}} local own_entities=%s local o={b={},r={},t={},u={},q={},f={},m={},water_tiles={},p={}}
local mine_sites=%s local ore_footprint=%s
for _,e in pairs(s.find_entities_filtered{type="resource",area=A}) do
 if ore_footprint then local b=e.bounding_box for x=fl0(b.left_top.x+.01),math.ceil(b.right_bottom.x-.01)-1 do for y=fl0(b.left_top.y+.01),math.ceil(b.right_bottom.y-.01)-1 do o.m[#o.m+1]={x,y} end end
 else o.m[#o.m+1]={fl0(e.position.x),fl0(e.position.y)} end end
local available_space={resource=1,character=1,unit=1,corpse=1,["item-entity"]=1,fish=1,tree=1,["simple-entity"]=1,["character-corpse"]=1,["highlight-box"]=1,["flying-text"]=1,["item-request-proxy"]=1,smoke=1,["smoke-with-trigger"]=1,fire=1,sticker=1,projectile=1,stream=1,explosion=1,["particle-source"]=1,["spider-leg"]=1,["logistic-robot"]=1,["construction-robot"]=1,["rail-remnants"]=1,["optimized-decorative"]=1,["deconstructible-tile-proxy"]=1,["tile-ghost"]=1}
local bend={["curved-rail-a"]=1,["curved-rail-b"]=1,["half-diagonal-rail"]=1,cliff=1}
local V={[0]={0,-1},[4]={1,0},[8]={0,1},[12]={-1,0}} local fl=math.floor
for _,e in pairs(s.find_entities(A)) do if not available_space[e.type] and not (mine_sites and (e.type=="land-mine" or e.type=="entity-ghost" and e.ghost_type=="land-mine") and mine_sites[e.position.x..","..e.position.y] and e.force.name=="player") then local b=e.bounding_box
 if own_entities and e.force.name=="player" then o.p[#o.p+1]={fl(b.left_top.x+.05),fl(b.left_top.y+.05),fl(b.right_bottom.x-.05),fl(b.right_bottom.y-.05)} end
 if bend[e.type] or own_entities and (e.type:find("curved-rail",1,true) or e.type:find("half-diagonal-rail",1,true)) then for _,q in pairs{b,e.secondary_bounding_box} do o.r[#o.r+1]={q.left_top.x,q.left_top.y,q.right_bottom.x,q.right_bottom.y,q.orientation or 0,e.type=="cliff"} end
 else o.b[#o.b+1]={fl(b.left_top.x+.05),fl(b.left_top.y+.05),fl(b.right_bottom.x-.05),fl(b.right_bottom.y-.05)} end
 local v=V[e.direction]
 if (e.type=="transport-belt" or e.type=="loader" or e.type=="loader-1x1" or e.type=="splitter" or (e.type=="underground-belt" and e.belt_to_ground_type=="output")) and v then o.q[#o.q+1]={fl(e.position.x+v[1]),fl(e.position.y+v[2])} end
 if e.type=="inserter" then o.q[#o.q+1]={fl(e.drop_position.x),fl(e.drop_position.y)} end
 if e.type=="underground-belt" and e.belt_to_ground_type=="input" and e.underground_belt_neighbour then local n=e.underground_belt_neighbour o.u[#o.u+1]={0,fl(e.position.x),fl(e.position.y),fl(n.position.x),fl(n.position.y)} end
 if e.fluids_count and e.fluids_count>0 then for i=1,e.fluids_count do local ok,c=pcall(function() return e.get_fluid_box_pipe_connections(i) end) local x=e.get_fluid(i) for _,k in pairs(ok and c or {}) do
  if k.connection_type=="underground" then local n=k.target if n then o.u[#o.u+1]={1,fl(e.position.x),fl(e.position.y),fl(n.position.x),fl(n.position.y)} end elseif k.target_position and e.type~="pipe" and e.type~="pipe-to-ground" and e.type~="infinity-pipe" then o.f[#o.f+1]={fl(k.target_position.x),fl(k.target_position.y)} end end
  if e.type=="pipe" or e.type=="pipe-to-ground" or e.type=="infinity-pipe" then o.t[#o.t+1]={fl(e.position.x),fl(e.position.y),x and x.name or "?"} end end end end end
for _,t in pairs(s.find_tiles_filtered{area=A,collision_mask="water_tile"}) do o.water_tiles[#o.water_tiles+1]={t.position.x,t.position.y} end
rcon.print(helpers.table_to_json(o))'''

LANDFILL = 8      # cost weight of landfilling a tile (50 stone) compared to a belt tile

class PlacementMap(Blueprint):
    """A section of the live map for the router to work on."""
    def __init__(self, r, area_box, own_entities=False, move_aside=(), ore_footprint=False):
        super().__init__(); self.bounds = area_box; x0, y0, x1, y1 = area_box
        mine_sites = f"helpers.json_to_table({lua_text({f'{x},{y}': True for x, y in move_aside})})" if move_aside else "nil"
        t = r.lua((LEE % (x0 - 2, y0 - 2, x1 + 3, y1 + 3, str(own_entities).lower(), mine_sites, str(ore_footprint).lower())).replace("\n", " ")).strip()
        if not t.startswith("{"): raise RuntimeError(t[:400])
        d = json.loads(t); l = lambda k: d.get(k) or []
        for a, b, c, e in l("b"): self.occupied_tiles.update((x, y) for x in range(a, c + 1) for y in range(b, e + 1))
        self.own_entities = {(x, y) for a, b, c, e in l("p") for x in range(a, c + 1) for y in range(b, e + 1)}
        self.natural = {tuple(c) for c in l("water_tiles")}; self.water_tiles = self.natural - self.occupied_tiles; self.occupied_tiles |= self.natural; self.curved_rails = set()
        for x1, y1, x2, y2, ori, cliff_entity in l("r"):
            cx, cy, hx, hy = (x1 + x2) / 2, (y1 + y2) / 2, (x2 - x1) / 2, (y2 - y1) / 2
            ang = ori * 2 * math.pi; ca, sa = math.cos(ang), math.sin(ang); rx, ry = abs(ca) * hx + abs(sa) * hy, abs(sa) * hx + abs(ca) * hy; th = .4; p = th * (abs(ca) + abs(sa))
            for x in range(math.floor(cx - rx - th), math.ceil(cx + rx + th)):
                for y in range(math.floor(cy - ry - th), math.ceil(cy + ry + th)):
                    dx, dy = x + .5 - cx, y + .5 - cy
                    if abs(dx) < rx + th and abs(dy) < ry + th and abs(dx * ca + dy * sa) < hx + p and abs(-dx * sa + dy * ca) < hy + p:
                        self.occupied_tiles.add((x, y)); (self.natural if cliff_entity else self.curved_rails).add((x, y))
        self.fixed_value = set(self.occupied_tiles); self.ahead = {tuple(c) for c in l("q")}; self.occupied_tiles |= self.ahead
        for x, y, f in l("t"): self.pipe_entities[x, y] = f
        self.water_tiles -= self.ahead; self.port_numbers = {tuple(c) for c in l("f")}; self.ore_resource = {tuple(c) for c in l("m")}
        for k, a, b, c, e in l("u"):
            (a, b), (c, e) = sorted(((a, b), (c, e))); q = {((4 if b == e else 0), (x, y)) for x in range(a, c + 1) for y in range(b, e + 1)}
            (self.underground_pipe if k else self.segments).update(q)
    fill_material = frozenset()      # water tiles that can be crossed with landfill
    def with_landfill(self):
        """Allows crossing open water at a cost. The router stays underground as far as it can and surfaces only on two-tile patches."""
        self.fill_material = frozenset(self.water_tiles & self.occupied_tiles); self.occupied_tiles -= self.fill_material; self.fixed_value -= self.fill_material
    def long_one(self, from_site, heading_direction, goal_point, target_direction, entity_kind, nom):
        """Like conveyor_belt, for long distances. First try without checking for self-crossings, then check if any occur."""
        crossing_step = 0 if entity_kind in getattr(self, "no_crossing", ()) else CROSSING[entity_kind]; h = lambda c: 1.15 * (abs(c[0] - goal_point[0]) + abs(c[1] - goal_point[1])); pending_queue, cost_amount, origin, k, fin = [(h(from_site), 0, 0, from_site, heading_direction)], {(from_site, heading_direction): 0}, {}, 0, None
        available_space = lambda c: c == goal_point or c not in self.occupied_tiles and self.is_inside(c); expensive = {**dict.fromkeys(getattr(self, "ore_resource", ()), 3), **dict.fromkeys(self.fill_material, LANDFILL)}      # a belt over ore takes space away from drills: go around or underground if possible
        if abs(from_site[0] - goal_point[0]) + abs(from_site[1] - goal_point[1]) > 80 and (upper_cap := self.arrives_at(from_site, goal_point, target_direction, crossing_step)):      # skip searching half the map when the destination is enclosed
            self.stopped_at = (upper_cap, False); raise CannotJoin(nom)
        # same route search without calls in the loop: a 400-tile line hits this millions of times
        occupied_tiles, is_inside, segments, put_in, take_out, INF = self.occupied_tiles, self.is_inside, self.segments, heapq.heappush, heapq.heappop, 1e9; mx, my = goal_point; seen_one = {goal_point: True}
        bends = {d: [(d2, 1 + (d2 != d) * .8) for d2 in STEP_DELTA if d2 != (d + 8) % 16] for d in STEP_DELTA}
        def open_gap(c):
            r = seen_one[c] = c not in occupied_tiles and is_inside(c); return r
        while pending_queue:
            _, g, _, c, d = take_out(pending_queue)
            if c == goal_point and d == target_direction: fin = (c, d); break
            if g > cost_amount[c, d] or c == goal_point: continue
            dx, dy = STEP_DELTA[d]; nx, ny = n = (c[0] + dx, c[1] + dy)
            if not (seen_one[n] if n in seen_one else open_gap(n)): continue
            t_n = expensive.get(n, 0); hn = 1.15 * (abs(nx - mx) + abs(ny - my)); es = n == goal_point
            for d2, q in bends[d]:
                if es and d2 != target_direction: continue
                g2 = g + (q + t_n); st = n, d2
                if g2 < cost_amount.get(st, INF): cost_amount[st] = g2; origin[st] = (c, d, None); k += 1; put_in(pending_queue, (g2 + hn, g2, k, n, d2))
            if es or not crossing_step: continue
            e8 = d % 8
            if (e8, n) in segments or (e8, (nx + dx, ny + dy)) in segments: continue
            for j in range(2, crossing_step + 1):
                s = (nx + dx * j, ny + dy * j)
                if (e8, s) in segments: break
                if s != goal_point and (seen_one[s] if s in seen_one else open_gap(s)):
                    g2 = g + (6 + j * .6 + t_n + expensive.get(s, 0)); st = s, d
                    if g2 < cost_amount.get(st, INF): cost_amount[st] = g2; origin[st] = (c, d, (n, s)); k += 1; put_in(pending_queue, (g2 + 1.15 * (abs(s[0] - mx) + abs(s[1] - my)), g2, k, s, d))
        if not fin:
            self.stopped_at = ((from_site[0] + STEP_DELTA[heading_direction][0], from_site[1] + STEP_DELTA[heading_direction][1]), True) if len(cost_amount) == 1 else (min(cost_amount, key=lambda st: abs(st[0][0] - goal_point[0]) + abs(st[0][1] - goal_point[1]))[0], False)
            raise CannotJoin(nom)
        P, st, pis = [], fin, [from_site]
        while st in origin:
            c, d, underground_part = origin[st]; P.append((st, d, underground_part)); pis += list(underground_part) if underground_part else [st[0]]; st = (c, d)
        if len(set(pis)) < len(pis): return self.conveyor_belt(from_site, heading_direction, goal_point, target_direction, entity_kind, nom, 10_000_000 if abs(from_site[0] - goal_point[0]) + abs(from_site[1] - goal_point[1]) > 80 else None)
        for st, d, underground_part in P:
            if underground_part:
                for z, connection_opening in zip(underground_part, ("input", "output")): self.add_piece({"name": entity_kind.replace("transport-belt", "underground-belt"), "x": z[0] + .5, "y": z[1] + .5, "dir": d, "connection_opening": connection_opening, "id": nom})
                (ax, ay), (bx, by) = sorted(underground_part); self.segments.update((d % 8, (x, y)) for x in range(ax, bx + 1) for y in range(ay, by + 1))
            else: self.add_piece({"name": entity_kind, "x": st[0][0] + .5, "y": st[0][1] + .5, "dir": st[1], "id": nom})
    def arrives_at(self, from_site, goal_point, target_direction, crossing_step):
        """Can a belt reach goal_point? Search backward from the goal, favoring the direction toward from_site. If there is a path, the search is nearly direct. If the goal is enclosed, it runs out quickly. Returns None if reachable or unknown, otherwise the closest reachable tile to from_site."""
        occupied_tiles, is_inside, segments = self.occupied_tiles, self.is_inside, self.segments; dx0, dy0 = from_site; seen_one = {from_site: True}
        def available_space(c):
            r = seen_one.get(c)
            if r is None: r = seen_one[c] = c not in occupied_tiles and is_inside(c)
            return r
        far_side = lambda c: abs(c[0] - dx0) + abs(c[1] - dy0); pending_queue, vis, best_option = [(far_side(goal_point), 0, goal_point, target_direction)], {(goal_point, target_direction)}, goal_point; k = 0; before_state = {e: [(d, *STEP_DELTA[d]) for d in STEP_DELTA if d != (e + 8) % 16] for e in STEP_DELTA}
        while pending_queue:
            _, _, m, e = heapq.heappop(pending_queue); x, y = m
            if len(vis) > 400000: return None
            for d, dx, dy in before_state[e]:
                L = [(x - dx, y - dy)]
                if d == e and m != goal_point and crossing_step:
                    d8 = d % 8
                    if (d8, m) not in segments and (d8, L[0]) not in segments:
                        for q in range(2, crossing_step + 1):
                            n = (x - dx * q, y - dy * q)
                            if (d8, n) in segments: break
                            if available_space(n): L.append((n[0] - dx, n[1] - dy))
                for c in L:
                    if (c, d) in vis or not available_space(c): continue
                    if c == from_site: return None
                    vis.add((c, d)); k += 1; z = far_side(c); heapq.heappush(pending_queue, (z, k, c, d))
                    if z < far_side(best_option): best_option = c
        return best_option
    def arrivals(self, goal_point, target_direction, entity_kind):
        """Where a belt can reach goal_point from: function (tile, direction) -> bool. Searches backward from the goal once and accounts for occupied underground segments, as the long-distance search does."""
        crossing_step = 0 if entity_kind in getattr(self, "no_crossing", ()) else CROSSING[entity_kind]; available_space = lambda c: c not in self.occupied_tiles and self.is_inside(c); pile, vis = [(goal_point, target_direction)], {(goal_point, target_direction)}
        while pile:
            (x, y), e = pile.pop()
            for d, (dx, dy) in STEP_DELTA.items():
                if d == (e + 8) % 16: continue
                before_state = [(x - dx, y - dy)]
                if d == e and (x, y) != goal_point:
                    for j in range(1, crossing_step + 1):
                        if (d % 8, (x - dx * j, y - dy * j)) in self.segments or j == 1 and (d % 8, (x, y)) in self.segments: break
                        if j > 1 and available_space((x - dx * j, y - dy * j)): before_state.append((x - dx * (j + 1), y - dy * (j + 1)))
                for c in before_state:
                    if (c, d) not in vis and available_space(c): vis.add((c, d)); pile.append((c, d))
        def from_site(c, d):
            dx, dy = STEP_DELTA[d]; n = (c[0] + dx, c[1] + dy)
            return n == goal_point and d in (target_direction, (target_direction + 4) % 16, (target_direction + 12) % 16) or available_space(n) and (any((n, d2) in vis for d2 in STEP_DELTA if d2 != (d + 8) % 16) or any(((n[0] + dx * j, n[1] + dy * j), d) in vis and not any((d % 8, (n[0] + dx * i, n[1] + dy * i)) in self.segments for i in range(j + 1)) for j in range(2, crossing_step + 1)))
        return from_site
    def goes_out(self, from_site, heading_direction, entity_kind, cap_pipe_end=(), far_side=16):
        """Can a belt get at least far_side tiles away from there, including underground?"""
        crossing_step = 0 if entity_kind in getattr(self, "no_crossing", ()) else CROSSING[entity_kind]; available_space = lambda c: c not in self.occupied_tiles and c not in cap_pipe_end and self.is_inside(c)
        pile, vis, plan_steps = [(from_site, heading_direction)], {(from_site, heading_direction)}, 0
        while pile and plan_steps < 2000:
            c, d = pile.pop(); plan_steps += 1; dx, dy = STEP_DELTA[d]; n = (c[0] + dx, c[1] + dy)
            if not available_space(n): continue
            if abs(n[0] - from_site[0]) + abs(n[1] - from_site[1]) >= far_side: return True
            ops = [(n, d2) for d2 in STEP_DELTA if d2 != (d + 8) % 16 and d2 != d]
            for j in range(2, crossing_step + 1):
                s = (n[0] + dx * j, n[1] + dy * j)
                if any((d % 8, (n[0] + dx * i, n[1] + dy * i)) in self.segments for i in range(j + 1)): break
                if available_space(s):
                    if abs(s[0] - from_site[0]) + abs(s[1] - from_site[1]) >= far_side: return True
                    ops.append((s, d))
            ops.append((n, d))
            for q in ops:
                if q not in vis: vis.add(q); pile.append(q)
        return False

class World(BlueprintLibrary, TrainManager):
    def __init__(self, C, T):
        """C: Game item lookup. T: Game terrain."""
        self.r = Rcon(config.port_number("game_rcon")); self.r.lua("rcon.print(1)"); self.C, self.T = C, T; self.F = json.loads(self.r.lua('rcon.print(remote.call("companero_ia","run_log"))')); self.handcrafts_done = Counter(); self.all_completed_tasks = Counter()
    def mod(self, f, **d):
        if self.budget_amount is not None and f in self.CHANGE_PORTS: raise Price      # looking up costs leaves the game untouched
        t = self.r.lua(f'rcon.print(remote.call("companero_ia","{f}",{lua_text(d)}))')
        if not t.startswith(("{", "[")): raise RuntimeError(t[:500])
        return json.loads(t)
    def L(self, c): return self.r.lua(c.replace("\n", " ")).strip()
    def J(self, c):
        t = self.L(c)
        if not t.startswith(("{", "[")): raise RuntimeError(t[:500])
        return json.loads(t)
    def no_crossing(self):
        """Belts whose underground version is still locked. Route around obstacles on the surface."""
        R = self.C.d.get("craft_recipes", {}); return {t for t in CROSSING if not R.get(t.replace("transport-belt", "underground-belt"), {"ok": True}).get("ok")}
    def _mine_placements(self): return [p[1:3] for f in self.F.values() if is_field(f) for p in f["components"]]
    def map_layout(self, area_box, except_for=None, own_entities=False, ore_footprint=False):
        """Map of tiles reserved for unconnected inputs. except_for: the input currently being connected, which can use its own reserved tiles."""
        x0, y0, x1, y1 = area_box; mine_sites = [] if own_entities else [p for p in self._mine_placements() if x0 - 2 <= p[0] <= x1 + 3 and y0 - 2 <= p[1] <= y1 + 3]
        M = PlacementMap(self.r, area_box, own_entities, mine_sites, ore_footprint); M.no_crossing = self.no_crossing()
        for f in self.F.values():
            for r in f.get("reserve_stock", []):      # where each science pack enters a lab block
                if tuple(r[0]) != self.usa: M.occupied_tiles |= set(map(tuple, r))
            for b in f.get("connection_openings", ()) if f is not self.F.get(self.use_blueprint) else ():      # where each belt enters a blueprint
                if not set(b["items"]) & set(f["connected_items"]): M.occupied_tiles |= {(b["c"][0] - STEP_DELTA[b["d"]][0] * i, b["c"][1] - STEP_DELTA[b["d"]][1] * i) for i in range(3)}
            for e in f["goes_in"]:
                x, y = e["c"]
                if e is except_for: continue
                if "d" in e:
                    dx, dy = STEP_DELTA[e["d"]]
                    if (x - dx, y - dy) != self.usa and not set(e["sides"].values()) & set(f["connected_items"]): M.occupied_tiles |= {(x - i * dx, y - i * dy) for i in range(1, 4)}
                    continue
                if not e["fluid_mix"]: M.occupied_tiles |= {(x - i, y) for i in range(1, 5)}; continue
                for k, v in e["sides"].items():
                    if v not in f["connected_items"]: s = -1 if k == "1" else 1; M.occupied_tiles |= {(e["fluid_mix"][0], e["fluid_mix"][1] + s), (e["fluid_mix"][0], e["fluid_mix"][1] + 2 * s)}
            if f["goes_out"] and f["goes_out"].get("entity_kind") != "pipe" and tuple(f["goes_out"]["c"]) != self.use_output and not f.get("destination_site") and "labs" not in f["connected_items"]:
                dx, dy = STEP_DELTA[f["goes_out"].get("d", E)]; M.occupied_tiles |= {(f["goes_out"]["c"][0] + dx * i, f["goes_out"]["c"][1] + dy * i) for i in (1, 2)}
        return M
    def save_game(self):
        if self.budget_amount is None: self.r.lua(f'remote.call("companero_ia","run_log",{lua_text(self.F)})')
    def new_one(self, **f):
        """Records a construction and assigns a unique name. Names are never reused."""
        n = f"F{max([int(k[1:]) for k in self.F] + [int(self.C.d.get('latest_one', 0))]) + 1}"; self.C.d["latest_one"] = int(n[1:])
        self.F[n] = {"site_kind": "factory", "item": None, "per_minute": 0, "goes_in": [], "fluid_items": [], "goes_out": None, "connected_items": [], "components": [], **f}; self.save_game(); return n
    @staticmethod
    def _area_box_for(ents): X, Y = [e["x"] for e in ents], [e["y"] for e in ents]; return [math.floor(min(X)) - 2, math.floor(min(Y)) - 2, math.ceil(max(X)) + 2, math.ceil(max(Y)) + 2]
    def craft_item(self, item, per_minute, ents, dx, dy, upper_cap=None, on_placement=False):
        """Places a factory tested in the simulator, without the test generator or supplies. Returns (name, payment result)."""
        R, goes_in, flu, goes_out = [], [], [], None
        for e in ents:
            if e["name"] == "electric-energy-interface": continue
            q = {k: e[k] for k in ("name", "dir", "connection_opening", "recipe", "pickup", "drop") if k in e}; q["x"], q["y"] = e["x"] + dx, e["y"] + dy
            if q["name"] == "infinity-pipe": q["name"] = "pipe"
            c = [math.floor(q["x"]), math.floor(q["y"])]; R.append(q)
            if e.get("source"): goes_in.append({"c": c, "entity_kind": e["name"], "sides": e["source"], "fluid_mix": None})
            if e.get("source_point"): flu.append({"c": c, "fluid_type": e["source_point"]})
            if e.get("sink") or e.get("drain_point"): goes_out = {"c": c, "entity_kind": q["name"]}
        g = self.build_entities(R, on_placement=on_placement); return self.new_one(item=item, per_minute=per_minute, **({"upper_cap": upper_cap} if upper_cap else {}), goes_in=goes_in, fluid_items=flu, goes_out=goes_out, area_box=self._area_box_for(R), components=self._item_list(R)), g
    @staticmethod
    def _item_list(ents): return [[e["name"], e["x"], e["y"], *([e["dir"]] if e["name"] in ("straight-rail", "gate", FLAMETHROWERS, "pipe-to-ground") and "dir" in e else [])] for e in ents if not e.get("change_setting")]

    # --- materials: from the player inventory, chests, and machine inventories; craft any shortfall by hand from available materials, which takes time
    def item_counts(self, count_items, smelt_materials=False, force_action=None, all_contents=False, timings_list=None):
        """Cost of obtaining the items: (materials spent, items made by hand, seconds, shortfall). force_action: craft them even if in stock. all_contents: also count locked items."""
        T = self.mod("craft_materials"); T = T if isinstance(T, dict) else {}; items_consumed, missing_now, completed_work, seg = Counter(), Counter(), Counter(), 0.0
        furnace_entities = min(8, sum(T.get(h, 0) for h in ("stone-furnace", "steel-furnace"))) if smelt_materials else 0
        if all_contents: furnace_entities = max(1, furnace_entities)
        surplus_items = Counter()      # for recipes with multiple outputs, carry surplus into the next craft and return any remainder to inventory
        def take_item(i, n, tier_level=0, force_action=False):
            nonlocal seg
            if not force_action: already_now = min(n, surplus_items[i]); surplus_items[i] -= already_now; n -= already_now
            found_ones = 0 if force_action else min(n, max(0, T.get(i, 0) - items_consumed[i])); items_consumed[i] += found_ones; n -= found_ones
            if n <= 0: return
            r = self.C.craft_recipe(i) if tier_level < 9 else None; R = self.C.d["craft_recipes"].get(r) if r else None
            smelt_items = bool(R) and "smelting" in R["cat"] and furnace_entities > 0
            if not R or not (R["ok"] or all_contents) or not ("crafting" in R["cat"] or smelt_items) or any(g in self.C.d["fluid_items"] for g in (*R["e"], *R["p"])): missing_now[i] += n; return
            v = math.ceil(n / R["p"][i] - 1e-9); s = v * R["s"] / (furnace_entities if smelt_items else 1); seg += s; completed_work[i] += v * R["p"][i]; surplus_items[i] += v * R["p"][i] - n
            if timings_list is not None: timings_list[i] = timings_list.get(i, 0) + s
            for a, q in R["e"].items(): take_item(a, v * q, tier_level + 1)
            if smelt_items: take_item("coal", v * R["s"] * 0.0225, tier_level + 1)       # a stone furnace consumes 90 kW
        for i, n in count_items.items(): take_item(i, n, 0, smelt_materials if force_action is None else force_action)
        self.surplus_items = {i: math.floor(n + 1e-9) for i, n in surplus_items.items() if n > 1 - 1e-9}
        return {i: math.ceil(n - 1e-9) for i, n in items_consumed.items() if n > 1e-9}, dict(completed_work), seg, {i: math.ceil(n - 1e-9) for i, n in missing_now.items()}
    surplus_items, owes = {}, {}      # owes: costs we could not charge when placing something; collect before the next placement
    elapsed_secs = handcraft_seconds = handcraft_minutes = 0.0      # seconds still to advance; seconds and minutes already advanced in this action
    _run_for = None      # GameSession hooks this up to advance handcrafting time before placement
    def _advance(self, seg):
        self.elapsed_secs += seg
        if self._run_for and self.elapsed_secs >= 1:
            s = self.elapsed_secs; self.elapsed_secs = 0.0; self.handcraft_seconds += s; self.handcraft_minutes += self._run_for(s / 60)
    @staticmethod
    def _completed_tasks_notice(completed_tasks):
        return ". What was crafted stays in stock: " + ", ".join(f"{n:g} {i}" for i, n in completed_tasks.items()) if completed_tasks else ""
    budget_amount = None      # counter used while only estimating build costs
    CHANGE_PORTS = {"components", "charge_cost", "tear_down"}
    def price(self, build_site):
        """Estimates build costs from the actual layout without placing or charging anything. None if it cannot be built or costs nothing."""
        before_state, self.F, self.budget_amount = self.F, copy.deepcopy(self.F), Counter(); seg, spilled = (self.elapsed_secs, self.handcraft_seconds, self.handcraft_minutes), self.spilled
        try: build_site()
        except Price: return +self.budget_amount or None
        except (CannotDo, DoesNotFit): return None
        finally: self.F, self.budget_amount, self.use_blueprint, self.usa, self.use_output = before_state, None, None, None, None; (self.elapsed_secs, self.handcraft_seconds, self.handcraft_minutes), self.spilled = seg, spilled
        return None
    def unpaid_cost(self, n, upper_cap=4):
        """[(item, cost)] for everything a construction still needs to operate and can already obtain."""
        f = self.F[n]; R = []; fin = time.time() + upper_cap; flu = self.C.d["fluid_items"]
        def check_that(what_kind, build_site):
            if time.time() < fin and (c := self.price(build_site)): R.append((what_kind, c))
        if "power" not in f["connected_items"] and f["site_kind"] in ("factory", "mine", "labs", "power"): check_that("power", lambda: self.lit_lamp(n))
        for i in self.input_ports(f):
            if i not in f["connected_items"] and i not in flu and f["site_kind"] in ("factory", "power"): check_that(f"connect {i}", lambda: self.connect_entities(i, n))
        if f["site_kind"] in ("mine", "factory") and f["goes_out"] and f["item"] not in flu and not f.get("destination_site") and not f.get("graph_branches") and "labs" not in f["connected_items"]:
            for k in [k for k, q in self.F.items() if k != n and q["site_kind"] in ("factory", "power") and f["item"] in self.input_ports(q) and f["item"] not in q["connected_items"]][:2]: check_that(f"connect {f['item']} to {k}", lambda: self.connect_entities(f["item"], k, n))
            if f["item"].endswith("-science-pack") and any(q["site_kind"] == "labs" for q in self.F.values()): check_that(f"connect {f['item']} to labs", lambda: self.connect_entities(f["item"], "labs", n))
        return R
    def unpaid_text(self, n, failure_detail=False):
        """Lists what to gather in one trip instead of discovering it step by step. Empty if stock suffices or the rejection already gave the same information."""
        P = self.unpaid_cost(n)
        if not P or failure_detail and len(P) == 1: return ""
        tot = sum((c for _, c in P), Counter())
        if not self.item_counts(tot, smelt_materials=True, force_action=False)[3]: return ""
        missing_now = self.by_hand(tot, "all of it").removeprefix(". ")
        return f" To get {n} working you still have to pay for: " + "; ".join(f"{q}: {', '.join(f'{v} {i}' for i, v in c.most_common(5))}" for q, c in P) + "." + (f" {missing_now}." if missing_now else "")
    def _pay(self, count_items, upper_cap=True, on_placement=False, tanks_used=False, iteration=0):
        if self.budget_amount is not None:
            def nothing_found(): return {}
            nothing_found.completed_work = False; return {}, nothing_found, nothing_found
        if self.owes: self.owes = self.mod("charge_cost", q=self.owes).get("missing_now") or {}
        if self.owes: raise CannotDo("something already placed is not fully paid: first get " + ", ".join(f"{n} {i}" for i, n in self.owes.items()))
        c = {i: n for i, n in count_items.items() if n > 0}
        timings_list = {}; g, completed_work, seg, missing_now = self.item_counts(c, timings_list=timings_list); run_mode = {}
        if missing_now:                                  # with ore in inventory and a furnace, plates can also be smelted manually
            timings_list.clear(); run_mode = {"smelt_materials": True, "force_action": False}; g, completed_work, seg, f2 = self.item_counts(c, timings_list=timings_list, **run_mode)
            if f2: raise CannotDo("not enough materials: missing " + ", ".join(f"{n:g} {i}" + self._blocked(i) for i, n in missing_now.items()) + " (not in the chests and it cannot be made by hand from what there is)" + self.by_hand(c) + self._wait_for(missing_now))
        tot = self.handcraft_seconds + self.elapsed_secs + seg
        if upper_cap and tot > HANDCRAFT_LIMIT:
            T = self.mod("craft_materials"); furnace_entities = min(8, sum((T if isinstance(T, dict) else {}).get(h, 0) for h in ("stone-furnace", "steel-furnace")))
            smelt_items = [i for i in completed_work if "smelting" in (self.C.d["craft_recipes"].get(self.C.craft_recipe(i) or "") or {"cat": ()})["cat"]]
            if missing_now: raise CannotDo("not enough ready materials: missing " + ", ".join(f"{n:g} {i}" for i, n in missing_now.items()) + f"; making everything missing by hand would take {tot / 60:.0f} minutes (limit is {HANDCRAFT_LIMIT // 60} minutes per action" + (f", including smelting {', '.join(f'{completed_work[i]:g} {i}' for i in smelt_items)} in {furnace_entities} furnace{'s' * (furnace_entities != 1)} in stock; up to 8 stone/steel furnaces work in parallel" if smelt_items else "") + ")" + self._wait_for(missing_now))
            raise CannotDo(f"making the missing pieces by hand would take {tot / 60:.0f} minutes (limit is {HANDCRAFT_LIMIT // 60} minutes per action; it would craft {', '.join(f'{n:g} {i}' for i, n in Counter(completed_work).most_common(5))})" + (self._wait_for(completed_work) or f". Craft part of it first in other actions, or have a factory of {max(completed_work, key=completed_work.get)} fill stock" if completed_work else ""))
        surplus_items = self.surplus_items
        goes_out = {i: v for i in set(c) | set(surplus_items) if (v := c.get(i, 0) + surplus_items.get(i, 0) - g.get(i, 0)) > 0}
        tap = {i: v for i in g if (v := g[i] - c.get(i, 0) - surplus_items.get(i, 0)) > 0}
        completed_count = {i: min(v, c[i]) for i, v in goes_out.items() if i in c}
        def prepare_game():
            nonlocal seg, surplus_items
            if not completed_work: return {}
            if on_placement:      # the game can reject the location: advance time, but charge only if the entities stay in place
                self._advance(seg); T = self.mod("craft_materials") or {}
                for _ in range(3):      # machines draw from stock during crafting: recalculate with what is left
                    if not any(T.get(i, 0) < n for i, n in g.items()): break
                    t2 = {}; g2, h2, s2, f2 = self.item_counts(c, timings_list=t2, **run_mode)
                    if f2 or self.handcraft_seconds + self.elapsed_secs + max(0, s2 - seg) > HANDCRAFT_LIMIT: break
                    for old_item, new_entry in ((g, g2), (completed_work, h2), (timings_list, t2)): old_item.clear(); old_item.update(new_entry)
                    surplus_items = self.surplus_items; extra_ones, seg = max(0, s2 - seg), max(seg, s2); self._advance(extra_ones); T = self.mod("craft_materials") or {}
                if f_ := {i: n - T.get(i, 0) for i, n in g.items() if T.get(i, 0) < n}:
                    raise CannotDo("while crafting, stock lost " + ", ".join(f"{n:g} {i}" for i, n in f_.items()) + ", so nothing was built")
                return {}
            if tap: r1 = self.mod("charge_cost", q=tap); self.owes = r1.get("missing_now") or {}
            self._advance(seg)
            r2 = self.mod("charge_cost", q={}, goes_out=goes_out, count_items=completed_work, timings_list=timings_list); self.new_ones += r2["new_ones"] or []
            self.handcrafts_done.update(completed_count); self.all_completed_tasks.update(completed_count)
            T = self.mod("craft_materials"); T = T if isinstance(T, dict) else {}
            if iteration < 3 and any(T.get(i, 0) < n for i, n in c.items()):      # also craft replacements for what machines took from stock in the meantime
                try:
                    g2, another_one, _ = self._pay(c, upper_cap, iteration=iteration + 1); extra_ones = another_one()
                    for i, n in g2.items():
                        if (v := n - c.get(i, 0)) > 0: g[i] = g.get(i, 0) + v
                    return {i: goes_out.get(i, 0) + extra_ones.get(i, 0) for i in {**goes_out, **extra_ones}}
                except CannotDo: T = self.mod("craft_materials") or {}
            if (f_ := {i: n - T.get(i, 0) for i, n in c.items() if T.get(i, 0) < n}):
                raise CannotDo("while crafting, stock lost " + ", ".join(f"{n:g} {i}" for i, n in f_.items()) + ", so nothing was built" + self._completed_tasks_notice(goes_out))
            return goes_out
        prepare_game.completed_work = bool(completed_work)
        def charge_completed():
            if not c: return
            extra = {"tanks_used": True} if tanks_used else {}
            if on_placement and completed_work:
                r = self.mod("charge_cost", q=g, goes_out=surplus_items, count_items=completed_work, timings_list=timings_list, **extra); self.owes = r.get("missing_now") or {}; self.new_ones += r["new_ones"] or []; self.all_completed_tasks.update(completed_count); return r
            r = self.mod("charge_cost", q=dict(c), **extra); self.owes = r.get("missing_now") or {}
            for i, n in c.items():
                if self.handcrafts_done.get(i):
                    self.handcrafts_done[i] -= min(self.handcrafts_done[i], n)
                    if not self.handcrafts_done[i]: self.handcrafts_done.pop(i, None)
            return r
        return g, prepare_game, charge_completed
    def pay_cost(self, count_items, upper_cap=True):
        g, prepare_game, charge_completed = self._pay(count_items, upper_cap)
        def charge_cost(): prepare_game(); charge_completed()
        return g, charge_cost
    def _blocked(self, item):
        """What unlocks the recipe if it is still locked."""
        t = self.L('''local f=game.forces.player local o,o2="","" for _,r in pairs(f.recipes) do if not r.enabled then for _,p in pairs(r.products) do if p.name=="%s" then for n,t in pairs(f.technologies) do if o=="" then for _,e in pairs(t.prototype.effects) do if e.type=="unlock-recipe" and e.recipe==r.name then if not t.researched then o=n elseif o2=="" then o2=n end end end end end end end elseif r.enabled then for _,p in pairs(r.products) do if p.name=="%s" then rcon.print("") return end end end end rcon.print(o~="" and o or o2)''' % (item, item)).strip()
        if t and (q := self.open_and_craft(t)): return f" [LOCKED: {q}]"
        return f" [LOCKED: research {t} first]" if t else ""
    def open_and_craft(self, tec):
        """How to unlock a trigger technology and how much progress you have made. "" if it uses science packs."""
        d = self.J('''local t=game.forces.player.technologies["%s"] local o={} if t and not t.researched and t.prototype.research_trigger then local g=t.prototype.research_trigger local h=remote.call("companero_ia","completed_work") o={entity_kind=g.type,n=g.count or 1,what_kind={},van=0,before_state={}} for _,x in pairs(g.entities or {g.item or g.entity or g.fluid}) do local k=type(x)=="table" and x.name or tostring(x) o.what_kind[#o.what_kind+1]=k o.van=math.max(o.van,h[g.type..":"..k] or 0) end for p,q in pairs(t.prerequisites) do if not q.researched then o.before_state[#o.before_state+1]=p end end end rcon.print(helpers.table_to_json(o))''' % tec)
        if not isinstance(d, dict) or not d.get("entity_kind"): return ""
        what_kind = " or ".join(d["what_kind"]) if isinstance(d["what_kind"], list) else ""; van, n = int(d["van"]), d["n"]; makes_items = {"craft-item": "craft", "mine-entity": "mine", "build-entity": "build", "craft-fluid": "make"}.get(d["entity_kind"], d["entity_kind"].replace("-", " "))
        before_state = d["before_state"] if isinstance(d["before_state"], list) else []
        return f"{tec} takes no science, it unlocks by itself when you {makes_items} {n} {what_kind}" + (f" in all, and you have made {van}: {n - van} more" if makes_items == "craft" and 0 < van < n else "") + (f", once {' and '.join(before_state)} {'are' if len(before_state) > 1 else 'is'} unlocked" if before_state else "")
    def _unopened(self, item):
        """Why an item is still unavailable and what to do about it."""
        t = self.C.tec.get(item); q = self.open_and_craft(t) if t else ""
        return f"{item} is not unlocked yet" + (f": {q}" if q else f" (technology {t})" if t else "")
    def by_hand(self, count_items, stop_game="this"):
        """A full list of what to gather to make everything by hand, or "" if any ingredient cannot be gathered."""
        if (b := [i for i in self.item_counts(count_items, smelt_materials=True, force_action=False)[3] if self._blocked(i)]): return f". {', '.join(b)} cannot be made until that research is done, whatever you gather"
        T = self.mod("craft_materials"); T = T if isinstance(T, dict) else {}; _, h_, s_, f_ = self.item_counts(count_items, smelt_materials=True, force_action=False, all_contents=True)
        smelt_items = list(dict.fromkeys(i for i in (*h_, *f_) if "smelting" in (self.C.d["craft_recipes"].get(self.C.craft_recipe(i) or "") or {"cat": ()})["cat"])); furnace_unit = not smelt_items or any(T.get(h) for h in ("stone-furnace", "steel-furnace"))      # no furnace is needed if there is nothing to smelt
        if not furnace_unit: _, h_, s_, f_ = self.item_counts({**count_items, "stone-furnace": count_items.get("stone-furnace", 0) + 1}, smelt_materials=True, force_action=False, all_contents=True)      # one extra furnace is needed for smelting
        missing_now = {i: n for i, n in f_.items() if n > 0}
        if any(i != "wood" and (i not in self.C.d["raw_materials"] or i in self.C.d["fluid_items"]) for i in missing_now) or not missing_now and furnace_unit: return ""
        qu = ", ".join(smelt_items); pl = len(smelt_items) != 1; furnace_entities = min(8, sum(T.get(h, 0) for h in ("stone-furnace", "steel-furnace"))) if furnace_unit else 1
        R = self.C.d["craft_recipes"]; slow_mode = Counter({i: n / R[r]["p"][i] * R[r]["s"] / (furnace_entities if i in smelt_items else 1) / 60 for i, n in h_.items() if (r := self.C.craft_recipe(i))})
        segment_length = "; what takes longest is " + ", ".join(f"{h_[i]:g} {i} ({m:.0f} min)" for i, m in slow_mode.most_common(3) if m >= .5) + ": craft some of it first in separate actions, or take it from a factory"
        too_late = f"; however, making it by hand would take {s_ / 60:.0f} minutes (over the {HANDCRAFT_LIMIT // 60}-minute limit per action" + (f" with {furnace_entities} furnace{'s' * (furnace_entities != 1)} in stock; up to 8 stone/steel furnaces work in parallel" if smelt_items and furnace_entities < 8 else "") + ")" + segment_length if s_ > HANDCRAFT_LIMIT else ""
        return (f". Everything still to gather by hand for {stop_game}: " + ", ".join(f"{n} {i}" for i, n in missing_now.items()) + (" (the rest comes from what you already have in stock)" if any(T.get(i, 0) for i in {*smelt_items, *(e for q in smelt_items for e in (R.get(self.C.craft_recipe(q) or "") or {}).get("e") or ())}) else "") if missing_now else ". The ore for it is in stock") + ((f"; there is no furnace left to smelt {qu}: craft 1 stone-furnace, and then try this again" + too_late) if not furnace_unit else too_late if too_late else "" if not smelt_items else f"; {qu} {'are' if pl else 'is'} then smelted on the spot, no need to craft {'them' if pl else 'it'}")
    def _without_wood(self, ents):
        """If there is no wood for small poles and medium poles are affordable, use medium poles in the same spots. They take up the same space and reach farther. Modifies the supplied entities."""
        P = [e for e in ents if e["name"] == "small-electric-pole"]
        if not P or not {"wood", "small-electric-pole"} & set(self.item_counts(self._cost_to_build(ents), smelt_materials=True, force_action=False)[3]): return 0
        c = Counter(self._cost_to_build(ents)); del c["small-electric-pole"]; c["medium-electric-pole"] += len(P); f = self.item_counts(c, smelt_materials=True, force_action=False)[3]
        if {"wood", "medium-electric-pole", "steel-plate"} & set(f): return 0
        for e in P: e["name"] = "medium-electric-pole"
        return len(P)
    def _with_landfill(self, ents):
        """Cost of the entities, including any landfill needed beneath them."""
        n = sum(len(e.get("landfill_tiles", ())) for e in ents); self.spilled = n or self.spilled
        return Counter(self._cost_to_build(ents)) + Counter({"landfill": n}) if n else self._cost_to_build(ents)
    def build_entities(self, ents, remove_one=(), origin=None, extra=None, enemy_attack=False, before_state=None, stock_for=None, on_placement=False):
        """Handcrafts what is missing, advancing time, then places and charges for all entities or none. origin: the factory that owns them, so they can be removed later."""
        self._without_wood(ents); c = self._cost_to_build(ents); landfill_tiles = [q for e in ents for q in e.get("landfill_tiles", ())]
        if landfill_tiles: c = Counter(c) + Counter({"landfill": len(landfill_tiles)}); self.spilled = len(landfill_tiles)
        if extra: c.update(extra)
        if self.budget_amount is not None:
            self.budget_amount.update({i: v for i, v in c.items() if v > 0})
            if ents and all(e.get("id") == "fluid_mix" for e in ents): return dict(c)      # the input stub comes first, then the line
            raise Price
        items_consumed, prepare_game, charge_cost = self._pay(c, on_placement=on_placement); completed_tasks = prepare_game()
        if before_state: before_state()
        if stock_for: self._remove_stock(stock_for)
        mine_sites = self._mine_placements() if any(e["name"] != "land-mine" for e in ents) else []
        r = self.mod("components", ents=ents, remove_one=[list(c) for c in remove_one], **({"enemy_attack": True} if enemy_attack else {}), **({"move_mines_aside": mine_sites} if mine_sites else {}), **({"landfill_tiles": landfill_tiles} if landfill_tiles else {}))
        if not r["ok"]:
            notice_text = ""
            if stock_for:
                try: self._stock(self.F[stock_for]["item"], stock_for)
                except CannotDo as e: self.save_game(); notice_text = f". {stock_for} no longer fills stock: {e}"
            e = CannotDo("the game refuses these pieces, nothing was built: " + "; ".join(r["wrong_ones"][:8]) + (f" and {len(r['wrong_ones']) - 8} more" if len(r["wrong_ones"]) > 8 else "") + self._completed_tasks_notice(completed_tasks) + notice_text); e.wrong_ones = r["wrong_ones"]; raise e
        charge_cost(); self.new_ones += r.get("new_ones") or []
        if (M := {tuple(p) for p in l_(r.get("mine_sites"))}):
            for f in self.F.values():
                if is_field(f) and (P := [p for p in f["components"] if tuple(p[1:3]) not in M]) != f["components"]:
                    f.update(components=P, per_minute=len(P))
                    if P: f["area_box"] = self._area_box_for([{"x": p[1], "y": p[2]} for p in P])
            k, m = self.remote_mines; self.remote_mines = k + r["collected_items"], m + len(M) - r["collected_items"]; self.save_game()
        if origin: self.F[origin]["components"] += self._item_list(ents); self.save_game()      # record ownership immediately so the entities still belong to the factory if the next step fails
        return items_consumed
    new_ones = []; usa = use_output = None      # usa: reserved input being connected; use_output: output being connected
    remote_mines = (0, 0)

    normal_only = False      # while retrying with basic belts after fast belts proved too expensive
    def affordable_belts(self):
        """Unlocked belts that can be hand-crafted or are in stock."""
        C = tuple(self.C.conveyor_belts())
        if self.normal_only: return ("transport-belt",)
        if not set(C) - {"transport-belt"}: return C
        T = self.mod("craft_materials") or {}
        return tuple(c for c in C if c == "transport-belt" or T.get(c, 0) >= 100 or c not in self.item_counts({c: 100}, force_action=False)[3])

    # --- material sources
    def taps(self, item, nearby_location, source_point=None):
        """Straight belts carrying only that item with room beside them for a splitter, best first. Skip side-loaded belts: a splitter cannot accept side-loading and would cut the line."""
        f = self.F[source_point] if source_point else {}; output_port = (f.get("output_ports") or {}).get(item) or f.get("goes_out")
        t = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local V={[0]={0,-1},[4]={1,0},[8]={0,1},[12]={-1,0}} local it,cx,cy="%s",%d,%d local o={} local p=helpers.json_to_table(%s)
         local conveyor_belts=s.find_entities_filtered{force=f,type="transport-belt",name={%s}} local vis={}
         if p[1] then local b=s.find_entities_filtered{position={p[1]+.5,p[2]+.5},radius=.6,force=f,type={"transport-belt","underground-belt","splitter"}}[1] local pending_queue,i={},1
           local function put_in(e) if e and e.valid and e.force==f and not vis[e.unit_number] then pending_queue[#pending_queue+1]=e vis[e.unit_number]=true end end
           put_in(b) while pending_queue[i] and i<6000 do local e=pending_queue[i] i=i+1 for _,q in pairs(e.belt_neighbours.inputs) do put_in(q) end if e.type=="underground-belt" and e.belt_to_ground_type=="output" then put_in(e.underground_belt_neighbour) end end
           local e,k=b,0 while e and e.valid and e.force==f and k<6000 do k=k+1 vis[e.unit_number]=true local z if e.type=="underground-belt" and e.belt_to_ground_type=="input" then z=e.underground_belt_neighbour else z=e.belt_neighbours.outputs[1] end e=z and #z.belt_neighbours.inputs<2 and not vis[z.unit_number] and z or nil end end
         for _,b in pairs(conveyor_belts) do if not p[1] or vis[b.unit_number] then local v=V[b.direction] local n=0 local pure=true for l=1,2 do local t=b.get_transport_line(l) local k=t.get_item_count(it) n=n+k if k<#t then pure=false end end
           if pure and n>0 and b.belt_shape=="straight" and #b.belt_neighbours.inputs==1 then local function c(k) local z=s.find_entities_filtered{position={b.position.x+k*v[1],b.position.y+k*v[2]},radius=0.3,type="transport-belt",force=f}[1] return z and z.direction==b.direction and z end
            if c(-1) and c(1) then o[#o+1]={math.floor(b.position.x),math.floor(b.position.y),b.direction,n,b.name,math.abs(b.position.x-cx)+math.abs(b.position.y-cy)} end end end end
          table.sort(o,function(p,q) return p[6]-(p[4]>=7 and 60 or 0)<q[6]-(q[4]>=7 and 60 or 0) end) local z={} for i=1,math.min(1500,#o) do z[i]=o[i] end rcon.print(helpers.table_to_json(z))''' % (item, *nearby_location, lua_text(output_port["c"] if output_port else []), ",".join(f'"{x}"' for x in CROSSING)))
        t = t if isinstance(t, list) else []; C = [f["area_box"] for f in self.F.values() if not f.get("solar")]      # materials on our factory belts are separate from base supply
        if source_point:
            own_entities = {(math.floor(p[1]), math.floor(p[2])) for p in f["components"] if p[0] in CROSSING}
            its_own_entities = {(math.floor(p[1]), math.floor(p[2])) for q in (f.get("destination_site"), *(f.get("graph_branches") or ())) if q in self.F for p in self.F[q]["components"] if p[0] in CROSSING}      # the line from this factory to its destination belongs to the recipient
            return [q for q in t if tuple(q[:2]) in own_entities or tuple(q[:2]) in its_own_entities and not any(c[0] <= q[0] <= c[2] and c[1] <= q[1] <= c[3] for c in C)]
        # also exclude merge segments, even if only one of the two items is currently passing through
        X = {tuple(c) for f in self.F.values() for e in f["goes_in"] if len(set(e["sides"].values())) > 1 for c in e.get("segment") or ()}
        return [x for x in t if (x[0], x[1]) not in X and not any(c[0] <= x[0] <= c[2] and c[1] <= x[1] <= c[3] for c in C)][:400]
    def _pure(self, t, item):
        """Is it the only item on the upstream tiles too? Mixing farther downstream does not affect the tap."""
        return self.L('''local b=game.surfaces.nauvis.find_entities_filtered{position={%d+.5,%d+.5},radius=.3,type="transport-belt"}[1] local ok=b~=nil
         local function only_item(e) for l=1,2 do local k=e.get_transport_line(l) if k.get_item_count("%s")<#k then return false end end return true end
         for _,facing_side in pairs{"inputs"} do local c={b} for path_step=1,40 do local n={} for _,e in pairs(c) do for _,v in pairs(e.belt_neighbours[facing_side]) do if v.type=="transport-belt" then n[#n+1]=v if not only_item(v) then ok=false end end end end if not ok or #n==0 or #n>4 then break end c=n end if not ok then break end end rcon.print(ok and 1 or 0)''' % (t[0], t[1], item)) == "1"

    def foreign_items(self, t, item):
        """Other items that feed into belt t, however far upstream, including through splitters and underground belts, and machine outputs that have not arrived yet. Even one unused item can eventually clog the line."""
        r = self.J('''local s=game.surfaces.nauvis local it="%s" local b=s.find_entities_filtered{position={%d+.5,%d+.5},radius=.3,type="transport-belt"}[1] if not b then rcon.print("{}") return end
         local vis,pending_queue,i,o={[b.unit_number]=true},{b},1,{} local x0,y0,x1,y1=b.position.x,b.position.y,b.position.x,b.position.y
         local function put_in(q) if q and q.type~="entity-ghost" and not vis[q.unit_number] then local f=q.type=="splitter" and q.splitter_filter if f and (type(f.name)=="string" and f.name or f.name and f.name.name)==it then return end vis[q.unit_number]=true pending_queue[#pending_queue+1]=q local p=q.position x0,y0,x1,y1=math.min(x0,p.x),math.min(y0,p.y),math.max(x1,p.x),math.max(y1,p.y) end end
         while pending_queue[i] and i<4000 do local e=pending_queue[i] i=i+1 for l=1,e.get_max_transport_line_index() do for _,c in pairs(e.get_transport_line(l).get_contents()) do if c.name~=it then o[c.name]=(o[c.name] or 0)+c.count end end end for _,q in pairs(e.belt_neighbours.inputs) do put_in(q) end if e.type=="underground-belt" and e.belt_to_ground_type=="output" then put_in(e.underground_belt_neighbour) end end
         for _,e in pairs(s.find_entities_filtered{force="player",type="inserter",area={{x0-3,y0-3},{x1+3,y1+3}}}) do local d,p=e.drop_target,e.pickup_target if d and d.unit_number and vis[d.unit_number] and p and p.type=="assembling-machine" then local q=p.get_recipe() if q then for _,z in pairs(q.products) do if z.type=="item" and z.name~=it then o[z.name]=(o[z.name] or 0)+100 end end end end end
         rcon.print(helpers.table_to_json(o))''' % (item, t[0], t[1]))
        return sorted(k for k, n in r.items() if n > 3) if isinstance(r, dict) else []      # up to 3 stray items do not count as a mix

    def flow_rate(self, t, item):
        """(maximum per minute, amount left in chests) for what feeds belt t, traced upstream. (0, 0) means only leftovers remain."""
        r = self.J('''local s=game.surfaces.nauvis local it="%s" local b=s.find_entities_filtered{position={%d+.5,%d+.5},radius=.3,type="transport-belt"}[1] if not b then rcon.print("{}") return end
         local n={} for k,v in pairs(defines.entity_status) do n[v]=k end local vis,pending_queue,i={[b.unit_number]=true},{b},1 local x0,y0,x1,y1=b.position.x,b.position.y,b.position.x,b.position.y local action_pace,storage_chest,seen_one=0,0,{}
         local function put_in(q) if q and q.type~="entity-ghost" and not vis[q.unit_number] then vis[q.unit_number]=true pending_queue[#pending_queue+1]=q local p=q.position x0,y0,x1,y1=math.min(x0,p.x),math.min(y0,p.y),math.max(x1,p.x),math.max(y1,p.y) end end
         local conveyor_belt={["transport-belt"]=1,["underground-belt"]=1,splitter=1}
         for iteration=1,4 do
          while pending_queue[i] and i<6000 do local e=pending_queue[i] i=i+1 for _,q in pairs(e.belt_neighbours.inputs) do put_in(q) end if e.type=="underground-belt" and e.belt_to_ground_type=="output" then put_in(e.underground_belt_neighbour) end end
          local before_state=#pending_queue
          for _,e in pairs(s.find_entities_filtered{force="player",type={"inserter","mining-drill"},area={{x0-6,y0-6},{x1+6,y1+6}}}) do local d=e.drop_target if d and d.unit_number and vis[d.unit_number] and not seen_one[e.unit_number] then
           if e.type=="mining-drill" then seen_one[e.unit_number]=true local m=e.mining_target if m and m.name==it and n[e.status]~="no_power" then action_pace=action_pace+60*e.prototype.mining_speed/m.prototype.mineable_properties.mining_time end
           else local p=e.pickup_target if p and p.unit_number then seen_one[e.unit_number]=true
            if conveyor_belt[p.type] then if p.type~="splitter" and p.get_item_count(it)>0 then put_in(p) end
            elseif not seen_one[p.unit_number] then seen_one[p.unit_number]=true
             if p.type=="assembling-machine" or p.type=="furnace" then local q=p.get_recipe() or (p.type=="furnace" and p.previous_recipe and prototypes.recipe[type(p.previous_recipe.name)=="string" and p.previous_recipe.name or p.previous_recipe.name.name]) local z=n[p.status] if q and (z=="working" or z=="full_output" or z=="low_power") then for _,o in pairs(q.products) do if o.name==it then action_pace=action_pace+60*p.crafting_speed/q.energy*(o.amount or ((o.amount_min or 1)+(o.amount_max or 1))/2)*(o.probability or 1) end end end
             else storage_chest=storage_chest+p.get_item_count(it) end end end end end end
          if #pending_queue==before_state then break end end
         rcon.print(helpers.table_to_json{action_pace=action_pace,storage_chest=storage_chest})''' % (item, t[0], t[1]))
        action_pace, storage_chest = r.get("action_pace") or 0, r.get("storage_chest") or 0
        if storage_chest and any(f["site_kind"] == "train" and f["item"] == item for f in self.F.values()):
            action_pace += sum(self.F[k]["per_minute"] for k in self._owners(t, item) if self.F[k]["site_kind"] == "train")
        return round(action_pace, 1), round(storage_chest)

    @staticmethod
    def _same_one(t, u):
        """Are these two consecutive tiles on the same straight belt run?"""
        return t[2] == u[2] and (t[1] == u[1] and abs(t[0] - u[0]) < 12 if t[2] in (4, 12) else t[0] == u[0] and abs(t[1] - u[1]) < 12)

    def _tap(self, M, t, nom, facing_side=None):
        """Splitter tap on belt t. Returns (entities, output tile, direction) or None if there is no room beside it."""
        x, y, d, _, entity_kind, _ = t; dx, dy = STEP_DELTA[d]
        for lx, ly in (facing_side,) if facing_side is not None else ((-dy, dx), (dy, -dx)):
            a, b = (x + lx, y + ly), (x + lx + dx, y + ly + dy)
            c = (b[0] + dx, b[1] + dy)
            if a in M.occupied_tiles or b in M.occupied_tiles or c in M.occupied_tiles: continue
            return [{"name": entity_kind.replace("transport-belt", "splitter"), "x": x + .5 + lx / 2, "y": y + .5 + ly / 2, "dir": d, "change_setting": True, "id": nom}, {"name": entity_kind, "x": b[0] + .5, "y": b[1] + .5, "dir": d, "id": nom}], (a, b), d
        return None

    landfill_tiles = False; spilled = 0      # whether the current connection can use landfill, and how much it needs
    spare_margin = 45      # how many tiles to search beyond both ends of a belt
    def with_detour(self, f):
        """Routes a connection locally and widens the search only if there is no path. This can go around a lake or long cliff."""
        try: return f()
        except CannotDo as e:
            if "no free path from the belts" not in str(e) or self.spare_margin != 45: raise
            missing_now = ("not enough materials", "by hand would take"); shortfall = ""; self.spare_margin = 160
            try:
                if self.C.d["craft_recipes"].get("landfill", {}).get("ok") or (self.mod("craft_materials") or {}).get("landfill"):      # cheapest route, whether it skirts the water or crosses on landfill patches
                    self.landfill_tiles = True; self.spilled = 0
                    try:
                        t, g = f(); return t + (f" It crosses water on {self.spilled} tiles of landfill, underground between them." if self.spilled else ""), g
                    except CannotDo as e2:
                        if self.spilled and any(q in str(e2) for q in missing_now): shortfall = f" A shorter way across the water needs {self.spilled} landfill (50 stone each), more than you can pay now."
                    finally: self.landfill_tiles = False
                r = f(); return (r[0] + shortfall, r[1]) if shortfall else r
            except CannotDo as e2: raise (e2 if any(q in str(e2) for q in missing_now) else e) from None      # report the material shortfall when a route exists
            finally: self.spare_margin = 45
    def _area_box(self, *p, m=45): X, Y = [c[0] for c in p], [c[1] for c in p]; return (min(X) - m, min(Y) - m, max(X) + m, max(Y) + m)

    def _cap_belt(self, c, exact_value=False):
        """Obstacles blocking a belt at tile c or beside it."""
        x, y = c
        for r in ((0, 2) if exact_value else (4,)):
            d = self.J('''local s=game.surfaces.nauvis local A={{%.1f,%.1f},{%.1f,%.1f}} local o={} local seen={}
             if s.count_tiles_filtered{area=A,collision_mask="water_tile",limit=1}>0 then o[#o+1]="water" end
             local lib={resource=1,character=1,unit=1,corpse=1,["item-entity"]=1,fish=1,tree=1,["simple-entity"]=1,["character-corpse"]=1,["highlight-box"]=1,["flying-text"]=1,["item-request-proxy"]=1,smoke=1,["smoke-with-trigger"]=1,fire=1,sticker=1,projectile=1,stream=1,explosion=1,["particle-source"]=1,["spider-leg"]=1,["logistic-robot"]=1,["construction-robot"]=1,["rail-remnants"]=1,["optimized-decorative"]=1,["deconstructible-tile-proxy"]=1,["tile-ghost"]=1}
             for _,e in pairs(s.find_entities(A)) do if not lib[e.type] then local k=e.type=="cliff" and "cliffs" or e.name if not seen[k] then seen[k]=true o[#o+1]=k end end end
             rcon.print(helpers.table_to_json(o))''' % (x - r + .1, y - r + .1, x + r + .9, y + r + .9))
            if isinstance(d, list) and d: return d[:4]
        return []

    def carries_item(self, item, goal_points, origin_point=None, entity_kind="transport-belt", extra=(), remove_one=(), request_action=0, taps=None, to_labs=False):
        """Routes item to each destination (tile, arrival direction). origin_point: (tile, direction) of an existing belt end. Otherwise, looks for a base belt."""
        if not origin_point and not self.has_splitter(): raise CannotDo(self.no_splitter(item))
        nom = f"{item}"; prox = goal_points[0][0]; latest = "no belt carries it alone with room beside it for a splitter"
        cands = [None] if origin_point else self.taps(item, prox) if taps is None else taps
        used_items = []; fast_ones = list(CROSSING); grouped_together = to_labs and taps is not None
        lab_belts = {(x, y) for f in self.F.values() if f.get("lab_openings") for x, y, _ in f["text_lines"]["research"]} if to_labs and not origin_point else set()
        dry_ones, dirty_ones, mixed_fluids = [], [], {}
        def active_ones():
            """Belts with a continuing supply first, then belts draining a chest. Skip belts with only leftovers."""
            item_remnants, chest_entities, underfed = [], [], []; check_that = 0       # underfed: supply less than requested; use only if there is no better option
            for t in cands:
                if not t: yield t; continue
                if tuple(t[:2]) in lab_belts: continue      # avoid drawing a mix from this belt even before the second science pack arrives
                if not grouped_together and (any(abs(t[0] - u[0]) + abs(t[1] - u[1]) < 25 for u in used_items) or any(self._same_one(t, u) for u in item_remnants + dirty_ones + [f[1] for f in underfed])): continue
                if not self._pure(t, item): continue
                check_that += 1
                if check_that > (40 if underfed else 150): break
                if not (q := self.flow_rate(t, item))[0]:
                    item_remnants.append(t)
                    if q[1]: chest_entities.append(t)
                    continue
                if x := self.foreign_items(t, item): dirty_ones.append(t); mixed_fluids.update(dict.fromkeys(x)); continue
                if q[0] < request_action: underfed.append((q[0], t)); continue
                yield t
            yield from (t for _, t in sorted(underfed, key=lambda f: -f[0]))
            dry_ones.extend(t for t in item_remnants if t not in chest_entities); yield from (c for c in chest_entities if not self.foreign_items(c, item))
        def attempt_count():
            for t in active_ones():
                p = origin_point[0] if origin_point else (t[0], t[1])
                if not grouped_together and any(abs(p[0] - u[0]) + abs(p[1] - u[1]) < 25 for u in used_items): continue
                if len(used_items) >= 5: return
                base = t[4] if t and t[4] in CROSSING else entity_kind; found_ones = self.affordable_belts()
                if t and base not in found_ones: base = "transport-belt"      # an express belt can feed a basic belt branch
                # if there is no route, retry with the next belt tier for longer underground spans
                for tp in [base] + [c for c in fast_ones[fast_ones.index(base) + 1:] if c in found_ones]:
                    yield t, p, tp
        stopped_at = None
        for t, p, tp in attempt_count():
            self.use_output = tuple(origin_point[0]) if origin_point else None
            try:
                area_box = self._area_box(p, *[m[0] for m in goal_points], m=self.spare_margin)
                M = self.map_layout(area_box)
                if self.landfill_tiles: M.with_landfill()
            finally: self.use_output = None
            M.occupied_tiles -= {tuple(c) for c in remove_one}
            for e in extra: M.add_piece(dict(e))
            for e, q in zip(extra, extra[1:]):      # underground belts cannot pass through in the same direction either
                if e.get("connection_opening") == "input" and q.get("connection_opening") == "output": X, Y = sorted((math.floor(e["x"]), math.floor(q["x"]))), sorted((math.floor(e["y"]), math.floor(q["y"]))); M.segments.update((e["dir"] % 8, (x, y)) for x in range(X[0], X[1] + 1) for y in range(Y[0], Y[1] + 1))
            for m, _ in goal_points:
                if tuple(m) in M.fixed_value: raise CannotDo(f"something was built on the tile {m[0]},{m[1]} that this input needs")
            M.occupied_tiles = (M.occupied_tiles | {tuple(m[0]) for m in goal_points}) - ({(m[0] - STEP_DELTA[dm][0], m[1] - STEP_DELTA[dm][1]) for m, dm in goal_points} - M.fixed_value - getattr(M, "ahead", set()) - {tuple(m[0]) for m in goal_points})      # the tile in front of each input is reserved for its own belt
            if origin_point:
                a, d = tuple(origin_point[0]), origin_point[1]; z = (a[0] + STEP_DELTA[d][0], a[1] + STEP_DELTA[d][1])
                if z not in M.fixed_value: M.occupied_tiles.discard(z)
            else:
                z = self._tap(M, t, nom)
                if not z: continue
                for e in z[0]: M.ents.append(e)
                M.occupied_tiles.update(z[1]); a, d = z[1][1], z[2]
            if p not in used_items: used_items.append(p)
            try:
                for i, (m, dm) in enumerate(goal_points):
                    m = tuple(m); n0 = len(M.ents)
                    if i == 0: M.long_one(a, d, m, dm, tp, nom)
                    else:                      # subsequent branches start from the newly routed belt
                        B = {(math.floor(e["x"]), math.floor(e["y"])): e for e in M.ents if e.get("name") == tp and e["id"] == nom}; ok = False; can_do, failures = None, 0
                        for c, e in sorted(B.items(), key=lambda q: abs(q[0][0] - m[0]) + abs(q[0][1] - m[1])):
                            dx, dy = STEP_DELTA[e["dir"]]; at, ad = B.get((c[0] - dx, c[1] - dy)), B.get((c[0] + dx, c[1] + dy))
                            if not at or not ad or at["dir"] != e["dir"] or ad["dir"] != e["dir"]: continue
                            z = self._tap(M, (*c, e["dir"], 8, tp, 0), nom)
                            if not z or can_do and not can_do(z[1][1], z[2]): continue
                            copy_value = (list(M.ents), set(M.occupied_tiles), set(M.segments)); M.ents.remove(e); z[0][0].pop("change_setting"); M.ents += z[0]; M.occupied_tiles.update(z[1])
                            try: M.long_one(z[1][1], z[2], m, dm, tp, nom); ok = True; break
                            except CannotJoin:
                                M.ents, M.occupied_tiles, M.segments = copy_value; failures += 1
                                if failures == 8: break
                                can_do = can_do or M.arrivals(m, dm, tp)      # each failed search explores half the map: from here, try only tiles with a path to the destination
                        if not ok: raise CannotJoin(nom)
                L = [e for e in M.ents if e["name"] != "old_one"]
                for e in L if M.fill_material else ():
                    w, h = ((2, 1) if e["dir"] % 8 == 0 else (1, 2)) if "splitter" in e["name"] else (1, 1)
                    if (c_ := [[x, y] for x in range(math.floor(e["x"] - w / 2 + .01), math.ceil(e["x"] + w / 2 - .01)) for y in range(math.floor(e["y"] - h / 2 + .01), math.ceil(e["y"] + h / 2 - .01)) if (x, y) in M.fill_material]): e["landfill_tiles"] = c_
                return L, p
            except CannotJoin:
                latest = f"no free path from the belts at {p[0]},{p[1]}" + (". With underground-belt it could pass below what is in the way, but it is not unlocked:" + self._blocked("underground-belt") if entity_kind in M.no_crossing else "")
                if getattr(M, "stopped_at", None): stopped_at = (p, M.stopped_at)
        if mixed_fluids and not used_items: latest = f"the belts with it also carry {', '.join(list(mixed_fluids)[:4])}, and what nobody takes would block the line. Make {item} in a factory of yours"
        elif dry_ones and not used_items: latest = "the only belts with it hold leftovers: nothing is making it for them now. Make it in a factory"
        elif dry_ones: latest += "; the other belts with it hold only leftovers"
        if stopped_at and latest.startswith("no free path") and (what_kind := self._cap_belt(*stopped_at[1])):
            q, ex = stopped_at[1]; latest = latest.replace(f"at {stopped_at[0][0]},{stopped_at[0][1]}", f"at {stopped_at[0][0]},{stopped_at[0][1]} (blocked {'at' if ex else 'around'} {q[0]},{q[1]} by {', '.join(what_kind)})", 1)
        raise CannotDo(f"cannot bring {item}: {latest}")

    # --- connections
    def fluid_mixes(self, n):
        """Places a short stub in front of each raw material input, with each material entering on its own side."""
        f = self.F[n]; items_consumed = Counter()
        try:
            for e in f["goes_in"]:
                if "d" in e or e["fluid_mix"]: continue
                try: items_consumed.update(self._fluid_mix(n, e, e))
                except CannotDo:      # obstacles in front block a surface belt, so go underground
                    if e["entity_kind"] in self.no_crossing() or e["fluid_mix"]: raise
                    items_consumed.update(self._fluid_mix(n, e, None))
        finally: self.save_game()
        return items_consumed
    def fluid_mix_snapshot(self, n):
        f = self.F.get(n); return ([list(p) for p in f["components"]], [(e.get("fluid_mix"), e.get("segment")) for e in f.get("goes_in") or ()]) if f else None
    def undo_fluid_mixes(self, n, snapshot):
        """If the line could not be built, return the input stubs to stock and restore anything they displaced."""
        f = self.F.get(n)
        if not f or not snapshot or [e.get("fluid_mix") for e in f.get("goes_in") or ()] == [m for m, _ in snapshot[1]]: return
        k = lambda p: (p[0], p[1], p[2]); before_state = {k(p) for p in snapshot[0]}; current_value = {k(p) for p in f["components"]}; remove_one = [p for p in f["components"] if k(p) not in before_state]; add_piece = [p for p in snapshot[0] if k(p) not in current_value]
        dirs = {(e["c"][0] + .5, e["c"][1] + .5): e.get("d", E) for e in f["goes_in"]}
        if remove_one: self.mod("tear_down", components=remove_one)
        if add_piece: self.build_entities([{"name": p[0], "x": p[1], "y": p[2], "dir": dirs.get((p[1], p[2]), E)} for p in add_piece])
        f["components"] = snapshot[0]
        for e, (m, t) in zip(f["goes_in"], snapshot[1]):
            e["fluid_mix"] = m
            if t is None: e.pop("segment", None)
            else: e["segment"] = t
        self.save_game()
    def _fluid_mix(self, n, e, except_for):
        """An input stub. except_for: the input itself, so it can use the tiles reserved in front of it."""
        x, y = e["c"]; dry_site = e["entity_kind"] in self.no_crossing(); M = self.map_layout((x - 38, y - 30, x + 6, y + 30), except_for); mx, underground_part, remove_one = x - 1, [], []
        if (mx, y) in M.occupied_tiles:                 # boxed in by other belts: enter underground
            j = next((j for j in range(2, CROSSING[e["entity_kind"]] + 1) if not {(x - j, y), (x - j - 1, y)} & M.occupied_tiles and not any((4, (x - i, y)) in M.segments for i in range(j + 1))), None)
            if not j: raise CannotDo(f"the input at {x},{y} is walled in by other belts")
            if dry_site: raise CannotDo(f"the input at {x},{y} is walled in, and underground-belt, which would pass below, is not unlocked:" + self._blocked("underground-belt"))
            u = e["entity_kind"].replace("transport-belt", "underground-belt"); mx, remove_one = x - j - 1, [(x + .5, y + .5)]
            underground_part = [{"name": u, "x": x - j + .5, "y": y + .5, "dir": E, "connection_opening": "input", "id": "fluid_mix"}, {"name": u, "x": x + .5, "y": y + .5, "dir": E, "connection_opening": "output", "id": "fluid_mix"}]
            M.occupied_tiles.add((x - j, y)); M.segments.update((4, (x - i, y)) for i in range(j + 1))
        M.occupied_tiles.add((mx, y))
        for q in sorted(((a, b) for a in range(mx - 26, mx - 3) for b in range(y - 24, y + 25)), key=lambda q: abs(q[0] - mx + 8) + abs(q[1] - y)):
            a, b = q
            if any((a + i, b + j) in M.occupied_tiles for i in range(-2, 3) for j in range(-2, 3)): continue
            M2 = PlacementMap.__new__(PlacementMap); M2.__dict__ = {**M.__dict__, "ents": [], "occupied_tiles": set(M.occupied_tiles), "segments": set(M.segments)}
            for i in (-1, 0): M2.add_piece({"name": e["entity_kind"], "x": a + i + .5, "y": b + .5, "dir": E, "id": "fluid_mix"})
            M2.occupied_tiles |= {(a, b - 1), (a, b + 1), (a, b - 2), (a, b + 2)}
            try: M2.long_one((a, b), E, (mx, y), E, e["entity_kind"], "fluid_mix")
            except CannotJoin: continue
            g = self.build_entities(M2.ents + underground_part, remove_one, n)
            if remove_one: self.F[n]["components"] = [p for p in self.F[n]["components"] if (p[1], p[2]) != remove_one[0] or p[0] != e["entity_kind"]]      # its belt is off the map: while it stayed recorded, undoing did not put it back
            e["fluid_mix"] = [a, b]; e["segment"] = [[math.floor(z["x"]), math.floor(z["y"])] for z in M2.ents]; return g
        raise CannotDo(f"no room in front of the input at {x},{y}")

    def _stock_chests(self, n): return [(math.floor(p[1]), math.floor(p[2])) for p in self.F[n].get("stock", ())] if n else []
    def _remove_stock(self, n):
        """Removes the storage inserter and chest at a free output and returns everything to inventory."""
        f = self.F[n]; q = f.pop("stock", None)
        if not q: return
        self.mod("tear_down", components=q); s = {tuple(p[:3]) for p in q}; f["components"] = [p for p in f["components"] if tuple(p[:3]) not in s]
        if f.get("destination_site") == "stock": f.pop("destination_site")
    def _restock_inventory(self, item, n, items_consumed):
        if not n: return "", items_consumed
        if self.F[n].get("storage_chest"): return f" {n} still fills stock with {item} beside its belt.", items_consumed
        try: t, g = self._adjacent_chest(item, [n], restock=True)
        except CannotDo as e: return f" {item} from {n} no longer goes to stock ({e}).", items_consumed
        notice_text = f" {n} still fills stock with {item} beside its belt."
        if " WARNING: " in t: notice_text = f" The stock chest for {item} beside {n}'s belt has an unpowered inserter ({t.partition(' WARNING: ')[2].rstrip('.')})."
        return notice_text, dict(Counter(items_consumed) + Counter(g))
    def _unoccupied(self, item, a=None):
        """Our constructions with a free output for item: unconnected outputs first, then outputs feeding only a chest. Updates the belt endpoint if it was left open."""
        sal = lambda f: (f.get("output_ports") or {}).get(item) or (f["goes_out"] if f["item"] == item else None)
        C = [k for k, f in self.F.items() if sal(f) and k != a]
        L = [k for k in C if not self.F[k].get("destination_site") and "labs" not in self.F[k]["connected_items"]] + [k for k in C if self.F[k].get("destination_site") == "stock" and self.F[k].get("stock") and "labs" not in self.F[k]["connected_items"]]
        if any([self._has_output_end(self.F[k]) for k in L if not self.F[k].get("destination_site")]): self.save_game()
        if a in self.F:
            z = self.F[a]["area_box"]; d = lambda k: abs(sal(self.F[k])["c"][0] - (z[0] + z[2]) / 2) + abs(sal(self.F[k])["c"][1] - (z[1] + z[3]) / 2)
            C.sort(key=d); L.sort(key=lambda k: (bool(self.F[k].get("destination_site")), d(k)))
        return C, L
    def _only_from(self, item, a, origin):
        """Like _unoccupied, but checks only the specified construction. If it does not make the material or its output serves another destination, reports that instead of using another source."""
        if origin not in self.F: raise CannotDo(f"unknown construction {origin} in from")
        C, L = self._unoccupied(item, a); f = self.F[origin]
        if origin == a: raise CannotDo(f"{origin} cannot feed itself")
        if origin not in C: raise CannotDo(f"{origin} does not deliver {item}" + (f"; it delivers {f['item']}" if f["goes_out"] else ""))
        if a == "labs" or a in self.F and self.F[a]["site_kind"] == "labs": return [origin], [origin]
        if origin not in L and a != "stock": raise CannotDo(f"the output of {origin} already goes to {f.get('destination_site') or 'the labs'}. Without from, connect looks for a branch of any belt that has {item} to spare")
        return [origin], [origin]
    def _stock(self, item, origin=None):
        """Places an inserter and chest at a free output to add the material to stock."""
        if item in self.C.d["fluid_items"]: raise CannotDo(f"{item} is a fluid and cannot be stored in a chest")
        C = [k for k, f in self.F.items() if f["item"] == item and f["goes_out"] and f["goes_out"]["entity_kind"] in CROSSING]
        L = [k for k in C if not (self.F[k].get("destination_site") or self.F[k].get("storage_chest")) and "labs" not in self.F[k]["connected_items"] and origin in (None, k)]
        if not L:
            if (already_now := [k for k in C if self.F[k].get("destination_site") == "stock" and origin in (None, k)]): raise CannotDo(f"{already_now[0]} already puts {item} into a stock chest")
            return self._adjacent_chest(item, [k for k in C if origin in (None, k)])
        if any([self._has_output_end(self.F[k]) for k in L]): self.save_game()
        T = self.mod("craft_materials"); T = T if isinstance(T, dict) else {}; R = self.C.d["craft_recipes"]
        storage_chest = next((c for c in ("steel-chest", "iron-chest", "wooden-chest") if T.get(c, 0) >= 1), "iron-chest" if R.get("iron-chest", {}).get("ok") else "wooden-chest")
        latest = ""
        for n in L:
            f = self.F[n]; sx, sy = f["goes_out"]["c"]; sd = f["goes_out"].get("d", E)
            inserter_arm = "fast-inserter" if f.get("per_minute", 0) > 45 and (T.get("fast-inserter", 0) >= 1 or R.get("fast-inserter", {}).get("ok") and not self.item_counts({"fast-inserter": 1}, smelt_materials=True, force_action=False)[3]) else "inserter"
            self.use_output = (sx, sy)
            try: M = self.map_layout((sx - 4, sy - 4, sx + 5, sy + 5))
            finally: self.use_output = None
            location = next((((sx + u, sy + v), (sx + 2 * u, sy + 2 * v), (k + 8) % 16) for k in (sd, (sd - 4) % 16, (sd + 4) % 16) for u, v in (STEP_DELTA[k],) if (sx + u, sy + v) not in (M.fixed_value if k == sd else M.occupied_tiles) and (sx + 2 * u, sy + 2 * v) not in M.occupied_tiles), None)
            if not location: latest = f"no room for an inserter and a chest at the end of {n}'s belt ({sx},{sy})"; continue
            a, b, d = location; ents = [{"name": inserter_arm, "x": a[0] + .5, "y": a[1] + .5, "dir": d}, {"name": storage_chest, "x": b[0] + .5, "y": b[1] + .5, "dir": 0, "upper_cap": 11}]
            g = Counter(self.build_entities(ents, origin=n)); f["destination_site"] = "stock"; f["stock"] = self._item_list(ents); self.save_game(); self.instant(); lit_lamp = ""
            if "power" in f["connected_items"] and self.no_pole(n):
                try: g.update(self.lit_lamp(n)[1])
                except CannotDo as e: lit_lamp = f" WARNING: its new inserter has no electricity: {e}."
            return f"CONNECTED: {n} now puts {item} into a {storage_chest} (up to 10 stacks) for stock.{lit_lamp}" + self.wait_time(n), dict(g)
        raise CannotDo(latest)
    def _adjacent_chest(self, item, C, restock=False):
        """When all outputs already serve other destinations, place an inserter and chest beside one belt while leaving it connected. Start with the one with spare capacity."""
        C = [k for k in C if restock or "labs" not in self.F[k]["connected_items"]]; unoccupied = [k for k in C if not self.F[k].get("storage_chest")]
        if not C: raise CannotDo(f"no factory or mine of yours whose output belt can fill stock makes {item}")
        if not unoccupied: raise CannotDo(f"{' and '.join(C)} already fill{'s' if len(C) == 1 else ''} a stock chest of {item} beside the belt")
        T = self.mod("craft_materials") or {}; R = self.C.d["craft_recipes"]; storage_chest = next((c for c in ("steel-chest", "iron-chest", "wooden-chest") if T.get(c, 0) >= 1), "iron-chest" if R.get("iron-chest", {}).get("ok") else "wooden-chest"); latest = "its belt has no straight stretch with room beside it for an inserter and a chest"
        fluid_mix = {tuple(c) for f in self.F.values() for e in f["goes_in"] if len(set(e["sides"].values())) > 1 for c in e.get("segment") or ()}
        for n in sorted(unoccupied, key=lambda k: (not self._idle_one(k), -self.F[k].get("per_minute", 0))):
            f = self.F[n]; sx, sy = f["goes_out"]["c"]
            r = l_(self.J('''local s=game.surfaces.nauvis local it="%s" local b=s.find_entities_filtered{position={%d+.5,%d+.5},radius=.3,type="transport-belt",force="player"}[1] local o,vis={},{}
             local function pure_fluid(e) for l=1,2 do local q=e.get_transport_line(l) if q.get_item_count(it)<#q then return false end end return true end
             local function put_in(e) o[#o+1]={math.floor(e.position.x),math.floor(e.position.y),e.direction,e.name} end
             if %s and b then local e=b for j=1,40 do local q=e.belt_neighbours.inputs if #q~=1 or q[1].type~="transport-belt" or q[1].direction~=e.direction or q[1].belt_shape~="straight" or not pure_fluid(q[1]) then break end e=q[1] put_in(e) end end
             while b and #o<40 and not vis[b.unit_number] and pure_fluid(b) do vis[b.unit_number]=true if b.type=="transport-belt" and b.belt_shape=="straight" then put_in(b) end local q=nil if b.type=="underground-belt" and b.belt_to_ground_type=="input" then q=b.underground_belt_neighbour else q=b.belt_neighbours.outputs[1] end b=q and (q.type=="transport-belt" or %s and q.type=="underground-belt") and q or nil end rcon.print(helpers.table_to_json(o))''' % (item, sx, sy, *["true" if restock else "false"] * 2)))
            if not r: continue
            M = self.map_layout(self._area_box(*[q[:2] for q in r], m=6)); P = self.power_poles(self._area_box(*[q[:2] for q in r], m=12)); S_ = []
            own_entities = {(math.floor(p[1]), math.floor(p[2])): k for k in dict.fromkeys([*f.get("graph_branches", ()), f.get("destination_site"), n]) if k in self.F for p in self.F[k]["components"] if p[0] in CROSSING}      # if the output belt is too short, use the line coming off it
            for i, (x, y, d, entity_kind) in enumerate(r):
                if (x, y) in fluid_mix: continue
                dx, dy = STEP_DELTA[d]
                for u, v in ((dy, -dx), (-dy, dx)):
                    graph_branch = []
                    if restock:
                        # The splitter keeps feeding the consumer even if the inserter drains its branch.
                        if (x, y) == (sx, sy) or (x, y) not in own_entities or not (q := self._tap(M, (x, y, d, 0, entity_kind, 0), item, (u, v))): continue
                        graph_branch, (_, (bx, by)), _ = q; a, b = (bx + dx, by + dy), (bx + 2 * dx, by + 2 * dy); turn_piece = (d + 8) % 16
                    else: a, b = (x + u, y + v), (x + 2 * u, y + 2 * v); turn_piece = next(k for k, w in STEP_DELTA.items() if w == (-u, -v))
                    if a in M.occupied_tiles or a in M.fixed_value or b in M.occupied_tiles or b in M.fixed_value: continue
                    lit_lamp = any(max(abs(a[0] + .5 - p[0]), abs(a[1] + .5 - p[1])) <= p[4] for p in P if len(p) > 4 and isinstance(p[4], (int, float))); S_.append((not lit_lamp, i, a, b, turn_piece, graph_branch))
            for _, i, a, b, d, graph_branch in sorted(S_, key=lambda q: q[:5])[:3]:
                ents = [{"name": "inserter", "x": a[0] + .5, "y": a[1] + .5, "dir": d}, {"name": storage_chest, "x": b[0] + .5, "y": b[1] + .5, "dir": 0, "upper_cap": 11}]
                try: g = Counter(self.build_entities(graph_branch + ents, origin=n))
                except CannotDo as e: latest = str(e); continue
                if graph_branch:
                    x, y, _, entity_kind = r[i]; o = self.F[own_entities[x, y]]; o["components"] = [p for p in o["components"] if p[:3] != [entity_kind, x + .5, y + .5]]; o["components"].append([graph_branch[0][k] for k in ("name", "x", "y")])
                f["storage_chest"] = self._item_list(ents); self.save_game(); self.instant(); lit_lamp = ""
                if "power" in f["connected_items"] and self.no_pole(n):
                    try: g.update(self.lit_lamp(n)[1])
                    except CannotDo as e: lit_lamp = f" WARNING: its new inserter has no electricity: {e}."
                va = [q for q in (f.get("destination_site"), *f.get("graph_branches", ()), "labs" if "labs" in f["connected_items"] else None) if q]
                return f"CONNECTED: an inserter beside the belt of {n} now puts {item} into a {storage_chest} (up to 10 stacks) for stock; {n} still feeds {', '.join(va[:6])}{f' and {len(va) - 6} more' if len(va) > 6 else ''}, which get{'s' if len(va) == 1 else ''} less while the chest fills.{lit_lamp}", dict(g)
            if not S_: latest = f"the belt of {n} has no straight stretch with room for {'a stock branch' if restock else 'an inserter and a chest'}"
        raise CannotDo(latest)
    def connect_entities(self, item, a, origin=None, branch_line=False):
        """Connects a material or product to a factory (F1...), the labs, or stock. origin: our construction to use as the source."""
        if (f := self.F.get(a)) and f.get("site_kind") == "wall": raise CannotDo(f"{a} is a wall and takes no inputs")
        if f and is_flamethrower(f):
            if not any(x["fluid_type"] == item for x in f["fluid_items"]): raise CannotDo(f"{a} takes {self.combustible_items(f)} through a pipe")
            other_items = (set(f["connected_items"]) | set(self.turret_entities(a).get("fluid_items") or ())) - {item}
            if other_items: raise CannotDo(f"{a} already has {', '.join(sorted(other_items))}; connecting {item} would mix fluids in its pipe")
        if origin in self.F and origin != a and a in self.F and item in self.C.d["fluid_items"]: branch_line = True      # branch off a pipe anywhere, even if this or another fluid is already routed somewhere else
        if not branch_line and origin in self.F and origin != a and a in self.F and self.F[a]["site_kind"] != "labs" and item not in self.F[a]["connected_items"] and (self.F[origin].get("destination_site") or "labs" in self.F[origin]["connected_items"]) and origin in (q := self._unoccupied(item, a))[0] and origin not in q[1]:      # the belt already serves another destination: tap a branch off it
            try: return self.connect_entities(item, a, origin, branch_line=True)
            except CannotDo as e: raise CannotDo(f"the output of {origin} already goes to {self.F[origin].get('destination_site') or 'the labs'}, and no branch of its belt can be made: {e}. Without from, connect looks for a branch of any belt that has {item} to spare")
        if origin and branch_line:
            C, L = self._unoccupied(item, a)
            if origin not in C: raise CannotDo(f"{origin} does not deliver {item}")
            L = [origin] if origin in L else []
        elif origin in self.F and a in self.F and origin != a and self.F[a]["site_kind"] != "labs" and item in self.F[a]["connected_items"] and item not in self.C.d["fluid_items"] and origin in (q := self._unoccupied(item, a))[0] and origin not in q[1]: return self._distribute(item, a, origin)      # a already receives it: supplement it with the surplus from that construction
        elif origin: C, L = self._only_from(item, a, origin)
        if a == "stock": return self._stock(item, origin)
        if not origin: C, L = self._unoccupied(item, a)
        if a == "labs" or a in self.F and self.F[a]["site_kind"] == "labs":
            bl = None if a == "labs" else a
            if not L and bl and self.F[bl].get("lab_openings"): L = C
            if not L: return self._labs(item, None if bl else (C[0] if C else None), bl)
            wrong_ones = []
            for k in L:
                try: t, g = self._labs(item, k, bl); return t + (f" (skipped {', '.join(q for q, _ in wrong_ones)}, which could not reach the labs)" if wrong_ones else ""), g
                except CannotDo as e:
                    if any(q in str(e) for q in ("do not take", "both lanes busy", "already connected", "no belt feeds", "no belt of its own")): raise
                    wrong_ones.append((k, str(e)))
            if bl:
                try: return self._labs(item, None, bl)
                except CannotDo as e: wrong_ones.append(("base belts", str(e)))
            raise CannotDo(wrong_ones[0][1] if len(wrong_ones) == 1 else "; ".join(f"{k}: {e}" for k, e in wrong_ones))
        if a not in self.F: raise CannotDo(f"unknown destination {a}; use labs, stock, or one of {', '.join(self.F)}")
        f = self.F[a]
        if item in f["connected_items"] and item not in self.C.d["fluid_items"]:
            try: return self._mas(item, a, L)
            except CannotDo as e:      # nothing fits beside the line: if an adjacent belt is full of the same item, merge them with a splitter spanning both
                if (r := self._straddle(item, a, L)): return r
                raise
        if item in f["connected_items"]:
            if L and (flu := [x for x in f["fluid_items"] if x["fluid_type"] == item]): return self._reinforce_fluid(item, a, flu, L)
            raise CannotDo(f"{item} is already connected to {a}. If it gets too little, {self.another_one(item)}: its pipe can join the same network")
        flu = [x for x in f["fluid_items"] if x["fluid_type"] == item]
        if flu: return self._fluid(item, a, flu, origin if branch_line else None)
        connection_openings = [b for b in f.get("connection_openings", ()) if item in b["items"] or b["items"] == ["?"]]
        if (q := next((b for b in connection_openings if len(b["items"]) > 1), None)): raise CannotDo(f"the belt of {a} at {q['c'][0]},{q['c'][1]} carries {' and '.join(q['items'])} mixed; connect cannot do that, the player has to join it")
        if not connection_openings and not any(item in e["sides"].values() for e in f["goes_in"]): ent = sorted({v for e in f["goes_in"] for v in e["sides"].values()} | {x["fluid_type"] for x in f["fluid_items"]} | set(self.input_ports(f))); raise CannotDo(f"{a} does not take {item}" + (f"; it takes {', '.join(ent)}" if ent else "; it takes no inputs"))
        if L:            # price the whole connection before changing anything, so it can report the full shortfall for the stubs and line at once
            pag, err = [], None; slow_one = {}      # slow_one: connections affordable with a basic belt but not with the output belt tier
            for k in L:
                s = self.F[k]["goes_out"]; D_ = [abs(e["c"][0] - s["c"][0]) + abs(e["c"][1] - s["c"][1]) for e in f["goes_in"] if item in e["sides"].values()]; segment_length = max(D_, default=0) + 4 * len(D_)
                try: self.pay_cost({s["entity_kind"]: math.ceil(segment_length * 1.05)}); pag.append(k)
                except CannotDo as e:
                    if s["entity_kind"] in CROSSING and s["entity_kind"] != "transport-belt":
                        try: self.pay_cost({"transport-belt": math.ceil(segment_length * 1.05)}); pag.append(k); slow_one[k] = s["entity_kind"]; continue
                        except CannotDo as e2: e = e2
                    err = err or e
            if not pag: raise err
            L = pag
        if not L: slow_one = {}
        direct_connections = [((e["c"][0] - dx, e["c"][1] - dy), e["d"]) for e in f["goes_in"] if "d" in e and item in e["sides"].values() for dx, dy in (STEP_DELTA[e["d"]],)]
        n0 = len(f["components"]); previous_result = self.fluid_mixes(a); extra_parts = len(f["components"]) - n0; goal_points = direct_connections + [((e["fluid_mix"][0], e["fluid_mix"][1] + (-1 if k == "1" else 1)), S if k == "1" else N) for e in f["goes_in"] if "d" not in e for k, v in e["sides"].items() if v == item] + [(tuple(b["c"]), b["d"]) for b in connection_openings]
        request_action = 0 if L else self.spend(item, a)
        T = self.taps(item, goal_points[0][0], source_point=origin) if branch_line and origin and not L and goal_points else None
        old_one, line_ends = self._old_line(item, f)
        if old_one and not line_ends and (D := self._owners(old_one[0], item)):      # its line is still connected to another of ours: only the record was missing
            for k in D:
                if a not in self.F[k].setdefault("graph_branches", []): self.F[k]["graph_branches"].append(a)
            f["connected_items"].append(item); self.save_game(); return f"CONNECTED: the {item} line that {a} already had still stands, and {', '.join(D)} feeds it. Nothing had to be built." + self.wait_time(a), dict(previous_result)
        if line_ends:      # the old line lost its supplier: extend it from the start to restore supply to it and its branches
            latest = ""
            for k in (L or [None]):
                for c in line_ends:
                    try: return self._extend(item, a, k, c, old_one, request_action)
                    except CannotDo as e:
                        if "not enough materials" in str(e) and len(L) <= 1: raise
                        latest = str(e)
            raise CannotDo(f"{a} still has its old {item} line, which starts at {line_ends[0][0][0]},{line_ends[0][0][1]} and has nothing behind it, and it cannot be extended: {latest}")
        wrong_ones = []
        for k in (L or [None]):
            self.use_blueprint = a if connection_openings else None; self.usa = direct_connections[0][0] if direct_connections else None
            try:
                ents, p = self.carries_item(item, goal_points, ((self.F[k]["goes_out"]["c"][0], self.F[k]["goes_out"]["c"][1]), self.F[k]["goes_out"].get("d", E)) if k else None, "transport-belt" if not k or k in slow_one else self.F[k]["goes_out"]["entity_kind"], remove_one=self._stock_chests(k) if k else (), request_action=request_action, taps=T)
                if k and k not in slow_one and self.F[k]["goes_out"]["entity_kind"] != "transport-belt":      # the actual route may be longer than the estimate
                    try: self._pay(self._with_landfill(ents))
                    except CannotDo: ents, p = self.carries_item(item, goal_points, ((self.F[k]["goes_out"]["c"][0], self.F[k]["goes_out"]["c"][1]), self.F[k]["goes_out"].get("d", E)), "transport-belt", remove_one=self._stock_chests(k), request_action=request_action); slow_one[k] = self.F[k]["goes_out"]["entity_kind"]
                if k: self._pay(self._with_landfill(ents))      # if this route is too expensive, try the next factory
                n = k; break
            except CannotDo as e: wrong_ones.append((k, str(e)))
            finally: self.use_blueprint = self.usa = None
        else: raise CannotDo(wrong_ones[0][1] if len(wrong_ones) == 1 else f"cannot bring {item} from any of {', '.join(k for k, _ in wrong_ones)}: " + "; ".join(f"{k} ({e})" for k, e in wrong_ones))
        material_flow = "" if n else self._flow(p, item, a, request_action)
        if n and n in slow_one and not any(e["name"] == slow_one[n] for e in ents): material_flow = f" It is laid with transport-belt (up to 450/min in each lane) because there are not enough materials for {slow_one[n]}, the kind that leaves {n}."
        stock = n if n and self.F[n].get("stock") else None; g = dict(Counter(self.build_entities(ents, origin=a, stock_for=stock)) + previous_result)
        for b in connection_openings: b["items"] = [item]
        if n: self.F[n]["destination_site"] = a
        else:
            for k in self._owners(p, item):
                if a not in self.F[k].setdefault("graph_branches", []): self.F[k]["graph_branches"].append(a)
        f.setdefault("text_lines", {})[item] = [[math.floor(e["x"]), math.floor(e["y"]), e["dir"]] for e in ents if e["name"] in CROSSING]
        f["connected_items"].append(item); self.save_game()
        notice_text, g = self._restock_inventory(item, stock, g)
        crossing_notice = f" (skipped {', '.join(k for k, _ in wrong_ones)}, which could not reach {a})" if wrong_ones else ""
        return f"CONNECTED: {item} now goes from the belt at {p[0]},{p[1]} to {len(goal_points)} input(s) of {a}, with {len(ents) + extra_parts} pieces.{material_flow}{crossing_notice}" + notice_text + self.wait_time(a), g
    def _beforehand(self, points):
        """{tile: number of those inputs reached by items on the tile}, tracing belts upstream."""
        r = self.J('''local s=game.surfaces.nauvis local o={} for _,p in pairs{%s} do local b=s.find_entities_filtered{position={p[1]+.5,p[2]+.5},radius=.6,type={"transport-belt","splitter","underground-belt"}}[1] if b then local vis,pending_queue,i={[b.unit_number]=true},{b},1
         local function put_in(q) if q and q.type~="entity-ghost" and not vis[q.unit_number] then vis[q.unit_number]=true pending_queue[#pending_queue+1]=q end end
         while pending_queue[i] and i<6000 do local e=pending_queue[i] i=i+1 if e.type=="transport-belt" then local k=math.floor(e.position.x)..","..math.floor(e.position.y) o[k]=(o[k] or 0)+1 end for _,q in pairs(e.belt_neighbours.inputs) do put_in(q) end if e.type=="underground-belt" and e.belt_to_ground_type=="output" then put_in(e.underground_belt_neighbour) end end end end rcon.print(helpers.table_to_json(o))''' % ",".join(f"{{{x},{y}}}" for x, y in points))
        return {tuple(map(int, k.split(","))): n for k, n in r.items()} if isinstance(r, dict) else {}
    def _old_line(self, item, f):
        """The former supply line for that material: (belt segments still standing, [(tile, direction)] where supply can be restored)."""
        L = f.get("text_lines", {}).get(item) or []
        if not L: return [], []
        r = self.J("""local s=game.surfaces.nauvis local b=s.find_entities_filtered{position={%d+.5,%d+.5},radius=.3,force="player",type={"transport-belt","underground-belt"}}[1] local o={} if b then local vis,pending_queue,i={[b.unit_number]=true},{b},1
         while pending_queue[i] and i<6000 do local e=pending_queue[i] i=i+1 local I={} for _,q in pairs(e.belt_neighbours.inputs) do if q.type~="entity-ghost" then I[#I+1]=q end end if e.type=="underground-belt" and e.belt_to_ground_type=="output" then local q=e.underground_belt_neighbour if q and q.type~="entity-ghost" then I[#I+1]=q end end
          if #I==0 and e.type=="transport-belt" then o[#o+1]={math.floor(e.position.x),math.floor(e.position.y),e.direction} end for _,q in pairs(I) do if not vis[q.unit_number] then vis[q.unit_number]=true pending_queue[#pending_queue+1]=q end end end end rcon.print(helpers.table_to_json{pie=b~=nil,o=o})""" % tuple(L[0][:2]))
        if not r["pie"]: return [], []
        if self._owners(L[0], item): return L, []
        mine_site = {(q[0], q[1]) for q in L}; C = []
        for x, y, d in sorted(r["o"] or [], key=lambda q: (q[0], q[1]) not in mine_site):
            dx, dy = STEP_DELTA[d]; C += [((x - ex, y - ey), k) for k, (ex, ey) in STEP_DELTA.items() if (ex, ey) != (-dx, -dy)]      # from behind or from the sides
        return (L, C) if C else ([], [])
    def _extend(self, item, a, n, line_end, old_one, request_action):
        s = self.F[n]["goes_out"] if n else None; f = self.F[a]; ents, p = self.carries_item(item, [line_end], (tuple(s["c"]), s.get("d", E)) if n else None, s["entity_kind"] if n else "transport-belt", remove_one=self._stock_chests(n) if n else (), request_action=request_action); material_flow = "" if n else self._flow(p, item, a, request_action)
        stock = n if n and self.F[n].get("stock") else None; g = self.build_entities(ents, origin=a, stock_for=stock)
        if n: self.F[n]["destination_site"] = a
        else:
            for k in self._owners(p, item):
                if a not in self.F[k].setdefault("graph_branches", []): self.F[k]["graph_branches"].append(a)
        f["text_lines"][item] = old_one + [[math.floor(e["x"]), math.floor(e["y"]), e["dir"]] for e in ents if e["name"] in CROSSING]; f["connected_items"].append(item); self.save_game()
        other_options = sorted(k for k, q in self.F.items() if k != a and item in self.input_ports(q) and item not in q["connected_items"] and (z := q.get("text_lines", {}).get(item)) and set(self._owners(z[0], item)) & set(self._owners(old_one[0], item)))
        for k in other_options:
            for d in self._owners(old_one[0], item):
                if k not in self.F[d].setdefault("graph_branches", []): self.F[d]["graph_branches"].append(k)
            self.F[k]["connected_items"].append(item)
        if other_options: self.save_game()
        notice_text, g = self._restock_inventory(item, stock, g)
        return f"CONNECTED: {a} still had its old {item} line with nothing behind it; {len(ents)} pieces now join it to {n or f'the belt at {p[0]},{p[1]}'}." + (f" {', '.join(other_options)}, fed from that same line, get{'s' if len(other_options) == 1 else ''} {item} again too." if other_options else "") + material_flow + notice_text + self.wait_time(a), g
    def _owners(self, p, item):
        """Our constructions whose outputs reach belt p, traced upstream."""
        S = {n: f["goes_out"]["c"] for n, f in self.F.items() if f["item"] == item and f["goes_out"]}
        r = self.J('''local s=game.surfaces.nauvis local b=s.find_entities_filtered{position={%d+.5,%d+.5},radius=.6,type={"transport-belt","splitter"}}[1] local o={} if b then local S={%s} local vis,pending_queue,i={[b.unit_number]=true},{b},1
         local function put_in(q) if q and q.type~="entity-ghost" and not vis[q.unit_number] then vis[q.unit_number]=true pending_queue[#pending_queue+1]=q end end
         while pending_queue[i] and i<6000 do local e=pending_queue[i] i=i+1 for k,c in pairs(S) do if math.abs(e.position.x-c[1]-.5)<=1 and math.abs(e.position.y-c[2]-.5)<=1 then o[k]=1 end end for _,q in pairs(e.belt_neighbours.inputs) do put_in(q) end if e.type=="underground-belt" and e.belt_to_ground_type=="output" then put_in(e.underground_belt_neighbour) end end end rcon.print(helpers.table_to_json(o))''' % (p[0], p[1], ",".join(f"{k}={{{x},{y}}}" for k, (x, y) in S.items())))
        return sorted(r) if isinstance(r, dict) else []
    def another_one(self, item): return f"place pumpjacks on more {item} wells with mine" if item in self.C.d["raw_materials"] and item in self.C.d["fluid_items"] and item != "water" else f"place another mine of {item} with mine" if item not in self.C.d["craft_recipes"] and item not in self.C.d["fluid_items"] and item not in (self.C.d.get("with_fluid") or {}) else f"build another factory of {item}"
    def _idle_one(self, n):
        """Is at least half of one of our constructions idle because its output is backed up?"""
        f = self.F[n]
        if f["site_kind"] == "train":
            if "power" not in f["connected_items"]: return False
            r = self._train_data(n)
            if r.get("wrong_ones") or r.get("broken_one") or r.get("dry_one") or r.get("current_status") == "no_path" or not f.get("red") and (r.get("trains", 0) > 1 or r.get("foreign_entities")): return False
            pile = r.get("pile") or 50
            return (r.get("unloaded") or 0) >= min(16 * pile, max(2 * f["per_minute"], 4 * pile))
        P = [q[1:3] for q in f.get("components", ()) if any(k in q[0] for k in ("mining-drill", "furnace", "assembling-machine", "chemical-plant", "centrifuge"))]
        r = self.J('''local s,e=game.surfaces.nauvis,defines.entity_status local n,k=0,0 for _,p in pairs{%s} do local m=s.find_entities_filtered{position=p,radius=.3,force="player",type={"mining-drill","furnace","assembling-machine"}}[1] if m then n=n+1 if m.status==e.waiting_for_space_in_destination or m.status==e.full_output then k=k+1 end end end rcon.print(helpers.table_to_json{n=n,k=k})''' % ",".join(f"{{{x},{y}}}" for x, y in P)) if P else {"n": 0, "k": 0}
        return r["n"] > 0 and r["k"] * 2 >= r["n"]
    def _distribute(self, item, a, origin=None):
        """If a already receives the material but needs more, tap surplus from another mine or factory that already supplies a destination, and route it into the line feeding a."""
        if (z := self.no_belt().get(a)): raise CannotDo(f"{item} is already connected to {a}, but {len(z)} belts of its lines are gone, around ({z[0]['x']:.0f},{z[0]['y']:.0f}), so what comes after them gets nothing. More {item} would not help: use repair first")
        L = self.F[a].get("text_lines", {}).get(item) or []; already_now = set(self.supply_input(a, item)) | (set(self._owners(L[-1], item)) if L else set())
        B = self._openings(a, item); B = {tuple(c): set(self._owners(c, item)) for c in B} if len(B) > 1 else {}      # inputs not reached by a factory that already supplies a
        D = [k for k, f in self.F.items() if f["item"] == item and f["goes_out"] and k != a and (k not in already_now or any(k in q for q in B.values()) and not all(k in q for q in B.values())) and self._idle_one(k)]
        D.sort(key=lambda k: k not in already_now)
        if origin:
            if origin not in D: raise CannotDo(f"{item} is already connected to {a}, and " + (f"{origin} already feeds all its inputs" if origin in already_now else f"the output of {origin} already goes to {self.F[origin].get('destination_site') or 'another place'}, with no {item} to spare now: everything it makes is being used") + (f"; {', '.join(D[:4])} has some to spare" if D else ""))
            D = [origin]
        if not D: raise CannotDo(f"{item} is already connected to {a}, and none of your other constructions has {item} to spare. If it gets too little, {self.another_one(item)}, give it power and send this same connect again: it joins the line that {a} already has")
        latest = ""
        for n in D:
            f = self.F[n]; X = {(q[0], q[1]) for k in (f.get("destination_site"), *f.get("graph_branches", ())) if k in self.F for q in self.F[k].get("text_lines", {}).get(item) or ()} | {(math.floor(p[1]), math.floor(p[2])) for p in f.get("components", ()) if p[0] in CROSSING}
            T = [t for t in self.taps(item, f["goes_out"]["c"]) if (t[0], t[1]) in X and n in self._owners(t, item)] if X else []
            if not T: latest = f"the belt of {n} has no straight stretch with room beside it for a splitter"; continue
            try: return self._reinforce(item, a, n, T, [c for c, q in B.items() if n not in q] if n in already_now else None)
            except CannotDo as e:
                if "not enough materials" in str(e): raise
                latest = str(e)
        raise CannotDo(f"{item} is already connected to {a}, and what {', '.join(D)} could spare cannot reach that line ({latest}). Instead, {self.another_one(item)}, give it power and send this same connect again")
    def _mas(self, item, a, L):
        """For multiple materials already reaching a by belt, connect the free outputs L to its line or tap another factory with surplus."""
        if not L: return self._distribute(item, a)
        wrong_ones = []
        for k in L:
            try: t, g = self._reinforce(item, a, k); return t + (f" (skipped {', '.join(q for q, _ in wrong_ones)}, which could not join)" if wrong_ones else ""), g
            except CannotDo as e:
                if any(q in str(e) for q in ("cannot be extended", "no straight stretch")): raise
                wrong_ones.append((k, str(e)))
        if len(wrong_ones) == 1: raise CannotDo(wrong_ones[0][1])
        raise CannotDo(f"{item} is already connected to {a}, and none of {', '.join(k for k, _ in wrong_ones)} could join that line: " + "; ".join(f"{k} ({e.split('join that line: ')[-1]})" for k, e in wrong_ones))
    def _straddle(self, item, a, unoccupied=()):
        """A splitter spanning adjacent parallel belts carrying the same item in the same direction: the underfed line to a and a backed-up line. Requires no extra space."""
        R = {(x, y): d for x, y, d in self.F[a].get("text_lines", {}).get(item) or []}; P = []
        for (x, y), d in R.items():
            dx, dy = STEP_DELTA[d]
            if R.get((x - dx, y - dy)) == d == R.get((x + dx, y + dy)): P += [[x, y, d, lx, ly] for lx, ly in ((dy, -dx), (-dy, dx)) if (x + lx, y + ly) not in R]
        if not P: return None
        r = self.J('''local s=game.surfaces.nauvis local it="%s" local V={[0]={0,-1},[4]={1,0},[8]={0,1},[12]={-1,0}} local o={}
         local function en(x,y) return s.find_entities_filtered{position={x+.5,y+.5},radius=.3,type="transport-belt",force="player"}[1] end
         local function pure_fluid(b) local n=0 for l=1,2 do local q=b.get_transport_line(l) local k=q.get_item_count(it) if k<#q then return end n=math.max(n,k) end return n end
         for _,p in pairs(helpers.json_to_table(%s)) do local v=V[p[3]] local x,y=p[1]+p[4],p[2]+p[5] local b,c=en(p[1],p[2]),en(x,y)
          if b and c and b.name==c.name and b.direction==p[3] and c.direction==p[3] and #b.belt_neighbours.inputs==1 and #c.belt_neighbours.inputs==1 then
           local own_lane,its_own=pure_fluid(b),pure_fluid(c) local good_entries=own_lane and its_own and own_lane<=2 and its_own>=4
           for _,k in pairs{-1,1} do for _,z in pairs{{p[1],p[2]},{x,y}} do local e=en(z[1]+k*v[1],z[2]+k*v[2]) if not e or e.direction~=p[3] or #e.belt_neighbours.inputs~=1 or not pure_fluid(e) then good_entries=false end end end
           if good_entries then o[#o+1]={p[1],p[2],p[3],p[4],p[5],b.name} end end end rcon.print(helpers.table_to_json(o))''' % (item, lua_text(P)))
        z = self.F[a]["area_box"]
        for x, y, d, lx, ly, entity_kind in sorted(l_(r), key=lambda q: -abs(q[0] - (z[0] + z[2]) / 2) - abs(q[1] - (z[1] + z[3]) / 2)):
            another_one = (x + lx, y + ly); D = [k for k in self._owners(another_one, item) if k != a]
            if not D or set(D) <= set(self._owners((x, y), item)): continue      # same line: it would add no supply
            e = {"name": entity_kind.replace("transport-belt", "splitter"), "x": x + .5 + lx / 2, "y": y + .5 + ly / 2, "dir": d, "change_setting": True, "id": item}
            try: g = self.build_entities([e], origin=a)
            except CannotDo as err: raise CannotDo(f"{item} is already connected to {a}, and its line has no room beside it. A splitter over it and the full belt of {item} next to it, at {x},{y}, would share that belt, but {err}")
            va = sorted({k for k, f in self.F.items() if k != a and any((q[0], q[1]) == another_one for q in f.get("text_lines", {}).get(item) or ())})
            for f in self.F.values():
                f["components"] = [p for p in f.get("components") or [] if p[0] != entity_kind or (math.floor(p[1]), math.floor(p[2])) not in ((x, y), another_one)]
                if (l := f.get("text_lines", {}).get(item)): f["text_lines"][item] = [q for q in l if (q[0], q[1]) not in ((x, y), another_one)]
            self.F[a]["components"].append([e["name"], e["x"], e["y"]])
            for k in D:
                if a != self.F[k].get("destination_site") and a not in self.F[k].setdefault("graph_branches", []): self.F[k]["graph_branches"].append(a)
            self.save_game()
            return f"CONNECTED: the {item} line of {a} had no room beside it, so a splitter at {x},{y} now joins it with the full belt of {item} that runs next to it" + (f" towards {' and '.join(va)}" if va else "") + f", fed by {', '.join(D)}: they share it." + (f" The output of {', '.join(unoccupied)} is still free." if unoccupied else "") + self.wait_time(a), g
        return None
    def _openings(self, a, item):
        """The tiles where that material enters a, starting with those with the least on the belt."""
        E_ = [e for e in self.F[a]["goes_in"] if item in e["sides"].values()]
        if len(E_) < 2: return [e["c"] for e in E_]
        r = self.J('local s=game.surfaces.nauvis local o={} for i,P in ipairs(helpers.json_to_table(%s)) do local n=0 for _,p in pairs(P) do local e=s.find_entities_filtered{position={p[1]+.5,p[2]+.5},radius=.3,force="player",type={"transport-belt","underground-belt","splitter"}}[1] if e then n=n+e.get_item_count("%s") end end o[i]=n/#P end rcon.print(helpers.table_to_json(o))' % (lua_text([[list(q) for q in e.get("segment") or [e["c"]]] for e in E_]), item))
        return [e["c"] for _, e in sorted(zip(l_(r), E_), key=lambda q: q[0])]
    def _reinforce(self, item, a, n, taps=None, connection_openings=None):
        """Side-loads the output of another factory into the existing line to a, or into a belt that feeds only that line, as close as possible. Tap points are the source belt tiles where a branch can start if it already serves another destination."""
        L = self.F[a].get("text_lines", {}).get(item) or []; R = {(x, y): d for x, y, d in L}; segments = [*([(None, R)] if R else []), *self._feeders(a, item, n)]
        if not segments: raise CannotDo(f"{item} is already connected to {a}, and the line that brings it cannot be extended")
        only_item = bool(connection_openings); connection_openings = connection_openings or self._openings(a, item); V = [self._beforehand([c]) for c in connection_openings] if only_item or len(connection_openings) > 1 else []
        try: return self._side_entry(item, a, n, segments, taps, V, len(V))
        except DoesNotFit as e:
            if R and (T := self._trunk(a, item, n, R)):      # no room on a short branch: join upstream on its source belt
                try: return self._side_entry(item, a, n, [T], taps, V, len(V))
                except DoesNotFit: pass
            if len(V) > 1:      # if no join reaches every input, reach at least one, starting with the least supplied
                try: return self._side_entry(item, a, n, segments, taps, V, 1)
                except DoesNotFit: pass
            raise CannotDo(f"{item} is already connected to {a}, and {n} cannot join that line: {e}. The belt that it comes from has no room either")
    def _trunk(self, a, item, n, R):
        """(construction, {tile: direction}) of the upstream belt feeding the line to a, limited to tiles carrying only that material. None if there is no such belt."""
        origin = [k for k in self.supply_input(a, item) if k != n]
        if not origin: return None
        d = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local vis,pending_queue,i,o={},{},1,{} local function put_in(e) if e and e.valid and e.force==f and not vis[e.unit_number] then vis[e.unit_number]=true pending_queue[#pending_queue+1]=e end end
         for _,p in pairs(helpers.json_to_table(%s)) do put_in(s.find_entities_filtered{position={p[1]+.5,p[2]+.5},radius=.3,force=f,type={"transport-belt","underground-belt","splitter"}}[1]) end local k=#pending_queue
         while pending_queue[i] and i<k+500 do local e=pending_queue[i] local pure=true for l=1,e.get_max_transport_line_index() do local t=e.get_transport_line(l) if #t>t.get_item_count("%s") then pure=false end end
          if pure then if i>k and e.type=="transport-belt" then o[#o+1]={math.floor(e.position.x),math.floor(e.position.y),e.direction} end for _,q in pairs(e.belt_neighbours.inputs) do put_in(q) end if e.type=="underground-belt" and e.belt_to_ground_type=="output" then put_in(e.underground_belt_neighbour) end end i=i+1 end
         rcon.print(helpers.table_to_json(o))''' % (lua_text([list(c) for c in R]), item))
        if not isinstance(d, list) or not d: return None
        T = {(x, y): z for x, y, z in d}; return max(origin, key=lambda k: sum((math.floor(p[1]), math.floor(p[2])) in T for p in self.F[k]["components"])), T
    def _feeders(self, a, item, fewer_than):
        """[(construction, {tile: direction})] for our belts that carry only that material to a."""
        K = [k for k in self.supply_input(a, item) if k != fewer_than and self.F[k].get("destination_site") == a and not self.F[k].get("graph_branches")]; r = []
        for k in K:
            f = self.F[k]; s = f.get("goes_out"); P = [p for p in f["components"] if p[0].endswith(("transport-belt", "underground-belt"))]
            if not P or not s: continue
            d = self.J('''local s=game.surfaces.nauvis local own_values={} for _,p in pairs{%s} do for _,e in pairs(s.find_entities_filtered{position=p,radius=.3,force="player",type={"transport-belt","underground-belt"}}) do own_values[e.unit_number]=true end end local b=s.find_entities_filtered{position={%d+.5,%d+.5},radius=.3,force="player",type={"transport-belt","underground-belt"}}[1] local o={} if b and own_values[b.unit_number] then local vis,pending_queue,i={[b.unit_number]=true},{b},1 local function put_in(q) if q and own_values[q.unit_number] and not vis[q.unit_number] then vis[q.unit_number]=true pending_queue[#pending_queue+1]=q end end while pending_queue[i] and i<6000 do local e=pending_queue[i] i=i+1 if e.type=="transport-belt" then o[#o+1]={math.floor(e.position.x),math.floor(e.position.y),e.direction} end for _,q in pairs(e.belt_neighbours.outputs) do put_in(q) end if e.type=="underground-belt" and e.belt_to_ground_type=="input" then put_in(e.underground_belt_neighbour) end if %s then for _,q in pairs(e.belt_neighbours.inputs) do put_in(q) end if e.type=="underground-belt" and e.belt_to_ground_type=="output" then put_in(e.underground_belt_neighbour) end end end end rcon.print(helpers.table_to_json(o))''' % (",".join(f"{{{p[1]},{p[2]}}}" for p in P), s["c"][0], s["c"][1], "true" if f["site_kind"] == "mine" else "false"))
            if isinstance(d, list) and d: r.append((k, {(x, y): z for x, y, z in d}))
        o = self.F[fewer_than]["goes_out"]["c"]; return sorted(r, key=lambda q: min(abs(x - o[0]) + abs(y - o[1]) for x, y in q[1]))
    def _side_entry(self, item, a, n, segments, taps, V=(), min_value=0):
        """V: for each input of a, the tiles that feed it. min_value: how many of those inputs must be reached."""
        s = self.F[n]["goes_out"]; o = s["c"]; latest = "its line has no straight stretch with room beside it"; from_site = taps or [o]
        # if the line feeds multiple inputs, join before the split so the new supply can reach all of them
        C = []; few_items = lambda c, dm: [q for q in V if (c[0] + STEP_DELTA[dm][0], c[1] + STEP_DELTA[dm][1]) in q]
        for via, R in segments:
            self.use_output = None if taps else tuple(o)
            try: M = self.map_layout(self._area_box(*R, m=3))
            finally: self.use_output = None
            for (x, y), d in R.items():
                dx, dy = STEP_DELTA[d]
                if R.get((x - dx, y - dy)) != d or R.get((x + dx, y + dy)) != d or (k := sum((x, y) in q for q in V)) < min_value: continue
                for lx, ly in ((dy, -dx), (-dy, dx)):
                    c = (x + lx, y + ly)
                    if c not in M.fixed_value and c not in M.occupied_tiles: C.append(((-k, next((i for i, q in enumerate(V) if (x, y) in q), 0)), min(abs(c[0] - q[0]) + abs(c[1] - q[1]) for q in from_site), via is not None, c, next(k for k, v in STEP_DELTA.items() if v == (-lx, -ly)), via))
        used_items, tried_pairs = {}, set()
        for _, _, _, c, dm, via in sorted(C):
            u = used_items.setdefault(via, [])
            if (c, dm) in tried_pairs or len(u) >= 6 or any(abs(c[0] - p[0]) + abs(c[1] - p[1]) < 8 for p in u): continue
            u.append(c); tried_pairs.add((c, dm))
            try:
                ents, _ = self.carries_item(item, [(c, dm)], None if taps else (tuple(o), s.get("d", E)), s["entity_kind"], remove_one=() if taps else self._stock_chests(n), taps=taps and sorted(taps, key=lambda q: abs(c[0] - q[0]) + abs(c[1] - q[1])))
                stock = n if not taps and self.F[n].get("stock") else None; g = self.build_entities(ents, origin=n, stock_for=stock)
            except CannotDo as e:
                if "not enough materials" in str(e): raise CannotDo(f"{n} can join {f'the belt of {via}, which goes to {a},' if via else f'the line of {a}'} with {len(ents)} pieces, but there are {e}")      # the route exists but materials are short, and a farther route would cost more
                latest = str(e); continue
            q_ = len(few_items(c, dm)); missing_now = f" It reaches only {q_} of the {len(V)} inputs where {a} takes {item}, because there was no room to join before they split. If {a} still lacks it once {n} has filled its belt, send this same connect again: it takes what {n} has to spare to the other input." if 0 < q_ < len(V) else ""
            if taps and self.F[n].get("destination_site") == a:
                self.save_game(); return f"CONNECTED: {n} already fed {a}, but not all of its {item} inputs. A branch of its belt, with {len(ents)} pieces, now reaches the input that got nothing from it." + missing_now, g
            if taps:
                if a not in self.F[n].setdefault("graph_branches", []): self.F[n]["graph_branches"].append(a)
                if via: self.F[n]["via"] = via
                self.save_game(); return f"CONNECTED: {n} had {item} to spare, and a branch of its belt now joins {f'the belt of {via}, which goes to {a}' if via else f'the line that {a} already had'}, with {len(ents)} pieces: {a} gets both supplies, and {n} still feeds the others." + missing_now, g
            self.F[n]["destination_site"] = a; self.F[n].update({"via": via} if via else {}); self.save_game()
            notice_text, g = self._restock_inventory(item, stock, g)
            return f"CONNECTED: {item} from {n} now joins {f'the belt of {via}, which goes to {a}' if via else f'the line that {a} already had'}, with {len(ents)} pieces: {a} gets both supplies." + missing_now + notice_text + self.wait_time(n), g
        raise DoesNotFit(latest)
    def where_at(self, n, target_area=None):
        """The center of a construction, calculated consistently."""
        c = self.F[n]["area_box"]; d = box_distance(target_area.map_point, c) if target_area else 0
        return f"around ({(c[0] + c[2]) // 2},{(c[1] + c[3]) // 2})" + (f" ({d:.4g} tiles from the requested point)" if target_area else "")
    def spend(self, item, a):
        """Consumption per minute at full final-product output, accounting for production bottlenecks, inserters, and the limit measured in the simulator."""
        if (f := self.F[a]).get("silo"): return f["per_minute"] * self.C.d["craft_recipes"]["rocket-part"]["e"].get(item, 0)
        x0, y0, x1, y1 = self.F[a]["area_box"]
        d = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local ci,co={},{} for _,e in pairs(s.find_entities_filtered{force=f,type="inserter",area={{%d,%d},{%d,%d}}}) do local r=e.prototype.get_inserter_rotation_speed(e.quality)*3600*e.inserter_target_pickup_count local d,p=e.drop_target,e.pickup_target if d and d.unit_number then ci[d.unit_number]=(ci[d.unit_number] or 0)+r end if p and p.unit_number then co[p.unit_number]=(co[p.unit_number] or 0)+r end end local o={} for _,m in pairs(s.find_entities_filtered{force=f,type={"assembling-machine","furnace"},area={{%d,%d},{%d,%d}}}) do local q=m.get_recipe() or (m.type=="furnace" and m.previous_recipe and prototypes.recipe[type(m.previous_recipe.name)=="string" and m.previous_recipe.name or m.previous_recipe.name.name]) if q then local z=o[q.name] or {n=0,e={},p={}} local c,ni,no=60*m.crafting_speed/q.energy,0,0 for _,i in pairs(q.ingredients) do z.e[i.name]=i.amount if i.type=="item" then ni=ni+i.amount end end for _,i in pairs(q.products) do local k=(i.amount or ((i.amount_min or 0)+(i.amount_max or 0))/2)*(i.probability or 1) z.p[i.name]=k if i.type=="item" then no=no+k end end local x,y=ci[m.unit_number],co[m.unit_number] if x and ni>0 then c=math.min(c,x/ni) end if y and no>0 then c=math.min(c,y/no) end z.n=z.n+c o[q.name]=z end end rcon.print(helpers.table_to_json{o=o,b=f.inserter_stack_size_bonus})''' % (x0 - 2, y0 - 2, x1 + 3, y1 + 3, x0, y0, x1 + 1, y1 + 1))
        t = d.get("o") if isinstance(d, dict) else {}; R = [(z["n"], dict(z["e"] or {}), dict(z["p"] or {})) for z in t.values()] if isinstance(t, dict) else []; all_contents = sum(n * e.get(item, 0) for n, e, _ in R)
        final = self.F[a]["item"]; F = [j for j, q in enumerate(R) if q[2].get(final)]
        if not F: return all_contents
        def recipe_chain(j, item_amount, pile, uso):
            uso[j] = uso.get(j, 0) + item_amount; r = item_amount * R[j][1].get(item, 0)
            for i, c in R[j][1].items():
                if i != item and i not in pile and (k := next((k for k, q in enumerate(R) if q[2].get(i)), None)) is not None: r += recipe_chain(k, item_amount * c / R[k][2][i], pile + (i,), uso)
            return r
        res = []
        for j in F:
            uso = {}; u = recipe_chain(j, 1 / R[j][2][final], (final,), uso); res.append((min(R[k][0] / v for k, v in uso.items()), u))
        sal = sum(c for c, _ in res); upper_cap = self.F[a].get("upper_cap")
        k = min(1, upper_cap / sal) if upper_cap and sal and not d.get("b") else 1
        return min(all_contents, sum(c * u for c, u in res) * k)
    def _flow(self, p, item, a, request_action=0):
        r, storage_chest = self.flow_rate(p, item)
        if r: return f" What feeds that belt can make up to {r:.0f}/min, shared with whatever already uses it." + (f" {a} at full speed uses up to {request_action:.0f}/min, so this belt is not enough for that, and no better one was found: to give it more, {self.another_one(item)} and connect it to {a} too." if r < request_action else "")
        return f" WARNING: nothing that makes {item} feeds that belt" + (f", only chests that hold {storage_chest} now" if storage_chest else ", it only has leftovers") + f"; {a} will stop when they run out. Making {item} in a factory of yours would last."

    def _own_pipes(self, item, except_for=None):
        """({pipe tile: construction}, {underground pipe tiles}) for our constructions that produce that fluid."""
        mine_set, undergrounds = {}, set()
        for k, f in self.F.items():
            if k == except_for: continue
            if (s := (f.get("output_ports") or {}).get(item)) and s.get("entity_kind") == "pipe":
                mine_set[tuple(s["c"])] = k
            elif f.get("item") == item and f.get("goes_out") and f["goes_out"]["entity_kind"] == "pipe":
                if f["site_kind"] == "train":      # only the unloading platform supplies fluid; loading pipes belong to another network
                    mine_set[tuple(f["goes_out"]["c"])] = k; continue
                for p in f.get("components", ()):
                    if p[0] == "pipe": mine_set[math.floor(p[1]), math.floor(p[2])] = k
                    elif p[0] == "pipe-to-ground": undergrounds.add((math.floor(p[1]), math.floor(p[2])))
                mine_set.setdefault(tuple(f["goes_out"]["c"]), k)
        return mine_set, undergrounds
    @staticmethod
    def _normalize_box(b): return (math.floor(b[0]), math.floor(b[1]), max(math.floor(b[0]) + 1, math.ceil(b[2])), max(math.floor(b[1]) + 1, math.ceil(b[3])))
    @staticmethod
    def _join_boxes(a, b): return b if a is None else a if b is None else (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))
    @staticmethod
    def _extend_box(b): return 0 if b is None else max(b[2] - b[0], b[3] - b[1])
    def _network_box(self, c):
        b = self.J('local e=game.surfaces.nauvis.find_entities_filtered{position={%d+.5,%d+.5},radius=.4,force="player",type={"pipe","pipe-to-ground","storage-tank"}}[1] local ok,b=pcall(function() return e and e.get_fluid_segment_extent_bounding_box(1) end) rcon.print(helpers.table_to_json(ok and b and {b.left_top.x,b.left_top.y,b.right_bottom.x,b.right_bottom.y} or {}))' % (c[0], c[1]))
        return self._normalize_box(b) if isinstance(b, list) and len(b) == 4 else (c[0], c[1], c[0] + 1, c[1] + 1)
    def _has_pump(self, n=1):
        if not hasattr(self, "C"): return False
        if self.C.d["craft_recipes"].get("pump", {}).get("ok"): return True
        mat = self.mod("craft_materials"); return (mat if isinstance(mat, dict) else {}).get("pump", 0) >= n
    def _split_pipe(self, M, route_trace, item, full0, pipe_entities0, bbox_ori, bbox_dest, upper_cap):
        """If the pipeline exceeds the game limit, splits it into straight sections with as few pumps as possible, pointing toward the destination."""
        def extend_tile_box(B, ts):
            for x, y in ts: B = (x, y, x + 1, y + 1) if B is None else (min(B[0], x), min(B[1], y), max(B[2], x + 1), max(B[3], y + 1))
            return B
        if not route_trace: return [], 0
        combined_bounds = self._join_boxes(bbox_ori, bbox_dest)
        for s, (u, v, b) in enumerate(route_trace):
            if s > 0: combined_bounds = extend_tile_box(combined_bounds, (u,))
            if b: combined_bounds = extend_tile_box(combined_bounds, b[:2])
        if self._extend_box(combined_bounds) <= upper_cap: return list(M.ents), 0
        Pump_recipe = self.C.d["craft_recipes"].get("pump", {}); mat = self.mod("craft_materials"); mat = mat if isinstance(mat, dict) else {}
        if not Pump_recipe.get("ok") and mat.get("pump", 0) < 1: raise CannotDo(f"this {item} pipe is longer than {upper_cap} tiles and needs pumps, but pump is not researched yet" + self._blocked("pump"))
        m = len(route_trace); mine_owned = {route_trace[s][0] for s in range(1, m)} | {q for _, _, b in route_trace if b for q in b[:2]}
        foreign_entity = lambda t: any(pipe_entities0.get((t[0] + ax, t[1] + ay), item) != item for ax, ay in STEP_DELTA.values())
        available_space = lambda t, except_for=(): M.is_inside(t) and t not in full0 and (t not in mine_owned or t in except_for)
        direction_from = lambda a, b: next((d for d, (dx, dy) in STEP_DELTA.items() if (a[0] + dx, a[1] + dy) == b), None)
        crossing_direction = lambda s: route_trace[s][2][2] if route_trace[s][2] else direction_from(route_trace[s][0], route_trace[s][1])
        pipe_entity = lambda c: {"name": "pipe", "x": c[0] + .5, "y": c[1] + .5, "dir": N, "id": item}
        ptg_e = lambda c, d: {"name": "pipe-to-ground", "x": c[0] + .5, "y": c[1] + .5, "dir": d, "id": item}
        pump_entity = lambda t1, t2, d: {"name": "pump", "x": (t1[0] + t2[0] + 1) / 2, "y": (t1[1] + t2[1] + 1) / 2, "dir": d, "id": item}
        pipe_options, crossing_options = {}, {}
        for s, (u, v, b) in enumerate(route_trace):
            if b is None:
                if 1 <= s and s + 1 < m and (d := direction_from(u, v)) is not None and crossing_direction(s - 1) == d and crossing_direction(s + 1) == d:
                    dx, dy = STEP_DELTA[d]; t_in, t_out = (u[0] - dx, u[1] - dy), (v[0] + dx, v[1] + dy)
                    if M.is_inside(u) and M.is_inside(v) and u not in full0 and v not in full0 and pipe_entities0.get(t_in, item) == item and pipe_entities0.get(t_out, item) == item and not any((q[0] + ax, q[1] + ay) in mine_owned for q in (u, v) for ax, ay in ((-dy, dx), (dy, -dx))):
                        pipe_options[s] = {"path_step": s, "graph_nodes": (s, s + 1), "fluid_pump": pump_entity(u, v, d), "before_state": [], "afterwards": [], "ta": (), "td": ()}
                continue
            a, b_, d = b; dx, dy = STEP_DELTA[d]; j = abs(b_[0] - a[0]) + abs(b_[1] - a[1]); T = [(a[0] + dx * i, a[1] + dy * i) for i in range(j + 1)]; ops = []
            for k in range(j):
                t1, t2 = T[k], T[k + 1]
                if not (available_space(t1, {a}) and available_space(t2, {b_})): continue
                t_in, t_out = u if k == 0 else T[k - 1], v if k == j - 1 else T[k + 2]
                if pipe_entities0.get(t_in, item) != item or pipe_entities0.get(t_out, item) != item: continue
                if k == 0: before_state, ta = [], ()
                elif k == 1:
                    if foreign_entity(a) or any((a[0] + ax, a[1] + ay) in (mine_owned - {u, a}) for ax, ay in STEP_DELTA.values()): continue
                    before_state, ta = [pipe_entity(a)], (a,)
                else:
                    if not available_space(T[k - 1]): continue
                    before_state, ta = [ptg_e(a, (d + 8) % 16), ptg_e(T[k - 1], d)], (a, T[k - 1])
                if k == j - 1: afterwards, td = [], ()
                elif k == j - 2:
                    if foreign_entity(b_) or any((b_[0] + ax, b_[1] + ay) in (mine_owned - {v, b_}) for ax, ay in STEP_DELTA.values()): continue
                    afterwards, td = [pipe_entity(b_)], (b_,)
                else:
                    if not available_space(T[k + 2]): continue
                    afterwards, td = [ptg_e(T[k + 2], (d + 8) % 16), ptg_e(b_, d)], (T[k + 2], b_)
                ops.append({"path_step": s, "graph_nodes": (), "fluid_pump": pump_entity(t1, t2, d), "before_state": before_state, "afterwards": afterwards, "ta": ta, "td": td})
            if ops: crossing_options[s] = ops
        max_segment = max(20, upper_cap - 20); cutoffs = []; prev = None      # leave headroom if possible; use the full game limit if space is tight, as with a nearly maxed-out older network
        while True:
            if prev is None: B, s0, n0 = bbox_ori, 0, 1
            elif prev["graph_nodes"]: B, s0, n0 = None, prev["path_step"] + 1, prev["path_step"] + 2
            else: B, s0, n0 = extend_tile_box(None, prev["td"]), prev["path_step"] + 1, prev["path_step"] + 1
            best_option = None
            for s in range(s0, m):
                if s >= n0 and (c := pipe_options.get(s)) and self._extend_box(B) <= max_segment: best_option = c
                if s >= n0: B = extend_tile_box(B, (route_trace[s][0],))
                for c in crossing_options.get(s, ()):
                    if self._extend_box(extend_tile_box(B, c["ta"])) <= max_segment: best_option = c
                if route_trace[s][2]: B = extend_tile_box(B, route_trace[s][2][:2])
            if self._extend_box(self._join_boxes(B, bbox_dest)) <= max_segment: break
            if best_option is None and max_segment < upper_cap: max_segment, cutoffs, prev = upper_cap, [], None; continue
            if best_option is None: raise CannotDo(f"this {item} pipe is longer than {upper_cap} tiles, and there is no free straight spot along its route for a pump")
            cutoffs.append(best_option); prev = best_option
        if not Pump_recipe.get("ok") and mat.get("pump", 0) < len(cutoffs): raise CannotDo(f"this {item} pipe needs {len(cutoffs)} pumps (only {mat.get('pump', 0)} in stock), and pump is not researched yet" + self._blocked("pump"))
        removed_nodes = {i for c in cutoffs for i in c["graph_nodes"]}; cuts_by_step = {c["path_step"]: c for c in cutoffs if not c["graph_nodes"]}
        ents = [pipe_entity(route_trace[i][0]) for i in range(1, m) if i not in removed_nodes]
        for s, (_, _, b) in enumerate(route_trace):
            if s in cuts_by_step: c = cuts_by_step[s]; ents += c["before_state"] + [c["fluid_pump"]] + c["afterwards"]
            elif b: ents += [ptg_e(b[0], (b[2] + 8) % 16), ptg_e(b[1], b[2])]
        ents += [c["fluid_pump"] for c in cutoffs if c["graph_nodes"]]
        return ents, len(cutoffs)
    def _power_pumps(self, n, nb, g):
        """If pumps were added to a pipeline, connects them to power if the construction already has it, or reports the issue."""
        if not nb: return ""
        pl = nb != 1; self.instant()
        if is_flamethrower(self.F[n]):
            if not self.no_pole(n) and not self.without_power(n, {"pump"}): return ""
            try: g.update(self.lit_lamp(n, fluid_pumps=True)[1]); return ""
            except CannotDo as e: return f" WARNING: the fuel line's pumps still need a working supply ({e})."
        if "power" not in self.F[n]["connected_items"]: return f" Its pump{'s' * pl} will get electricity when you use power on {n}."
        if not self.no_pole(n) and not self.without_power(n, {"pump"}): return f" The pump{'s' * pl} {'have' if pl else 'has'} power."
        try: g.update(self.lit_lamp(n)[1]); return f" The pump{'s' * pl} {'have' if pl else 'has'} power."
        except CannotDo as e: return f" WARNING: the pump{'s' * pl} {'have' if pl else 'has'} no electricity yet ({e}): use power on {n}."
    def long_pipes(self):
        """{construction: reason it gets no fluid} when its input network exceeds the game limit and cuts off all flow."""
        input_ports = [[n, *x["c"], x["fluid_type"]] for n, f in self.F.items() for x in f.get("fluid_items") or () if not is_flamethrower(f) or x["fluid_type"] in f["connected_items"]]
        r = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local o={} for _,q in pairs(helpers.json_to_table(%s)) do local e=s.find_entities_filtered{force=f,type="pipe",position={q[2]+.5,q[3]+.5},radius=.4}[1] if e and e.status==defines.entity_status.pipeline_overextended then local b=e.get_fluid_segment_extent_bounding_box(1) o[#o+1]={q[1],q[4],b and math.ceil(math.max(b.right_bottom.x-b.left_top.x,b.right_bottom.y-b.left_top.y)) or 0} end end rcon.print(helpers.table_to_json{l=o,upper_cap=prototypes.utility_constants.default_pipeline_extent})''' % lua_text(input_ports)) if input_ports else {}
        z = {}
        for n, flu, segment_length in (r.get("l") if isinstance(r.get("l"), list) else ()):
            L = sorted((k for k in self.supply_input(n, flu) if self.F[k]["site_kind"] == "mine"), key=lambda k: int(k[1:]) if k[1:].isdigit() else 0)
            z[n] = f"the {flu} pipe network that reaches it is {segment_length} tiles long, over the game's limit of {r['upper_cap']}, so nothing flows in it: use repair, which puts a pump in it" + (f". If repair cannot, dismantle {L[-1]} (its pipeline goes with it), place it again and connect it to {n}" if L else "")
        return z
    def shorten_pipes(self):
        """Adds a pump to each pipe network over the game limit at a point that splits it into two valid sections, with wells on one side and consumers on the other. Returns (messages, issues, cost)."""
        good_entries, wrong_ones, items_consumed = [], [], Counter()
        for _ in range(4):
            if not (z := self.long_pipes()): break
            n = next(iter(z)); x = next(q for q in self.F[n]["fluid_items"] if f"the {q['fluid_type']} pipe" in z[n]); flu = x["fluid_type"]; upper_cap = int(self.L("rcon.print(prototypes.utility_constants.default_pipeline_extent)") or 320)
            d = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local e0=s.find_entities_filtered{force=f,type="pipe",position={%d+.5,%d+.5},radius=.4}[1] local red={["pipe"]=1,["pipe-to-ground"]=1,["storage-tank"]=1} local vis,pending_queue,o={[e0.unit_number]=true},{e0},{} local i=1 while pending_queue[i] do local e=pending_queue[i] i=i+1 local ve,da,request_action={},0,0 for _,c in pairs(e.get_fluid_box_pipe_connections(1) or {}) do local t=c.target if t then if red[t.type] then ve[#ve+1]=t.unit_number if not vis[t.unit_number] then vis[t.unit_number]=true pending_queue[#pending_queue+1]=t end else local k=(t.get_fluid_box_pipe_connections(c.target_fluidbox_index) or {})[c.target_pipe_connection_index] if k and k.flow_direction=="output" then da=1 else request_action=1 end end end end local b=e.bounding_box o[#o+1]={e.unit_number,e.type,math.floor(e.position.x),math.floor(e.position.y),ve,da,request_action,math.floor(b.left_top.x+.05),math.floor(b.left_top.y+.05),math.ceil(b.right_bottom.x-.05),math.ceil(b.right_bottom.y-.05)} end rcon.print(helpers.table_to_json(o))''' % tuple(x["c"]))
            oil_wells = {tuple(f["goes_out"]["c"]) for f in self.F.values() if f["site_kind"] in ("mine", "train") and f.get("item") == flu and f.get("goes_out")}; connection_openings = {tuple(q["c"]) for f in self.F.values() for q in f.get("fluid_items") or () if q["fluid_type"] == flu}
            for q in d: q[5] = q[5] or (q[2], q[3]) in oil_wells; q[6] = q[6] or (q[2], q[3]) in connection_openings
            N = {q[0]: q for q in d}; ve = {k: list(q[4]) if isinstance(q[4], list) else [] for k, q in N.items()}; c_ = lambda k: (N[k][2], N[k][3])
            def facing_side(a, b):      # what remains on the a side when cutting between a and b; None if they stay connected
                V, C = {a}, [a]
                while C:
                    for w in ve[k := C.pop()]:
                        if (k, w) == (a, b): continue
                        if w == b: return None
                        if w not in V: V.add(w); C.append(w)
                return V
            measure_now = lambda V: max(max(N[k][9] for k in V) - min(N[k][7] for k in V), max(N[k][10] for k in V) - min(N[k][8] for k in V)); op = []
            for a in N:
                for b in ve[a]:
                    if N[a][1] not in ("pipe", "pipe-to-ground") or N[a][1] != N[b][1]: continue
                    (ax, ay), (bx, by) = c_(a), c_(b)
                    if ax != bx and ay != by: continue
                    j = abs(ax - bx) + abs(ay - by); dx, dy = (bx > ax) - (bx < ax), (by > ay) - (by < ay); D = next(k for k, p in STEP_DELTA.items() if p == (dx, dy))
                    if N[a][1] == "pipe": serve = j == 1 and sorted(c_(k) for k in ve[a]) == sorted([(ax - dx, ay - dy), (bx, by)]) and sorted(c_(k) for k in ve[b]) == sorted([(ax, ay), (bx + dx, by + dy)])
                    else: serve = j >= 5
                    if not serve or not (A := facing_side(a, b)): continue
                    B = set(N) - A
                    if any(N[k][5] for k in A) and any(N[k][6] for k in B) and max(measure_now(A), measure_now(B)) <= upper_cap: op.append((any(N[k][6] for k in A), max(measure_now(A), measure_now(B)), a, b, D, j))
            placed_one = False; latest = "no straight stretch of it leaves the wells on one side and what uses them on the other"
            for _, _, a, b, D, j in sorted(op)[:12]:
                (ax, ay), (dx, dy) = c_(a), STEP_DELTA[D]; en = lambda i: (ax + dx * i + .5, ay + dy * i + .5); fluid_pump = lambda i: {"name": "pump", "x": (en(i)[0] + en(i + 1)[0]) / 2, "y": (en(i)[1] + en(i + 1)[1]) / 2, "dir": D}
                due = lambda k: next((m for m, f in self.F.items() if any(p[0] == N[k][1] and (math.floor(p[1]), math.floor(p[2])) == c_(k) for p in f.get("components", ()))), None); k_ = due(a) or due(b) or n
                if N[a][1] == "pipe": old_ones = [["pipe", *en(0)], ["pipe", *en(1)]]; build_plans = [[fluid_pump(0)]]
                else: old_ones = []; build_plans = [[{"name": "pipe-to-ground", "x": en(i)[0], "y": en(i)[1], "dir": D}, fluid_pump(i + 1), {"name": "pipe-to-ground", "x": en(i + 3)[0], "y": en(i + 3)[1], "dir": (D + 8) % 16}] for i in range(1, j - 3)]
                for E_ in build_plans:
                    try:
                        if old_ones: self.pay_cost(Counter({"pump": 1})); self.mod("tear_down", components=old_ones)
                        g = Counter(self.build_entities(E_, origin=k_))
                    except CannotDo as err:
                        if old_ones: self.mod("components", ents=[{"name": "pipe", "x": p[1], "y": p[2], "dir": 0} for p in old_ones])
                        latest = str(err)
                        if "not enough" in latest or "researched" in latest: break
                        continue
                    if old_ones:
                        for f in self.F.values(): f["components"] = [p for p in f.get("components", ()) if list(p[:3]) not in old_ones]
                    self.save_game(); self.instant(); lit_lamp = self._power_pumps(k_, 1, g); items_consumed.update(g); placed_one = True
                    good_entries.append(f"the {flu} pipe network of {n}, longer than {upper_cap} tiles (1 pump at {E_[len(E_) // 2]['x']:.0f},{E_[len(E_) // 2]['y']:.0f}, so it flows again)." + lit_lamp); break
                else: continue
                break
            if not placed_one: wrong_ones.append(f"the {flu} pipe network of {n} is longer than {upper_cap} tiles and needs a pump: {latest}"); break
        return good_entries, wrong_ones, items_consumed
    def _network_upstream(self, item, a, dest):
        """Pipes in the network already reaching dest, including those upstream of its pumps. Anything entering those pipes reaches a. Returns the pipes that can accept a new connection and the full set."""
        r = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local raise_value={} for _,b in pairs(s.find_entities_filtered{force=f,type="pump"}) do local origin,al for _,c in pairs(b.get_fluid_box_pipe_connections(1) or {}) do if c.target and c.target_fluidbox_index then local ok,g=pcall(function() return c.target.get_fluid_segment_id(c.target_fluidbox_index) end) if ok and g then if c.flow_direction=="input" then origin=g elseif c.flow_direction=="output" then al=g end end end end if origin and al then raise_value[al]=raise_value[al] or {} table.insert(raise_value[al],origin) end end
         local vis,pending_queue={},{} for _,q in pairs(helpers.json_to_table(%s)) do for _,e in pairs(s.find_entities_filtered{force=f,type="pipe",position={q[1]+.5,q[2]+.5},radius=.4}) do local g=e.get_fluid_segment_id(1) if g and not vis[g] then vis[g]=true pending_queue[#pending_queue+1]=g end end end local i=1 while pending_queue[i] do for _,g in pairs(raise_value[pending_queue[i]] or {}) do if not vis[g] then vis[g]=true pending_queue[#pending_queue+1]=g end end i=i+1 end
         local o={} for _,e in pairs(s.find_entities_filtered{force=f,type="pipe"}) do local g=e.get_fluid_segment_id(1) local x=e.get_fluid(1) if g and vis[g] and (not x or x.name=="%s") then o[#o+1]={math.floor(e.position.x),math.floor(e.position.y)} end end rcon.print(helpers.table_to_json(o))''' % (lua_text([list(c) for c in dest]), item))
        area_boxes = [f["area_box"] for k, f in self.F.items() if f.get("output_ports") or k == a]
        whole_one = {(x, y) for x, y in (r if isinstance(r, list) else ())}
        return {(x, y) for x, y in whole_one if (x, y) in dest or not any(b[0] <= x <= b[2] and b[1] <= y <= b[3] for b in area_boxes)}, whole_one
    def _reinforce_fluid(self, item, a, flu, L):
        """Connects the pipeline from another of our constructions producing the same fluid, whether wells or a factory, to the network already feeding a."""
        dest = {tuple(x["c"]) for x in flu}; upper_cap = int(self.L("rcon.print(prototypes.utility_constants.default_pipeline_extent)") or 320); latest = "no free path for a pipe"
        above_side, whole_one = self._network_upstream(item, a, dest)
        for k, nearby_location in [(k, v) for k in L for v in ((True, False) if above_side else (False,))]:      # try the closest pipe in the network first, then route to the input if needed
            f = self.F[k]; s_it = (f.get("output_ports") or {}).get(item) or (f["goes_out"] if f["site_kind"] == "train" else None)
            ori = {tuple(s_it["c"])} if s_it else {(math.floor(p[1]), math.floor(p[2])) for p in f["components"] if p[0] == "pipe"} or {tuple(f["goes_out"]["c"])}
            undergrounds = set() if s_it else {(math.floor(p[1]), math.floor(p[2])) for p in f["components"] if p[0] == "pipe-to-ground"}
            goal_point = above_side - ori if nearby_location else dest
            if not goal_point: continue
            if nearby_location: q0 = min(goal_point, key=lambda q: min(abs(q[0] - o[0]) + abs(q[1] - o[1]) for o in ori)); M = self.map_layout(self._area_box(*ori, q0, m=35)); goal_point = {q for q in goal_point if M.is_inside(q)}
            else: M = self.map_layout(self._area_box(*ori, *dest, m=35))
            M.occupied_tiles |= M.port_numbers - set(M.pipe_entities)
            for q in ori | goal_point: M.pipe_entities[q] = item
            for q in undergrounds:
                if M.pipe_entities.get(q) == "?": M.pipe_entities[q] = item
            full0, pipe_entities0 = set(M.occupied_tiles), dict(M.pipe_entities)
            try: M.fluid_pipe(item, ori, goal_point, item)
            except CannotJoin: continue
            src = M.route_trace[0][0] if M.route_trace else next(iter(ori)); dst = M.route_trace[-1][1] if M.route_trace else next(iter(goal_point))
            try: ents, nb = self._split_pipe(M, M.route_trace, item, full0, pipe_entities0, self._network_box(src), self._network_box(dst), upper_cap)
            except CannotDo as e:
                if "not researched" in str(e): raise
                latest = str(e); continue
            bom = [(e["x"], e["y"]) for e in ents if e["name"] == "pump"]; en_b = [min(range(len(M.route_trace)), key=lambda s: abs(M.route_trace[s][0][0] + .5 - x) + abs(M.route_trace[s][0][1] + .5 - y)) for x, y in bom]
            # keep the line before the last pump from touching the old network, and the line after the first pump from touching the wells, to avoid bypassing the pumps
            if nb and any((u[0] + ax, u[1] + ay) in (whole_one if s <= max(en_b) else set()) - ori or s > min(en_b) and (u[0] + ax, u[1] + ay) in ori for s, (u, _, _) in enumerate(M.route_trace) if s for ax, ay in STEP_DELTA.values()): latest = "the only free way touches the old pipe half way, which would leave its pumps useless"; continue
            g = Counter(self.build_entities(ents, origin=k)); f["destination_site"] = a; self.save_game()
            lit_lamp = self._power_pumps(k, nb, g); pb = f" ({nb} pump{'s' * (nb != 1)})" if nb else ""
            return f"CONNECTED: {item} from {k} now joins the pipe network of {a}, with {len(ents)} pieces{pb}.{lit_lamp}" + self.wait_time(k), dict(g)
        raise CannotDo(f"{item} is already connected to {a}, and {L[0]} could not join that pipe network: {latest}")
    def _fluid(self, item, a, flu, origin=None):
        # Factorio cuts off flow to the whole network beyond upper_cap tiles: split long networks with pumps
        mine_set, mismatched_undergrounds = self._own_pipes(item, a); f = self.F[a]; fire_damage = is_flamethrower(f)
        own_entities = {(math.floor(p[1]), math.floor(p[2])) for p in f["components"] if p[0] in ("pipe", "pipe-to-ground")} if fire_damage else set()
        d = self.J('''local mine_set={} for _,p in pairs(helpers.json_to_table(%s)) do mine_set[p[1]..","..p[2]]=true end local o,r={},{} for _,e in pairs(game.surfaces.nauvis.find_entities_filtered{force="player",type="pipe"}) do local fx,fy=math.floor(e.position.x),math.floor(e.position.y) local x=e.get_fluid(1) if (x and x.name=="%s" and x.amount>20) or (mine_set[fx..","..fy] and (not x or x.name=="%s")) then local k=tostring(e.get_fluid_segment_id(1) or ("p"..e.unit_number)) if not r[k] then local ok,b=pcall(function() return e.get_fluid_segment_extent_bounding_box(1) end) r[k]=ok and b and {b.left_top.x,b.left_top.y,b.right_bottom.x,b.right_bottom.y} or {e.position.x,e.position.y,e.position.x,e.position.y} end o[#o+1]={fx,fy,k} end end rcon.print(helpers.table_to_json{t=o,rail_network=r,upper_cap=prototypes.utility_constants.default_pipeline_extent})''' % (lua_text([list(c) for c in mine_set]), item, item))
        output_boxes = [f["area_box"] for k, f in self.F.items() if k != a and f.get("output_ports")]
        x0, y0, x1, y1 = self.F[a]["area_box"]; upper_cap = d.get("upper_cap") or 320; red = {(c[0], c[1]): c[2] for c in d["t"] or [] if (c[0], c[1]) in mine_set or not (x0 <= c[0] <= x1 and y0 <= c[1] <= y1) and not any(b[0] <= c[0] <= b[2] and b[1] <= c[1] <= b[3] for b in output_boxes)}; T = list(red); g = Counter(); ps = []; source_points = []; total_pumps = 0
        if origin:
            rail_network = {red[q] for q, k in mine_set.items() if k == origin and q in red}; T = [q for q in T if red[q] in rail_network]
            if not T: raise CannotDo(f"no pipe from {origin} carries {item} to connect to")
        if not T:
            if item != "water": raise CannotDo(f"no pipe carries {item} yet; place pumpjacks on {item} wells with mine first" if item in self.C.d["raw_materials"] else f"no pipe of the base carries {item}")
            for x in flu: ents = self._water(tuple(x["c"])); g.update(self.build_entities(ents, origin=a)); ps.append(len(ents))
        for x in flu if T else ():
            if x.get("placed_entity") and not fire_damage: continue      # left over from an unfinished attempt
            c = tuple(x["c"]); bbox_dest = self._network_box(c)
            nearby_location = [q for q in T if self._extend_box(self._join_boxes(self._normalize_box(d["rail_network"][red[q]]), bbox_dest)) <= upper_cap]
            if not nearby_location and not self._has_pump(): raise CannotDo(f"the pipe network of {item} would become longer than {upper_cap} tiles and needs pumps, but pump is not researched yet" + (self._blocked("pump") if hasattr(self, "r") else ""))
            for goals in ([nearby_location, T] if nearby_location and len(nearby_location) < len(T) else [T]):
                goals.sort(key=lambda q: abs(q[0] - c[0]) + abs(q[1] - c[1])); latest = goals[0]
                M = self.map_layout(self._area_box(c, latest, m=35)); M.occupied_tiles |= M.port_numbers - set(M.pipe_entities)
                if fire_damage and c not in M.pipe_entities: raise CannotDo(f"the fuel inlet of {a} is missing; repair puts it back")
                if fire_damage and M.pipe_entities[c] not in ("?", item): raise CannotDo(f"the fuel inlet of {a} holds {M.pipe_entities[c]}; connecting {item} would mix fluids")
                M.pipe_entities[c] = item
                for q in goals: M.pipe_entities[q] = item
                for q in mismatched_undergrounds | own_entities:
                    if M.pipe_entities.get(q) == "?": M.pipe_entities[q] = item
                full0, pipe_entities0 = set(M.occupied_tiles), dict(M.pipe_entities)
                try: M.fluid_pipe(item, {c}, {q for q in goals if M.is_inside(q)}, item); break
                except CannotJoin: continue
            else: raise CannotDo(f"no free path for a pipe of {item}")
            route_trace = [(z, u, (b[1], b[0], (b[2] + 8) % 16) if b else None) for u, z, b in reversed(M.route_trace)]
            src = route_trace[0][0] if route_trace else latest; P = [(math.floor(e["x"]), math.floor(e["y"])) for e in M.ents]
            touches_area = {q for q in goals if any(abs(q[0] - a_) + abs(q[1] - b_) <= 1 for a_, b_ in P)} | {src}
            bbox_ori = None
            for q in touches_area: bbox_ori = self._join_boxes(bbox_ori, self._normalize_box(d["rail_network"][red[q]]))
            ents, nb = self._split_pipe(M, route_trace, item, full0, pipe_entities0, bbox_ori, bbox_dest, upper_cap)
            g.update(self.build_entities(ents, origin=a)); ps.append(len(ents)); total_pumps += nb; x["placed_entity"] = True
            if nb and len(flu) > 1: rk = f"new{len(ps)}"; red[c] = rk; d["rail_network"][rk] = list(self._network_box(c)); T.append(c)
            elapsed_seconds = {red[q] for q in ({src} if nb else touches_area)}
            for k in sorted({mine_set[q] for q in mine_set if q in red and red[q] in elapsed_seconds}):
                if k not in source_points: source_points.append(k)
                if not self.F[k].get("destination_site"): self.F[k]["destination_site"] = a
                elif self.F[k]["destination_site"] != a and a not in self.F[k].setdefault("graph_branches", []): self.F[k]["graph_branches"].append(a)
        self.F[a]["connected_items"].append(item); self.save_game()
        lit_lamp = self._power_pumps(a, total_pumps, g); pb = f" ({total_pumps} pump{'s' * (total_pumps != 1)})" if total_pumps else ""
        return f"CONNECTED: {item} pipe laid from {', '.join(source_points) if source_points else 'the base network'} to {a}, {sum(ps)} pieces{pb}.{lit_lamp}" + self.wait_time(a), dict(g)

    def _lab_belts(self, item):
        # Empty lanes on lab inserter pickup belts, traced upstream. Labs pass packs to their neighbors, so count the whole chain.
        connection_openings = {f"{x},{y}": n for n, f in self.F.items() for x, y in f.get("lab_openings", ())}
        own_entities = {(x, y): n for n, f in self.F.items() if f.get("lab_openings") for x, y, _ in f["text_lines"]["research"]}
        t = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local o={} local accept_item=false local B=helpers.json_to_table(%s)
         for _,l in pairs(s.find_entities_filtered{force=f,type="lab"}) do for _,i in pairs(l.prototype.lab_inputs) do if i=="%s" then accept_item=true end end end
         for _,i in pairs(s.find_entities_filtered{force=f,type="inserter"}) do local l=i.drop_target local b=i.pickup_target if l and l.type=="lab" and b and b.type=="transport-belt" then local x=b local k=0
           local entity_block,connection_opening local cam={} while x and k<120 do cam[#cam+1]=x k=k+1 local a,y=math.floor(x.position.x),math.floor(x.position.y) local q=x.belt_neighbours.inputs
             if B[a..","..y] then entity_block,connection_opening=B[a..","..y],{a,y} break end x=(#q==1 and q[1].type=="transport-belt") and q[1] or nil end
           local cab=cam[#cam].unit_number o[cab]=o[cab] or {labs={},conveyor_belt={},entity_block=entity_block,connection_opening=connection_opening} o[cab].labs[l.unit_number]=true if #cam>#o[cab].conveyor_belt then o[cab].conveyor_belt=cam end end end
         local pass_through,tot,sin={},0,{} for _,i in pairs(s.find_entities_filtered{force=f,type="inserter"}) do local a,b=i.pickup_target,i.drop_target if a and b and a.type=="lab" and b.type=="lab" then local t=pass_through[a.unit_number] or {} pass_through[a.unit_number]=t t[#t+1]=b.unit_number end end
         for _,l in pairs(s.find_entities_filtered{force=f,type="lab"}) do tot=tot+1 if l.get_inventory(defines.inventory.lab_input).get_item_count("%s")==0 then sin[l.unit_number]=true end end local ns=0 for _ in pairs(sin) do ns=ns+1 end
         local z={} for _,g in pairs(o) do local nl,gs=0,0 local pending_queue={} for u in pairs(g.labs) do pending_queue[#pending_queue+1]=u end
          local j,missing_items=1,{} while pending_queue[j] do for _,u in pairs(pass_through[pending_queue[j]] or {}) do if not g.labs[u] then g.labs[u]=true pending_queue[#pending_queue+1]=u end end j=j+1 end for u in pairs(g.labs) do nl=nl+1 if sin[u] then gs=gs+1 missing_items[#missing_items+1]=u end end local v={true,true} local ti=false for _,b in pairs(g.conveyor_belt) do if b.get_item_count("%s")>0 then ti=true end for l=1,2 do local q=b.get_transport_line(l) if #q>q.get_item_count("%s") then v[l]=false end end end
          local c={} for _,b in pairs(g.conveyor_belt) do c[#c+1]={math.floor(b.position.x),math.floor(b.position.y),b.direction,b.belt_shape} end z[#z+1]={labs=nl,sin=gs,missing_items=missing_items,empty_state=v,conveyor_belt=c,has_item=ti,entity_block=g.entity_block,connection_opening=g.connection_opening} end rcon.print(helpers.table_to_json{accept_item=accept_item,g=z,tot=tot,sin=ns})''' % (lua_text(connection_openings), item, item, item, item))
        for g in t["g"] or []:
            if not g.get("entity_block") and (n := own_entities.get(tuple(g["conveyor_belt"][0][:2]))): g["entity_block"] = n
        return t
    def _labs(self, item, n, entity_block=None):
        """Delivers a science pack to the labs. entity_block limits delivery to that group of labs and allows supply from a base belt."""
        if item in self.C.d["fluid_items"]: raise CannotDo(f"the labs do not take {item}: it is a fluid")
        t = self._lab_belts(item)
        if not t["accept_item"]: raise CannotDo(f"the labs do not take {item}")
        if not n and not entity_block: raise CannotDo(f"no factory of yours delivers {item}; build one first")
        f = self.F[n or entity_block]
        another_one = bool(n and ("labs" in f["connected_items"] or f.get("destination_site") and not (f.get("destination_site") == "stock" and f.get("stock"))))      # the output is already assigned: branch off the existing science belt to supply labs still missing that pack
        already_now = bool(entity_block and item in self.F[entity_block]["connected_items"])
        if already_now and not n: raise CannotDo(f"{item} is already connected to {entity_block}" + self._arrive(item, entity_block))
        s0 = (f.get("output_ports") or {}).get(item) or f["goes_out"]; nothing_found = f"every belt that feeds the labs lacking {item} has both lanes busy with other sciences. Use labs with how many more you want: they will be placed next to labs that have it or as a separate block with its own belts" if another_one else "every belt that feeds the labs has both lanes busy with other sciences. Use labs with how many more you want: as this science has no room, they will be a separate block with its own belts, and it will be connected to them with the others"
        if not t["g"]: nothing_found = "no belt feeds the labs; put the packs in by hand with feed, or build labs with the labs action"
        if entity_block:
            x0, y0, x1, y1 = self.F[entity_block]["area_box"]; t["g"] = [g for g in t["g"] or [] if x0 <= g["conveyor_belt"][0][0] <= x1 and y0 <= g["conveyor_belt"][0][1] <= y1]
            t["g"] = [g for g in t["g"] if g.get("entity_block") == entity_block or not g.get("entity_block") and not self.F[entity_block].get("lab_openings")]
            if not t["g"]: nothing_found = f"{entity_block} has no belt of its own: its labs take the packs from their neighbours"
        all_items = t["g"] or []
        for g in all_items: g["carries_item"] = bool(g.get("has_item") or g.get("entity_block") and item in self.F[g["entity_block"]]["connected_items"] and any(r["item"] == item and [list(c) for c in r["c"]][:1] == [list(g["conveyor_belt"][0][:2])] for f_ in self.F.values() for r in f_.get("lanes_used", [])))      # that belt is for this science pack even if it is empty now
        def reinforce(k, G, unconnected_output=False):
            """Connects k to the line already carrying this science pack to the worst-supplied labs in G, and to labs that do not yet receive it."""
            G = sorted((g for g in G if g["carries_item"]), key=lambda g: -g["sin"]); G = [g for g in G if k not in self._owners(g["conveyor_belt"][-1][:2], item)]
            if not G: raise CannotDo(f"{k} already feeds them")
            T = None if unconnected_output else [q for q in self.taps(item, self.F[k]["goes_out"]["c"]) if k in self._owners(q, item)][:12]
            if T == []: raise CannotDo(f"the belt of {k} has no straight stretch with {item} and room for a splitter")
            return self._lab_branch_line(item, k, G[0], T)
        if already_now:
            try: return reinforce(n, all_items, not another_one)
            except CannotDo as e: raise CannotDo(f"{item} is already connected to {entity_block}" + self._arrive(item, entity_block) + f". {n} cannot join that line: {e}")
        supplied_sites = {g["entity_block"] for g in all_items if g.get("entity_block") and (g.get("has_item") or item in self.F[g["entity_block"]]["connected_items"])}
        t["g"] = [g for g in all_items if g.get("entity_block") not in supplied_sites]
        if supplied_sites and not t["g"] and not another_one: nothing_found = f"every lab block already has a line for {item}" + self._arrive(item, min(supplied_sites))
        if another_one:
            con = {tuple(c) for q in self.F.values() for r in q.get("lanes_used", []) if r["item"] == item for c in r["c"]}; t["g"] = [g for g in t["g"] if not g.get("has_item") and not con & {tuple(c[:2]) for c in g["conveyor_belt"]}]
            if not t["g"]:      # all belts already carry it; if some labs are short, branch off a factory that only serves labs with plenty
                do_work = {k: [g for g in all_items if k in self._owners(g["conveyor_belt"][-1][:2], item)] for k, q in self.F.items() if q["item"] == item and "labs" in q["connected_items"]}; low_yield = [g for g in all_items if g.get("sin")]; arrivals = sorted({k for k, G in do_work.items() if any(g in low_yield for g in G)})
                nothing_found = f"every belt that feeds labs already has {item} or no room for it. To use more of it, build more labs" if not t.get("sin") else f"every belt that feeds labs already carries {item}, but {t['sin']} of {t['tot']} labs hold none at this moment. " + (f"Theirs comes only from {' and '.join(arrivals)} (up to {sum(self.F[k]['per_minute'] for k in arrivals):.0f}/min, part of it may still be filling other belts), and they use it up as it arrives. " if arrivals else f"Nothing that {' and '.join(do_work)} make{'s' if len(do_work) == 1 else ''} reaches their belts: its line may be cut, so look at it in the status. " if do_work else "") + f"More labs would not help. Wait some minutes if it was connected not long ago; if they still hold none, build another factory of {item} and connect it to labs: it goes first where more labs lack it"
                for k in [k for k, G in do_work.items() if low_yield and G and not any(g in low_yield for g in G)]:
                    if (T := [q for q in self.taps(item, self.F[k]["goes_out"]["c"]) if k in self._owners(q, item)][:12]):
                        try: return self._lab_branch_line(item, k, max(low_yield, key=lambda g: g["sin"]), T)
                        except CannotDo as e: nothing_found += f". A branch from {k}, whose labs have enough, was tried too: {e}"
        notice_text = ""
        if n and not another_one and not entity_block:      # a new factory supplies the labs with the worst shortage first, even if their belts already carry the pack
            G = [g for g in all_items if g["carries_item"] and 2 * g.get("sin", 0) > g["labs"]]
            if G and max(g["sin"] for g in G) > max((g.get("sin", 0) for g in t["g"] if self._lanes(g, item)), default=0):
                try: return reinforce(n, G, True)
                except CannotDo as e:
                    if "there are not enough materials" in str(e): raise
                    notice_text = f" {max(g['sin'] for g in G)} labs of another line lack {item} more, but {n} could not join it: {e}."
        nearby_location = s0["c"] if n and not another_one else None
        planned_items = {tuple(r[0]) for q in self.F.values() for r in q.get("reserve_stock", [])}
        for g in sorted(t["g"], key=lambda g: (-g.get("sin", 0), -g["labs"], math.dist(nearby_location, g["connection_opening"]) if nearby_location and g.get("connection_opening") else 0)):
            span_width = g.get("entity_block"); dest = entity_block or span_width
            if span_width and not g.get("connection_opening"): nothing_found = f"a belt of {span_width} is cut before its entrance: use repair"; continue
            if not (lanes_used := self._lanes(g, item)): continue
            M = self.map_layout(self._area_box(*[c[:2] for c in g["conveyor_belt"]], m=4)); straight_sections = {(c[0], c[1]): c[2] for c in g["conveyor_belt"]}
            for l in lanes_used:
                facing_side = lambda q: (q[0] + (STEP_DELTA[q[2]][1] if l == 0 else -STEP_DELTA[q[2]][1]), q[1] + (-STEP_DELTA[q[2]][0] if l == 0 else STEP_DELTA[q[2]][0]))
                connection_openings = g["conveyor_belt"][-1:] if span_width else sorted(reversed(g["conveyor_belt"][8:]), key=lambda q: facing_side(q) not in planned_items)
                for x, y, d, item_form in connection_openings:
                    dx, dy = STEP_DELTA[d]; lx, ly = (dy, -dx) if l == 0 else (-dy, dx); c = (x + lx, y + ly)
                    if item_form != "straight" or c in M.fixed_value or (c not in planned_items if span_width else straight_sections.get((x - dx, y - dy)) != d): continue
                    dm = next(k for k, v in STEP_DELTA.items() if v == (-lx, -ly))
                    self.usa = c; branch_line = None
                    try:
                        try: ents, _ = self.carries_item(item, [(c, dm)], (tuple(s0["c"]), s0.get("d", E)) if nearby_location else None, s0["entity_kind"] if nearby_location else "transport-belt", remove_one=self._stock_chests(n) if nearby_location else (), to_labs=bool(span_width))
                        except CannotDo as e:
                            if not span_width or not n or not (T := self.taps(item, c, source_point=n)): raise
                            try: ents, branch_line = self.carries_item(item, [(c, dm)], taps=T, to_labs=True)
                            except CannotDo as e2: raise CannotDo(f"{e}. An upstream branch from {n} also failed: {e2}") from e2
                    except CannotDo as e: nothing_found = str(e); break
                    finally: self.usa = None
                    stock = n if nearby_location and not branch_line and f.get("stock") else None; items_consumed = self.build_entities(ents, origin=n or dest, stock_for=stock)
                    if branch_line:
                        f["components"] = [p for p in f["components"] if p[0] not in CROSSING or (math.floor(p[1]), math.floor(p[2])) != tuple(branch_line)]
                        f["components"] += [[e["name"], e["x"], e["y"]] for e in ents if e.get("change_setting")]
                    if n and "labs" not in f["connected_items"]: f["connected_items"].append("labs")
                    if dest:
                        self.F[dest]["connected_items"].append(item)
                        if n and dest not in f.setdefault("entity_blocks", []): f["entity_blocks"].append(dest)
                    f.setdefault("lanes_used", []).append({"item": item, "l": l, "c": [c[:2] for c in g["conveyor_belt"]], **({"entity_block": span_width} if span_width else {})})
                    self.save_game(); n = n or entity_block; save_game, items_consumed = self._restock_inventory(item, stock, items_consumed)
                    return f"CONNECTED: {item} from {'a belt of the base' if n == entity_block else n} joins a free lane of the belt that feeds {g['labs']} labs, {len(ents)} pieces of belt." + notice_text + save_game + self.wait_time(n), items_consumed
        if another_one and t["g"] and not t.get("sin"): nothing_found = f"no lab lacks {item} at this moment, and the belts that do not carry it have both lanes busy with other sciences"
        if another_one and t["g"] and (G := [g for g in all_items if g["carries_item"] and 2 * g.get("sin", 0) > g["labs"]]):      # the others have no room for another pack type, but some belts already carry it and fall short
            for k in [n, *(q for q, h in self.F.items() if q != n and h["item"] == item and h["goes_out"] and "labs" in h["connected_items"])]:
                R = [g for g in all_items if k in self._owners(g["conveyor_belt"][-1][:2], item)]
                if any(2 * g.get("sin", 0) > g["labs"] for g in R): continue      # its own belt cannot keep up either
                try: return reinforce(k, G)
                except CannotDo as e: nothing_found += f". A branch from {k}, whose labs have enough, was tried too: {e}"
            K = [k for k, h in self.F.items() if h["item"] == item and h["goes_out"] and "labs" in h["connected_items"]]
            if "A branch from" not in nothing_found: nothing_found = f"{t['sin']} of {t['tot']} labs hold no {item}. The belts of {len({u for g in G for u in l_(g['missing_items'])})} of them already carry it, but it is used up as it arrives, so more labs would not help: {' and '.join(K)} make{'s' if len(K) == 1 else ''} up to {sum(self.F[k]['per_minute'] for k in K):.0f}/min in all. Another factory of {item}, connected to labs, goes first where more labs lack it. The other belts have both lanes busy with other sciences"
        raise CannotDo(nothing_found)

    def _lab_branch_line(self, item, k, g, T):
        """Branches from factory k, which serves only labs with a surplus, and side-loads the science pack line to group g. If T is absent, use the whole output of the new factory."""
        s = self.F[k]["goes_out"]; from_site = T or [s["c"]]
        x, y = g["conveyor_belt"][0][:2]; its_own = {tuple(c[:2]) for c in g["conveyor_belt"]}; belt_lane = next((z["l"] for f in self.F.values() for z in f.get("lanes_used", []) if z["item"] == item and [x, y] in [list(q) for q in z["c"]]), None)
        r = self.J("""local s=game.surfaces.nauvis local it="%s" local b=s.find_entities_filtered{position={%d+.5,%d+.5},radius=.3,type="transport-belt"}[1] local o,vis,pending_queue,i={},{},{b},1 while pending_queue[i] and i<1500 do local e=pending_queue[i] i=i+1 if e.type=="transport-belt" then local only_item,found_ones=true,0 for l=1,2 do local q=e.get_transport_line(l) local c=q.get_item_count(it) found_ones=found_ones+c if c<#q then only_item=false end end if only_item then o[#o+1]={math.floor(e.position.x),math.floor(e.position.y),e.direction,found_ones} end end
          local I=e.belt_neighbours.inputs if e.type=="underground-belt" and e.belt_to_ground_type=="output" and e.underground_belt_neighbour then I[#I+1]=e.underground_belt_neighbour end for _,q in pairs(I) do if q.type~="splitter" and q.type~="entity-ghost" and not vis[q.unit_number] then vis[q.unit_number]=true pending_queue[#pending_queue+1]=q end end end rcon.print(helpers.table_to_json(o))""" % (item, x, y))
        other_options = {tuple(c) for f in self.F.values() for z in f.get("lanes_used", []) if z["item"] != item for c in z["c"]}; H = {(a, b): (d, h) for a, b, d, h in (r if isinstance(r, list) else []) if (a, b) not in other_options}; R = {c: d for c, (d, _) in H.items()}
        its_own_entities = {q[:2] for q in ((math.floor(p[1]), math.floor(p[2])) for h, f in self.F.items() if f["item"] == item and h != k for p in f["components"] if p[0] in CROSSING)}; from_labs = {(math.floor(p[1]), math.floor(p[2])) for f in self.F.values() if f["site_kind"] == "labs" for p in f["components"] if p[0] in CROSSING} - its_own - its_own_entities
        # use belts from another factory making the same pack, or belts in the lab block where the pack is visibly passing
        sig = {c: (c[0] + STEP_DELTA[d][0], c[1] + STEP_DELTA[d][1]) for c, d in R.items() if c in from_labs}; cab = {}
        def fin(c):
            v = []
            while c in sig and c not in cab and c not in v: v.append(c); c = sig[c]
            z = cab.get(c, c); cab.update({q: z for q in v}); return z
        carries_item = {fin(c) for c in sig if H[c][1]}; ult_ = {sig[c]: c for c in sig if sig[c] not in sig}; carries_item |= {z for z, c in ult_.items() if z not in carries_item and self._owners(c, item)}; R = {c: d for c, d in R.items() if c in its_own_entities or c in sig and fin(c) in carries_item}
        if not R: raise CannotDo("the line that feeds those labs has no stretch to join")
        self.use_output = None if T else tuple(s["c"])
        try: M = self.map_layout(self._area_box(*R, m=3)); C = []
        finally: self.use_output = None
        for (a, b), d in R.items():
            dx, dy = STEP_DELTA[d]
            if R.get((a - dx, b - dy)) != d or R.get((a + dx, b + dy)) != d: continue
            for l, (lx, ly) in enumerate(((dy, -dx), (-dy, dx))):
                c = (a + lx, b + ly)
                if (a, b) in its_own and l != belt_lane: continue      # each science pack uses its own lane on lab belts
                if c not in M.fixed_value and c not in M.occupied_tiles: C.append((min(abs(c[0] - q[0]) + abs(c[1] - q[1]) for q in from_site), c, next(h for h, v in STEP_DELTA.items() if v == (-lx, -ly))))
        used_items = []; latest = "the line that feeds those labs has no room beside it"
        for _, c, d in sorted(C):
            if any(abs(c[0] - u[0]) + abs(c[1] - u[1]) < 8 for u in used_items): continue
            if len(used_items) == 4: break
            used_items.append(c)
            try:
                if T: ents, _ = self.carries_item(item, [(c, d)], taps=sorted(T, key=lambda q: abs(c[0] - q[0]) + abs(c[1] - q[1])))
                else: ents, _ = self.carries_item(item, [(c, d)], (tuple(s["c"]), s.get("d", E)), s["entity_kind"], remove_one=self._stock_chests(k))
                stock = k if not T and self.F[k].get("stock") else None; g2 = self.build_entities(ents, origin=k, stock_for=stock)
            except CannotDo as e:
                if "not enough materials" in str(e): raise CannotDo(f"it takes {len(ents)} pieces and there are {e}")
                latest = str(e); continue
            self.F[k].setdefault("lanes_used", []).append({"item": item, "l": belt_lane or 0, "c": [q[:2] for q in g["conveyor_belt"]]}); self.save_game()
            if g.get("entity_block"):
                self.F[k]["lanes_used"][-1]["entity_block"] = g["entity_block"]
                if g["entity_block"] not in self.F[k].setdefault("entity_blocks", []): self.F[k]["entity_blocks"].append(g["entity_block"])
            if not T:
                if "labs" not in self.F[k]["connected_items"]: self.F[k]["connected_items"].append("labs")
                self.save_game(); notice_text, g2 = self._restock_inventory(item, stock, g2)
                return f"CONNECTED: {item} from {k} joins, with {len(ents)} pieces, the line that already takes it to {g['labs']} labs{' of ' + g['entity_block'] if g.get('entity_block') else ''}, {g['sin']} of which had none: they get both supplies." + notice_text + self.wait_time(k), g2
            self.save_game()
            return f"CONNECTED: {k} only fed labs that already had enough {item}; a branch of its belt, {len(ents)} pieces, now joins the line of {item} that goes to {g['labs']} labs, {g['sin']} of which had none. It takes some minutes to arrive.", g2
        raise CannotDo(latest)
    def _lanes(self, g, item):
        """Lanes (0, 1) that can carry the science pack. A lane reserved for another pack is unavailable even if it has not received any yet."""
        C = {tuple(c[:2]) for c in g["conveyor_belt"]}; res = {l: {r["item"] for f in self.F.values() for r in f.get("lanes_used", []) if r["l"] == l and C & set(map(tuple, r["c"]))} for l in (0, 1)}
        return sorted((l for l, v in enumerate(g["empty_state"]) if v and res[l] <= {item}), key=lambda l: item not in res[l])
    def _plug(self, item, entity_block):
        """Any other item on the science pack lane, or ""."""
        C = [(c, r["l"]) for f in self.F.values() for r in f.get("lanes_used", []) if r["item"] == item for c in r["c"]]; x0, y0, x1, y1 = self.F[entity_block]["area_box"]; C = [(c, l) for c, l in C if x0 <= c[0] <= x1 and y0 <= c[1] <= y1]
        if not C: return ""
        r = self.J("local o={} for _,c in pairs{%s} do local b=game.surfaces.nauvis.find_entities_filtered{position={c[1]+.5,c[2]+.5},radius=.3,type='transport-belt'}[1] if b then for _,i in pairs(b.get_transport_line(c[3]).get_contents()) do if i.name~='%s' then o[i.name]=(o[i.name] or 0)+i.count end end end end rcon.print(helpers.table_to_json(o))" % (",".join("{%d,%d,%d}" % (*c, l + 1) for c, l in C), item))
        return ", ".join(f"{n} {k}" for k, n in r.items()) if isinstance(r, dict) else ""
    def _arrive(self, item, entity_block):
        """If it is already connected, explain why the supply is not arriving."""
        x0, y0, x1, y1 = self.F[entity_block]["area_box"]; its_own_items = [p[1:3] for p in self.F[entity_block].get("components", ()) if p[0] == "lab"]      # the bounding box may contain labs from a neighboring block
        d = self.J('''local s=game.surfaces.nauvis local a={{%d,%d},{%d,%d}} local n,t,c=0,0,0 local mine_owned,found_ones={},false for _,p in pairs{%s} do mine_owned[p[1]..","..p[2]]=true found_ones=true end for _,l in pairs(s.find_entities_filtered{name="lab",area=a}) do if not found_ones or mine_owned[l.position.x..","..l.position.y] then t=t+1 local si=l.get_inventory(defines.inventory.lab_input).get_item_count("%s")>0 local r=game.forces.player.current_research if not si and r and (l.status==defines.entity_status.working or l.status==defines.entity_status.low_power) then for _,i in pairs(r.research_unit_ingredients) do if i.name=="%s" then si=true end end end if si then n=n+1 end end end
         for _,b in pairs(s.find_entities_filtered{type={"transport-belt","underground-belt"},area=a}) do for l=1,2 do c=c+b.get_transport_line(l).get_item_count("%s") end end rcon.print(helpers.table_to_json{n=n,t=t,c=c})''' % (x0, y0, x1 + 1, y1 + 1, ",".join(f"{{{x},{y}}}" for x, y in its_own_items), item, item, item))      # a working lab still holds the last pack it picked up
        if d["n"] == d["t"]: return f", and all its {d['t']} labs have it. If they are not working, they lack another science"
        if cap_pipe_end := self._plug(item, entity_block): return f": but its line to {entity_block} is BLOCKED by {cap_pipe_end}, so waiting does not help. Dismantle {entity_block} and build the labs again, or feed them by hand"
        return f": {d['n']} of its {d['t']} labs have it now, and there are {d['c']} on its belts. " + ("They are arriving; wait" if d["c"] > 4 * d["t"] else f"Few or none arrive: either the belt is still filling (wait a few minutes) or what feeds it does not give enough. Compare made and used of {item} in the status; if it falls short, build a factory of it and connect that to labs")

    def wait_time(self, n):
        """What a factory still needs to operate."""
        f = self.F[n]
        if f["site_kind"] == "wall": return ""
        if f.get("silo"): return " " + self.silo_text(self.silo_status(n)) + "."
        if f["site_kind"] == "defence":
            if is_field(f): return " " + self.mines_text(n) + "."
            if f["item"] == FLAMETHROWERS: return " " + self.fuel_status(f, self.turret_entities(n))[0] + "."
            if f["item"] != "laser-turret": return f" {n} needs ammunition."
            return f" {n} needs electricity." if "power" not in f["connected_items"] or self.no_pole(n) else f" {n} is on the electric network."
        fal = [i for i in self.input_ports(f) if i not in f["connected_items"]] + ([] if "power" in f["connected_items"] else ["power"])
        if not fal and f["site_kind"] == "labs": return f" {n} is ready: its labs work while there is research in the queue and they hold every science it uses."
        if not fal and f.get("solar"): return f" {n} is on the electric network and needs no fuel."
        if not fal and f["site_kind"] == "mine" and not f.get("destination_site"):
            if f["goes_out"] and f["goes_out"]["entity_kind"] == "pipe": return f" {n} has power and pumps; its pipe goes nowhere yet: use connect to take its {f['item']} where it is needed."
            return f" {n} has power and digs; its belt goes nowhere yet: use connect to take its {f['item']} where it is needed."
        if not fal and f["site_kind"] in ("factory", "train") and f["goes_out"] and not f.get("destination_site") and "labs" not in f["connected_items"]: return f" {n} has all its inputs and power, but its output goes nowhere yet: use connect to take its {f['item']} where it is needed."
        return f" {n} still needs: {', '.join(fal)}." if fal else f" {n} has everything it needs; wait and check that it produces."
    @staticmethod
    def input_ports(f): return [] if f["site_kind"] in ("defence", "wall") else sorted({b["items"][0] for b in f.get("connection_openings", ()) if len(b["items"]) == 1 and b["items"] != ["?"]} | {v for e in f["goes_in"] for v in e["sides"].values()} | {x["fluid_type"] for x in f["fluid_items"]})

    @staticmethod
    def combustible_items(f): return " or ".join(x["fluid_type"] for x in f["fluid_items"])

    def fuel_status(self, f, q):
        if not (flu := next((x["fluid_type"] for x in f["fluid_items"] if x["fluid_type"] in f["connected_items"]), None)): return f"not connected: takes {self.combustible_items(f)} through one pipe", True
        if q["empty_entries"]: return f"connected to {flu}, but {q['empty_entries']} of its turrets hold no fluid", True
        return f"connected to {flu}", False

    # --- power
    def power_poles(self, area_box, interfaces=False):
        """[x, y, network, wire reach, supply area, does the network have generators?]"""
        P = self.J('''local s=game.surfaces.nauvis local g={} local entity_kinds={"generator","solar-panel","burner-generator","reactor","fusion-generator"} if %s then entity_kinds[#entity_kinds+1]="electric-energy-interface" end
         for _,e in pairs(s.find_entities_filtered{force="player",type=entity_kinds}) do local r=e.electric_network_id if r and (e.type~="electric-energy-interface" or e.power_production>0) then g[r]=(g[r] or 0)+1 end end
         local o={} for _,e in pairs(s.find_entities_filtered{force="player",type="electric-pole",area={{%d,%d},{%d,%d}}}) do o[#o+1]={e.position.x,e.position.y,e.electric_network_id,e.prototype.get_max_wire_distance(),e.prototype.get_supply_area_distance(),g[e.electric_network_id] or 0} end rcon.print(helpers.table_to_json(o))''' % (str(interfaces).lower(), *area_box))
        return P if isinstance(P, list) else []
    def no_pole(self, n=None):
        """Machines outside every pole supply area: [x, y, half width, half height, construction]. With no n, checks all constructions already connected to power."""
        r = self.J('local s=game.surfaces.nauvis local o={} for _,q in pairs(helpers.json_to_table(%s)) do local e=s.find_entity(q[1],{q[2],q[3]}) if e and e.prototype.electric_energy_source_prototype and not e.electric_network_id then local b=e.bounding_box o[#o+1]={e.position.x,e.position.y,(b.right_bottom.x-b.left_top.x)/2,(b.right_bottom.y-b.left_top.y)/2,q[4]} end end rcon.print(helpers.table_to_json(o))' % lua_text([[*p[:3], k] for k, f in self.F.items() if (k == n if n else "power" in f["connected_items"]) for p in f["components"] if not any(z in p[0] for z in ("belt", "splitter", "pipe", "rail", "pole", "chest", "wall", "gate"))]))
        return r if isinstance(r, list) else []
    def power_pole(self):
        """Best available power pole: (name, wire reach, supply area)."""
        T = self.mod("craft_materials"); T = T if isinstance(T, dict) else {}
        return next((p for p in POWER_POLES if T.get(p[0], 0) > 20 or self.C.d["craft_recipes"].get(p[0], {}).get("ok")), POWER_POLES[-1])

    def _wire(self, cable_wires):
        """Connects poles in pairs. Returns the number that could not be connected, as text."""
        return self.L('''local s=game.surfaces.nauvis local id=defines.wire_connector_id.pole_copper local wrong_ones=0 for _,c in pairs(helpers.json_to_table(%s)) do local function p(x,y) return s.find_entities_filtered{position={x,y},radius=0.3,type="electric-pole",force="player"}[1] end local a,b=p(c[1],c[2]),p(c[3],c[4]) if not a or not b then wrong_ones=wrong_ones+1 else local u,v=a.get_wire_connector(id,true),b.get_wire_connector(id,true) if not u.is_connected_to(v) and not u.connect_to(v) then wrong_ones=wrong_ones+1 end end end rcon.print(wrong_ones)''' % lua_text(cable_wires))
    def without_power(self, n, only_item=None):
        """Unpowered machines and inserters belonging to the construction, including distant ones: [[x, y]...]."""
        P = [p[:3] for p in self.F[n]["components"] if (p[0] in only_item if only_item else not any(z in p[0] for z in ("belt", "splitter", "pipe", "rail", "pole", "chest", "wall", "gate")))]
        if not P: return []
        r = self.J('local s,e=game.surfaces.nauvis,defines.entity_status local o={} for _,q in pairs(helpers.json_to_table(%s)) do local m=s.find_entity(q[1],{q[2],q[3]}) if m and m.prototype.electric_energy_source_prototype and (not m.is_connected_to_electric_network() or m.type~="solar-panel" and m.type~="accumulator" and m.status==e.no_power) then o[#o+1]={q[2],q[3]} end end rcon.print(helpers.table_to_json(o))' % lua_text(P))
        return r if isinstance(r, list) else []
    def _already_powered(self, n):
        """Is the whole newly placed construction already powered by neighboring poles?"""
        P = [p[:3] for p in self.F[n]["components"] if not any(z in p[0] for z in ("belt", "splitter", "pipe", "rail", "pole", "chest", "wall", "gate"))]
        if not P: return False
        self.instant()
        if not self.without_power(n): return True
        return self.L('local s=game.surfaces.nauvis local g={} for _,e in pairs(s.find_entities_filtered{force="player",type={"generator","solar-panel","burner-generator","reactor","fusion-generator","electric-energy-interface"}}) do local r=e.electric_network_id if r then g[r]=true end end local ok=false for _,q in pairs(helpers.json_to_table(%s)) do local m=s.find_entity(q[1],{q[2],q[3]}) if m and m.prototype.electric_energy_source_prototype then ok=true if not (m.electric_network_id and g[m.electric_network_id]) then rcon.print(0) return end end end rcon.print(ok and 1 or 0)' % lua_text(P)) == "1"

    @staticmethod
    def _go_around(M, from_site, b, cable, upper_cap=40000):
        """Shortest pole route around obstacles from any pole in from_site to pole b: [starting pole, (x, y)...], or None."""
        def plan_steps_(al): return [(i, j) for i in range(-int(al), int(al) + 1) for j in range(-int(al), int(al) + 1) if al - 1.6 <= math.hypot(i, j) <= al or al / 2 - .5 <= math.hypot(i, j) <= al / 2]
        al = cable - .1; P_ = plan_steps_(al); fin = min(cable, b[3]) - .1; h = lambda c: math.dist(c, b[:2]) / al * 1.1; Q = []; origin = {}; g = {}
        for k, p in enumerate(from_site):
            c = (p[0], p[1]); g[c] = 0; origin[c] = None; heapq.heappush(Q, (h(c), k, c, p))
        k = len(from_site); completed_items = set()
        while Q and upper_cap:
            _, _, c, p = heapq.heappop(Q)
            if c in completed_items: continue
            completed_items.add(c); upper_cap -= 1
            if math.dist(c, b[:2]) <= (fin if p is None else min(p[3], b[3]) - .1):
                r = [c]
                while origin[r[-1]]: r.append(origin[r[-1]])
                r.reverse(); return [next(q for q in from_site if (q[0], q[1]) == r[0]), *map(list, r[1:])]
            x, y = math.floor(c[0]), math.floor(c[1]); lim = al if p is None else min(p[3], cable) - .1
            for i, j in P_:
                q = (x + i, y + j); z = (q[0] + .5, q[1] + .5)
                if z in completed_items or q in M.occupied_tiles or not M.is_inside(q) or math.dist(z, c) > lim or g.get(z, 1e9) <= g[c] + 1: continue
                g[z] = g[c] + 1; origin[z] = c; k += 1; heapq.heappush(Q, (g[z] + h(z), k, z, None))
        return None
    def lit_lamp(self, n, fluid_pumps=False):
        """Connects a construction to the base power network."""
        f = self.F[n]; laser = f["site_kind"] == "defence" and f["item"] == "laser-turret"
        if is_flamethrower(f) and not fluid_pumps: raise CannotDo(f"{n} runs on {self.combustible_items(f)} through a pipe and needs no power")
        if f["site_kind"] in ("junction", "wall") or f["site_kind"] == "defence" and not (laser or fluid_pumps): raise CannotDo(f"{n} needs no power")
        pole_entities = (lambda area_box: self.power_poles(area_box, interfaces=True)) if laser or f["site_kind"] == "labs" or f.get("silo") else self.power_poles
        x0, y0, x1, y1 = f["area_box"]; own_parts = {(p[1], p[2]) for p in f.get("components", ()) if "pole" in p[0] or p[0] == "substation"} if laser or f.get("solar") else set()
        den = (lambda p: (p[0], p[1]) in own_parts) if laser or own_parts else (lambda p: x0 <= p[0] <= x1 and y0 <= p[1] <= y1); nom, cable, target_area = self.power_pole()
        for m in (60, 130, 260, 520):
            P = pole_entities((x0 - m, y0 - m, x1 + m, y1 + m)); is_outside = Counter({p[2]: p[5] for p in P if not den(p) and p[5]})
            if is_outside: break
        mine_set = {p[2] for p in P if den(p)}; on_their_own = self.no_pole(n); no_pump_power = self.without_power(n, {"pump"}) if any(p[0] == "pump" for p in f["components"]) else []
        if laser:
            rail_network = self.J('local s=game.surfaces.nauvis local o={} for _,p in pairs(helpers.json_to_table(%s)) do local e=s.find_entity("laser-turret",p) if e and e.electric_network_id then o[#o+1]=e.electric_network_id end end rcon.print(helpers.table_to_json(o))' % lua_text([p[1:3] for p in f["components"] if p[0] == "laser-turret"]))
            mine_set |= {p[2] for p in P} & set(l_(rail_network))
        if not is_outside:
            if f["site_kind"] == "power":
                if len(mine_set) <= 1 and not on_their_own: f["connected_items"].append("power"); self.save_game(); return f"{n} is the first power plant, so its poles are now the base electric network.", {}
                if not mine_set: raise CannotDo(f"{n} has no standing electric poles")
                red = max(mine_set, key=lambda r: sum(p[2] == r for p in P)); mine_set.discard(red)
            else: raise CannotDo(f"no electric network with generators within {m} tiles; build a power_plant first")
        else: red = is_outside.most_common(1)[0][0]; mine_set -= {red}
        area_box = (x0 - m, y0 - m, x1 + m, y1 + m)
        if (far_from_pole := [q[:2] for q in on_their_own] + no_pump_power):
            area_box2 = (min(area_box[0], *(math.floor(q[0]) - 20 for q in far_from_pole)), min(area_box[1], *(math.floor(q[1]) - 20 for q in far_from_pole)), max(area_box[2], *(math.ceil(q[0]) + 20 for q in far_from_pole)), max(area_box[3], *(math.ceil(q[1]) + 20 for q in far_from_pole)))
            if area_box2 != area_box: area_box = area_box2; P = pole_entities(area_box)
        if no_pump_power: mine_set |= {p[2] for p in P if p[2] != red and any(abs(p[0] - q[0]) < p[4] + 1 and abs(p[1] - q[1]) < p[4] + 1 for q in no_pump_power)}
        build_section = ""
        if "power" in f["connected_items"] and not mine_set and not on_their_own and not no_pump_power:
            no_site_power = f["site_kind"] != "power" and bool(self.without_power(n))
            if no_site_power and (other_options := [r for r in is_outside if r != red]):      # the base grid split: its network has generators but none are producing, such as solar at night or boilers without coal
                mine_set = {max(other_options, key=lambda r: is_outside[r])}; build_section = f" The base electric network was split in two, and the part of {n} gave no electricity: both parts are joined again."
            else: return f"CONNECTED: {n} is already on the base network." + (" WARNING: no electricity arrives, because the generators of its network give nothing now; the status says why." if no_site_power else self.wait_time(n)), {}
        joined_sites = [p for p in P if p[2] == red]; base = joined_sites[0] if laser else None
        if m > 260 or area_box[2] - area_box[0] > 260 or area_box[3] - area_box[1] > 260:
            anchors = [*far_from_pole, *(min((p for p in P if p[2] == r), key=lambda p: min(math.dist(p[:2], a[:2]) for a in joined_sites))[:2] for r in mine_set)] or [((x0 + x1) / 2, (y0 + y1) / 2)]
            pts = [*anchors, *(min(joined_sites, key=lambda a: math.dist(a[:2], q))[:2] for q in anchors)] + ([] if own_parts else [(x0, y0), (x1, y1)])
            area_box = self._area_box(*[(math.floor(px), math.floor(py)) for px, py in pts], m=45)
            joined_sites = [p for p in joined_sites if area_box[0] <= p[0] <= area_box[2] and area_box[1] <= p[1] <= area_box[3]]
        M = self.map_layout(area_box) if on_their_own or mine_set else None; ents = []; cable_wires = []
        # if a pole was removed or destroyed, replace it to power isolated machines even when the rest have power
        while on_their_own:
            touches_area = lambda c, q: abs(c[0] - q[0]) < target_area + q[2] - .1 and abs(c[1] - q[1]) < target_area + q[3] - .1
            x, y, *_ = on_their_own[0]; C = [(math.floor(x) + i + .5, math.floor(y) + j + .5) for i in range(-9, 10) for j in range(-9, 10)]; C = [c for c in C if touches_area(c, on_their_own[0]) and (math.floor(c[0]), math.floor(c[1])) not in M.occupied_tiles and M.is_inside((math.floor(c[0]), math.floor(c[1])))]
            if not C: raise CannotDo(f"no room for a pole next to the machine at ({x:.0f},{y:.0f})")
            c = max(C, key=lambda c: (sum(touches_area(c, q) for q in on_their_own), -min(math.dist(c, p[:2]) for p in joined_sites))); r = f"new{len(ents)}"; P.append([*c, r, cable, target_area, 0]); mine_set.add(r)
            ents.append({"name": nom, "x": c[0], "y": c[1], "dir": 0}); M.occupied_tiles.add((math.floor(c[0]), math.floor(c[1]))); on_their_own = [q for q in on_their_own if not touches_area(c, q)]
        while mine_set:
            a, b = min(((a, b) for a in joined_sites for b in P if b[2] in mine_set), key=lambda q: math.dist(q[0][:2], q[1][:2])); act = a; plan_steps = 0; step_limit = max(90, int(math.dist(a[:2], b[:2]) / 3)); beforehand_ = len(ents), len(cable_wires), len(joined_sites); detour_path = None
            while math.dist(act[:2], b[:2]) > min(act[3], b[3]) - .1:
                al = min(act[3], cable) - .1; C = [(c[0] + .5, c[1] + .5) for c in ((math.floor(act[0]) + i, math.floor(act[1]) + j) for i in range(-9, 10) for j in range(-9, 10)) if c not in M.occupied_tiles and M.is_inside(c)]
                C = [c for c in C if math.dist(c, act[:2]) <= al and math.dist(c, b[:2]) < math.dist(act[:2], b[:2]) - .5]; plan_steps += 1
                if not C or plan_steps > step_limit:      # if water, a cliff, or a factory blocks the straight route, undo that section and route around it
                    cutoff = act[:2]
                    for e in ents[beforehand_[0]:]: M.occupied_tiles.discard((math.floor(e["x"]), math.floor(e["y"])))
                    del ents[beforehand_[0]:], cable_wires[beforehand_[1]:], joined_sites[beforehand_[2]:]
                    detour_path = self._go_around(M, joined_sites, b, cable)
                    if not detour_path:      # the lake may extend beyond the area searched
                        q_ = (math.floor(min(a[0], b[0])) - 170, math.floor(min(a[1], b[1])) - 170, math.ceil(max(a[0], b[0])) + 170, math.ceil(max(a[1], b[1])) + 170); M = self.map_layout(q_); M.occupied_tiles |= {(math.floor(e["x"]), math.floor(e["y"])) for e in ents}; detour_path = self._go_around(M, joined_sites, b, cable)
                    if not detour_path: raise CannotDo(f"the poles cannot reach {n}: there is no way over land for them from the network at ({a[0]:.0f},{a[1]:.0f}), {math.dist(a[:2], b[:2]):.0f} tiles away. Going straight they stop around ({cutoff[0]:.0f},{cutoff[1]:.0f}), at water, cliffs or buildings" + ("" if laser else f". Give {n} its own power_plant nearby and use power on both, or dismantle it and build it somewhere else"))
                    break
                c = min(C, key=lambda c: math.dist(c, b[:2])); cable_wires.append([*act[:2], *c]); act = [*c, red, cable]; joined_sites.append(act); ents.append({"name": nom, "x": c[0], "y": c[1], "dir": 0}); M.occupied_tiles.add((math.floor(c[0]), math.floor(c[1])))
            if detour_path:
                act = detour_path[0]
                for c in detour_path[1:]: cable_wires.append([*act[:2], *c]); act = [*c, red, cable]; joined_sites.append(act); ents.append({"name": nom, "x": c[0], "y": c[1], "dir": 0}); M.occupied_tiles.add((math.floor(c[0]), math.floor(c[1])))
            cable_wires.append([*act[:2], *b[:2]]); joined_sites += [p for p in P if p[2] == b[2]]; mine_set.discard(b[2])
        g = self.build_entities(ents, origin=n)
        # Connect each segment manually: the game does not always wire a pole with nearby neighbors.
        wrong_ones = self._wire(cable_wires)
        completed_items = {(e["x"], e["y"]) for e in ents}; cx = [x0, x1, *(math.floor(e["x"]) for e in ents)]; cy = [y0, y1, *(math.floor(e["y"]) for e in ents)]
        k = {p[2] for p in pole_entities((min(cx) - 10, min(cy) - 10, max(cx) + 11, max(cy) + 11)) if den(p) or (p[0], p[1]) in completed_items}      # the new poles may lie outside its bounding box
        covers_area = lambda e: any(abs(p[0] - e[1]) < p[4] + 1 and abs(p[1] - e[2]) < p[4] + 1 for p in joined_sites)      # a network pole can cover it if it has no poles of its own
        if wrong_ones != "0" or len(k) != 1 and (k or ents or not any(covers_area(e) for e in f["components"])):
            if laser: raise CannotDo(f"the poles could not join {n} to the base network ({wrong_ones} wires failed, {len(k)} pole networks)")
            raise CannotDo(f"the {len(ents)} new poles are placed and belong to {n}, but {wrong_ones} wires could not be joined and its poles are in {len(k)} separate networks: use power on {n} again")
        if laser:
            self.instant()
            if self.L('local s=game.surfaces.nauvis local p=s.find_entities_filtered{type="electric-pole",position={%s,%s},radius=.3,force="player"}[1] local red=p and p.electric_network_id for _,q in pairs(helpers.json_to_table(%s)) do local e=s.find_entity("laser-turret",q) if e and (not red or e.electric_network_id~=red) then rcon.print(0) return end end rcon.print(1)' % (*base[:2], lua_text([p[1:3] for p in f["components"] if p[0] == "laser-turret"]))) != "1":
                raise CannotDo(f"the poles cannot reach every laser turret of {n}")
        if not fluid_pumps and "power" not in f["connected_items"]: f["connected_items"].append("power")
        self.save_game(); far_side = ""
        if f.get("silo"): self.instant()
        if f["site_kind"] == "train":      # make sure power also reaches its other station farther away
            self.instant()
            if (z := self.without_power(n)): far_side = f" WARNING: {len(z)} of its {'pumps or arms' if f.get('tanks_used') else 'arms'}, around ({z[0][0]:.0f},{z[0][1]:.0f}), still get no electricity: a pole along its track is missing or cut, see repair."
        return f"CONNECTED: {n} is on the base electric network with {len(ents)} new poles." + build_section + far_side + self.wait_time(n), g

    # --- free space
    def center_point(self):
        """The center of the base: average machine position, or the spawn point if there are no machines."""
        return self.J('''local s,f=game.surfaces.nauvis,game.forces.player local x,y,n=0,0,0 for _,e in pairs(s.find_entities_filtered{force=f,type={"assembling-machine","furnace","lab","boiler"}}) do x=x+e.position.x y=y+e.position.y n=n+1 end if n==0 then local p=f.get_spawn_position(s) x,y,n=p.x,p.y,1 end rcon.print(helpers.table_to_json{math.floor(x/n),math.floor(y/n)})''')
    def build_area_edge(self, eje, facing_side):
        p = self.center_point(); i = eje + (2 if facing_side > 0 else 0)
        c = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local p={%d,%d} local b={p[1],p[2],p[1],p[2]} for _,e in pairs(s.find_entities_filtered{force=f,position=p,radius=450}) do if e.type~="character" and e.prototype.collision_mask and next(e.prototype.collision_mask.layers or {}) then local q=e.bounding_box b[1]=math.min(b[1],q.left_top.x) b[2]=math.min(b[2],q.left_top.y) b[3]=math.max(b[3],q.right_bottom.x) b[4]=math.max(b[4],q.right_bottom.y) end end rcon.print(helpers.table_to_json(b))''' % tuple(p))
        p = list(p); p[eje] = (max if facing_side > 0 else min)([c[i], *(f["area_box"][i] for f in self.F.values())]) + facing_side
        return BuildArea(tuple(p), (eje, facing_side))

    def _seen_chunks(self):
        D = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local all_contents=remote.call("companero_ia","explored_terrain") local o={} for c in s.get_chunks() do if all_contents or f.is_chunk_charted(s,{c.x,c.y}) then o[#o+1]={c.x,c.y} end end rcon.print(helpers.table_to_json(o))''')
        return set(map(tuple, l_(D)))

    def nearby_sites(self, target_area, open_gap, area_box, *, shorelines=None, seen_items=None):
        """Free corners in order of distance from the bounding box, scanning known terrain by chunk."""
        if seen_items is None: seen_items = self._seen_chunks()
        en = self._enemies(seen_only=False)
        a, b, c, d = open_gap; i, j, k, l = area_box; path_step = 64
        entity_blocks = {(x // 2 * path_step, y // 2 * path_step) for x, y in seen_items}
        pending_items = []
        for x, y in entity_blocks:
            wrapper = (x - a + i, y - b + j, x - a + path_step - 1 + k, y - b + path_step - 1 + l)
            if target_area.border_tile:
                z = path_step - 1 if target_area.border_tile[1] > 0 else 0
                if not target_area.allows((x - a + i + z, y - b + j + z, x - a + k + z, y - b + l + z)): continue
            nearby_ones = [sh for sh in shorelines if box_distance(sh[3], wrapper) <= 320] if shorelines is not None else ()
            if shorelines is None or nearby_ones: pending_items.append((box_distance(target_area.map_point, wrapper), x, y, nearby_ones))
        pending_items.sort(reverse=True); pending_queue = []
        while pending_items or pending_queue:
            if pending_queue and (not pending_items or pending_queue[0][0] <= pending_items[-1][0]):
                dist, _, X, Y = heapq.heappop(pending_queue); yield dist, X, Y; continue
            _, x, y, nearby_ones = pending_items.pop(); x1, y1 = x + path_step + c - a - 2, y + path_step + d - b - 2
            M = self.map_layout((x, y, x1, y1), ore_footprint=True)
            wrong_ones = {(u, v) for u in range(x, x1 + 1) for v in range(y, y1 + 1) if (u // 32, v // 32) not in seen_items}
            available_space = self._available_space(M)(M.occupied_tiles | M.ore_resource | M.port_numbers | wrong_ones)
            enemy_nests = [(u, v) for u, v, *_ in en if x - 46 <= u <= x1 + 46 and y - 46 <= v <= y1 + 46]
            for X in range(x - a, x - a + path_step):
                for Y in range(y - b, y - b + path_step):
                    q = (X + i, Y + j, X + k, Y + l)
                    if target_area.allows(q) and not available_space(X + a, Y + b, c - a, d - b) and all(box_distance(e, q) >= 40 for e in enemy_nests):
                        if shorelines is None or any(box_distance(sh[3], q) <= 320 for sh in nearby_ones):
                            heapq.heappush(pending_queue, (*target_area.sort_order(q), X, Y))

    def sites_in_area(self, target_area, open_gap, area_box):
        for dist, X, Y in self.nearby_sites(target_area, open_gap, area_box):
            target_area.check_result(dist, en=(X + (area_box[0] + area_box[2]) / 2, Y + (area_box[1] + area_box[3]) / 2)); yield X, Y
        target_area.check_result()
    def build_locations(self, w, h, nearby_location=(), izq=22, center_point=None, centered_at=False, nest_distance=40):
        """Corners for a w x h block around center_point or the base. nearby_location: points that will supply it."""
        cx, cy = self.center_point() if center_point is None else center_point; hue = {}; aw, ah = w + izq + 4, h + 8; ps = [(cx, cy), *nearby_location]; mine_sites = self._mine_placements()
        for x in {round((cx + i * 120) / 60) * 60 for i in range(-3, 4)}:
            for y in {round((cy + i * 120) / 60) * 60 for i in range(-3, 4)}:
                if abs(x - cx) + abs(y - cy) > 520: continue
                nearby_mine_site = [p for p in mine_sites if abs(p[0] - x) <= 64 and abs(p[1] - y) <= 64]
                for z in self.T.target_area(x, y, 64, **({"move_mines_aside": nearby_mine_site} if nearby_mine_site else {}))[1]["open_gaps"] or []:
                    if z["span_width"] >= aw and z["span_height"] >= ah and (z.get("enemy_unit") is None or z["enemy_unit"] >= nest_distance):
                        # use the corner of the free space nearest to the points of interest
                        a0, b0 = z["x"], z["y"]; a1, b1 = a0 + z["span_width"] - aw, b0 + z["span_height"] - ah
                        for a in {a0, a1}:
                            for b in {b0, b1}: hue[a + izq, b + 4] = 1
                        if centered_at: hue[min(max(round(cx - w / 2) - izq, a0), a1) + izq, min(max(round(cy - h / 2) - 4, b0), b1) + 4] = 1
        def cost_amount(c): x, y = c[0] + w / 2, c[1] + h / 2; return sum(abs(x - a) + abs(y - b) for a, b in ps[1:]) + .5 * (abs(x - cx) + abs(y - cy))
        return sorted(hue, key=cost_amount)
    def carry_items(self):
        """Materials already carried by base belts or pipes, so connect can source them instead of making them."""
        t = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local o={} for _,b in pairs(s.find_entities_filtered{force=f,type="transport-belt",name={%s}}) do if b.belt_shape=="straight" then local a,c=b.get_transport_line(1),b.get_transport_line(2) local k for _,l in pairs{a,c} do for _,i in pairs(l.get_contents()) do if k and k~=i.name then k=false elseif k==nil then k=i.name end end end if k then o[k]=(o[k] or 0)+1 end end end
         for _,p in pairs(s.find_entities_filtered{force=f,type="pipe"}) do local x=p.get_fluid(1) if x then o[x.name]=(o[x.name] or 0)+2 end end rcon.print(helpers.table_to_json(o))''' % ",".join(f'"{x}"' for x in CROSSING))
        return {i for i, n in t.items() if n >= 6} if isinstance(t, dict) else set()
    def can_bring(self, item):
        """Can connect find a source? A belt carrying the item also needs room for a splitter. "flows": still supplied; "leftovers": remnants or chest stock only; "": no source."""
        if item in self.C.d["fluid_items"] or any(f["item"] == item and f["goes_out"] and (not f.get("destination_site") or f.get("destination_site") == "stock" and f.get("stock")) and "labs" not in f["connected_items"] for f in self.F.values()): return "flows"
        if not self.has_splitter(): return "splitter" if any(f["item"] == item and f["goes_out"] for f in self.F.values()) or self.taps(item, self.center_point()) else ""
        if any(f["item"] == item and f["goes_out"] for f in self.F.values()): return "flows"
        M = {}; item_remnants = []
        for t in self.taps(item, self.center_point()):
            z = t[0] // 32 * 32, t[1] // 32 * 32
            if z not in M:
                if len(M) == 12: break
                M[z] = self.map_layout((z[0] - 4, z[1] - 4, z[0] + 36, z[1] + 36))
            if any(self._same_one(t, u) for u in item_remnants): continue
            if self._tap(M[z], t, item) and self._pure(t, item):
                if self.flow_rate(t, item)[0] and not self.foreign_items(t, item): return "flows"
                item_remnants.append(t)
                if len(item_remnants) == 8: break
        return "leftovers" if item_remnants else ""
    def _wait_for(self, missing_now):
        """Missing items already produced by one of our factories. Waiting also works unless its unconnected output is full."""
        t = []
        for i in missing_now:
            F = [n for n, f in self.F.items() if f["item"] == i and f["site_kind"] == "factory" and {"power", *self.input_ports(f)} <= set(f["connected_items"])]
            if not F: continue
            full_ones = [n for n in F if not self.F[n].get("destination_site") and "labs" not in self.F[n]["connected_items"] and self._idle_one(n)]
            unoccupied = [n for n in F if n not in full_ones and not (self.F[n].get("destination_site") == "stock" and self._idle_one(n))]
            if unoccupied: pl = len(unoccupied) > 1; t.append(f". {', '.join(unoccupied)} {'make' if pl else 'makes'} {i}: waiting also works, because what piles up in {'their' if pl else 'its'} machines, chests and unconnected belts counts as stock")
            elif full_ones: pl = len(full_ones) > 1; t.append(f". {', '.join(full_ones)} {'make' if pl else 'makes'} {i}, but {'their unconnected output belts are' if pl else 'its unconnected output belt is'} full, so waiting will not add more: connect {i} to stock to store it in a chest")
        return "".join(t)
    def has_splitter(self):
        """Tapping a belt that already serves another destination requires a splitter, which is unavailable early on."""
        T = self.mod("craft_materials"); return any(self.C.d["craft_recipes"].get(s, {}).get("ok") or (T if isinstance(T, dict) else {}).get(s) for s in ("splitter", "fast-splitter", "express-splitter"))
    def no_splitter(self, item):
        return f"every belt with {item} already goes somewhere, and to branch it you need a splitter, not unlocked yet:{self._blocked('splitter')}. Until then, " + (f"place another mine of {item} and connect it" if item in self.C.d["raw_materials"] and item not in self.C.d["fluid_items"] and item not in (self.C.d.get("with_fluid") or {}) else f"build another factory of {item} and connect it") + ", or put it in by hand with feed"
    def source_points(self, items):
        """Nearest source for each item: a free output from one of our factories or a base belt."""
        c = self.center_point(); r = []
        for i in items:
            s = next((f["output_ports"][i] for f in self.F.values() if i in (f.get("output_ports") or ())), None)
            if s: r.append(tuple(s["c"])); continue
            f = next((f for f in self.F.values() if f["item"] == i and f["goes_out"] and (not f.get("destination_site") or f.get("destination_site") == "stock")), None)
            if f: r.append(tuple(f["goes_out"]["c"])); continue
            if i in self.C.d["fluid_items"]: continue
            t = self.taps(i, c)
            if t: r.append((t[0][0], t[0][1]))
        return r

    # --- single-purpose constructions: mines, power plants, and labs
    def _available_space(self, M):
        """Fast function to count occupied tiles in a rectangle using prefix sums."""
        x0, y0, x1, y1 = M.bounds; w, h = x1 - x0 + 1, y1 - y0 + 1
        def aggregate(C):
            A = [[0] * (w + 1) for _ in range(h + 1)]
            for y in range(h):
                f, a, b = 0, A[y], A[y + 1]
                for x in range(w): f += (x + x0, y + y0) in C; b[x + 1] = a[x + 1] + f
            def n(x, y, an, al):
                x -= x0; y -= y0
                if x < 0 or y < 0 or x + an > w or y + al > h: return 10 ** 6
                return A[y + al][x + an] - A[y][x + an] - A[y + al][x] + A[y][x]
            return n
        return aggregate

    def _gaps(self, item, V, action_pace, wanted_amount, layout_row):
        """Extra drills feeding an existing mining belt that carries the same ore. They use the rest of an occupied patch. Use only if more drills fit than in a new row (layout_row)."""
        L = {}      # tile -> mine that owns it
        for n, f in self.F.items():
            if f["site_kind"] != "mine" or f["item"] != item: continue
            for p in f["components"]:
                if p[0] in CROSSING: L[math.floor(p[1]), math.floor(p[2])] = n
            for x, y, _ in (self.F.get(f.get("destination_site") or "", {}).get("text_lines") or {}).get(item, ()): L.setdefault((x, y), n)
        ven = {(x, y): a for x, y, a in V}; L = {c: n for c, n in L.items() if any((c[0] + i, c[1] + j) in ven for i in range(-5, 6) for j in range(-5, 6))}
        if layout_row >= wanted_amount or not L: return None
        X, Y = [c[0] for c in L], [c[1] for c in L]; M = self.map_layout((min(X) - 6, min(Y) - 6, max(X) + 6, max(Y) + 6)); another_one = M.ore_resource - set(ven); T = "electric-mining-drill"; C = []
        for (x, y), n in L.items():
            for dx, dy, dr in ((0, -2, S), (0, 2, N), (-2, 0, E), (2, 0, O)):
                cx, cy = x + dx, y + dy; target_area = {(cx + i, cy + j) for i in range(-2, 3) for j in range(-2, 3)}
                if any((cx + i, cy + j) in M.occupied_tiles for i in (-1, 0, 1) for j in (-1, 0, 1)) or target_area & another_one: continue
                if (q := len(target_area & ven.keys())) >= 9: C.append((q, cx, cy, dr, n))
        placed_objects, used_item, carries_item = [], set(), Counter()
        while C and len(placed_objects) < wanted_amount:      # the drill that reaches the most unclaimed ore
            q, cx, cy, dr, n = max(C); z = {(cx + i, cy + j) for i in (-1, 0, 1) for j in (-1, 0, 1)}
            if self.F[n]["per_minute"] + (carries_item[n] + 1) * action_pace <= 900: placed_objects.append((cx, cy, dr, n)); used_item |= z; carries_item[n] += 1
            C = [c for c in C if c[1:] != (cx, cy, dr, n) and not {(c[1] + i, c[2] + j) for i in (-1, 0, 1) for j in (-1, 0, 1)} & used_item]
        if len(placed_objects) <= layout_row: return None
        ents = [{"name": T, "x": x + .5, "y": y + .5, "dir": dr} for x, y, dr, _ in placed_objects]; g = Counter(self.build_entities(ents)); t = []
        for n, k in carries_item.items():
            f = self.F[n]; its_own_items = [e for e, p in zip(ents, placed_objects) if p[3] == n]; f["components"] += self._item_list(its_own_items); f["per_minute"] += round(k * action_pace); a, b = f["area_box"], self._area_box_for(its_own_items); f["area_box"] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
            t.append(f"{k} at {n}" + (f", whose belt goes to {f['destination_site']}" if f.get("destination_site") else ""))
        self.save_game(); self.instant(); wrong_ones = ""
        for n in carries_item:
            if "power" not in self.F[n]["connected_items"] or not self.no_pole(n): continue
            try: g.update(self.lit_lamp(n)[1])
            except CannotDo as e: wrong_ones += f" WARNING: some of the new drills of {n} have no power: {e}."
        dist = math.dist((sum(x for x, _, _, _ in placed_objects) / len(placed_objects), sum(y for _, y, _, _ in placed_objects) / len(placed_objects)), self.center_point()); far_side = f" ({dist:.0f} tiles from the base)" if dist > 150 else ""
        return f"PLACED: no free row holds that many, so {len(placed_objects)} electric drills went into the gaps of the {item} patch{far_side}, dropping onto belts that already carry it: {'; '.join(t)}. Up to {len(placed_objects) * action_pace:.0f}/min more on those belts." + (f" That is what fits of the {wanted_amount * action_pace:.0f}/min needed." if len(placed_objects) < wanted_amount else "") + wrong_ones + self._distribution(item, V)[:-1] + ".", dict(g)
    def _distribution(self, item, V):
        """How much known ore remains, how much is already covered by drills, and whether there is another patch. Use this to decide what to do when another mine does not fit."""
        A = self.J('local o={} for _,e in pairs(game.surfaces.nauvis.find_entities_filtered{type="mining-drill",force="player"}) do local a=e.mining_area o[#o+1]={a.left_top.x,a.left_top.y,a.right_bottom.x,a.right_bottom.y} end rcon.print(helpers.table_to_json(o))') or []
        N = {(x, y): n for x, y, n in V}; already_now = {q for a, b, c, d in A for x in range(math.floor(a), math.ceil(c)) for y in range(math.floor(b), math.ceil(d)) if (q := (x, y)) in N}; ore_patches = []; missing_items = set(N)
        while missing_items:      # one patch: tiles less than 8 tiles apart
            pile = [missing_items.pop()]; ore_patch = list(pile)
            while pile: x, y = pile.pop(); c = {(x + i, y + j) for i in range(-8, 9) for j in range(-8, 9)} & missing_items; missing_items -= c; pile += c; ore_patch += c
            ore_patches.append(ore_patch)
        t = "; ".join(f"around ({sum(x for x, _ in v) // len(v)},{sum(y for _, y in v) // len(v)}) {sum(N[q] for q in v) / 1000:.0f}k left, {100 * sum(N[q] for q in v if q in already_now) // sum(N[q] for q in v)}% of it already within reach of drills that stand there" for v in sorted(ore_patches, key=len, reverse=True)[:4])
        extra_ones = "" if len(ore_patches) != 1 else (f" No other {item} patch is known: more would have to come from land that has not been explored yet, and a radar uncovers it." if next(iter(self._known([tuple(c // 32 for c in self.center_point())]).values()), 0) < 841 else f" No other {item} patch is known (all land within 450 tiles of the base is already explored).")
        return f" Known {item} patches: {t}." + extra_ones

    WELL_OPENING = {N: (1, -2), E: (2, 1), S: (-1, 2), O: (-2, -1)}      # pumpjack pipe output relative to its center
    def _wells(self, item, per_minute, target_area=None):
        """Pumpjacks on the nearest wells with room, joined by pipes into one network."""
        cx, cy = self.center_point(); bad_nearby, seen_items, V, safe_items = None, set(), [], []; best_option = None
        def place_entity(ents, placed_objects, red, skipped_items):
            g = self.build_entities(ents); r = sum(q[2] for q in placed_objects); sal = list(min(red, key=lambda q: abs(q[0] - cx) + abs(q[1] - cy)))
            n = self.new_one(site_kind="mine", item=item, per_minute=round(r), goes_out={"c": sal, "entity_kind": "pipe"}, area_box=self._area_box_for(ents), components=self._item_list(ents)); k = len(placed_objects)
            powered_already = self._already_powered(n)
            if powered_already: self.F[n]["connected_items"].append("power"); self.save_game()
            c = self.F[n]["area_box"]; dist = math.dist(((c[0] + c[2]) / 2, (c[1] + c[3]) / 2), (cx, cy)); far_side = f" ({dist:.0f} tiles from the base)" if dist > 150 else ""
            fewer_than = f" (fewer than the {per_minute:g}/min you asked: that is all the usable wells in this field)" if r < per_minute * .98 else ""
            is_outside = f" Left out {len(skipped_items)} well{'s' * (len(skipped_items) != 1)} that could not be joined by pipe." if skipped_items else ""
            return f"PLACED: {n} puts {k} {T}{'s' * (k != 1)} on {item} wells {self.where_at(n, target_area)}{far_side}, joined by pipe: up to {r:.0f}/min{', and it already has power' if powered_already else ' once powered'}{fewer_than}.{is_outside} Its pipe is at ({sal[0]},{sal[1]}); {'use connect' if powered_already else 'give it power and use connect'} to take {item} to a factory.", g
        for rad in (450,) if target_area else (450, 1000):
            filter_spec = "" if target_area else f",position={{{cx},{cy}}},radius={rad}"
            d = self.J('''local all_contents=remote.call("companero_ia","explored_terrain") local s,f=game.surfaces.nauvis,game.forces.player local it="%s" local rcat=nil
             for _,rp in pairs(prototypes.get_entity_filtered{{filter="type",type="resource"}}) do for _,q in pairs(rp.mineable_properties.products or {}) do if q.name==it then rcat=rp.resource_category end end end
             local p=prototypes.entity["pumpjack"] if not (p and p.resource_categories and rcat and p.resource_categories[rcat]) then p=nil for _,dp in pairs(prototypes.get_entity_filtered{{filter="type",type="mining-drill"}}) do if not dp.hidden and dp.resource_categories and rcat and dp.resource_categories[rcat] then p=dp break end end end
             local o={T=p and p.name or "",v={},n={}} local cats=p and p.resource_categories or {} local bon=1+f.mining_drill_productivity_bonus
             for _,e in pairs(s.find_entities_filtered{type={"unit-spawner","turret"},force="enemy",position={%d,%d},radius=%d}) do if all_contents or f.is_chunk_charted(s,{math.floor(e.position.x/32),math.floor(e.position.y/32)}) then o.n[#o.n+1]={e.position.x,e.position.y} end end
             for _,e in pairs(s.find_entities_filtered{type="resource"%s}) do local c={math.floor(e.position.x/32),math.floor(e.position.y/32)} if (all_contents or f.is_chunk_charted(s,c)) and cats[e.prototype.resource_category] then local m=e.prototype.mineable_properties local prod=0 for _,q in pairs(m.products or {}) do if q.name==it then prod=prod+(q.amount or ((q.amount_min or 0)+(q.amount_max or 0))/2)*(q.probability or 1) end end if prod>0 and not m.required_fluid and s.count_entities_filtered{type="mining-drill",position=e.position,radius=1.5,limit=1}==0 then local norm=e.prototype.normal_resource_amount or 1 local fac=norm>1 and (e.amount/norm) or 1 o.v[#o.v+1]={e.position.x,e.position.y,60*p.mining_speed/m.mining_time*prod*fac*bon} end end end
             rcon.print(helpers.table_to_json(o))''' % (item, cx, cy, rad + 50, filter_spec))
            if rad == 450:
                T = d.get("T") or ""
                if not T: raise CannotDo(f"no extractor in this game can pump {item}")
                R = self.C.d["craft_recipes"].get(T, {}); mat = self.mod("craft_materials"); mat = mat if isinstance(mat, dict) else {}
                if not R.get("ok") and mat.get(T, 0) < 1: raise CannotDo(f"{T} is not researched yet" + self._blocked(T))
            V = d["v"] if isinstance(d.get("v"), list) else []; enemy_nests = d["n"] if isinstance(d.get("n"), list) else []
            if target_area: enemy_nests = [e[:2] for e in self._enemies(seen_only=False)]
            safe_items = [w for w in V if all(math.hypot(w[0] - a, w[1] - b) >= 40 for a, b in enemy_nests)]
            well_box = lambda w: self._area_box_for([{"x": w[0], "y": w[1]}])
            if target_area: safe_items = [w for w in safe_items if target_area.allows(well_box(w)) and all(box_distance(e, well_box(w)) >= 40 for e in enemy_nests)]
            field_names, still_remaining = [], list(safe_items)
            while still_remaining:
                pile = [still_remaining.pop()]; resource_field = list(pile)
                while pile:
                    a = pile.pop(); vec = [w for w in still_remaining if math.hypot(w[0] - a[0], w[1] - a[1]) <= 40]
                    for w in vec: still_remaining.remove(w)
                    pile += vec; resource_field += vec
                field_names.append(resource_field)
            field_names.sort(key=lambda c: min(math.hypot(w[0] - cx, w[1] - cy) for w in c))
            for resource_field in field_names:
                key_name = frozenset((w[0], w[1]) for w in resource_field)
                if key_name in seen_items: continue
                seen_items.add(key_name)
                M = self.map_layout(self._area_box(*[(math.floor(w[0]), math.floor(w[1])) for w in resource_field], m=35)); M.occupied_tiles |= M.port_numbers - set(M.pipe_entities)
                if target_area: self._protect_area(M, enemy_nests)
                connection_opening = lambda w, dr: (math.floor(w[0]) + self.WELL_OPENING[dr][0], math.floor(w[1]) + self.WELL_OPENING[dr][1])
                opening_is_free = lambda b, extra=(): b not in M.occupied_tiles and b not in extra and M.is_inside(b) and not any(M.pipe_entities.get((b[0] + a, b[1] + c), item) != item for a, c in STEP_DELTA.values())
                footprint = lambda w: {(math.floor(w[0]) + i, math.floor(w[1]) + j) for i in (-1, 0, 1) for j in (-1, 0, 1)}
                usable_items = [w for w in sorted(resource_field, key=lambda w: (*target_area.sort_order(well_box(w)), -w[2]) if target_area else -w[2]) if not (footprint(w) & M.occupied_tiles) and any(opening_is_free(connection_opening(w, dr)) for dr in self.WELL_OPENING)]
                if not usable_items: continue
                sel, tot, ground_area = [], 0.0, set()
                for w in usable_items:
                    h = footprint(w)
                    if h & ground_area or not all(any(opening_is_free(connection_opening(u, dr), ground_area | h) for dr in self.WELL_OPENING) for u in (*sel, w)): continue
                    sel.append(w); ground_area |= h; tot += w[2]
                    if tot >= per_minute: break
                M.occupied_tiles |= ground_area; w0 = sel[0]
                ops0 = [(dr, b) for dr in self.WELL_OPENING if opening_is_free(b := connection_opening(w0, dr))]
                if not ops0: continue
                goal_point0 = (lambda b: min(abs(b[0] - math.floor(w[0])) + abs(b[1] - math.floor(w[1])) for w in sel[1:])) if len(sel) > 1 else (lambda b: abs(b[0] - cx) + abs(b[1] - cy))
                d0, b0 = min(ops0, key=lambda q: (goal_point0(q[1]), abs(q[1][0] - cx) + abs(q[1][1] - cy)))
                M.pipe_entities[b0] = item; M.occupied_tiles.add(b0); red = {b0}; pipe_entities = [{"name": "pipe", "x": b0[0] + .5, "y": b0[1] + .5, "dir": 0}]; placed_objects = [(w0[0], w0[1], w0[2], d0, b0)]; outstanding_items = list(sel[1:]); skipped_items = []
                while outstanding_items:
                    w = min(outstanding_items, key=lambda w: min(abs(math.floor(w[0]) - q[0]) + abs(math.floor(w[1]) - q[1]) for q in red)); outstanding_items.remove(w)
                    ops = [(dr, b) for dr in self.WELL_OPENING if (b := connection_opening(w, dr)) in red or opening_is_free(b)]
                    ops.sort(key=lambda q: (q[1] not in red, min(abs(q[1][0] - r[0]) + abs(q[1][1] - r[1]) for r in red)))
                    for dr, b in ops:
                        if b in red: placed_objects.append((w[0], w[1], w[2], dr, b)); break
                        snap = (len(M.ents), set(M.occupied_tiles), dict(M.pipe_entities), set(M.underground_pipe)); M.pipe_entities[b] = item; M.occupied_tiles.add(b)
                        try: M.fluid_pipe(item, {b}, red, item)
                        except CannotJoin: del M.ents[snap[0]:]; M.occupied_tiles, M.pipe_entities, M.underground_pipe = snap[1], snap[2], snap[3]; continue
                        pipe_entities.append({"name": "pipe", "x": b[0] + .5, "y": b[1] + .5, "dir": 0}); red.add(b)
                        red.update((math.floor(e["x"]), math.floor(e["y"])) for e in M.ents[snap[0]:] if e["name"] == "pipe")
                        placed_objects.append((w[0], w[1], w[2], dr, b)); break
                    else: skipped_items.append(w)
                ents = [{"name": T, "x": wx, "y": wy, "dir": dr} for wx, wy, _, dr, _ in placed_objects] + pipe_entities + M.ents
                if not target_area: return place_entity(ents, placed_objects, red, skipped_items)
                c = self._area_box_for(ents)
                if target_area.allows(c) and all(box_distance(e, c) >= 40 for e in enemy_nests):
                    sort_order = target_area.sort_order(c)
                    if not best_option or sort_order < best_option[0]: best_option = sort_order, ents, placed_objects, red, skipped_items
            if rad == 450 and V: bad_nearby = "enemy_nest" if not safe_items else "location"
        if target_area:
            target_area.check_result(best_option[0][0] if best_option else None, 250)
            return place_entity(*best_option[1:])
        wrong_ones = bad_nearby or ("nothing_found" if not V else "enemy_nest" if not safe_items else "location")
        if wrong_ones == "nothing_found": raise CannotDo(f"no free {item} wells seen in the explored map")
        if wrong_ones == "enemy_nest": raise CannotDo(f"the free {item} wells that are known are less than 40 tiles from an enemy nest: pumpjacks there would be attacked at once")
        raise CannotDo(f"no free ground over the known {item} wells: other buildings or obstacles are in the way")

    def mine_site(self, item, per_minute, target_area=None):
        """Electric mining drills on both sides of a belt over the nearest ore patch with room."""
        T = "electric-mining-drill"; R = self.C.d["craft_recipes"].get(T, {})
        if item == "water": raise CannotDo("water is a fluid, not an ore that electric drills can mine. connect brings water automatically from the nearest shore with an offshore pump when a factory needs it")
        if item in self.C.d["fluid_items"] and item in self.C.d["raw_materials"]: return self._wells(item, per_minute, target_area) if target_area else self._wells(item, per_minute)
        if (req := (self.C.d.get("with_fluid") or {}).get(item)): raise CannotDo(f"{item} needs {req} piped into the drills, and mine only places dry electric drills. No tool sets up fluid mining: the player has to place those drills and supply {req}" + (f" (or connect can take {item} from an existing belt of the base)" if item in self.carry_items() else ""))
        if item not in self.C.d["raw_materials"] or item in self.C.d["fluid_items"]: raise CannotDo(f"{item} is not an ore that drills can mine" + ("; use requirements and build to make it in a factory" if self.C.craft_recipes(item) else ""))
        if not R.get("ok") and self.mod("craft_materials").get(T, 0) < 2: raise CannotDo(f"{T} is not researched yet; gather by hand meanwhile")
        cx, cy = self.center_point()
        CARRIED_ITEMS = {"transport-belt": 900, "fast-transport-belt": 1800, "express-transport-belt": 2700}; available_belts = sorted(self.affordable_belts(), key=CARRIED_ITEMS.get) if per_minute > 900 else ["transport-belt"]
        conveyor_belt = next((c for c in available_belts if CARRIED_ITEMS[c] >= per_minute), available_belts[-1]); upper_cap = CARRIED_ITEMS[conveyor_belt]      # use the slowest belt that can handle the output, within budget
        seen_items, best_option, bad_nearby, V, d, wanted_amount, join_items, adjacent_to, low_amount = {}, None, None, [], None, 1, False, False, None
        for rad in (450,) if target_area else (450, 1000):
            filter_spec = "" if target_area else f",position={{{cx},{cy}}},radius={rad}"
            d = self.J('''local all_contents=remote.call("companero_ia","explored_terrain") local s,f=game.surfaces.nauvis,game.forces.player local it="%s" local o={v={},x={},n={},r=0} for _,e in pairs(s.find_entities_filtered{type={"unit-spawner","turret"},force="enemy",position={%d,%d},radius=%d}) do if all_contents or f.is_chunk_charted(s,{math.floor(e.position.x/32),math.floor(e.position.y/32)}) then o.n[#o.n+1]={e.position.x,e.position.y} end end local p=prototypes.entity["electric-mining-drill"] local mt=1
             for _,e in pairs(s.find_entities_filtered{type="resource"%s}) do local c={math.floor(e.position.x/32),math.floor(e.position.y/32)} if (all_contents or f.is_chunk_charted(s,c)) then local m=e.prototype.mineable_properties local es=false for _,q in pairs(m.products or {}) do if q.name==it then es=true end end
              if es and not m.required_fluid then mt=m.mining_time o.v[#o.v+1]={math.floor(e.position.x),math.floor(e.position.y),e.amount} elseif %s then o.x[#o.x+1]={math.floor(e.position.x),math.floor(e.position.y)} end end end
             o.r=60*p.mining_speed/mt*(1+f.mining_drill_productivity_bonus) rcon.print(helpers.table_to_json(o))''' % (item, cx, cy, rad + 50, filter_spec, str(not target_area).lower()))
            enemy_nests = d["n"] if isinstance(d["n"], list) else []; adjacent_to = False
            if target_area: enemy_nests = [e[:2] for e in self._enemies(seen_only=False)]; dry_site = {(x, y) for x, y, _ in d["v"] or []}
            V = [v for v in (d["v"] or []) if v[2] >= 100]
            if not V: continue
            wanted_amount = max(1, math.ceil(min(per_minute, upper_cap) / d["r"])); G = {}
            join_items = conveyor_belt not in self.no_crossing() and wanted_amount > 2      # underground belts let drills sit adjacent and poles go in the same line over the buried segments
            for x, y, n in V: G.setdefault((x // 60, y // 60), set()).add((x, y))
            X = {tuple(c) for c in d["x"] or []}; all_contents = {(x, y) for x, y, _ in V}
            def border_tile(g): x, y = g[0] * 60, g[1] * 60; return box_distance(target_area.map_point, (x - 7, y - 7, x + 114, y + 114))
            cands = [g for g in sorted(G, key=border_tile if target_area else lambda g: math.hypot(g[0] * 60 + 30 - cx, g[1] * 60 + 30 - cy)) if len(G[g]) > seen_items.get(g, 0) and (len(G[g]) >= 9 or sum((x, y) in all_contents for x in range(g[0] * 60 - 5, g[0] * 60 + 66) for y in range(g[1] * 60 - 5, g[1] * 60 + 66)) >= 9)]
            for g in cands if target_area else cands[:8 if rad == 450 else 14]:
                if target_area and best_option and border_tile(g) > (best_option[0][1] if best_option[0][0] == 0 else max(250, best_option[0][1])): break
                seen_items[g] = len(G[g])
                c = (g[0] * 60 - 20, g[1] * 60 - 20, g[0] * 60 + 110, g[1] * 60 + 110); M = self.map_layout(c); s = self._available_space(M)
                if target_area: M.occupied_tiles |= self._unseen(c); X = M.ore_resource - dry_site
                normal = s(M.occupied_tiles), s(all_contents), s(X)
                en_c = [(a, b) for a, b in enemy_nests if c[0] - 45 <= a <= c[2] + 45 and c[1] - 45 <= b <= c[3] + 45] if target_area else enemy_nests
                for on_foot in (False, True):      # rows run west to east, or north to south if more drills fit: swap x and y
                  if not target_area and best_option and best_option[0][0] >= wanted_amount: break
                  occupied_tiles, ore_patch, another_one = [(lambda x, y, w=1, h=1, f=f: f(y, x, h, w)) for f in normal] if on_foot else normal; g0, g1, c0, c1 = (g[1], g[0], cy, cx) if on_foot else (g[0], g[1], cx, cy); nearby_location = [(b, a) for a, b in en_c] if on_foot else en_c
                  for y in range(g1 * 60 - 3, g1 * 60 + 63):
                    for x0 in range(g0 * 60 - 3, g0 * 60 + 60):
                        D = []; i = 0
                        while len(D) < wanted_amount and i < 24:
                            x = x0 + i * 3 if join_items else x0 + i * 7 // 2 if i % 2 == 0 else x0 + (i // 2) * 7 + 3; k = 0
                            for yy, dr in ((y - 3, S), (y + 1, N)):
                                if len(D) < wanted_amount and not occupied_tiles(x, yy, 3, 3) and ore_patch(x - 1, yy - 1, 5, 5) >= 9 and not another_one(x - 1, yy - 1, 5, 5): D.append((x, yy, dr)); k += 1
                            if not k: break
                            i += 1
                        while D:      # shorten the row if the belt or poles hit an obstacle
                            fin = max(q[0] for q in D) + 6
                            if not occupied_tiles(x0 - 1, y, fin - x0 + 4, 1) and not (on_foot and occupied_tiles(fin, y, 1, 4)) if join_items else not occupied_tiles(x0, y, fin - x0 + 3, 1) and not (on_foot and occupied_tiles(fin, y, 1, 4)) and not any(occupied_tiles(x0 + j, y - 1, 1, 1) for j in range(-1, fin - x0, 7)): break
                            D = [q for q in D if q[0] < fin - 6]
                        if not D: continue
                        if not target_area and any(math.hypot(max(x0 - a, 0, a - fin), y - b) < 40 for a, b in nearby_location): adjacent_to = True; continue      # keep away from nests, as with other constructions
                        while D:
                            n = (min(len(D), wanted_amount), occupied_tiles(x0, y - 4, fin - 3 - x0, 1) + occupied_tiles(x0, y + 4, fin - 3 - x0, 1) if join_items else 0, -(fin - x0), -abs(x0 - c0) - abs(y - c1))
                            if target_area:
                                y0 = y - (4 if any(yy < y for _, yy, _ in D) else 2 if join_items else 3); y1 = y + (5 if any(yy > y for _, yy, _ in D) else 3)
                                area_box = (y0, x0 - 3, y1, fin + 3) if on_foot else (x0 - 3, y0, fin + 3, y1)
                                if not target_area.allows(area_box) or any(box_distance(e, area_box) < 40 for e in en_c):
                                    D = [q for q in D if q[0] < fin - 6]; fin = max(q[0] for q in D) + 6 if D else 0; continue
                                dist, center_point = target_area.sort_order(area_box); n = (int(len(D) < wanted_amount or dist > 250), dist, -len(D), center_point, -n[1], -n[2])
                            if best_option and (n >= best_option[0] if target_area else n <= best_option[0]): break
                            cap_pipe_end = {(a, b) for x, yy, _ in D for a in range(x, x + 3) for b in range(yy, yy + 3)} | {(x, y) for x in range(x0, fin + 1)} | ({(x0 - 1, y)} if join_items else {(x0 + j, y - 1) for j in range(-1, fin - x0, 7) if x0 + j <= fin - 2})
                            if not (on_foot and occupied_tiles(fin, y, 1, 4)) and M.goes_out((y, fin) if on_foot else (fin, y), E, conveyor_belt, {(b, a) for a, b in cap_pipe_end} if on_foot else cap_pipe_end): best_option = (n, D, x0, y, fin, on_foot); break
                            D = [q for q in D if q[0] < fin - 6]; fin = max(q[0] for q in D) + 6 if D else 0
                if not target_area and best_option and best_option[0][0] >= wanted_amount: break
            if target_area: break
            found_ones = best_option[0][0] if best_option else 0; half_width = math.ceil(wanted_amount / 2)
            if rad == 450 and found_ones < half_width:      # if fewer than half fit nearby, look for a farther patch before building a single-drill mine
                if (h := self._gaps(item, V, d["r"], wanted_amount, half_width - 1)): return h
                low_amount = best_option; bad_nearby = "" if best_option else "enemy_nest" if adjacent_to else "location"; continue
            if low_amount and found_ones < half_width: best_option = low_amount; found_ones = low_amount[0][0]
            if (h := self._gaps(item, V, d["r"], wanted_amount, found_ones)): return h
            if best_option: break
        if target_area: target_area.check_result(best_option[0][1] if best_option else None, 250)
        if not V: raise CannotDo(f"no {item} seen in the explored map")
        if not best_option:
            if (bad_nearby or ("enemy_nest" if adjacent_to else "location")) == "enemy_nest": raise CannotDo(f"the free {item} ore that is known is less than 40 tiles from an enemy nest: a mine there would be attacked at once")
            raise CannotDo(f"no free row over the {item} ore: other buildings are in the way or it is mixed with another ore." + self._distribution(item, V)[:-1])
        _, D, x0, y, fin, on_foot = best_option; latest = max(q[0] for q in D) + 3
        ents = [{"name": T, "x": x + 1.5, "y": yy + 1.5, "dir": dr} for x, yy, dr in D] + [{"name": conveyor_belt, "x": x + .5, "y": y + .5, "dir": E} for x in range(x0, fin + 1)] + [{"name": "small-electric-pole", "x": x0 + j + .5, "y": y - .5, "dir": 0} for j in range(-1, fin - x0, 7) if x0 + j <= latest + 1]
        if join_items:
            U = conveyor_belt.replace("transport-belt", "underground-belt"); K = (latest - x0) // 3; H = range(4, 3 * K, 6)      # the second drill of each pair unloads onto the underground entrance; after two buried tiles, the next unloads onto the exit
            route_line = {x: (conveyor_belt, None) for x in range(x0, fin + 1)}
            for h in H: route_line[x0 + h] = (U, "input"); route_line[x0 + h + 3] = (U, "output"); route_line.pop(x0 + h + 1); route_line.pop(x0 + h + 2)
            ents = [e for e in ents if e["name"] == T] + [{"name": a, "x": x + .5, "y": y + .5, "dir": E, **({"connection_opening": b} if b else {})} for x, (a, b) in sorted(route_line.items())] + [{"name": "small-electric-pole", "x": x0 + h + .5, "y": y + .5, "dir": 0} for h in (-1, *(h + 1 for h in H))]
        sal = [fin, y]
        if on_foot:      # rotate the whole layout and turn the last belt east, the standard output direction
            for e in ents: e["x"], e["y"] = e["y"], e["x"]; e["dir"] = {S: E, N: O, E: S}[e["dir"]] if e["name"] != "small-electric-pole" else 0
            sal = [y, fin]; next(e for e in ents if e["name"] == conveyor_belt and (e["x"], e["y"]) == (y + .5, fin + .5))["dir"] = E
        g = self.build_entities(ents); r = sum(min(upper_cap / 2, sum(q[2] == k for q in D) * d["r"]) for k in (S, N)); n = self.new_one(site_kind="mine", item=item, per_minute=round(r), goes_out={"c": sal, "entity_kind": conveyor_belt}, area_box=self._area_box_for(ents), components=self._item_list(ents))
        powered_already = self._already_powered(n)
        if powered_already: self.F[n]["connected_items"].append("power"); self.save_game()
        c = self.F[n]["area_box"]; dist = math.dist(((c[0] + c[2]) / 2, (c[1] + c[3]) / 2), (cx, cy)); far_side = f" ({dist:.0f} tiles from the base{'' if dist <= 450 or not bad_nearby and not low_amount else ', because there is no room for a mine of that size nearer; train is an alternative to a belt that long'})" if dist > 150 else ""
        return f"PLACED: {n} is a mine of {item} with {len(D)} electric drills {self.where_at(n, target_area)}{far_side}: up to {r:.0f}/min{', and it already has power' if powered_already else ' once it has power'}" + (f" (fewer than the {per_minute:g}/min you asked: that is what fits in the best free row or belt; call mine again to add another row, if there is room)" if r < per_minute * .98 else "") + ("" if r >= per_minute * .98 else "." + self._distribution(item, V)[:-1]) + f". Its belt ends at ({sal[0]},{sal[1]}); use connect to take the {item} to a factory. {self.reserve_text(next(iter(self.reserves().get(n, {}).values()), []))}.", g

    def _unseen(self, area_box):
        """Tiles in area_box that fall in unexplored chunks."""
        x0, y0, x1, y1 = area_box
        nc = self.J('local all_contents=remote.call("companero_ia","explored_terrain") local s,f=game.surfaces.nauvis,game.forces.player local o={} for a=%d,%d do for b=%d,%d do local c={a,b} if not (f.is_chunk_charted(s,c) or (all_contents and s.is_chunk_generated(c))) then o[#o+1]={a,b} end end end rcon.print(helpers.table_to_json(o))' % (x0 // 32, x1 // 32, y0 // 32, y1 // 32))
        return {(x, y) for a, b in (nc if isinstance(nc, list) else ()) for x in range(max(x0, a * 32), min(x1 + 1, a * 32 + 32)) for y in range(max(y0, b * 32), min(y1 + 1, b * 32 + 32))}
    def _protect_area(self, M, enemy_nests, ore_resource=False):
        x0, y0, x1, y1 = M.bounds; wrong_ones = self._unseen(M.bounds)
        if ore_resource: wrong_ones |= M.ore_resource
        for a, b in enemy_nests:
            wrong_ones.update((x, y) for x in range(max(x0, math.floor(a - 40)), min(x1, math.ceil(a + 40)) + 1) for y in range(max(y0, math.floor(b - 40)), min(y1, math.ceil(b + 40)) + 1) if box_distance((a, b), (x, y, x + 1, y + 1)) < 40)
        M.fixed_value |= wrong_ones; M.occupied_tiles |= wrong_ones
    def _pumps_at(self, nearby_location, r1, r0=0, lim=12, path_step=14, run_all=False):
        """Safe shores with room for an offshore pump in the ring (r0, r1]: ([[x, y, dir, [zx, zy]]], shores near nests)."""
        r = self.J('''local all_contents=remote.call("companero_ia","explored_terrain") local s,f=game.surfaces.nauvis,game.forces.player local cx,cy,r0,r1,lim,path_step=%d,%d,%d,%d,%d,%d local run_all=%s
         local en={} for _,e in pairs(s.find_entities_filtered{type={"unit-spawner","turret"},force="enemy",position={cx,cy},radius=r1+50}) do if all_contents or f.is_chunk_charted(s,{math.floor(e.position.x/32),math.floor(e.position.y/32)}) then en[#en+1]={e.position.x,e.position.y} end end
         local function vis(x,y) local c={math.floor(x/32),math.floor(y/32)} return f.is_chunk_charted(s,c) or (all_contents and s.is_chunk_generated(c)) end
         local function seg(x,y) if run_all then return s.count_entities_filtered{type={"unit-spawner","turret"},force="enemy",position={x,y},radius=40,limit=1}==0 end for _,q in pairs(en) do if (x-q[1])^2+(y-q[2])^2<1600 then return false end end return true end
         local b,r02={},r0*r0
         local function shoreline(l) local w={} for _,t in ipairs(l) do w[t.position.x..","..t.position.y]=true end
          for _,t in ipairs(l) do local tx,ty=t.position.x,t.position.y local d2=(tx-cx)^2+(ty-cy)^2 if (r0==0 or d2>r02) and vis(tx,ty) and (not w[(tx+1)..","..ty] or not w[(tx-1)..","..ty] or not w[tx..","..(ty+1)] or not w[tx..","..(ty-1)]) then b[#b+1]={tx,ty,d2} end end end
         if run_all then
          for c in s.get_chunks() do if all_contents or f.is_chunk_charted(s,{c.x,c.y}) then local x,y=c.x*32,c.y*32 shoreline(s.find_tiles_filtered{area={{x,y},{x+32,y+32}},collision_mask="water_tile"}) end end
         else shoreline(s.find_tiles_filtered{position={cx,cy},radius=r1,collision_mask="water_tile"}) end
         table.sort(b,function(a,c) return a[3]<c[3] end) local o,ni,layout_grid={},{},{}
         local function grid_cell(x,y) return x..","..y end
         for _,t in ipairs(b) do if not run_all and #o>=lim then break end local x,y=t[1]+.5,t[2]+.5 local far_side=true if not run_all then for _,q in pairs(o) do if math.abs(q[1]-x)+math.abs(q[2]-y)<path_step then far_side=false break end end end
          if run_all then for i=-1,1 do for j=-1,1 do for _,q in pairs(layout_grid[grid_cell(math.floor(x/path_step)+i,math.floor(y/path_step)+j)] or {}) do if math.abs(q[1]-x)+math.abs(q[2]-y)<path_step then far_side=false break end end end end end
          if far_side then local bad_neighbor=false for _,q in pairs{{0,1},{-1,0},{0,-1},{1,0}} do local p={x+q[1],y+q[2]}
           if far_side and vis(p[1],p[2]) and not s.get_tile(p[1],p[2]).collides_with("water_tile") then
            if not seg(p[1],p[2]) then bad_neighbor=true else for d=0,12,4 do
             if far_side and s.can_place_entity{name="offshore-pump",position=p,direction=d,force=f,build_check_type=defines.build_check_type.manual_ghost,forced=true} and s.count_entities_filtered{position=p,radius=.9,type="cliff",limit=1}==0 then
              local e=s.create_entity{name="offshore-pump",position=p,direction=d,force=f} if e then local k=e.get_fluid_box_pipe_connections(1)[1] if k then local c=k.target_position
               if vis(c.x,c.y) and s.can_place_entity{name="pipe",position=c,force=f,build_check_type=defines.build_check_type.manual_ghost,forced=true} and s.count_entities_filtered{position=c,radius=.6,type="cliff",limit=1}==0 then far_side=false o[#o+1]={e.position.x,e.position.y,d,{math.floor(c.x),math.floor(c.y)}} if run_all then local k=grid_cell(math.floor(o[#o][1]/path_step),math.floor(o[#o][2]/path_step)) layout_grid[k]=layout_grid[k] or {} table.insert(layout_grid[k],o[#o]) end end end e.destroy() end end end end end end
           if far_side and bad_neighbor and #ni<10 then local ok=true for _,q in pairs(ni) do if math.abs(q[1]-x)+math.abs(q[2]-y)<path_step then ok=false break end end if ok then ni[#ni+1]={x,y} end end end end
         rcon.print(helpers.table_to_json{o=o,enemy_nest=#ni})''' % (int(nearby_location[0]), int(nearby_location[1]), r0, r1, lim, path_step, str(run_all).lower()))
        return (r["o"] if isinstance(r, dict) and isinstance(r.get("o"), list) else []), (r.get("enemy_nest", 0) if isinstance(r, dict) else 0)
    def _water_pipe(self, sh, c, build_site, bbox_dest, upper_cap, M=None, limit_value=15000):
        """Offshore pump at sh with a pipeline to c, split by pumps if it exceeds ceiling. Returns (entities, pump count, blocked)."""
        sx, sy, sd, z = sh; z = tuple(z)
        if M is None:
            bx = self._area_box(z, c, (bbox_dest[0], bbox_dest[1]), (bbox_dest[2], bbox_dest[3]), m=30)
            M = self.map_layout(bx); M.occupied_tiles |= self._unseen(bx)
        M2 = PlacementMap.__new__(PlacementMap)
        M2.__dict__ = {**M.__dict__, "ents": [], "occupied_tiles": set(M.occupied_tiles) | (M.port_numbers - set(M.pipe_entities)), "pipe_entities": {k: ("water_old" if v == "water" else v) for k, v in M.pipe_entities.items()}, "underground_pipe": set(M.underground_pipe)}
        for e in build_site: M2.occupied_tiles.update(self._occupies(e))
        M2.occupied_tiles |= {(math.floor(e["x"]), math.floor(e["y"]) - 3) for e in build_site if e["name"] == "steam-engine"}
        M2.occupied_tiles |= {(c[0] - i, c[1] + 2) for i in range(2, 6)}      # keep the space in front of the coal belt clear
        if z != c and (z in M2.occupied_tiles or any((v := M2.pipe_entities.get((z[0] + ax, z[1] + ay))) is not None and v != "water_old" for ax, ay in STEP_DELTA.values())): return None, 0, True
        bbox_ori = (min(math.floor(sx), z[0]), min(math.floor(sy), z[1]), max(math.floor(sx) + 1, z[0] + 1), max(math.floor(sy) + 1, z[1] + 1))
        for ax, ay in STEP_DELTA.values():
            nb = (z[0] + ax, z[1] + ay)
            if M2.pipe_entities.get(nb) == "water_old": bbox_ori = self._join_boxes(bbox_ori, self._network_box(nb))
        if z == c:
            if self._extend_box(self._join_boxes(bbox_ori, bbox_dest)) <= upper_cap: return [{"name": "offshore-pump", "x": sx, "y": sy, "dir": sd}], 0, False
            return None, 0, False
        M2.occupied_tiles |= {(math.floor(sx), math.floor(sy))} - {z}; M2.pipe_entities[z] = M2.pipe_entities[c] = "water"; M2.occupied_tiles.add(z)
        full0, pipe_entities0 = set(M2.occupied_tiles), dict(M2.pipe_entities)
        try: M2.fluid_pipe("water", {z}, {c}, "water", limit_value=limit_value)
        except CannotJoin: return None, 0, getattr(M2, "plan_steps", limit_value) < 250
        ents_t, nb = self._split_pipe(M2, M2.route_trace, "water", full0, pipe_entities0, bbox_ori, bbox_dest, upper_cap)
        return [{"name": "offshore-pump", "x": sx, "y": sy, "dir": sd}, {"name": "pipe", "x": z[0] + .5, "y": z[1] + .5, "dir": 0}] + ents_t, nb, False
    def _pumps(self, nearby_location):
        """Shore positions for an offshore pump: [x, y, direction, pipe tile], nearest first."""
        for search_radius in (70, 160, 320):
            t = self.J('''local all_contents=remote.call("companero_ia","explored_terrain") local s,f=game.surfaces.nauvis,game.forces.player local cx,cy=%d,%d local l=s.find_tiles_filtered{position={cx,cy},radius=%d,collision_mask="water_tile"} table.sort(l,function(a,b) return (a.position.x-cx)^2+(a.position.y-cy)^2<(b.position.x-cx)^2+(b.position.y-cy)^2 end) local o={}
             for _,t in ipairs(l) do if #o>=10 then break end local x,y=t.position.x+.5,t.position.y+.5 local far_side=true for _,q in pairs(o) do if math.abs(q[1]-x)+math.abs(q[2]-y)<14 then far_side=false end end
              if far_side and (all_contents or f.is_chunk_charted(s,{math.floor(x/32),math.floor(y/32)})) then for _,q in pairs{{0,1},{-1,0},{0,-1},{1,0}} do for d=0,12,4 do local p={x+q[1],y+q[2]}
               if far_side and not s.get_tile(p[1],p[2]).collides_with("water_tile") and s.can_place_entity{name="offshore-pump",position=p,direction=d,force=f,build_check_type=defines.build_check_type.manual} then
                local e=s.create_entity{name="offshore-pump",position=p,direction=d,force=f} if e then local k=e.get_fluid_box_pipe_connections(1)[1] if k then local c=k.target_position if s.can_place_entity{name="pipe",position=c,force=f} then far_side=false o[#o+1]={e.position.x,e.position.y,d,{math.floor(c.x),math.floor(c.y)}} end end e.destroy() end end end end end end
             rcon.print(helpers.table_to_json(o))''' % (*nearby_location, search_radius))
            if isinstance(t, list) and t: return t
        raise CannotDo("no shore for a water pump in the explored map near there")
    def _water(self, c, build_site=()):
        """New offshore pump and pipe to tile c, where there is or will be a pipe."""
        for x, y, d, z in self._pumps(c):
            z = tuple(z); M = self.map_layout(self._area_box(c, z, m=30)); M.occupied_tiles |= M.port_numbers - set(M.pipe_entities)
            for e in build_site: M.add_piece(dict(e), self._occupies(e))
            # a water pipe at the free steam port mixes water with steam and blocks the whole pipeline
            M.occupied_tiles |= {(math.floor(e["x"]), math.floor(e["y"]) - 3) for e in build_site if e["name"] == "steam-engine"}
            n0 = len(M.ents)
            if z in M.occupied_tiles: continue
            M.occupied_tiles |= {(math.floor(x) + i, math.floor(y) + j) for i in (-1, 0, 1) for j in (-1, 0, 1)} - {z}; M.pipe_entities[z] = M.pipe_entities[c] = "water"; M.occupied_tiles.add(z)
            try: M.fluid_pipe("water", {z}, {c}, "water")
            except CannotJoin: continue
            return [{"name": "offshore-pump", "x": x, "y": y, "dir": d}, {"name": "pipe", "x": z[0] + .5, "y": z[1] + .5, "dir": 0}] + M.ents[n0:]
        raise CannotDo("no free path for a water pipe from the shore")
    TAM = {"boiler": (3, 2), "steam-engine": (3, 5), "lab": (3, 3), "electric-mining-drill": (3, 3), "pumpjack": (3, 3)}
    def _occupies(self, e):
        w, h = self.TAM.get(e["name"], (1, 1)); return [(math.floor(e["x"] - w / 2 + a + 1e-6), math.floor(e["y"] - h / 2 + b + 1e-6)) for a in range(w) for b in range(h)]

    def _solar(self, mw, build_area=None):
        """Solar farm averaging at least mw (0.042 MW/panel), with accumulators (0.84/panel) if affordable."""
        R = self.C.d["craft_recipes"]; T = self.mod("craft_materials"); T = T if isinstance(T, dict) else {}
        panel_count = max(1, math.ceil(mw / 0.042 - 1e-9)); panel_columns = math.ceil(panel_count / 4)
        if not R.get("solar-panel", {}).get("ok") and T.get("solar-panel", 0) < 1:
            raise CannotDo("solar-panel is not researched yet" + self._blocked("solar-panel"))
        desired_accumulator_count = math.ceil(panel_count * 0.84 - 1e-9); desired_accumulator_columns = math.ceil(desired_accumulator_count / 6)
        p0 = self.power_pole(); pole_entities = [p0] + [p for p in POWER_POLES if p[0] != p0[0] and (T.get(p[0], 0) > 0 or R.get(p[0], {}).get("ok"))]
        power_pole_name, accumulator_count, no_accumulators, power_error = None, 0, "", None
        for nom, cable, target_area in pole_entities:
            if cable < 7 or target_area < 2.5: continue
            try: self.pay_cost({"solar-panel": panel_count, "accumulator": desired_accumulator_count, nom: panel_columns + desired_accumulator_columns}); power_pole_name, accumulator_count = nom, desired_accumulator_count; break
            except CannotDo:
                try:
                    self.pay_cost({"solar-panel": panel_count, nom: panel_columns}); power_pole_name, accumulator_count = nom, 0
                    no_accumulators = "accumulator is not researched" if not R.get("accumulator", {}).get("ok") and T.get("accumulator", 0) < desired_accumulator_count else "not enough materials or hand-crafting time for accumulators"
                    break
                except CannotDo as ep: power_error = power_error or ep
        if not power_pole_name:
            missing_panels = max(0, panel_count - T.get("solar-panel", 0))
            prefix_text = f"need {panel_count} solar-panel for {mw:g} MW average (have {T.get('solar-panel', 0)}, missing {missing_panels}): " if missing_panels else ""
            raise CannotDo(prefix_text + str(power_error or "no suitable electric pole is available"))
        accumulator_columns = math.ceil(accumulator_count / 6) if accumulator_count else 0; tot = panel_columns + accumulator_columns; CW, CH, MG = 7, 6, 4; cx, cy = self.center_point(); en = self._enemies(); res = set()
        for f in self.F.values():
            for r_ in f.get("reserve_stock", []): res.update(map(tuple, r_))
            for b in f.get("connection_openings", ()):
                if not set(b["items"]) & set(f["connected_items"]): res |= {(b["c"][0] - STEP_DELTA[b["d"]][0] * i, b["c"][1] - STEP_DELTA[b["d"]][1] * i) for i in range(3)}
            for e in f["goes_in"]:
                x_, y_ = e["c"]
                if "d" in e:
                    u, v = STEP_DELTA[e["d"]]
                    if not set(e["sides"].values()) & set(f["connected_items"]): res |= {(x_ - i * u, y_ - i * v) for i in range(1, 4)}
                elif not e["fluid_mix"]: res |= {(x_ - i, y_) for i in range(1, 5)}
                else:
                    for k_, v_ in e["sides"].items():
                        if v_ not in f["connected_items"]: s_ = -1 if k_ == "1" else 1; res |= {(e["fluid_mix"][0], e["fluid_mix"][1] + s_), (e["fluid_mix"][0], e["fluid_mix"][1] + 2 * s_)}
            if f["goes_out"] and f["goes_out"].get("entity_kind") != "pipe" and not f.get("destination_site") and "labs" not in f["connected_items"]:
                dx_, dy_ = STEP_DELTA[f["goes_out"].get("d", E)]; res |= {(f["goes_out"]["c"][0] + dx_ * i, f["goes_out"]["c"][1] + dy_ * i) for i in (1, 2)}
        def prune(B):
            B = sorted((b for b in dict.fromkeys(B) if b[2] - b[0] >= CW and b[3] - b[1] >= CH), key=lambda b: -(b[2] - b[0]) * (b[3] - b[1])); out = []
            for b in B:
                if not any(a[0] <= b[0] and a[1] <= b[1] and a[2] >= b[2] and a[3] >= b[3] for a in out): out.append(b)
            return out
        def cut_line(B, x0, y0, x1, y1):
            out = []
            for a0, b0, a1, b1 in B:
                if a1 <= x0 or a0 >= x1 or b1 <= y0 or b0 >= y1: out.append((a0, b0, a1, b1)); continue
                if a0 < x0: out.append((a0, b0, x0, b1))
                if a1 > x1: out.append((x1, b0, a1, b1))
                if b0 < y0: out.append((a0, b0, a1, y0))
                if b1 > y1: out.append((a0, y1, a1, b1))
            return prune(out)
        def safe_one(bx):
            B = [bx]
            for ex, ey, *_ in en:
                if ex + 41 <= bx[0] or ex - 41 >= bx[2] or ey + 41 <= bx[1] or ey - 41 >= bx[3]: continue
                new_entry = []
                for a0, b0, a1, b1 in B:
                    if math.hypot(max(a0 - ex, 0, ex - a1), max(b0 - ey, 0, ey - b1)) >= 40: new_entry.append((a0, b0, a1, b1))
                    else:
                        for q in ((a0, b0, math.floor(ex - 40.5), b1), (math.ceil(ex + 40.5), b0, a1, b1), (a0, b0, a1, math.floor(ey - 40.5)), (a0, math.ceil(ey + 40.5), a1, b1)):
                            if q[2] - q[0] >= CW and q[3] - q[1] >= CH: new_entry.append(q)
                B = prune(new_entry)
                if not B: break
            return B
        layout_shapes = lambda n: [(c_, r_) for c_ in range(1, n + 1) if (c_ - 1) * (r_ := math.ceil(n / c_)) < n]
        def components(picked):
            grid_cells = [(X + c_ * CW, Y + r_ * CH) for X, Y, mc, mr, k in picked for idx, (r_, c_) in enumerate((r_, c_) for r_ in range(mr) for c_ in range(mc)) if idx < k]
            ents = []; qp, qa = panel_count, accumulator_count
            for ox, oy in grid_cells:
                ents.append({"name": power_pole_name, "x": ox + 3.5, "y": oy + 3.5, "dir": 0})
                if qp > 0:
                    for dx, dy in ((1.5, 1.5), (5.5, 1.5), (1.5, 4.5), (5.5, 4.5))[:min(4, qp)]: ents.append({"name": "solar-panel", "x": ox + dx, "y": oy + dy, "dir": 0})
                    qp -= min(4, qp)
                elif qa > 0:
                    for dx, dy in ((2, 1), (5, 1), (2, 3), (5, 3), (2, 5), (5, 5))[:min(6, qa)]: ents.append({"name": "accumulator", "x": ox + dx, "y": oy + dy, "dir": 0})
                    qa -= min(6, qa)
            return ents
        def verify(X, Y, w, h_):
            if any(X <= rx < X + w and Y <= ry < Y + h_ for rx, ry in res): return False
            area_box = (X - 2, Y - 2, X + w + 2, Y + h_ + 2)
            M = self.map_layout(area_box, ore_footprint=True) if build_area else self.map_layout(area_box)
            if build_area: self._protect_area(M, [e[:2] for e in en])
            return not any((x_, y_) in M.occupied_tiles or (x_, y_) in M.ore_resource for x_ in range(X, X + w) for y_ in range(Y, Y + h_))
        def best_one(B, n):
            cand = []
            for c_, r_ in layout_shapes(n):
                w, h_ = c_ * CW, r_ * CH
                for a0, b0, a1, b1 in B:
                    if a1 - a0 < w or b1 - b0 < h_: continue
                    X = min(max(round(cx - w / 2), a0), a1 - w); Y = min(max(round(cy - h_ / 2), b0), b1 - h_)
                    if any(X <= rx < X + w and Y <= ry < Y + h_ for rx, ry in res): continue
                    cand.append((math.hypot(X + w / 2 - cx, Y + h_ / 2 - cy), abs(w - h_) * .05, X, Y, c_, r_))
            cand.sort(); seen_items = set()
            for d_, _, X, Y, c_, r_ in cand[:16]:
                if (X, Y, c_, r_) in seen_items: continue
                seen_items.add((X, Y, c_, r_))
                if verify(X, Y, c_ * CW, r_ * CH): return d_, (X, Y, c_, r_, n)
            return None
        rings = [
            [(cx, cy)],
            [(cx + i * 120, cy + j * 120) for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j],
            [(cx + i * 120, cy + j * 120) for i in range(-2, 3) for j in range(-2, 3) if max(abs(i), abs(j)) == 2 and abs(i) + abs(j) <= 3],
            [(cx + i * 120, cy + j * 120) for i in range(-3, 4) for j in range(-3, 4) if max(abs(i), abs(j)) == 3 and abs(i) + abs(j) <= 4 or abs(i) == 2 and abs(j) == 2],
        ]
        area_boxes, chosen_one, distant_site = [], None, None
        if build_area:
            seen_items = self._seen_chunks()
            if not seen_items: build_area.check_result()
            xs, ys = zip(*seen_items); seen_width = (max(xs) - min(xs) + 1) * 32; seen_height = (max(ys) - min(ys) + 1) * 32
            for mc, mr in sorted(layout_shapes(tot), key=lambda q: abs(q[0] * CW - q[1] * CH)):
                w, h = mc * CW, mr * CH
                if w + 2 * MG > seen_width or h + 2 * MG > seen_height: continue
                area_box = self._area_box_for(components([(0, 0, mc, mr, tot)]))
                u = next(self.nearby_sites(build_area, (-MG, -MG, w + MG, h + MG), area_box, seen_items=seen_items), None)
                if u is None: continue
                dist, X, Y = u
                if distant_site is None or dist < distant_site: distant_site = dist
                if dist <= 150 and (not chosen_one or dist < chosen_one[0]): chosen_one = dist, (X, Y, mc, mr, tot)
                if dist == 0: break
        if build_area and not chosen_one:
            px, py = map(round, build_area.map_point)
            rings = [[(px + i * 120, py + j * 120) for i in (-1, 0, 1) for j in (-1, 0, 1)]] if any(abs(x * 32 - px) <= 240 and abs(y * 32 - py) <= 240 for x, y in seen_items) else []
            cx, cy = build_area.map_point; en = self._enemies(seen_only=False)
        for idx, pts in enumerate(rings if not chosen_one else ()):
            pts.sort(key=lambda p: math.hypot(p[0] - cx, p[1] - cy))
            for px, py in pts:
                for z in self.T.target_area(px, py, 80)[1]["open_gaps"] or []:
                    bx = (z["x"] + MG, z["y"] + MG, z["x"] + z["span_width"] - MG, z["y"] + z["span_height"] - MG)
                    if bx[2] - bx[0] >= CW and bx[3] - bx[1] >= CH: area_boxes += safe_one(bx)
            area_boxes = prune(area_boxes)
            if not build_area and (u := best_one(area_boxes, tot)):
                if not chosen_one or u[0] < chosen_one[0]: chosen_one = u
                if chosen_one[0] <= (idx + 1) * 120 - 80: break
        picked = [chosen_one[1]] if chosen_one else []
        if not picked:
            rem, cur = tot, list(area_boxes)
            while rem > 0 and cur:
                if not build_area and (u := best_one(cur, rem)): picked.append(u[1]); rem = 0; break
                opc = []
                for a0, b0, a1, b1 in cur:
                    mc, mr = (a1 - a0) // CW, (b1 - b0) // CH; k = min(rem, mc * mr)
                    if k < 1: continue
                    if build_area:
                        mc = min(mc, k); mr = math.ceil(k / mc)
                    w, h_ = mc * CW, mr * CH; X = min(max(round(cx - w / 2), a0), a1 - w); Y = min(max(round(cy - h_ / 2), b0), b1 - h_)
                    if build_area and build_area.border_tile:
                        eje, facing_side = build_area.border_tile
                        if eje == 0: X = max(X, math.ceil(cx) + 2) if facing_side > 0 else min(X, math.floor(cx) - w - 2)
                        else: Y = max(Y, math.ceil(cy) + 2) if facing_side > 0 else min(Y, math.floor(cy) - h_ - 2)
                    if build_area and (not (a0 <= X <= a1 - w and b0 <= Y <= b1 - h_) or box_distance(build_area.map_point, (X, Y, X + w, Y + h_)) > 150): continue
                    opc.append((math.hypot(X + w / 2 - cx, Y + h_ / 2 - cy) / (k ** .5), -k, X, Y, mc, mr, k, (a0, b0, a1, b1)))
                opc.sort(); placed_entity = False
                for _, _, X, Y, mc, mr, k, bx in opc[:12]:
                    w, h_ = mc * CW, mr * CH
                    if verify(X, Y, w, h_):
                        picked.append((X, Y, mc, mr, k)); rem -= k; cur = cut_line(cur, X - MG, Y - MG, X + w + MG, Y + h_ + MG); placed_entity = True; break
                    cur = [b for b in cur if b != bx]
                if not placed_entity: break
            if rem > 0:
                if build_area: build_area.check_result(distant_site)
                raise CannotDo(f"no free ground near the base (away from ore and enemy nests) for {panel_count} solar panels" + (f" and {accumulator_count} accumulators" if accumulator_count else "") + f" ({tot} cells of 7x6 tiles; only {tot - rem} cells fit)")
        ents = components(picked)
        if build_area:
            area_box = self._area_box_for(ents); build_area.check_result(box_distance(build_area.map_point, area_box))
            if not build_area.allows(area_box): build_area.check_result()
        g = self.build_entities(ents); actual_mw = round(panel_count * 0.042, 2); peak_mw = round(panel_count * 0.06, 2); pole_count = tot
        n = self.new_one(site_kind="power", item="electricity", solar=True, per_minute=actual_mw, connected_items=[], area_box=self._area_box_for(ents), components=self._item_list(ents))
        sections = f" in {len(picked)} separate blocks" if len(picked) > 1 else ""
        if accumulator_count: txt = f"PLACED: {n} is a solar power plant of {actual_mw:g} MW average ({peak_mw:g} MW at midday) {self.where_at(n, build_area)}{sections}: {panel_count} solar panels and {accumulator_count} accumulators ({accumulator_count * 5} MJ to carry the average through the night), with {pole_count} {power_pole_name}. Needs no fuel or water. Use power on {n} to join it to the base electric network."
        else: txt = f"PLACED: {n} is a solar power plant of {actual_mw:g} MW average ({peak_mw:g} MW at midday) {self.where_at(n, build_area)}{sections}: {panel_count} solar panels and 0 accumulators ({no_accumulators}), with {pole_count} {power_pole_name}. Needs no fuel or water, but without accumulators it gives nothing at night, so steam has to cover it. Use power on {n} to join it to the base electric network."
        return txt, g

    @staticmethod
    def _steam_entities(X, Y, k):
        ents, fin = [], X
        for j in range(k):
            a = X + 1 + (j // 2) * 7 + (j % 2) * 3; fin = a + 3
            ents += [{"name": "steam-engine", "x": a + 1.5, "y": Y + 3.5, "dir": N}, {"name": "steam-engine", "x": a + 1.5, "y": Y + 8.5, "dir": N}, {"name": "boiler", "x": a + 1.5, "y": Y + 12, "dir": N}, {"name": "burner-inserter", "x": a + 1.5, "y": Y + 13.5, "dir": S}]
            if j % 2 and j < k - 1: ents.append({"name": "pipe", "x": a + 3.5, "y": Y + 12.5, "dir": 0})
            if j % 2 or j == k - 1: ents.append({"name": "small-electric-pole", "x": a + 3.5, "y": Y + 5.5, "dir": 0})
        ents += [{"name": "small-electric-pole", "x": X + .5, "y": Y + 5.5, "dir": 0}, {"name": "pipe", "x": X + .5, "y": Y + 12.5, "dir": 0}] + [{"name": "transport-belt", "x": a + .5, "y": Y + 14.5, "dir": E} for a in range(X - 1, fin)]
        return ents, fin
    @staticmethod
    def _refinery_blueprint(R, power_pole, open_gap=0):
        """Relative layout for R advanced oil refineries (1..6) with cracking, 3 tanks, 2 circuit-controlled pumps, and poles."""
        heavy_oil_crackers, light_oil_crackers = math.ceil(R / 4), math.ceil(0.85 * R)
        x_ref = [i * 7 for i in range(R)]; x_hp = [j * 5 for j in range(heavy_oil_crackers)]; x_l0 = x_hp[-1] + 8 + open_gap; x_lp = [x_l0 + j * 5 for j in range(light_oil_crackers)]
        x_th, x_tl, x_tg = 0, x_l0, max(x_l0 + 8, x_lp[-1]); x_ph, x_pl = x_th - 1, x_tl - 1
        x_left, x_right, y_top, y_bot = -6, max(x_ref[-1] + 5, x_tg + 4, x_lp[-1] + 4), -35, 8
        P = Blueprint(); P.bounds = (x_left, y_top, x_right, y_bot); red = {}; E = []
        def structure_body(cx, cy, w, h): P.occupied_tiles.update((x, y) for x in range(cx - w // 2, cx - w // 2 + w) for y in range(cy - h // 2, cy - h // 2 + h))
        def connection_opening(x, y, r):
            if r is None: P.occupied_tiles.add((x, y)); return
            if (x, y) not in red.setdefault(r, []): red[r].append((x, y))
        def puts_item(n, x, y, d=0, rec=None, par=0):
            e = {"name": n, "x": x + (0 if par == 1 else .5), "y": y + (0 if par == 2 else .5), "dir": d}
            if rec: e["recipe"] = rec
            E.append(e)
        for x in x_ref:
            puts_item("oil-refinery", x, 0, 0, "advanced-oil-processing"); structure_body(x, 0, 5, 5)
            for a, b, r in ((-1, 3, "W"), (1, 3, "C"), (-2, -3, "H"), (0, -3, "L"), (2, -3, "G")): connection_opening(x + a, b, r)
        for x in x_hp:
            puts_item("chemical-plant", x, -28, 8, "heavy-oil-cracking"); structure_body(x, -28, 3, 3)
            for a, b, r in ((1, 2, "W"), (-1, 2, "H2"), (1, -2, "L"), (-1, -2, "L")): connection_opening(x + a, -28 + b, r)
        for x in x_lp:
            puts_item("chemical-plant", x, -28, 8, "light-oil-cracking"); structure_body(x, -28, 3, 3)
            for a, b, r in ((1, 2, "W"), (-1, 2, "L2"), (1, -2, "G"), (-1, -2, "G")): connection_opening(x + a, -28 + b, r)
        puts_item("storage-tank", x_th, -14); structure_body(x_th, -14, 3, 3)
        connection_opening(x_th - 1, -16, "H"); connection_opening(x_th + 1, -12, "H"); connection_opening(x_th - 2, -15, "H"); connection_opening(x_th + 2, -13, None)
        puts_item("storage-tank", x_tl, -14); structure_body(x_tl, -14, 3, 3)
        connection_opening(x_tl - 1, -16, "L"); connection_opening(x_tl + 1, -12, "L"); connection_opening(x_tl + 2, -13, None); connection_opening(x_tl - 2, -15, None)
        puts_item("storage-tank", x_tg, -14); structure_body(x_tg, -14, 3, 3)
        connection_opening(x_tg - 1, -16, "G"); connection_opening(x_tg + 1, -12, "G"); connection_opening(x_tg + 2, -13, "G"); connection_opening(x_tg - 2, -15, None)
        for x, r in ((x_ph, "H"), (x_pl, "L")):
            puts_item("pump", x, -20, 0, None, par=2); P.occupied_tiles |= {(x, -21), (x, -20)}; connection_opening(x, -19, r); connection_opening(x, -22, r + "2")
        p_w, p_c, p_h, p_l, p_g = (-4, y_bot), (4, y_bot), (x_left, -15), (1, y_top), (x_right, -13)
        for p, r, facing_side in ((p_w, "W", ((-1, 0), (1, 0))), (p_c, "C", ((-1, 0), (1, 0))), (p_h, "H", ((0, -1), (0, 1))), (p_l, "L", ((-1, 0), (1, 0))), (p_g, "G", ((0, -1), (0, 1)))):
            connection_opening(p[0], p[1], r)
            for ax, ay in facing_side: P.occupied_tiles.add((p[0] + ax, p[1] + ay))
        refinery_ports = [(x + 3, 0) for x in x_ref]; spaced_ports = [(3, -7), (3, -14), (1, -20), (2, -24)]
        cracking_ports = [(x + 2, -28) for x in x_hp] + [(x_hp[-1] + 5, -28)] + [(x + 2, -28) for x in x_lp]
        p_bl = [(x_l0 + 2, -24), (x_l0 + 1, -20)]
        for px, py in refinery_ports + spaced_ports + cracking_ports + p_bl: puts_item(power_pole, px, py); P.occupied_tiles.add((px, py))
        pole_wires = [[a[0] + .5, a[1] + .5, b[0] + .5, b[1] + .5] for L_ in (refinery_ports, [refinery_ports[0], *spaced_ports, cracking_ports[0]], cracking_ports, [(x_l0 + 2, -28), *p_bl]) for a, b in zip(L_, L_[1:])]
        for r, L in red.items():
            for c in L: P.pipe_entities[c] = r; P.occupied_tiles.add(c)
        hubs = {"H": {(x_th - 1, -16), (x_th + 1, -12), (x_th - 2, -15)}, "L": {(x_tl - 1, -16), (x_tl + 1, -12)}, "G": {(x_tg - 1, -16), (x_tg + 1, -12), (x_tg + 2, -13)}}
        for r in ("H2", "L2", "H", "L", "G", "C", "W"):
            L = red[r]; adjacent_to = set(hubs.get(r, (L[0],))); outstanding_items = [c for c in L if c not in adjacent_to]
            while outstanding_items:
                c = min(outstanding_items, key=lambda q: min(abs(q[0] - a) + abs(q[1] - b) for a, b in adjacent_to)); outstanding_items.remove(c); n0 = len(P.ents)
                P.fluid_pipe(r, adjacent_to, {c}, r); adjacent_to |= {(math.floor(e["x"]), math.floor(e["y"])) for e in P.ents[n0:] if e["name"] == "pipe"} | {c}
        tub = [{"name": "pipe", "x": c[0] + .5, "y": c[1] + .5, "dir": 0} for L in red.values() for c in L] + [{"name": e["name"], "x": e["x"], "y": e["y"], "dir": e["dir"]} for e in P.ents]
        info = {
            "heavy_oil_crackers": heavy_oil_crackers, "light_oil_crackers": light_oil_crackers, "pole_wires": pole_wires,
            "fluid_items": [{"c": list(p_w), "fluid_type": "water"}, {"c": list(p_c), "fluid_type": "crude-oil"}],
            "output_ports": {"heavy-oil": {"c": list(p_h), "entity_kind": "pipe"}, "light-oil": {"c": list(p_l), "entity_kind": "pipe"}, "petroleum-gas": {"c": list(p_g), "entity_kind": "pipe"}},
            "tanks_used": {"heavy-oil": [x_th + .5, -13.5], "light-oil": [x_tl + .5, -13.5], "petroleum-gas": [x_tg + .5, -13.5]},
            "fluid_pumps": [{"fluid_type": "heavy-oil", "c": [x_ph + .5, -20.0], "tank_entity": [x_th + .5, -13.5]}, {"fluid_type": "light-oil", "c": [x_pl + .5, -20.0], "tank_entity": [x_tl + .5, -13.5]}],
        }
        return E + tub, x_left, y_top, x_right - x_left + 1, y_bot - y_top + 1, info
    def _wire_refinery(self, n=None):
        """Connects each cracking pump to its tank with red wire and sets the condition > 10000."""
        L = [[*b["c"], *b["tank_entity"], b["fluid_type"]] for k, f in self.F.items() if (n is None or k == n) and f.get("refinery_unit") for b in f["refinery_unit"].get("fluid_pumps") or ()]
        if not L: return 0
        return int(self.L('''local s,f,w=game.surfaces.nauvis,game.forces.player,defines.wire_connector_id.circuit_red local wrong_ones=0 for _,q in pairs(helpers.json_to_table(%s)) do local b=s.find_entities_filtered{name="pump",position={q[1],q[2]},radius=.4,force=f}[1] local t=s.find_entities_filtered{name="storage-tank",position={q[3],q[4]},radius=.6,force=f}[1] if b then local c=b.get_or_create_control_behavior() c.circuit_enable_disable=true c.circuit_condition={first_signal={type="fluid",name=q[5]},comparator=">",constant=10000} if t then local u,v=b.get_wire_connector(w,true),t.get_wire_connector(w,true) if not u.is_connected_to(v) and not u.connect_to(v) then wrong_ones=wrong_ones+1 end end end end rcon.print(wrong_ones)''' % lua_text(L)) or 0)
    def refinery_status(self, n):
        """Levels in the three tanks and which cracking pumps are disabled by the circuit."""
        r = self.F[n].get("refinery_unit")
        if not r: return {}
        return self.J('''local s,f,e=game.surfaces.nauvis,game.forces.player,defines.entity_status local d=helpers.json_to_table(%s) local o={tanks_used={},closed_entries={}} for k,p in pairs(d.tanks_used) do local t=s.find_entities_filtered{name="storage-tank",position=p,radius=.6,force=f}[1] if t then local q=t.get_fluid(1) local ok,cap=pcall(function() return t.fluidbox.get_capacity(1) end) cap=ok and cap or 25000 o.tanks_used[k]={q and q.name==k and math.floor(q.amount) or 0,math.floor(cap)} end end for _,b in pairs(d.fluid_pumps) do local p=s.find_entities_filtered{name="pump",position=b.c,radius=.4,force=f}[1] if p and (p.status==e.disabled_by_control_behavior or (o.tanks_used[b.fluid_type] and o.tanks_used[b.fluid_type][1]<=10000)) then o.closed_entries[#o.closed_entries+1]=b.fluid_type end end rcon.print(helpers.table_to_json(o))''' % lua_text(r))
    def refinery_unit(self, R, target_area=None):
        """Advanced oil refinery complex with cracking, 3 tanks, and 2 circuit-controlled pumps to prevent backups."""
        if isinstance(R, bool) or not isinstance(R, int) or not 1 <= R <= 6: raise CannotDo("refineries must be an integer between 1 and 6")
        self.C.refresh_lookup(); R_ = self.C.d["craft_recipes"]
        missing_items = [r for r in ("oil-refinery", "chemical-plant", "storage-tank", "pump", "advanced-oil-processing", "heavy-oil-cracking", "light-oil-cracking") if not R_.get(r, {}).get("ok")]
        if missing_items:
            techs_seen = list(dict.fromkeys(self.C.tec.get(r) for r in missing_items if self.C.tec.get(r)))
            raise CannotDo(f"cannot build a refinery yet: {', '.join(missing_items)} {'are' if len(missing_items) > 1 else 'is'} locked" + (f" (research {', '.join(techs_seen)} first)" if techs_seen else ""))
        pole_name, _, _ = self.power_pole(); layout_blueprint = None
        for open_gap in range(5):      # with 3 or 4 refineries, pipes do not fit when the cracking plants are this close together
            try: layout_blueprint = self._refinery_blueprint(R, pole_name, open_gap); break
            except CannotJoin: continue
        if not layout_blueprint: raise CannotDo(f"no pipe layout was found for {R} refineries: ask for another number")
        ents0, x0_r, y0_r, w, h, info = layout_blueprint
        if target_area:
            a, b, c, d = self._area_box_for(ents0)
            build_locations = self.sites_in_area(target_area, (-4, -4, w + 4, h + 4), (a - x0_r, b - y0_r, c - x0_r, d - y0_r))
        else:
            self._pay(self._cost_to_build(ents0)); build_locations = self._refinery_sites(w, h)
        latest = "could not place refinery"
        for X, Y in build_locations:
            dx, dy = X - x0_r, Y - y0_r
            ents = [{**e, "x": e["x"] + dx, "y": e["y"] + dy} for e in ents0]
            try: g = self.build_entities(ents); break
            except CannotDo as e:
                if "the game refuses these pieces" in str(e): latest = str(e); continue
                raise
        else: raise CannotDo(latest)
        self._wire([[a + dx, b + dy, c + dx, d + dy] for a, b, c, d in info["pole_wires"]])
        flu = [{"c": [q["c"][0] + dx, q["c"][1] + dy], "fluid_type": q["fluid_type"]} for q in info["fluid_items"]]
        sal = {k: {"c": [v["c"][0] + dx, v["c"][1] + dy], "entity_kind": "pipe"} for k, v in info["output_ports"].items()}
        shifted_refinery = {"R": R, "tanks_used": {k: [v[0] + dx, v[1] + dy] for k, v in info["tanks_used"].items()}, "fluid_pumps": [{"fluid_type": b["fluid_type"], "c": [b["c"][0] + dx, b["c"][1] + dy], "tank_entity": [b["tank_entity"][0] + dx, b["tank_entity"][1] + dy]} for b in info["fluid_pumps"]]}
        n = self.new_one(site_kind="factory", item="petroleum-gas", per_minute=1170 * R, goes_in=[], fluid_items=flu, goes_out=dict(sal["petroleum-gas"]), output_ports=sal, refinery_unit=shifted_refinery, area_box=self._area_box_for(ents), components=self._item_list(ents))
        self._wire_refinery(n); powered_already = self._already_powered(n)
        if powered_already: self.F[n]["connected_items"].append("power"); self.save_game()
        return f"PLACED: {n} is an advanced refinery {self.where_at(n, target_area)} ({R} oil refineries, {info['heavy_oil_crackers']} heavy-oil-cracking, {info['light_oil_crackers']} light-oil-cracking, 3 storage tanks, 2 circuit-controlled pumps > 10000): up to {1170 * R}/min petroleum-gas, keeping ~10000 heavy-oil and light-oil ready for connect." + (" It already has power." if powered_already else "") + self.wait_time(n), g

    def _refinery_sites(self, w, h):
        MG = 4; aw, ah = w + 2 * MG, h + 2 * MG; cx, cy = self.center_point(); en = self._enemies()
        def prune(B):
            B = sorted((b for b in dict.fromkeys(B) if b[2] - b[0] >= aw and b[3] - b[1] >= ah), key=lambda b: -(b[2] - b[0]) * (b[3] - b[1])); out = []
            for b in B:
                if not any(a[0] <= b[0] and a[1] <= b[1] and a[2] >= b[2] and a[3] >= b[3] for a in out): out.append(b)
            return out
        def safe_one(bx):
            B = [bx]
            for ex, ey, *_ in en:
                if ex + 41 <= bx[0] or ex - 41 >= bx[2] or ey + 41 <= bx[1] or ey - 41 >= bx[3]: continue
                new_entry = []
                for a0, b0, a1, b1 in B:
                    if math.hypot(max(a0 + MG - ex, 0, ex - (a1 - MG)), max(b0 + MG - ey, 0, ey - (b1 - MG))) >= 40: new_entry.append((a0, b0, a1, b1))
                    else:
                        for q in ((a0, b0, math.floor(ex - 40.5) + MG, b1), (math.ceil(ex + 40.5) - MG, b0, a1, b1), (a0, b0, a1, math.floor(ey - 40.5) + MG), (a0, math.ceil(ey + 40.5) - MG, a1, b1)):
                            if q[2] - q[0] >= aw and q[3] - q[1] >= ah: new_entry.append(q)
                B = prune(new_entry)
                if not B: break
            return B
        rings = [
            [(cx, cy)],
            [(cx + i * 120, cy + j * 120) for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j],
            [(cx + i * 120, cy + j * 120) for i in range(-2, 3) for j in range(-2, 3) if max(abs(i), abs(j)) == 2 and abs(i) + abs(j) <= 3],
            [(cx + i * 120, cy + j * 120) for i in range(-3, 4) for j in range(-3, 4) if max(abs(i), abs(j)) == 3 and abs(i) + abs(j) <= 4 or abs(i) == 2 and abs(j) == 2],
        ]
        area_boxes, tried_options, cands = [], set(), []
        for idx, pts in enumerate(rings):
            pts.sort(key=lambda p: math.hypot(p[0] - cx, p[1] - cy))
            for px, py in pts:
                for z in self.T.target_area(px, py, 80)[1]["open_gaps"] or []:
                    bx = (z["x"], z["y"], z["x"] + z["span_width"], z["y"] + z["span_height"])
                    if bx[2] - bx[0] >= aw and bx[3] - bx[1] >= ah: area_boxes += safe_one(bx)
            area_boxes = prune(area_boxes); new_items = []
            for a0, b0, a1, b1 in area_boxes:
                X = min(max(round(cx - w / 2), a0 + MG), a1 - w - MG); Y = min(max(round(cy - h / 2), b0 + MG), b1 - h - MG)
                for q in ((X, Y), (a0 + MG, b0 + MG), (a1 - w - MG, b1 - h - MG)):
                    if q not in tried_options: new_items.append((math.hypot(q[0] + w / 2 - cx, q[1] + h / 2 - cy), q))
            new_items.sort()
            for dist_, (X, Y) in new_items[:12]:
                if (X, Y) in tried_options: continue
                tried_options.add((X, Y))
                if any(math.hypot(max(X - ex, 0, ex - (X + w)), max(Y - ey, 0, ey - (Y + h))) < 40 for ex, ey, *_ in en): continue
                bx = (X - MG, Y - MG, X + w + MG, Y + h + MG); M = self.map_layout(bx); nv = self._unseen(bx)
                if any((x_, y_) in M.occupied_tiles or (x_, y_) in M.ore_resource or (x_, y_) in nv for x_ in range(X - MG, X + w + MG) for y_ in range(Y - MG, Y + h + MG)): continue
                cands.append((dist_, X, Y))
            cands.sort()
            if cands and cands[0][0] <= (idx + 1) * 120 - 80: break
        if not cands: raise CannotDo(f"no free spot of {aw}x{ah} tiles near the base (not on ore, on explored land, and at least 40 tiles from enemy nests)")
        return [(X, Y) for _, X, Y in cands[:6]]

    def silo(self, target_area=None):
        """Places a rocket silo with a belt and an inserter for each ingredient."""
        self.C.refresh_lookup(); R = self.C.d["craft_recipes"].get("rocket-part"); machine_box = self.C.d["machine_entities"].get("rocket-silo")
        if not R or not machine_box: raise CannotDo("there is no rocket silo recipe or machine in this game")
        power_pole, _, _ = self.power_pole()
        inserter_arm = "fast-inserter" if not self.item_counts({"fast-inserter": 3}, smelt_materials=True, force_action=False)[3] else "inserter"
        conveyor_belt = "transport-belt"; I = sorted(R["e"]); layout_rows = (1, 4, 7)
        layout_blueprint = [{"name": "rocket-silo", "x": 6.5, "y": 4.5}]
        layout_blueprint += [{"name": k, "x": x, "y": y + .5, "dir": d} for y in layout_rows for k, x, d in ((conveyor_belt, .5, E), (inserter_arm, 1.5, O))]
        layout_blueprint += [{"name": power_pole, "x": 1.5, "y": y + .5} for y in (2, 6)]
        latest = "no free spot for a rocket silo on explored land, off ore and at least 40 tiles from enemy nests"
        if target_area: build_locations = self.sites_in_area(target_area, (-4, -4, 15, 13), (-2, -2, 13, 11))
        else:
            self._pay(self._cost_to_build(layout_blueprint)); en = self._enemies(seen_only=False); build_locations = self.build_locations(11, 9, izq=4, centered_at=True, nest_distance=0)
        for X, Y in build_locations:
            if not target_area:
                if any(math.hypot(max(X - ex, 0, ex - X - 11), max(Y - ey, 0, ey - Y - 9)) < 40 for ex, ey, *_ in en): continue
                M = self.map_layout((X - 4, Y, X + 11, Y + 9))
                if any((x, y) in M.occupied_tiles for x in range(X - 4, X + 11) for y in range(Y, Y + 9)): continue
            ents = [{**e, "x": X + e["x"], "y": Y + e["y"]} for e in layout_blueprint]
            try: g = self.build_entities(ents); break
            except CannotDo as e:
                if "the game refuses these pieces" not in str(e): raise
                latest = str(e)
        else: raise CannotDo(latest)
        c = [X + 6.5, Y + 4.5]; goes_in = [{"c": [X, Y + y], "entity_kind": conveyor_belt, "sides": {"1": i}, "d": E} for y, i in zip(layout_rows, I)]
        n = self.new_one(item="rocket-part", per_minute=60 * machine_box["v"] / R["s"], goes_in=goes_in, silo={"c": c, "components": ents}, area_box=[X - 2, Y - 2, X + 13, Y + 11], components=self._item_list(ents))
        if self._already_powered(n): self.F[n]["connected_items"].append("power"); self.save_game()
        return f"PLACED: {n} is a rocket silo {self.where_at(n, target_area)} with three belt inputs." + self.wait_time(n), g

    def silo_status(self, n, launch_silo_rocket=False):
        c = self.F[n]["silo"]["c"]
        return self.J('''local s,f=game.surfaces.nauvis,game.forces.player local e=s.find_entities_filtered{name="rocket-silo",force=f,position={%s,%s},radius=.3}[1]
         local o={launched_rockets=f.rockets_launched} if e then local st,rs=defines.entity_status,defines.rocket_silo_status local r=e.rocket_silo_status
         o.sections=e.rocket_parts o.total=e.prototype.rocket_parts_required o.ready_now=r==rs.rocket_ready o.silo_rocket=r~=rs.building_rocket or o.sections>=o.total
         o.without_power=not e.is_connected_to_electric_network() or e.status==st.no_power o.stopped_state=e.status~=st.working and e.status~=st.low_power
         if not o.silo_rocket then o.missing_items={} local inv=e.get_inventory(defines.inventory.crafter_input) o.request_action={} o.action_pace=f.get_item_production_statistics(s).get_flow_count{name="rocket-part",category="input",precision_index=defines.flow_precision_index.ten_minutes,count=false} for _,i in pairs(prototypes.recipe["rocket-part"].ingredients) do local k=(o.total-o.sections)*i.amount/(1+e.productivity_bonus)-(inv and inv.get_item_count(i.name) or 0) if k>0 then o.request_action[i.name]=math.ceil(k) end if (inv and inv.get_item_count(i.name) or e.get_item_count(i.name))<i.amount then o.missing_items[#o.missing_items+1]=i.name end end end
         if %s and o.ready_now then o.launching_rocket=e.launch_rocket() end end rcon.print(helpers.table_to_json(o))''' % (*c, str(launch_silo_rocket).lower()))

    @staticmethod
    def silo_text(q):
        if "sections" not in q: return "the rocket silo is missing"
        t = f"rocket parts {q['total'] if q['silo_rocket'] else q['sections']}/{q['total']}"
        if not q["silo_rocket"] and q.get("request_action"):
            v = q.get("action_pace") or 0; still_remaining = q["total"] - q["sections"]
            t += f"; the {still_remaining} left still need {', '.join(f'{k} {i}' for i, k in sorted(q['request_action'].items(), key=lambda z: -z[1])) or 'nothing more'}" + (f"; {v:.1f} parts a minute in the last 10 min, so about {still_remaining / v:.0f} min more" if v >= .05 else "; none made in the last 10 min")
        if q["ready_now"]: t += "; the rocket is ready: use launch"
        elif q["silo_rocket"]: t += "; the silo is preparing or launching the rocket"
        elif q.get("missing_items"): t += "; missing " + ", ".join(sorted(q["missing_items"]))
        else: t += "; the silo is making rocket parts" if not q["stopped_state"] else "; the silo is waiting to make rocket parts"
        return t + ("; no power" if q["without_power"] else "")

    def central(self, mw, kind="steam", target_area=None):
        """Boilers and steam engines next to water or on open ground with a water pipe, or a solar farm."""
        try: mw = float(mw)
        except (TypeError, ValueError): raise CannotDo("mw must be a positive number")
        if not math.isfinite(mw) or mw <= 0: raise CannotDo("mw must be above 0")
        entity_kind = str(kind or "steam").strip().lower()
        if entity_kind == "solar": return self._solar(mw, target_area) if target_area else self._solar(mw)
        if entity_kind != "steam": raise CannotDo('kind must be "steam" or "solar"')
        for t in ("offshore-pump", "boiler", "steam-engine"):
            if not self.C.d["craft_recipes"].get(t, {}).get("ok") and not self.mod("craft_materials").get(t): raise CannotDo(self._unopened(t))
        k = max(1, min(20, math.ceil(mw / 1.8))); an_de = lambda j: j * 3 + (j + 1) // 2 + 2
        span_width, span_height = an_de(k), 15; cx, cy = self.center_point(); en = self._enemies()
        upper_cap = int(self.L("rcon.print(prototypes.utility_constants.default_pipeline_extent)") or 320)
        save_state = lambda X, Y, an, en_l: not en_l or all(math.hypot(max(X - 1 - ex, 0, ex - (X + an)), max(Y - ey, 0, ey - (Y + span_height))) >= 40 for ex, ey in en_l)
        def place_entity(X, Y, sh, ents, water_tiles, nb, first_lake, on_shore):
            all_contents = ents + water_tiles; g = Counter(self.build_entities(all_contents))
            n = self.new_one(site_kind="power", item="electricity", per_minute=round(k * 1.8, 1), goes_in=[{"c": [X - 1, Y + 14], "entity_kind": "transport-belt", "sides": {"1": "coal"}, "fluid_mix": None}], connected_items=["water"], area_box=self._area_box_for(ents), components=self._item_list(all_contents))
            distance_to = round(math.hypot(X - sh[0], Y + 12 - sh[1]))
            if first_lake and on_shore and not nb and distance_to <= 65:
                return f"PLACED: {n} is a power plant of {k * 1.8:.1f} MW {self.where_at(n, target_area)} with its own water pump. It burns up to {k * 27} coal/min: connect coal to {n}, or put coal in by hand with feed. Then use power on {n}, which joins it to the network that the rest will use.", dict(g)
            pb = f" ({nb} pump{'s' * (nb != 1)} on the pipe)" if nb else ""
            ag = f"with water piped from a shore {distance_to} tiles away{pb}" if distance_to > 60 or not on_shore or nb else "with its own water pump"
            pump_power = (self._power_pumps(n, nb, g) + f" Water will not reach the boilers until its pump{'s' * (nb != 1)} {'have' if nb > 1 else 'has'} electricity from the base network (a plant without water cannot start itself).") if nb else ""
            return f"PLACED: {n} is a power plant of {k * 1.8:.1f} MW {self.where_at(n, target_area)} {ag}.{pump_power} It burns up to {k * 27} coal/min: connect coal to {n}, or put coal in by hand with feed. Then use power on {n}, which joins it to the network that the rest will use.", dict(g)
        if target_area:
            for dist, X, Y, sh, ents, water_tiles, nb in self._nearby_steam(k, span_width, span_height, upper_cap, target_area):
                target_area.check_result(dist, en=(X, Y))
                try: return place_entity(X, Y, sh, ents, water_tiles, nb, True, math.dist((X, Y + 12), sh[3]) <= 60)
                except CannotDo as e:
                    if not e.wrong_ones: raise
            target_area.check_result()
        base_boxes, unexplored_base = None, False
        def base_load():
            nonlocal base_boxes, unexplored_base
            if base_boxes is not None: return
            def prune(B):
                B = sorted((b for b in dict.fromkeys(B) if b[2] - b[0] >= 14 and b[3] - b[1] >= 18), key=lambda b: -(b[2] - b[0]) * (b[3] - b[1])); out = []
                for b in B:
                    if not any(a[0] <= b[0] and a[1] <= b[1] and a[2] >= b[2] and a[3] >= b[3] for a in out): out.append(b)
                return out
            def safe_one(bx):
                B = [bx]
                for ex, ey, *_ in en:
                    if ex + 41 <= bx[0] or ex - 41 >= bx[2] or ey + 41 <= bx[1] or ey - 41 >= bx[3]: continue
                    new_entry = []
                    for a0, b0, a1, b1 in B:
                        if math.hypot(max(a0 - ex, 0, ex - a1), max(b0 - ey, 0, ey - b1)) >= 40: new_entry.append((a0, b0, a1, b1))
                        else:
                            for q in ((a0, b0, math.floor(ex - 40.5), b1), (math.ceil(ex + 40.5), b0, a1, b1), (a0, b0, a1, math.floor(ey - 40.5)), (a0, math.ceil(ey + 40.5), a1, b1)):
                                if q[2] - q[0] >= 14 and q[3] - q[1] >= 18: new_entry.append(q)
                    B = prune(new_entry)
                    if not B: break
                return B
            B = []
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    z_ = self.T.target_area(cx + i * 112, cy + j * 112, 96)[1]
                    if z_.get("unexplored_area"): unexplored_base = True
                    for h in z_["open_gaps"] or []:
                        bx = (h["x"], h["y"], h["x"] + h["span_width"], h["y"] + h["span_height"])
                        if bx[2] - bx[0] >= 14 and bx[3] - bx[1] >= 18: B += safe_one(bx)
            base_boxes = prune(B)
        total_shores = total_nests = max_shore_k = 0; first_lake = True; latest = ""; has_bad_pipe = False; has_pump = self._has_pump()
        for r0, r1, path_step in ((0, 70, 14), (70, 160, 16), (160, 320, 20)):
            shorelines, n_ni = self._pumps_at((cx, cy), r1, r0, 12, path_step); total_nests += n_ni
            if not shorelines: continue
            total_shores += len(shorelines)
            # 1. Next to a shore in this ring, grouping nearby shores on one map
            entity_groups = []
            for sh in shorelines:
                z = sh[3]
                g_ = next((g for g in entity_groups if max(max(q[3][0] for q in g), z[0]) - min(min(q[3][0] for q in g), z[0]) <= 90 and max(max(q[3][1] for q in g), z[1]) - min(min(q[3][1] for q in g), z[1]) <= 90), None)
                (g_.append(sh) if g_ is not None else entity_groups.append([sh]))
            dead_ones = set()
            for gr in entity_groups:
                xs, ys = [q[3][0] for q in gr], [q[3][1] for q in gr]
                c_box = (min(xs) - 60, min(ys) - 60, max(xs) + 60, max(ys) + 60)
                M = self.map_layout(c_box); nv = self._unseen(c_box); M.occupied_tiles |= nv; occupied_tiles = self._available_space(M)(M.occupied_tiles | M.ore_resource)
                en_c = [(ex, ey) for ex, ey, *_ in en if c_box[0] - 42 <= ex <= c_box[2] + 42 and c_box[1] - 42 <= ey <= c_box[3] + 42]
                for sh in gr:
                    z = sh[3]
                    x_a, x_b = max(c_box[0] + 14, z[0] - 46), min(c_box[2] - span_width - 4, z[0] + 60 - span_width - 4)
                    y_a, y_b = max(c_box[1] + 4, z[1] - 56), min(c_box[3] - span_height - 4, z[1] + 60 - span_height - 4)
                    S_ = sorted(((X, Y) for X in range(x_a, x_b) for Y in range(y_a, y_b) if not occupied_tiles(X - 12, Y - 2, span_width + 14, span_height + 4) and save_state(X, Y, span_width, en_c)), key=lambda q: abs(q[0] - z[0]) + abs(q[1] + 12 - z[1]))
                    if not S_ and k > 1 and max_shore_k < k - 1:
                        lo, hi = max_shore_k + 1, k - 1
                        while lo <= hi:
                            mid = (lo + hi) // 2; am = an_de(mid)
                            if any(not occupied_tiles(X - 12, Y - 2, am + 14, span_height + 4) and save_state(X, Y, am, en_c) for X in range(x_a, min(c_box[2] - am - 4, z[0] + 60 - am - 4), 2) for Y in range(y_a, y_b, 2)): max_shore_k = mid; lo = mid + 1
                            else: hi = mid - 1
                    for X, Y in S_[:1] + S_[60:61] + S_[400:401]:
                        ents, fin = self._steam_entities(X, Y, k)
                        try: water_tiles, nb, trapped = self._water_pipe(sh, (X, Y + 12), ents, (X, Y + 11, fin, Y + 13), upper_cap, M=M)
                        except CannotDo as e: latest = str(e); has_bad_pipe = True; continue
                        if not water_tiles:
                            has_bad_pipe = True; latest = "no free path for a water pipe from the shore"
                            if trapped: dead_ones.add((sh[0], sh[1])); break
                            continue
                        try: return place_entity(X, Y, sh, ents, water_tiles, nb, first_lake, True)
                        except CannotDo as e:
                            if "the game refuses these pieces" in str(e): latest = str(e); continue
                            raise
            # 2. Open ground near the base (up to ~200 tiles), with water piped from a shore in this ring
            base_load()
            active_ones = [sh for sh in shorelines if (sh[0], sh[1]) not in dead_ones]
            cands = []
            for idx, (a0, b0, a1, b1) in enumerate(base_boxes):
                izq, mt = (12, 2) if a1 - a0 >= span_width + 14 and b1 - b0 >= span_height + 4 else (6, 1) if a1 - a0 >= span_width + 8 and b1 - b0 >= span_height + 3 else (0, 0)
                if not izq: continue
                xa, xb = a0 + izq, a1 - span_width - 2; already_now, yb = b0 + mt, b1 - span_height - 2
                for sh in active_ones:
                    z = sh[3]
                    X = min(max(round((cx - span_width / 2 + .8 * z[0]) / 1.8), xa), xb)
                    Y = min(max(round((cy - span_height / 2 + .8 * (z[1] - 12)) / 1.8), already_now), yb)
                    db = math.hypot(X + span_width / 2 - cx, Y + span_height / 2 - cy)
                    if db > 225:
                        X = min(max(round(cx - span_width / 2), xa), xb); Y = min(max(round(cy - span_height / 2), already_now), yb)
                        db = math.hypot(X + span_width / 2 - cx, Y + span_height / 2 - cy)
                        if db > 225: continue
                    da = abs(X - z[0]) + abs(Y + 12 - z[1])
                    needs_pump = max(abs(X - z[0]) + span_width, abs(Y + 12 - z[1]) + 2) > upper_cap
                    cands.append((needs_pump and not has_pump, db + .8 * da, idx, X, Y, izq, mt, sh))
            cands.sort(key=lambda q: (q[0], q[1]))
            try_shore_straights, try_shore, bad_straights = set(), Counter(), set()
            for _, _, idx, X0, Y0, izq, mt, sh in cands:
                sk = (sh[0], sh[1])
                if sk in dead_ones or idx in bad_straights or (idx, sk) in try_shore_straights or try_shore[sk] >= 3: continue
                if len(try_shore_straights) >= 12: break
                try_shore_straights.add((idx, sk)); try_shore[sk] += 1
                a0, b0, a1, b1 = base_boxes[idx]; z = sh[3]
                xa, xb = a0 + izq, a1 - span_width - 2; already_now, yb = b0 + mt, b1 - span_height - 2
                bx = self._area_box(z, (X0, Y0), (X0 + span_width, Y0 + span_height), m=30)
                M = self.map_layout(bx); nv = self._unseen(bx); M.occupied_tiles |= nv; occupied_tiles = self._available_space(M)(M.occupied_tiles | M.ore_resource)
                en_c = [(ex, ey) for ex, ey, *_ in en if bx[0] - 42 <= ex <= bx[2] + 42 and bx[1] - 42 <= ey <= bx[3] + 42]
                X, Y = X0, Y0
                if occupied_tiles(X - izq, Y - mt, span_width + izq + 2, span_height + mt + 2) or not save_state(X, Y, span_width, en_c):
                    rx0, rx1 = max(xa, bx[0] + izq), min(xb, bx[2] - span_width - 2)
                    ry0, ry1 = max(already_now, bx[1] + mt), min(yb, bx[3] - span_height - 2)
                    alt = min(((abs(x_ - X0) + abs(y_ - Y0), x_, y_) for x_ in range(rx0, rx1 + 1, 2) for y_ in range(ry0, ry1 + 1, 2) if not occupied_tiles(x_ - izq, y_ - mt, span_width + izq + 2, span_height + mt + 2) and save_state(x_, y_, span_width, en_c)), default=None)
                    if not alt:
                        if rx0 == xa and rx1 == xb and ry0 == already_now and ry1 == yb: bad_straights.add(idx)
                        continue
                    X, Y = alt[1], alt[2]
                ents, fin = self._steam_entities(X, Y, k)
                try: water_tiles, nb, trapped = self._water_pipe(sh, (X, Y + 12), ents, (X, Y + 11, fin, Y + 13), upper_cap, M=M)
                except CannotDo as e: latest = str(e); has_bad_pipe = True; continue
                if not water_tiles:
                    has_bad_pipe = True; latest = "no free path for a water pipe from the shore"
                    if trapped: dead_ones.add(sk)
                    continue
                try: return place_entity(X, Y, sh, ents, water_tiles, nb, first_lake, False)
                except CannotDo as e:
                    if "the game refuses these pieces" in str(e): latest = str(e); continue
                    raise
            first_lake = False
        base_load()
        max_base_k = max((j for j in range(k - 1, 0, -1) if any(b[2] - b[0] >= an_de(j) + 8 and b[3] - b[1] >= span_height + 3 and math.hypot(min(max(cx, b[0]), b[2]) - cx, min(max(cy, b[1]), b[3]) - cy) <= 220 for b in base_boxes)), default=0)
        max_k = max(max_shore_k, max_base_k) if total_shores and not (has_bad_pipe and any(b[2] - b[0] >= span_width + 8 and b[3] - b[1] >= span_height + 3 for b in base_boxes)) else max_shore_k
        mat = self.mod("craft_materials"); mat = mat if isinstance(mat, dict) else {}
        unexplored_tiles = unexplored_base or next(iter(self._known([(cx // 32, cy // 32)]).values()), 841) < 841
        if not total_shores:
            reason_code = f"no safe shore for a water pump in the explored map within 320 tiles of the base (0 safe shores found; {total_nests} shore{'s' * (total_nests != 1)} within 40 tiles of an enemy nest)" if total_nests else "no shore for a water pump in the explored map within 320 tiles of the base (0 shores found)"
        elif has_bad_pipe:
            reason_code = f"tried {total_shores} shore{'s' * (total_shores != 1)} up to 320 tiles from the base and free ground up to 200 tiles away, but could not bring water by pipe ({latest})"
        else:
            reason_code = f"tried {total_shores} shore{'s' * (total_shores != 1)} up to 320 tiles from the base and free ground up to 200 tiles away: no free ground of {span_width}x{span_height} tiles (not on ore and at least 40 tiles from enemy nests)"
        ops = []
        if max_k: ops.append(f"try fewer mw (up to {max_k * 1.8:.1f} MW fits)")
        if self.C.d["craft_recipes"].get("solar-panel", {}).get("ok") or mat.get("solar-panel", 0) > 0: ops.append('use solar (power_plant with kind "solar")')
        else: ops.append("research solar-energy to use solar power_plant")
        if unexplored_tiles: ops.append("place a radar to uncover unexplored land")
        raise CannotDo(reason_code + ". You can " + (", ".join(ops[:-1]) + ", or " + ops[-1] if len(ops) > 1 else ops[0]))

    def _nearby_steam(self, k, span_width, span_height, upper_cap, target_area):
        shorelines, _ = self._pumps_at(self.center_point(), 0, run_all=True)
        if not shorelines: return
        area_box = self._area_box_for(self._steam_entities(0, 0, k)[0]); enemy_nests = [e[:2] for e in self._enemies(seen_only=False)]; has_pump = self._has_pump()
        map_layouts = {}; failed_ones = []; searches = 0.0
        for dist, X, Y in self.nearby_sites(target_area, (-6, -1, span_width + 2, span_height + 2), area_box, shorelines=shorelines):
            c = (X, Y + 12); ents, fin = self._steam_entities(X, Y, k); destination_site = (X, Y + 11, fin, Y + 13); tries = 0
            for sh in sorted(shorelines, key=lambda sh: abs(c[0] - sh[3][0]) + abs(c[1] - sh[3][1])):
                z = sh[3]
                # a site one tile away needs the same pipe: without this, a shore that cannot be reached was tried again for hours
                if any(z == q and abs(c[0] - a) + abs(c[1] - b) < 16 for q, a, b in failed_ones): continue
                if searches >= 40: raise CannotDo(f"looked for a way to bring water by pipe to the {len({(a, b) for _, a, b in failed_ones})} nearest places to that point, and found none. Send another near, leave it out for the best spot anywhere" + (', or use kind "solar"' if self.C.d["craft_recipes"].get("solar-panel", {}).get("ok") else ""))
                if box_distance(z, (X + area_box[0], Y + area_box[1], X + area_box[2], Y + area_box[3])) > 320: continue
                if not has_pump and self._extend_box(self._join_boxes((*z, z[0] + 1, z[1] + 1), destination_site)) > upper_cap: continue
                g = (X // 64 * 64, Y // 64 * 64); key_name = (*g, *z)
                if key_name not in map_layouts:
                    if len(map_layouts) >= 4: map_layouts.pop(next(iter(map_layouts)))
                    M = map_layouts[key_name] = self.map_layout(self._area_box(z, g, (g[0] + 63 + span_width, g[1] + 63 + span_height), m=30), ore_footprint=True); self._protect_area(M, enemy_nests, ore_resource=True)
                else: M = map_layouts[key_name]
                p = (math.floor(sh[0]), math.floor(sh[1]))
                if p in M.ore_resource or any(box_distance(e, (*p, p[0] + 1, p[1] + 1)) < 40 for e in enemy_nests): continue
                try: water_tiles, nb, trapped = self._water_pipe(sh, c, ents, destination_site, upper_cap, M=M)
                except CannotDo: water_tiles, nb, trapped = None, 0, False
                if water_tiles: yield dist, X, Y, sh, ents, water_tiles, nb; break
                searches += .02 if trapped else 1      # a closed corner is noticed at once; the others take about a second
                if not trapped: failed_ones.append((z, *c)); tries += 1
                if tries >= 4: break      # better to try the next place than its farthest shores

    def _lab_science_packs(self):
        """Science packs the base produces, has unlocked, or already has in labs."""
        d = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local o={accept_item={},makes_items={},open_entries={},use_items={}}
         for _,i in pairs(prototypes.entity.lab.lab_inputs) do local r,t=f.recipes[i],f.technologies[i] o.accept_item[i]=true if (r and r.enabled) or (t and t.researched) then o.open_entries[i]=true end end
         for _,e in pairs(s.find_entities_filtered{force=f,type={"assembling-machine","furnace"}}) do local q=e.get_recipe() or (e.type=="furnace" and e.previous_recipe and e.previous_recipe.name) q=q and prototypes.recipe[q.name or q] if q then for _,p in pairs(q.products) do if o.accept_item[p.name] then o.makes_items[p.name]=true end end end end
         for _,e in pairs(s.find_entities_filtered{force=f,type="lab"}) do for _,i in pairs(e.get_inventory(defines.inventory.lab_input).get_contents()) do if o.accept_item[i.name] then o.use_items[i.name]=true end end end
         rcon.print(helpers.table_to_json(o))''')
        if not isinstance(d, dict): return set(), set(), set()
        completed_tasks = {i for f in self.F.values() if f["site_kind"] == "factory" for i in [*(f.get("output_ports") or {}), f["item"]] if i in d["accept_item"]}
        placed_entities = {r["item"] for f in self.F.values() for r in f.get("lanes_used", []) if r["item"] in d["accept_item"]}
        return completed_tasks | set(d["makes_items"]), set(d["open_entries"]), set(d["use_items"]) | placed_entities

    def _lab_map(self, area_box, enemy_entities):
        M = self.map_layout(area_box); x0, y0, x1, y1 = area_box
        wrong_ones = self._unseen(area_box) | M.ore_resource
        for ex, ey, _, _, _ in enemy_entities:
            wrong_ones.update((x, y) for x in range(max(x0, math.floor(ex - 40)), min(x1, math.ceil(ex + 40)) + 1) for y in range(max(y0, math.floor(ey - 40)), min(y1, math.ceil(ey + 40)) + 1) if math.hypot(x + .5 - ex, y + .5 - ey) < 41)
        M.fixed_value |= wrong_ones; M.occupied_tiles |= wrong_ones
        return M

    def laboratories(self, how_many, run_for=None, build_area=None):
        """Adds labs to the existing chain, or builds a separate block with room for the science packs the base supplies."""
        if not self.C.d["craft_recipes"].get("lab", {}).get("ok") and not self.mod("craft_materials").get("lab"): raise CannotDo(self._unopened("lab"))
        how_many = max(1, min(20, int(how_many))); L = self.J('''local o={} for _,e in pairs(game.surfaces.nauvis.find_entities_filtered{force="player",name="lab"}) do local k={} for _,c in pairs(e.get_inventory(defines.inventory.lab_input).get_contents()) do k[#k+1]=c.name end o[#o+1]={e.position.x,e.position.y,k} end rcon.print(helpers.table_to_json(o))''')
        L = L if isinstance(L, list) else []; nom, cable, target_area = self.power_pole()
        area_args = (build_area,) if build_area else ()
        if not L: t, g, fits_here = self._labs_that_fit(how_many, nom, *area_args); return t + self._other_labs(how_many, fits_here), g
        completed_tasks, _, placed_entities = self._lab_science_packs(); use_items = completed_tasks | placed_entities | {i for l in L for i in l_(l[2])}
        # extend the existing chain only next to a lab that has all packs: each lab can only receive what its neighbor has
        filled_items = [l for l in L if use_items <= set(l_(l[2]))]
        ents, completed_items = self._adjacent(L, filled_items, how_many, nom, cable, target_area) if filled_items and not build_area else ([], 0); t, items_consumed = [], Counter()
        if completed_items:
            items_consumed.update(self.build_entities(ents)); n = self.new_one(site_kind="labs", item="research", per_minute=completed_items, connected_items=["power"], area_box=self._area_box_for(ents), components=self._item_list(ents))
            t.append(f"PLACED: {n} adds {completed_items} labs next to the ones there were; arms pass them the science packs of their neighbour" + (f" ({', '.join(sorted(use_items))})" if use_items else "") + ". They have power.")
        if completed_items < how_many:              # put the rest in a separate block with all science packs
            try:
                request_action = how_many - completed_items; _, g, fits_here = self._labs_that_fit(request_action, nom, *area_args); items_consumed.update(g); n = next(reversed(self.F)); van, no = [], []
                try: items_consumed.update(self.lit_lamp(n)[1]); lit_lamp = "with power"
                except CannotDo as e: lit_lamp = f"WITHOUT power ({e})"
                self.instant()
                def bring_items(i):
                    o = next((k for k, f in self.F.items() if ((f.get("output_ports") or {}).get(i) or f["item"] == i and f["goes_out"]) and (not f.get("destination_site") or f["destination_site"] == "stock" and f.get("stock")) and "labs" not in f["connected_items"]), None)
                    try: _, g = self._labs(i, o, n)
                    except CannotDo:
                        if not o and not self.F[n].get("lab_openings"): raise
                        _, g = self.connect_entities(i, n)
                    items_consumed.update(g); van.append(i)
                elapsed_run = 0
                for i in sorted(use_items):
                    try: bring_items(i)
                    except CannotDo as e: no.append((i, e))
                if run_for and any(f["item"] == i and "power" in f["connected_items"] for i, _ in no for f in self.F.values()):      # let the belt fill if it is still empty after the factory was just placed
                    elapsed_run = run_for(3); another_one, no = no, []
                    for i, _ in another_one:
                        try: bring_items(i)
                        except CannotDo as e: no.append((i, e))
                no = [f"{i} ({e})" for i, e in no]; lit_lamp += f" ({elapsed_run:.0f} minutes passed to fill the belts)" if elapsed_run else ""
                conveyor_belts = self.F[n].get("lab_openings", ())
                location = " " + self.where_at(n, build_area) if build_area else ""
                t.append(f"PLACED: {n} is a separate block of {fits_here} labs{location}, {lit_lamp}" + (f", with room for {2 * len(conveyor_belts)} sciences" if conveyor_belts else "") + f". Sciences connected to it: {', '.join(van) or 'none'}." + (f" NOT connected: {'; '.join(no)}. Its labs cannot research technologies that need them until they arrive. Use connect to {n} for those packs." if no else "") + self._other_labs(request_action, fits_here))
            except CannotDo as e:
                if build_area: raise
                t.append(f"{'The other ' if completed_items else ''}{how_many - completed_items} labs could not be placed: {str(e).rstrip('.')}" + ("." if completed_items else ""))
        if not items_consumed: raise CannotDo(" ".join(t) or "no free ground next to the labs with power in reach")
        return " ".join(t), dict(items_consumed)

    def instant(self, game_ticks=10):
        """Advances the paused game a few ticks so a newly placed inserter can find its pickup point."""
        fin = int(self.L(f"if game.tick_paused then game.ticks_to_run={game_ticks} end rcon.print(game.tick)")) + game_ticks; t0 = time.time()
        while int(self.L("rcon.print(game.tick)")) < fin and time.time() - t0 < 5: time.sleep(.05)

    def _adjacent(self, L, from_site, how_many, nom, cable, target_area):
        """Spots adjacent to the labs in from_site, with room for an inserter and power in reach. Returns (entities, number that fit)."""
        X, Y = [l[0] for l in L], [l[1] for l in L]; area_box = (math.floor(min(X)) - 30, math.floor(min(Y)) - 30, math.ceil(max(X)) + 30, math.ceil(max(Y)) + 30)
        M = self._lab_map(area_box, self._enemies()); P = [p for p in self.power_poles(area_box, interfaces=True) if p[5]]; pending_queue = [(-len(l_(l[2])), 0, l[0], l[1]) for l in from_site]; heapq.heapify(pending_queue); ents = []; completed_items = 0
        covers_area = lambda p, x, y, r: abs(p[0] - x) < p[4] + r and abs(p[1] - y) < p[4] + r
        while pending_queue and completed_items < how_many:
            k, deep, x, y = heapq.heappop(pending_queue)
            for d, (dx, dy) in STEP_DELTA.items():
                for l in (0, 1, -1):
                    nx, ny = x + 4 * dx + l * (dy != 0), y + 4 * dy + l * (dx != 0); ix, iy = x + 2 * dx, y + 2 * dy
                    cel = {(math.floor(nx) + a, math.floor(ny) + b) for a in (-1, 0, 1) for b in (-1, 0, 1)}; ci = (math.floor(ix), math.floor(iy))
                    if completed_items >= how_many or deep >= 3 or ci in M.occupied_tiles or cel & M.occupied_tiles or not all(map(M.is_inside, cel)): continue
                    po = [] if any(covers_area(p, nx, ny, 1.5) for p in P) and any(covers_area(p, ix, iy, .5) for p in P) else None
                    if po is None:
                        C = [(a + .5, b + .5) for a in range(math.floor(nx) - 5, math.floor(nx) + 6) for b in range(math.floor(ny) - 5, math.floor(ny) + 6) if M.is_inside((a, b)) and (a, b) not in M.occupied_tiles and (a, b) not in cel and (a, b) != ci]
                        C = [c for c in C if covers_area((*c, 0, 0, target_area), nx, ny, 1.5) and covers_area((*c, 0, 0, target_area), ix, iy, .5) and any(math.dist(c, p[:2]) <= min(cable, p[3]) - .2 for p in P)]
                        if not C: continue
                        c = min(C, key=lambda c: math.dist(c, (ix, iy))); po = [{"name": nom, "x": c[0], "y": c[1], "dir": 0}]; P.append([*c, 0, cable, target_area, 1]); M.occupied_tiles.add((math.floor(c[0]), math.floor(c[1])))
                    ents += [{"name": "lab", "x": nx, "y": ny, "dir": 0}, {"name": "inserter", "x": ix, "y": iy, "dir": (d + 8) % 16}] + po; M.occupied_tiles |= cel | {ci}; completed_items += 1; heapq.heappush(pending_queue, (k, deep + 1, nx, ny)); break
        return ents, completed_items

    @staticmethod
    def _other_labs(request_action, fits_here): return f" Only {fits_here} of the {request_action} fit together: send labs again for the other {request_action - fits_here}, and they go to another place." if fits_here < request_action else ""
    def _labs_that_fit(self, request_action, nom, target_area=None):
        """The requested block or the largest that fits: (text, cost, count)."""
        sizes = [request_action] if target_area or request_action <= 4 else [request_action, *sorted({max(4, request_action * k // 4) for k in (3, 2, 1)} - {request_action}, reverse=True)]
        for fits_here in sizes:
            try: return (*self._lab_block(fits_here, nom, *((target_area,) if target_area else ())), fits_here)
            except CannotDo as e:
                if target_area or "no free ground" not in str(e): raise
                if fits_here == sizes[-1]: raise CannotDo(f"{e}, not even for {fits_here} lab{'s' * (fits_here != 1)}. Send labs with near (a point, a side of the base or a construction) to try farther away, or dismantle something to make room") from None

    def _lab_block(self, how_many, nom, target_area=None):
        """Two rows of labs with belts between them. The second belt enters from below, leaving both lanes of each belt free for four science packs."""
        k = math.ceil(how_many / 2); segment_length = self.C.d["craft_recipes"].get("long-handed-inserter", {}).get("ok") or self.mod("craft_materials").get("long-handed-inserter", 0) >= how_many
        if len(set.union(*self._lab_science_packs())) > 4:
            if not segment_length: raise CannotDo("long-handed-inserter is not unlocked yet: the labs need it to reach more than four sciences")
            return self._wide_lab_block(how_many, nom, target_area) if target_area else self._wide_lab_block(how_many, nom)
        en = self._enemies()
        h = 16 if segment_length else 10 if how_many > 1 else 7
        build_locations = self.sites_in_area(target_area, (-26, -4, 3 * k + 5, 18), (-22, -1, 3 * k + 2, h)) if target_area else self.build_locations(3 * k + 1, 14, izq=26)[:4]
        for X, Y in build_locations:
            ents = [{"name": "transport-belt", "x": x + .5, "y": Y + b + .5, "dir": E} for x in range(X - 20, X + 3 * k) for b in (4,)] + ([{"name": "transport-belt", "x": X - 7.5, "y": Y + b + .5, "dir": N} for b in range(13, 5, -1)] + [{"name": "transport-belt", "x": x + .5, "y": Y + 5.5, "dir": E} for x in range(X - 8, X + 3 * k)] if segment_length else [])
            for j in range(how_many):
                x, s = X + 3 * (j // 2), j % 2; layout_row, lab, d = (Y + 5.5 + bool(segment_length), Y + 7.5 + bool(segment_length), N) if s else (Y + 3.5, Y + 1.5, S)
                ents += [{"name": "lab", "x": x + 1.5, "y": lab, "dir": 0}, {"name": "inserter", "x": x + .5, "y": layout_row, "dir": d}, {"name": "small-electric-pole", "x": x + 2.5, "y": layout_row, "dir": 0}] + ([{"name": "long-handed-inserter", "x": x + 1.5, "y": layout_row, "dir": d}] if segment_length else [])
            if not target_area:
                M = self._lab_map((X - 20, Y, X + 3 * k - 1, Y + 13), en)
                if self._available_space(M)(M.occupied_tiles)(X - 20, Y, 20 + 3 * k, 14): continue
            try: g = self.build_entities(ents)
            except CannotDo as e:
                if target_area and not e.wrong_ones: raise
                latest = e; continue
            res = [[[X - 17, Y + b] for b in q] for q in ((3, 2, 1), (5, 6, 7))] + ([[[X + a, Y + 11] for a in q] for q in ((-9, -10, -11), (-7, -6, -5))] if segment_length else [])
            n = self.new_one(site_kind="labs", item="research", per_minute=how_many, reserve_stock=res, area_box=self._area_box_for(ents), components=self._item_list(ents))
            return f"PLACED: {n} is a block of {how_many} labs {self.where_at(n, target_area)} with {'two belts for up to 4 sciences' if segment_length else 'one belt for up to 2 sciences (long-handed-inserter is not unlocked)'}. Use power on {n}; then connect science packs to labs, or put them in by hand with feed: labs do not make science packs, they use them up to research.", g
        raise CannotDo(str(latest) if "latest" in locals() else "no free ground for the labs")

    def _wide_lab_block(self, how_many, nom, target_area=None):
        """One row of labs with belts fanned out to leave room for the inputs."""
        en = self._enemies(); segment_length = self.C.d["craft_recipes"].get("long-handed-inserter", {}).get("ok")
        four_tiles = segment_length or self.mod("craft_materials").get("long-handed-inserter", 0) >= 2 * how_many
        layout_rows = ((-12, -4), (-4, -3), (4, 3), (12, 4))
        def candidate_options(conveyor_belts):
            y0, y1 = conveyor_belts[0][0] - 3, conveyor_belts[-1][0] + 3; w, h = 3 * how_many, y1 - y0 + 1
            if target_area: build_locations = self.nearby_sites(target_area, (-21, -4, w + 4, h + 4), (-21, 1, w + 2, h - 1))
            else: build_locations = ((0, X, Y) for X, Y in self.build_locations(w, h, izq=21)[:8])
            for dist, X, Y in build_locations: yield dist, X, Y - y0, conveyor_belts, y0, y1, w, h
        options = [candidate_options(c) for c in ((layout_rows, layout_rows[1:]) if four_tiles else (layout_rows[1:],))]
        build_locations = heapq.merge(*options, key=lambda q: q[0]) if target_area else (q for c in options for q in c)
        for dist, X, Y, conveyor_belts, y0, y1, w, h in build_locations:
            if target_area: target_area.check_result(dist, en=(X + w / 2, Y + (y0 + y1) / 2))
            else:
                area_box = (X - 19, Y + y0, X + w - 1, Y + y1); M = self._lab_map(area_box, en)
                if self._available_space(M)(M.occupied_tiles)(X - 19, Y + y0, w + 19, h): continue
            ents, res, connection_openings = [], [], []
            def add_piece(n, x, y, d=0): ents.append({"name": n, "x": x + .5, "y": y + .5, "dir": d})
            for a, b in conveyor_belts:
                c = X - (4 if abs(b) == 4 else 8); d, path_step = (S, 1) if a < b else (N, -1)
                for x in range(X - 19, c): add_piece("transport-belt", x, Y + a, E)
                for y in range(Y + a, Y + b, path_step): add_piece("transport-belt", c, y, d)
                for x in range(c, X + w): add_piece("transport-belt", x, Y + b, E)
                connection_openings.append([X - 16, Y + a])
                res += [[[X - 16, Y + a + l * k] for k in (1, 2, 3)] for l in (-1, 1)]
            for x in range(X, X + w, 3):
                add_piece("lab", x + 1, Y)
                for l, d in ((-1, N), (1, S)):      # the inserter faces its pickup point on the belt
                    add_piece("inserter", x, Y + 2 * l, d); add_piece(nom, x + 2, Y + 2 * l)
                    if (12 * l, 4 * l) in conveyor_belts: add_piece("long-handed-inserter", x + 1, Y + 2 * l, d)
            try: g = self.build_entities(ents)
            except CannotDo as e:
                if target_area and not e.wrong_ones: raise
                latest = e; continue
            text_lines = {"research": [[math.floor(e["x"]), math.floor(e["y"]), e["dir"]] for e in ents if e["name"] == "transport-belt"]}
            n = self.new_one(site_kind="labs", item="research", per_minute=how_many, reserve_stock=res, lab_openings=connection_openings, text_lines=text_lines, area_box=self._area_box_for(ents), components=self._item_list(ents))
            return f"PLACED: {n} is a block of {how_many} labs {self.where_at(n, target_area)} with {len(conveyor_belts)} belts for up to {2 * len(conveyor_belts)} sciences. Use power on {n}; then connect science packs to labs, or put them in by hand with feed: labs do not make science packs, they use them up to research.", g
        if target_area: target_area.check_result()
        raise CannotDo(str(latest) if "latest" in locals() else "no free ground for a lab block with at least three belts")

    def _enemies(self, seen_only=True):
        """Known nests and worms: [(x, y, safe radius, worm range, name)]."""
        Q = self.J('local all_contents=%s or remote.call("companero_ia","explored_terrain") local s,f=game.surfaces.nauvis,game.forces.player local o={} for _,e in pairs(s.find_entities_filtered{type={"unit-spawner","turret"},force="enemy"}) do if all_contents or f.is_chunk_charted(s,{math.floor(e.position.x/32),math.floor(e.position.y/32)}) then local r=0 if e.type=="turret" then local ok,v=pcall(function() return e.prototype.attack_parameters and e.prototype.attack_parameters.range end) r=ok and v or 25 end o[#o+1]={e.position.x,e.position.y,r,e.name} end end rcon.print(helpers.table_to_json(o))' % str(not seen_only).lower())
        return [(q[0], q[1], max(26, (q[2] or 0) + 4), q[2] or 0, q[3]) for q in (Q if isinstance(Q, list) else [])]
    @staticmethod
    def _in_danger(x, y, en, defense_turret=False):
        """The nest or worm whose range covers (x, y), or None: (distance, range, name)."""
        wrong_ones = None
        for ex, ey, _, r, nom in en:
            d = math.dist((x, y), (ex, ey))
            if r > 0 and d <= r + 2.5 or r == 0 and d <= (22 if defense_turret else 16):
                if not wrong_ones or d < wrong_ones[0]: wrong_ones = (d, r, nom)
        return wrong_ones
    def downed_site_danger(self, C):
        """{construction: (distance, range, name, count)} for constructions with destroyed entities within range of a nest or worm."""
        if not C or not any("x" in e and "y" in e for L in C.values() for e in L): return {}
        en = self._enemies(); r = {}
        for n, L in C.items():
            if (P := [q for e in L if "x" in e and "y" in e and (q := self._in_danger(e["x"], e["y"], en, e.get("entity_kind") in ("ammo-turret", "electric-turret") or "turret" in e["name"]))]): r[n] = (*min(P), len(P))
        return r
    @staticmethod
    def ammo_items(stock, k): return "piercing-rounds-magazine" if stock.get("piercing-rounds-magazine", 0) >= k else "firearm-magazine"
    def _flamethrower(self, M, C, k, center_point, enemy_attack, enemy_nest):
        p = self.J('''local p=prototypes.entity["flamethrower-turret"] local a=p.attack_parameters local o={w=p.tile_width,h=p.tile_height,r=p.turret_range,min=a.min_range,arc=a.turn_range,accept_item={},connection_openings={}}
         for _,f in pairs(a.fluids) do local t=f.type or f.fluid o.accept_item[#o.accept_item+1]=type(t)=="string" and t or t.name end
         for _,b in pairs(p.fluidbox_prototypes) do for _,c in pairs(b.pipe_connections) do local t={} for i,q in ipairs(c.positions) do t[i]={q.x or q[1],q.y or q[2],(c.direction+(i-1)*4)%16} end o.connection_openings[#o.connection_openings+1]=t end end rcon.print(helpers.table_to_json(o))''')
        cx, cy = center_point; ax, ay = enemy_attack or center_point; progress_amount = (ax - cx, ay - cy); target_goal = enemy_nest if progress_amount == (0, 0) else None
        def travel_heading(dx, dy): return max(STEP_DELTA, key=lambda d: dx * STEP_DELTA[d][0] + dy * STEP_DELTA[d][1])
        def geometry(q):
            x, y = q; d = travel_heading(*(progress_amount if progress_amount != (0, 0) else (target_goal[0] - x, target_goal[1] - y) if target_goal else (x - cx, y - cy)))
            w, h = (p["h"], p["w"]) if d % 8 else (p["w"], p["h"]); x, y = x + w % 2 / 2, y + h % 2 / 2
            footprint = {(i, j) for i in range(math.floor(x - w / 2), math.ceil(x + w / 2)) for j in range(math.floor(y - h / 2), math.ceil(y + h / 2))}
            connection_openings = {(math.floor(x + u + STEP_DELTA[b][0]), math.floor(y + v + STEP_DELTA[b][1])) for t in p["connection_openings"] for u, v, b in [t[d // 4]]}
            return {"name": FLAMETHROWERS, "x": x, "y": y, "dir": d}, footprint, connection_openings
        def sort_order(q):
            e, _, _ = q; x, y, d = e["x"], e["y"], e["dir"]
            if target_goal:
                dx, dy = target_goal[0] - x, target_goal[1] - y; r = math.hypot(dx, dy); vx, vy = STEP_DELTA[d]
                return (r < p["min"] or dx * vx + dy * vy < r * math.cos(math.pi * p["arc"]), max(0, r - p["r"], p["min"] - r), r)
            return (False, 0, math.dist((x, y), (ax, ay)))
        M.occupied_tiles |= M.port_numbers; T, B = [], []; red = FLAMETHROWERS
        for e, footprint, connection_openings in sorted(map(geometry, C), key=sort_order):
            if (footprint | connection_openings) & M.occupied_tiles or any((x + dx, y + dy) in M.pipe_entities and M.pipe_entities[x + dx, y + dy] != red for x, y in connection_openings for dx, dy in STEP_DELTA.values()): continue
            T.append(e); M.occupied_tiles |= footprint | connection_openings; B.append(connection_openings)
            for c in connection_openings: M.pipe_entities[c] = red
            if len(T) == k: break
        if len(T) != k: raise CannotDo(f"there is room for only {len(T)} flamethrower turrets with pipe connections")
        connected_fluid_network = B.pop(0); run_all = set(connected_fluid_network).union(*B)
        while B:
            for b in sorted(B, key=lambda b: min(math.dist(c, q) for c in b for q in connected_fluid_network)):
                i = len(M.ents)
                try: M.fluid_pipe(red, b, connected_fluid_network, red)
                except CannotJoin: continue
                connected_fluid_network |= b | {(math.floor(e["x"]), math.floor(e["y"])) for e in M.ents[i:] if e["name"] == "pipe"}; B.remove(b); break
            else: raise CannotDo("there is no free path to join the flamethrower turrets with pipes")
        options = {q for q in connected_fluid_network if any((q[0] + dx, q[1] + dy) not in M.occupied_tiles for dx, dy in STEP_DELTA.values())}
        if not options: raise CannotDo("there is no room for an inlet to the flamethrower turrets' pipes")
        c = min(options, key=lambda q: (math.dist(q, center_point), q)); E = T + [{"name": "pipe", "x": x + .5, "y": y + .5, "dir": 0} for x, y in sorted(run_all)] + M.ents
        return E, [{"c": list(c), "fluid_type": i} for i in sorted(p["accept_item"])], p["min"]
    def _field(self, n, k, center_point, area_box, enemy_attack):
        """A minefield between the protected area and the nearest nest. If it does not fit nearby, search twice as far."""
        try: return self._field_at(n, k, center_point, area_box, enemy_attack, 16)
        except CannotDo as e:
            if "there is room for only" not in str(e): raise
        return self._field_at(n, k, center_point, area_box, enemy_attack, 32)
    def _field_at(self, n, k, center_point, area_box, enemy_attack, R):
        x0, y0, x1, y1 = area_box; cx, cy = center_point; ax, ay = enemy_attack or center_point
        en = self._enemies()
        if en: ex, ey = min(en, key=lambda e: math.dist(e[:2], (ax, ay)))[:2]; front_edge = ex - ax, ey - ay      # the bounding box may be far from the belt that was attacked: use the nest nearest the attack
        else: front_edge = (ax - cx, ay - cy) if enemy_attack and (ax, ay) != (cx, cy) else (1, 0)
        eje = max(range(2), key=lambda i: abs(front_edge[i])); direction_sign = 1 if front_edge[eje] >= 0 else -1
        if enemy_attack: x0 = x1 = ax; y0 = y1 = ay
        border_tile = (x1, y1)[eje] if direction_sign > 0 else (x0, y0)[eje]
        bounds = (math.floor(x0) - R - 2, math.floor(y0) - R - 2, math.ceil(x1) + R + 2, math.ceil(y1) + R + 2)
        def safe_one():
            M = self.map_layout(bounds, own_entities=True); occupied_slot = self._available_space(M)(M.own_entities | M.curved_rails)
            en = [e for e in self._enemies(seen_only=False) if max(x0 - e[0], e[0] - x1, y0 - e[1], e[1] - y1) < R + e[2]]
            return lambda x, y: (x, y) not in M.occupied_tiles and (x, y) not in M.ore_resource and not occupied_slot(x - 2, y - 2, 5, 5) and all(math.dist((x + .5, y + .5), e[:2]) >= e[2] for e in en)
        fits_here = safe_one()
        C = [(x + .5, y + .5) for x in range(math.floor(x0) - R, math.ceil(x1) + R) for y in range(math.floor(y0) - R, math.ceil(y1) + R)
             if direction_sign * ((x + .5, y + .5)[eje] - border_tile) > 0 and 4 <= max(x0 - x - .5, x + .5 - x1, y0 - y - .5, y + .5 - y1) <= R and fits_here(x, y)]
        C.sort(key=lambda q: (math.dist(q, (ax, ay)), abs(q[1 - eje] - (ax, ay)[1 - eje])))
        if C:
            V = self.J('local s,f=game.surfaces.nauvis,game.forces.player local o={} for i,p in ipairs(helpers.json_to_table(%s)) do if s.can_place_entity{name="land-mine",position=p,force=f,build_check_type=defines.build_check_type.manual_ghost,forced=true} then o[#o+1]=i end end rcon.print(helpers.table_to_json(o))' % lua_text(C)); C = [C[i - 1] for i in l_(V)]
        def split_apart(L):
            S = []
            for q in L:
                if all(math.dist(q, p) >= 3 for p in S): S.append(q)
                if len(S) == k: break
            return S
        S = split_apart(C)
        if len(S) < k:      # an offset grid might make better use of an irregular gap
            S = max([S, *(split_apart(sorted(C, key=lambda q: (math.floor(q[0]) % 3, math.floor(q[1]) % 3) != (i, j))) for i in range(3) for j in range(3))], key=len)
        if len(S) < k: raise CannotDo(f"there is room for only {len(S)} land mines next to {n}")
        ini = self.handcraft_seconds
        def watch_area():
            if self.handcraft_seconds != ini:
                fits_here = safe_one(); still_remaining = sum(fits_here(math.floor(x), math.floor(y)) for x, y in S)
                if still_remaining < k: raise CannotDo(f"only {still_remaining} of the chosen spots are still safe after crafting")
        E = [{"name": "land-mine", "x": x, "y": y, "dir": 0} for x, y in S]; items_consumed = self.build_entities(E, on_placement=True, before_state=watch_area)
        t = self.new_one(site_kind="defence", item="land-mine", per_minute=k, destination_site=n, area_box=self._area_box_for(E), components=self._item_list(E))
        return f"PLACED: {t} is a field of {k} land mines that protect {n}, {self.where_at(t)}. They need no power or ammunition.", items_consumed
    def defend_area(self, n, k, entity_kind=None):
        """Places loaded turrets near recent attacks on a construction, or beside it toward the nearest nest if it has not been attacked. Stays out of nest range and holds the line when reinforcing."""
        if entity_kind is None: entity_kind = "gun-turret"
        mine_sites = entity_kind == "land-mine"
        if entity_kind not in ("gun-turret", "laser-turret", FLAMETHROWERS, "land-mine"): raise CannotDo(f"kind must be gun-turret, laser-turret, {FLAMETHROWERS} or land-mine")
        if not 1 <= k <= (50 if mine_sites else 12): raise CannotDo("between 1 and 50 land mines or between 1 and 12 turrets, depending on kind")
        f = self.F[n]; T = self.mod("craft_materials") or {}; is_defense = f["site_kind"] == "defence"; laser = entity_kind == "laser-turret"; fire_damage = entity_kind == FLAMETHROWERS
        if mine_sites or T.get(entity_kind, 0) < k:
            self.C.refresh_lookup()
            if not self.C.d["craft_recipes"].get(entity_kind, {}).get("ok"): raise CannotDo(f"{entity_kind} is not unlocked yet (technology {self.C.tec.get(entity_kind)})")
        mine_set = {(q[1], q[2]) for q in f["components"]}; A = self.mod("fallen_pieces").get("enemy_attacks") or []; A = [q[:2] for q in A if (q[0], q[1]) in mine_set][-12:] if isinstance(A, list) else []
        x0, y0, x1, y1 = (int(v) for v in f["area_box"])
        center_point = ((x0 + x1) / 2, (y0 + y1) / 2)
        if mine_sites: return self._field(n, k, center_point, f["area_box"], A[-1] if A else None)
        if A: a = A[-1]; A = [q for q in A if math.dist(q, a) < 12]; x0, y0, x1, y1 = (int(g(q[i] for q in A)) for g, i in ((min, 0), (min, 1), (max, 0), (max, 1)))
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; lim = 12 if is_defense else 9; en = self._enemies()
        pts = A or [(e["x"], e["y"]) for e in self.fallen_pieces().get(n, ()) if "x" in e and "y" in e] or ([p[1:3] for p in f["components"]] if is_defense and f.get("components") else [(cx, cy)])
        if (wrong_ones := min((p for q in pts if (p := self._in_danger(q[0], q[1], en, is_defense))), default=None)):
            d, r, nom = wrong_ones; raise CannotDo(f"{n} is within range of an enemy nest or worm ({nom} {d:.0f} tiles away{f', range {r:.0f} plus a margin of 2.5' if r else ''}): turrets placed safely outside its range cannot protect {n}; use clear_nests near {n}" + (f" or dismantle {n}" if is_defense else ""))
        M = self.map_layout((x0 - 16, y0 - 16, x1 + 16, y1 + 16)); occupied_tiles = self._available_space(M)(M.occupied_tiles); N = sorted(en, key=lambda q: math.dist(q[:2], (cx, cy)))[:1]
        nearby_location = [e for e in en if max(x0 - e[0], e[0] - x1, y0 - e[1], e[1] - y1) < e[2] + lim + 2]
        far_side = lambda x, y: max(x0 - x, x - x1, y0 - y, y - y1); C0 = [(x, y) for x in range(x0 - lim, x1 + lim + 1) for y in range(y0 - lim, y1 + lim + 1) if 2 <= far_side(x, y) <= lim and not occupied_tiles(x - 2, y - 2, 4, 4)]
        C = [q for q in C0 if all(math.dist(q, e[:2]) >= e[2] for e in nearby_location)]; danger = len(C) < len(C0)
        if is_defense and N: d0 = math.dist((cx, cy), N[0][:2]); C = [q for q in C if math.dist(q, N[0][:2]) >= d0]
        if fire_damage:
            if len(C) < k and danger: raise CannotDo(f"only {len(C)} safe spots next to {n}, outside the range of {N[0][3]}")
            enemy_nest = min(en, key=lambda e: (bool(e[3]), math.dist(e[:2], center_point)), default=None)
            E_, flu, min_value = self._flamethrower(M, C, k, center_point, (cx, cy) if A else None, enemy_nest[:2] if enemy_nest else None)
            items_consumed = self.build_entities(E_); t = self.new_one(site_kind="defence", item=entity_kind, per_minute=k, destination_site=n, fluid_items=flu, area_box=self._area_box_for(E_), components=self._item_list(E_))
            return f"PLACED: {t} is a group of {k} flamethrower turrets that protect {n}, {self.where_at(t)}. They share one pipe connection and need {self.combustible_items(self.F[t])}, with no ammunition or electricity. They fire in front of them and cannot shoot targets closer than {min_value:g} tiles.", items_consumed
        C.sort(key=(lambda q: math.dist(q, (cx, cy))) if is_defense or not N else (lambda q: math.dist(q, N[0][:2]) + 1.6 * far_side(q[0], q[1]))); S = []
        for q in C:
            if all(math.dist(q, p) >= 4 for p in S): S.append(q)
            if len(S) == k: break
        requested_items = k; k = min(k, len(S)); shortfall = "" if k == requested_items else f" You asked for {requested_items}: there is room for only {k} there" + (", because the rest is within range of an enemy nest or worm." if danger else ".")
        if not S: raise CannotDo(f"no safe spot for turrets next to {n}: the rest are within range of an enemy nest or worm (turrets placed there would be destroyed at once)" if danger else f"there is no room for turrets next to {n}")
        round_of_ammo = None if laser else self.ammo_items(T, 10 * k)
        kw = float(self.L('rcon.print(prototypes.entity["laser-turret"].electric_energy_source_prototype.drain * 60 / 1000)')) if laser else 0
        E = [{"name": entity_kind, "x": x, "y": y, "dir": 0} for x, y in S]; items_consumed = Counter(self.build_entities(E, extra={round_of_ammo: 10 * k} if round_of_ammo else None))
        area_box = [min(x for x, _ in S) - 1, min(y for _, y in S) - 1, max(x for x, _ in S) + 1, max(y for _, y in S) + 1]
        t = self.new_one(site_kind="defence", item=entity_kind if laser else "firearm-magazine", per_minute=k, connected_items=[] if laser else ["power"], destination_site=n, area_box=area_box, components=self._item_list(E))
        if laser:
            try: _, g = self.lit_lamp(t); items_consumed.update(g)
            except CannotDo:
                self.mod("tear_down", components=self.F[t]["components"], undo=True); self.F.pop(t); self.save_game(); raise
            note_text = f"They need electricity all the time ({kw:g} kW each at rest, {kw * k:g} kW total) and no ammunition."
        else:
            r = self.mod("put_in", object_item=round_of_ammo, amount_needed=10 * k, entity_kinds=["ammo-turret"], en=[list(q) for q in S], paid_amount=True)
            note_text = f"Loaded {r['n']} {round_of_ammo} ({r['n'] // k} each). They need no power."
        return f"PLACED: {t} is a group of {k} {entity_kind.replace('-', ' ')}s next to {n}, {self.where_at(t)}, " + ("on the safe side of where enemies attacked it in the last 20 minutes" if A and is_defense and N else "where enemies attacked it or its belts in the last 20 minutes" if A else "reinforcing it on the safe side (away from the nearest known enemy nest)" if N and is_defense else "on the side of the nearest known enemy nest" if N else "there is no known enemy nest") + ". " + note_text + shortfall, items_consumed
    def build_walls(self, n, layer_count):
        if type(layer_count) is not int or not 1 <= layer_count <= 3: raise CannotDo("layers must be an integer from 1 to 3")
        if is_field(self.F[n]): raise CannotDo(f"{n} is a land mine field and needs an open approach")
        if (m := next((k for k, f in self.F.items() if f["site_kind"] == "wall" and f.get("destination_site") == n), None)):
            missing_items = len(self.fallen_pieces().get(m, ())); raise CannotDo(f"{n} already has wall {m}" + (f", with {missing_items} missing pieces; repair puts them back" if missing_items else ""))
        f = self.F[n]; P = f["components"]
        if not P: raise CannotDo(f"{n} has no pieces to surround")
        b = self.J('''local s=game.surfaces.nauvis local x0,y0,x1,y1=math.huge,math.huge,-math.huge,-math.huge
         for _,q in pairs(helpers.json_to_table(%s)) do local p=prototypes.entity[q[1]] local e=s.find_entity(q[1],{q[2],q[3]}) local w,h=p.tile_width/2-.05,p.tile_height/2-.05 local d=q[4] or 0 if d%%8==4 then w,h=h,w end
          local b=e and e.bounding_box local a,c,x,y=q[2]-w,q[3]-h,q[2]+w,q[3]+h if b then a,c,x,y=b.left_top.x+.05,b.left_top.y+.05,b.right_bottom.x-.05,b.right_bottom.y-.05 end
          x0,y0,x1,y1=math.min(x0,a),math.min(y0,c),math.max(x1,x),math.max(y1,y) end rcon.print(helpers.table_to_json{math.floor(x0),math.floor(y0),math.floor(x1),math.floor(y1)})''' % lua_text(P))
        area_box = self._area_box(b[:2], b[2:], m=16); M = self.map_layout(area_box)
        d = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local o={v={},l={},o={}} local A={{%d,%d},{%d,%d}} local fl=math.floor
         local function tiles(e,t,k) local b=e.bounding_box for x=fl(b.left_top.x+.05),fl(b.right_bottom.x-.05) do for y=fl(b.left_top.y+.05),fl(b.right_bottom.y-.05) do t[#t+1]={x,y,k} end end end
         for _,e in pairs(s.find_entities_filtered{area=A,force=f,type={"transport-belt","underground-belt","splitter","loader","loader-1x1","pipe","pipe-to-ground","infinity-pipe","straight-rail"}}) do
          if e.type=="straight-rail" then tiles(e,o.v,e.direction%%8) else tiles(e,o.l,e.type:find("pipe") and "pipes" or "belts") end end
         for _,e in pairs(s.find_entities_filtered{area=A,type={"wall","gate","electric-pole","train-stop","rail-signal","rail-chain-signal"}}) do tiles(e,o.o) end rcon.print(helpers.table_to_json(o))''' % area_box)
        rail_segments = {(x, y): v for x, y, v in d["v"] or []}; occupied_set = {(x, y): l for x, y, l in d["l"] or []}; plan_steps = set(rail_segments) | M.curved_rails | M.natural | occupied_set.keys()
        blockers = (M.fixed_value - plan_steps) | set(map(tuple, d["o"] or ())); E, G, open_gaps = [], [], Counter()
        def go_around(open_end):
            """The ring and its bounding box. If open, the ring can meet neighboring buildings and skips wall segments where they stand."""
            x0, y0, x1, y1 = b[0] - 2, b[1] - 2, b[2] + 2, b[3] + 2; outer_ring, capped_end, long_items = set(), set(), set()
            for _ in range(layer_count):
                x0, y0, x1, y1 = x0 - 1, y0 - 1, x1 + 1, y1 + 1
                while True:
                    sides = [{(x0, y) for y in range(y0, y1 + 1)}, {(x, y0) for x in range(x0, x1 + 1)}, {(x1, y) for y in range(y0, y1 + 1)}, {(x, y1) for x in range(x0, x1 + 1)}]
                    if open_end:
                        for l, d_v in zip(sides, (N, 4, N, 4)): capped_end |= l & blockers; long_items |= {q for q in l if rail_segments.get(q) == d_v}
                        break
                    a, c, u, v = (bool(l & blockers) or any(rail_segments.get(q) == d_v for q in l) for l, d_v in zip(sides, (N, 4, N, 4)))
                    if not any((a, c, u, v)): break
                    x0, y0, x1, y1 = x0 - a, y0 - c, x1 + u, y1 + v
                    if not (M.is_inside((x0, y0)) and M.is_inside((x1, y1))): return None
                outer_ring |= set.union(*sides)
            return outer_ring, capped_end, long_items, [x0, y0, x1, y1]
        outer_ring, capped_end, long_items, (x0, y0, x1, y1) = go_around(False) or go_around(True)      # build a closed ring if possible, otherwise use what fits
        for x, y in sorted(outer_ring - M.natural):
            c = x, y; e = {"name": "stone-wall", "x": x + .5, "y": y + .5, "dir": 0}
            if c in capped_end: open_gaps["other buildings"] += 1
            elif c in long_items: open_gaps["rails"] += 1
            elif c in occupied_set: open_gaps[occupied_set[c]] += 1
            elif c in rail_segments and rail_segments[c] in GATE and c not in M.curved_rails: G.append({**e, "name": "gate", "dir": GATE[rail_segments[c]]})
            elif c in plan_steps: open_gaps["rails"] += 1
            else: E.append(e)
        if G:
            stock = (self.mod("craft_materials") or {}).get("gate", 0); found_ones = len(G) if self.C.d["craft_recipes"].get("gate", {}).get("ok") else stock
            if found_ones > stock and self.item_counts(self._cost_to_build(E + G), smelt_materials=True, force_action=False)[3] and not self.item_counts(self._cost_to_build(E + G[:stock]), smelt_materials=True, force_action=False)[3]: found_ones = stock
            open_gaps["rails without gates"] += max(0, len(G) - found_ones); E += G[:found_ones]
        if not E: raise CannotDo(f"no room for wall pieces around {n}")
        en = self._enemies()
        if (wrong_ones := min((p for e in E if (p := self._in_danger(e["x"], e["y"], en))), default=None)):
            d, r, nom = wrong_ones; raise CannotDo(f"the wall around {n} would be within range of an enemy nest or worm ({nom} {d:.0f} tiles away{f', range {r:.0f} plus a margin of 2.5' if r else ''})")
        items_consumed = self.build_entities(E); m = self.new_one(site_kind="wall", item="stone-wall", destination_site=n, area_box=[x0, y0, x1, y1], components=self._item_list(E), open_gaps=dict(+open_gaps))
        o = open_gaps.pop("other buildings", 0); h = sum(open_gaps.values()); o_t = f" It is not a closed ring: other buildings of yours stand in the line, so there is no wall at those {o} tiles and enemies can attack those buildings directly; wall or defend them too." if o else ""
        return f"PLACED: {m}: {self.wall_text(m)}.{o_t}" + (f" Enemies can walk in through the openings, {100 * h // (h + len(E))}% of the ring." if h else ""), items_consumed

    def wall_text(self, n, missing_items=0):
        f = self.F[n]; gates_placed = sum(p[0] == "gate" for p in f["components"]); h = f.get("open_gaps") or {}
        return f"wall around {f['destination_site']}, {len(f['components'])} pieces ({gates_placed} gates), {sum(h.values())} openings" + (" where " + ", ".join(f"{k} pass ({v})" for k, v in h.items()) if h else "") + (f", {missing_items} pieces missing" if missing_items else "")
    def _wave_sites(self, tx, ty, cx, cy, k, wrong_ones=()):
        """Positions for a wave of up to k turrets (rows of 4, every 2.2 tiles) at 15 tiles from (tx, ty) toward (cx, cy), trying 12..17 and the sides if land is scarce."""
        x0, y0, x1, y1 = math.floor(tx) - 28, math.floor(ty) - 28, math.ceil(tx) + 28, math.ceil(ty) + 28
        M = self.map_layout((x0, y0, x1, y1)); M.occupied_tiles |= set(wrong_ones)
        nc = self.J('local all_contents=remote.call("companero_ia","explored_terrain") local s,f=game.surfaces.nauvis,game.forces.player local o={} if not all_contents then for a=%d,%d do for b=%d,%d do if not f.is_chunk_charted(s,{a,b}) then o[#o+1]={a,b} end end end end rcon.print(helpers.table_to_json(o))' % (x0 // 32, x1 // 32, y0 // 32, y1 // 32))
        for a, b in (nc if isinstance(nc, list) else ()): M.occupied_tiles |= {(x, y) for x in range(max(x0, a * 32), min(x1 + 1, a * 32 + 32)) for y in range(max(y0, b * 32), min(y1 + 1, b * 32 + 32))}
        occupied_tiles = self._available_space(M)(M.occupied_tiles); vx, vy = cx - tx, cy - ty; ang0 = math.atan2(vy, vx) if math.hypot(vx, vy) > 1e-6 else math.pi
        nrows = math.ceil(k / 4); best_option = []
        for angle_degrees in (0, 25, -25, 50, -50, 75, -75, 100, -100, 125, -125, 150, -150, 180):
            a = ang0 + math.radians(angle_degrees); ux, uy = math.cos(a), math.sin(a); px, py = -uy, ux
            for dist in (15, 14, 16, 13, 17, 12):
                S = []
                for i in range(k):
                    r, c = divmod(i, 4); nr = min(4, k - 4 * r)
                    lat = (c - (nr - 1) / 2) * 2.2; rad = dist + (r - (nrows - 1) / 2) * 2.2
                    fx, fy = tx + ux * rad + px * lat, ty + uy * rad + py * lat; bx, by = round(fx), round(fy)
                    lim = 18.0 if r == 0 else 20.5; pos = None
                    for dx, dy in sorted(((dx, dy) for dx in range(-2, 3) for dy in range(-2, 3)), key=lambda q: (bx + q[0] - fx) ** 2 + (by + q[1] - fy) ** 2):
                        x, y = bx + dx, by + dy
                        if occupied_tiles(x - 1, y - 1, 2, 2): continue
                        if any(abs(x - qx) < 2 and abs(y - qy) < 2 for qx, qy in S): continue
                        if 4 <= math.hypot(x - tx, y - ty) <= lim: pos = (x, y); break
                    if pos: S.append(pos)
                if not any(math.hypot(x - tx, y - ty) <= 18.0 for x, y in S): continue
                if len(S) == k: return S
                if len(S) > len(best_option): best_option = S
        return best_option
    def _tank_attack(self, k, run_for, area_box, entity_group, far_side, max_min):
        current_status = lambda: self.mod("attack_status", tanks_used=True)
        if current_status().get("phase") == "enemy_attack": raise CannotDo("a tank attack is already running")
        def plan():
            st = self.mod("tank_plan", k=k, area_box=area_box, entity_group=entity_group, far_side=far_side)
            if st.get("error"): raise CannotDo(st["error"])
            run_for(10 / 60, lambda: current_status().get("phase") != "plan")
            st = current_status()
            if st.get("error"): raise CannotDo(st["error"])
            if st.get("phase") != "ready_now": raise CannotDo("no tank route to the enemy group")
            return st
        try:
            st = plan(); T = self.mod("craft_materials") or {}; power_draw = st["combustible_items"]
            first_one = {"rocket-fuel": 0, "solid-fuel": 1, "coal": 2}
            sort_order = sorted(power_draw, key=lambda i: (first_one.get(i, 3), -power_draw[i], i))
            available_amount = {i: T.get(i, 0) for i in sort_order}; fuel_material, deficits = [], []
            for segment_length in st["long_ones"]:
                missing_now = 600_000 * (60 * max_min + max(30, segment_length / 8)); load_amount = {}
                for i in sort_order:
                    q = min(available_amount[i], math.ceil(missing_now / power_draw[i]))
                    if q: load_amount[i] = q; available_amount[i] -= q; missing_now = max(0, missing_now - q * power_draw[i])
                    if not missing_now: break
                fuel_material.append(load_amount); deficits.append(missing_now)
            normal, explosive_ammo = "cannon-shell", "explosive-cannon-shell"
            round_of_ammo = next((b for min_value in (60, 20) for b in (normal, explosive_ammo) if T.get(b, 0) >= min_value * k), normal)
            found_ones = T.get(round_of_ammo, 0); amounts = (min(60 * k, found_ones),) if found_ones >= 20 * k else (60 * k, 20 * k)
            source_points = [i for i in ("coal", "solid-fuel", "rocket-fuel", "wood") if i in sort_order] if any(deficits) else [None]
            if not source_points: raise CannotDo("not enough burnable fuel for the tank trip")
            latest_entry = None
            for total in amounts:
                for fuel in source_points:
                    loaded_ammo = [dict(c) for c in fuel_material]
                    for c, missing_now in zip(loaded_ammo, deficits):
                        if missing_now: c[fuel] = c.get(fuel, 0) + math.ceil(missing_now / power_draw[fuel])
                    request_action = Counter({"tank": k, round_of_ammo: total})
                    for c in loaded_ammo: request_action.update(c)
                    try: items_consumed, prepare_game, charge_cost = self._pay(request_action, on_placement=True, tanks_used=True)
                    except CannotDo as e: latest_entry = e; continue
                    break
                else: continue
                break
            else: raise latest_entry
            prepare_game()
            if prepare_game.completed_work: plan()
            T = self.mod("craft_materials") or {}
            if any(T.get(i, 0) < q for i, q in items_consumed.items()): raise CannotDo("stock changed while preparing the tank attack")
            r = self.mod("place_tanks", round_of_ammo=round_of_ammo, loaded_ammo=loaded_ammo, fuel_material=sort_order, ammo_items=[total // k + (i < total % k) for i in range(k)])
            if r.get("error"): raise CannotDo(r["error"])
            payment = charge_cost()
            self.mod("activate_tanks", health_value=payment.get("health_value") or [], limit_value=round(max_min * 3600))
            run_for(max_min + 2, lambda: current_status().get("phase") != "enemy_attack")
            return current_status()
        finally:
            self.mod("collect_attack", tanks_used=True, fin=True)
    def clear_enemy_nests(self, n, k, run_for, tanks_used=False):
        """Destroys a group of known nests and worms near construction n, advancing in waves of k turrets and picking them up afterward."""
        max_response_tokens = 4 if tanks_used else 20
        if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= max_response_tokens: raise CannotDo(f"{'tanks' if tanks_used else 'turrets'} must be an integer between 1 and {max_response_tokens}")
        if tanks_used and (t := self._blocked("tank")): raise CannotDo("tank is not unlocked yet" + t)
        map_point = None if n in self.F else tuple(int(v) for v in n.split(",")); inserter_reach = 60 if map_point else 150      # map point: consider only enemies at that location
        x0, y0, x1, y1 = map_point * 2 if map_point else self.F[n]["area_box"]; cx, cy = self.center_point() if map_point else ((x0 + x1) / 2, (y0 + y1) / 2)
        distance_to_box = lambda x, y: math.hypot(max(x0 - x, 0, x - x1), max(y0 - y, 0, y - y1))
        en0 = self._enemies(); far_from = (lambda x, y: math.dist((x, y), (cx, cy))) if map_point else distance_to_box      # approach a map point from the base
        # start with the enemies blocking repairs, even far from the center: repair points to them
        cap_pipe_end = [(math.dist(e[:2], (q["x"], q["y"])), e, q) for q in self.fallen_pieces().get(n, ()) for e in en0 if self._in_danger(q["x"], q["y"], [e], q.get("entity_kind") in ("ammo-turret", "electric-turret") or "turret" in q["name"])]
        if cap_pipe_end:
            _, seed, q = min(cap_pipe_end, key=lambda z: z[0]); cx, cy = q["x"], q["y"]; bad_ones = {e[:2] for _, e, _ in cap_pipe_end}; far_from = lambda x, y: ((x, y) not in bad_ones, math.dist((x, y), (cx, cy)))
        else: seed = min((e for e in en0 if distance_to_box(e[0], e[1]) <= inserter_reach), key=lambda e: distance_to_box(e[0], e[1]), default=None)
        if not seed: raise CannotDo(f"no known enemy nest or worm within {inserter_reach} tiles of {n}")
        entity_group, remainder, pile = [seed], [e for e in en0 if e is not seed], [seed]
        while pile:
            a = pile.pop(); vec = [e for e in remainder if math.dist(e[:2], a[:2]) < 30]
            for e in vec: remainder.remove(e)
            pile += vec; entity_group += vec
        es_de = lambda e, L: any(e[4] == g[4] and math.dist(e[:2], g[:2]) < .5 for g in L)
        still_remaining = lambda en: [g for g in entity_group if es_de(g, en)]
        MAX_MIN = 6.0; attacks_per_minute = 0.0
        owners = lambda L: ", ".join(f"{c} {nom}" for nom, c in Counter(e[4] for e in L).most_common())
        if tanks_used:
            sort_order = sorted(entity_group, key=lambda e: far_from(*e[:2])); up_to = lambda c: math.hypot(max(c[0] - seed[0], 0, seed[0] - c[2]), max(c[1] - seed[1], 0, seed[1] - c[3]))
            goes_out = min([f["area_box"] for f in self.F.values()] or [list(self.center_point()) * 2], key=up_to) if map_point else self.F[n]["area_box"]; far_side = up_to(goes_out)      # approach a point from the nearest construction
            st = self._tank_attack(k, run_for, goes_out, sort_order, far_side > 150, MAX_MIN)
            active_entities = still_remaining(self._enemies()); casualties = [e for e in entity_group if e not in active_entities]
            outcome = "CLEARED:" if not active_entities else "STOPPED:"
            health_value = ", ".join(f"{s:.1%}" for s in st.get("health_value") or []) or "none"
            return (f"{outcome} destroyed {owners(casualties) or 'none'} near {n} ({st['ticks'] / 3600:.1f} min). "
                    f"Still standing: {owners(active_entities) or 'none'}. Lost {st['lost_items']} tank{'s' if st['lost_items'] != 1 else ''}, used {st['shots_fired']} {st['round_of_ammo']}. "
                    f"Returned tank health: {health_value}. {st['reason_code']}." + (f" There were up to {st['biter_count']} biters and spitters around a tank at once: that many destroy tanks in seconds, and waves of many gun turrets hold better against them." if st["lost_items"] and (st.get("biter_count") or 0) >= 20 else ""))
        active_entities, skipped_over, attack_waves, no_casualties, lost_entities, used_entities = list(entity_group), set(), 0, 0, 0, Counter()
        reason_code, last_ammo_round, biter_count = "", "firearm-magazine", 0
        # stock up for several waves before starting: pausing to craft between waves gives the nest time to recover
        T = self.mod("craft_materials"); T = T if isinstance(T, dict) else {}
        for j in range(min(3, 1 + len(entity_group) // 4), 1, -1):
            request_action = {"gun-turret": j * k, "firearm-magazine": 0 if T.get("piercing-rounds-magazine", 0) >= 10 * j * k else 10 * j * k}
            if all(T.get(i, 0) >= n for i, n in request_action.items()): break
            try: _, prepare_game, _ = self._pay(request_action)
            except CannotDo: continue
            prepare_game(); break
        try:
            while active_entities:
                if MAX_MIN - attacks_per_minute <= .05: reason_code = "reached the 6-minute limit"; break
                cands = sorted((g for g in active_entities if g[:2] not in skipped_over), key=lambda g: far_from(g[0], g[1]))
                if not cands:
                    if not attack_waves: raise CannotDo(f"no free ground within reach of the enemy group near {n}")
                    reason_code = "no free ground within reach of the remaining targets"; break
                t = cands[0]; tx, ty = t[0], t[1]; bad_exits = set(); S = None
                for _ in range(3):
                    S = self._wave_sites(tx, ty, cx, cy, k, bad_exits)
                    if not S: break
                    m = len(S); T = self.mod("craft_materials"); T = T if isinstance(T, dict) else {}
                    round_of_ammo = last_ammo_round = self.ammo_items(T, 10 * m)
                    try: self.build_entities([{"name": "gun-turret", "x": x, "y": y, "dir": 0} for x, y in S], extra={round_of_ammo: 10 * m}, enemy_attack=True); break
                    except CannotDo as e:
                        if "the game refuses these pieces" in str(e):
                            bad_exits |= {(x + dx, y + dy) for x, y in S for dx in (-1, 0) for dy in (-1, 0)}; S = None; continue
                        if not attack_waves: raise
                        reason_code = f"ran out of turrets or ammunition ({e})"; S = None; break
                if reason_code: break
                if not S: skipped_over.add(t[:2]); continue
                attack_waves += 1; m = len(S); loaded_items = 0
                biter_count = int(self.L('rcon.print(game.surfaces.nauvis.count_entities_filtered{type="unit",force="enemy",position={%f,%f},radius=50})' % (sum(q[0] for q in S) / m, sum(q[1] for q in S) / m)) or 0)
                try:
                    loaded_items = self.mod("put_in", object_item=round_of_ammo, amount_needed=10 * m, entity_kinds=["ammo-turret"], en=[list(q) for q in S], paid_amount=True)["n"]
                    st = {"v": m, "cb": m, "r": 1, "u": 0}
                    for _ in range(8):
                        if (q := MAX_MIN - attacks_per_minute) <= 0: break
                        attacks_per_minute += run_for(min(5 / 60, q)); st = self.mod("attack_status")
                        if not st["v"] or (not st["r"] and not st["u"]) or (not st["cb"] and not st["u"]): break
                    while st["v"] and st["u"] and (q := MAX_MIN - attacks_per_minute) > 0:
                        attacks_per_minute += run_for(min(5 / 60, q)); st = self.mod("attack_status")
                finally:
                    rec = self.mod("collect_attack")
                    dev = rec.get("returned_amount") if isinstance(rec.get("returned_amount"), dict) else {}
                    lost_entities += max(0, m - dev.get("gun-turret", 0))
                    used_entities[round_of_ammo] += max(0, loaded_items - dev.get(round_of_ammo, 0))
                current_enemies = self._enemies(); new_survivors = still_remaining(current_enemies)
                if len(new_survivors) < len(active_entities): no_casualties = 0; skipped_over.clear()
                else: no_casualties += 1
                active_entities = new_survivors
                if active_entities and no_casualties >= 2: reason_code = "2 waves in a row destroyed nothing"; break
        finally:
            self.mod("collect_attack", fin=True)
        el = attacks_per_minute; at_end = self._enemies(); active_entities = still_remaining(at_end)
        ammo_text = ", ".join(f"{c} {b}" for b, c in used_entities.items() if c) or f"0 {last_ammo_round}"
        other_items = [e for e in at_end if not es_de(e, entity_group) and distance_to_box(e[0], e[1]) <= inserter_reach]
        extra_ones = f" ({len(other_items)} more known enemy nests or worms remain within {inserter_reach} tiles of {n}.)" if other_items else ""
        if not active_entities:
            return f"CLEARED: destroyed {owners(entity_group)} near {n} in {attack_waves} wave{'s' * (attack_waves != 1)} ({el:.1f} min). Lost {lost_entities} gun-turret, used {ammo_text}.{extra_ones}"
        few_items = ""
        if lost_entities and attack_waves and biter_count:
            piercing_ammo_in_stock = (self.mod("craft_materials") or {}).get("piercing-rounds-magazine", 0)
            few_items = f" There were {biter_count} biters and spitters around the last wave of {k} turrets: they destroy a wave that cannot kill them fast enough." + (f" It used {last_ammo_round}; piercing-rounds-magazine hits much harder and is used by itself when stock has {10 * k} for a wave (there are {piercing_ammo_in_stock}{', and ' + ' and '.join(makes_items) + ' makes it: connect it to stock' if (makes_items := [q for q, g in self.F.items() if g['item'] == 'piercing-rounds-magazine' and g['goes_out'] and g['site_kind'] == 'factory' and not g.get('storage_chest') and g.get('destination_site') != 'stock'][:2]) else ''})." if last_ammo_round != "piercing-rounds-magazine" else "") + (" More turrets per wave (up to 20) also kill faster." if k < 20 else "")
        return f"STOPPED: {reason_code or 'attack ended'}; destroyed {len(entity_group) - len(active_entities)} of {len(entity_group)} near {n} in {attack_waves} wave{'s' * (attack_waves != 1)} ({el:.1f} min). Still standing: {owners(active_entities)}. Lost {lost_entities} gun-turret, used {ammo_text}.{few_items}{extra_ones}"
    def _known(self, chunks):
        """{(cx, cy): number of surveyed chunks out of the 841 (29x29) around each chunk}."""
        L = sorted(set(chunks))
        if not L: return {}
        r = self.J('local s,f=game.surfaces.nauvis,game.forces.player local all_contents=remote.call("companero_ia","explored_terrain") local m,o={},{} local function ok(a,b) local k=a*100000+b local z=m[k] if z==nil then local c={a,b} z=f.is_chunk_charted(s,c) or (all_contents and s.is_chunk_generated(c)) or false m[k]=z end return z end for _,q in pairs(helpers.json_to_table(%s)) do local a,b,v=q[1],q[2],0 for i=-14,14 do for j=-14,14 do if ok(a+i,b+j) then v=v+1 end end end o[#o+1]=v end rcon.print(helpers.table_to_json(o))' % lua_text([list(c) for c in L]))
        return dict(zip(L, r)) if isinstance(r, list) else {}
    def radar(self, toward_point):
        """A powered radar at the edge of the base on the specified side."""
        T = self.mod("craft_materials"); T = T if isinstance(T, dict) else {}
        if not self.C.d["craft_recipes"].get("radar", {}).get("ok") and not T.get("radar"): raise CannotDo("radar is not unlocked yet:" + self._blocked("radar"))
        dirs = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0), "base": (0, 0)}
        if toward_point not in dirs: raise CannotDo("toward is north, south, east, west or base")
        cx, cy = self.center_point(); P = self.power_poles((cx - 400, cy - 400, cx + 400, cy + 400)); lit_lamp = Counter({p[2]: p[5] for p in P if p[5]})
        if not lit_lamp: raise CannotDo("a radar needs electricity and there is no network with generators; build a power_plant first")
        red = lit_lamp.most_common(1)[0][0]
        N = self.J('local all_contents=remote.call("companero_ia","explored_terrain") local o={} for _,e in pairs(game.surfaces.nauvis.find_entities_filtered{type={"unit-spawner","turret"},force="enemy"}) do if all_contents or game.forces.player.is_chunk_charted(game.surfaces.nauvis,{math.floor(e.position.x/32),math.floor(e.position.y/32)}) then o[#o+1]={e.position.x,e.position.y} end end rcon.print(helpers.table_to_json(o))'); N = N if isinstance(N, list) else []
        seg = [p for p in P if p[2] == red and all(math.dist(p[:2], q) >= 60 for q in N)]
        if not seg: raise CannotDo("no free spot for a radar near the poles of that side of the base" + (" that is far enough from the enemy nests" if N else ""))
        def on_side(h):
            dx, dy = dirs[h]
            if h == "base": d0 = min(math.dist(p[:2], (cx, cy)) for p in seg); return sorted((p for p in seg if math.dist(p[:2], (cx, cy)) <= d0 + 120), key=lambda p: math.dist(p[:2], (cx, cy)))
            b = max(p[0] * dx + p[1] * dy for p in seg); return sorted((p for p in seg if b - (p[0] * dx + p[1] * dy) <= 120 or (p[0] - cx) * dx + (p[1] - cy) * dy >= 0), key=lambda p: (-(p[0] * dx + p[1] * dy), math.dist(p[:2], (cx, cy))))
        ch = lambda p: {(a, b) for a in {(math.floor(p[0]) - 10) // 32, (math.floor(p[0]) + 10) // 32} for b in {(math.floor(p[1]) - 10) // 32, (math.floor(p[1]) + 10) // 32}}
        facing_side = on_side(toward_point); K = self._known({c for p in seg for c in ch(p)}); upper_cap = 841 - 15
        seen_items, best_value, no_room = [], 841, False
        for p in facing_side:
            if any(math.dist(p[:2], q) < 12 for q in seen_items): continue
            if (mv := min(K[c] for c in ch(p))) > upper_cap: best_value = min(best_value, mv); continue
            seen_items.append(p[:2]); x0, y0 = math.floor(p[0]), math.floor(p[1]); M = self.map_layout((x0 - 14, y0 - 14, x0 + 14, y0 + 14))
            C0 = [(x, y) for x in range(x0 - 10, x0 + 11) for y in range(y0 - 10, y0 + 11) if not any((x + i, y + j) in M.occupied_tiles or (x + i, y + j) in M.ore_resource for i in range(-2, 3) for j in range(-2, 3))]
            C = [(x, y) for x, y in C0 if K[x // 32, y // 32] <= upper_cap]
            if C: break
            if C0: best_value = min(best_value, *(K[x // 32, y // 32] for x, y in C0))
            else: no_room = True
            if len(seen_items) == 30: raise CannotDo("no free spot for a radar near the poles of that side of the base")
        else:
            if no_room: raise CannotDo("no free spot for a radar near the poles of that side of the base" + (" that is far enough from the enemy nests" if N else ""))
            other_items = [h for h in ("north", "south", "east", "west") if h != toward_point and any(min(K[c] for c in ch(p)) <= upper_cap for p in on_side(h))]
            where_at = "around the base" if toward_point == "base" else f"on the {toward_point} side of the base"
            fin = f"; unexplored land remains within reach on the {', '.join(other_items)} side{'s' if len(other_items) > 1 else ''}" if other_items else "; the rest of the base is also explored within reach of its poles"
            raise CannotDo(f"{'all land' if best_value >= 841 else 'almost all land'} within reach of the poles {where_at} is already explored ({best_value} of 841 pieces of land known{'' if best_value >= 841 else f', only {841 - best_value} left'}), so a radar there would uncover {'nothing new' if best_value >= 841 else 'almost nothing'}{fin}")
        x, y = min(C, key=lambda c: math.dist(c, p[:2])); v = K[x // 32, y // 32]; E_ = [{"name": "radar", "x": x + .5, "y": y + .5, "dir": 0}]; g = Counter(self.build_entities(E_)); n = self.new_one(site_kind="radar", item="radar", per_minute=0, connected_items=[], area_box=self._area_box_for(E_), components=self._item_list(E_)); self.instant()
        try: g.update(self.lit_lamp(n)[1]); t = " It has power."
        except CannotDo as e: t = f" But it has no power yet: {e}. Use power on {n}."
        return f"PLACED: {n} is a radar {self.where_at(n)}.{t} {v} of the 841 pieces of land (32x32 tiles) within its reach are already known; {'once powered, ' if 'no power' in t else ''}it uncovers the other {841 - v} at about one every half minute; wait and look at the status.", dict(g)
    def explore(self, n):
        """Radar progress: what it has revealed and what it can still reach."""
        x, y = self.F[n]["components"][0][1:3]
        r = self.J('local s,f=game.surfaces.nauvis,game.forces.player local all_contents=remote.call("companero_ia","explored_terrain") local e=s.find_entity("radar",{%s,%s}) local a,b=math.floor(%s/32),math.floor(%s/32) local v=0 for i=-14,14 do for j=-14,14 do local c={a+i,b+j} if f.is_chunk_charted(s,c) or (all_contents and s.is_chunk_generated(c)) then v=v+1 end end end rcon.print(helpers.table_to_json{v=v,w=e and e.status==defines.entity_status.working or false,p=e and e.energy>0 or false,e=e~=nil})' % (x, y, x, y))
        est = "is NOT exploring, because the radar itself is gone" if not r["e"] else ("has no electricity" if r["v"] >= 841 else "is NOT exploring, for lack of electricity") if not (r["w"] or r["p"]) else "has finished exploring (nothing new left within its reach)" if r["v"] >= 841 else "is exploring"
        return f" It {est}: {r['v']} of the 841 pieces of land (32x32 tiles) within its reach are known."
    def mining_drill_entities(self):
        """[[x, y, ore type, ore share, depletion per minute, output per minute], ...] for each drill. Ore in range of multiple drills is shared among them."""
        d = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local T,U={},{}
         for _,e in pairs(s.find_entities_filtered{type="mining-drill",force=f}) do local P=e.prototype local c=P.resource_categories or {} if not c["basic-fluid"] then local L,Q,V={},{},{} for _,m in pairs(s.find_entities_filtered{type="resource",area=e.mining_area}) do local mp=m.prototype.mineable_properties if c[m.prototype.resource_category] and not m.prototype.infinite_resource then local k=m.position.x..","..m.position.y U[k]=(U[k] or 0)+1 L[#L+1]={k,m.amount,m.name,mp.mining_time} Q[m.name]=(Q[m.name] or 0)+m.amount end end
          local it,n="",0 for k,v in pairs(Q) do if v>n then it,n=k,v end end local mt=1 for _,q in pairs(L) do if q[3]==it then mt=q[4] end end local speed_now=60*P.mining_speed*(1+(e.speed_bonus or 0))/mt local ok,g=pcall(function() return P.resource_drain_rate_percent end) T[#T+1]={e.position.x,e.position.y,it,speed_now*(ok and g or 100)/100,speed_now*(1+(e.productivity_bonus or 0)),L} end end
         local o={} for _,t in pairs(T) do local a=0 for _,q in pairs(t[6]) do if q[3]==t[3] then a=a+q[2]/U[q[1]] end end o[#o+1]={t[1],t[2],t[3],a,t[4],t[5]} end rcon.print(helpers.table_to_json(o))''')
        return d if isinstance(d, list) else []
    def reserves(self):
        """The same by mine: {mine, or None for standalone drills: {ore type: [[ore, depletion, output], ...]}}."""
        origin = {(p[1], p[2]): n for n, f in self.F.items() if f["site_kind"] == "mine" for p in f["components"] if "mining-drill" in p[0]}; r = {}
        for x, y, it, a, g, v in self.mining_drill_entities():
            n = origin.get((x, y)); r.setdefault(n, {}).setdefault(it or (self.F[n]["item"] if n else ""), []).append([a, g, v])
        return r
    @staticmethod
    def pace_at(L, h):
        """Output per minute of those drills after h in-game hours of uninterrupted operation."""
        return sum(v for a, g, v in L if a > 0 and a >= g * 60 * h)
    @staticmethod
    def lasts_for(L):
        """(hours until output halves, hours until depletion) with continuous operation."""
        H = sorted((a / g / 60, v) for a, g, v in L if a > 0 and g > 0); tot = sum(v for _, v in H); is_outside = 0
        for h, v in H:
            is_outside += v
            if is_outside >= tot / 2: return h, H[-1][0]
        return 0, 0
    def reserve_text(self, L):
        """Ore left under the drills in a mine and how long it will last, for the AI."""
        q = sum(a for a, _, _ in L)
        if q < 1: return "Nothing is left under its drills: dismantle it, which returns its pieces"
        m, f = self.lasts_for(L); t = lambda h: f"{h * 60:.0f} min" if h < 1 else f"{h:.1f} h" if h < 10 else f"{h:.0f} h"; s = sum(a <= 0 for a, _, _ in L)
        return f"About {f'{q / 1000:.{0 if q >= 10000 else 1}f}k' if q >= 1000 else f'{q:.0f}'} ore left under its drills: without pause it " + (f"runs out in {t(f)} of game" if f <= m * 1.05 else f"gives half of what it gives now in {t(m)} of game, and nothing in {t(f)}") + (f". {s} of its {len(L)} drills already have none" if s else "")
    def ore_patch(self, *mine_sites):
        """Ore patch worked by one or more mines: total ore remaining, how much is outside drill coverage, and how many more drills fit."""
        item = self.F[mine_sites[0]]["item"]; K = [self.F[n]["area_box"] for n in mine_sites]; a, b = (min(k[i] for k in K) for i in (0, 1)); c, e = (max(k[i] for k in K) for i in (2, 3)); R = 160
        d = self.J('''local all_contents=remote.call("companero_ia","explored_terrain") local s,f=game.surfaces.nauvis,game.forces.player local o={v={},a={}} local A={{%d,%d},{%d,%d}}
         for _,e in pairs(s.find_entities_filtered{type="resource",area=A}) do local es=false for _,q in pairs(e.prototype.mineable_properties.products or {}) do if q.name=="%s" then es=true end end if es and (all_contents or f.is_chunk_charted(s,{math.floor(e.position.x/32),math.floor(e.position.y/32)})) then o.v[#o.v+1]={math.floor(e.position.x),math.floor(e.position.y),e.amount} end end
         for _,e in pairs(s.find_entities_filtered{type="mining-drill",area=A,force=f}) do local a=e.mining_area o.a[#o.a+1]={a.left_top.x,a.left_top.y,a.right_bottom.x,a.right_bottom.y} end rcon.print(helpers.table_to_json(o))''' % (a - R, b - R, c + R, e + R, item))
        N = {(x, y): q for x, y, q in (d["v"] if isinstance(d["v"], list) else [])}; missing_items = set(N); pile = [q for q in N if any(k[0] - 8 <= q[0] <= k[2] + 8 and k[1] - 8 <= q[1] <= k[3] + 8 for k in K)]; missing_items -= set(pile); ore_patch = set(pile)
        while pile: x, y = pile.pop(); k = {(x + i, y + j) for i in range(-3, 4) for j in range(-3, 4)} & missing_items; missing_items -= k; ore_patch |= k; pile += k
        if not ore_patch: return ""
        already_now = {q for x0, y0, x1, y1 in (d["a"] if isinstance(d["a"], list) else []) for x in range(math.floor(x0), math.ceil(x1)) for y in range(math.floor(y0), math.ceil(y1)) if (q := (x, y)) in ore_patch}; sin = {q for q in ore_patch - already_now if N[q] >= 100}; k = 0
        if sin:
            X, Y = [q[0] for q in sin], [q[1] for q in sin]; occupied_tiles = set(self.map_layout((min(X) - 4, min(Y) - 4, max(X) + 4, max(Y) + 4)).occupied_tiles)
            for y in range(min(Y) - 2, max(Y) + 1):
                for x in range(min(X) - 2, max(X) + 1):
                    z = {(x + i, y + j) for i in range(3) for j in range(3)}
                    if not z & occupied_tiles and sum((x + i, y + j) in sin for i in range(-1, 4) for j in range(-1, 4)) >= 9: k += 1; occupied_tiles |= z
        is_outside = sum(N[q] for q in ore_patch - already_now); another_one = (getattr(self, "nearby_ore_patch", None) or {}).get(item)
        return f"Its whole patch has {sum(N[q] for q in ore_patch) / 1000:.0f}k {item} left, {is_outside / 1000:.0f}k of it out of reach of your drills. " + (f"There is ground for {k} more drills at most, and their belts need some of it" if k else f"No more drills fit on it, so more {item} means another patch") + (f". Free patch nearest to the base: {another_one}" if another_one else f". No free patch of {item} is known" if not k else "") + "."
    def free_ore_patches(self, split_apart=False):
        """Known undrilled ore patches and free oil wells within 1000 tiles of the base: messages (or (mineable, others) if split_apart=True)."""
        cx, cy = self.center_point()
        d = self.J('''local all_contents=remote.call("companero_ia","explored_terrain") local s,f=game.surfaces.nauvis,game.forces.player local cats=prototypes.entity["electric-mining-drill"].resource_categories or {} local o={} local m={}
         for _,e in pairs(s.find_entities_filtered{type="mining-drill",force=f}) do local ec=e.prototype.resource_categories or {} for c in pairs(cats) do if ec[c] then m[math.floor(e.position.x/32).." "..math.floor(e.position.y/32)]=true end end end
         for _,e in pairs(s.find_entities_filtered{type="resource",position={%d,%d},radius=1000}) do local x,y=math.floor(e.position.x/32),math.floor(e.position.y/32) if all_contents or f.is_chunk_charted(s,{x,y}) then local mp=e.prototype.mineable_properties local fl=e.prototype.resource_category=="basic-fluid" if not fl then for _,pr in pairs(mp.products or {}) do if pr.type=="fluid" then fl=true end end end
          if not fl or s.count_entities_filtered{type="mining-drill",position=e.position,radius=1.5,limit=1}==0 then local k=e.name.." "..x.." "..y local q=o[k] if q==nil then q={n=e.name,x=x,y=y,a=0,c=0,sx=0,sy=0,t=not fl and (m[x.." "..y] or false) or false,ok=cats[e.prototype.resource_category] and not mp.required_fluid or false,rf=mp.required_fluid,fl=fl} o[k]=q end q.a=q.a+e.amount q.c=q.c+1 q.sx=q.sx+e.position.x q.sy=q.sy+e.position.y end end end
         local z={} for _,q in pairs(o) do z[#z+1]=q end rcon.print(helpers.table_to_json(z))''' % (cx, cy)); T = {(q["n"], q["x"], q["y"]): q for q in d} if isinstance(d, list) else {}; r, other_options = [], []
        while T:
            k = next(iter(T)); pile = [k]; v = [T.pop(k)]
            while pile: i, x, y = pile.pop(); c = [z for a in (-1, 0, 1) for b in (-1, 0, 1) if (z := (i, x + a, y + b)) in T]; v += [T.pop(z) for z in c]; pile += c
            if any(q["t"] for q in v): continue
            c = sum(q["c"] for q in v); a = sum(q["a"] for q in v); x, y = round(sum(q["sx"] for q in v) / c), round(sum(q["sy"] for q in v) / c); fl = v[0].get("fl") or k[0] in self.C.d["fluid_items"]; req = v[0].get("rf")
            (r if v[0].get("ok") and not fl else other_options).append((a, f"{k[0]}, {c} wells around ({x},{y})" if fl else f"{v[0]['n']} {a / 1000:.0f}k{f' (needs {req})' if req else ''} around ({x},{y})", math.dist((x, y), (cx, cy))))
        fmt = lambda L: [f"{t}, {d:.0f} tiles away" for _, t, d in sorted(L, key=lambda q: q[2])[:10]]; self.nearby_ore_patch = {}
        for _, t, u in sorted(r, key=lambda q: q[2]): self.nearby_ore_patch.setdefault(t.split(" ")[0], f"{t.split(' ', 1)[1]}, {u:.0f} tiles away")
        return (fmt(r), fmt(other_options)) if split_apart else fmt(r + other_options)
    def turret_entities(self, n): f = self.F[n]; en = [p[1:3] for p in f.get("components", ()) if "turret" in p[0]]; return self.mod("turret_entities", entity_kind={"laser-turret": "electric-turret", FLAMETHROWERS: "fluid-turret"}.get(f["item"], "ammo-turret"), **({"en": en} if en else {"area": [f["area_box"][:2], f["area_box"][2:]]}))
    def active_mines(self, n):
        P = [p[1:3] for p in self.F[n]["components"] if p[0] == "land-mine"]
        return self.mod("turret_entities", entity_kind="land-mine", en=P)["n"] if P else 0
    def mines_text(self, n, active_ones=None):
        f = self.F[n]; k = self.active_mines(n) if active_ones is None else active_ones; protect_site = f" that protect {f['destination_site']}" if f.get("destination_site") else ""
        return f"{k} of {f['per_minute']} land mines left{protect_site}. The repair action lays spent mines again"
    exhausted_sites = {}; use_blueprint = None      # use_blueprint: the blueprint being connected, which can use its own reserved tiles
    def attacked_sites(self, S):
        """[(construction, separate attacks, entities)] for places enemies revisited in the last 3 hours, most attacks first."""
        S = {tuple(int(v) for v in k.split(",")): L for k, L in S or []}; r = {}
        if not S: return []
        C = {k: Counter() for k in S}
        for n, f in self.F.items():
            for q in f["components"]:
                if (k := (math.floor(q[1] / 32), math.floor(q[2] / 32))) in C: C[k][n] += 1
        for k, c in C.items():
            if c: r.setdefault(c.most_common(1)[0][0], []).extend(S[k])
        o = []
        for n, L in r.items():      # one attack can destroy entities in two map areas at once
            a, fin = 0, None
            for q in sorted(L): a += fin is None or q[0] - fin >= 18000; fin = max(fin or 0, q[1])
            if a > 1: o.append((n, a, sum(q[2] for q in L)))
        return sorted(o, key=lambda q: (-q[1], -q[2]))
    def fallen_pieces(self, spent_actions=False):
        """Entities still missing. Depleted mines are included only when rebuilding them."""
        m = self.mod("fallen_pieces"); L = m["l"] or []; origin = {(q[1], q[2]): n for n, f in self.F.items() for q in f["components"] if q[0] != "land-mine"}; r = {}
        field_names = {n: f for n, f in self.F.items() if is_field(f)}
        protected_sites = {n: f for n, f in self.F.items() if f.get("site_kind") == "wall" or is_flamethrower(f)}
        exact_matches = {(q[0], q[1], q[2]): n for n, f in {**protected_sites, **field_names}.items() for q in f["components"]}
        for q in L if isinstance(L, list) else []:
            n = exact_matches.get((q["name"], q["x"], q["y"]))
            if q["name"] == "land-mine":
                if not q.get("enemy_unit") and not (spent_actions and n in field_names): continue
            elif n is None: n = origin.get((q["x"], q["y"]))
            r.setdefault(n, []).append(q)
        already_now = {(q["x"], q["y"]) for components in r.values() for q in components}
        P = [(n, e) for n, f in self.F.items() if f.get("silo") for e in f["silo"]["components"] if (e["x"], e["y"]) not in already_now]
        ya_n = {(e["name"], e["x"], e["y"]) for L in r.values() for e in L}
        P += [(n, {"name": p[0], "x": p[1], "y": p[2], "dir": p[3] if len(p) > 3 else 0}) for n, f in protected_sites.items() for p in f["components"] if (f["site_kind"] == "wall" or p[0] in (FLAMETHROWERS, "pipe", "pipe-to-ground")) and tuple(p[:3]) not in ya_n]
        if spent_actions: P += [(n, {"name": p[0], "x": p[1], "y": p[2], "dir": 0}) for n, f in field_names.items() for p in f["components"] if tuple(p[:3]) not in ya_n]
        if P:
            V = self.J('local s=game.surfaces.nauvis local o={} for i,p in ipairs(helpers.json_to_table(%s)) do if s.count_entities_filtered{name=p.name,position={p.x,p.y},radius=.3,force="player",limit=1}==0 then o[#o+1]=i end end rcon.print(helpers.table_to_json(o))' % lua_text([e for _, e in P]))
            for i in l_(V):
                n, e = P[i - 1]; r.setdefault(n, []).append({**e, "entity_kind": e["name"], "tick": 0})
        self.exhausted_sites = {}      # skip rebuilding drills if there is no ore underneath
        for q in (m.get("useless_items") or []) if isinstance(m.get("useless_items"), list) else []: self.exhausted_sites.setdefault(origin.get((q["x"], q["y"])), []).append(q)
        return r
    def no_belt(self):
        """{construction: missing belts with no recorded attack}: destroyed before the mod checked, or removed by the player. Includes direction if known."""
        P = [(n, q) for n, f in self.F.items() for q in f["components"] if q[0].endswith(("transport-belt", "underground-belt"))]; r = {}
        if not P: return r
        V = self.J('local s=game.surfaces.nauvis local o={} for i,p in pairs(helpers.json_to_table(%s)) do if s.count_entities_filtered{position=p,radius=.6,type={"transport-belt","underground-belt","splitter"},limit=1}==0 then o[#o+1]=i end end rcon.print(helpers.table_to_json(o))' % lua_text([q[1:3] for _, q in P]))
        if not isinstance(V, list) or not V: return r
        m = self.mod("fallen_pieces"); already_now = set(); underground_part = {k: {(w[1], w[2]) for w in f.get("wall_section", ())} for k, f in self.F.items() if f.get("wall_section")}
        for k in ("l", "useless_items"):
            for q in (m.get(k) if isinstance(m.get(k), list) else ()):
                if q["name"] == "land-mine": continue
                already_now.add((q["x"], q["y"]))
                if q.get("entity_kind") == "splitter" or q["name"].endswith("splitter"): dx, dy = (0, .5) if q.get("dir", 0) % 8 == 4 else (.5, 0); already_now |= {(q["x"] - dx, q["y"] - dy), (q["x"] + dx, q["y"] + dy)}
        for n, q in (P[i - 1] for i in V):
            if (q[1], q[2]) in already_now or any(k != n and (q[1], q[2]) in z for k, z in underground_part.items()): continue
            R = {(x, y): d for L in self.F[n].get("text_lines", {}).values() for x, y, d in L}; x, y = math.floor(q[1]), math.floor(q[2]); e = {"name": q[0], "x": q[1], "y": q[2]}
            if q[0].endswith("transport-belt"):
                if (x, y) in R: e["dir"] = R[x, y]
            else:      # underground belt opening: the next belt leaves it or the previous belt feeds into it
                for d, (dx, dy) in STEP_DELTA.items():
                    if (x + dx, y + dy) in R and R[x + dx, y + dy] != (d + 8) % 16 and R.get((x - dx, y - dy)) != d: e.update(dir=d, connection_opening="output"); break
                    if R.get((x - dx, y - dy)) == d and (x + dx, y + dy) not in R: e.update(dir=d, connection_opening="input"); break
            r.setdefault(n, []).append(e)
        return r
    def jams(self, n, items=None, clear_area=False):
        """Factory inputs clogged by items they do not consume: [(material, input, {item: count}, leaks)]."""
        r = []
        for e in self.F[n].get("goes_in") or ():
            V = set(e["sides"].values())
            if items is not None and not V & set(items): continue
            q = self.mod("flow_jam", x=e["c"][0], y=e["c"][1], acceptable=sorted({v for z in self.F[n]["goes_in"] for v in z["sides"].values()} | {self.F[n]["item"]}), area_box=self.F[n].get("area_box"), **({"clear_area": True} if clear_area else {}))
            if isinstance(q.get("found_ones"), dict) and q["found_ones"]: r.append((" and ".join(sorted(V)), e["c"], q["found_ones"], q["leaks"] if isinstance(q["leaks"], list) else []))
        return r
    def send_fluid(self, n, fluid_type):
        """Constructions whose machines put that fluid into the input pipes of n."""
        c = next((x["c"] for x in self.F[n].get("fluid_items") or () if x["fluid_type"] == fluid_type), None)
        L = self.mod("fluid_owner", x=c[0], y=c[1], fluid_type=fluid_type)["l"] if c else []
        return [k for k, f in self.F.items() if k != n and (b := f.get("area_box")) and any(b[0] <= x <= b[2] and b[1] <= y <= b[3] for x, y in (L if isinstance(L, list) else []))]
    def item_remnants(self, n, clear_area=False):
        """Factory fluid inputs containing the wrong fluid: [{wanted fluid, actual fluid, amount, low, clean}]."""
        B = [[*x["c"], x["fluid_type"]] for x in self.F[n].get("fluid_items") or () if x["fluid_type"] in self.F[n]["connected_items"]]
        r = self.mod("item_remnants", connection_openings=B, **({"clear_area": True} if clear_area else {}))["l"] if B else []; return r if isinstance(r, list) else []
    def _unjam(self):
        """Cuts off sources of stray items entering a stalled factory belt and clears the belt by hand."""
        good_entries, wrong_ones, low_amount = [], [], {}
        for n, f in list(self.F.items()):
            if f["site_kind"] != "factory": continue
            for z in self.item_remnants(n, clear_area=True):
                if z["clean_area"]: good_entries.append(f"{n}: flushed {z['how_much']} {z['found_ones']} left in its {z['wants_item']} pipe, which kept the {z['wants_item']} out")
                else: wrong_ones.append(f"the {z['wants_item']} pipe of {n} is full of {z['found_ones']} ({z['how_much']}): something puts it there, so the program does not empty it")
            for what_kind, c, found_ones, leaks in self.jams(n) if f.get("goes_in") else ():
                cutoffs = []; is_inside = lambda z: any(g["site_kind"] == "factory" and (b := g.get("area_box")) and b[0] <= math.floor(z["x"]) <= b[2] and b[1] <= math.floor(z["y"]) <= b[3] for g in self.F.values())
                for z in leaks:
                    if z["inserter_arm"] or not is_inside(z): wrong_ones.append(f"the {what_kind} belt of {n} gets {' and '.join(z['what_kind'])}, which it does not use, from a belt at {z['x']:.0f},{z['y']:.0f} that other things may need, so the program does not cut it: look there"); continue
                    self.mod("tear_down", components=[[z["name"], z["x"], z["y"]]]); cutoffs.append(f"{z['x']:.0f},{z['y']:.0f}")
                    for g in self.F.values(): g["components"] = [p for p in g.get("components") or [] if (p[1], p[2]) != (z["x"], z["y"])]
                if len(cutoffs) < len(leaks): continue
                self.jams(n, clear_area=True); self.save_game()
                if not cutoffs and sum(found_ones.values()) < 20: low_amount[n] = low_amount.get(n, 0) + sum(found_ones.values()); continue
                good_entries.append(f"{n}: took {', '.join(f'{k} {i}' for i, k in found_ones.items())} off its {what_kind} belt, which it does not use" + (f", and cut the belt end at {' and '.join(cutoffs)} that was putting them there" if cutoffs else ""))
        if low_amount: good_entries.append(f"took {sum(low_amount.values())} stray things that nothing used off the input belts of {', '.join(low_amount)}")
        return good_entries, wrong_ones
    def repair_site(self):
        """Replaces destroyed entities and adds pumps to pipe networks that have grown too long."""
        err = None
        try: t, g = self._restock()
        except CannotDo as e: t, g, err = "", {}, e
        bt, mt, gt = self._restock_trains()
        b, m, g2 = self.shorten_pipes()
        ba, ma = self._unjam(); b = bt + b + ba; m = mt + m + ma
        if err and not b: raise CannotDo(str(err) + "".join(f". {q}" for q in m)) if m else err
        return " ".join([*([t] if t else []), *(f"REPAIRED: {q}" for q in b), *(f"Still wrong: {q}." for q in m)]), dict(Counter(g) + g2 + gt)
    def _restock(self):
        """Rebuilds destroyed entities one construction at a time, as far as materials allow."""
        C = self.fallen_pieces(spent_actions=True) if self._mine_placements() else self.fallen_pieces()
        for n, L in self.no_belt().items():
            if (L := [e for e in L if "dir" in e]): C.setdefault(n, []).extend(L)
        if not C: raise CannotDo("nothing is missing: enemies have destroyed none of your pieces, or they are already back")
        en = self._enemies()
        def use_furnace(L): g, h, _, _ = self.item_counts(self._cost_to_build(L), smelt_materials=True, force_action=False); return g.get("stone-furnace", 0) + h.get("stone-furnace", 0) - self.surplus_items.get("stone-furnace", 0) + g.get("steel-furnace", 0) > 0
        sort_order = {n: use_furnace(L) for n, L in C.items()} if len(C) > 1 and any(self.item_counts(self._cost_to_build(L))[3] for L in C.values()) else {}      # if anything needs smelting, place anything that uses up furnaces afterward
        good_entries, wrong_ones, items_consumed, missing_items, turret_info, laser_turrets, show_notices = [], [], Counter(), [], [], [], []
        es_t = lambda e: e.get("entity_kind") == "ammo-turret" or e["name"] == "gun-turret"; has_turret = {n: any(map(es_t, L)) for n, L in C.items()}; wants_item = 10 * sum(map(es_t, sum(C.values(), [])))
        def load_amount():      # load rebuilt turrets with 10 magazines each as defend does, and report any shortage
            if not turret_info: return
            normal = "firearm-magazine"; ammo_load = []; stock = self.mod("craft_materials") or {}
            for i, n, T in turret_info:
                v = self.mod("put_in", object_item=normal, amount_needed=10 * len(T), entity_kinds=["ammo-turret"], en=T, check_that=True); k = v["fit_inside"]; m = min(10 * k, v["open_gap"])
                round_of_ammo = self.ammo_items(stock, 10 * k) if k and not self.owes else normal
                if round_of_ammo != normal:
                    self.mod("charge_cost", q={round_of_ammo: m}); stock[round_of_ammo] -= m; items_consumed[round_of_ammo] += m
                ammo_load.append((i, n, T, k, m, round_of_ammo))
            goal_point = sum(m for _, _, _, _, m, b in ammo_load if b == normal); lo = 0
            if goal_point and not self.owes:
                try: g, charge_cost = self.pay_cost({normal: goal_point}); charge_cost(); lo = goal_point
                except CannotDo:
                    a, b = 0, goal_point - 1
                    while a < b:
                        m = (a + b + 1) // 2
                        if (q := self.item_counts({normal: m}, smelt_materials=True, force_action=False))[3] or self.handcraft_seconds + self.elapsed_secs + q[2] > HANDCRAFT_LIMIT: b = m - 1
                        else: a = m
                    if a:
                        try: g, charge_cost = self.pay_cost({normal: a}); charge_cost(); lo = a
                        except CannotDo: pass
                if lo: items_consumed.update(g)
            remaining_amount, reason_why = lo, goal_point
            for i, n, T, k, m, round_of_ammo in ammo_load:
                c = m
                if round_of_ammo == normal:
                    c = min(remaining_amount, math.ceil(remaining_amount * m / reason_why)) if reason_why else 0; remaining_amount -= c; reason_why -= m
                r = self.mod("put_in", object_item=round_of_ammo, amount_needed=c, entity_kinds=["ammo-turret"], en=T, paid_amount=True, per_turret=10); p = r["n"]; lost_entities = len(T) - r["present_items"]
                working_notes = [f"{lost_entities} destroyed again before it could be loaded"] if lost_entities else []
                k = min(k, r["present_items"]); m = min(m, 10 * k)
                if r["present_items"] and m:
                    working_notes.append(f"loaded {p // k} {round_of_ammo}{' each' if k > 1 else ''}" if p >= m and p % k == 0 else f"loaded {p} {round_of_ammo}" if p >= m else f"loaded only {p} {round_of_ammo}" if p else "0 magazines")
                if working_notes: good_entries[i] = good_entries[i][:-1] + ", " + ", ".join(working_notes) + ")"
                if p < m:
                    is_defense = n in self.F and self.F[n]["site_kind"] == "defence"
                    show_notices.append(f"rebuilt turrets of {n or 'the rest of the base'} " + (f"got only {p} of {m} {round_of_ammo}" if p else f"have 0 magazines (not enough materials for {round_of_ammo})") + (f": feed {round_of_ammo} to {n}" if is_defense else ""))
            turret_info.clear()
        ini = self.handcraft_seconds; medium_ones = []; before_state = {(q["name"], q["x"], q["y"], q.get("tick")) for L in C.values() for q in L}
        pending_queue = sorted(C.items(), key=lambda q: (self.F.get(q[0], {}).get("site_kind") != "defence" and not has_turret[q[0]], self.F.get(q[0], {}).get("site_kind") == "wall", q[0] is None, sort_order.get(q[0], False), not has_turret[q[0]], len(q[1])))      # rebuild defenses before walls
        for i_, (n, L) in enumerate(pending_queue):
            if not has_turret[n]: load_amount()
            if good_entries and self.handcraft_seconds - ini > 300 and (broken_entities := sorted({k or "the rest of the base" for k, Q in self.fallen_pieces().items() if any(q.get("enemy_unit") and (q["name"], q["x"], q["y"], q.get("tick")) not in before_state for q in Q)})):      # as with wait, stop working when entities start getting destroyed
                wrong_ones.append(f"REPAIR WAS CUT SHORT after {(self.handcraft_seconds - ini) / 60:.0f} minutes of hand work because enemies have destroyed pieces of {', '.join(broken_entities)} meanwhile; not started: {', '.join(k or 'the rest of the base' for k, _ in pending_queue[i_:])}. Send repair again to go on"); break
            risk = [(e, p) for e in L if (p := self._in_danger(e["x"], e["y"], en, e.get("entity_kind") in ("ammo-turret", "electric-turret") or "turret" in e["name"]))]
            if risk:
                L = [e for e in L if not self._in_danger(e["x"], e["y"], en, e.get("entity_kind") in ("ammo-turret", "electric-turret") or "turret" in e["name"])]
                d, r, nom = min(p for _, p in risk); qr = f"{n or 'the rest of the base'} ({', '.join(f'{k} {i}' for i, k in Counter(e['name'] for e, _ in risk).most_common())})"
                wrong_ones.append(f"{qr}: inside range of an enemy nest or worm ({nom} {d:.0f} tiles away{f', range {r:.0f} plus a margin of 2.5' if r else ''}); rebuilding there would lose it again at once" + (f" (use clear_nests near {n} or dismantle {n})" if n else " (use clear_nests near a nearby construction)"))
                if not L: continue
            q = f"{n or 'the rest of the base'} ({', '.join(f'{k} {i}' for i, k in Counter(e['name'] for e in L).most_common())})"
            try:
                mine_sites = is_field(self.F.get(n, {})); 
                def add_piece(L):
                    P = [{**{k: v for k, v in e.items() if k not in ("entity_kind", "tick", "enemy_unit", "id", "item_quality")}, **({"change_setting": True} if e.get("entity_kind") == "splitter" or e["name"].endswith("splitter") else {})} for e in L]
                    items_consumed.update(self.build_entities(P, **({"on_placement": True} if mine_sites else {})))
                    M = {(p["x"], p["y"]) for p, e in zip(P, L) if p["name"] == "medium-electric-pole" != e["name"]}
                    for f in self.F.values() if M else ():      # record medium poles replacing small ones so they can be removed or rebuilt later
                        for z in f["components"]:
                            if z[0] == "small-electric-pole" and (z[1], z[2]) in M: z[0] = "medium-electric-pole"
                    if M: self.save_game(); medium_ones.append(len(M))
                try: add_piece(L)
                except CannotDo as e:      # if some entities do not fit, still rebuild the rest
                    import re; no = {(m[1], float(m[2]), float(m[3])) for t in e.wrong_ones if (m := re.match(r"(\S+) (-?[\d.]+),(-?[\d.]+) \(", t))}; fit_inside = [q_ for q_ in L if (q_["name"], q_["x"], q_["y"]) not in no]
                    if not no or not fit_inside or len(fit_inside) == len(L): raise
                    add_piece(fit_inside); k_ = len(L) - len(fit_inside); L = fit_inside; q = f"{n or 'the rest of the base'} ({', '.join(f'{k} {i}' for i, k in Counter(e['name'] for e in L).most_common())})"
                    wrong_ones.append(f"{n or 'the rest of the base'}: {k_} piece{'s' * (k_ > 1)} the game refuses: " + "; ".join(e.wrong_ones[:6]) + (f" and {len(e.wrong_ones) - 6} more" if len(e.wrong_ones) > 6 else ""))
                T = [[e["x"], e["y"]] for e in L if es_t(e)]
                if n in self.F and self.F[n]["site_kind"] == "defence" and self.F[n]["item"] == "laser-turret": laser_turrets.append(n)
                good_entries.append(f"{n} ({len(L)} land mine{'s' * (len(L) != 1)} laid again)" if mine_sites else q)
                if T:
                    turret_info.append((len(good_entries) - 1, n, T)); M_ = self.mod("craft_materials") or {}
                    if M_.get("firearm-magazine", 0) >= wants_item or M_.get("piercing-rounds-magazine", 0) >= 10 * len(T): load_amount()      # with ammo to spare, load the turrets as soon as they are placed; otherwise distribute it among all of them at the end
                    wants_item -= 10 * len(T)
            except CannotDo as e:
                wrong_ones.append(f"{q}: {e}")
                if "not enough materials" in str(e): missing_items.append(self._cost_to_build(L))
        if laser_turrets: self.instant()
        for n in laser_turrets:
            try: _, g = self.lit_lamp(n); items_consumed.update(g)
            except CannotDo as e: wrong_ones.append(f"{n}: {e}")
        load_amount()
        tot = self.by_hand(sum(missing_items, Counter()), "all of them together") if len(missing_items) > 1 else ""
        if len(missing_items) > 1:      # total everything at the end instead of repeating it for each construction
            import re; wrong_ones = [re.sub(r" \(not in the chests and it cannot be made by hand from what there is\)|\. Everything still to gather by hand for this: [^.;]*", "", t) for t in wrong_ones]
        if not good_entries: raise CannotDo("; ".join(wrong_ones) + tot)
        self._wire_refinery()
        return "REPAIRED: " + "; ".join(good_entries) + "." + (f" There was no wood for {sum(medium_ones)} small-electric-pole, so medium-electric-pole took their places." if medium_ones else "") + (" WARNING: " + "; ".join(show_notices) + "." if show_notices else "") + (" Still missing: " + "; ".join(wrong_ones) + tot + "." if wrong_ones else ""), items_consumed
    def supply_input(self, n, item):
        """Our constructions that supply it with that material."""
        return [k for k, q in self.F.items() if q.get("site_kind") not in ("wall", "defence") and (q.get("item") == item or item in (q.get("output_ports") or ())) and (q.get("destination_site") == n or n in q.get("graph_branches", ()))]
    def _other_poles(self, components):
        """Power poles to keep from among those marked for removal, to avoid splitting the grid or cutting power to a retained entity."""
        mine_owned = [p for p in components if "pole" in p[0] or p[0] == "substation"]
        if not mine_owned: return []
        r = self.J("""local s=game.surfaces.nauvis local W=defines.wire_connector_id.pole_copper local its_own_entities,is_outside={},{} for _,p in pairs(helpers.json_to_table(%s)) do for _,e in pairs(s.find_entities_filtered{name=p[1],position={p[2],p[3]},radius=.3,force="player"}) do is_outside[e.unit_number or 0]=true if e.type=="electric-pole" then its_own_entities[#its_own_entities+1]=e end end end
         local vis,pending_queue,i={},{},1 for _,e in pairs(its_own_entities) do if not vis[e.unit_number] then vis[e.unit_number]=true pending_queue[#pending_queue+1]=e end end local R={}
         while pending_queue[i] do local e=pending_queue[i] i=i+1 local v={} local c=e.get_wire_connector(W,false) for _,q in pairs(c and c.connections or {}) do local t=q.target.owner if t.valid and t.type=="electric-pole" then v[#v+1]=t.unit_number if not vis[t.unit_number] then vis[t.unit_number]=true pending_queue[#pending_queue+1]=t end end end R[#R+1]={e.unit_number,v} end
         local U,already_now={},{} for _,p in pairs(its_own_entities) do local d=p.prototype.get_supply_area_distance(p.quality) local P=p.position
          for _,e in pairs(s.find_entities_filtered{area={{P.x-d,P.y-d},{P.x+d,P.y+d}},force="player"}) do if e.unit_number and not is_outside[e.unit_number] and not already_now[e.unit_number] and e.type~="electric-pole" and e.prototype.electric_energy_source_prototype then already_now[e.unit_number]=true local b=e.bounding_box local c={}
           for _,q in pairs(s.find_entities_filtered{type="electric-pole",area={{b.left_top.x-10,b.left_top.y-10},{b.right_bottom.x+10,b.right_bottom.y+10}},force="player"}) do local k=q.prototype.get_supply_area_distance(q.quality) local z=q.position if z.x+k>b.left_top.x and z.x-k<b.right_bottom.x and z.y+k>b.left_top.y and z.y-k<b.right_bottom.y then c[#c+1]=q.unit_number end end U[#U+1]=c end end end
         local M={} for _,e in pairs(its_own_entities) do M[#M+1]={e.unit_number,e.name,e.position.x,e.position.y} end rcon.print(helpers.table_to_json{R=R,U=U,M=M})""" % lua_text([p[:3] for p in components]))
        V = {k: set(v) for k, v in (r["R"] or [])}; U = [set(c) for c in r["U"] or []]; M = {q[0]: q[1:] for q in r["M"] or []}; foreign_items = set(V) - set(M)
        def text_chunks(V, origin):      # how many networks they are spread across
            missing_now, k = set(origin), 0
            while missing_now:
                k += 1; pile = [missing_now.pop()]; vis = set(pile)
                while pile:
                    for q in V.get(pile.pop(), ()):
                        if q in V and q not in vis: vis.add(q); pile.append(q)
                missing_now -= vis
            return k
        # a pole we own that powers another construction counts as belonging to it and must stay connected
        for k in list(M):
            if len(V[k]) > 0 or any(k in c for c in U):
                W2 = {a: b for a, b in V.items() if a != k}; U2 = [c - {k} for c in U]; anchors = foreign_items | {next(iter(c)) for c in U if c and not c & foreign_items}
                if all(U2) and text_chunks(W2, (anchors - {k}) & set(W2)) <= text_chunks(V, anchors & set(V)): V, U = W2, U2
            else: V.pop(k)
        return [M[k] for k in M if k in V]
    def _has_output_end(self, q):
        """If the belt coming out of q is open at another point on the same line, move goes_out there so it can be reconnected without crossing its own belt."""
        s = q.get("goes_out"); P = [p[1:3] for p in q.get("components", ()) if p[0].endswith(("transport-belt", "underground-belt"))]
        if not s or s.get("entity_kind") == "pipe" or not P: return False
        r = self.J('''local s=game.surfaces.nauvis local own_values={} for _,p in pairs(helpers.json_to_table([=[%s]=])) do for _,e in pairs(s.find_entities_filtered{position=p,radius=.3,force="player",type={"transport-belt","underground-belt"}}) do own_values[e.unit_number]=true end end
         local b0=s.find_entities_filtered{position={%d+.5,%d+.5},radius=.3,force="player",type={"transport-belt","underground-belt"}}[1] local latest=nil
         if b0 then local pending_queue,vis,i={b0},{[b0.unit_number]=true},1 local function put_in(q) if q and own_values[q.unit_number] and not vis[q.unit_number] then vis[q.unit_number]=true pending_queue[#pending_queue+1]=q end end
          while pending_queue[i] do local b=pending_queue[i] i=i+1 if b~=b0 and b.type=="transport-belt" and #b.belt_neighbours.outputs==0 then latest=b break end
           if b.type=="underground-belt" and b.belt_to_ground_type=="input" then put_in(b.underground_belt_neighbour)
           else for _,e in pairs(b.belt_neighbours.outputs) do if e.type=="splitter" then for _,e2 in pairs(e.belt_neighbours.outputs) do put_in(e2) end else put_in(e) end end end end end
         rcon.print(helpers.table_to_json(latest and {math.floor(latest.position.x),math.floor(latest.position.y),latest.direction,latest.name} or {}))''' % (json.dumps(P), s["c"][0], s["c"][1]))
        if isinstance(r, list) and len(r) == 4 and r[3] in CROSSING: s["c"], s["d"], s["entity_kind"] = [r[0], r[1]], r[2], r[3]; return True
        return False
    def tear_down(self, n):
        """Removes one of our constructions with all its belts and poles and recovers the materials."""
        f = self.F[n]
        if f.get("silo") and ((q := self.silo_status(n)).get("sections") or q.get("silo_rocket")): raise CannotDo(f"{n} has rocket parts or a rocket in its silo ({self.silo_text(q)})")
        self.C.d["latest_one"] = max(int(self.C.d.get("latest_one", 0)), *(int(k[1:]) for k in self.F))
        if f["site_kind"] == "junction" and (u := sorted(set(f["usa"].values()), key=lambda k: int(k[1:]))) and u != [f.get("parent_node")]: raise CannotDo(f"{', '.join(k for k in u if k != f.get('parent_node'))} still use this junction; dismantle them first")
        if f["site_kind"] == "train" and self.mod("remove_train", train_stop=f["train_stop"], name_text=n, check_that=not f.get("red")).get("foreign_entity"): raise CannotDo(f"a train that is not of {n} stands on its track: take it away first")
        self.F.pop(n)
        for q in self._network_crossings().values(): q["usa"] = {d: k for d, k in q["usa"].items() if k != n}
        leave_item = {(q[1], q[2]) for q in self._other_poles(f["components"])}; remove_one = [p for p in f["components"] if (p[1], p[2]) not in leave_item or not ("pole" in p[0] or p[0] == "substation")]; r = self.mod("tear_down", components=remove_one); wall_section = ""
        if leave_item:      # transfer them to another powered construction of ours so they get repaired and removed with it
            c = f["area_box"]; h = min((k for k, q in self.F.items() if "power" in q["connected_items"]), key=lambda k: abs(self.F[k]["area_box"][0] - c[0]) + abs(self.F[k]["area_box"][1] - c[1]), default=None)
            if h: self.F[h]["components"] += [p for p in f["components"] if (p[1], p[2]) in leave_item and p not in remove_one]
            wall_section += f" {len(leave_item)} of its electric poles stay, because other machines get their electricity through them."
        if f.get("wall_section"):
            try: self._wall(f["wall_section"]); wall_section += " The wall it crossed is closed again."
            except Exception as e: wall_section += f" WARNING: the wall it crossed is now OPEN around ({f['wall_section'][0][1]:.0f},{f['wall_section'][0][2]:.0f}): {e}."
        for k, q in self.F.items():
            if q.get("destination_site") == n:
                if q.get("site_kind") == "wall": wall_section += f" Wall {k} around {n} stays in place."
                else: q.pop("destination_site"); self._has_output_end(q)
            if n in q.get("graph_branches", ()): q["graph_branches"].remove(n)
            if n in q.get("entity_blocks", ()): q["entity_blocks"].remove(n)
            if any(r.get("entity_block") == n for r in q.get("lanes_used", ())):
                q["lanes_used"] = [r for r in q["lanes_used"] if r.get("entity_block") != n]
                if not q["lanes_used"] and not q.get("entity_blocks") and "labs" in q["connected_items"]:
                    q["connected_items"].remove("labs"); self._has_output_end(q)
        undersupplied = {n}
        while extra_ones := [k for k, q in self.F.items() if q.get("via") in undersupplied and k not in undersupplied]:
            for k in extra_ones:
                q = self.F[k]; q.pop("via"); undersupplied.add(k)
                if q.get("destination_site") == f.get("destination_site"): q.pop("destination_site", None); self._has_output_end(q)
                elif f.get("destination_site") in q.get("graph_branches", ()): q["graph_branches"].remove(f["destination_site"])
                wall_section += f" {k} used its belt, so the {q['item']} of {k} no longer arrives: connect it again."
        for it in (() if f["site_kind"] in ("wall", "defence") else list(f["output_ports"]) if f.get("output_ports") else [f["item"]]):
            still_remaining = []
            for k in dict.fromkeys([f.get("destination_site"), *f.get("graph_branches", ())]):      # consumers lose their supply unless another source also feeds them
                if k in self.F and it in self.F[k]["connected_items"] and not self.supply_input(k, it): self.F[k]["connected_items"].remove(it); still_remaining.append(k)
            if still_remaining: wall_section += f" {', '.join(still_remaining)} took {it} from it and now {'have' if len(still_remaining) > 1 else 'has'} none coming: use connect to give {'them' if len(still_remaining) > 1 else 'it'} {it} from another place."
        for k in f.get("entity_blocks", ()):      # labs that received its science pack
            if k in self.F and f["item"] in self.F[k]["connected_items"] and not any(q["item"] == f["item"] and k in q.get("entity_blocks", ()) for q in self.F.values()): self.F[k]["connected_items"].remove(f["item"])
        self.save_game(); what_kind = "poles" if f.get("solar") else "pipes" if f["goes_out"] and f["goes_out"]["entity_kind"] == "pipe" else "belts"
        is_outside = f"{n} is gone" if f["site_kind"] in ("defence", "wall") else f"{n} and its {what_kind} are gone"
        return f"DISMANTLED: {is_outside}, {r['removed_items']} pieces are back in stock{f", {r['broken_entities']} were lost" if r['broken_entities'] else ''}." + wall_section
