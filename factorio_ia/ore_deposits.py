"""Active resource patches: their names, remaining resources, and depletion alerts. This module names the patches and stores the names in the save because the game leaves them unnamed."""
import json, math
from .sandbox import lua_text

LOW_AMOUNT, DRY_SITES, WELL = 10, 20, 30      # alert at 10% ore remaining, over 20% of drills dry, or oil wells below 30% yield (they never drop below 20%)
CELL = 4                              # ore is grouped in cells of 4x4 tiles
SEGMENT = 7200                        # game ticks between checks: two minutes

# From the drills, follow each patch chunk by chunk while ore remains, skipping the rest of the map.
CENSUS = '''local s,f=game.surfaces.nauvis,game.forces.player local fl=math.floor local pile,already_now,o={},{},{c={},t={},h=game.tick/216000}
 for _,e in pairs(s.find_entities_filtered{type="mining-drill",force=f}) do local x,y=fl(e.position.x/32),fl(e.position.y/32) local m=e.mining_target local fluid_type=e.prototype.resource_categories and e.prototype.resource_categories["basic-fluid"] or false
  o.t[#o.t+1]={e.position.x,e.position.y,m and m.name or "",fluid_type} for i=-1,1 do for j=-1,1 do pile[#pile+1]={x+i,y+j} end end end
 while #pile>0 do local p=table.remove(pile) local k=p[1]..","..p[2] if not already_now[k] then already_now[k]=true if remote.call("companero_ia","explored_terrain") or f.is_chunk_charted(s,p) then local q,found_ones={},false
  for _,e in pairs(s.find_entities_filtered{type="resource",area={{p[1]*32,p[2]*32},{p[1]*32+32,p[2]*32+32}}}) do found_ones=true local cx,cy=fl(e.position.x/4),fl(e.position.y/4) local key=e.name.."|"..cx.."|"..cy local r=q[key] or {0,0,0,0,0,e.name,cx,cy} q[key]=r local a=e.amount r[1]=r[1]+a r[2]=r[2]+1 r[3]=r[3]+e.position.x r[4]=r[4]+e.position.y if e.prototype.infinite_resource then r[5]=r[5]+(e.initial_amount or a) end end
  for _,r in pairs(q) do o.c[#o.c+1]={r[6],r[7],r[8],r[1],r[2],r[3],r[4],r[5]} end if found_ones then for i=-1,1 do for j=-1,1 do pile[#pile+1]={p[1]+i,p[2]+j} end end end end end end
 rcon.print(helpers.table_to_json(o))'''

def _heading(x, y, cx, cy):
    if math.dist((x, y), (cx, cy)) < 60: return "center"
    return ("east", "south-east", "south", "south-west", "west", "north-west", "north", "north-east")[round(math.atan2(y - cy, x - cx) / (math.pi / 4)) % 8]

def census(W):
    """{name: resource patch} for patches with at least one of our drills or pumpjacks. The save records their names and resource amounts when first seen."""
    d = W.J(CENSUS); L = lambda k: d[k] if isinstance(d.get(k), list) else []
    before_state = json.loads(W.r.lua('rcon.print(remote.call("companero_ia","ore_deposits"))').strip() or "{}"); before_state = before_state if isinstance(before_state, dict) else {}
    B = {(n, x, y): q for n, x, y, *q in L("c")}; entity_groups = []
    # Cells already recorded for a patch stay together, so a patch mined through the middle keeps being one.
    seen_cells = {(v["item"], *z): k for k, v in before_state.items() for z in v.get("cells", ())}
    while B:
        k = next(iter(B)); g = {k: B.pop(k)}; pile = [k]; joined = set()
        while pile:
            n, x, y = pile.pop(); reach = 8 if g[n, x, y][4] else 2      # ore 12 tiles apart is another patch; the wells of one oil field are far from each other
            near_cells = [(n, x + i, y + j) for i in range(-reach, reach + 1) for j in range(-reach, reach + 1)]
            if (o := seen_cells.get((n, x, y))) and o not in joined: joined.add(o); near_cells += [(n, *z) for z in before_state[o]["cells"]]
            for z in near_cells:
                if z in B: g[z] = B.pop(z); pile.append(z)
        entity_groups.append(g)
    # Older saves recorded chunks of 32 tiles, which could hold two patches: each one gets its share of the first amount.
    old_share = {k: sum(q[0] for g in entity_groups for (n, x, y), q in g.items() if n == v["item"] and [x // 8, y // 8] in v["c"]) for k, v in before_state.items() if "cells" not in v}
    entity_owner = {(p[1], p[2]): n for n, f in W.F.items() if f["site_kind"] == "mine" for p in f["components"] if "mining-drill" in p[0] or p[0] == "pumpjack"}
    center_point = W.center_point(); Y, unoccupied = {}, dict(before_state)
    for g in sorted(entity_groups, key=lambda g: -sum(q[1] for q in g.values())):
        n = next(iter(g))[0]; C = {(x, y) for _, x, y in g}; a, c, sx, sy, ini = (sum(q[i] for q in g.values()) for i in range(5))
        chunks = {(x // 8, y // 8) for x, y in C}; shared = lambda v: len(C & {tuple(z) for z in v["cells"]}) if "cells" in v else len(chunks & {tuple(z) for z in v["c"]})
        nom = max((k for k, v in unoccupied.items() if v["item"] == n and shared(v)), key=lambda k: shared(unoccupied[k]), default=None); old_ones = []
        if nom:      # two known patches can turn out to be one when the ground between them is explored
            old_ones = [k for k, v in unoccupied.items() if k != nom and v["item"] == n and "cells" in v and shared(v)]
        v = unoccupied.pop(nom) if nom else {"item": n, "from_site": round(d["h"], 1), "tier_level": 0, "ini": 0}; first_amount = v["ini"]
        if nom and "cells" not in v: first_amount *= a / max(1, old_share[nom])
        elif not nom and (o := next((k for k, v_ in before_state.items() if "cells" not in v_ and v_["item"] == n and chunks & {tuple(z) for z in v_["c"]}), None)): first_amount = before_state[o]["ini"] * a / max(1, old_share[o]); v.update({q: before_state[o][q] for q in ("tier_level", "from_site")})
        for k in old_ones: o = unoccupied.pop(k); first_amount += o["ini"]; C |= {tuple(z) for z in o["cells"]}
        Y[nom or (n, sx / c, sy / c)] = {**v, "x": round(sx / c), "y": round(sy / c), "a": a, "ini": ini or max(first_amount, a), "oil_well": bool(ini), "cells": sorted(C | {tuple(z) for z in v.get("cells", ())})}
    for k, v in unoccupied.items(): Y[k] = {**v, "a": 0, "cells": v.get("cells") or [(8 * z[0] + 4, 8 * z[1] + 4) for z in v["c"]]}      # no ore remains, but there may still be drills on top
    for k in [k for k in Y if isinstance(k, tuple)]:
        v = Y.pop(k); nom = b = f"{k[0]}-{_heading(k[1], k[2], *center_point)}"; i = 2
        while nom in Y: nom = f"{b}-{i}"; i += 1
        Y[nom] = v
    for v in Y.values(): v["T"] = []; v["C"] = {tuple(z) for z in v["cells"]}
    for x, y, m, fluid_type in L("t"):      # a dry drill does not report its ore type; get it from its mine or patch
        n = entity_owner.get((x, y)); item = W.F[n]["item"] if n else ""; b = (math.floor(x / CELL), math.floor(y / CELL))
        nearby_location = [(max(abs(b[0] - z[0]), abs(b[1] - z[1])), math.dist((x, y), (v["x"], v["y"])), k) for k, v in Y.items() if (v["item"] == m if m else (not item or v["item"] == item) and v["oil_well"] == bool(fluid_type)) for z in v["C"] if max(abs(b[0] - z[0]), abs(b[1] - z[1])) <= (8 if m else 24)]
        if nearby_location: Y[min(nearby_location)[2]]["T"].append((x, y, bool(m), n))
        elif item:      # its patch vanished before it got a name
            nom = b_ = f"{item}-{_heading(x, y, *center_point)}"; i = 2
            while nom in Y: nom = f"{b_}-{i}"; i += 1
            Y[nom] = {"item": item, "from_site": round(d["h"], 1), "tier_level": 0, "ini": 0, "a": 0, "x": round(x), "y": round(y), "oil_well": bool(fluid_type), "cells": [b], "C": {b}, "T": [(x, y, False, n)]}
    Y = {k: v for k, v in Y.items() if v["T"]}
    for v in Y.values(): v["dry_sites"] = sum(not t[2] for t in v["T"]); v["mine_sites"] = list(dict.fromkeys(t[3] for t in v["T"] if t[3])); v["remaining_amount"] = 100 * v["a"] / v["ini"] if v["ini"] else 0
    return Y

def save_game(W, Y):
    W.r.lua('remote.call("companero_ia","ore_deposits",%s)' % lua_text({k: {c: v[c] for c in ("item", "from_site", "tier_level", "ini", "cells", "x", "y", "oil_well")} for k, v in Y.items()}))

def tier_level(v):
    """0: healthy. 1: alert. 2: half the drills are dry or 3% of the ore remains. 3: depleted."""
    s = 100 * v["dry_sites"] / len(v["T"])
    if s >= 100: return 3
    if v["oil_well"]: return int(v["remaining_amount"] < WELL or s > DRY_SITES)
    return 2 if s >= 50 or v["remaining_amount"] <= 3 else 1 if s > DRY_SITES or v["remaining_amount"] <= LOW_AMOUNT else 0

def _pc(q): return "less than 1%" if 0 < q < 1 else f"{q:.0f}%"
def _remains(v): return f"{_pc(v['remaining_amount'])} of its ore is left" if v["remaining_amount"] < 99.5 else f"{v['a'] / 1000:.0f}k of ore is left in the patch"      # 100% would be misleading if measurement started late
def shortfall(k, v):
    owner_of = f" ({', '.join(v['mine_sites'][:4])}{' and more' if len(v['mine_sites']) > 4 else ''})" if v["mine_sites"] else ""
    if v["dry_sites"] == len(v["T"]): return f"{k}{owner_of}: all its {len(v['T'])} drills are dry"
    return f"{k}{owner_of}: " + (f"its wells give {_pc(v['remaining_amount'])} of what they gave at first" if v["oil_well"] else (f"{v['dry_sites']} of its {len(v['T'])} drills are dry, " if v["dry_sites"] else "") + f"{_remains(v)}")

def notice_text(W, every_time=False):
    """Automatic alert, shown once per depletion level each patch reaches."""
    t = int(W.L("rcon.print(game.tick)"))
    if not every_time and getattr(W, "seen_deposit", None) is not None and 0 <= t - W.seen_deposit < SEGMENT: return ""
    W.seen_deposit = t; Y = census(W); N = []
    for k, v in Y.items():
        n = tier_level(v)
        if n > v["tier_level"]: N.append((-n, k))
        v["tier_level"] = n
    save_game(W, Y); N = [k for _, k in sorted(N)]
    return f" ORE WARNING: {'; '.join(shortfall(k, Y[k]) for k in N[:5])}{f'; and {len(N) - 5} more sites' if len(N) > 5 else ''}. ore_left says how long each one lasts and whether more drills fit." if N else ""

def table_text(W, which_one=None):
    """Resources left in each patch, for the AI. name_text: show one patch and the room for more drills."""
    Y = census(W); save_game(W, Y)
    if not Y: return "No ore site yet: none of your drills or pumpjacks stands on ore."
    layout_rows = {(x, y): (a, g, v) for x, y, _, a, g, v in W.mining_drill_entities()}
    def route_line(k):
        v = Y[k]; n = len(v["T"]); q = f"{len(v['T'])} {'pumpjack' if v['oil_well'] else 'drill'}{'s' * (n != 1)}"
        s = f"- {k}, around ({v['x']},{v['y']})" + (f", {', '.join(v['mine_sites'])}" if v["mine_sites"] else "") + ": "
        if v["oil_well"]: return s + (f"its wells give {_pc(v['remaining_amount'])} of what they gave at first; {q}. Wells never run out: they fall to 20% and stay there." if v["ini"] else f"{q}, none on a well.")
        L = [layout_rows[t[0], t[1]] for t in v["T"] if (t[0], t[1]) in layout_rows]
        if v["dry_sites"] == n: return s + f"{'WORKED OUT' if not v['a'] else 'all its drills are dry'}, {q} with no ore under {'it' if n == 1 else 'them'}" + (f"; {v['a'] / 1000:.0f}k of the patch is left out of their reach" if v["a"] else "") + ". dismantle returns their pieces."
        r = [round(W.pace_at(L, h)) for h in (0, 2, 10)]
        return s + f"{v['a'] / 1000:.0f}k left" + (f", {_pc(v['remaining_amount'])} of what it had" + (f" at hour {v['from_site']:g}" if v["from_site"] > 1 else "") if v["remaining_amount"] < 99.5 else "") + f"; {q}" + (f", {v['dry_sites']} dry" if v["dry_sites"] else "") + f". They can give {r[0]}/min now, {r[1]} in 2 h, {r[2]} in 10 h."
    if which_one:
        q = str(which_one).strip().lower(); k = next((k for k in Y if k.lower() == q), None) or next((k for k, v in Y.items() if q.upper() in v["mine_sites"]), None)
        if not k: return f"NOT DONE: there is no ore site called {which_one}. They are: {', '.join(Y)}."
        W.free_ore_patches(True); m = [n for n in Y[k]["mine_sites"] if W.F[n]["goes_out"] and W.F[n]["goes_out"]["entity_kind"] != "pipe"]; return route_line(k) + (f" {W.ore_patch(*m)}" if m else "")
    O = sorted(Y, key=lambda k: (-tier_level(Y[k]), -Y[k]["dry_sites"] / len(Y[k]["T"]), Y[k]["remaining_amount"]))
    return "Ore sites you are mining, the worst first (hours of game, with the drills working without pause). With the name of one, ore_left also says whether more drills fit there:\n" + "\n".join(route_line(k) for k in O[:40]) + (f"\nAnd {len(O) - 40} more sites, in better state." if len(O) > 40 else "")
