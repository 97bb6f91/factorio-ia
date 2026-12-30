"""Rail network: several lines share double tracks linked by signaled junctions. Rules for avoiding collisions and deadlocks:
1. Two tracks, one per direction, with right-hand running to keep trains from meeting head-on. Signals only let trains pass in their direction.
2. Each block holds at most one train, and every block is longer than a train.
3. One train enters a junction at a time. A chain signal at the entrance and a rail signal at the exit let a train enter only if it can clear the junction.
   This applies to four-way junctions where trains can change lines and to straight crossings between two double tracks. The tracks can belong to separate networks: the game merges their blocks.
4. Each station has its own branch, longer than a train, with room for two trains: one at the platform and one waiting clear of the junction.
5. The network is a tree with reserved space at its terminal stations, so trains cannot end up waiting on each other in a loop.
6. Before startup, the whole network is checked in-game to make sure the rails, signals, and trains match the plan."""
import math
from collections import Counter
from .station_blueprints import TILES, CONVEYOR_BELTS, FLUID_WAGON, TURNS, LENGTH, PLAN_STEPS, RAIL_TRACKS, WAGONS, station_box, train_station, rotate_entity, fluid_wagon_site, trace_route

SEGMENT, JUNCTION, MIDDLE = 34, 17, 27      # between signals (a train is 27 tiles long); from the junction center to its edge and to the end of a branch
def _mas(p, *v):
    for a, b in v: p = (p[0] + a, p[1] + b)
    return p
def rail_signal(p, d, before_state, recipe_chain=False):
    """Signal for trains passing through point p in direction d. earlier: place it by the track before the point; otherwise, place it after."""
    x, y = _mas(p, rotate_entity(1.5, .5 if before_state else -.5, d)); return {"name": "rail-chain-signal" if recipe_chain else "rail-signal", "x": x, "y": y, "dir": (d + 8) % 16}
def straight_section(p, d, n=1): return [{"name": "straight-rail", "x": x, "y": y, "dir": d % 8} for i in range(n) for x, y in [_mas(p, rotate_entity(0, -1 - 2 * i, d))]]
def map_tiles(ents):
    """Tiles occupied by straight rails."""
    return [(e["x"] + i, e["y"] + j) for e in ents if e["name"] == "straight-rail" for i in (-1, 0) for j in (-1, 0)]
def bend(p, d, l): P, K, f, _ = TURNS[d, l]; return [{"name": n, "x": p[0] + x, "y": p[1] + y, "dir": k} for n, x, y, k in P], [(p[0] + x, p[1] + y) for x, y in K], _mas(p, f)
def _double_track(d, l):
    """Double-track curve. The point is always on the right-hand track. The left-hand track is 4 tiles away and runs in the opposite direction."""
    f, iz, nd = rotate_entity(0, -4, d), rotate_entity(-4, 0, d), (d + 4 * l) % 16; g = rotate_entity(0, -4, nd); E, K = [], []
    for p, detour_path in (((0, 0), l < 0), (iz, l > 0)):      # the outer track runs straight for 4 tiles before and after the curve
        a = straight_section(p, d, 2) if detour_path else []; q = _mas(p, f) if detour_path else p; c, k, z = bend(q, d, l); b = straight_section(z, nd, 2) if detour_path else []; E += a + c + b; K += map_tiles(a + b) + k
        if p == (0, 0): fin = _mas(z, g) if detour_path else z
    return [(e["name"], e["x"], e["y"], e["dir"]) for e in E], K, fin, nd
DOUBLE_TRACKS = {(d, l): _double_track(d, l) for d in PLAN_STEPS for l in (1, -1)}

def components(travel_path):
    """Double track for a route: (pieces, tiles, waypoints, signal positions [(distance, right signal, left signal)], length)."""
    P, K, Q, S, n = [], [], [], [], 0
    for t in travel_path:
        x, y, d = t[1:4]; Q.append((x, y)); iz = _mas((x, y), rotate_entity(-4, 0, d))
        if t[0] == "r": r = straight_section((x, y), d) + straight_section(iz, d); P += r; K += map_tiles(r); n += 2; S.append((n, rail_signal(_mas((x, y), PLAN_STEPS[d]), d, True), rail_signal(iz, (d + 8) % 16, True)))
        else: G = DOUBLE_TRACKS[d, t[4]]; P += [{"name": m, "x": x + i, "y": y + j, "dir": k} for m, i, j, k in G[0]]; K += [(x + i, y + j) for i, j in G[1]]; Q += [(x + i, y + j) for m, i, j, _ in G[0] if m != "straight-rail"]; n += 26
    return P, K, Q, S, n
def rail_signals(S, segment_length, available_space):
    """One every SEGMENT in each direction, where there is room. The last block is also longer than a train, so a train waiting at one junction leaves the previous one clear."""
    R, latest = [], 0
    for n, a, _ in S:
        if n - latest >= SEGMENT and segment_length - n >= SEGMENT and available_space(a): R.append(a); latest = n
    latest = segment_length
    for n, _, b in reversed(S):
        if latest - (n - 2) >= SEGMENT and n - 2 >= SEGMENT and available_space(b): R.append(b); latest = n - 2
    return R

def rail_crossing(c):
    """Four-way junction: trains can go straight or turn either way from each entrance. Measures 34x34."""
    P = []
    for d in PLAN_STEPS: p = end_tip(c, d, True, JUNCTION); h = (d + 8) % 16; P += straight_section(p, h, JUNCTION) + bend(_mas(p, rotate_entity(0, -2, h)), h, 1)[0] + bend(_mas(p, rotate_entity(0, -6, h)), h, -1)[0]
    return P
def crossing_gap(c, inserter_arms=PLAN_STEPS):
    """Its footprint and the space reserved in front of its branches for future lines."""
    x, y = c; K = {(x + i, y + j) for i in range(-17, 17) for j in range(-17, 17)}
    for d in inserter_arms: K |= {(math.floor(a), math.floor(b)) for i in range(-8, 8) for j in range(-MIDDLE, -17) for a, b in [_mas(c, rotate_entity(i + .5, j + .5, d))]}
    return K
def inserter_arm(c, d):
    """A branch facing d: both tracks, a chain signal at the entrance, and a rail signal at the exit."""
    o, n = (d + 8) % 16, (MIDDLE - JUNCTION) // 2; goes_out, goes_in = end_tip(c, d, False, JUNCTION), end_tip(c, d, True, JUNCTION); return straight_section(goes_out, d, n) + straight_section(end_tip(c, d, True), o, n) + [rail_signal(goes_out, d, False), rail_signal(goes_in, o, True, True)]
def end_tip(c, d, arrives_at, m=MIDDLE):
    """Point on the right-hand track at the end of a branch, for a train entering or leaving the junction."""
    return _mas(c, rotate_entity(-2 if arrives_at else 2, -m, d))
def go_around(c, a, b):
    """Pole waypoints around a junction, from branch a to branch b. Tracks fill the interior."""
    L = 18; V = [(0, -L), (L, -L), (L, 0), (L, L), (0, L), (-L, L), (-L, 0), (-L, -L)]; i, j = a // 2, b // 2; n = (j - i) % 8; path_step, n = (1, n) if n <= 4 else (-1, 8 - n)
    return [_mas(c, V[(i + path_step * k) % 8]) for k in range(n + 1)]
def route_detour(x, y, s):
    """Transition from the single station track to double track, with signals. Returns (pieces, right-hand track exit point)."""
    p = (x, y); E = [{"name": "curved-rail-a", "x": a, "y": b, "dir": (k + s) % 16} for u, v, k in ((0, -2, 2), (2, -8, 10), (0, -2, 0), (-2, -8, 8)) for a, b in [_mas(p, rotate_entity(u, v, s))]]
    a, b = _mas(p, rotate_entity(2, -10, s)), _mas(p, rotate_entity(-2, -10, s)); fa, fb = _mas(a, PLAN_STEPS[s]), _mas(b, PLAN_STEPS[s])
    return E + straight_section(a, s) + straight_section(b, s) + [rail_signal(fa, s, True), rail_signal(fb, (s + 8) % 16, False)], fa
def platform_box(x, y, s): X, Y, w, h = station_box(x, y, s); return (X, Y, w + 11, h) if s == 4 else (X - 11, Y, w + 11, h)

class Networks:
    """The part of World that joins several train lines into a network."""
    def _network_crossings(self): return {n: f for n, f in self.F.items() if f["site_kind"] == "junction"}
    def _route(self, a, b):
        """Waypoints for routing poles between two branches (junction, direction) of the network."""
        R = self._network_crossings(); toward_point = lambda n, k: next(int(d) for d, v in R[n]["usa"].items() if v == k)
        def recipe_chain(n):
            L = [n]
            while R[L[-1]].get("parent_node"): L.append(R[L[-1]]["parent_node"])
            return L
        A, B = recipe_chain(a[0]), recipe_chain(b[0]); com = next(n for n in A if n in B); N = A[:A.index(com) + 1] + B[:B.index(com)][::-1]; Q, ent = [], a[1]
        for n, k in zip(N, N[1:] + [None]):
            sal = toward_point(n, k) if k else b[1]; Q += go_around(R[n]["center_point"], ent, sal)
            if k: ent = toward_point(k, n); Q += [tuple(p) for p in (R[k]["plan_steps"] if R[k].get("parent_node") == n else R[n]["plan_steps"][::-1])]
        return Q
    def _rails(self, area_box, wall_sections, reserve_stock):
        """Where a new double track can cross an existing network track in a straight line: ({tile: new track direction}, rail tiles, rail centers)."""
        d = self.J('''local A={{%d,%d},{%d,%d}} local o={r={},c={},s={}} for _,e in pairs(game.surfaces.nauvis.find_entities_filtered{type={"straight-rail","half-diagonal-rail","curved-rail-a","curved-rail-b","rail-signal","rail-chain-signal"},area=A}) do local k=e.type=="straight-rail" and o.r or e.type:find("signal") and o.s or o.c k[#k+1]={math.floor(e.position.x),math.floor(e.position.y),e.direction} end rcon.print(helpers.table_to_json(o))''' % tuple(area_box))
        P = {(q[1], q[2], q[3]) for n, f in self.F.items() if f.get("red") or f["site_kind"] == "junction" for q in f["components"] if q[0] == "straight-rail" and len(q) > 3}; T = {tuple(q) for q in d["r"] or []}; acceptable, wrong_ones, rail, cen = {}, set(reserve_stock), set(), set()
        nearby_location = lambda x, y, r: {(x + i, y + j) for i in range(-r, r) for j in range(-r, r)}
        for x, y, _ in d["c"] or []: wrong_ones |= nearby_location(x, y, 5)
        for x, y, _ in d["s"] or []: wrong_ones |= nearby_location(x, y, 5)
        for x, y, k in T:
            par = [(x + a, y + b, k) for a, b in (((4, 0), (-4, 0)) if k == 0 else ((0, 4), (0, -4)))]
            if (x, y, k) not in P or not any(q in T for q in par): wrong_ones |= nearby_location(x, y, 4); continue
            for u in range(-4, 4):
                for i in (-1, 0):
                    q = (x + u, y + i) if k == 0 else (x + i, y + u); n = 4 if k == 0 else 0
                    if acceptable.setdefault(q, n) != n or q in wall_sections: wrong_ones.add(q)
            rail |= nearby_location(x, y, 1); cen.add((x, y))
        acceptable = {q: v for q, v in acceptable.items() if q not in wrong_ones}; return acceptable, rail & set(acceptable), cen

    def network_line(self, des, total, item, o, m, L, B, layout_blueprint, nom, conveyor_belt, move_entity, fuel):
        """New line that uses the network, with any junctions it needs."""
        from .world import E, CannotDo
        fluid_type = conveyor_belt == "pipe"; train_wagon = "fluid-wagon" if fluid_type else "cargo-wagon"
        R = self._network_crossings(); H = {n: {"c": tuple(r["center_point"]), "unoccupied": [d for d in PLAN_STEPS if str(d) not in r["usa"]]} for n, r in R.items()}; spend = set()
        P = [c[:2] for c in L + B] + [h["c"] for h in H.values()]; x0, y0, x1, y1 = self._area_box(*P, m=120)
        if (V := [q[1:3] for g in self.F.values() if g.get("red") or g["site_kind"] == "junction" for q in g["components"] if q[0] == "straight-rail"]): u = self._area_box(*V, m=60); x0, y0, x1, y1 = min(x0, u[0]), min(y0, u[1]), max(x1, u[2]), max(y1, u[3])      # out to the ends of the existing tracks, where passage is possible
        M = self.map_layout((x0, y0, x1, y1)); is_inside = lambda p: x0 + 8 < p[0] < x1 - 8 and y0 + 8 < p[1] < y1 - 8; full_ones = set(M.occupied_tiles); wall_sections, lines_, underground_part = self._steps_for((x0, y0, x1, y1)); reserve_stock = set().union(*(crossing_gap(h["c"], h["unoccupied"]) for h in H.values()))      # reserve unused branches for future lines
        rail_segments, rail, centers = self._rails((x0, y0, x1, y1), wall_sections, reserve_stock); full_ones |= reserve_stock; crosses_track = {**dict.fromkeys(wall_sections), **lines_, **rail_segments}; bad_one = self._blocked_area((x0, y0, x1, y1), rail_segments)
        def collides(c):
            """Is anything blocking this tile? Crossable obstacles are allowed, and tracks in this plan keep their distance from each other."""
            return c in spend or c in full_ones and c not in (rail if c in rail_segments else crosses_track) or bad_one(c)
        fixed_items = frozenset(full_ones); areas, failures = [], []      # failures: (unreachable destination, all visited tiles)
        def target_area(p):
            """Which connected area of the map contains a track exit. Searching between disconnected areas is a waste of time."""
            q = _mas(p[:2], rotate_entity(0, -6, p[2])); q = (q[0] // 2 * 2, q[1] // 2 * 2)
            for i, z in enumerate(areas):
                if q in z: return i
            z, pending_queue = {q}, [q]
            while pending_queue:
                x, y = pending_queue.pop()
                for n in ((x + 2, y), (x - 2, y), (x, y + 2), (x, y - 2)):
                    if n not in z and is_inside(n) and not ((n in fixed_items and n not in crosses_track) or bad_one(n)): z.add(n); pending_queue.append(n)
            areas.append(z); return len(areas) - 1
        def une(ini, goal_points, extra=()):
            """Double track from a point to the best unused branch. {(junction, arm): center} holds the goals."""
            still_remaining = {(*end_tip(c, d, True), d): (n, d) for (n, d), c in goal_points.items()}; still_remaining = {k: v for k, v in still_remaining.items() if target_area(k) == target_area(ini)}
            goes_out = lambda p: trace_route(p, None, lambda c: collides(c) or c in extra, is_inside, crosses_track, 4000, DOUBLE_TRACKS)      # searching from the branch itself detects a blocked branch sooner than searching across the map
            still_remaining = {k: v for k, v in still_remaining.items() if goes_out((*end_tip(goal_points[v[0], v[1]], v[1], False), v[1]))} if still_remaining and goes_out(ini) else {}
            if not still_remaining: return None
            for _ in range(5):
                ahead = {(ini[0] + PLAN_STEPS[ini[2]][0] * i + a, ini[1] + PLAN_STEPS[ini[2]][1] * i + b) for i in range(5, 12) for a in range(-6, 7, 2) for b in range(-6, 7, 2)}; F_ = [v for k, v in failures if set(still_remaining) <= k]
                if len(F_) >= 4 or any(ahead & v for v in F_): return None      # the search from here would revisit an area already searched without success
                v = set(); r = trace_route(ini, {k: 0 for k in still_remaining}, lambda c: collides(c) or c in extra, is_inside, crosses_track, 200000, DOUBLE_TRACKS, v)
                if not r: failures.append((set(still_remaining), {q[:2] for q in v})); return None
                b, C = r; V, K, Q, S, n = components(C)
                if n >= SEGMENT + 8 and len(set(K)) == len(K): return still_remaining[b], V, K, Q, rail_signals(S, n, lambda s, K=set(K): (q := (math.floor(s["x"]), math.floor(s["y"]))) not in full_ones and q not in K and q not in rail_segments), n
                still_remaining.pop(b)
                if not still_remaining: return None
        def point_toward(K, S=()): spend.update((x + i, y + j) for x, y in K for i in range(-3, 4) for j in range(-3, 4)); full_ones.update(K); full_ones.update((math.floor(s["x"]), math.floor(s["y"])) for s in S)
        build_sites = []      # (type, pieces, track tiles)
        latest = "no free ground for a junction (36x36 tiles) between the two places"; hub = None
        def find_crossing():
            s = self._available_space(M)(full_ones); cx, cy = (L[0][0] + B[0][0]) / 2, (L[0][1] + B[0][1]) / 2; C = []
            for x in range(x0 + 40 | 1, x1 - 40, 6):
                for y in range(y0 + 40 | 1, y1 - 40, 6):
                    if s(x - 17, y - 17, 34, 34) or s(x - 8, y - MIDDLE, 16, 2 * MIDDLE) or s(x - MIDDLE, y - 8, 2 * MIDDLE, 16): continue
                    k = abs(x - L[0][0]) + abs(y - L[0][1]) + 1.2 * (abs(x - B[0][0]) + abs(y - B[0][1])) + (min(abs(x - h["c"][0]) + abs(y - h["c"][1]) for h in H.values()) if H else 0) + 2 * max(0, 90 - math.dist((x, y), B[0][:2])); C.append((k, x, y))      # keep clear of the unloading station, which will need space
            S = []
            for k, x, y in sorted(C):
                if any(bad_one(q) for q in ((x + i, y + j) for i in range(-17, 18, 4) for j in range(-17, 18, 4))): continue
                if all(abs(x - a) + abs(y - b) >= 30 for a, b in S): S.append((x, y))
                if len(S) == 4: break
            return S
        def try_route(c, comp=()):
            """The whole plan, with a new junction at c if c is set. comp: junctions in the network being joined."""
            nonlocal latest; full_ones0 = set(full_ones); spend.clear(); failures.clear(); T = {n: dict(H[n], unoccupied=list(H[n]["unoccupied"])) for n in comp}; O = []
            try:
                if c:
                    full_ones.update(crossing_gap(c)); nv = {"c": c, "unoccupied": list(PLAN_STEPS)}; network_link = None
                    if T:
                        for n, h in sorted(T.items(), key=lambda q: math.dist(q[1]["c"], c)):
                            for d in sorted(h["unoccupied"], key=lambda d: math.dist(end_tip(h["c"], d, False), c)):
                                r = une((*end_tip(h["c"], d, False), d), {("new_one", k): c for k in PLAN_STEPS})
                                if r: network_link = (n, d, r); break
                            if network_link: break
                        if not network_link: latest = "no free way for the double track between the junctions"; return None
                        n, d, r = network_link; T[n]["unoccupied"].remove(d); nv["unoccupied"].remove(r[0][1]); point_toward(r[2], r[4]); nv["network_link"] = network_link
                    T["new_one"] = nv; O.append(nv)
                K_ = lambda q: {(X + i, Y + j) for X, Y, w, h in [platform_box(*q)] for i in range(w) for j in range(h)}; chosen_options = []
                for item_list, load_amount in ((L, True), (B, False)):
                    for q in item_list:
                        k = K_(q)
                        if k & full_ones or any(bad_one(z) for z in k) or fluid_type and not fluid_wagon_site(M, *q): continue
                        dv, ini = route_detour(*q); r = une((*ini, q[2]), {(n, d): h["c"] for n, h in T.items() for d in h["unoccupied"]}, k)
                        if r: break
                    else: latest = "no free way for the double track to a junction: water, cliffs, buildings, nests or other tracks close it"; return None
                    T[r[0][0]]["unoccupied"].remove(r[0][1]); full_ones.update(k); point_toward(r[2], r[4]); chosen_options.append((q, dv, r))
                return O, chosen_options, set(full_ones)
            finally:
                full_ones.clear(); full_ones.update(full_ones0)
        # try a network with spare branches, then expand it, then use its last branches, then start a separate network if none are reachable
        rail_network = {}
        for n in R: rail_network.setdefault(self._root(n), []).append(n)
        rail_network = sorted(rail_network.values(), key=lambda q: min(math.dist(H[n]["c"], L[0][:2]) + math.dist(H[n]["c"], B[0][:2]) for n in q)); found_ones = lambda q: sum(len(H[n]["unoccupied"]) for n in q); plan = build_locations = None
        for run_mode in ("extra_items", "expand_area", "finish_up", "separate_area"):
            if run_mode in ("expand_area", "separate_area") and build_locations is None: build_locations = find_crossing()
            for c, q in {"extra_items": [(None, q) for q in rail_network if found_ones(q) >= 3], "expand_area": [(c, q) for q in rail_network if found_ones(q) for c in (build_locations or ())[:2]], "finish_up": [(None, q) for q in rail_network if found_ones(q) == 2], "separate_area": [(c, ()) for c in build_locations or ()]}[run_mode]:
                plan = try_route(c, q)
                if plan: hub = c; break
            if plan: break
        if not plan: raise CannotDo(latest)
        O, ((a, da, ra), (b, db, rb)), occupied_slot = plan; pa, pb = layout_blueprint(a, True), layout_blueprint(b, False); ents_r, railsK = [], []
        center_point = lambda n: hub if n == "new_one" else H[n]["c"]
        if hub:
            ents_r += rail_crossing(hub)
            if (en := O[0].get("network_link")): n0, d0, r0 = en; ents_r += inserter_arm(center_point(n0), d0) + inserter_arm(hub, r0[0][1]) + r0[1] + r0[4]; railsK += r0[2]
        ents_l = da + db + ra[1] + rb[1] + ra[4] + rb[4] + inserter_arm(center_point(ra[0][0]), ra[0][1]) + inserter_arm(center_point(rb[0][0]), rb[0][1]); railsK += ra[2] + rb[2]
        # poles: from one station to the other, around the junctions
        en = O[0].get("network_link") if hub else None
        if hub: self.F["_new_one"] = {"site_kind": "junction", "center_point": list(hub), "parent_node": en and en[0], "plan_steps": en[2][3] if en else [], "usa": {str(en[2][0][1]): en[0]} if en else {}}
        if en: self.F[en[0]]["usa"][str(en[1])] = "_new_one"
        try: nn = lambda q: ("_new_one" if q[0] == "new_one" else q[0], q[1]); train_route = ra[3] + self._route(nn(ra[0]), nn(rb[0])) + rb[3][::-1]
        finally:
            self.F.pop("_new_one", None)
            if en: self.F[en[0]]["usa"].pop(str(en[1]))
        # poles fit in space reserved for stations and junctions wherever there are no tracks or signals
        free_up = set()
        for q in (a, b): X, Y, w, h = platform_box(*q); free_up |= {(X + i, Y + j) for i in range(w) for j in range(h)}
        for q in (a, b): X, Y, w, h = station_box(*q); free_up -= {(X + i, Y + j) for i in range(w) for j in range(h)}
        for c in [h["c"] for h in H.values()] + ([hub] if hub else []): free_up |= crossing_gap(c)
        train_route = self._fill_in([a[:2], *train_route, b[:2]]); forbidden_tiles = (occupied_slot - free_up) | set(M.occupied_tiles) | set(railsK) | {(math.floor(e["x"]) + i, math.floor(e["y"]) + j) for e in ents_r + ents_l for i in (-2, -1, 0, 1) for j in (-2, -1, 0, 1)}
        power_poles, cable_wires = self._rail_poles(pa["power_pole"], pb["power_pole"], train_route, forbidden_tiles, nom)
        if power_poles is None: raise CannotDo("no room for the power poles along the track")
        V = [e for e in ents_r + ents_l if e["name"] in RAIL_TRACKS]; network_link = en[2][2] if en else []      # a crossing on the track between junctions belongs to the junction, so that track stays when the line is removed
        pr, rail_wall, tr = self._crossings(V, network_link, wall_sections, underground_part); gates_placed, wall_section, cap_ends = self._crossings(V, [k for k in railsK if k not in set(network_link)], wall_sections, underground_part); gates_placed = [e for e in gates_placed if e not in pr]; wall_section = [w for w in wall_section if w not in rail_wall]; cap_ends |= tr; ents_r += pr; ents = ents_r + ents_l + gates_placed + pa["ents"] + pb["ents"] + power_poles
        segment_length = round(sum(math.dist(p, q) for p, q in zip(train_route, train_route[1:]))); stock = WAGONS * (FLUID_WAGON if fluid_type else 40 * int(self.L(f'rcon.print(prototypes.item["{item}"].stack_size)'))); inserter_arms = move_entity; train_trip = 2 * (segment_length / 35 + 15) / 60
        upper_cap = min(CONVEYOR_BELTS.get(conveyor_belt, inserter_arms), inserter_arms); uno = stock / (train_trip + 2 * stock / max(1, inserter_arms)); nt = 1 if fluid_type or uno >= min(total, upper_cap) else 2; p = min(total, upper_cap, uno * nt)
        self.pay_cost(self._cost_to_build(ents) + Counter({"locomotive": 2 * nt, train_wagon: WAGONS * nt, fuel: 40, **({conveyor_belt: math.ceil(1.1 * (abs(o[0] - pa["wall_gate"][0]) + abs(o[1] - pa["wall_gate"][1])))} if not fluid_type else {})}))
        new_ones = {id(e) for e in gates_placed + pr}; r = self.mod("whole_layout_fits", ents=[e for e in ents if "signal" not in e["name"] and id(e) not in new_ones and not (e["name"] == "straight-rail" and {(e["x"] + i, e["y"] + j) for i in (-1, 0) for j in (-1, 0)} & cap_ends)])
        if r["wrong_ones"]: raise CannotDo("the game refuses some pieces of the track around " + ", ".join(f"({x:.0f},{y:.0f})" for x, y in r["wrong_ones"][:3]))
        return self._place_network(des, item, pa, pb, ents_r, ents_l + gates_placed + pa["ents"] + pb["ents"] + power_poles, cable_wires, wall_section, rail_wall, hub, O, ra, rb, nt, p, segment_length, conveyor_belt, fuel, railsK, [(e["x"], e["y"]) for e in V if e["name"] == "straight-rail" and (e["x"], e["y"]) in centers], E)
    def _chains(self, cutoffs, ents, add_piece=True):
        """Where two tracks cross, replace the signal before the crossing with a chain signal to keep trains from stopping on it. add_piece=False: undo the change."""
        if not cutoffs: return {}
        if add_piece:
            self._changed_entities = []; r = self.mod("previous_rail_signals", points=[list(c) for c in cutoffs]); S = list(r["s"] or [])
            if r["missing_items"]: from .world import CannotDo; raise CannotDo("a crossing would have no signal before it")
            if S and hasattr(self, "_pay"): g, prepare_game, charge_cost = self._pay({"rail-chain-signal": len(S)}); prepare_game()
            else: g, charge_cost = self.pay_cost({"rail-chain-signal": len(S)}) if S else ({}, None)
        else: S, g, charge_cost = self._changed_entities, {}, None
        if not S: return {}
        a, b = ("rail-signal", "rail-chain-signal") if add_piece else ("rail-chain-signal", "rail-signal"); H = list(self.mod("change_rail_signals", s=[list(q) for q in S], name_text=b, pay_cost=not add_piece)["completed_tasks"] or [])
        if add_piece and len(H) != len(S): g, charge_cost = self.pay_cost({"rail-chain-signal": len(H)}) if H else ({}, None)      # only charge for actual changes
        if charge_cost: charge_cost()
        self._changed_entities = H if add_piece else []; K = {tuple(q[:2]) for q in H}
        for e in ents:
            if e["name"] == a and (e["x"], e["y"]) in K: e["name"] = b
        for f in self.F.values():
            if f.get("red") or f["site_kind"] == "junction": f["components"] = [[b, *q[1:]] if q[0] == a and (q[1], q[2]) in K else q for q in f["components"]]
        if add_piece and len(H) != len(S): from .world import CannotDo; raise CannotDo("the game refused a chain signal before a crossing")
        return g
    _changed_entities = ()
    @staticmethod
    def _fill_in(Q):
        """Points every 2 tiles, including where the route skips tiles."""
        R = []
        for a, b in zip(Q, Q[1:]): n = max(1, round(math.dist(a, b) / 2)); R += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
        return R + [Q[-1]]
    def _root(self, n):
        """The first junction in the network a junction or line belongs to. Several disconnected networks may exist."""
        n = self.F[n]["inserter_arms"][0][0] if self.F[n].get("red") else n
        while self.F[n].get("parent_node"): n = self.F[n]["parent_node"]
        return n
    def _planned(self, root, *extra_ones):
        """Expected contents of the entire network: rails, signals, and trains."""
        N = [n for n, f in self.F.items() if (f["site_kind"] == "junction" or f.get("red")) and root and self._root(n) == root]; T = [self.F[n] for n in N] + list(extra_ones); tr = [n for n in N if self.F[n].get("red")]
        return {**{k: sum(f.get(k, 0) for f in T) for k in ("rail_tracks", "rail_signals", "trains")}, "rail_chains": [q[1:3] for f in T for q in f.get("components", ()) if q[0] == "rail-chain-signal"], "stopped_ones": [self.F[n]["train_stop"] for n in tr], "entity_names": tr, "cutoffs": [c for f in [*self.F.values(), *extra_ones] for c in f.get("cutoffs", ())]}

    def _place_network(self, des, item, pa, pb, ents_r, ents_l, cable_wires, wall_section, rail_wall, hub, O, ra, rb, nt, p, segment_length, conveyor_belt, fuel, railsK, cutoffs, E):
        from .world import CannotDo
        self._changed_entities = []      # leave changes from earlier builds in place
        fluid_type = conveyor_belt == "pipe"; train_wagon = "fluid-wagon" if fluid_type else "cargo-wagon"; run_all = ents_r + ents_l; count_items = lambda L: {"rail_tracks": sum(e["name"] in RAIL_TRACKS for e in L), "rail_signals": sum("signal" in e["name"] for e in L)}
        open_entry_now = wall_section + rail_wall; open_end = []
        try: items_consumed = Counter(self.build_entities(run_all, before_state=lambda: (self.mod("tear_down", components=[w[:3] for w in open_entry_now]), open_end.append(1))) if open_entry_now else self.build_entities(run_all))
        except CannotDo:
            if open_end: self._wall(open_entry_now)
            raise
        def remove_one(reason_why): self.mod("remove_train", train_stop=pa["train_stop"]); self._chains(cutoffs, run_all, False); self.mod("tear_down", components=self._item_list(run_all)); self._wall(open_entry_now); raise CannotDo(reason_why + ". Everything new was removed and is back in stock")
        try:
            self._wire(cable_wires)
            for l in self._mine_sites(des, item, pa): items_consumed.update(self.build_entities(l)); run_all = run_all + l; ents_l = ents_l + l
            items_consumed.update(self._chains(cutoffs, run_all)); g, charge_cost = self.pay_cost({"locomotive": 2 * nt, train_wagon: WAGONS * nt}, upper_cap=False); items_consumed.update(g); charge_cost()      # add the train last so earlier failures do not incur its cost
        except CannotDo as e: remove_one(str(e))
        base = max([int(k[1:]) for k in self.F] + [int(self.C.d.get("latest_one", 0))]) + 1; nh = f"F{base}" if hub else None; n = f"F{base + bool(hub)}"; rolling_stock = lambda q: [[train_wagon if 0 < i <= WAGONS else "locomotive", *t] for i, t in enumerate(q["train_service"])]
        une = ra[0][0] if not hub else O[0]["network_link"][0] if O[0].get("network_link") else None
        r = self.mod("train_service", red=self._planned(self._root(une) if une else None, {**count_items(run_all), "trains": 0, "components": self._item_list(run_all), "cutoffs": [list(c) for c in cutoffs]}), item=item, fluid_type=fluid_type, fuel=fuel, load_amount={"xy": pa["train_stop"], "name_text": f"{n} {item} load"}, unload_cargo={"xy": pb["train_stop"], "name_text": f"{n} {item} unload"}, rolling_stock=rolling_stock(pa), second_one=rolling_stock(pb) if nt > 1 else None, coal_item=pa["coal_item"], chest_entities=pa["chest_entities"] + pb["chest_entities"], clear_area=[list(k) for k in railsK] + [[math.floor(e["x"]) + i, math.floor(e["y"]) + j] for e in run_all if e["name"] in RAIL_TRACKS for i in (-1, 0) for j in (-1, 0)])
        if not r["ok"]:
            self.mod("remove_train", train_stop=pa["train_stop"]); remove_one(f"the safety check of the network failed: {r['wrong_ones']}")
        items_consumed[fuel] += r["fuel"]; its_own_items = {(e["x"], e["y"]) for e in ents_r if e["name"] == "straight-rail"}; nom = lambda q: nh if q == "new_one" else q; t = ""
        if hub:
            en = O[0].get("network_link"); usa = {str(en[2][0][1]): en[0]} if en else {}
            self.new_one(site_kind="junction", item="railway", center_point=list(hub), usa=usa, parent_node=en[0] if en else None, plan_steps=[list(q) for q in en[2][3]] if en else [], connected_items=["power"], area_box=[hub[0] - 17, hub[1] - 17, hub[0] + 17, hub[1] + 17], components=self._item_list(ents_r), wall_section=[list(w) for w in rail_wall], cutoffs=[list(c) for c in cutoffs if c in its_own_items], trains=0, **count_items(ents_r))
            if en: self.F[en[0]]["usa"][str(en[1])] = nh
            t = f"PLACED: {nh} is a railway junction with four arms {self.where_at(nh)}{', joined to ' + en[0] if en else ''}; the next lines will join it by themselves. "
        k = self.new_one(site_kind="train", red=True, item=item, per_minute=p if fluid_type else round(p), goes_out={"c": list(pb["wall_gate"]), "entity_kind": conveyor_belt}, area_box=self._area_box_for(pb["ents"]), components=self._item_list(ents_l), train_stop=pa["train_stop"], fuel=fuel, coal_item=pa["coal_item"], chest_entities=pb["chest_entities"], origin_point=" and ".join(des), wall_section=[list(w) for w in wall_section], cutoffs=[list(c) for c in cutoffs if c not in its_own_items], inserter_arms=[[nom(ra[0][0]), ra[0][1]], [nom(rb[0][0]), rb[0][1]]], trains=nt, **count_items(ents_l), **({"tanks_used": pb["tanks_used"]} if fluid_type else {}))
        for h, d in self.F[k]["inserter_arms"]: self.F[h]["usa"][str(d)] = k
        for d in des: self.F[d]["destination_site"] = k
        self.save_game()
        return (t + f"PLACED: {k} is a train line for {item} on the shared railway network: it loads the output of {self.F[k]['origin_point']}{" (a wagon for each)" if len(des) > 1 else ""} and unloads {self.where_at(k)}, about {segment_length} tiles away, with {nt} train{'s' if nt > 1 else ''}. It can carry about {p:.0f}/min. " + self._count_crossings(ents_l + ents_r) + (f"It crosses other tracks of the network at {len(cutoffs) // 4} places, on the level and with signals. " if cutoffs else "")
                + f"Trains of different lines share the tracks and cannot collide: one track for each direction, signals, and only one train at a time in a junction; the program checked the whole network in the game. {k} needs power for its {'pumps and fuel arms' if fluid_type else 'arms'} (its poles also reach the load station, so power {k} first and then {self.F[k]['origin_point']}). Then use connect to take {item} from {k}: its {'pipe' if fluid_type else 'belt'} ends at ({pb['wall_gate'][0]},{pb['wall_gate'][1]}). Its locomotives and the two chests that refill them hold {r['fuel']} {fuel}; the status warns when it runs low, and feed with \"to\":\"{k}\" fills the chests." + self._lane_notice), dict(items_consumed)
