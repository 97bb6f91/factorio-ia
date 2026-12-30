"""Explains what the model built: what feeds what, calculated tile by tile, and a small layout diagram."""
from .sandbox import compile_plan, MACHINES

def action_schema(build_design):
    ents = compile_plan(build_design); en, base = {}, {}
    for e in ents:
        w = MACHINES.get(e["name"], 1)
        if e["id"] == "power_draw": continue
        for a in range(w):
            for b in range(w): en[(int(e["x"] - w / 2 + a), int(e["y"] - w / 2 + b))] = e
    entity_groups, goes_out, goes_in = {}, set(), set()
    layer_index = lambda e: e["id"].split(".")[0]
    def name_text(e):
        c = build_design["layer_count"][int(layer_index(e)[4:]) - 1]
        if c["entity_kind"] == "conveyor_belt":
            return f"{layer_index(e)}[belt{' OUTPUT' if c.get('output_port') else ''}]"
        return f"{layer_index(e)}[{c['amount_needed']}x {c.get('craft_recipe') or c['crafting_machine']}]"
    for e in ents:
        if e["kind" if "kind" in e else "id"] != "inserter": continue
        x, y, k = int(e["x"] - .5), int(e["y"] - .5), 2 if "long" in e["name"] else 1
        s = -1 if e["dir"] == 0 else 1                       # pickup side
        origin, a = en.get((x, y + s * k)), en.get((x, y - s * k))
        if origin and origin["kind"] == "machine": goes_out.add(layer_index(origin))
        if a and a.get("kind") == "machine": goes_in.add(layer_index(a))
        belt_lane = ""
        if a and a.get("kind") == "belt": belt_lane = " (south lane)" if s == -1 else " (north lane)"
        t = f"{name_text(origin) if origin else 'NOTHING'} -> {name_text(a) if a else 'NOTHING'}{belt_lane} via {e['name']}"
        entity_groups[t] = entity_groups.get(t, 0) + 1
    l = ["Connections:"] + [f"- {t} x{n}" for t, n in entity_groups.items()]
    for i, c in enumerate(build_design["layer_count"], 1):
        if c["entity_kind"] == "machine_entities":
            if f"layer{i}" not in goes_in: l.append(f"! layer{i}: nothing feeds these machines")
            if f"layer{i}" not in goes_out: l.append(f"! layer{i}: nothing takes their product out")
    xs, ys = [p[0] for p in en], [p[1] for p in en]
    def car(p):
        e = en.get(p)
        if not e: return "."
        if e.get("kind") == "belt": return ">"
        if e.get("kind") == "inserter": return "v" if e["dir"] == 0 else "^"
        return "=" if "pipe" in e["name"] else "+" if "pole" in e["name"] else layer_index(e)[4:][-1]
    l += ["Map (digit=machine layer, >=belt, v/^=inserter moves south/north, +=pole):"]
    l += ["".join(car((x, y)) for x in range(min(xs), max(xs) + 1)) for y in range(min(ys), max(ys) + 1)]
    return "\n".join(l).replace("layer_index", "layer")

if __name__ == "__main__":
    i = lambda l, s, t="inserter": {"facing_side": l, "travel_direction": s, "entity_kind": t}
    A = "assembling-machine-1"
    # The circuit layout Cascade-3 tried twice that would never have worked.
    d = {"layer_count": [{"entity_kind": "conveyor_belt", "north_belt_lane": "iron-plate", "south_belt_lane": "copper-plate"},
        {"entity_kind": "machine_entities", "crafting_machine": A, "craft_recipe": "copper-cable", "amount_needed": 2, "inserter_entities": [i("north_side", "goes_in")]},
        {"entity_kind": "machine_entities", "crafting_machine": A, "craft_recipe": "electronic-circuit", "amount_needed": 1, "inserter_entities": [i("north_side", "goes_in"), i("south_side", "goes_in")]},
        {"entity_kind": "conveyor_belt", "output_port": True}]}
    print(action_schema(d))
