"""Full design check BEFORE simulation: where each inserter picks up and drops off, plus all errors together."""
import json, math
from .sandbox import compile_plan, InvalidDesign, MACHINES, MATERIALS, Rcon, test_run
from .action_schema import action_schema
PACE = {"inserter": 50, "long-handed-inserter": 70, "fast-inserter": 140}
VEL = {"stone-furnace": 1, "steel-furnace": 2, "electric-furnace": 2, "assembling-machine-1": .5, "assembling-machine-2": .75, "assembling-machine-3": 1.25, "chemical-plant": 1, "oil-refinery": 1}
ALIAS, _con = {}, {}      # item -> recipe that makes it when the names differ (filled in by ItemLookup)

def entity_connections(crafting_machine, rec):
    """Connection points for each fluid, as reported by the game: {"0": [{"fluid_type", "locations": [{"x", "lane_side", "flow"}]}], "8": ...}."""
    if (crafting_machine, rec) not in _con: _con[crafting_machine, rec] = json.loads(Rcon().invoke_handler("entity_connections", {"crafting_machine": crafting_machine, "craft_recipe": rec}))
    return _con[crafting_machine, rec]

_rec = {}

def craft_recipe(n):
    """Recipe from the game: seconds, inputs, outputs, separate fluids ('fin' and 'fout'), and machines that can craft it ('machine_box')."""
    if not isinstance(n, str): return None
    if n not in _rec:
        real = ALIAS.get(n, n); t = Rcon().invoke_handler("docs", [real])
        if not t.startswith(("{", "[")): raise RuntimeError("the simulator replied: " + t[:300])
        r = (json.loads(t) or {}).get(real) if t.startswith("{") else None
        _rec[n] = {"s": r["elapsed_secs"], "r": real, **{k: {x["name"]: x["amount"] for x in l or [] if (x["type"] == "fluid") == f} for k, l, f in (("in", r["goes_in"], False), ("out", r["goes_out"], False), ("fin", r["goes_in"], True), ("fout", r["goes_out"], True))},
                   "fl": {x["name"] for l in (r["goes_in"], r["goes_out"]) for x in l or [] if x["type"] == "fluid"}, "machine_box": list(r["machine_entities"] or []), "smelt_items": r["smelt_items"]} if r else None
    return _rec[n]

def review_plan(d, target_goal, per_minute=0):
    """Returns (text, severe). 'severe' prevents the simulation."""
    try: ents = compile_plan(d)
    except InvalidDesign as e: return f"DESIGN NOT BUILT: {e}".replace("layer_index", "layer") + (". Two layers put an inserter in the same place: keep only one of them" if "collides" in str(e) else ""), True
    C, tried_pairs, severe_issues = d["layer_count"], [], False; fluid_goal = any(t["fluid_type"] == target_goal and t["material_flow"] == "output" for c in C for t in c.get("pipe_entities", []))
    for i, c in enumerate(C, 1):
        if c["entity_kind"] == "machine_entities" and "furnace" not in c["crafting_machine"] and not craft_recipe(c["craft_recipe"]):
            tried_pairs.append(f"layer{i}: recipe {c['craft_recipe']!r} does not exist"); severe_issues = True
        for k, l in (("north_belt_lane", "north_lane"), ("south_belt_lane", "south_lane")):
            if c["entity_kind"] == "conveyor_belt" and c.get(k) and c[k] not in MATERIALS[target_goal]:
                tried_pairs.append(f"layer{i}: {l} is {c[k]!r} but only {list(MATERIALS[target_goal])} can enter from outside. Use null: what machines make arrives through inserters"); severe_issues = True
    if severe_issues: return "PROBLEMS:\n- " + "\n- ".join(tried_pairs) + "\n" + action_schema(d), True

    def rec(c, arrives_at=()):
        if c.get("output_product"): return c["output_product"], craft_recipe(c["output_product"])
        if "furnace" in c["crafting_machine"]:
            n = next((p for p in ("iron-plate", "copper-plate", "stone-brick", "steel-plate") if set(craft_recipe(p)["in"]) & set(arrives_at)), target_goal)
            return n, craft_recipe(n)
        return c["craft_recipe"], craft_recipe(c["craft_recipe"])
    # Inserters by layer: (pickup layer, drop-off layer, type, lane). Indices start at 1.
    inserter_arms = []
    for i, c in enumerate(C, 1):
        for b in (c.get("inserter_entities", []) if c["entity_kind"] == "machine_entities" else []):
            path_step = -1 if b["facing_side"] == "north_side" else 1; v = i + path_step
            if b.get("entity_kind") == "long-handed-inserter" or b.get("inserter_reach") == 2:
                v = i + 2 * path_step if 1 <= i + 2 * path_step <= len(C) and C[v - 1]["entity_kind"] == "conveyor_belt" and C[i + 2 * path_step - 1]["entity_kind"] == "conveyor_belt" else None
            belt_lane = "south" if (path_step == 1) != (b.get("belt_lane") == "nearby_location") else "north"
            inserter_arms.append((i, v, b, belt_lane))
            if v is None or not 1 <= v <= len(C):
                tried_pairs.append(f"layer{i}: the {b['facing_side'].replace('north_side','north').replace('south_side','south')} {b.get('entity_kind','inserter')} reaches nothing"); inserter_arms.pop()
    # What flows on each belt (external inputs + machine outputs).
    carries_item = {i: {"north": {c["north_belt_lane"]} if c.get("north_belt_lane") else set(), "south": {c["south_belt_lane"]} if c.get("south_belt_lane") else set()} for i, c in enumerate(C, 1) if c["entity_kind"] == "conveyor_belt"}
    is_outside = {i: {k: set(s) for k, s in v.items()} for i, v in carries_item.items()}
    arrives_at = lambda i: {x for j, v, b, _ in inserter_arms if j == i and b["travel_direction"] == "goes_in" and v in carries_item for s in carries_item[v].values() for x in s} | \
                      {o for j, v, b, _ in inserter_arms if b["travel_direction"] == "goes_out" and v == i for o in rec(C[j - 1], ())[1]["out"]} | \
                      {o for j, v, b, _ in inserter_arms if j == i and b["travel_direction"] == "goes_in" and v not in carries_item for o in rec(C[v - 1])[1]["out"]}
    for _ in C:
        for j, v, b, _c in inserter_arms:
            if b["travel_direction"] == "goes_out" and v in carries_item:
                carries_item[v][_c] |= set(rec(C[j - 1], arrives_at(j))[1]["out"])
    l = ["What each arm does (per machine):"]
    for j, v, b, _c in inserter_arms:
        c = C[j - 1]; n, r = rec(c, arrives_at(j)); fuel = {"coal"} if c["crafting_machine"] in ("stone-furnace", "steel-furnace") else set()
        facing_side = {"north_side": "north", "south_side": "south"}[b["facing_side"]]; t = b.get("entity_kind", "inserter")
        if b["travel_direction"] == "goes_out":
            dest = f"belt layer{v} {_c} lane" if v in carries_item else f"machines layer{v}"
            l.append(f"- layer{j} {facing_side} {t}: takes {', '.join(r['out'])} from the machine -> {dest}")
            if v not in carries_item and not set(r["out"]) & set(rec(C[v - 1])[1]["in"]):
                tried_pairs.append(f"layer{j}: gives {', '.join(r['out'])} to layer{v}, which does not use it")
        else:
            found_ones = set().union(*carries_item[v].values()) if v in carries_item else set(rec(C[v - 1])[1]["out"])
            useful = found_ones & (set(r["in"]) | fuel)
            l.append(f"- layer{j} {facing_side} {t}: takes {', '.join(sorted(useful)) or 'NOTHING USEFUL'} from layer{v} -> machine")
            if not useful:
                tried_pairs.append(f"layer{j}: its {facing_side} arm is 'in' but layer{v} carries {', '.join(sorted(found_ones)) or 'nothing'}; it is useless there" + (" (probably reversed: should be 'out')" if v in carries_item and C[v - 1].get("output_port") else ""))
    for i, c in enumerate(C, 1):
        if c["entity_kind"] != "machine_entities": continue
        n, r = rec(c, arrives_at(i)); fuel = {"coal"} if c["crafting_machine"] in ("stone-furnace", "steel-furnace") else set()
        missing_now = (set(r["in"]) | fuel) - arrives_at(i)
        if missing_now: tried_pairs.append(f"layer{i} ({n}): never receives {', '.join(sorted(missing_now))}")
        # An output inserter for this layer or an input inserter for an adjacent layer that picks up from these machines.
        if r["out"] and not any((j == i and b["travel_direction"] == "goes_out") or (v == i and b["travel_direction"] == "goes_in") for j, v, b, _c in inserter_arms):
            tried_pairs.append(f"layer{i} ({n}): no arm takes its product out")
        cycles = 60 / r["s"] * VEL[c["crafting_machine"]]
        input_capacity = sum(PACE[b.get("entity_kind", "inserter")] for j, v, b, _c in inserter_arms if (j == i and b["travel_direction"] == "goes_in") or (v == i and b["travel_direction"] == "goes_out"))
        output_capacity = sum(PACE[b.get("entity_kind", "inserter")] for j, v, b, _c in inserter_arms if (j == i and b["travel_direction"] == "goes_out") or (v == i and b["travel_direction"] == "goes_in"))
        ne, ns = cycles * sum(r["in"].values()), cycles * sum(r["out"].values())
        l.append(f"- layer{i} each {n} machine at full speed: needs {ne:.0f}/min in (arms can move ~{input_capacity}), makes {ns:.0f}/min (arms can move ~{output_capacity})")
    for i, s in carries_item.items():
        l.append(f"- belt layer{i}: north lane {', '.join(sorted(s['north'])) or 'empty'}; south lane {', '.join(sorted(s['south'])) or 'empty'}" + ("; OUTPUT" if C[i - 1].get("output_port") else ""))
        for k in ("north", "south"):
            if is_outside[i][k] and s[k] - is_outside[i][k]: tried_pairs.append(f"belt layer{i} {k} lane: machines drop {', '.join(sorted(s[k]-is_outside[i][k]))} on a lane already full of {', '.join(is_outside[i][k])}; it will jam")
        if C[i - 1].get("output_port") and (x := (s["north"] | s["south"]) - {target_goal}): tried_pairs.append(f"belt layer{i} is the output but also carries {', '.join(sorted(x))}")
    if not fluid_goal and not any(C[i - 1].get("output_port") and target_goal in s["north"] | s["south"] for i, s in carries_item.items()): tried_pairs.append(f"no output belt receives {target_goal}")
    p2, l2 = flow_rate(d, ents, target_goal, per_minute, lambda i: rec(C[i - 1], arrives_at(i)))
    tried_pairs += p2; l += l2
    return ("PROBLEMS:\n- " + "\n- ".join(tried_pairs) if tried_pairs else "PROBLEMS: none found") + "\n" + "\n".join(l), False

def flow_rate(d, ents, target_goal, per_minute, rec):
    """Maximum throughput based on actual tiles. Belts run east, so an inserter can only reach material loaded in its column or farther west."""
    C, en, ins, machine_box = d["layer_count"], {}, [], {}
    for e in ents:
        if e.get("kind") == "inserter": ins.append(e)
        elif e.get("kind") in ("belt", "machine"):
            w = MACHINES.get(e["name"], 1)
            for a in range(w):
                for b in range(w): en[(int(e["x"] - w / 2 + a), int(e["y"] - w / 2 + b))] = e
            if e["kind"] == "machine": machine_box[e["id"]] = {"r": rec(int(e["id"].split(".")[0][5:])), "e": e, "in": [], "out": []}
    layer_index = lambda e: int(e["id"].split(".")[0][5:])
    tried_pairs, l = [], []
    for e in ins:
        x, y, k, s = int(e["x"] - .5), int(e["y"] - .5), 2 if "long" in e["name"] else 1, -1 if e["dir"] == 0 else 1
        origin, al = (x, y + s * k), (x, y - s * k)
        if "pickup" in e: origin, al = ((math.floor(e["x"] + v[0]), math.floor(e["y"] + v[1])) for v in (e["pickup"], e["drop"]))
        if "pickup" in e: x = al[0] if al[0] != x else origin[0]          # use the belt column instead of the inserter column
        a = {"x": x, "origin": en.get(origin), "a": en.get(al), "cap": PACE[e["name"]], "id": e["id"].replace("layer_index", "layer").replace("north_side", "north").replace("south_side", "south").split("(")[0]}
        for t, z in (("take from", a["origin"]), ("drop into", a["a"])):
            if z is None: tried_pairs.append(f"{a['id']}: at column {x} there is nothing to {t}")
        if a["a"] and a["a"]["kind"] == "machine": machine_box[a["a"]["id"]]["in"].append(a)
        if a["origin"] and a["origin"]["kind"] == "machine": machine_box[a["origin"]["id"]]["out"].append(a)
    goes_out = lambda m: set(m["r"][1]["out"])
    fuel = lambda m: {"coal"} if m["e"]["name"] in ("stone-furnace", "steel-furnace") else set()
    all_items = [(m, a) for m in machine_box.values() for a in m["in"]]
    def bring_items(a):   # what an input inserter can reach
        z = a["origin"]
        if z is None: return set()
        if z["kind"] == "machine": return goes_out(machine_box[z["id"]])
        c = C[layer_index(z) - 1]
        return {c[k] for k in ("north_belt_lane", "south_belt_lane") if c.get(k)} | {o for m in machine_box.values() for b in m["out"] if b["a"] and b["a"]["id"] == z["id"] and b["x"] <= a["x"] for o in goes_out(m)}
    total = {}
    for i, m in machine_box.items():
        n, r = m["r"]; cycles = 60 / r["s"] * VEL[m["e"]["name"]]; top, failure_cause = cycles, "machine speed"
        ing = list(r["in"])
        for q in range(1, 2 ** len(ing)):
            S = {g for j, g in enumerate(ing) if q >> j & 1}
            v = sum(a["cap"] for a in m["in"] if bring_items(a) & S) / sum(r["in"][g] for g in S)
            if v < top: top, failure_cause = v, f"arms bringing {' + '.join(sorted(S))}"
        cap = 0
        for a in m["out"]:
            z = a["a"]
            if z and z["kind"] == "belt" and not C[layer_index(z) - 1].get("output_port"):
                owner_of = [b["x"] for k, b in all_items if b["origin"] and b["origin"]["id"] == z["id"] and goes_out(m) & (set(k["r"][1]["in"]) | fuel(k))]
                if owner_of and max(owner_of) < a["x"]:
                    tried_pairs.append(f"{a['id']}: drops {', '.join(goes_out(m))} at column {a['x']}, but the arms that use it are at column {', '.join(map(str, sorted(set(owner_of))))}, further west. Belts only move east, so it is never used. Put the consumer further east (more consumer machines, or its arm later in the list) or connect the layers directly")
                    continue
                if not owner_of: continue
            cap += a["cap"]
        v = cap / sum(r["out"].values()) if r["out"] else top
        if v < top: top, failure_cause = v, "arms taking its product out"
        for o, k in {**r["out"], **r["fout"]}.items():
            t = total.setdefault(o, [0, {}]); t[0] += top * k; t[1][failure_cause] = t[1].get(failure_cause, 0) + 1
    if per_minute:
        missing_now = {}
        def lower_value(o, q, deep=0):              # an item can feed several machines, so add up all their demand
            missing_now[o] = missing_now.get(o, 0) + q; m = next((m for m in machine_box.values() if o in goes_out(m) or o in m["r"][1]["fout"]), None)
            for g, k in (m["r"][1]["in"].items() if m and deep < 12 else ()):
                if g in total: lower_value(g, q * k / {**m["r"][1]["out"], **m["r"][1]["fout"]}[o], deep + 1)
        lower_value(target_goal, per_minute)
        for o, q in missing_now.items():
            if o not in total: continue
            t, c = total[o]; lim = max(c, key=c.get)
            l.append(f"- total {o}: this design can make at most ~{t:.0f}/min, needs {q:.0f}/min; limited by {lim}")
            if t < q * .97: tried_pairs.append(f"too little {o}: at most ~{t:.0f}/min, needs {q:.0f}/min; limited by {lim}")
    return tried_pairs, l

def test_with_review(d, target_goal, n):
    t, severe_issues = review_plan(d, target_goal, n)
    if severe_issues: return {"ok": False, "obtained": 0, "report_text": t}
    r = test_run(d, target_goal, n); r["report_text"] = t + "\n\nSIMULATION:\n" + r["report_text"]; return r
