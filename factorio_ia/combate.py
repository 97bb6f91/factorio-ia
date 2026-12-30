"""Cuánto daño hace cada defensa a cada enemigo ahora mismo, con las mejoras investigadas, y qué ha atacado a la base. Todo sale de los datos del juego."""
import math
from collections import Counter

QUEMA, QUEMAS = 2, 130      # un lanzallamas quema a cada enemigo dentro de las llamas unas 130 veces por segundo, 2 de daño cada una y sin mejoras: medido en el juego contra bichos, nidos y gusanos
DEFENSAS = ("gun-turret", "laser-turret", "flamethrower-turret", "land-mine", "stone-wall")
DATOS = '''local f=game.forces.player local s=game.surfaces.nauvis local fe=game.forces.enemy local o={evo=fe.get_evolution_factor(s),armas={},def={},malos={},puestas={},carga={}}
 local function dano(q,d) if type(q)=="table" then if q.type=="damage" and q.damage then d[q.damage.type]=(d[q.damage.type] or 0)+q.damage.amount elseif q.type~="create-fire" then for k,z in pairs(q) do if k=="source_effects" then for _,y in pairs(z) do if y.type~="damage" then dano(y,d) end end else dano(z,d) end end end end return d end
 local function busca(q,k) if type(q)=="table" then if q[k] then return q[k] end for _,z in pairs(q) do local r=busca(z,k) if r then return r end end end end
 local function mod(c) local ok,v=pcall(f.get_ammo_damage_modifier,c) return ok and v or 0 end local function vel(c) local ok,v=pcall(f.get_gun_speed_modifier,c) return ok and v or 0 end local function tor(c) local ok,v=pcall(f.get_turret_attack_modifier,c) return ok and v or 0 end
 local function abierta(n) if f.recipes[n] and f.recipes[n].enabled then return true end return false end
 for _,n in pairs{"gun-turret","laser-turret","flamethrower-turret","land-mine","stone-wall","tank"} do local e=prototypes.entity[n] if e then local a=e.attack_parameters o.def[n]={vida=e.get_max_health(),alcance=a and a.range,minimo=a and a.min_range,ok=abierta(n)} o.puestas[n]=s.count_entities_filtered{name=n,force=f} end end
 local g=prototypes.entity["gun-turret"] if g then local a=g.attack_parameters for n,i in pairs(prototypes.get_item_filtered{{filter="type",type="ammo"}}) do if i.ammo_category and i.ammo_category.name=="bullet" then o.armas[#o.armas+1]={arma="gun-turret",bala=n,ok=abierta(n),d=dano(i.get_ammo_type("turret").action,{}),por=(a.damage_modifier or 1)*(1+mod("bullet"))*(1+tor("gun-turret")),ritmo=60/a.cooldown*(1+vel("bullet"))} end end end
 local l=prototypes.entity["laser-turret"] if l then local a=l.attack_parameters local b=busca(a.ammo_type,"beam") local h=b and prototypes.entity[b] if h then local du=busca(a.ammo_type,"duration") or 1 o.armas[#o.armas+1]={arma="laser-turret",ok=abierta("laser-turret"),d=dano(h.attack_result,{}),por=(a.damage_modifier or 1)*(1+mod("laser"))*(1+tor("laser-turret")),ritmo=60/a.cooldown*(1+vel("laser"))*math.max(1,math.ceil(du/h.damage_interval)-1)} end end
 if prototypes.entity["flamethrower-turret"] then o.armas[#o.armas+1]={arma="flamethrower-turret",ok=abierta("flamethrower-turret"),fuego=true,por=(1+mod("flamethrower"))*(1+tor("flamethrower-turret"))} end
 local m=prototypes.entity["land-mine"] if m then o.armas[#o.armas+1]={arma="land-mine",ok=abierta("land-mine"),una=true,d=dano(m.attack_result,{}),por=1+mod("landmine")} end
 local t=prototypes.item["tank-cannon"] if t then for _,n in pairs{"cannon-shell","explosive-cannon-shell"} do local i=prototypes.item[n] local p=i and busca(i.get_ammo_type("vehicle").action,"projectile") local h=p and prototypes.entity[p] if h then local d=dano(h.attack_result,{}) pcall(function() dano(h.final_attack_result,d) end) o.armas[#o.armas+1]={arma="tank",bala=n,ok=abierta("tank") and abierta(n),d=d,por=1+mod("cannon-shell"),ritmo=60/t.attack_parameters.cooldown*(1+vel("cannon-shell"))} end end end
 for _,ty in pairs{"unit","turret","unit-spawner"} do for n,e in pairs(prototypes.get_entity_filtered{{filter="type",type=ty}}) do if e.get_max_health()>0 and (ty~="turret" or n:find("worm")) then local a=e.attack_parameters local d,ac={},nil if a and a.ammo_type then d=dano(a.ammo_type.action,{}) local st=busca(a.ammo_type.action,"stream") local h=st and prototypes.entity[st] if h then pcall(function() dano(h.initial_action,d) end) ac=true end end
  local r={} for k,v in pairs(e.resistances or {}) do r[k]={v.decrease,v.percent} end o.malos[#o.malos+1]={n=n,tipo=ty,vida=e.get_max_health(),cura=(e.healing_per_tick or 0)*60,r=r,vel=e.speed and e.speed*60,alcance=a and a.range,d=d,por=a and (a.damage_modifier or 1),cada=a and a.cooldown/60} end end end
 for _,e in pairs(s.find_entities_filtered{name="gun-turret",force=f}) do local c=e.get_inventory(defines.inventory.turret_ammo).get_contents()[1] local k=c and c.name or "empty" o.carga[k]=(o.carga[k] or 0)+1 local n=0 for _,q in pairs(e.get_inventory(defines.inventory.turret_ammo).get_contents()) do n=n+q.count end o.dentro=(o.dentro or 0)+n if n<3 then o.pocas=(o.pocas or 0)+1 end end
 local z=f.get_item_production_statistics(s) local function rit(n,c) return z.get_flow_count{name=n,category=c,precision_index=defines.flow_precision_index.one_hour,count=false}*60/math.max(1,math.min(60,game.tick/3600)) end o.gasto,o.hechas={},{}
 for n,i in pairs(prototypes.get_item_filtered{{filter="type",type="ammo"}}) do if i.ammo_category and i.ammo_category.name=="bullet" then local g=rit(n,"output") if g>0 then for _,r in pairs(prototypes.get_recipe_filtered{{filter="has-ingredient-item",elem_filters={{filter="name",name=n}}}}) do local a,p,m=0 for _,x in pairs(r.ingredients) do if x.name==n then a=x.amount end end p=r.products[1] m=p and p.type=="item" and p.name~=n and (p.amount or 1) if m and a>0 and not r.name:find("recycling") then g=g-rit(p.name,"input")*a/m end end if g>.005 then o.gasto[n]=g end end local h=rit(n,"input") if h>.05 then o.hechas[n]=h end end end
 rcon.print(helpers.table_to_json(o))'''


def golpe(d, r):
    """Lo que queda de un golpe {tipo: daño} después de la armadura, como lo cuenta el juego: primero lo que resta y luego el porcentaje."""
    s = 0
    for t, v in d.items():
        menos, pct = r.get(t) or (0, 0); x = v - menos
        if menos > 0 and x < 1: x = 1 / (menos - v + 2)
        s += x * (1 - pct)
    return s


def contra(a, m):
    """(daño por segundo o por mina, segundos o minas que hacen falta) de una sola defensa contra un enemigo, contando que se cura solo."""
    r = m["r"] if isinstance(m["r"], dict) else {}; por = a["por"]
    if a.get("fuego"): s = golpe({"fire": QUEMA * por}, r) * QUEMAS
    else: s = golpe({t: v * por for t, v in a["d"].items()}, r)
    if a.get("una"): return s, math.ceil(m["vida"] / s) if s > 0 else None
    if not a.get("fuego"): s *= a["ritmo"]
    neto = s - m["cura"]
    return s, m["vida"] / neto if neto > 0 else None


num = lambda v: f"{v:.0f}" if v >= 10 else f"{v:.1f}"
nombre = lambda a: a["arma"] + (f" with {a['bala']}" if a.get("bala") else "")


def atacantes(ataques):
    """Quién ha destruido piezas en los últimos 20 minutos, de más a menos."""
    return Counter(q[3] for q in ataques or [] if len(q) > 3 and q[3])


def tabla(d, ataques):
    """La consulta entera: defensas, enemigos y cuánto tarda cada una en matar a cada uno."""
    A = [a for a in d["armas"] if isinstance(a.get("d"), dict) or a.get("fuego")]; si = [a for a in A if a["ok"]]; no = [a for a in A if not a["ok"]]; quien = atacantes(ataques)
    l = [f"Enemy evolution: {d['evo']:.0%}. It rises with pollution, with time and with every nest destroyed, and bigger enemies appear as it does. All numbers below already count the damage and speed upgrades researched so far; call this again after new research.", "Your defences:"]
    for n, q in d["def"].items():
        if not q["ok"]: continue
        t = [f"{q['vida']:g} health"] + ([f"range {q['alcance']:g}" + (f" (nothing closer than {q['minimo']:g})" if q.get("minimo") else "")] if q.get("alcance") else [])
        for a in si:
            if a["arma"] == n:
                t.append("burns everything in its flames, " + num(QUEMA * QUEMAS * a["por"]) + " fire damage per second to each, in many small hits" if a.get("fuego") else ("" if not a.get("bala") else f"{a['bala']}: ") + " + ".join(f"{num(v * a['por'])} {k}" for k, v in a["d"].items()) + (" damage to everything around when it goes off, once" if a.get("una") else f" damage per shot, {num(a['ritmo'])} shots per second"))
        l.append(f"- {n}: " + ", ".join(t) + f"; {d['puestas'].get(n, 0)} placed.")
    if no: l.append("Not unlocked yet: " + ", ".join(nombre(a) for a in no) + ".")
    orden = {"unit": 0, "turret": 1, "unit-spawner": 2}; M = sorted(d["malos"], key=lambda m: (orden[m["tipo"]], m["n"].split("-", 1)[-1], m["vida"]))
    l.append("Enemies, and the time ONE of each defence needs to kill one of them after its armour and healing (for land mines, how many mines):")
    for m in M:
        r = m["r"] if isinstance(m["r"], dict) else {}
        arm = [f"{k} " + " and ".join(([f"-{v[0]:g} per hit"] if v[0] else []) + ([f"-{v[1]:.0%}"] if v[1] else [])) for k, v in r.items() if v[0] or v[1]]
        g = {k: v * (m.get("por") or 1) for k, v in m["d"].items()} if isinstance(m["d"], dict) else {}
        t = [f"{m['vida']:g} health"] + ([f"heals {num(m['cura'])}/s"] if m["cura"] >= .5 else []) + ["armour: " + ", ".join(arm) if arm else "no armour"] + ([f"hits for {' + '.join(f'{num(v)} {k}' for k, v in g.items())}{f" every {m['cada']:.1f} s" if m['tipo'] == 'unit' else ' per spit'} at range {m['alcance']:g}"] if g else []) + ([f"{num(m['vel'])} tiles/s"] if m.get("vel") else [])
        f = []
        for a in si:
            s, k = contra(a, m)
            f.append(f"{nombre(a)} " + ("never, it heals faster" if k is None else f"{k} mine{'s' * (k != 1)}" if a.get("una") else "under 0.1 s" if k < .1 else f"{k:.1f} s" if k < 100 else f"{k / 60:.0f} min"))
        l.append(f"- {m['n']}" + (f" [destroyed {quien[m['n']]} of your pieces in the last 20 minutes]" if quien.get(m["n"]) else "") + ": " + ", ".join(t) + ". Killed by: " + "; ".join(f) + ".")
    return "\n".join(l)


def municion(d, stock):
    """Cuánta munición queda en las torretas y en el almacén, cuánta se dispara y cuánto dura a ese paso."""
    n = d["puestas"].get("gun-turret", 0)
    if not n: return ""
    B = sorted({a["bala"] for a in d["armas"] if a["arma"] == "gun-turret"}); hay = {b: stock[b] for b in B if stock.get(b)}; dic = lambda q: q if isinstance(q, dict) else {}; g = dic(d.get("gasto")); h = dic(d.get("hechas")); dentro, pocas = d.get("dentro", 0), d.get("pocas", 0); u = sum(g.values())
    t = f"Ammunition: your {n} gun turrets hold {dentro} magazines" + (f", and {pocas} of them have fewer than 3 left" if pocas else "") + "; in stock: " + (", ".join(f"{k} {b}" for b, k in hay.items()) or "none") + ". "
    if u < .05: return t + "They have fired almost nothing in the last hour."
    dura = lambda m: f"{m / 60:.1f} h" if m >= 120 else f"{m:.0f} min"
    return t + f"In the last hour they fired {num(u)} a minute ({', '.join(f'{num(v)} {b}' for b, v in g.items())}) and you made {', '.join(f'{num(v)} {b}' for b, v in h.items()) or 'none'} a minute. At that pace what is inside lasts {dura(dentro / u)}" + (f", and with the stock {dura((dentro + sum(hay.values())) / u)}" if hay else "") + "; the ones attacked most run out long before. Turrets do not take magazines from the stock by themselves: feed loads them."


def resumen(d, ataques, sitios):
    """Una línea para el estado: cuánto han crecido, quién ataca, qué hay puesto y dónde vuelven una y otra vez. sitios: [(construcción, ataques, piezas)]."""
    quien = atacantes(ataques); t = [f"Enemies: evolution {d['evo']:.0%}"]
    if quien: t.append("your pieces were destroyed in the last 20 minutes by " + ", ".join(f"{n} {k}" for k, n in quien.most_common(5)))
    c = ", ".join(f"{n} {k}" for k, n in sorted(d["carga"].items(), key=lambda q: -q[1])) if isinstance(d["carga"], dict) else ""
    t.append("unlocked defences placed: " + (", ".join(f"{n} {d['puestas'].get(n, 0)}" + (f" ({c})" if n == "gun-turret" and c else "") for n in DEFENSAS if d["def"].get(n, {}).get("ok")) or "none unlocked"))
    if sitios: t.append("attacked again and again in the last 3 hours: " + ", ".join(f"{n} {k} times, {p} pieces lost" for n, k, p in sitios[:6]))
    return "; ".join(t) + ". combat_stats gives the health, armour and damage of each defence and enemy with your upgrades."
