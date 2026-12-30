"""The AI decides WHAT to make and which machines and how many to use. The code sets the order and places belts, lanes, and inserters.
Plan: {"steps":[{"make":"copper-cable","machine":"assembling-machine-1","count":2,"inputs":["copper-plate"]}, ...]}"""
import itertools, json, math, time
from .sandbox import CONVEYOR_BELTS, MACHINES, MATERIALS, test_run, game_window
from .design_review import entity_connections, craft_recipe, review_plan, VEL

MAX = 48            # machines per row
FULL_LIMIT = .97         # share of a lane considered usable

class InvalidPlan(Exception): pass

def _inserter_arms(q, far_side, placement_settings=()):
    """Minimum inserters to move q items/min, or None if they do not fit."""
    if far_side and "inserter_reach" not in placement_settings and "no_long_reach" in placement_settings: return None
    if far_side and "inserter_reach" not in placement_settings: return ["long-handed-inserter"] * math.ceil(q / 66) if q <= 132 else None
    if q <= 47: return ["inserter"]
    if "no_fast_inserter" in placement_settings: return ["inserter"] * 2 if q <= 94 else None
    if q <= 132: return ["fast-inserter"]
    return ["fast-inserter"] * 2 if q <= 264 else None

low_amount = lambda x: f"{math.floor(x * 100) / 100:g}" if x < 10 else f"{math.floor(x)}"      # always round down so the recommendation fits

def _steps(plan):
    """The plan steps with their types fixed ("2" -> 2, "iron-plate" -> ["iron-plate"])."""
    P = plan.get("steps") if isinstance(plan, dict) else plan
    if isinstance(P, dict): P = [P]
    if not isinstance(P, list) or not P: raise InvalidPlan("'steps' is missing or empty")
    sal = []
    for i, p in enumerate(P, 1):
        if not isinstance(p, dict) or not isinstance(p.get("make"), str): raise InvalidPlan(f"step {i}: it needs \"make\": the item to produce")
        try: k = int(float(p.get("count", 1)))
        except (TypeError, ValueError, OverflowError): raise InvalidPlan(f"step {i}: \"count\" must be a whole number")
        if k < 1: raise InvalidPlan(f"step {i}: \"count\" must be 1 or more")
        ent = p.get("inputs"); ent = [ent] if isinstance(ent, str) else ent
        if ent is not None and not (isinstance(ent, list) and all(isinstance(x, str) for x in ent)): raise InvalidPlan(f"step {i}: \"inputs\" must be a list of items")
        sal.append((i, p["make"], p.get("machine"), k, ent))
    return sal

def analyze(plan, target_goal, per_minute, recipe_materials):
    """Checks the plan against game recipes. Returns (rows in order, external materials per minute, notices)."""
    if not per_minute > 0: raise InvalidPlan("the rate per minute must be above 0")
    failures, completed_items, show_notices, P = [], {}, [], _steps(plan)
    # A step that does not feed the final product is dropped, even if it is invalid.
    makes_items, useful, pending_queue = {p[1] for p in P}, set(), [target_goal]
    while pending_queue:
        x = pending_queue.pop()
        if x in useful or x not in makes_items: continue
        useful.add(x); r = craft_recipe(x) or {"in": {}, "fin": {}}; pending_queue += [g for g in {**r["in"], **r["fin"]} if g not in recipe_materials]
    for i, n, m, k, given in P:
        if useful and n not in useful and n not in recipe_materials: show_notices.append(f"nothing uses {n}, so its step was skipped"); continue
        r = craft_recipe(n)
        if n in recipe_materials and n != target_goal: show_notices.append(f"{n} is already available, so its step was skipped"); continue
        if not r: failures.append(f"step {i}: there is no recipe for {n!r}; it can only come from outside"); continue
        if n in r["fout"] and n != target_goal: failures.append(f"step {i}: {n} is a fluid, and each fluid is made in its own factory. Take this step out: here {n} comes from outside through a pipe"); continue
        if n not in r["out"] and n not in r["fout"]: failures.append(f"step {i}: {n!r} is a recipe, not an item; use one of {sorted(r['out'])}"); continue
        if len(r["out"]) + bool(r["fout"]) > 1: failures.append(f"step {i}: {n} comes out mixed with {', '.join(sorted({*r['out'], *r['fout']} - {n}))} and the placer cannot separate them; {n} must come from outside"); continue
        can_do = [x for x in r["machine_box"] if x in MACHINES]
        if not can_do: failures.append(f"step {i}: {n} is made in {' or '.join(r['machine_box']) or 'no machine'}, which the placer cannot use yet; {n} must come from outside"); continue
        if m not in can_do: failures.append(f"step {i}: {n} is made in {' or '.join(can_do)}, not in {m!r}"); continue
        if len(r["in"]) > 6: failures.append(f"step {i}: {n} takes {len(r['in'])} different ingredients and at most 6 fit around a machine; it must be made by hand or come from outside"); continue
        if n in completed_items and completed_items[n]["m"] == m: completed_items[n]["k"] += k; show_notices.append(f"{n} was in two steps, so they were joined"); continue
        if n in completed_items: failures.append(f"{n} is made in two steps with different machines; use one step"); continue
        fuel_burn = m in ("stone-furnace", "steel-furnace"); cycles = 60 / r["s"] * VEL[m]
        ent = {**r["in"], **({"coal": 90000 * 60 / 4e6 / cycles} if fuel_burn else {})}
        if given is not None and set(given) | {"coal"} != {*ent, *r["fin"], "coal"}: show_notices.append(f"{n} is made from {' + '.join(sorted({*ent, *r['fin']}))}, not from {' + '.join(sorted(given)) or 'nothing'}; the real recipe was used")
        completed_items[n] = {"m": m, "k": k, "in": ent, "fin": r["fin"], "fout": r["fout"], "r": r["r"], "out": (goes_out := {**r["out"], **r["fout"]}[n]), "max": cycles * goes_out}
    if target_goal not in completed_items and not failures: raise InvalidPlan(f"no step makes {target_goal}, which is what was ordered")
    # Tree rooted at the final product. Anything feeding two steps is made in two rows, one next to each step.
    request_action, copy_count, missing_now, root = {}, {}, {}, None
    def graph_node(n, q, pile):
        if n in pile: raise InvalidPlan(f"{n} needs itself")
        h = completed_items[n]; c = copy_count.setdefault(n, []); s = {"id": n if not c else f"{n}#{len(c) + 1}", "n": n, "m": h["m"], "in": {}, "out": h["out"], "max": h["max"], "request_action": q, "child_nodes": [], "fin": h["fin"], "fout": h["fout"], "r": h["r"]}
        c.append(s)
        for g, k in h["in"].items():
            x = q * k / h["out"]
            if g in completed_items and g != "coal": child_node = graph_node(g, x, pile + (n,)); s["child_nodes"].append(child_node); s["in"][child_node["id"]] = k
            else:
                s["in"][g] = k; request_action[g] = request_action.get(g, 0) + x
                if g not in recipe_materials: missing_now[g] = n
        missing_now.update({g: n for g in h["fin"] if g not in recipe_materials})
        return s
    if target_goal in completed_items: root = graph_node(target_goal, per_minute, ())
    if missing_now:
        t = f"{', '.join(sorted(missing_now))} {'is' if len(missing_now) == 1 else 'are'} needed (for {', '.join(sorted(set(missing_now.values())))}), but no step makes {'it' if len(missing_now) == 1 else 'them'}. Only these come from outside: {', '.join(sorted(recipe_materials))}"
        failures.append(t + "".join(f". Note: {a}" for a in show_notices if "real recipe" in a) + (". An electric-furnace needs no coal" if set(missing_now) == {"coal"} else ""))
    for n, c in copy_count.items():
        for s in c: s["min"] = math.ceil(s["request_action"] / s["max"] - 1e-6)
        k, exact_position, workload_split = completed_items[n]["k"], math.ceil(sum(s["request_action"] for s in c) / completed_items[n]["max"] - 1e-6), sum(s["min"] for s in c)
        if k < exact_position: failures.append(f"{n}: {k} machines are not enough, {exact_position} needed for {sum(s['request_action'] for s in c):.0f}/min"); continue
        if max(s["min"] for s in c) > MAX: failures.append(f"{n}: it needs {exact_position} machines and one block holds {MAX}; build several smaller factories of at most {low_amount(per_minute * MAX / exact_position)}/min of {target_goal}"); continue
        for s in c: s["k"] = min(MAX, max(s["min"], k * s["min"] // workload_split))
        if len(c) > 1: show_notices.append(f"{n} feeds {len(c)} steps, so it is made in {len(c)} rows ({' + '.join(str(s['k']) for s in c)} machines)")
    if failures: raise InvalidPlan("; ".join(dict.fromkeys(failures)))
    show_notices += [f"nothing uses {n}, so its step was skipped" for n in completed_items if n not in copy_count]
    # Each row touches only its two neighbors, so the tree must flatten into a line.
    for c in copy_count.values():
        for s in c:
            if len(s["child_nodes"]) > (2 if s is root else 1):
                raise InvalidPlan(f"{s['n']} takes {' + '.join(h['n'] for h in s['child_nodes'])} from other steps, and here it can only touch {'two' if s is root else 'one'} of them. Build one of them as a separate factory first, then it comes from outside")
    def graph_branch(s): return [s] + (graph_branch(s["child_nodes"][0]) if s["child_nodes"] else [])
    h = root["child_nodes"]; route_line = (graph_branch(h[0])[::-1] if h else []) + [root] + (graph_branch(h[1]) if len(h) > 1 else [])
    # Pipes enter from the edge of the factory, so they can only reach the first and last rows.
    if root["fout"] and len(route_line) > 1: raise InvalidPlan(f"{target_goal} is a fluid, so its factory can only have that step. Make {' and '.join(x['n'] for x in h)} in a separate factory first, then it comes from outside")
    for s in route_line[1:-1]:
        if s["fin"]: raise InvalidPlan(f"{s['n']} uses fluids and its pipes only fit in the first or the last row, but it is between other steps. Make one of its neighbours in a separate factory first: {' or '.join(x['n'] for x in route_line if x in s['child_nodes'] or s in x['child_nodes'])}")
    return route_line, request_action, show_notices

def _pipes(s, facing_side=None):
    """(machine rotation, pipes per machine), all on facing_side if requested. None if impossible."""
    if not s["fin"] and not s["fout"]: return 0, []
    for turn_piece in (0, 8):
        T = []
        for f in entity_connections(s["m"], s["r"]).get(str(turn_piece)) or []:
            ops = [x for x in f["build_locations"] if facing_side in (None, x["facing_side"]) and (x["facing_side"], x["x"]) not in {(t["facing_side"], t["x"]) for t in T}]
            if ops: T.append({**ops[0], "fluid_type": f["fluid_type"], "material_flow": "output" if f["fluid_type"] in s["fout"] and f["fluid_type"] not in s["fin"] else "input"})
        if {t["fluid_type"] for t in T} == {*s["fin"], *s["fout"]}: return turn_piece, T
    return None

def _gaps(s, T):
    """Inserters that fit north and south of a machine. One slot is reserved for a pole, and each pipe takes another."""
    return {l: MACHINES[s["m"]] - 1 - sum(t["facing_side"] == l for t in T) for l in ("north_side", "south_side")}

def _that_fit(s, placement_settings):
    """Is there room around the machine for all its inserters? Each side has a near and a far belt, and each belt carries up to two items."""
    req, child_nodes = s["request_action"] / s["out"] / s["k"], {h["id"] for h in s["child_nodes"]}
    t = _pipes(s, "north_side") or _pipes(s)
    if not t: return False
    ta, tb = _gaps(s, t[1]).values()
    assorted_items = sorted(((q * req, x in child_nodes) for x, q in s["in"].items()), reverse=True)
    def cost_amount(q, far_side): return len(_inserter_arms(q, far_side, placement_settings) or [0] * 99)
    def add_piece(i, conveyor_belts):          # conveyor_belts: 4 slots [north near, north far, south near, south far]: (throughput, item types, carries something made here)
        if sum(cost_amount(c[0], False) for c in conveyor_belts[:2] if c) > ta or sum(cost_amount(c[0], False) for c in conveyor_belts[2:] if c) > tb: return False
        if i == len(assorted_items):
            return all(sum(cost_amount(c[0], j == 1) for j, c in enumerate(l) if c) <= upper_cap for l, upper_cap in ((conveyor_belts[:2], ta), (conveyor_belts[2:], tb)))
        q, completed_work = assorted_items[i]
        for j, c in enumerate(conveyor_belts):
            if c is None: n = (q, 1, completed_work)
            elif c[1] == 1 and not (c[2] and completed_work): n = (c[0] + q, 2, c[2] or completed_work)
            else: continue
            if add_piece(i + 1, conveyor_belts[:j] + [n] + conveyor_belts[j + 1:]): return True
        return False
    goes_out = (req * s["out"], 9, False)
    if s["fout"]: return add_piece(0, [None] * 4)
    return any(add_piece(0, [goes_out if j == h else None for j in range(4)]) for h in range(4))

def _variants(l, placement_settings):
    """Ways to place the same inserters using diagonal positions and the near lane (bobinserters mod)."""
    ops = []
    for b in l:
        o = [b]
        if ("diagonal" if b.get("inserter_reach", 1) == 1 and "long" not in b["entity_kind"] else "diagonal2") in placement_settings: o += [{**b, "inserter_reach": 2 if "long" in b["entity_kind"] else b.get("inserter_reach", 1), "route_detour": x} for x in (1, -1)]
        if "nearby_location" in placement_settings and b["travel_direction"] == "goes_out": o += [{**x, "belt_lane": "nearby_location"} for x in o]
        ops.append(o)
    return [list(x) for x in itertools.product(*ops)]

def candidate_options(S, request_action, target_goal, placement_settings=(), fine_grained=False, conveyor_belt="transport-belt", fin=float("inf")):
    """Generates layouts from fewest to most belts until the deadline. Works gap by gap: each row depends only on the belts above and below it."""
    upper_cap, n = CONVEYOR_BELTS[conveyor_belt] * FULL_LIMIT, len(S); fluid_type = any(target_goal in s["fout"] for s in S)
    pipe_entities = [_pipes(s, None if n == 1 else "north_side" if i == 0 else "south_side") for i, s in enumerate(S)]
    if None in pipe_entities: return
    fits_here = [_gaps(s, t[1]) for s, t in zip(S, pipe_entities)]
    completed_items = {s["id"] for s in S}; raw_materials = sorted({g for s in S for g in s["in"]} - completed_items)
    def assorted_items(p): return {target_goal} if p[0] == "out" else {x for x in p[1:] if x}
    # Possible belts in each gap: only those a neighboring row uses or fills.
    open_gaps = []
    for i in range(n + 1):
        vec = S[max(0, i - 1):i + 1]; use_items = sorted({x for s in vec for x in s["in"]} & set(raw_materials)); do_work = {s["id"] for s in vec}
        midpoint = [s["id"] for s in vec if any(s["id"] in o["in"] for o in vec)]      # what one neighboring row passes to the other
        cin = [("raw", a, None) for a in use_items] + [("raw", a, a) for a in use_items if request_action[a] > upper_cap] + [("raw", *p) for p in itertools.combinations(use_items, 2)]     # inserters work with either lane
        cin += [("mid", m, *l) for m in midpoint for l in [(None, None)] + [x for a in use_items for x in ((a, None), (None, a))]] + ([("out",)] if target_goal in do_work and not fluid_type else [])
        ops = [c for k in ((1, 2) if 0 < i < n else (0, 1, 2)) for c in itertools.product(cin, repeat=k)
               if sum(p[0] == "mid" for p in c) == len(midpoint) and sum(p[0] == "out" for p in c) <= 1]
        # A belt that duplicates what the other belt in the gap carries is useful only if one is insufficient.
        ops = [c for c in ops if len(c) < 2 or all(request_action[x] > upper_cap for x in set(c[0][1:]) & set(c[1][1:]) if x in request_action)]
        # Leave a lane free only when there is nothing useful to put on it. Remove any excess at the end.
        ops = [c for c in ops if set(use_items) <= {x for p in c for x in p[1:]} or not any(p[0] == "raw" and p[2] is None for p in c)]
        open_gaps.append([(c, frozenset().union(*map(assorted_items, c)), any(p[0] == "out" for p in c)) for c in ops])
    request_layout_row = [frozenset(s["in"]) | ({s["id"]} if not fluid_type else set()) for s in S]
    completed_work = {}
    def summarize(p, s):
        """The belt as seen by a row, with irrelevant items omitted. This makes many combinations equivalent."""
        if p[0] == "out": return p if s["id"] == target_goal else ("nothing_found",)
        useful = sorted(x for x in p[1:] if x and x in s["in"] and (p[0] == "raw" or x != p[1]))
        return (p[0], *([p[1]] if p[0] == "mid" else []), *useful)
    def layout_row(i, arr, aba):
        """Inserter placements for row i with those belts to the north and south: [(inserters, what they consume from each belt)]."""
        arr, aba = tuple(summarize(p, S[i]) for p in arr), tuple(summarize(p, S[i]) for p in aba)
        if (i, arr, aba) in completed_work: return completed_work[i, arr, aba]
        s, nearby_location = S[i], arr[::-1]                                    # the first is the closest
        build_locations = [("north_side", j, p) for j, p in enumerate(nearby_location)] + [("south_side", j, p) for j, p in enumerate(aba)]
        which_one = lambda l, j: (i, len(arr) - 1 - j) if l == "north_side" else (i + 1, j)     # belt index, counted from the north
        req = s["request_action"] / s["out"] / s["k"]
        nec = [("goes_in", x, req * q) for x, q in s["in"].items()] + ([("goes_out", s["id"], req * s["out"])] if not fluid_type else [])
        where_at = [[(l, j) for l, j, p in build_locations if x in assorted_items(p) and (f == "goes_in" or p[0] == "out" and x == target_goal or p[0] == "mid" and p[1] == x)] for f, x, _ in nec]
        ops = []
        for e in itertools.product(*where_at):
            gr, load_amount = {}, {}
            for (l, j), (f, x, q) in zip(e, nec):
                gr[(l, j, f)] = gr.get((l, j, f), 0) + q
                if f == "goes_in" and x in request_action: load_amount[(which_one(l, j), x)] = q * s["k"]
            if any(q > upper_cap * (arr if h == i else aba)[j][1:].count(x) for ((h, j), x), q in load_amount.items()): continue      # it does not fit on its lane
            sides, ok = {"north_side": [], "south_side": []}, True
            for (l, j, f), q in gr.items():
                b = _inserter_arms(q, j == 1, placement_settings)
                if not b: ok = False; break
                sides[l] += [{"facing_side": l, "travel_direction": f, "entity_kind": t, **({"inserter_reach": 2} if j == 1 and "long" not in t else {})} for t in b]
            if ok and all(len(v) <= fits_here[i][l] for l, v in sides.items()):
                for a in sorted({json.dumps(x) for x in itertools.permutations(sides["north_side"])}):
                    for b in sorted({json.dumps(x) for x in itertools.permutations(sides["south_side"])}):
                        j2 = json.loads(a) + json.loads(b)
                        for v in (_variants(j2, placement_settings) if fine_grained else [j2]):
                            # Inserters cannot drop more than a lane can carry.
                            out = [x for x in v if x["travel_direction"] == "goes_out"]; sur = sum((x["facing_side"] == "south_side") != (x.get("belt_lane") == "nearby_location") for x in out)
                            if not out or max(sur, len(out) - sur) / len(out) * s["request_action"] <= upper_cap: ops.append((v, load_amount))
        completed_work[i, arr, aba] = sorted(ops, key=lambda o: (len(o[0]), json.dumps(o[0])))
        return completed_work[i, arr, aba]
    dead = set()
    def lower_value(i, placed_entities, goes_out, still_remaining, bring_items=frozenset()):
        """Fills gap i. still_remaining is the number of belts left to use."""
        if i > n:
            if goes_out and not still_remaining: yield placed_entities
            return
        key_name = (i, placed_entities[-1] if placed_entities else None, goes_out, still_remaining)
        if key_name in dead or time.time() > fin: return
        any_one, min_value = False, max(0, n - 1 - i)                      # every remaining inner gap needs at least one belt
        for c, has_item, o in open_gaps[i]:
            if len(c) > still_remaining - min_value or o and goes_out or i and not (request_layout_row[i - 1] <= bring_items | has_item and layout_row(i - 1, placed_entities[-1], c)): continue
            if time.time() > fin: return
            for x in lower_value(i + 1, placed_entities + (c,), goes_out or o, still_remaining - len(c), has_item): any_one = True; yield x
        if not any_one and time.time() <= fin: dead.add(key_name)
    span_width = [MACHINES[s["m"]] * s["k"] for s in S]; segment_length = max(span_width)
    # Belts run east: a consumer must line up with its producer or sit farther east.
    cascade, parent_node = [0] * n, {h["id"]: s["id"] for s in S for h in s["child_nodes"]}
    def run_for(i):
        h = [j for j in range(n) if parent_node.get(S[j]["id"]) == S[i]["id"]]
        cascade[i] = max((run_for(j) + span_width[j] - 1 for j in h), default=0); return cascade[i]
    run_for(next(i for i in range(n) if S[i]["id"] == target_goal))
    grouped_together = [sorted({0, segment_length - a, segment_length - a + 1}) for a in span_width]
    if n <= 3: candidate_locations = list(itertools.product(*grouped_together)) + [tuple(cascade)]
    else: candidate_locations = list(dict.fromkeys([(0,) * n, tuple(segment_length - a for a in span_width), tuple(cascade)]))
    for total in range(0 if fluid_type else 1, 2 * (n + 1) + 1):
        for B in lower_value(0, (), fluid_type, total):
            per_row = [layout_row(i, B[i], B[i + 1]) for i in range(n)]
            if n > 3: per_row = [list({(json.dumps(sorted(map(json.dumps, o[0]))), str(o[1])): o for o in reversed(f)}.values())[:4] for f in per_row]   # with many rows, sorting the inserters is not worth it
            for comb in itertools.product(*per_row):
                if time.time() > fin: return
                carries_item = {}
                for _, load_amount in comb:
                    for k, q in load_amount.items(): carries_item[k] = carries_item.get(k, 0) + q
                if any(q > upper_cap * B[h][j][1:].count(x) for ((h, j), x), q in carries_item.items()): continue
                usa = lambda h, j, x: x if ((h, j), x) in carries_item else None        # unused lanes are left empty
                if any(p[0] == "raw" and not any(usa(h, j, x) for x in p[1:]) for h, b in enumerate(B) for j, p in enumerate(b)): continue
                for off in candidate_locations:
                    C = []
                    for i in range(n + 1):
                        for j, p in enumerate(B[i]):
                            l = [usa(i, j, x) for x in ((None, None) if p[0] == "out" else p[2:] if p[0] == "mid" else p[1:])]
                            C.append({"entity_kind": "conveyor_belt", "north_belt_lane": l[0], "south_belt_lane": l[1], "output_port": p[0] == "out", **({"conveyor_belt": conveyor_belt} if conveyor_belt != "transport-belt" else {})})
                        if i < n:
                            s = S[i]; C.append({"entity_kind": "machine_entities", "crafting_machine": s["m"], "craft_recipe": None if "furnace" in s["m"] else s["r"], **({"pipe_entities": pipe_entities[i][1], "dir": pipe_entities[i][0]} if pipe_entities[i][1] else {}), "output_product": s["n"], "amount_needed": s["k"], "column_index": off[i], "inserter_entities": comb[i][0]})
                    yield {"layer_count": C}

def place_entity(plan, target_goal, per_minute, recipe_materials, limit_value=20, placement_settings=(), conveyor_belts=("transport-belt",), inspect_now=False):
    """Returns (result, info). Tests up to 4 layouts in Factorio that pass review. limit_value: search time in seconds, excluding tests.
    inspect_now: only checks whether it fits, without building."""
    MATERIALS[target_goal] = tuple(recipe_materials); t0 = time.time(); info = {"inspected": 0, "simulated": 0, "total": 0}
    no = lambda t: ({"ok": False, "obtained": 0, "report_text": t, "show_notices": []}, info)
    try: S, request_action, show_notices = analyze(plan, target_goal, per_minute, recipe_materials)
    except InvalidPlan as e: return no(f"PLAN REJECTED: {e}")
    double_track = 2 if "nearby_location" in placement_settings else 1          # the near lane lets us fill both sides of the belt
    valid_options = [c for c in sorted(conveyor_belts, key=CONVEYOR_BELTS.get) if all(s["fout"] or s["request_action"] <= CONVEYOR_BELTS[c] * FULL_LIMIT * double_track for s in S)]
    if not valid_options:
        s = max(S, key=lambda s: s["request_action"]); m = CONVEYOR_BELTS[max(conveyor_belts, key=CONVEYOR_BELTS.get)] * FULL_LIMIT * double_track
        return no(f"PLAN REJECTED: {s['request_action']:.0f}/min of {s['n']} does not fit on one belt (at most {m:.0f}/min). Build several smaller factories of at most {low_amount(per_minute * m / s['request_action'])}/min of {target_goal}")
    # A machine may meet the rate but lack room for the inserters. In that case, spread them across more machines.
    before_state = {s["id"]: s["k"] for s in S}
    for s in S:
        while not _that_fit(s, placement_settings) and s["k"] < MAX: s["k"] += 1
        if not _that_fit(s, placement_settings): return no(f"NO ROOM: the arms cannot feed {s['n']} at this rate even with {MAX} machines. Build smaller factories: try {low_amount(per_minute / 2)}/min of {target_goal}" + ("; faster arms (fast-inserter) are not researched yet" if "no_fast_inserter" in placement_settings else ""))
    best_option = {"ok": False, "obtained": 0, "report_text": ""}; clock = {"fin": t0 + limit_value}
    def combat_rounds():
        for iteration in range(5):
            for c in valid_options:
                for fine_grained in ((False, True) if set(placement_settings) - {"inserter_reach", "no_fast_inserter", "no_long_reach"} else (False,)):   # try diagonal positions and the near lane before spending on more machines
                    for o in ([S, S[::-1]] if len(S) > 1 else [S]):
                        # Each attempt gets part of the time budget so a large one cannot use it all.
                        yield from candidate_options(o, request_action, target_goal, placement_settings, fine_grained, c, min(clock["fin"], time.time() + limit_value / 4))
                    if info["simulated"]: return
            for s in S: s["k"] = min(MAX, s["k"] + max(1, s["k"] // 2))
    for d in combat_rounds():
        if time.time() > clock["fin"]: break
        info["inspected"] += 1
        t, severe = review_plan(d, target_goal, per_minute)
        if severe or "none found" not in t: continue
        info.setdefault("search_for", round(time.time() - t0, 2)); t1 = time.time()
        if inspect_now: return {"ok": True, "obtained": 0, "report_text": "", "show_notices": []}, info
        r = test_run(d, target_goal, per_minute)
        if not r["ok"] and r["obtained"] >= .8 * per_minute:      # it came close: if capacity is tight, it takes time to fill up. Give it longer
            c, m = game_window(d, target_goal, per_minute); r = test_run(d, target_goal, per_minute, 5 * c, 2 * m)
        info["simulated"] += 1; clock["fin"] += time.time() - t1
        if r["obtained"] > best_option["obtained"] or r["ok"] or not best_option["report_text"]: best_option = {**r, "build_design": d}
        if r["ok"] or info["simulated"] == 4: break
    info["total"] = round(time.time() - t0, 2)
    if not best_option["ok"]:
        if info["simulated"]: best_option["report_text"] = f"PLACED, BUT TOO SLOW: it delivers {best_option['obtained']}/min of {target_goal} and {per_minute:g}/min were ordered. Use more machines or split the order into smaller factories\n" + best_option["report_text"]
        else:
            t = f"NO ROOM: {len(S)} rows at {per_minute:g}/min need more belts and arms than fit around the machines. "
            fits_here = None if inspect_now else next((q for q in (per_minute / 2, per_minute / 4) if place_entity(plan, target_goal, q, recipe_materials, 3, placement_settings, conveyor_belts, True)[0]["ok"]), None)
            best_option["report_text"] = t + (f"It does fit at {low_amount(fits_here)}/min: build {math.ceil(per_minute / fits_here)} smaller factories like that" if fits_here else "Make one of the ingredients in a separate factory first, then it comes from outside")
    extra_ones = [f"{s['n']} x{s['k']}" for s in S if s["k"] != before_state[s["id"]]]
    if best_option.get("secondary_products"): show_notices.append("it also gives " + ", ".join(f"{v:g}/min {k}" for k, v in best_option["secondary_products"].items()) + ": use or store it, or the machines stop" + (" (for advanced-oil-processing without stalling, use the refinery action)" if any(s["r"] == "advanced-oil-processing" for s in S) else ""))
    best_option["show_notices"] = show_notices + (["more machines were used so that enough arms fit: " + ", ".join(extra_ones)] if extra_ones and best_option["ok"] else [])
    return best_option, info

SLACK, FINAL_SLACK = 1.15, 1.05
def place_section(plan, goes_out, per_minute, goes_in, limit_value, placement_settings, conveyor_belts, final):
    """A factory that feeds others. It is designed with spare capacity so it can catch up after startup. The AI plan is judged at the normal rate."""
    h = FINAL_SLACK if final else SLACK
    try: analyze(plan, goes_out, per_minute, goes_in); P = [{"make": n, "machine": m, "count": min(MAX, math.ceil(k * h - 1e-6)), **({"inputs": e} if e else {})} for _, n, m, k, e in _steps(plan)]
    except InvalidPlan: P = None
    if P:
        r, i = place_entity({"steps": P}, goes_out, per_minute * h, goes_in, limit_value, placement_settings, conveyor_belts)
        if r["ok"]: return r, i
    return place_entity(plan, goes_out, per_minute, goes_in, limit_value, placement_settings, conveyor_belts)
