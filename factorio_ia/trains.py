"""Train lines: placement, monitoring, and repair. Blueprints and their rules are in station_blueprints.py, and the shared network is in rail_network.py."""
import math
from collections import Counter
from .station_blueprints import *
from .rail_network import Networks, platform_box
class TrainManager(Networks):
    networks_ = True      # tests disable it to exercise standalone lines
    """The part of World that places and monitors train lines."""
    def _inserter_arm(self, found_ones, goal_point, on_hand=lambda i: 0, placed_objects=INSERTERS):
        """Inserter that fills the belt (or moves 'meta' items per minute) with current research: use one already in storage or the cheapest one. If none meets the target, use the fastest. Returns its name and the throughput per minute of a whole station."""
        n, g = map(int, self.L('local f=game.forces.player rcon.print((1+f.inserter_stack_size_bonus).." "..(1+f.bulk_inserter_capacity_bonus))').split())
        L = [(b, min(placed_objects * v * (g if b == "bulk-inserter" else n), 1550 if b == "inserter" else 9999)) for b, v in ITERATIONS.items() if b == "inserter" or found_ones(b, 2 * placed_objects)]
        goal_point = .95 * (CONVEYOR_BELTS.get(goal_point, 2700) if isinstance(goal_point, str) else goal_point); B = [q for q in L if q[1] >= goal_point]
        return next((q for q in B if on_hand(q[0]) >= 2 * placed_objects), B[0]) if B else max(L, key=lambda q: q[1])
    def _order(self, des, s): return sorted(des, key=lambda d: self.F[d]["goes_out"]["c"][1], reverse=s != 4)      # route the outermost belt along the outer row so the belts never cross
    def _mine_sites(self, des, item, pa):
        """Plan the station inputs together before building anything."""
        from .world import E, CannotDo, CannotJoin, STEP_DELTA
        from .belt_router import PIPE_CROSSING
        if pa.get("tanks_used"):
            a, b = tuple(self.F[des[0]]["goes_out"]["c"]), pa["wall_gate"]; area_box = self._area_box(a, b, m=35); M = self.map_layout(area_box)
            name_text = f"the {item} pipe from {des[0]} to the loading station"
            if a not in M.pipe_entities or M.pipe_entities[a] not in (item, "?"): raise CannotDo(f"{des[0]} has no usable {item} pipe at its outlet")
            r = self.J('''local s=game.surfaces.nauvis local entity_kinds={"pipe","pipe-to-ground","infinity-pipe"}
             local function seg(x,y) local e=s.find_entities_filtered{position={x+.5,y+.5},radius=.4,type=entity_kinds}[1] return e and e.get_fluid_segment_id(1) end
             local a,b=seg(%d,%d),seg(%d,%d) local o={m={},u={}} local fl=math.floor for _,e in pairs(s.find_entities_filtered{type=entity_kinds,area={{%d,%d},{%d,%d}}}) do local g=e.get_fluid_segment_id(1) local x,y=fl(e.position.x),fl(e.position.y)
              if g and (g==a or g==b) then o.m[#o.m+1]={x,y} elseif e.type=="pipe-to-ground" then o.u[#o.u+1]={x,y,e.direction} end end rcon.print(helpers.table_to_json(o))''' % (*a, *b, *area_box))
            own_items = {a, b} | {tuple(q) for q in r["m"] or []}
            M.occupied_tiles |= M.port_numbers - set(M.pipe_entities); M.pipe_entities = {q: item if q in own_items and v in (item, "?") else "?" for q, v in M.pipe_entities.items()}
            for x, y, d in r["u"] or []:
                dx, dy = STEP_DELTA[(d + 8) % 16]; M.underground_pipe.update((d % 8, (x + dx * i, y + dy * i)) for i in range(1, PIPE_CROSSING + 1))
            occupied_tiles, pipe_entities = set(M.occupied_tiles), dict(M.pipe_entities)
            try: M.fluid_pipe(item, {a}, {b}, item)
            except CannotJoin: raise CannotDo(f"no free path for {name_text}")
            upper_cap = int(self.L("rcon.print(prototypes.utility_constants.default_pipeline_extent)") or 320)
            ents, _ = self._split_pipe(M, M.route_trace, item, occupied_tiles, pipe_entities, self._network_box(a), self._network_box(b), upper_cap)
            return [ents]
        va = lambda d, p, extra=(): self.carries_item(item, [(p, E)], (tuple(self.F[d]["goes_out"]["c"]), self.F[d]["goes_out"].get("d", E)), self.F[d]["goes_out"]["entity_kind"], extra=extra)[0]
        if len(des) == 1: return [va(des[0], pa["wall_gate"])]
        a, b = self._order(des, pa["goes_out"][2]); p, q = pa["wall_gate"], pa["wall_gate2"]; wrong_ones = None; same_value = self.F[a]["goes_out"]["entity_kind"] == self.F[b]["goes_out"]["entity_kind"]
        for d, x, e, y in [(a, p, b, q), (b, q, a, p)] + ([(b, p, a, q), (a, q, b, p)] if same_value else []):
            cap_pipe_end = [{"name": "wooden-chest", "x": y[0] + .5 - i, "y": y[1] + .5, "dir": 0, "id": "reserve_stock"} for i in (0, 1)]      # reserve the input for the other station
            try:
                l = [z for z in va(d, x, cap_pipe_end) if z.get("id") != "reserve_stock"]; already_now = {(z["name"], z["x"], z["y"]) for z in l}
                return [l, [z for z in va(e, y, l) if (z["name"], z["x"], z["y"]) not in already_now]]
            except CannotDo as err: wrong_ones = wrong_ones or err
        raise wrong_ones
    def train_service(self, origin, nearby_location=None):
        """New line: bring the output from 'origin' close to 'nearby_location' or to the center of the base."""
        from .world import E, CannotDo
        des = [origin] if isinstance(origin, str) else list(dict.fromkeys(origin)); origin = des[0]
        fluid_type = any((self.F[d]["goes_out"] or {}).get("entity_kind") == "pipe" for d in des); train_wagon = "fluid-wagon" if fluid_type else "cargo-wagon"
        if fluid_type and len(des) > 1: raise CannotDo("a fluid train needs exactly one source: it cannot take two pipe outputs or mix a pipe and a belt")
        if len(des) > 2: raise CannotDo("one line takes the output of one or two constructions, a wagon for each: build another line for the rest; it joins the same network")
        f = self.F[origin]; item = f["item"]; R = self.C.d["craft_recipes"]; T = self.mod("craft_materials"); T = T if isinstance(T, dict) else {}; found_ones = lambda i, n=1: R.get(i, {}).get("ok") or T.get(i, 0) >= n
        for d in des:
            q = self.F[d]
            if not q["goes_out"] or q["goes_out"]["entity_kind"] not in (*CONVEYOR_BELTS, "pipe") or q["site_kind"] not in ("mine", "factory"): raise CannotDo(f"{d} has no output {'pipe' if fluid_type else 'belt'}: a train line starts at a mine or a factory of yours")
            if q.get("destination_site") or "labs" in q["connected_items"]: raise CannotDo(f"the output of {d} already goes to {q.get('destination_site') or 'the labs'}; a train line needs a mine or factory whose output is still free")
            if q["item"] != item: raise CannotDo(f"{origin} makes {item} and {d} makes {q['item']}: a train line carries a single material. Build one line for each")
        if any([self._has_output_end(self.F[d]) for d in des]): self.save_game()
        base = ("rail", "locomotive", train_wagon, "train-stop"); open_end = lambda i: R.get(i, {}).get("ok")
        if (b := [i for i in (*base, "pump", "storage-tank", "pipe", "pipe-to-ground", "inserter", "small-electric-pole", "iron-chest", *(("rail-signal", "rail-chain-signal") if self.networks_ else ())) if not open_end(i)] if fluid_type else [i for i in base if not found_ones(i)]): raise CannotDo("trains cannot be made yet:" + "".join(f" {i}{self._blocked(i)}" for i in b))
        fuel = next((i for i in ("coal", "solid-fuel", "rocket-fuel", "wood") if T.get(i, 0) >= 40), "coal")
        o = tuple(f["goes_out"]["c"]); q = self.F[nearby_location]["area_box"] if nearby_location else None; m = ((q[0] + q[2]) // 2, (q[1] + q[3]) // 2) if q else tuple(self.center_point()); straight_run = abs(o[0] - m[0]) + abs(o[1] - m[1])
        if straight_run < 150: raise CannotDo(f"the output of {origin} is only {straight_run} tiles from there: a {'pipe' if fluid_type else 'belt'} with connect is simpler and cheaper. Trains are for more than 150 tiles")
        if len(des) > 1 and (l := sum(abs(a - b) for a, b in zip(self.F[des[1]]["goes_out"]["c"], o))) > 150: raise CannotDo(f"the outputs of {origin} and {des[1]} are {l} tiles apart: one station cannot take both. Build one line for each")
        nom, _, target_area = self.power_pole(); storage_chest = "steel-chest" if found_ones("steel-chest", 24) else "iron-chest"; self._lane_notice = ""
        if fluid_type:
            total, conveyor_belt, move_entity = f["per_minute"], "pipe", WAGONS * PUMPING; inserter_arm = "fast-inserter" if open_end("fast-inserter") and T.get("fast-inserter", 0) >= 2 else "inserter"
            if not open_end(nom): nom, target_area = "small-electric-pole", 2.5
            if not open_end(storage_chest): storage_chest = "iron-chest"
            layout_blueprint = lambda c, load_amount: train_station(*c, load_amount, conveyor_belt, inserter_arm, nom, target_area, storage_chest)
        else:
            total = sum(min(self.F[d]["per_minute"], CONVEYOR_BELTS[self.F[d]["goes_out"]["entity_kind"]]) for d in des); entity_kinds = [self.F[d]["goes_out"]["entity_kind"] for d in des]
            # the unloading belt carries output from all mines if one is already connected
            conveyor_belt = max(entity_kinds, key=CONVEYOR_BELTS.get); conveyor_belt = conveyor_belt if CONVEYOR_BELTS[conveyor_belt] >= total else next((c for c in CONVEYOR_BELTS if CONVEYOR_BELTS[c] >= total and found_ones(c, 80)), max([c for c in CONVEYOR_BELTS if c == conveyor_belt or found_ones(c, 80)], key=CONVEYOR_BELTS.get)); div = {"transport-belt": "splitter"}.get(conveyor_belt, conveyor_belt.replace("transport-belt", "splitter")); div = div if T.get(div, 0) or found_ones(div) and not any(q > 0 for q in self.item_counts({div: 1}, smelt_materials=True, force_action=False, all_contents=True)[3].values()) else ""
            if not div: self._lane_notice = " There was no splitter for its unload belt, so if only one lane of that belt is used, one wagon stays full: use both lanes."
            inserter_arm, move_entity = self._inserter_arm(found_ones, max(CONVEYOR_BELTS[conveyor_belt], sum(CONVEYOR_BELTS[c] for c in entity_kinds)), lambda i: T.get(i, 0), placed_objects(target_area)); kind_ = lambda c, i: self.F[self._order(des, c[2])[i]]["goes_out"]["entity_kind"]; layout_blueprint = lambda c, load_amount: train_station(*c, load_amount, kind_(c, 0) if load_amount else conveyor_belt, inserter_arm, nom, target_area, storage_chest, kind_(c, 1) if load_amount and len(des) > 1 else "", div)
        # find space for both stations, putting the loading station as close to the output as possible
        output_ports = [self.F[d]["goes_out"]["c"] for d in des]; M = self.map_layout((o[0] - 90, o[1] - 70, o[0] + 90, o[1] + 70)); occupied_tiles = self._available_space(M)(M.occupied_tiles); A = []
        if fluid_type and M.pipe_entities.get(o) not in (item, "?"): raise CannotDo(f"{origin} has no usable {item} pipe at its outlet")
        for x in range(o[0] - 58 & ~1, o[0] + 60, 2):
            for y in range((o[1] - 50) | 1, o[1] + 50, 2):
                for s in (4, 12):
                    X, Y, w, h = station_box(x, y, s)
                    if occupied_tiles(X, Y, w, h) or fluid_type and not fluid_wagon_site(M, x, y, s): continue
                    p = fluid_wagon_opening(x, y, s) if fluid_type else (x - 26, y + 4) if s == 4 else (x + 6, y - 5)
                    if len(des) > 1 and max(q[0] for q in output_ports) > p[0] - 8: continue      # two belts need space to approach from the left
                    A.append((bool(occupied_tiles(*platform_box(x, y, s))), max(abs(p[0] - q[0]) + abs(p[1] - q[1]) for q in output_ports) + (0 if fluid_type or p[0] > o[0] else 30) + abs(x - m[0]) * .3 + abs(y - m[1]) * .3, (x, y, s)))
        build_locations = self.build_locations(34, 12, izq=0, center_point=m) if fluid_type else self.build_locations(34, 12, [m], izq=0)
        B = [((c[0] + 33) & ~1, (c[1] + 4) | 1, 4) for c in build_locations[:40]]; B += [(x - 30, y, 12) for x, y, _ in B]; B.sort(key=lambda c: abs(c[0] - m[0]) + abs(c[1] - m[1]) + .5 * (abs(c[0] - o[0]) + abs(c[1] - o[1])))
        # a train saves nothing if the free spot is as far away as the mine itself
        nearby_ = [abs(c[0] - m[0]) + abs(c[1] - m[1]) for c in B]; B0 = [c for c, l in zip(B, nearby_) if straight_run - l >= 90]
        b4, b12 = [c for c in B0 if c[2] == 4][:12], [c for c in B0 if c[2] == 12][:12]; B = [c for q in zip(b4, b12) for c in q] + b4[len(b12):] + b12[len(b4):]
        if nearby_ and not B: raise CannotDo(f"the nearest free ground for a station (32x10 tiles) is {min(nearby_)} tiles from there, so a train would save almost nothing: use connect")
        if not A: raise CannotDo(f"no free ground of 32x10 tiles for a station near the output of {origin}")
        if not B: raise CannotDo("no free ground of 32x10 tiles for a station there")
        bad_one0 = self._blocked_area((o[0] - 90, o[1] - 70, o[0] + 90, o[1] + 70)); reason_why = {4: [], 12: []}
        vet = lambda c, fn: any(bad_one0((X + i, Y + j)) for X, Y, w, h in [fn(*c)] for i in range(0, w, 2) for j in range(0, h, 2))
        for path_step in (True, False):      # try spots with room for the double-track transition first, facing both ways in case one side is blocked
            for an, sc, c in sorted(A):
                q = reason_why[c[2]]
                if path_step and an or len(q) == 4 or any(abs(c[0] - k[0]) + abs(c[1] - k[1]) <= 12 for _, k in q) or vet(c, platform_box if path_step else station_box): continue
                q.append((sc, c))
        d1, d2 = sorted((reason_why[4], reason_why[12]), key=lambda q: q[0][0] if q else 1e9)
        L = [c for a, b in zip(d1, d2) for _, c in (a, b)] + [c for _, c in d1[len(d2):] + d2[len(d1):]]
        if not L: raise CannotDo(f"the free ground for a station near the output of {origin} is too close to {', '.join(q for q in self._what_blocks(*o, 60) if q in ('enemy nests', 'other tracks', 'unexplored land')) or 'enemy nests, other tracks or unexplored land'}")
        # share a network from the first line: a tree-shaped network never cuts the map in two. Use a standalone line if space or materials run short
        red = ""
        if self.networks_:
            try: return self.network_line(des, total, item, o, m, L, B, layout_blueprint, nom, conveyor_belt, move_entity, fuel)
            except CannotDo as e: red = f" It has its own separate track, because it could not join a shared network: {e}."
        L = L[:6]
        x0, y0, x1, y1 = self._area_box(*[c[:2] for c in L + B], m=90); M = self.map_layout((x0, y0, x1, y1)); bad_one = self._blocked_area((x0, y0, x1, y1)); latest = "no free way for the track between the two places: water, cliffs, buildings, nests or other tracks close it"
        is_inside = lambda p: x0 + 2 < p[0] < x1 - 2 and y0 + 2 < p[1] < y1 - 2; full_ones = set(M.occupied_tiles)
        wall_sections, lines_, underground_part = self._steps_for((x0, y0, x1, y1)); crosses_track = {**dict.fromkeys(wall_sections), **lines_}
        def open_gap(c, border_tile=1): X, Y, w, h = station_box(*c); return {(X + i, Y + j) for i in range(-border_tile, w + border_tile) for j in range(-border_tile, h + border_tile)}
        connection_opening = lambda c: {(c[0] + (i if c[2] == 4 else -1 - i), c[1] + j) for i in (0, 1) for j in (-1, 0)}
        goal_points = {b: 1.5 * (abs(b[0] - m[0]) + abs(b[1] - m[1])) for b in B if not open_gap(b, 0) & full_ones and not any(bad_one(k) for k in open_gap(b, 0)) and (not fluid_type or fluid_wagon_site(M, *b))}      # favor spots closer to the destination
        best_option = None
        for a in L:
            Ka = open_gap(a) - connection_opening(a); still_remaining = dict(goal_points)
            if any(bad_one(k) for k in Ka): continue
            for _ in range(8):      # route around any spot where the game rejects a piece
                Q = {b: k for b, k in still_remaining.items() if not open_gap(b, 0) & Ka}
                if not Q: break
                v = set(); r = trace_route(a, Q, lambda c: c in full_ones and c not in crosses_track or c in Ka or bad_one(c), is_inside, crosses_track, seen_one=v)
                if not r:
                    if v:
                        p = min(v, key=lambda q: abs(q[0] - m[0]) + abs(q[1] - m[1]))
                        if not best_option or abs(p[0] - m[0]) + abs(p[1] - m[1]) < abs(best_option[0] - m[0]) + abs(best_option[1] - m[1]): best_option = p
                    break
                b, C = r; K = Ka | (open_gap(b) - connection_opening(b))
                V, map_tiles, plan_steps = components(C)
                if K & set(map_tiles): still_remaining.pop(b); continue      # the route crosses the station itself
                if len(set(map_tiles)) < len(map_tiles): latest = "the only track found crosses itself"; still_remaining.pop(b); continue
                pa, pb = layout_blueprint(a, True), layout_blueprint(b, False); text_lines, cable_wires = self._rail_poles(pa["power_pole"], pb["power_pole"], plan_steps, full_ones | set(map_tiles) | K | {(i + u, j + v) for i, j in map_tiles for u in (-1, 0, 1) for v in (-1, 0, 1)}, nom)
                if text_lines is None: latest = "no room for the power poles along the track"; still_remaining.pop(b); continue
                gates_placed, wall_section, cap_ends = self._crossings(V, map_tiles, wall_sections, underground_part)
                ents = V + gates_placed + pa["ents"] + pb["ents"] + text_lines; segment_length = 2 * len(C) + 18 * sum(t[0] == "c" for t in C)
                self.pay_cost(Counter(self._cost_to_build(ents)) + Counter({"locomotive": 2, train_wagon: WAGONS, fuel: 40, **({conveyor_belt: math.ceil(1.1 * (abs(o[0] - pa["wall_gate"][0]) + abs(o[1] - pa["wall_gate"][1])))} if not fluid_type else {})}))      # calculate the cost before changing anything
                r = self.mod("whole_layout_fits", ents=[e for e in ents if e not in gates_placed and not (e["name"] == "straight-rail" and {(e["x"] + i, e["y"] + j) for i in (-1, 0) for j in (-1, 0)} & cap_ends)])
                if r["wrong_ones"]: full_ones |= {(math.floor(i) + u, math.floor(j) + v) for i, j in r["wrong_ones"] for u in (-1, 0) for v in (-1, 0)}; latest = "the game refuses some pieces of the track"; continue
                t, g = self._place_train(des, total, item, pa, pb, ents, cable_wires, map_tiles, segment_length, conveyor_belt, move_entity, fuel, E, wall_section); return t + red, g
        if latest.startswith("no free way") and (p := best_option or (B[0] if not goal_points else L[0])):
            if (what_kind := self._what_blocks(p[0], p[1])): latest = f"no free way for the track between the two places: blocked around ({p[0]},{p[1]}) by {', '.join(what_kind)}" + (self._nest_in_the_way(p[0], p[1], nearby_location) if "enemy nests" in what_kind else "")
        raise CannotDo(latest)

    def _nest_in_the_way(self, x, y, nearby_location=None):
        """Which nest blocks the track and what can be done about it. Tracks stay at least about 40 tiles away from every nest."""
        N = sorted((math.dist((x, y), e[:2]), *e[:2]) for e in self._enemies())
        if not N: return ""
        _, a, b = N[0]; F = sorted((math.dist((a, b), (min(max(a, q[0]), q[2]), min(max(b, q[1]), q[3]))), n) for n, f in self.F.items() if (q := f.get("area_box")))
        haz = f"clear_nests near {F[0][1]} attacks it" if F and F[0][0] <= 150 else f'clear_nests with "near":"{a:.0f},{b:.0f}" attacks it, and other nests further along may block the way too'
        return f". Tracks keep about 40 tiles away from nests and worms, and the nearest one is around ({a:.0f},{b:.0f}): {haz}" + ('; or try another destination, such as "near":"base"' if nearby_location else "")

    def _place_train(self, des, total, item, pa, pb, ents, cable_wires, map_tiles, segment_length, conveyor_belt, move_entity, fuel, E, wall_section=()):
        from .world import CannotDo
        fluid_type = conveyor_belt == "pipe"; train_wagon = "fluid-wagon" if fluid_type else "cargo-wagon"; run_all = list(ents); open_end = []
        try: items_consumed = Counter(self.build_entities(ents, before_state=lambda: (self.mod("tear_down", components=[w[:3] for w in wall_section]), open_end.append(1))) if wall_section else self.build_entities(ents))
        except CannotDo:
            if open_end: self._wall(wall_section)
            raise
        def remove_one(reason_why): self.mod("remove_train", train_stop=pa["train_stop"]); self.mod("tear_down", components=self._item_list(run_all)); self._wall(wall_section); raise CannotDo(reason_why + ". Everything new was removed and is back in stock")
        try:
            self._wire(cable_wires)
            for l in self._mine_sites(des, item, pa): items_consumed.update(self.build_entities(l)); run_all += l
            c = {"locomotive": 2, train_wagon: WAGONS}; g, charge_cost = self.pay_cost(c, upper_cap=False); items_consumed.update(g); charge_cost()
        except CannotDo as e: remove_one(str(e))
        n = f"F{max([int(k[1:]) for k in self.F] + [int(self.C.d.get('latest_one', 0))]) + 1}"
        r = self.mod("train_service", item=item, fluid_type=fluid_type, fuel=fuel, load_amount={"xy": pa["train_stop"], "name_text": f"{n} {item} load"}, unload_cargo={"xy": pb["train_stop"], "name_text": f"{n} {item} unload"}, rolling_stock=[[train_wagon if 0 < i <= WAGONS else "locomotive", *t] for i, t in enumerate(pa["train_service"])], coal_item=pa["coal_item"], chest_entities=pa["chest_entities"] + pb["chest_entities"], clear_area=[list(k) for k in map_tiles], rail_tracks=sum(e["name"] in RAIL_TRACKS for e in ents))
        if not r["ok"]:
            self.mod("charge_cost", q={}); remove_one(f"the safety check of the track failed: {r['wrong_ones']}")
        items_consumed[fuel] += r["fuel"]; stock = WAGONS * (FLUID_WAGON if fluid_type else r["pile"] * r["open_gaps"]); inserter_arms = move_entity
        # one trip: round trip at about 40 tiles per second, including acceleration, braking, and inserter loading and unloading time
        train_trip = 2 * (segment_length / 40 + 12) / 60; cap = min(CONVEYOR_BELTS.get(conveyor_belt, inserter_arms), inserter_arms, stock / (train_trip + 2 * stock / max(1, inserter_arms))); p = min(total, cap)
        k = self.new_one(site_kind="train", item=item, per_minute=p if fluid_type else round(p), goes_out={"c": list(pb["wall_gate"]), "entity_kind": conveyor_belt}, area_box=self._area_box_for(pb["ents"]), components=self._item_list(run_all), train_stop=pa["train_stop"], fuel=fuel, coal_item=pa["coal_item"], chest_entities=pb["chest_entities"], origin_point=" and ".join(des), wall_section=[list(w) for w in wall_section], **({"tanks_used": pb["tanks_used"]} if fluid_type else {}))
        for d in des: self.F[d]["destination_site"] = k
        self.save_game()
        return (f"PLACED: {k} is a train line for {item}: it loads the output of {self.F[k]['origin_point']}{" (a wagon for each)" if len(des) > 1 else ""} and unloads {self.where_at(k)}, {segment_length} tiles of its own track with one train ({WAGONS} wagons, a locomotive at each end). It can carry about {p:.0f}/min. "
                + self._count_crossings(ents) + f"No collision is possible: no other train or track touches this one, and the program checked the whole track in the game. {k} needs power for its {'pumps and fuel arms' if fluid_type else 'arms'} (its poles also reach the load station, so power {k} first and then {self.F[k]['origin_point']}). Then use connect to take {item} from {k}: its {'pipe' if fluid_type else 'belt'} ends at ({pb['wall_gate'][0]},{pb['wall_gate'][1]}). "
                f"Its locomotives and the two chests that refill them hold {r['fuel']} {fuel}; the status warns when it runs low, and feed with \"to\":\"{k}\" fills the chests." + self._lane_notice), dict(items_consumed)

    @staticmethod
    def _count_crossings(ents):
        p, b = sum(e["name"] == "gate" for e in ents), sum(e.get("connection_opening") == "input" or e["name"] == "pipe-to-ground" and e["dir"] in (0, 12) for e in ents)
        return (f"It crosses the wall of the base through {p} gates, which open only when the train or a player comes, so the wall stays closed. " if p else "") + (f"It passes over {b} belts or pipes of the base, which now go underground at that point and keep working. " if b else "")
    def _steps_for(self, area_box):
        """Walls, straight belts, and straight pipes that a track can cross."""
        wall_sections = {tuple(w[:2]): w[2:] for w in self.J('''local o={} for _,e in pairs(game.surfaces.nauvis.find_entities_filtered{force="player",type={"wall","gate"},area={{%d,%d},{%d,%d}}}) do o[#o+1]={math.floor(e.position.x),math.floor(e.position.y),e.name,e.direction} end rcon.print(helpers.table_to_json(o))''' % tuple(area_box)) or []} if self.C.d["craft_recipes"].get("gate", {}).get("ok") or self.mod("craft_materials").get("gate", 0) >= 40 else {}
        return (wall_sections, *self._crossable(area_box))
    @staticmethod
    def _crossings(V, map_tiles, wall_sections, underground_part):
        """(gates and underground pieces to place, pieces to remove, newly blocked tiles)."""
        dv = {(e["x"] + i, e["y"] + j): e["dir"] for e in V if e["name"] == "straight-rail" for i in (-1, 0) for j in (-1, 0)}; path_step = [c for c in map_tiles if c in wall_sections]; cap_ends = set(path_step)
        gates_placed = [{"name": "gate", "x": x + .5, "y": y + .5, "dir": GATE[dv[x, y]]} for x, y in path_step]; wall_section = [[wall_sections[c][0], c[0] + .5, c[1] + .5, wall_sections[c][1]] for c in path_step]
        for c in map_tiles:
            if c in underground_part and c not in wall_sections: cap_ends.add(c); q = underground_part[c]; gates_placed += [e for e in q[0] if e not in gates_placed]; wall_section += [e for e in q[1] if e not in wall_section]
        return gates_placed, wall_section, cap_ends
    def _crossable(self, area_box):
        """Straight belts and pipes that can run under a track: ({tile: direction of the crossing track}, {tile: (underground pieces, pieces to remove)})."""
        from .belt_router import CROSSING
        d = self.J('''local s,f=game.surfaces.nauvis,game.forces.player local A={{%d,%d},{%d,%d}} local fl=math.floor local o={b={},t={},m={}}
         for _,b in pairs(s.find_entities_filtered{force=f,type="transport-belt",area=A}) do if b.belt_shape=="straight" and #b.belt_neighbours.inputs==1 then o.b[#o.b+1]={fl(b.position.x),fl(b.position.y),b.direction,b.name} end end
         for _,p in pairs(s.find_entities_filtered{force=f,type="pipe",area=A}) do local v,n=0,0 for _,k in pairs(p.get_fluid_box_pipe_connections(1)) do if k.target then n=n+1 if math.abs(k.target_position.x-p.position.x)<.5 then v=v+1 end end end if n==2 and v~=1 then o.t[#o.t+1]={fl(p.position.x),fl(p.position.y),v==2 and 0 or 4,p.name} end end
         for _,i in pairs(s.find_entities_filtered{force=f,type="inserter",area=A}) do for _,c in pairs{i.pickup_position,i.drop_position} do o.m[#o.m+1]={fl(c.x),fl(c.y)} end end rcon.print(helpers.table_to_json(o))''' % tuple(area_box))
        T = self.mod("craft_materials"); T = T if isinstance(T, dict) else {}; found_ones = lambda i: self.C.d["craft_recipes"].get(i, {}).get("ok") or T.get(i, 0) >= 8
        M = {tuple(c) for c in d["m"] or []}; axes, underground_part = {}, {}
        for L, fluid_pipe in ((d["b"] or [], False), (d["t"] or [], True)):
            G = {(x, y): (k, n) for x, y, k, n in L}
            for (x, y), (k, n) in G.items():
                u = "pipe-to-ground" if fluid_pipe else n.replace("transport-belt", "underground-belt")
                if (fluid_pipe and n != "pipe") or (not fluid_pipe and n not in CROSSING) or not found_ones(u): continue
                east_side = k % 8 == 4; v = x if east_side else y; X = v if v % 2 else v + 1; P = [(X + i, y) if east_side else (x, X + i) for i in (-2, -1, 0, 1)]      # the track takes up the two middle tiles
                if any(G.get(p) != (k, n) for p in P) or M & set(P): continue
                a, b = P[0], P[3]; add_piece = lambda c, d_, **q: {"name": u, "x": c[0] + .5, "y": c[1] + .5, "dir": d_, **q}
                if fluid_pipe: E_ = [add_piece(a, 12 if east_side else 0), add_piece(b, 4 if east_side else 8)]
                else: E_ = [add_piece(a, k, connection_opening="input" if k in (4, 8) else "output"), add_piece(b, k, connection_opening="output" if k in (4, 8) else "input")]
                axes[x, y] = 0 if east_side else 4; underground_part[x, y] = (E_, [[n, p[0] + .5, p[1] + .5, k if not fluid_pipe else 0] for p in P])
        return axes, underground_part
    def _wall(self, wall_section):
        """Restore the stretch of wall removed by a train line."""
        if wall_section: self.build_entities([{"name": n, "x": x, "y": y, "dir": d} for n, x, y, d in wall_section])
    @staticmethod
    def _cost_to_build(ents):
        c = Counter()
        for e in ents: c["rail" if e["name"] in RAIL_TRACKS else e["name"]] += RAIL_TRACKS.get(e["name"], 1)
        return c
    def _blocked_area(self, area_box, except_for=()):
        """Tiles off limits to track even when empty: unexplored, near a nest, or next to another track."""
        d = self.J('''local all_contents=remote.call("companero_ia","explored_terrain") local s,f=game.surfaces.nauvis,game.forces.player local A={{%d,%d},{%d,%d}} local o={x={},n={},v={}}
         for x=math.floor(A[1][1]/32),math.floor(A[2][1]/32) do for y=math.floor(A[1][2]/32),math.floor(A[2][2]/32) do if not s.is_chunk_generated({x,y}) or not (all_contents or f.is_chunk_charted(s,{x,y})) then o.x[#o.x+1]={x,y} end end end
         for _,e in pairs(s.find_entities_filtered{type={"unit-spawner","turret"},force="enemy",area=A}) do o.n[#o.n+1]={math.floor(e.position.x/8),math.floor(e.position.y/8)} end
         for _,e in pairs(s.find_entities_filtered{type={"straight-rail","half-diagonal-rail","curved-rail-a","curved-rail-b","legacy-straight-rail","legacy-curved-rail","rail-ramp"},area=A}) do o.v[#o.v+1]={math.floor(e.position.x),math.floor(e.position.y),e.type:find("curved") and 5 or 4} end rcon.print(helpers.table_to_json(o))''' % tuple(area_box))
        X = {tuple(c) for c in d["x"] or []}; N = {(a + i, b + j) for a, b in d["n"] or [] for i in range(-5, 6) for j in range(-5, 6)}; V = {(a + i, b + j) for a, b, r in d["v"] or [] for i in range(-r, r) for j in range(-r, r)} - set(except_for)
        return lambda c: (c[0] // 32, c[1] // 32) in X or (c[0] // 8, c[1] // 8) in N or c in V
    def _what_blocks(self, x, y, r=28):
        """Specific obstacles around (x, y) when no route can be found for the track."""
        d = self.J('''local all_contents=remote.call("companero_ia","explored_terrain") local s,f=game.surfaces.nauvis,game.forces.player local A={{%d,%d},{%d,%d}} local o={}
         if s.count_tiles_filtered{area=A,collision_mask="water_tile",limit=1}>0 then o[#o+1]="water" end
         if s.count_entities_filtered{area=A,type="cliff",limit=1}>0 then o[#o+1]="cliffs" end
         if s.count_entities_filtered{area={{%d,%d},{%d,%d}},force="enemy",type={"unit-spawner","turret"},limit=1}>0 then o[#o+1]="enemy nests" end
         if s.count_entities_filtered{area=A,type={"straight-rail","half-diagonal-rail","curved-rail-a","curved-rail-b","legacy-straight-rail","legacy-curved-rail","rail-ramp"},limit=1}>0 then o[#o+1]="other tracks" end
         if s.count_entities_filtered{area=A,force=f,limit=1}>0 then o[#o+1]="buildings" end
         for cx=math.floor(A[1][1]/32),math.floor(A[2][1]/32) do for cy=math.floor(A[1][2]/32),math.floor(A[2][2]/32) do if not s.is_chunk_generated({cx,cy}) or not (all_contents or f.is_chunk_charted(s,{cx,cy})) then o[#o+1]="unexplored land" break end end if o[#o]=="unexplored land" then break end end
         rcon.print(helpers.table_to_json(o))''' % (x - r, y - r, x + r, y + r, x - r - 40, y - r - 40, x + r + 40, y + r + 40))
        return d if isinstance(d, list) else []
    def _rail_poles(self, a, b, plan_steps, full_ones, nom):
        """Poles beside the track that connect the two stations: (pieces, wires), or (None, None) if they do not fit."""
        T = self.mod("craft_materials"); T = T if isinstance(T, dict) else {}; large = self.C.d["craft_recipes"].get("big-electric-pole", {}).get("ok") or T.get("big-electric-pole", 0) >= len(plan_steps) // 12 + 4
        d = self.J('''local o={} for _,n in pairs{"big-electric-pole","%s"} do o[n]=prototypes.entity[n].get_max_wire_distance() end rcon.print(helpers.table_to_json(o))''' % nom); entity_kinds = [(n, d[n], k) for n, k in ((("big-electric-pole", 2),) if large else ()) + ((nom, 1),)]
        act, al, i, P, W, used_entities = a, d[nom], 0, [], [], set(); fin = len(plan_steps) - 1; check_that = [(u, v) for u in range(-7, 8) for v in range(-7, 8) if 2 <= max(abs(u), abs(v))]; check_that.sort(key=lambda q: abs(q[0]) + abs(q[1]))
        for _ in range(400):
            if math.dist(act, b) <= min(al, d[nom]) - .2: W.append([*act, *b]); return P, W
            best_option = None
            for n, la, k in entity_kinds:
                r = min(al, la) - .2
                for j in range(min(fin, i + int(r) // 2 + 6), i - 1, -1):
                    for u, v in check_that:
                        x, y = int(plan_steps[j][0]) + u, int(plan_steps[j][1]) + v; c = (x + k / 2, y + k / 2)
                        if math.dist(act, c) > r or any((x + p, y + q) in full_ones or (x + p, y + q) in used_entities for p in range(k) for q in range(k)): continue
                        m = (j, -math.dist(c, b)); 
                        if not best_option or m > best_option[0]: best_option = (m, c, n, la, k, j, (x, y))
                        break
                    if best_option and best_option[0][0] >= j: break
            if not best_option or best_option[5] <= i and math.dist(best_option[1], b) >= math.dist(act, b) - .5: return None, None
            _, c, n, la, k, i, (x, y) = best_option; W.append([*act, *c]); P.append({"name": n, "x": c[0], "y": c[1], "dir": 0}); used_entities |= {(x + p, y + q) for p in range(k) for q in range(k)}; act, al = c, la
        return None, None
    def _restock_trains(self):
        from .world import CannotDo
        text_lines, rail_network, good_entries, wrong_ones, items_consumed = {}, {}, [], [], Counter()
        for n, f in self.F.items():
            if f["site_kind"] != "train": continue
            a = f["train_stop"]; b = next((p[1:3] for p in f["components"] if p[0] == "train-stop" and list(p[1:3]) != list(a)), None)
            v = "fluid-wagon" if f.get("tanks_used") else "cargo-wagon"; nt = f.get("trains", 1)
            root = self._root(n) if f.get("red") else None
            if root and root not in rail_network: rail_network[root] = self._planned(root)
            text_lines[n] = dict(train_stop=a, amount_needed=nt, train_wagon=v, train_wagons=WAGONS, rail_tracks=sum(p[0] in RAIL_TRACKS for p in f["components"]), item=f["item"], fuel=f.get("fuel", "coal"), **({"unload_cargo": b} if b else {}), **({"red": root} if root else {}))
        if not text_lines: return good_entries, wrong_ones, items_consumed
        for n, r in (self.mod("repair_trains", text_lines=text_lines, rail_network=rail_network) or {}).items():
            if r.get("wrong_ones"):
                if (broken_entities := self.fallen_pieces().get(n)): wrong_ones.append(f"{n} (its train cannot be put back yet: {', '.join(f'{k} {i}' for i, k in Counter(q['name'] for q in broken_entities).most_common())} of it {'is' if len(broken_entities) == 1 else 'are'} missing, not repaired or broken again during this repair. Send repair again)")
                else: wrong_ones.append(f"{n} ({r['wrong_ones']})")
                continue
            d = text_lines[n]; fuel = d["fuel"]; missing_items = r["missing_items"] or {}; count_items = {**missing_items, fuel: (40 if fuel in ("coal", "wood") else 8) * r["amount_needed"]}
            try: g, charge_cost = self.pay_cost(count_items); charge_cost()
            except CannotDo as e: wrong_ones.append(f"{n} (its train: {e})"); continue
            if self.owes:
                self.mod("charge_cost", q={}, goes_out=dict(Counter(count_items) - Counter(self.owes)))
                wrong_ones.append(f"{n} (its train: missing {', '.join(f'{k} {i}' for i, k in self.owes.items())})"); self.owes = {}; continue
            load_amount, unload_cargo = (train_placements(*xy, dir_) for xy, dir_ in zip((d["train_stop"], d["unload_cargo"]), r["dirs"]))
            rolling_stock = [[[d["train_wagon"] if 0 < i <= WAGONS else "locomotive", *p] for i, p in enumerate(t)] for t in (load_amount, unload_cargo)]
            rr = self.mod("repair_trains", text_lines=text_lines, rail_network=rail_network, name_text=n, rolling_stock=rolling_stock, dirs=r["dirs"], missing_items=missing_items, amount_needed=r["amount_needed"], fuel=count_items[fuel])
            if not rr.get("ok"):
                self.mod("charge_cost", q={}, goes_out=count_items); wrong_ones.append(f"{n} ({rr['wrong_ones']})"); continue
            components = ", ".join(f"{missing_items[i]} {i}" for i in ("locomotive", d["train_wagon"]) if i in missing_items)
            items_consumed.update(g); good_entries.append(f"{n} (its train{': ' + components if components else ' reassembled'})." + (" Fluid in its remaining wagons was lost." if rr.get("fluid_type") else ""))
        return good_entries, wrong_ones, items_consumed

    def _train_data(self, n):
        f = self.F[n]; fuel = f.get("fuel", "coal")
        return self.mod("check_train", train_stop=f["train_stop"], name_text=n, item=f["item"], fuel=fuel, amount_needed=f.get("trains", 1), train_wagon="fluid-wagon" if f.get("tanks_used") else "cargo-wagon", train_wagons=WAGONS, **{k: f[k] for k in ("coal_item", "chest_entities", "tanks_used") if f.get(k)}, **({"red": self._planned(self._root(n))} if f.get("red") else {}))
    def _burn(self, n, r):
        """Fuel used by that line per in-game hour, measured between two checks at least 20 minutes apart: (per hour or None). Restart the measurement if fuel was added between checks."""
        f = self.F[n]; q = f.get("fuel_burn"); t, u = r["tick"], r["item_units"]
        if not q or t < q[0] or u > q[1] + 1: f["fuel_burn"] = [t, u, q[2] if q else None]; self.save_game()
        elif t - q[0] >= 72000: f["fuel_burn"] = [t, u, (q[1] - u) * 216000 / (t - q[0])]; self.save_game()
        k = f["fuel_burn"][2]; return k if k and k >= 1 else None
    def check_train(self, n):
        """Line status: (status text, problem or "")."""
        f = self.F[n]; fuel = f.get("fuel", "coal"); r = self._train_data(n); o = f.get("origin_point")
        if r.get("wrong_ones"): return r["wrong_ones"], r["wrong_ones"]
        t = f"train {r['current_status']}, carrying {r['carries_item']} {f['item']}{f" and {r['other_items']} other things that block its wagons" if r['other_items'] else ''}; {r['unloaded']} waiting in the unloading {'tanks' if f.get('tanks_used') else 'chests'}; fuel left: {r['fuel']}/{r['cap']} in the locomotives, {r['reserve_stock']} in the two chests that refill them"
        k = self._burn(n, r); lasts_for = f"; it burns about {k:.0f} {fuel} an hour, so that lasts {r['item_units'] / k:.1f} h, and the chests have room for {r['fits_here']} more" if k else ""; t += lasts_for
        put_down = f"feed {fuel} to {n}" + (f". It burns about {k:.0f} an hour and its chests have room for {r['fits_here']}: {min(r['fits_here'], 50 * math.ceil(k * 10 / 50))} would last {min(r['fits_here'], 50 * math.ceil(k * 10 / 50)) / k:.0f} h" if k and r["fits_here"] else f". Its chests have room for {r['fits_here']}, so a big load saves feeding it again soon" if r["fits_here"] >= 400 else "")
        if f.get("red") and r["broken_one"]: return t, f"DANGER of collision: the shared network is not as the program built it ({r['broken_one']}). The program stopped its trains; put it back or dismantle this line"
        if not f.get("red") and (r["trains"] > 1 or r["foreign_entities"]): return t, "DANGER of collision: another train or another track was joined to this line. The program stopped its train; remove what was joined"
        if f.get("tanks_used") and (z := self.without_power(n, {"pump"})): return t, f"{len(z)} of its pumps, around ({z[0][0]:.0f},{z[0][1]:.0f}), get no electricity: use power on {n} and check its poles and generators"
        missing_now = r["underground_part"] or r["low_amount"] and r["reserve_minutes"] < r["min"]
        return t, (f"low on fuel ({r['fuel']}/{r['cap']} in the locomotives, {r['reserve_stock']} in its fuel chests; without fuel its trains stay in the station): {put_down}" if missing_now else f"a locomotive is out of fuel ({r['fuel']}/{r['cap']} in the locomotives, {r['reserve_stock']} in its fuel chests): {put_down}") if missing_now or r["dry_one"] else "the train finds no path: its track is broken" if r["current_status"] == "no_path" else f"{' and '.join(already_now)} no longer exists, so {'nothing loads the train' if len(already_now) == len(o.split(' and ')) else 'one of its wagons gets nothing'}" if o and (already_now := [d for d in o.split(" and ") if d not in self.F]) else ""
