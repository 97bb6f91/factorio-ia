"""Split a production chain into factories the builder can place, checking each one before proposing it."""
import math, time
from . import placer as K
from .sandbox import MACHINES

def _why_not(i):
    """Why 'build' cannot make an item ('' if it can)."""
    r = K.craft_recipe(i)
    if not r: return "no machine"
    if len(r["out"]) + bool(r["fout"]) > 1 or not [m for m in r["machine_box"] if m in MACHINES]: return "no machine"
    return "too many ingredients" if len(r["in"]) > 6 else ""

def distribute_items(sort_order, request_action, goes_in, crafting_machine, fluid_items, placement_settings=(), conveyor_belts=("transport-belt",), upper_cap=6):
    """Order: items to make, from raw materials to the final product. Rate: amount per minute. Inputs: ingredients for each item. machine(item) gives the machine.
    Returns (factories in build order [{goes_out, per_minute, copy_count, makes_items, goes_in}], {item: reason it cannot be made})."""
    fin, no = time.time() + upper_cap, {i: p for i in sort_order if (p := _why_not(i))}
    goes_in = {i: set(goes_in[i]) for i in sort_order}; use_items = {i: {j for j in sort_order if i in goes_in[j]} for i in sort_order}
    def fits_here(is_inside, goes_out, q):
        S = []
        for i in is_inside:
            r, m = K.craft_recipe(i), crafting_machine(i); S.append({"make": i, "machine": m, "count": 1, "max": 60 / r["s"] * K.VEL[m] * {**r["out"], **r["fout"]}[i]})
        action_pace = {goes_out: q}                       # what each step needs to produce within this factory
        for i in sorted(is_inside, key=sort_order.index, reverse=True):
            for g in goes_in[i] & set(is_inside): action_pace[g] = action_pace.get(g, 0) + action_pace[i] * K.craft_recipe(i)["in"][g] / {**K.craft_recipe(i)["out"], **K.craft_recipe(i)["fout"]}[i]
        for s in S: s["count"] = max(1, math.ceil(action_pace[s["make"]] / s.pop("max") - 1e-6))
        is_outside = {g for i in is_inside for g in goes_in[i]} - set(is_inside)
        return K.place_entity({"steps": S}, goes_out, q, sorted(is_outside | {"coal"}), min(1, max(.2, fin - time.time())), placement_settings, conveyor_belts, True)[0]["ok"]
    factory_sites, outstanding_items, seen_items = [], [sort_order[-1]], set()
    while outstanding_items:
        o = outstanding_items.pop(0)
        if o in seen_items: continue
        seen_items.add(o); is_inside = [o]
        if o not in no:
            copy_count = next((k for k in (1, 2, 3, 4, 6, 8, 12, 20, 30, 50, 100) if fits_here([o], o, request_action[o] / k)), None)
            if not copy_count: no[o] = "too much for one factory"
            else:
                tried_options = set()
                while len(is_inside) < 7 and time.time() < fin:
                    # Make an ingredient here only if nothing else needs it.
                    g = next((g for g in reversed(sort_order) if g not in tried_options | set(is_inside) | set(no) | set(fluid_items) and use_items[g] and use_items[g] <= set(is_inside)), None)
                    if not g: break
                    tried_options.add(g)
                    if fits_here(is_inside + [g], o, request_action[o] / copy_count): is_inside.append(g); seen_items.add(g)
                factory_sites.append({"goes_out": o, "per_minute": request_action[o] / copy_count, "copy_count": copy_count, "makes_items": is_inside, "goes_in": sorted({g for i in is_inside for g in goes_in[i]} - set(is_inside) | ({"coal"} if any(crafting_machine(i) in ("stone-furnace", "steel-furnace") for i in is_inside) else set()))})
        outstanding_items += [g for g in reversed(sort_order) if any(g in goes_in[i] for i in is_inside) and g not in seen_items]
    return sorted(factory_sites, key=lambda f: sort_order.index(f["goes_out"])), no

def text_body(factory_sites, no, total):
    """The same information for the AI."""
    if len(factory_sites) == 1 and factory_sites[0]["copy_count"] == 1 and not no: return "\nBUILD: all of it fits in one factory."
    s = "\nBUILD: this does not fit in one factory" + (" (the rate is not the problem: it has too many different parts to lay them all out together)" if factory_sites and not no and all(f["copy_count"] == 1 for f in factory_sites) else "") + "."
    if factory_sites:
        s += " Split already checked, build in this order (for each one: requirements with its item and rate, with what comes from outside in \"available\", and then build):"
        for k, f in enumerate(factory_sites, 1):
            s += f"\n {k}. {f['per_minute']:.4g}/min {f['goes_out']}" + (f" x{f['copy_count']} equal factories" if f["copy_count"] > 1 else "") + (f", making {' and '.join(f['makes_items'][1:])} inside" if f["makes_items"][1:] else "") + f"; from outside: {', '.join(f['goes_in']) or 'nothing'}"
    failure_cause = {"no machine": "build cannot use their machine yet", "too many ingredients": "too many ingredients for one machine, make it by hand", "too much for one factory": "the rate is too high"}
    for c in failure_cause:
        if (l := [i for i in total if no.get(i) == c]): s += f"\n The user has to make {', '.join(reversed(l))}: {failure_cause[c]}."
    return s + "\nIf the user only asked a question, do not build: send \"answer\" with this information."
