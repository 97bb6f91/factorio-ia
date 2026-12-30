"""How much damage each defense currently deals to each enemy with researched upgrades, and what attacked the base. All from game data."""
import math
from collections import Counter

BURN_RATE, BURN_RATES = 2, 130      # a flamethrower hits each enemy in its flames about 130 times per second for 2 damage per hit without upgrades, measured in-game against biters, nests, and worms
DEFENSES = ("gun-turret", "laser-turret", "flamethrower-turret", "land-mine", "stone-wall")
DATA_DIR = '''local f=game.forces.player local s=game.surfaces.nauvis local fe=game.forces.enemy local o={evo=fe.get_evolution_factor(s),weapons={},def={},bad_ones={},placed_entities={},load_amount={}}
 local function damage_amount(q,d) if type(q)=="table" then if q.type=="damage" and q.damage then d[q.damage.type]=(d[q.damage.type] or 0)+q.damage.amount elseif q.type~="create-fire" then for k,z in pairs(q) do if k=="source_effects" then for _,y in pairs(z) do if y.type~="damage" then damage_amount(y,d) end end else damage_amount(z,d) end end end end return d end
 local function search_for(q,k) if type(q)=="table" then if q[k] then return q[k] end for _,z in pairs(q) do local r=search_for(z,k) if r then return r end end end end
 local function mod(c) local ok,v=pcall(f.get_ammo_damage_modifier,c) return ok and v or 0 end local function speed_now(c) local ok,v=pcall(f.get_gun_speed_modifier,c) return ok and v or 0 end local function tor(c) local ok,v=pcall(f.get_turret_attack_modifier,c) return ok and v or 0 end
 local function open_entry(n) if f.recipes[n] and f.recipes[n].enabled then return true end return false end
 for _,n in pairs{"gun-turret","laser-turret","flamethrower-turret","land-mine","stone-wall","tank"} do local e=prototypes.entity[n] if e then local a=e.attack_parameters o.def[n]={hit_points=e.get_max_health(),inserter_reach=a and a.range,min_value=a and a.min_range,ok=open_entry(n)} o.placed_entities[n]=s.count_entities_filtered{name=n,force=f} end end
 local g=prototypes.entity["gun-turret"] if g then local a=g.attack_parameters for n,i in pairs(prototypes.get_item_filtered{{filter="type",type="ammo"}}) do if i.ammo_category and i.ammo_category.name=="bullet" then o.weapons[#o.weapons+1]={weapon="gun-turret",round_of_ammo=n,ok=open_entry(n),d=damage_amount(i.get_ammo_type("turret").action,{}),reason_why=(a.damage_modifier or 1)*(1+mod("bullet"))*(1+tor("gun-turret")),action_pace=60/a.cooldown*(1+speed_now("bullet"))} end end end
 local l=prototypes.entity["laser-turret"] if l then local a=l.attack_parameters local b=search_for(a.ammo_type,"beam") local h=b and prototypes.entity[b] if h then local du=search_for(a.ammo_type,"duration") or 1 o.weapons[#o.weapons+1]={weapon="laser-turret",ok=open_entry("laser-turret"),d=damage_amount(h.attack_result,{}),reason_why=(a.damage_modifier or 1)*(1+mod("laser"))*(1+tor("laser-turret")),action_pace=60/a.cooldown*(1+speed_now("laser"))*math.max(1,math.ceil(du/h.damage_interval)-1)} end end
 if prototypes.entity["flamethrower-turret"] then o.weapons[#o.weapons+1]={weapon="flamethrower-turret",ok=open_entry("flamethrower-turret"),fire_damage=true,reason_why=(1+mod("flamethrower"))*(1+tor("flamethrower-turret"))} end
 local m=prototypes.entity["land-mine"] if m then o.weapons[#o.weapons+1]={weapon="land-mine",ok=open_entry("land-mine"),single_use=true,d=damage_amount(m.attack_result,{}),reason_why=1+mod("landmine")} end
 local t=prototypes.item["tank-cannon"] if t then for _,n in pairs{"cannon-shell","explosive-cannon-shell"} do local i=prototypes.item[n] local p=i and search_for(i.get_ammo_type("vehicle").action,"projectile") local h=p and prototypes.entity[p] if h then local d=damage_amount(h.attack_result,{}) pcall(function() damage_amount(h.final_attack_result,d) end) o.weapons[#o.weapons+1]={weapon="tank",round_of_ammo=n,ok=open_entry("tank") and open_entry(n),d=d,reason_why=1+mod("cannon-shell"),action_pace=60/t.attack_parameters.cooldown*(1+speed_now("cannon-shell"))} end end end
 for _,ty in pairs{"unit","turret","unit-spawner"} do for n,e in pairs(prototypes.get_entity_filtered{{filter="type",type=ty}}) do if e.get_max_health()>0 and (ty~="turret" or n:find("worm")) then local a=e.attack_parameters local d,ac={},nil if a and a.ammo_type then d=damage_amount(a.ammo_type.action,{}) local st=search_for(a.ammo_type.action,"stream") local h=st and prototypes.entity[st] if h then pcall(function() damage_amount(h.initial_action,d) end) ac=true end end
  local r={} for k,v in pairs(e.resistances or {}) do r[k]={v.decrease,v.percent} end o.bad_ones[#o.bad_ones+1]={n=n,entity_kind=ty,hit_points=e.get_max_health(),heal=(e.healing_per_tick or 0)*60,r=r,speed_now=e.speed and e.speed*60,inserter_reach=a and a.range,d=d,reason_why=a and (a.damage_modifier or 1),each_of=a and a.cooldown/60} end end end
 for _,e in pairs(s.find_entities_filtered{name="gun-turret",force=f}) do local c=e.get_inventory(defines.inventory.turret_ammo).get_contents()[1] local k=c and c.name or "empty" o.load_amount[k]=(o.load_amount[k] or 0)+1 local n=0 for _,q in pairs(e.get_inventory(defines.inventory.turret_ammo).get_contents()) do n=n+q.count end o.is_inside=(o.is_inside or 0)+n if n<3 then o.few_items=(o.few_items or 0)+1 end end
 local z=f.get_item_production_statistics(s) local function rit(n,c) return z.get_flow_count{name=n,category=c,precision_index=defines.flow_precision_index.one_hour,count=false}*60/math.max(1,math.min(60,game.tick/3600)) end o.items_consumed,o.completed_tasks={},{}
 for n,i in pairs(prototypes.get_item_filtered{{filter="type",type="ammo"}}) do if i.ammo_category and i.ammo_category.name=="bullet" then local g=rit(n,"output") if g>0 then for _,r in pairs(prototypes.get_recipe_filtered{{filter="has-ingredient-item",elem_filters={{filter="name",name=n}}}}) do local a,p,m=0 for _,x in pairs(r.ingredients) do if x.name==n then a=x.amount end end p=r.products[1] m=p and p.type=="item" and p.name~=n and (p.amount or 1) if m and a>0 and not r.name:find("recycling") then g=g-rit(p.name,"input")*a/m end end if g>.005 then o.items_consumed[n]=g end end local h=rit(n,"input") if h>.05 then o.completed_tasks[n]=h end end end
 rcon.print(helpers.table_to_json(o))'''


def hit_damage(d, r):
    """Damage left from a hit {type: damage} after applying armor as the game does: flat reduction first, then percentage."""
    s = 0
    for t, v in d.items():
        fewer_than, pct = r.get(t) or (0, 0); x = v - fewer_than
        if fewer_than > 0 and x < 1: x = 1 / (fewer_than - v + 2)
        s += x * (1 - pct)
    return s


def versus(a, m):
    """(damage per second or per mine, seconds or mines needed) for one defense against one enemy, accounting for regeneration."""
    r = m["r"] if isinstance(m["r"], dict) else {}; reason_why = a["reason_why"]
    if a.get("fire_damage"): s = hit_damage({"fire": BURN_RATE * reason_why}, r) * BURN_RATES
    else: s = hit_damage({t: v * reason_why for t, v in a["d"].items()}, r)
    if a.get("single_use"): return s, math.ceil(m["hit_points"] / s) if s > 0 else None
    if not a.get("fire_damage"): s *= a["action_pace"]
    net_amount = s - m["heal"]
    return s, m["hit_points"] / net_amount if net_amount > 0 else None


num = lambda v: f"{v:.0f}" if v >= 10 else f"{v:.1f}"
name_text = lambda a: a["weapon"] + (f" with {a['round_of_ammo']}" if a.get("round_of_ammo") else "")


def attackers(enemy_attacks):
    """Which enemies destroyed entities in the last 20 minutes, most first."""
    return Counter(q[3] for q in enemy_attacks or [] if len(q) > 3 and q[3])


def table_text(d, enemy_attacks):
    """The full lookup: defenses, enemies, and how long each defense takes to kill each enemy."""
    A = [a for a in d["weapons"] if isinstance(a.get("d"), dict) or a.get("fire_damage")]; si = [a for a in A if a["ok"]]; no = [a for a in A if not a["ok"]]; owner_of = attackers(enemy_attacks)
    l = [f"Enemy evolution: {d['evo']:.0%}. It rises with pollution, with time and with every nest destroyed, and bigger enemies appear as it does. All numbers below already count the damage and speed upgrades researched so far; call this again after new research.", "Your defences:"]
    for n, q in d["def"].items():
        if not q["ok"]: continue
        t = [f"{q['hit_points']:g} health"] + ([f"range {q['inserter_reach']:g}" + (f" (nothing closer than {q['min_value']:g})" if q.get("min_value") else "")] if q.get("inserter_reach") else [])
        for a in si:
            if a["weapon"] == n:
                t.append("burns everything in its flames, " + num(BURN_RATE * BURN_RATES * a["reason_why"]) + " fire damage per second to each, in many small hits" if a.get("fire_damage") else ("" if not a.get("round_of_ammo") else f"{a['round_of_ammo']}: ") + " + ".join(f"{num(v * a['reason_why'])} {k}" for k, v in a["d"].items()) + (" damage to everything around when it goes off, once" if a.get("single_use") else f" damage per shot, {num(a['action_pace'])} shots per second"))
        l.append(f"- {n}: " + ", ".join(t) + f"; {d['placed_entities'].get(n, 0)} placed.")
    if no: l.append("Not unlocked yet: " + ", ".join(name_text(a) for a in no) + ".")
    sort_order = {"unit": 0, "turret": 1, "unit-spawner": 2}; M = sorted(d["bad_ones"], key=lambda m: (sort_order[m["entity_kind"]], m["n"].split("-", 1)[-1], m["hit_points"]))
    l.append("Enemies, and the time ONE of each defence needs to kill one of them after its armour and healing (for land mines, how many mines):")
    for m in M:
        r = m["r"] if isinstance(m["r"], dict) else {}
        arm = [f"{k} " + " and ".join(([f"-{v[0]:g} per hit"] if v[0] else []) + ([f"-{v[1]:.0%}"] if v[1] else [])) for k, v in r.items() if v[0] or v[1]]
        g = {k: v * (m.get("reason_why") or 1) for k, v in m["d"].items()} if isinstance(m["d"], dict) else {}
        t = [f"{m['hit_points']:g} health"] + ([f"heals {num(m['heal'])}/s"] if m["heal"] >= .5 else []) + ["armour: " + ", ".join(arm) if arm else "no armour"] + ([f"hits for {' + '.join(f'{num(v)} {k}' for k, v in g.items())}{f" every {m['each_of']:.1f} s" if m['entity_kind'] == 'unit' else ' per spit'} at range {m['inserter_reach']:g}"] if g else []) + ([f"{num(m['speed_now'])} tiles/s"] if m.get("speed_now") else [])
        f = []
        for a in si:
            s, k = versus(a, m)
            f.append(f"{name_text(a)} " + ("never, it heals faster" if k is None else f"{k} mine{'s' * (k != 1)}" if a.get("single_use") else "under 0.1 s" if k < .1 else f"{k:.1f} s" if k < 100 else f"{k / 60:.0f} min"))
        l.append(f"- {m['n']}" + (f" [destroyed {owner_of[m['n']]} of your pieces in the last 20 minutes]" if owner_of.get(m["n"]) else "") + ": " + ", ".join(t) + ". Killed by: " + "; ".join(f) + ".")
    return "\n".join(l)


def ammo_items(d, stock):
    """Ammo remaining in turrets and stock, how much is fired, and how long it lasts at that rate."""
    n = d["placed_entities"].get("gun-turret", 0)
    if not n: return ""
    B = sorted({a["round_of_ammo"] for a in d["weapons"] if a["weapon"] == "gun-turret"}); found_ones = {b: stock[b] for b in B if stock.get(b)}; dic = lambda q: q if isinstance(q, dict) else {}; g = dic(d.get("items_consumed")); h = dic(d.get("completed_tasks")); is_inside, few_items = d.get("is_inside", 0), d.get("few_items", 0); u = sum(g.values())
    t = f"Ammunition: your {n} gun turrets hold {is_inside} magazines" + (f", and {few_items} of them have fewer than 3 left" if few_items else "") + "; in stock: " + (", ".join(f"{k} {b}" for b, k in found_ones.items()) or "none") + ". "
    if u < .05: return t + "They have fired almost nothing in the last hour."
    lasts_for = lambda m: f"{m / 60:.1f} h" if m >= 120 else f"{m:.0f} min"
    return t + f"In the last hour they fired {num(u)} a minute ({', '.join(f'{num(v)} {b}' for b, v in g.items())}) and you made {', '.join(f'{num(v)} {b}' for b, v in h.items()) or 'none'} a minute. At that pace what is inside lasts {lasts_for(is_inside / u)}" + (f", and with the stock {lasts_for((is_inside + sum(found_ones.values())) / u)}" if found_ones else "") + "; the ones attacked most run out long before. Turrets do not take magazines from the stock by themselves: feed loads them."


def summary_text(d, enemy_attacks, build_locations):
    """One status line: how much the enemies have evolved, who attacks, what defenses are in place, and where they keep coming back. Sites: [(construction, attacks, entities)]."""
    owner_of = attackers(enemy_attacks); t = [f"Enemies: evolution {d['evo']:.0%}"]
    if owner_of: t.append("your pieces were destroyed in the last 20 minutes by " + ", ".join(f"{n} {k}" for k, n in owner_of.most_common(5)))
    c = ", ".join(f"{n} {k}" for k, n in sorted(d["load_amount"].items(), key=lambda q: -q[1])) if isinstance(d["load_amount"], dict) else ""
    t.append("unlocked defences placed: " + (", ".join(f"{n} {d['placed_entities'].get(n, 0)}" + (f" ({c})" if n == "gun-turret" and c else "") for n in DEFENSES if d["def"].get(n, {}).get("ok")) or "none unlocked"))
    if build_locations: t.append("attacked again and again in the last 3 hours: " + ", ".join(f"{n} {k} times, {p} pieces lost" for n, k, p in build_locations[:6]))
    return "; ".join(t) + ". combat_stats gives the health, armour and damage of each defence and enemy with your upgrades."
