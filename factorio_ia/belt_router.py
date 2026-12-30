"""Connect several existing factory designs: stack them and route each product from its producer to its consumers using belts, splitters, underground belts, and pipes."""
import heapq, math, time
from .sandbox import CONVEYOR_BELTS, MACHINES, compile_plan, simulate

N, E, S, O = 0, 4, 8, 12
STEP_DELTA = {N: (0, -1), E: (1, 0), S: (0, 1), O: (-1, 0)}
CROSSING = {"transport-belt": 5, "fast-transport-belt": 7, "express-transport-belt": 9}      # port to port
PIPE_CROSSING = 10

class CannotJoin(Exception): pass

def _map_tiles(e):
    w = 2 if e["name"] == "electric-energy-interface" else MACHINES.get(e["name"], 1)
    return [(math.floor(e["x"] - w / 2 + a + 1e-6), math.floor(e["y"] - w / 2 + b + 1e-6)) for a in range(w) for b in range(w)]

class Blueprint:
    def __init__(self):
        self.ents, self.occupied_tiles, self.pipe_entities, self.segments, self.bounds = [], set(), {}, set(), None      # pipes: tile -> network; sections: (axis, tile) already used underground
        self.underground_pipe = set()
    def add_piece(self, e, map_tiles=None):
        self.ents.append(e); self.occupied_tiles.update(map_tiles or _map_tiles(e))
    def is_inside(self, c): x0, y0, x1, y1 = self.bounds; return x0 <= c[0] <= x1 and y0 <= c[1] <= y1

    def conveyor_belt(self, from_site, heading_direction, goal_point, target_direction, entity_kind, nom, upper_cap=None):
        """Route a belt from tile 'from_site' facing 'heading_direction' to a final piece at 'goal_point' facing 'target_direction'. upper_cap: number of tiles examined before giving up (each step checks its entire route)."""
        crossing_step, name_text = 0 if entity_kind in getattr(self, "no_crossing", ()) else CROSSING[entity_kind], entity_kind.replace("transport-belt", "underground-belt")
        h = lambda c: abs(c[0] - goal_point[0]) + abs(c[1] - goal_point[1]); water_tiles = getattr(self, "fill_material", ())
        available_space = lambda c: self.is_inside(c) and (c not in self.occupied_tiles or c == goal_point)
        pending_queue, cost_amount, origin, k, completed_work = [(h(from_site), 0, from_site, heading_direction, 0)], {(from_site, heading_direction): 0}, {}, 0, 0
        while pending_queue:
            _, g, c, d, _ = heapq.heappop(pending_queue)
            if c == goal_point and d == target_direction: break
            if g > cost_amount[c, d] or c == goal_point: continue
            dx, dy = STEP_DELTA[d]; n = (c[0] + dx, c[1] + dy); ops = []
            if available_space(n):
                ops = [(n, d2, 1 + (d2 != d) * .6 + (8 if n in water_tiles else 0), None) for d2 in STEP_DELTA if d2 != (d + 8) % 16 and (n != goal_point or d2 == target_direction)]
                if n != goal_point:
                    for j in range(2, crossing_step + 1):
                        s = (n[0] + dx * j, n[1] + dy * j); eje = d % 8
                        if any((eje, (n[0] + dx * i, n[1] + dy * i)) in self.segments for i in range(j + 1)): break
                        if available_space(s) and (s != goal_point or d == target_direction): ops.append((s, d, 5 + j * .5 + 8 * ((n in water_tiles) + (s in water_tiles)), (n, s)))
            mine_set, own_undergrounds, z = {from_site}, set(), (c, d)                  # tiles this route has already visited: it cannot cross itself
            while z in origin:
                mine_set.add(z[0]); a0, a1, b = origin[z]
                if b: mine_set.update(b); (ax, ay), (bx, by) = sorted(b); own_undergrounds.update((a1 % 8, (x, y)) for x in range(ax, bx + 1) for y in range(ay, by + 1))
                z = (a0, a1)
            completed_work += len(mine_set)
            if upper_cap and completed_work > upper_cap: raise CannotJoin(nom)
            for c2, d2, q, underground_part in ops:
                if c2 in mine_set or underground_part and (mine_set & set(underground_part) or any((d % 8, x) in own_undergrounds for x in underground_part)): continue
                if g + q < cost_amount.get((c2, d2), 1e9):
                    cost_amount[c2, d2] = g + q; origin[c2, d2] = (c, d, underground_part); k += 1; heapq.heappush(pending_queue, (g + q + h(c2), g + q, c2, d2, k))
        else: raise CannotJoin(nom)
        st = (goal_point, target_direction)
        while st in origin:
            c, d, underground_part = origin[st]
            if underground_part:
                for z, connection_opening in zip(underground_part, ("input", "output")): self.add_piece({"name": name_text, "x": z[0] + .5, "y": z[1] + .5, "dir": d, "connection_opening": connection_opening, "id": nom})
                (ax, ay), (bx, by) = sorted(underground_part); self.segments.update((d % 8, (x, y)) for x in range(ax, bx + 1) for y in range(ay, by + 1))
            else: self.add_piece({"name": entity_kind, "x": st[0][0] + .5, "y": st[0][1] + .5, "dir": st[1], "id": nom})
            st = (c, d)

    def fluid_pipe(self, red, from_site, up_to, nom, limit_value=0, ore_patch=frozenset()):
        """Connect the set of tiles 'from_site' to any tile in 'up_to' with pipes (both sets are pipes in the same network)."""
        foreign_entity = lambda c: any(self.pipe_entities.get((c[0] + a, c[1] + b), red) != red for a, b in STEP_DELTA.values())
        available_space = lambda c: self.is_inside(c) and c not in self.occupied_tiles and not foreign_entity(c)
        xs, ys = [c[0] for c in up_to], [c[1] for c in up_to]
        h = lambda c: max(min(xs) - c[0], 0, c[0] - max(xs)) + max(min(ys) - c[1], 0, c[1] - max(ys))
        pending_queue, cost_amount, origin, k = [(h(c), 0, i, c) for i, c in enumerate(sorted(from_site))], {c: 0 for c in from_site}, {}, len(from_site); fin = None; plan_steps = 0
        heapq.heapify(pending_queue)
        while pending_queue:
            _, g, _, c = heapq.heappop(pending_queue)
            if c in up_to: fin = c; break
            if g > cost_amount[c]: continue
            plan_steps += 1
            if limit_value and plan_steps > limit_value: break
            own_entities, z, i = set(), c, 0          # tiles just occupied by the route itself: it cannot use them again
            while z in origin and i < 14:
                own_entities.add(z); z, b = origin[z]; i += 1
                if b: own_entities.update(b[:2])
            for d, (dx, dy) in STEP_DELTA.items():
                n = (c[0] + dx, c[1] + dy); ops = [(n, 1, None)] if n not in own_entities and (n in up_to or available_space(n)) else []
                if self.is_inside(n) and n not in self.occupied_tiles and n not in own_entities:
                    for j in range(2, PIPE_CROSSING + 1):
                        if any((d % 8, (n[0] + dx * i, n[1] + dy * i)) in self.underground_pipe for i in range(j + 1)): break
                        s = (n[0] + dx * j, n[1] + dy * j); z = (s[0] + dx, s[1] + dy)
                        if self.is_inside(s) and s not in self.occupied_tiles and s not in own_entities and z not in own_entities and (z in up_to or available_space(z)) and (n, s) not in ore_patch: ops.append((z, 5 + j * .3, (n, s, d)))
                for z, q, underground_part in ops:
                    if g + q < cost_amount.get(z, 1e9):
                        cost_amount[z] = g + q; origin[z] = (c, underground_part); k += 1; heapq.heappush(pending_queue, (g + q + h(z), g + q, k, z))
        self.plan_steps = plan_steps
        if fin is None: raise CannotJoin(nom)
        # a cheaper route to a tile can redirect a path from that tile onto the new route. Two pieces on one tile break the pipe, so search again without that jump
        z, overlaps, own_undergrounds, crossing_steps, vis = fin, {fin}, set(), [], set()
        while z in origin and z not in vis:
            vis.add(z); c, b = origin[z]; new_ones = [c, *(b[:2] if b else ())]
            if b: crossing_steps.append(b)
            eje = {(b[2] % 8, (x, y)) for (ax, ay), (bx, by) in (sorted(b[:2]),) for x in range(ax, bx + 1) for y in range(ay, by + 1)} if b else set()
            if len(set(new_ones)) < len(new_ones) or overlaps & set(new_ones) or eje & own_undergrounds:
                collides = [q for q in crossing_steps if set(q[:2]) & (overlaps & set(new_ones)) or q is b]
                if not collides or len(ore_patch) >= 60: raise CannotJoin(nom)
                return self.fluid_pipe(red, from_site, up_to, nom, limit_value, ore_patch | {q[:2] for q in collides})
            overlaps.update(new_ones); own_undergrounds |= eje; z = c
        route_trace = []
        z = fin
        while z in origin:
            c, underground_part = origin[z]; route_trace.append((c, z, underground_part))
            if z != fin: self.add_piece({"name": "pipe", "x": z[0] + .5, "y": z[1] + .5, "dir": N, "id": nom}); self.pipe_entities[z] = red
            if underground_part:
                a, b, d = underground_part
                self.add_piece({"name": "pipe-to-ground", "x": a[0] + .5, "y": a[1] + .5, "dir": (d + 8) % 16, "id": nom}); self.add_piece({"name": "pipe-to-ground", "x": b[0] + .5, "y": b[1] + .5, "dir": d, "id": nom})
                self.pipe_entities[a] = self.pipe_entities[b] = red
                (ax, ay), (bx, by) = sorted((a, b)); self.underground_pipe.update((d % 8, (x, y)) for x in range(ax, bx + 1) for y in range(ay, by + 1))
            z = c
        route_trace.reverse(); self.route_trace = route_trace

def _assemble(F, target_goal, open_gap, sort_order):
    """F: [{sale, diseno}] from raw materials to the final product. Returns (entities, summary). Raises CannotJoin if any segment cannot be routed."""
    P, makes_items, y = Blueprint(), {f["goes_out"]: i for i, f in enumerate(F)}, 0
    output_ports, input_ports, trunc = {}, [], {}                         # output belts, lanes to feed, and pipe headers
    raw_materials, x1 = {}, 0
    for i, f in enumerate(F):
        ents = compile_plan(f["build_design"]); C = [c for e in ents for c in _map_tiles(e)]; oy = y - min(c[1] for c in C); y += max(c[1] for c in C) - min(c[1] for c in C) + 1 + open_gap
        fin = max(c[0] for c in C); x1 = max(x1, fin); layer_count = f["build_design"]["layer_count"]; fluid_mixes = []
        for e in ents:
            e = {**e, "y": e["y"] + oy, "id": f"{f['goes_out']}: {e['id']}"}; c0 = (math.floor(e["x"]), math.floor(e["y"]))
            if e.get("kind") == "belt":
                layer_index = layer_count[int(e["id"].split("layer")[1]) - 1]
                if e.get("source"):
                    prod = {k: v for k, v in e["source"].items() if v in makes_items}; raw_item = {k: v for k, v in e["source"].items() if v not in makes_items}
                    for v in raw_item.values(): raw_materials[v] = raw_materials.get(v, 0) + 1
                    if prod: del e["source"]; fluid_mixes.append((c0, e["name"], prod, raw_item))
                if c0[0] == fin: P.occupied_tiles.add((fin + 1, c0[1]))      # keep other belts clear of each belt end so items do not fall onto them
                if e.get("sink") and f["goes_out"] != target_goal: del e["sink"]; output_ports[f["goes_out"]] = (c0, e["name"])
            if "pipe" in e["name"]:
                fl = e["id"].split("main pipe ")[1] if "main pipe" in e["id"] else e["id"].split("pipe ")[1].split(" layer")[0]
                une = fl in makes_items and (fl == f["goes_out"] or not e["id"].count("nothing_found") and any(t["fluid_type"] == fl and t["material_flow"] == "input" for c in layer_count for t in c.get("pipe_entities", [])))
                red = fl if une and not (fl == f["goes_out"] == target_goal) else f"{fl}@{i}"
                if red == fl:
                    if e.pop("source_point", None): e["name"] = "pipe"
                    e.pop("drain_point", None)
                elif e.get("source_point"): raw_materials[fl] = raw_materials.get(fl, 0) + 1
                P.pipe_entities[c0] = red
                if e["name"] != "pipe-to-ground": trunc.setdefault(red, {}).setdefault(i, set()).add(c0)
            P.add_piece(e)
        # The pipes from each machine take up its column underground.
        col = {}
        for e in ents:
            if e["name"] == "pipe-to-ground": col.setdefault((e["id"], math.floor(e["x"])), []).append(math.floor(e["y"]) + oy)
        for (_, x), v in col.items(): P.underground_pipe.update((0, (x, z)) for z in range(min(v), max(v) + 1))
        # Mixer: a belt fed one material from each side so each gets its own lane.
        midpoint = sum(c[1] for c, *_ in fluid_mixes) / max(1, len(fluid_mixes))
        for j, (c0, entity_kind, prod, raw_item) in enumerate(fluid_mixes):
            input_ports.append({"f": i, "connection_opening": c0, "entity_kind": entity_kind, "prod": prod, "raw_item": raw_item, "m": (-14, round(midpoint + (j - (len(fluid_mixes) - 1) / 2) * 6))})
    P.bounds = (-40, -14, x1 + 40, y + 14); segments = []
    request_action = {}
    for e in input_ports:
        mx, my = e["m"]; nom = f"mix for {F[e['f']]['goes_out']}"
        P.add_piece({"name": e["entity_kind"], "x": mx - .5, "y": my + .5, "dir": E, "id": nom, "kind": "belt", **({"source": e["raw_item"]} if e["raw_item"] else {})})
        P.add_piece({"name": e["entity_kind"], "x": mx + .5, "y": my + .5, "dir": E, "id": nom})
        P.occupied_tiles.update({(mx + 1, my), (e["connection_opening"][0] - 1, e["connection_opening"][1])})
        segments.append(("conveyor_belt", nom, (mx, my), E, (e["connection_opening"][0] - 1, e["connection_opening"][1]), E, e["entity_kind"], (mx + 1, my)))
        for k, v in e["prod"].items():
            t = (mx, my - 1) if k == "1" else (mx, my + 1); P.occupied_tiles.add(t); request_action.setdefault(v, []).append((t, S if k == "1" else N, e["entity_kind"]))
    for v, L in request_action.items():
        (x, yy), entity_kind = output_ports[v]; entity_kind = max([entity_kind] + [t[2] for t in L], key=CONVEYOR_BELTS.get); L.sort(key=lambda t: -abs(t[0][1] - yy)); belt_splitter = entity_kind.replace("transport-belt", "splitter")
        nom = f"{v} to its consumers"; x += 1; P.add_piece({"name": entity_kind, "x": x + .5, "y": yy + .5, "dir": E, "id": nom})
        for j, t in enumerate(L[:-1]):
            another_one = yy + 1 if j % 2 == 0 else yy - 1
            for _ in range(2): x += 1; P.add_piece({"name": entity_kind, "x": x + .5, "y": yy + .5, "dir": E, "id": nom})
            x += 1; P.add_piece({"name": belt_splitter, "x": x + .5, "y": max(yy, another_one), "dir": E, "id": nom}, [(x, yy), (x, another_one)])
            P.occupied_tiles.add((x + 1, another_one)); segments.append(("conveyor_belt", nom, (x, another_one), E, *t[:2], entity_kind, (x + 1, another_one)))
        P.occupied_tiles.add((x + 1, yy)); segments.append(("conveyor_belt", nom, (x, yy), E, *L[-1][:2], entity_kind, (x + 1, yy)))
    for red, reason_why in trunc.items():
        if len(reason_why) > 1:
            o = makes_items[red]
            for i in reason_why:
                if i != o: segments.append(("fluid_pipe", f"{red} a {F[i]['goes_out']}", red, reason_why[o], reason_why[i]))
    key_name = lambda t: (t[1], str(t[2:5])); segments.sort(key=lambda t: (sort_order.get(key_name(t), 0), t[0] == "conveyor_belt"))
    for t in segments:
        try:
            if t[0] == "fluid_pipe": P.fluid_pipe(t[2], t[3], t[4], t[1])
            else: P.occupied_tiles.discard(t[7]); P.conveyor_belt(t[2], t[3], t[4], t[5], t[6], t[1])
        except CannotJoin: sort_order[key_name(t)] = min(sort_order.values(), default=0) - 1; raise      # next time, try the failed one first
    _open_entry_now(P)
    return P.ents, {"raw_materials": raw_materials, "span_width": x1, "span_height": y}

def _open_entry_now(P):
    """Every external input must be reachable from the left of the block. If the belts between factories cut it off, extend it to the edge."""
    izq = min(c[0] for e in P.ents for c in _map_tiles(e)); border_tile = izq - 3; is_outside = [e for e in P.ents if e.get("source")]; used_entities, blocked_openings = [], []
    for e in is_outside:
        x, y = math.floor(e["x"]), math.floor(e["y"]); via = {(a, y) for a in range(izq - 1, x)}
        if via & P.occupied_tiles: blocked_openings.append(e)
        else: P.occupied_tiles |= via; used_entities.append(y)
    P.bounds = (border_tile, *P.bounds[1:])
    for e in sorted(blocked_openings, key=lambda e: e["x"]):
        x, y = math.floor(e["x"]), math.floor(e["y"]); tried_ones = 0
        for b in sorted(range(P.bounds[1] + 2, P.bounds[3] - 1), key=lambda b: abs(b - y)):
            if (border_tile, b) in P.occupied_tiles or any(abs(b - u) < 3 for u in used_entities): continue
            if tried_ones >= 12: break
            tried_ones += 1; copy_value = (list(P.ents), set(P.occupied_tiles), set(P.segments)); P.ents = [z for z in P.ents if z is not e]      # replace the input piece with the end of the new section
            P.add_piece({"name": e["name"], "x": border_tile + .5, "y": b + .5, "dir": E, "id": "input_port", "kind": "belt", "source": e["source"]})
            try: P.conveyor_belt((border_tile, b), E, (x, y), E, e["name"], "input_port")
            except CannotJoin: P.ents, P.occupied_tiles, P.segments = copy_value; continue
            used_entities.append(b); break
        else: raise CannotJoin("blocked input")
        if any(z is e for z in P.ents): raise CannotJoin("blocked input")

def une(F, target_goal, per_minute, limit_value=40):
    """Return the test results for all connected factories, supplying only materials none of them make."""
    t0, fails_check = time.time(), ""
    for open_gap in (6, 9, 13, 18):
        sort_order = {}
        for _ in range(6):
            if time.time() - t0 > limit_value: break
            try: ents, res = _assemble(F, target_goal, open_gap, sort_order)
            except CannotJoin as e: fails_check = str(e); continue
            res["routing"] = round(time.time() - t0, 1); come_out = {t["fluid_type"] for f in F for c in f["build_design"]["layer_count"] for t in c.get("pipe_entities", []) if t["material_flow"] == "output"}
            slow_mode = 3600 / max(per_minute, .05); warm_up = round(max(72000, 30 * slow_mode)); take_measurement = round(max(18000, 10 * slow_mode)); r = simulate(ents, target_goal, per_minute, warm_up, take_measurement, come_out)
            if not r["ok"] and r["obtained"] >= .5 * per_minute: r = simulate(ents, target_goal, per_minute, 5 * warm_up, 2 * take_measurement, come_out)      # long chains take time to fill
            return {**r, **res, "ents": ents}
    return {"ok": False, "obtained": 0, "report_text": f"no route for: {fails_check}", "ents": None}
