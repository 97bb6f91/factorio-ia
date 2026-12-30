"""Train lines built from fixed blueprints. The rules prevent collisions between trains:
1. Each line has its own track and one train with a locomotive at each end. It shuttles back and forth without turning around.
2. The track never crosses or touches another track or itself. Leave clearance around existing tracks.
3. Only these blueprint pieces are used: straight track, 90-degree curve, and station.
4. Tracks cross walls only on straight sections. Replace every crossed wall segment with a gate so there are no gaps. Straight belts and pipes pass under the track.
5. Before starting the train, inspect the entire track in-game. If there is another train, another track, or an extra piece, remove the whole build."""
import heapq, math
from collections import Counter

# 90-degree turn heading north from (0,0): pieces (name, x, y, direction), tiles, and exit. 1: right; -1: left.
CURVE = {1: ((("curved-rail-a", 0, -2, 2), ("curved-rail-b", 2, -7, 2), ("curved-rail-b", 6, -11, 12), ("curved-rail-a", 11, -13, 12)), (13, -13)),
         -1: ((("curved-rail-a", 0, -2, 0), ("curved-rail-b", -2, -7, 0), ("curved-rail-b", -6, -11, 6), ("curved-rail-a", -11, -13, 6)), (-13, -13))}
_F = {-1: (-1, 0), -2: (-1, 0), -3: (-1, 0), -4: (-1, 1), -5: (0, 1), -6: (0, 2), -7: (1, 2), -8: (1, 3), -9: (2, 4), -10: (3, 5), -11: (4, 7), -12: (5, 9), -13: (7, 12), -14: (9, 12)}      # row: (first, last) tile of the right turn
TILES = {1: [(x, y) for y, (a, b) in _F.items() for x in range(a, b + 1)]}; TILES[-1] = [(-x - 1, y) for x, y in TILES[1]]
RAIL_TRACKS = {"straight-rail": 1, "curved-rail-a": 3, "curved-rail-b": 3}      # rails needed for each piece
WAGONS, LENGTH = 2, 15      # train wagons and straight track sections in a station
FLUID_WAGON, PUMPING = 50000, 50000 * 60 / 17      # capacity per wagon and flow per pump per minute
INSERTERS = 12      # how many load or unload a train at once
ITERATIONS = {"inserter": 51, "fast-inserter": 149, "bulk-inserter": 149}      # trips per minute per inserter, measured in-game with this blueprint; each trip moves as much as the researched bonus allows (regular inserters taking from a belt top out at 1575)
CONVEYOR_BELTS = {"transport-belt": 900, "fast-transport-belt": 1800, "express-transport-belt": 2700}
GATE = {0: 4, 4: 0}      # gate direction based on track direction
PLAN_STEPS = {0: (0, -2), 4: (2, 0), 8: (0, 2), 12: (-2, 0)}

def rotate_entity(x, y, d):
    """Point rotated from 'facing north' to direction d."""
    for _ in range(d // 4): x, y = -y, x
    return x, y
def map_tile(x, y, d): a, b = rotate_entity(x + .5, y + .5, d); return math.floor(a), math.floor(b)
TURNS = {(d, l): ([(n, *rotate_entity(x, y, d), (k + d) % 16) for n, x, y, k in CURVE[l][0]], [map_tile(x, y, d) for x, y in TILES[l]], rotate_entity(*CURVE[l][1], d), (d + 4 * l) % 16) for d in PLAN_STEPS for l in (1, -1)}

def fluid_wagon_opening(x, y, goes_out): return (x - 31, y + 3) if goes_out == 4 else (x + 30, y - 4)
def fluid_wagon_site(M, x, y, s):
    X, Y, w, h = station_box(x, y, s)
    return not any((i, j) in M.pipe_entities or (i, j) in M.port_numbers for i in range(X - 1, X + w + 1) for j in range(Y - 1, Y + h + 1))

def train_placements(px, py, far_side):
    s = 1 if far_side == 12 else -1; x, y = px + 29 * s, py + 2 * s
    return [(x + (-26 + 7 * k) * s, y, far_side) for k in range(WAGONS + 1)] + [(x - 5 * s, y, (far_side + 8) % 16)]

def train_station(x, y, goes_out, load_amount, conveyor_belt, inserter_arm, power_pole, target_area, storage_chest, dos="", belt_splitter=""):
    """Station blueprint. (x,y): where the track exits, east (4) or west (12). The belt always runs east. Returns pieces, chests, train positions, the belt gate, and the bounding box.
    dos: type of a second loading belt, so each belt fills one wagon. divisor: when unloading, mixes the two lanes so a wagon does not stay full if only one lane is used downstream."""
    g = (lambda a, b: (x + a, y + b)) if goes_out == 4 else (lambda a, b: (x - a, y - b)); far_side = (goes_out + 8) % 16
    P = [{"name": "straight-rail", "x": g(-1 - 2 * i, 0)[0], "y": y, "dir": 4} for i in range(LENGTH)]; px, py = g(-29, -2); P.append({"name": "train-stop", "x": px, "y": py, "dir": far_side})
    power_poles = [-22.5, -15.5, -8.5]; C = []; facing_side = 8 if (goes_out == 4) == load_amount else 0      # the inserter faces its pickup point: the belt when loading, the train when unloading
    for i in (*power_poles, -1.5): a, b = g(i, 2.5); P.append({"name": power_pole, "x": a, "y": b, "dir": 0})
    for i in [*range(-22, -16), *range(-15, -9)] if conveyor_belt != "pipe" else ():
        i += .5
        if min(abs(i - p) for p in power_poles) >= target_area + .5: continue
        for b in (1.5, 3.5): u, v = g(i, b); P.append({"name": inserter_arm, "x": u, "y": v, "dir": facing_side})
        u, v = g(i, 2.5); P.append({"name": storage_chest, "x": u, "y": v, "dir": 0}); C.append([u, v])
    F = []      # at the loading station, each locomotive gets a fuel chest: one stopped locomotive would hold up all the others
    for i in (-24.5, -6.5) if load_amount else ():
        a, b = g(i, 1.5); P.append({"name": inserter_arm, "x": a, "y": b, "dir": 8 if goes_out == 4 else 0}); u, v = g(i, 2.5); P.append({"name": storage_chest, "x": u, "y": v, "dir": 0}); F.append([u, v])
    t = train_placements(px, py, far_side)
    r = {"ents": P, "chest_entities": C, "coal_item": F, "train_service": t, "area_box": station_box(x, y, goes_out), "train_stop": [px, py], "power_pole": g(-1.5, 2.5), "goes_out": (x, y, goes_out)}
    if conveyor_belt == "pipe":
        # Each pump touches the north port of its tank. The pipe joins the east port of the first tank to the west port of the second.
        T = []; d = 0 if (goes_out == 4) == load_amount else 8
        for i in (-20.5, -13.5):
            a, b = g(i, 2); P.append({"name": "pump", "x": a, "y": b, "dir": d})
            a, b = g(i + 1, 4.5); P.append({"name": "storage-tank", "x": a, "y": b, "dir": 0}); T.append([a, b])
        for i, j in [(i + .5, 3.5) for i in range(-31, -21)] + [(i + .5, 5.5) for i in range(-18, -14)] + [(-14.5, 4.5), (-14.5, 3.5)]:
            a, b = g(i, j); P.append({"name": "pipe", "x": a, "y": b, "dir": 0})
        return {**r, "wall_gate": fluid_wagon_opening(x, y, goes_out), "wall_gate2": None, "tanks_used": T}
    B = sorted(g(i + .5, 4.5) for i in range(-26, -6)); wall_gate = (math.floor(B[0][0]), math.floor(B[0][1])) if load_amount else (math.floor(B[-1][0]), math.floor(B[-1][1]))
    v = 1 if goes_out == 4 else -1; layout_row = B[0][1]; wall_gate2 = None
    if load_amount and dos:      # the second runs along the outer row and enters between the wagons; the first ends just before it
        w = g(-15.5, 0)[0]; wall_gate2 = (wall_gate[0], math.floor(layout_row + v)); raise_value = 0 if v > 0 else 8
        Q = [(a, b, 4) for a, b in B[1:] if a < w - 1] + [(w - 1, layout_row, raise_value)]
        P += [{"name": dos, "x": a, "y": b, "dir": k} for a, b, k in [(a, b + v, 4) for a, b in B[1:] if a < w] + [(w, layout_row + v, raise_value)] + [(a, b, 4) for a, b in B if a >= w]]
    elif load_amount: Q = [(a, b, 4) for a, b in B[1:]]
    else:      # inserters only fill the far lane: the belt from the first wagon loops around and feeds the other lane
        w = min(math.floor(g(i, 0)[0]) for i in (-21.5, -9.5))
        Q = [(w + i + .5, layout_row, 12) for i in range(6)] + [(w - .5, layout_row, 8 if v > 0 else 0)] + [(w + i + .5, layout_row + v, 4) for i in range(-1, 6)] + [(w + 6.5, layout_row + v, 0 if v > 0 else 8)] + [(a, b, 4) for a, b in B if a > w + 6]
    if belt_splitter and not load_amount:      # a splitter with both branches side-loading onto the output, one per lane
        a, b = B[-1]; P.append({"name": belt_splitter, "x": a + 1, "y": b + v / 2, "dir": 4}); al, de_ = (0, 8) if v > 0 else (8, 0)
        Q += [(a + 2, b, al), (a + 2, b - v, 4), (a + 2, b + v, 4), (a + 3, b - v, de_), (a + 3, b + v, al), (a + 3, b, 4)]; wall_gate = (wall_gate[0] + 3, wall_gate[1])
    P += [{"name": conveyor_belt, "x": a, "y": b, "dir": k} for a, b, k in Q]
    return {**r, "wall_gate": wall_gate, "wall_gate2": wall_gate2}
def placed_objects(target_area):
    """How many station inserters are within range of its power poles."""
    return sum(min(abs(i + .5 - p) for p in (-22.5, -15.5, -8.5)) < target_area + .5 for i in [*range(-22, -16), *range(-15, -9)])
def station_box(x, y, goes_out): return (x - 31, y - 4, 32, 10) if goes_out == 4 else (x - 1, y - 6, 32, 10)

FIN = (-10 ** 9, 0, 0)
def trace_route(ini, goal_points, collides, is_inside, crosses_track={}, upper_cap=250000, double_track=None, seen_one=None):
    """With no targets, checks whether there is a way out from here: False for a dead end. Finds a rail route from a station exit to the best of several targets. Targets map (x, y, exit direction) to extra cost. Returns (target, sections): straights ('r', x, y, dir) and curves ('c', x, y, dir, side), or None."""
    x0, y0, d0 = ini; fin = {(x, y, (s + 8) % 16): ((x, y, s), k) for (x, y, s), k in (goal_points or {}).items()}; F = [(x, y, k) for (x, y, _), (_, k) in fin.items()]; h = (lambda x, y: 0) if not goal_points else lambda x, y: min(abs(x - a) + abs(y - b) + k for a, b, k in F)
    pending_queue, origin, g = [(h(x0, y0), 0, (x0, y0, d0))], {}, {(x0, y0, d0): 0}; completed_work = set()
    while pending_queue and upper_cap:
        f, c, s = heapq.heappop(pending_queue)
        if s == FIN: s = origin[FIN]; m = fin[s][0]; P = []; break
        if s in completed_work: continue
        completed_work.add(s); upper_cap -= 1
        if s in fin and c + fin[s][1] < g.get(FIN, 1e9): g[FIN] = c + fin[s][1]; origin[FIN] = s; heapq.heappush(pending_queue, (g[FIN], c, FIN))
        x, y, d = s; dx, dy = PLAN_STEPS[d]; a, b = x + dx // 2, y + dy // 2; K = ((a - 1, b - 1), (a, b - 1), (a - 1, b), (a, b))
        if double_track: u, v = rotate_entity(-4, 0, d); K += tuple((p + u, q + v) for p, q in K)
        T = [((x + dx, y + dy, d), 2, ("r", x, y, d), K)]
        for l in (1, -1): _, K, (fx, fy), nd = (double_track or TURNS)[d, l]; T.append(((x + fx, y + fy, nd), 60 if double_track else 34, ("c", x, y, d, l), [(x + i, y + j) for i, j in K]))      # costs more than its length to favor fewer curves
        for n, k, t, K in T:
            if crosses_track and (z := [crosses_track[q] for q in K if q in crosses_track]):
                if t[0] == "c" or any(e not in (None, d % 8) for e in z): continue
                k += 4
            if n in completed_work or not is_inside(n[:2]) or c + k >= g.get(n, 1e9) or any(map(collides, K)): continue
            g[n] = c + k; origin[n] = (s, t); heapq.heappush(pending_queue, (c + k + h(*n[:2]), c + k, n))
    else:
        if seen_one is not None: seen_one |= completed_work
        return None if goal_points else not upper_cap
    while s in origin: s, t = origin[s]; P.append(t)
    return m, P[::-1]
def components(travel_path):
    """(pieces, tiles, waypoints) for a route."""
    P, K, Q = [], [], []
    for t in travel_path:
        x, y, d = t[1:4]; Q.append((x, y))
        if t[0] == "r": a, b = x + PLAN_STEPS[d][0] // 2, y + PLAN_STEPS[d][1] // 2; P.append({"name": "straight-rail", "x": a, "y": b, "dir": d % 8}); K += [(a - 1, b - 1), (a, b - 1), (a - 1, b), (a, b)]
        else: G = TURNS[d, t[4]]; P += [{"name": n, "x": x + i, "y": y + j, "dir": k} for n, i, j, k in G[0]]; K += [(x + i, y + j) for i, j in G[1]]; Q += [(x + i, y + j) for _, i, j, _ in G[0]]
    return P, K, Q
