"""Executes each AI action in the save copy and reports the result back to the AI."""
import difflib, json, math, re, time
from collections import Counter
from . import config
from .lookup import ItemLookup
from .toolbox import Toolset
from .sandbox import lua_text
from .world import World, DoesNotFit, CannotDo, HANDCRAFT_LIMIT, BuildArea, is_field, is_flamethrower
from . import combat, ore_deposits
from .sandbox import CONVEYOR_BELTS, MACHINES, compile_plan
from .terrain import TerrainMap

GAME_STATUS = '''local f=game.forces.player local s=game.surfaces.nauvis local P=defines.flow_precision_index.ten_minutes local n={} for k,v in pairs(defines.entity_status) do n[v]=k end local o={}
 local function shortfall(x) return (x:gsub("%-science%-pack","")) end
 o.game_hour=string.format("%.1f",game.tick/216000) o.inv=f.current_research and {shortfall(f.current_research.name),math.floor(100*f.research_progress)} o.pending_queue={} for _,t in pairs(f.research_queue) do o.pending_queue[#o.pending_queue+1]=t.name end
 o.tec={} o.make_items={} for _,t in pairs(f.technologies) do if t.enabled and not t.researched then local ok=true for _,r in pairs(t.prerequisites) do if not r.researched then ok=false end end if ok then local g=t.prototype.research_trigger if g then local q=g.item or g.entity or g.fluid or g.entities if type(q)=="table" then if q.name then q=q.name elseif q[1] then local u={} for _,x in ipairs(q) do u[#u+1]=type(x)=="table" and x.name or tostring(x) end q=table.concat(u,"/") end end o.make_items[#o.make_items+1]=t.name.." ("..g.type.." "..(g.count or 1).." "..tostring(q or "?")..")" else local c={} for _,i in pairs(t.research_unit_ingredients) do c[#c+1]=shortfall(i.name) end table.sort(c) local k=table.concat(c,"+") o.tec[k]=o.tec[k] or {} table.insert(o.tec[k],t.name.." x"..t.research_unit_count) end end end end
 o.spend={} for _,t in pairs(f.research_queue) do for _,i in pairs(t.research_unit_ingredients) do o.spend[shortfall(i.name)]=1 end end
 o.upper_cap=0 local ct=f.current_research if ct then for _,e in pairs(s.find_entities_filtered{force=f,type="lab"}) do o.upper_cap=o.upper_cap+e.prototype.get_researching_speed(e.quality)*(1+(e.speed_bonus or 0))*3600/ct.research_unit_energy end end
 o.plan={} for k,t in pairs(f.research_queue) do local c={} for _,i in pairs(t.research_unit_ingredients) do c[shortfall(i.name)]=i.amount end o.plan[k]={t.name,t.research_unit_count*(1-(k==1 and f.research_progress or t.saved_progress or 0)),t.research_unit_energy/3600,c} end
 o.speed_now=0 o.found_ones={} local function aggregate(i,c) if i:find("science%-pack$") then local k=shortfall(i) o.found_ones[k]=(o.found_ones[k] or 0)+c end end
 for _,e in pairs(s.find_entities_filtered{force=f,type="lab"}) do o.speed_now=o.speed_now+e.prototype.get_researching_speed(e.quality)*(1+(e.speed_bonus or 0)) for _,i in pairs(e.get_inventory(defines.inventory.lab_input).get_contents()) do aggregate(i.name,i.count) end end
 for _,e in pairs(s.find_entities_filtered{force=f,type={"transport-belt","underground-belt","splitter"}}) do for l=1,e.get_max_transport_line_index() do for _,i in pairs(e.get_transport_line(l).get_contents()) do aggregate(i.name,i.count) end end end
 for _,e in pairs(s.find_entities_filtered{force=f,type={"container","logistic-container"}}) do for _,i in pairs(e.get_inventory(defines.inventory.chest).get_contents()) do aggregate(i.name,i.count) end end
 o.labs={} o.packs={} o.entity_groups={} for _,e in pairs(s.find_entities_filtered{force=f,type="lab"}) do local k=n[e.status] local c,already_now={},{} for _,i in pairs(e.get_inventory(defines.inventory.lab_input).get_contents()) do c[#c+1]=shortfall(i.name) already_now[i.name]=true end if f.current_research and (e.status==defines.entity_status.working or e.status==defines.entity_status.low_power) then for _,i in pairs(f.current_research.research_unit_ingredients) do if not already_now[i.name] then c[#c+1]=shortfall(i.name) end end end o.entity_groups[#o.entity_groups+1]={e.prototype.get_researching_speed(e.quality)*(1+(e.speed_bonus or 0)),c,k} o.labs[k]=(o.labs[k] or 0)+1 for _,i in pairs(c) do o.packs[i]=(o.packs[i] or 0)+1 end end
 local st=f.get_item_production_statistics(s) o.material_flow={} local vis={} for k in pairs(st.input_counts) do vis[k]=1 end for k in pairs(st.output_counts) do vis[k]=1 end for k in pairs(vis) do local a=st.get_flow_count{name=k,category="input",precision_index=P} local b=st.get_flow_count{name=k,category="output",precision_index=P} if a>=.5 or b>=.5 then o.material_flow[#o.material_flow+1]={k,math.floor(a+.5),math.floor(b+.5)} end end table.sort(o.material_flow,function(a,b) return a[2]+a[3]>b[2]+b[3] end)
 local r={} for _,e in pairs(s.find_entities_filtered{force=f,type={"assembling-machine","furnace"}}) do local q=e.get_recipe() or (e.type=="furnace" and e.previous_recipe and e.previous_recipe.name) q=q and prototypes.recipe[q.name or q] if q then local k=q.name r[k]=r[k] or {n=0,w=0,missing_now=0,fill_up=0,request_action={}} r[k].n=r[k].n+1 local z=n[e.status] if z=="working" then r[k].w=r[k].w+1 elseif z=="full_output" then r[k].fill_up=r[k].fill_up+1 else r[k].missing_now=r[k].missing_now+1 if z=="no_fuel" then r[k].request_action.fuel=1 elseif z=="no_power" then r[k].request_action.power=1 end for _,i in pairs(q.ingredients) do local h=i.type=="fluid" and e.get_fluid_count(i.name) or e.get_item_count(i.name) if h<i.amount then r[k].request_action[i.name]=1 end end end end end o.machine_box=r
 local g=s.find_entities_filtered{force=f,type="generator"} local cap=0 for _,e in pairs(g) do local ok,x=pcall(function() return e.prototype.get_max_power_output(e.quality)*60/1e6 end) x=ok and x or .9 local z=n[e.status] if z=="no_input_fluid" or z=="no_fuel" or z=="not_plugged_in_electric_network" then o.unpowered_capacity=(o.unpowered_capacity or 0)+x else cap=cap+x end end o.cap=cap o.sol=0 for _,e in pairs(s.find_entities_filtered{force=f,type="solar-panel"}) do local ok,x=pcall(function() return e.prototype.get_max_energy_production(e.quality)*60/1e6 end) o.sol=o.sol+(ok and x or .06) end o.acc=0 o.accumulator_capacity=0 for _,e in pairs(s.find_entities_filtered{force=f,type="accumulator"}) do if e.electric_network_id then o.acc=o.acc+e.energy/1e6 local ok,b=pcall(function() return e.electric_buffer_size end) o.accumulator_capacity=o.accumulator_capacity+(ok and b or 5e6)/1e6 end end local rail_network={} for _,q in pairs{g,s.find_entities_filtered{force=f,type="solar-panel"}} do for _,e in pairs(q) do if e.electric_network_id then rail_network[e.electric_network_id]=1 end end end for _,e in pairs(s.find_entities_filtered{force=f,type="electric-pole"}) do local id=e.electric_network_id if id and rail_network[id]==1 then rail_network[id]=2 local z=e.electric_network_statistics local b=0 for k in pairs(z.output_counts) do b=b+z.get_flow_count{name=k,category="output",precision_index=defines.flow_precision_index.one_minute} end o.mw=(o.mw or 0)+b*60/1e6 end end
 o.ore_items={} local d=0 for _,e in pairs(s.find_entities_filtered{force=f,type="mining-drill"}) do local t=e.mining_target if t then local m=o.ore_items[t.name] or {0} m[1]=m[1]+1 o.ore_items[t.name]=m else d=d+1 end end o.dry_sites=d
 rcon.print(helpers.table_to_json(o))'''
INSIDE = '''local n={} for k,v in pairs(defines.entity_status) do n[v]=k end local r={} for _,e in pairs(game.surfaces.nauvis.find_entities_filtered{force="player",type={"assembling-machine","furnace","mining-drill","generator","boiler","lab"},area={{%d,%d},{%d,%d}}}) do local another_one=false for _,p in pairs{%s} do if math.abs(p[1]-e.position.x)<1 and math.abs(p[2]-e.position.y)<1 then another_one=true end end if not another_one then local q=(e.type=="assembling-machine" or e.type=="furnace") and (e.get_recipe() or (e.type=="furnace" and e.previous_recipe and e.previous_recipe.name)) local k=q and (q.name or q) or (e.type=="furnace" and "idle furnace" or e.name) if type(k)~="string" then k=k.name end local z=r[k] or {n=0,w=0,fill_up=0,completed_work=0,other_items={},missing_now={}} r[k]=z z.n=z.n+1 local s=n[e.status]
 if q then local c=1 local p=prototypes.recipe[k] if p and p.main_product then c=p.main_product.amount or 1 elseif p and #p.products==1 then c=p.products[1].amount or 1 end z.completed_work=z.completed_work+e.products_finished*c end
 if s=="working" or s=="normal" or s=="low_power" then z.w=z.w+1 elseif s=="full_output" or s=="waiting_for_space_in_destination" or s=="not_plugged_in_electric_network_x" then z.fill_up=z.fill_up+1 else z.other_items[s]=(z.other_items[s] or 0)+1 local p=q and prototypes.recipe[k] if p then for _,i in pairs(p.ingredients) do local h=i.type=="fluid" and e.get_fluid_count(i.name) or e.get_item_count(i.name) if h<i.amount then z.missing_now[i.name]=(z.missing_now[i.name] or 0)+1 end end end end end end rcon.print(helpers.table_to_json(r))'''
INSIDE_SOLAR_FIELD = '''local s,n=game.surfaces.nauvis,{} for k,v in pairs(defines.entity_status) do n[v]=k end local r={} for _,q in pairs(helpers.json_to_table(%s)) do local e=s.find_entity(q[1],{q[2],q[3]}) if e then local z=r[q[1]] or {n=0,w=0,fill_up=0,completed_work=0,other_items={},missing_now={}} r[q[1]]=z z.n=z.n+1 local st=n[e.status] or "" if e.electric_network_id and (e.type=="solar-panel" or st=="fully_charged" or st=="charging" or st=="discharging" or st=="normal" or st=="working" or st=="low_power" or st=="no_power") then z.w=z.w+1 else st=st~="" and st or "not_plugged_in_electric_network" z.other_items[st]=(z.other_items[st] or 0)+1 end end end rcon.print(helpers.table_to_json(r))'''
d_ = lambda x: x if isinstance(x, dict) else {}
l_ = lambda x: x if isinstance(x, list) else []

FORECAST = 60       # minutes of research that must be lined up at the end
STATUS_LIMIT = 7500   # maximum characters in a status report; some MCP clients truncate longer output
MAX_LIMIT = 8500      # hard limit for a status report: above it, MCP truncates what the AI can see
TEST = 15          # game minutes a build must keep working before it passes verification
class GameSession:
    ini = None          # what the labs were researching when first checked
    def __init__(self):
        p = config.port_number("game_rcon"); self.C = ItemLookup(p); self.T = TerrainMap(p); self.W = World(self.C, self.T); self.W._run_for = lambda *a, **k: self.run_for(*a, **k); new_entry = self.W.mod("begin").get("new_entry")
        self.H = Toolset(self.C); self.H.conveyor_belts = self.affordable_belts; self.speed_now = config.lee()["game"]["speed"]; self.notified = False; self.build_site = None; self.pause_seconds()
        if new_entry: self.run_for(.05)          # explored terrain takes a moment to appear
    def pause_seconds(self): self.W.L("game.tick_paused=true rcon.print(1)")

    # --- observations
    @staticmethod
    def _is_solar(f): return f["site_kind"] == "power" and (bool(f.get("solar")) or any(p[0] == "solar-panel" for p in f.get("components", ())))
    def is_inside(self):
        """{factory: {recipe: how many are working, how many are full, what they lack, and how much they have made}}"""
        def foreign_entities(n, c):      # machines from an adjacent construction are not part of this one
            return [q[1:3] for k, g in self.W.F.items() if k != n for q in g.get("components", ()) if c[0] - 3 < q[1] < c[2] + 3 and c[1] - 3 < q[2] < c[3] + 3 and not re.search("belt|pole|inserter|pipe|splitter|rail|chest", q[0])]
        def uno(n, f):
            if f.get("silo") or f["site_kind"] == "wall" or is_flamethrower(f) or is_field(f): return {}
            if self._is_solar(f):
                P = [p[:3] for p in f.get("components", ()) if p[0] in ("solar-panel", "accumulator")]
                return d_(self.W.J(INSIDE_SOLAR_FIELD % lua_text(P))) if P else {}
            return d_(self.W.J(INSIDE % (*f["area_box"], ",".join(f"{{{x},{y}}}" for x, y in foreign_entities(n, f["area_box"])))))
        return {n: uno(n, f) for n, f in self.W.F.items()}
    @staticmethod
    def mining_pace(f, D):
        """Current output capacity of a mine, counting drills or pumpjacks still standing with resources under them."""
        placed_objects = sum("mining-drill" in p[0] or p[0] == "pumpjack" or (bool(f["goes_out"]) and f["goes_out"]["entity_kind"] == "pipe" and p[0] != "pump" and not any(z in p[0] for z in ("pipe", "pole", "belt", "splitter", "rail", "chest", "wall", "gate"))) for p in f["components"]); active_entities = sum(m["n"] - d_(m["other_items"]).get("no_minable_resources", 0) for m in D.values())
        return round(f["per_minute"] * min(1, active_entities / placed_objects)) if placed_objects else f["per_minute"]
    def _recipe_for(self, f, D=()):
        """The recipe the factory uses for its output. If several are possible, use the one set on its machines."""
        if f.get("refinery_unit"): return "advanced-oil-processing"
        r = self.C.craft_recipe(f["item"]) or f["item"]
        return r if not len(D) or r in D or f["item"] in D else next((k for k in getattr(self.C, "craft_recipes", lambda i: ())(f["item"]) if k in D), r)
    @staticmethod
    def _craft_wait(k, v, closed_entries):
        flu = {"heavy-oil-cracking": "heavy-oil", "light-oil-cracking": "light-oil"}.get(k)
        return bool(flu and flu in closed_entries and d_(v["other_items"]) and set(d_(v["other_items"])) <= {"fluid_ingredient_shortage", "no_ingredients"} and set(d_(v["missing_now"])) <= {flu})
    def failures(self, is_inside=None, refs=None, rocket_silos=None):
        """Our constructions that are not working, and why."""
        is_inside = is_inside or self.is_inside(); r = {}; broken_entities = self.W.fallen_pieces(); downed_site_risk = self.W.downed_site_danger(broken_entities) if broken_entities and hasattr(self.W, "downed_site_danger") else {}; cutoffs = self.W.no_belt(); on_their_own = Counter(q[4] for q in self.W.no_pole()); long_ones = self.W.long_pipes() if hasattr(self.W, "long_pipes") else {}
        round_of_ammo = None; stopped_ones = {}
        for n, f in self.W.F.items():
            if is_field(f):
                k = self.W.active_mines(n)
                if f['per_minute'] and 2 * k <= f['per_minute']: r[n] = self.W.mines_text(n, k)
                continue
            if f["site_kind"] == "wall":
                if n in broken_entities: r[n] = f"{len(broken_entities[n])} pieces missing" + (f" within range of {downed_site_risk[n][2]}" if n in downed_site_risk else "; repair puts them back")
                continue
            if is_flamethrower(f):
                q = self.W.turret_entities(n); text_body, missing_now = self.W.fuel_status(f, q)
                issues = [f"{len(broken_entities[n])} pieces missing" + (f" within range of {downed_site_risk[n][2]}" if n in downed_site_risk else "; repair puts them back")] if n in broken_entities else []
                if missing_now: issues.append(long_ones.get(n, text_body))
                if issues: r[n] = ". ".join(issues)
                continue
            D = is_inside[n]; fal = [i for i in self.W.input_ports(f) if i not in f["connected_items"]]
            laser = f["site_kind"] == "defence" and f["item"] == "laser-turret"
            without_power = self.W.turret_entities(n)["without_power"] if laser else 0
            for i in [i for i in fal if self.W.supply_input(n, i)]: fal.remove(i); f["connected_items"].append(i)      # older versions recorded this incorrectly in saves
            # neighboring power poles count: if its machines are working and all have power, it is connected
            if "power" not in f["connected_items"] and f["site_kind"] in ("factory", "mine", "labs") and any(m["w"] or m["fill_up"] for m in D.values()) and not any(d_(m["other_items"]).get("no_power") for m in D.values()) and not self.W.without_power(n): f["connected_items"].append("power"); self.W.save_game()
            if f.get("refinery_unit") and fal and (m_r := D.get("advanced-oil-processing")) and (m_r["w"] or m_r["fill_up"]):
                for i in list(fal): fal.remove(i); f["connected_items"].append(i)
                self.W.save_game()
            if n in broken_entities:
                piece_text = ", ".join(f"{k} {i}" for i, k in Counter(e["name"] for e in broken_entities[n]).most_common())
                if n in downed_site_risk: d, ra, nom = downed_site_risk[n][:3]; k_ = self._on_fire(downed_site_risk[n], broken_entities[n]); r[n] = f"enemies destroyed {piece_text} of it, {k_}inside range of an enemy nest or worm ({nom} {d:.0f} tiles away{f', range {ra:.0f} plus a margin of 2.5' if ra else ''}): repair will not rebuild {'those' if k_ else 'them'} in its fire (use clear_nests near {n}, or dismantle {n})"
                else: r[n] = f"{'enemies' if any(e.get('enemy_unit') for e in broken_entities[n]) else 'something, not enemies,'} destroyed {piece_text} of it: repair puts them back"
                if without_power: r[n] += f". {without_power} of its standing laser turrets get no electricity"
                continue
            if f.get("silo"):
                q = rocket_silos[n] if rocket_silos is not None else self.W.silo_status(n)
                if "sections" not in q: r[n] = "the rocket silo is missing"
                elif not q["silo_rocket"]:
                    if q["without_power"] or self.W.without_power(n): r[n] = "it has no power at the silo or its inserters"
                    elif q["stopped_state"] and q.get("missing_items"): r[n] = "missing " + ", ".join(sorted(q["missing_items"]))
                if n not in r and n in cutoffs: r[n] = f"{len(cutoffs[n])} belts are missing from its input lines: use repair"
                continue
            if f["site_kind"] in ("factory", "mine", "power", "labs") and (not D or self._is_solar(f) and "solar-panel" not in D):
                if self._is_solar(f): r[n] = "it has no solar panels left, and repair does not know them: dismantle it, which returns its poles" + (" and accumulators" if "accumulator" in D else "") + ", and build it again if you need it"
                else: r[n] = "it has no machines left" + (", and there is no ore left under them: dismantle it and place a mine elsewhere" if n in (getattr(self.W, "exhausted_sites", None) or {}) else f", and repair does not know them: dismantle it, which returns its {'pipes' if f['goes_out'] and f['goes_out']['entity_kind'] == 'pipe' else 'belts'} and poles, and build it again if you need it")
                continue
            if laser:
                if without_power: r[n] = f"{without_power} of its laser turrets get no electricity"
            elif "power" not in f["connected_items"]: r[n] = "it is not connected to the base power network" if self._is_solar(f) else "it has no power"
            elif fal and not (f["site_kind"] == "power" and any(m["w"] for m in D.values())): r[n] = "not connected: " + ", ".join(fal)
            elif any(p[0] == "pump" for p in f.get("components", ())) and (zb := self.W.without_power(n, {"pump"})):
                r[n] = f"{len(zb)} pump{'s' * (len(zb) != 1)} of its pipeline, around ({zb[0][0]:.0f},{zb[0][1]:.0f}), {'have' if len(zb) != 1 else 'has'} no electricity: " + (f"use power on {n} again, it puts the missing poles" if on_their_own[n] else f"use power on {n} again, or check the poles along the line")
            elif n in long_ones: r[n] = long_ones[n]
            elif f["site_kind"] == "factory":
                m = D.get(self._recipe_for(f, D)) or D.get(f["item"])
                if not m or not m["completed_work"]:      # if power is missing, report that in the power line below
                    if not any(d_(q["other_items"]).get("no_power") for q in D.values()): r[n] = f"it has made no {f['item']} yet"
                elif m and not m["w"] and not m["fill_up"]: 
                    q = self._root_shortage(f, D, d_(m["missing_now"])); inside_ = [i for i in d_(m["missing_now"]) if i not in q]
                    if q: stopped_ones[n] = q; r[n] = f"it is stopped now: too little {' and '.join(q)} reaches it" + (f", so it cannot make its own {', '.join(inside_)}" if inside_ else "")
                    else: r[n] = f"it is stopped now: {', '.join(d_(m['other_items'])) or 'not working'}" + (f" (missing {', '.join(d_(m['missing_now']))})" if d_(m["missing_now"]) else "")
                elif f.get("refinery_unit") and not m["w"] and m["fill_up"]:
                    er = (refs.get(n) if refs is not None else None) or self.W.refinery_status(n); tq = d_(er.get("tanks_used"))
                    g_amt, g_cap = tq.get("petroleum-gas", [0, 25000]); low = [k for k in ("heavy-oil", "light-oil") if k in tq and tq[k][0] < 8000]
                    if g_amt >= .9 * (g_cap or 25000) and low:
                        r[n] = f"petroleum-gas tank is full so the refineries stopped while {' and '.join(low)} is running low: petroleum-gas needs somewhere to go (plastic-bar, sulfur, or solid-fuel)"
            elif f["site_kind"] == "defence":
                if (q := self.W.turret_entities(n))["empty_entries"]:
                    if round_of_ammo is None:
                        stock = self.W.mod("craft_materials") or {}; round_of_ammo = "uranium-rounds-magazine" if stock.get("uranium-rounds-magazine") else self.W.ammo_items(stock, 1)
                    r[n] = f"{q['empty_entries']} of its turrets are almost out of ammunition: feed {round_of_ammo} to {n}, or to \"turrets\", which loads all of them at once"
            elif f["site_kind"] == "train":
                if (m := self.W.check_train(n)[1]): r[n] = m
                elif (z := self.W.without_power(n)): r[n] = f"{len(z)} of its arms, around ({z[0][0]:.0f},{z[0][1]:.0f}), get no electricity"
            elif f["site_kind"] in ("mine", "power", "labs") and D and not any(m["w"] or m["fill_up"] for m in D.values()):
                r[n] = "its labs have nothing to research: queue a technology with research" if {k for m in D.values() for k in d_(m["other_items"])} == {"no_research_in_progress"} else "none of its machines works: " + ", ".join({k for m in D.values() for k in d_(m["other_items"])})
            if n not in r and (z := cutoffs.get(n)): r[n] = f"{len(z)} belts of its lines are gone, around ({z[0]['x']:.0f},{z[0]['y']:.0f}), so what comes after them gets nothing (broken before anyone was watching, or removed by the player). " + ("Use repair to put them back" if any("dir" in e for e in z) else "Dismantle it and build it again")
            if n not in r and f["site_kind"] in ("factory", "power") and (k := sum(d_(m["other_items"]).get("no_fuel", 0) for m in D.values())) * 2 >= sum(m["n"] for m in D.values() if d_(m["other_items"]).get("no_fuel")) > 0:
                r[n] = f"{k} of its machines have no fuel: " + ("too little coal reaches it, so give it more coal (another coal mine, or feed it by hand meanwhile)" if "coal" in f["connected_items"] else "connect coal to it or feed it by hand")
            if n not in r and "power" in f["connected_items"] and (k := max(on_their_own[n], sum(d_(m["other_items"]).get("no_power", 0) for m in D.values()))): r[n] = f"{k} of its machines and arms have no electricity: " + (f"use power on {n} again, it puts the missing poles" if on_their_own[n] else "the poles are there, but the network gives none")
            if f["site_kind"] == "labs" and D and any("missing_science_packs" in d_(m["other_items"]) for m in D.values()):
                r[n] = f"{sum(d_(m['other_items']).get('missing_science_packs', 0) for m in D.values())} of its labs lack a science" + "".join(f". {i}{q}" for i in f["connected_items"] if i.endswith("science-pack") and not (q := self.W._arrive(i, n)).startswith(", and all"))
        full_ones = {k for k, D in is_inside.items() if self.W.F[k]["site_kind"] == "factory" and (m := D.get(self._recipe_for(self.W.F[k], D)) or D.get(self.W.F[k]["item"])) and m["fill_up"] and not m["w"]} if stopped_ones else ()
        for n, q in stopped_ones.items():
            other_options = [i for m in is_inside[n].values() if not m["w"] for i in d_(m["missing_now"]) if i in self.W.input_ports(self.W.F[n]) and i not in q]; r[n] += (f". It also lacks {', '.join(dict.fromkeys(other_options))}" if other_options else "")
            cap_pipe_end = self.W.jams(n, q) if hasattr(self.W, "jams") else []; dirty_one = self.W.item_remnants(n) if hasattr(self.W, "item_remnants") else []
            if cap_pipe_end: r[n] = f"it is stopped now: its {cap_pipe_end[0][0]} belt is blocked by {', '.join(cap_pipe_end[0][2])}, which it does not use and nothing takes off" + (f"; they get in at {cap_pipe_end[0][3][0]['x']:.0f},{cap_pipe_end[0][3][0]['y']:.0f}" if cap_pipe_end[0][3] else "") + ". Use repair: it takes them off the belt" + (" and cuts the leak" if cap_pipe_end[0][3] else "") + (f". It also lacks {', '.join(dict.fromkeys(other_options))}" if other_options else "")
            else: r[n] += "".join(self._where_from(n, i, r, full_ones) for i in q[:3])
            if dirty_one: r[n] += f". Its {dirty_one[0]['wants_item']} pipe holds {dirty_one[0]['found_ones']}, which keeps the {dirty_one[0]['wants_item']} out" + (": use repair, which flushes it" if dirty_one[0]["low_amount"] else "")
        return r
    def _root_shortage(self, f, D, missing_now):
        """Traces a factory shortage through its internal production to the external inputs that are missing."""
        ent = set(self.W.input_ports(f)); R = getattr(self.C, "d", {}).get("craft_recipes", {}); pile, seen_entries, q = list(missing_now), set(), []
        while pile:
            i = pile.pop(0)
            if i in seen_entries: continue
            seen_entries.add(i)
            if i in ent: q.append(i); continue
            for k, m in D.items():
                if k == i or i in (R.get(k) or {}).get("p", ()): pile += list(d_(m["missing_now"])) + (["coal"] if "coal" in ent and d_(m["other_items"]).get("no_fuel") else [])
        return q
    def power_margin(self, d, q):
        """Power headroom: peak demand over the last hour versus nighttime generation, with a warning before it runs short."""
        peak = max(q["peak"], d.get("mw", 0)); sol = d.get("sol") or 0; covers_area = min(1, (d.get("accumulator_capacity") or 0) / (70 * sol)) if sol else 0; cap = d["cap"] + .7 * sol * covers_area      # 70 MJ of accumulator storage per MW of solar panels covers the night
        if peak < .05: return ""
        is_night = "" if not sol else " on average, with solar panels and accumulators" if covers_area > .5 else " at night, without the solar panels"; t = f" Peak of the last hour: {peak:.1f} MW, so {max(cap - peak, 0):.1f} MW are free{is_night}."
        if q["all_contents"] > cap + d.get("sol", 0): t += f" If everything built worked at the same time it would ask for {q['all_contents']:.0f} MW: what is stopped now will need more when it starts."
        if q["underfed"]: return t + f" PROBLEM: there is not enough electricity now and {q['underfed']} machines and arms work slowly: build another power plant."
        return t + (f" WARNING: that is {100 * pick / cap:.0f} % of what the plants give{is_night}: build another power plant before adding more machines." if (pick := min(peak, cap)) > .85 * cap else "")
    def _supply_silo(self, n):
        """Which construction sends each ingredient to the silo, if any."""
        wrong_ones = self.failures(); t = []
        for i in sorted({v for e in self.W.F[n].get("goes_in") or () for v in e["sides"].values()}):
            t.append(q[2:] if (q := self._where_from(n, i, wrong_ones)) else f"Its {i} comes from a belt of the base that is not one of your constructions" if i in self.W.F[n]["connected_items"] else f"Nothing sends it {i} yet: use connect")
        return "\n  " + ". ".join(t) + "." if t else ""
    PLACED_BY = {"lab": "labs", "electric-mining-drill": "mine", "boiler": "power_plant", "steam-engine": "power_plant", "offshore-pump": "power_plant", "rocket-silo": "silo", **{f"assembling-machine-{n}": "build" for n in (1, 2, 3)}}
    def _from_plates(self, i):
        """The cost of one recipe batch in plates and raw materials, including intermediates. None if it cannot be made by hand."""
        D = self.C.d; total, surplus_items = Counter(), Counter()
        def lower_value(x, n, tier_level):
            r = self.C.craft_recipe(x); R = D["craft_recipes"].get(r or "")
            if tier_level and (not R or x in D["raw_materials"] or "smelting" in R["cat"]): total[x] += n; return True
            if tier_level > 9 or not R or "crafting" not in R["cat"] or any(g in D["fluid_items"] for g in (*R["e"], *R["p"])): return False
            already_now = min(n, surplus_items[x]); surplus_items[x] -= already_now; n -= already_now
            if n <= 0: return True
            v = math.ceil(n / R["p"][x] - 1e-9); surplus_items[x] += v * R["p"][x] - n
            return all(lower_value(a, v * q, tier_level + 1) for a, q in R["e"].items())
        R = D["craft_recipes"].get(self.C.craft_recipe(i) or "")
        return (R["p"][i], dict(total)) if R and i in R["p"] and lower_value(i, R["p"][i], 0) else None
    def _total_cost(self, text_body):
        """inspect shows a single recipe step. Adding intermediates from memory leads to gathering too much."""
        i = self.C.id(text_body)
        if not i: return ""
        t = ""; c = self._from_plates(i)
        if c:
            sal, tot = c; R = self.C.d["craft_recipes"][self.C.craft_recipe(i)]
            if set(R["e"]) != set(tot): t += f"\nAll its parts included, {sal:g} {i} take{'s' if sal == 1 else ''} {', '.join(f'{n:g} {x}' for x, n in tot.items())}; craft makes the parts on the way."
            if R["ok"]:
                missing_now = self.W.item_counts({i: sal}, smelt_materials=True)[3]
                t += f"\nBy hand right now: " + (f"for {sal:g} you are missing {', '.join(f'{n} {x}' for x, n in missing_now.items())}." if missing_now else f"your stock is enough for {sal:g} or more.")
        if i in self.PLACED_BY: t += f"\nThe {self.PLACED_BY[i]} action puts it on the map and makes by itself the parts that are missing: no need to craft it before."
        return t
    def _in_your_base(self, text_body):
        """Who makes and consumes this material in the base, without checking each construction separately."""
        try: i = self.item(text_body)
        except CannotDo: return ""
        F = self.W.F; do_work = [n for n, f in F.items() if f["site_kind"] in ("factory", "mine", "train") and (f.get("item") == i or i in (f.get("output_ports") or {}))]
        consume_items = [n for n, f in F.items() if n not in do_work and i in (f.get("connected_items") or ())]
        if not do_work and not consume_items: return "\nNone of your constructions makes it or takes it."
        wrong_ones = self.failures()
        def item_list(L): return ", ".join(n + (f" ({F[n]['item']})" if F[n].get("item") not in (None, i) else "") + (" STOPPED" if n in wrong_ones else "") for n in L[:12]) + (f" and {len(L) - 12} more" if len(L) > 12 else "")
        request_action = [n for n, m in wrong_ones.items() if n in consume_items and i in m]
        return f"\nIn your base: made by {item_list(do_work) or 'none of your constructions'}; taken by {item_list(consume_items) or 'none of your constructions'}." + (f" Short of it now: {', '.join(request_action[:12])}." if request_action else "")
    def _where_from(self, n, i, wrong_ones, full_ones=()):
        """Who supplies that factory input and how they are doing, to tell whether the supplier needs repairs or more capacity."""
        L = [k for k, g in self.W.F.items() if n in (g.get("destination_site"), *g.get("graph_branches", ())) and (g["item"] == i or i in (g.get("output_ports") or {}))]
        if not L and i in self.C.d["fluid_items"] and hasattr(self.W, "send_fluid"): L = self.W.send_fluid(n, i)
        if not L: return ""
        t = []
        for k in L[:3]:
            g = self.W.F[k]; other_options = {z for z in (g.get("destination_site"), *g.get("graph_branches", ())) if z and z != n and z in self.W.F}
            t.append(k + (" (it has a problem of its own)" if k in wrong_ones else " (its output is full: it makes enough and nothing takes it, so the belt between them does not flow)" if k in full_ones else f" (it works, planned for {g['per_minute']:g}/min" + (f", and {len(other_options)} more construction{'s' * (len(other_options) != 1)} take{'s' * (len(other_options) == 1)} from it" if other_options else "") + ")" if g["item"] == i and g.get("per_minute") else " (it works)"))
        return f". Its {i} comes from {', '.join(t)}" + (f" and {len(L) - 3} more" if len(L) > 3 else "")
    @staticmethod
    def machine_entities(ents):
        """How many machines of each type a layout uses. Furnaces are counted without recipes because they have none set."""
        return Counter(f"{e['name']} for {e['recipe']}" if e.get("recipe") else e["name"] for e in ents if e.get("recipe") or "furnace" in e["name"])
    @staticmethod
    def stock_forecast(d):
        """Research queue forecast: (text for the AI, issues, minutes of research)."""
        P = l_(d.get("plan")); speed_now = d.get("speed_now") or 0
        if not P: return "", ["the research queue is empty, so the labs do nothing"], 0
        if not speed_now: return "", [], 0
        completed_work = {a.replace("-science-pack", ""): b for a, b, _ in l_(d["material_flow"]) if a.endswith("-science-pack")}; found_ones = d_(d.get("found_ones")); t = 0; request_action = Counter(); before_state = {}; stop_game = None; layout_rows = []; few_entries = {}; G = d.get("entity_groups")
        tot = sum(d_(d.get("labs")).values()); packs = d.get("packs"); w = d_(d.get("labs")).get("working", 0); has_item = lambda k: d_(packs).get(k, 0) if packs is not None else tot          # labs that currently have that science pack
        for n, u, e, c in P:
            k0 = min(c, key=has_item, default=None); n0 = has_item(k0) if k0 else tot; f0 = n0 / tot if tot else 0          # only labs with all required science packs at once can do research
            if isinstance(G, list): B = [q for q in G if set(c) <= set(l_(q[1]))]; n0 = len(B); f0 = sum(q[0] for q in B) / speed_now
            m = u * e / speed_now / (f0 or 1)
            if tot and d_(d.get("labs")).get("no_power", 0) == tot and not stop_game: stop_game = (n, True, "no lab has electricity", "until they get power")
            if not n0 and tot and not stop_game: stop_game = (n, not layout_rows)      # research stops here: no lab has every required pack
            if n0 < tot and k0 not in few_entries: few_entries[k0] = (n, t, n0)
            t0, t = t, t + m; request_action.update({k: u * v for k, v in c.items()}); layout_rows.append(f"{n} {m:.0f} min ({', '.join(f'{u * v:.0f} {k}' for k, v in c.items())}" + (f"; {f'ONLY {n0} of {tot} labs have' if n0 else 'NO lab has'} {k0 if n0 == has_item(k0) else 'all its sciences together'} now, {'the others cannot work on it' if n0 else f'and the {w} that work now are using up the last packs they took: they stop unless more arrive; this is the time once all labs have them' if w and not layout_rows else 'so it does not advance; this is the time once all labs have them'}" if n0 < tot else "") + ")")
            for k in c:
                if k not in before_state and request_action[k] > found_ones.get(k, 0) + completed_work.get(k, 0) * t: before_state[k] = (n, t0)      # when it starts, not when it finishes
        s = "Forecast of the queue at the full speed of the labs you have that hold its sciences (each technology spends a different time per pack): " + "; ".join(layout_rows) + (f". Total {t:.0f} min, then research stops unless you queue more." if not stop_game else f". Total unknown: {stop_game[2] if len(stop_game) > 2 else f'no lab holds all the sciences of {stop_game[0]} together'} now, so research " + ((f"stops when the {w} labs that still work use up their last packs" if w else "is stopped") if stop_game[1] else f"stops when it gets to {stop_game[0]}") + f", {stop_game[3] if len(stop_game) > 3 else 'until those sciences reach the same labs'} (it would then take {t:.0f} min).") + "\nPacks for the whole queue: " + "; ".join(f"{k} needs {v:.0f}, there are {found_ones.get(k, 0)} on belts, in chests and in labs, made {completed_work.get(k, 0)}/min" + (f" -> NOT ENOUGH, it slows down or stops at {before_state[k][0]}" if k in before_state else "") for k, v in request_action.items()) + "."
        wrong_ones = [f"the research queue lasts only {t:.0f} minutes, then the labs stop: queue more technologies"] if t < FORECAST and not stop_game else []
        # a science pack holding up research that starts within the forecast
        wrong_ones += [f"{k} science is not enough for {n} ({found_ones.get(k, 0)} left, {completed_work.get(k, 0)}/min made), so the labs will slow down or stop there: make more of it, or queue first technologies that do not need it" for k, (n, m) in before_state.items() if m < FORECAST]
        sin = set(l_(d.get("no_room")))
        wrong_ones += [f"{f'only {q} of {tot} labs have' if q else 'no lab has'} {k} science, which {n} needs in about {m:.0f} min, so the other labs will stand still then: take {k} to more labs ({'their belts have both lanes busy with other sciences, so use labs to add labs with room or feed' if k in sin else 'connect a factory of yours that makes it, or feed'}), or queue first technologies that do not need it" for k, (n, m, q) in few_entries.items() if m < FORECAST and q < .8 * tot]
        return s, wrong_ones, t
    def _no_room(self, d, blocked_openings=None):
        """Science packs needed by queued research and missing from labs whose belts already have both lanes occupied."""
        tot = sum(d_(d.get("labs")).values()); packs = d_(d.get("packs")); r = []
        for k in d_(d.get("spend")):
            if packs.get(k, 0) >= tot: continue
            it = k + "-science-pack"; t = self.W._lab_belts(it); low_yield = [g for g in t["g"] or [] if g.get("sin")]
            con = {tuple(c) for q in self.W.F.values() for z in q.get("lanes_used", []) if z["item"] == it for c in z["c"]}
            unoccupied = [g for g in low_yield if g.get("entity_block") and not g.get("connection_opening") or g.get("has_item") or con & {tuple(c[:2]) for c in g["conveyor_belt"]} or self.W._lanes(g, it)]
            if low_yield and not unoccupied: r.append(k)
            if blocked_openings is not None:
                missing_now = {u for g in low_yield for u in l_(g.get("missing_items"))}
                available_space = {u for g in unoccupied for u in l_(g.get("missing_items"))}
                if 2 * len(missing_now - available_space) > tot: blocked_openings.append(k)
        return r
    @staticmethod
    def limit_value(d):
        """What is holding back research, with the numbers worked out. The model used to get lost piecing them together."""
        labs = d_(d.get("labs")); tot = sum(labs.values()); w = labs.get("working", 0); speed_now = d.get("speed_now") or 0; completed_work = {a: b for a, b, _ in l_(d["material_flow"])}; machine_box = d_(d.get("machine_box")); found_ones = d_(d.get("found_ones")); packs = d_(d.get("packs")); sin = set(l_(d.get("no_room"))); C = {}
        for i, (n, u, e, c) in enumerate(l_(d.get("plan"))):
            for k, v in d_(c).items():
                x = C.setdefault(k, [0, 0]); uso = v * speed_now / e if e else 0; x[0] = uso if not i else x[0]; x[1] = max(x[1], uso)
        def can_do(k):                              # count machines blocked by full outputs too: they start as soon as space opens up
            m = machine_box.get(k + "-science-pack"); h = completed_work.get(k + "-science-pack", 0); return h * (m["w"] + m["fill_up"]) / m["w"] if m and m["w"] and m["fill_up"] else h
        P = {k: can_do(k) for k in C}; already_now = [k for k in C if C[k][0]]; l = []
        undersupplied = [k for k in already_now if P[k] < .95 * C[k][0]]; missing_items = [k for k in already_now if packs.get(k, 0) < tot]
        s = "What limits research now: "; stopped_ones = {"no_power": "have no electricity", "low_power": "have too little electricity", "frozen": "are frozen", "disabled_by_control_behavior": "are switched off", "no_research_in_progress": "have nothing to research"}
        if (z := {k: v for k, v in labs.items() if k in stopped_ones and k != "low_power"}): s += " and ".join(f"{v} of {tot} labs {stopped_ones[k]}" for k, v in z.items()) + ": solve that first, science alone does not start them."
        elif w < tot and missing_items:
            s += f"{tot - w} of {tot} labs do not work, because " + " and ".join(f"only {packs.get(k, 0)} of them have {k} science" for k in missing_items) + ". "
            blocked_openings = [k for k in missing_items if k in sin]; unoccupied = [k for k in missing_items if k not in sin]; cl = [k for k in undersupplied if k not in sin]; ct = [k for k in undersupplied if k in sin]
            if blocked_openings:
                sections = [f"The belts of the labs that lack {', '.join(blocked_openings)} have both lanes busy with other sciences, so connect cannot bring it to them (use labs to add labs with their own belts, or feed them by hand)."]
                if ct: sections.append(f"Also, too little {', '.join(ct)} is made for all {tot} labs.")
                if cl: sections.append(f"Too little is made of {', '.join(cl)}: make more, and connect it to labs.")
                if (z := [k for k in unoccupied if k not in cl]): sections.append(f"Enough {' and '.join(z)} is made now, but it does not reach every lab yet: wait a few minutes, and if that does not change, connect it to the labs that lack it.")
                s += " ".join(sections)
            else: s += (f"Too little is made of {', '.join(undersupplied)}: make more, and connect it to labs." + (f" Enough {' and '.join(z)} is made now, but it does not reach every lab yet: wait a few minutes, and if that does not change, connect it to the labs that lack it." if (z := [k for k in missing_items if k not in undersupplied]) else "") if undersupplied else "Enough is made, so the problem is that it does not reach them: see the labs below, and connect it to the block of labs that lacks it.")
        elif w < tot: s += f"only {w} of {tot} labs work now."
        elif undersupplied: s += f"THE SCIENCE MADE. All {tot} labs work, but they use up more {', '.join(undersupplied)} than is made, and live on what was stored. Make more of it before adding labs."
        else:
            f = min((P[k] / C[k][0] for k in already_now), default=1); extra_ones = int(tot * f) - tot; f2 = min((P[k] / C[k][1] for k in C if C[k][1]), default=1); afterward = "" if f2 >= f * .95 else f" with the current technology, but later ones in the queue use more science per lab, and for them it is enough for only {int(tot * f2)} labs in all" if int(tot * f2) else " with the current technology, but almost none of a science that later ones in the queue need is made"
            s += f"THE LABS. All {tot} work, and enough science is made for them: more science alone changes nothing. " + (f"The science made is enough for about {extra_ones} more labs" + afterward + "." if extra_ones > 0 else "To go faster you need more labs and also more science, both.")
        if any(k in missing_items and (P[k] > 0 or k + "-science-pack" in l_(d.get("finished_science_packs"))) for k in l_(d.get("most_have_no_room"))):
            s += f" A new labs block with {min(tot, 20)} labs has a lane for every science, and dismantling the old groups returns their labs."
        l.append(s + " A science that no lab receives blocks every technology that needs it.")
        if C: l.append("Science per minute, each technology uses it at its own speed: " + "; ".join(f"{k}: {completed_work.get(k + '-science-pack', 0):.0f} made" + (f" (up to {P[k]:.0f} if there is room, some machines only wait for it)" if P[k] > completed_work.get(k + "-science-pack", 0) else "") + f", the current technology uses {a:.0f} with all labs working" + (f", a later one {b:.0f}" if b > a else "") for k, (a, b) in C.items()) + ".")
        return l
    @staticmethod
    def action_pace(d):
        """Current lab research: (speed, working labs, total labs)."""
        labs = d_(d.get("labs")); tot = sum(labs.values()); w = labs.get("working", 0); G = d.get("entity_groups"); return (sum(q[0] for q in G if q[2] == "working") if isinstance(G, list) else (d.get("speed_now") or 0) * w / tot if tot else 0, w, tot)
    def current_status(self):
        if not self.ini: self.W.instant()      # when a save is opened, machines may still show stale information
        self.C.refresh_lookup(); d = self.W.J(GAME_STATUS); self.ini = self.ini or self.action_pace(d); l = [f"Game time {d['game_hour']} h."]
        for n, f in self.W.F.items():
            if f.get("silo") and self.W.silo_status(n).get("ready_now"): l.append(f"ROCKET READY: the rocket of {n} is built and waiting. Use launch with factory {n}.")
        handcraft = self.W.mod("handcraft")
        if handcraft["elapsed_secs"] >= 120:
            long_ones = ", ".join(f"{i} {handcraft['completed_tasks'][i]:.0f}" for i, _ in Counter(handcraft["timings_list"]).most_common(4)); l.append(f"Hand crafting in the last hour: {handcraft['elapsed_secs'] / 60:.0f} min ({long_ones}).")
        if (n_t := self._finished_tasks()): l.append(n_t)
        l.append(f"Research: {d['inv'][0]} at {d['inv'][1]}%; queue: {', '.join(l_(d['pending_queue'])) or 'empty'}." if d.get("inv") else "Research: NOTHING is being researched; the queue is empty.")
        labs = d_(d["labs"]); tot = sum(labs.values()); l.append(f"Labs: {tot} ({', '.join(f'{v} {k}' for k, v in labs.items())}). Science packs inside them: {', '.join(f'{k} in {v} labs' for k, v in d_(d['packs']).items()) or 'none'}." if tot else f"Labs: none on the map{self._saved_labs()}; place them with the labs action.")
        if tot and d_(d.get("spend")):
            d["most_have_no_room"] = []; d["no_room"] = self._no_room(d, d["most_have_no_room"])
            if d["most_have_no_room"]: d["finished_science_packs"] = list(self.W._lab_science_packs()[0])
        if d.get("inv") and tot: l += self.limit_value(d)
        if d.get("inv"): l.append(f"Sciences that the queued research uses: {', '.join(d_(d['spend']))}.")
        if tot and (pre := self.stock_forecast(d)[0]): l += pre.split("\n")
        l.append("Technologies available now to research, grouped by the science packs they use up (x10 = 10 packs of each):"); l += [f"- use {k.replace('+', ' + ')} packs: {', '.join(v)}" for k, v in d_(d["tec"]).items()] or ["- none"]
        cf = self.C.d.get("with_fluid") or {}; d["make_items"] = [h + (" [no tool of yours can do this]" if h.startswith(tuple(f"{h.split(' (')[0]} (mine-entity {n} {o})" for o in cf for n in [h.split("mine-entity ")[-1].split(" ")[0]])) else "") for h in l_(d["make_items"])]      # mine cannot extract ores that require a fluid
        if l_(d["make_items"]): l.append("Technologies unlocked by doing something: " + ", ".join(d["make_items"]))
        l.append("Production (made / used per minute, average of the last 10 min, hand work included): " + ("; ".join(f"{a} {b}/{c}" for a, b, c in l_(d["material_flow"])[:38]) or "nothing"))
        l.append("Machines by recipe at this very moment, base and your factories together (working/total). Idle with enough made is good: they start again by themselves when somebody takes more: " + ("; ".join(f"{k} {v['w']}/{v['n']}" + (f" ({v['missing_now']} lack {', '.join(d_(v.get('request_action'))) or 'input'})" if v["missing_now"] else "") + (f" ({v['fill_up']} idle, enough made)" if v["fill_up"] else "") for k, v in sorted(d_(d["machine_box"]).items(), key=lambda q: -q[1]["n"])) or "none"))
        unpowered_capacity = f" Another {d['unpowered_capacity']:.1f} MW is built but gives nothing: its engines get no steam or are not connected." if d.get("unpowered_capacity") else ""
        mj = lambda v: f"{v:.0f}" if v >= 10 else f"{v:.1f}"
        sol = f" of steam, solar panels ({d['sol']:.1f} MW at midday, {d['sol'] * 0.7:.1f} MW average) and accumulators ({mj(d.get('acc', 0))}/{mj(d['accumulator_capacity'])} MJ)" if d.get("sol") and d.get("accumulator_capacity") else f" of steam, and solar panels that give {d['sol']:.1f} MW at midday and nothing at night" if d.get("sol") else f" of steam, and accumulators ({mj(d.get('acc', 0))}/{mj(d['accumulator_capacity'])} MJ)" if d.get("accumulator_capacity") else ""
        request_action = " Nothing asks for electricity now, which does not mean that the plants fail: they burn and give only what the machines use." if d.get("mw", 0) < .05 and d["cap"] and tot else ""
        spare_margin = self.power_margin(d, self.W.mod("lit_lamp")) if d["cap"] else ""
        l.append(f"Power: {d.get('mw', 0):.1f} MW used of {d['cap']:.1f} MW capacity{sol}.{unpowered_capacity}{request_action}{spare_margin} Drills on ore: {', '.join(f'{k} {v[0]}' for k, v in d_(d['ore_items']).items()) or 'none'}; {d['dry_sites']} drills with nothing left to mine.")
        M = sorted(d_(self.W.mod("craft_materials")).items(), key=lambda q: -q[1]); l.append(("Stock (chests, inventories, finished items piling up inside machines, and unconnected output belts): " if len(M) <= 40 else f"Stock (chests, inventories, finished items piling up inside machines, and unconnected output belts), the 40 largest of {len(M)} kinds: ") + (", ".join(f"{a} {b}" for a, b in M[:40]) or "empty"))
        if not d["cap"] and not unpowered_capacity and not d.get("sol"):                           # research needs power: list every issue so they can be handled together
            c = {"offshore-pump": 1, "boiler": 1, "steam-engine": 2, "burner-inserter": 1, "pipe": 4, "small-electric-pole": 12, "automation-science-pack": 10, "stone-furnace": 1, **({} if tot else {"lab": 1, "transport-belt": 40, "inserter": 1})}
            f = {i: -(-n * 5 // 4) for i, n in self.W.item_counts(c, smelt_materials=True, force_action=False, all_contents=True)[3].items() if n > 0}; f["coal"] = f.get("coal", 0) + 50
            open_entry_now = [q for i in ("offshore-pump", "lab") if not self.C.d["craft_recipes"].get(i, {}).get("ok") and (t := self.C.tec.get(i)) and (q := self.W.open_and_craft(t))]; open_entry_now = f" ({'; '.join(open_entry_now)})" if open_entry_now else ""
            l.append("There is no electricity yet, and labs need it. To start research by hand you need a power plant (power_plant with mw 1.8: one boiler, 2 steam engines, pump), " + ("" if tot else "a lab, ") + f"poles and 10 automation-science-pack. With what you have, still to gather for ALL of it, fuel included: about {', '.join(f'{n} {i}' for i, n in f.items())}. Gather each one in a single action, craft 1 more stone-furnace (the boiler takes one and you still need another to smelt), craft the plates in one go{open_entry_now}, then power_plant, labs, power for both, feed coal to the plant, craft and feed the packs, and research.")
        downed_site_risk = self.W.downed_site_danger(C) if (C := self.W.fallen_pieces()) else {}
        ene = self.W.J(combat.DATA_DIR); q_a = self.W.mod("fallen_pieces")
        if ene["evo"] >= .1 or l_(q_a.get("enemy_attacks")): l.append(combat.summary_text(ene, l_(q_a.get("enemy_attacks")), self.W.attacked_sites(l_(q_a.get("build_locations")))))
        if (q_b := combat.ammo_items(ene, d_(self.W.mod("craft_materials")))): l.append(q_b)
        chest_note = "repair will not rebuild pieces inside range of an enemy nest or worm: use clear_nests or dismantle them." if downed_site_risk and set(C) <= set(downed_site_risk) else "repair puts safe pieces back if you have the materials (it skips pieces inside enemy nest or worm range: use clear_nests), and defend puts turrets where a construction was attacked." if downed_site_risk else "repair puts everything back if you have the materials, and defend puts turrets where a construction was attacked."
        if C: l.append(f"{'ENEMIES HAVE' if any(e.get('enemy_unit') for L in C.values() for e in L) else 'SOMETHING, NOT ENEMIES, HAS'} DESTROYED {sum(map(len, C.values()))} of your pieces, now missing: " + "; ".join(f"{n or 'rest of the base'} {', '.join(f'{k} {i}' for i, k in Counter(e['name'] for e in L).most_common(4))}{f' and {z} more' if (z := len(L) - sum(k for _, k in Counter(e['name'] for e in L).most_common(4))) else ''}" for n, L in C.items()) + ". Each one is marked with a ghost that keeps its place. A cut pole or belt also stops what comes after it. " + chest_note)
        self._broken = set(C)
        if (G := getattr(self.W, "exhausted_sites", None)): l.append("Destroyed and NOT marked, because no ore is left under them: " + "; ".join(f"{n or 'rest of the base'} {', '.join(f'{k} {i}' for i, k in Counter(e['name'] for e in L).items())}" for n, L in G.items()) + ".")
        l.append(("Your constructions (their required power and inputs are connected, and nothing is stopped, unless their line says so):" if self.W.F else "Your constructions: none yet.") + self.partly_done()); D = self.is_inside(); load_amount = self._coal(); reserve_stock = self.W.reserves(); dry_ones = {n: sum(map(len, r.values())) for n, r in reserve_stock.items() if n and not any(a > 0 for L in r.values() for a, _, _ in L)}; refs = {n: self.W.refinery_status(n) for n, f in self.W.F.items() if f.get("refinery_unit")}; rocket_silos = {n: self.W.silo_status(n) for n, f in self.W.F.items() if f.get("silo")}; wrong_ones = {n: q for n, q in self.failures(D, refs, rocket_silos).items() if n not in dry_ones or n in C}; short_entries, partials, layout_rows, shortages = {}, {}, {}, {}
        def use_items(n):
            u = []
            while extra_ones := [k for k, q in self.W.F.items() if q.get("via") in (n, *u) and k not in u]: u += extra_ones
            return u
        for n, f in self.W.F.items():
            if is_field(f):
                layout_rows[n] = len(l); shortages[n] = f"{n} land mine field"
                l.append(f"- {n}: " + (f"PROBLEM: {wrong_ones[n]}" if n in wrong_ones else self.W.mines_text(n)) + ".")
                continue
            if f["site_kind"] == "wall":
                layout_rows[n] = len(l); shortages[n] = f"{n} wall around {f['destination_site']}"; l.append(f"- {n}: {self.W.wall_text(n, len(C.get(n, ())))}." + (f" Within range of {downed_site_risk[n][2]}." if n in downed_site_risk else ""))
                if n not in wrong_ones: short_entries[n] = shortages[n]
                continue
            if is_flamethrower(f):
                layout_rows[n] = len(l); shortages[n] = f"{n} flamethrower turrets"; q = self.W.turret_entities(n); fuel, _ = self.W.fuel_status(f, q); protect_site = f" that protect {f['destination_site']}" if f.get("destination_site") else ""
                l.append(f"- {n}: {f['per_minute']} flamethrower turrets{protect_site}, {q['n']} standing, {q['dead']} enemies killed. {wrong_ones.get(n, fuel)}.")
                if n not in wrong_ones: short_entries[n] = shortages[n]
                continue
            if n in rocket_silos:
                layout_rows[n] = len(l); shortages[n] = f"{n} rocket silo"
                l.append(f"- {n}: rocket silo {self.W.where_at(n)}, {self.W.silo_text(rocket_silos[n])}.")
                if n in wrong_ones: l.append(f"  PROBLEM: {wrong_ones[n]}.")
                continue
            c = f["connected_items"]; ent = self.W.input_ports(f); fal = [i for i in ent if i not in c]; location = self.W.where_at(n); u = use_items(n); via = f.get("via"); oil_well = f["site_kind"] == "mine" and f["goes_out"] and f["goes_out"]["entity_kind"] == "pipe"; fluid_pipe = bool(f["goes_out"] and f["goes_out"]["entity_kind"] == "pipe")
            np_ = sum(p[0] != "pump" and not any(z in p[0] for z in ("pipe", "pole", "belt", "splitter", "rail", "chest", "wall", "gate")) for p in f["components"]) if oil_well else 0
            is_solar_field = self._is_solar(f); np_s = sum(p[0] == "solar-panel" for p in f.get("components", ())) if is_solar_field else 0; na_s = sum(p[0] == "accumulator" for p in f.get("components", ())) if is_solar_field else 0
            is_refinery = bool(f.get("refinery_unit")); laser = f["site_kind"] == "defence" and f["item"] == "laser-turret"
            t = {"factory": f"advanced refinery ({f['refinery_unit']['R']} refineries with cracking): makes heavy-oil, light-oil and petroleum-gas (up to {f['per_minute']:g}/min gas)" if is_refinery else f"makes {f['item']}, planned for {f['per_minute']:g}/min", "mine": (f"{np_ or 1} pumpjack{'s' * (np_ != 1)} on {f['item']} wells, up to {self.mining_pace(f, D[n]):.0f}/min" if oil_well else f"mine of {f['item']}, up to {self.mining_pace(f, D[n]):.0f}/min") + (f" ({f['per_minute']:g}/min when it was placed)" if self.mining_pace(f, D[n]) < f['per_minute'] * .99 else ""), "radar": "radar", "blueprint": f"the player's blueprint \"{f.get('layout_blueprint')}\"", "power": f"solar power plant of {f['per_minute']:g} MW average ({np_s} solar panels, {f'{na_s} accumulators' if na_s else 'no accumulators'})" if is_solar_field else f"power plant of {f['per_minute']:g} MW", "junction": f"railway junction, {len(f.get('usa', ()))} of 4 arms in use", "train": f"train line of {f['item']} from {f.get('origin_point')}, up to {f['per_minute']:g}/min", "labs": f"{f['per_minute']} labs", "defence": f"{f['per_minute']} gun turrets" + (f" that protect {f['destination_site']}" if f.get("destination_site") else "")}[f["site_kind"]]
            layout_rows[n] = len(l); shortages[n] = shortfall = (f"{n} solar {f['per_minute']:g} MW" if is_solar_field else f"{n} refinery (heavy-oil, light-oil, petroleum-gas)" if is_refinery else f"{n} {f['item'] if f['site_kind'] in ('factory', 'mine', 'train') else f['site_kind']}{' ' + ('wells' if oil_well else f['site_kind']) if f['site_kind'] in ('mine', 'train') else ''}") + (f" {self.mining_pace(f, D[n]) if f['site_kind'] == 'mine' else f['per_minute']:.4g}/min" if f["goes_out"] else "") + (" to " + ", ".join([f["destination_site"], *f.get("graph_branches", ())]) if f.get("destination_site") and f["site_kind"] != "defence" else " to the labs" if "labs" in c else "") + (f" via {via}" if via else "") + (f" ({'pipe' if fluid_pipe else 'belt'} used by {', '.join(u)})" if u else "")
            if n in load_amount: t += load_amount[n]
            l.append(f"- {n}: {t}, {location}." + (f" {self.W.reserve_text(max(reserve_stock[n].values(), key=len))}." if f["site_kind"] == "mine" and n in reserve_stock and not (n in dry_ones and n not in wrong_ones) else "") + (" Power: NOT connected." if 'power' not in c else " Power: joined to the network, but no electricity arrives." if any(d_(m['other_items']).get('no_power') for m in D[n].values()) and not any(m['w'] for m in D[n].values()) else "") + (f" Connected inputs: {', '.join(i for i in ent if i in c) or 'none'}." if fal else f" Takes {', '.join(ent)}." if ent else "") + (f" NOT connected: {', '.join(fal)}." if fal else "")
                     + ("" if f["site_kind"] in ("power", "labs", "radar", "blueprint") else (" Output: goes to the labs" if "labs" in c else f" Output: goes to {f['destination_site']}{', and branches of its ' + ('pipe' if fluid_pipe else 'belt') + ' also feed ' + ', '.join(f['graph_branches']) if f.get('graph_branches') else ''}{f' (via {via})' if via else ''}" if f.get("destination_site") else " Output: not connected") + (f"; {', '.join(u)} also {'use' if len(u) > 1 else 'uses'} its {'pipe' if fluid_pipe else 'belt'}" if u else "") + "."))
            closed_set = set(l_((refs.get(n) or {}).get("closed_entries"))) if is_refinery else set()
            if is_refinery and (tq := d_((refs.get(n) or {}).get("tanks_used"))):
                l.append("  Tanks: " + ", ".join(f"{fl} {tq[fl][0]}/{tq[fl][1]} ({100 * tq[fl][0] // max(1, tq[fl][1])}%)" for fl in ("heavy-oil", "light-oil", "petroleum-gas") if fl in tq) + ".")
            idle_entity = n in wrong_ones or any(d_(v["other_items"]) and not self._craft_wait(k, v, closed_set) for k, v in D[n].items())
            new_one = f["site_kind"] == "factory" and not f.get("destination_site") and "labs" not in f["connected_items"]      # no output connected: show whether it already produces anything
            if D[n] and (idle_entity or new_one): l.append("  Inside: " + "; ".join(f"{k} {v['w']}/{v['n']} working" + (f", {v['fill_up']} idle, enough made" if v["fill_up"] else "") + (", waiting for pump (>10000)" if self._craft_wait(k, v, closed_set) else (", " + ", ".join(f"{b} {a}" for a, b in d_(v["other_items"]).items()) if d_(v["other_items"]) else "") + (" (missing: " + ", ".join(d_(v["missing_now"])) + ")" if d_(v["missing_now"]) else "")) + (f", {v['completed_work']} made so far" if v["completed_work"] else "") for k, v in D[n].items() if (d_(v["other_items"]) and not self._craft_wait(k, v, closed_set)) or n in wrong_ones or new_one) + ".")
            if f["site_kind"] == "junction": l[-1] = f"- {n}: {t}, {location}."; continue
            if f["site_kind"] == "defence":
                q = self.W.turret_entities(n); mun = "" if laser else f"{q['ammo_rounds']} magazines, "
                if laser: t = f"{f['per_minute']} laser turrets" + (f" that protect {f['destination_site']}" if f.get("destination_site") else ""); shortages[n] = shortfall = f"{n} laser turrets"
                l[-1] = f"- {n}: {t}, {location}. {q['n']} standing, {mun}{q['dead']} enemies killed."
            if f["site_kind"] == "radar": l[-1] += self.W.explore(n)
            if f["site_kind"] == "train": l.append(f"  Now: {self.W.check_train(n)[0]}.")
            if f.get("storage_chest"): l[-1] += " A chest beside its belt fills stock."
            unconnected_output = f["site_kind"] in ("factory", "mine", "train") and not (f.get("destination_site") or f.get("storage_chest")) and "labs" not in c
            completed_items = sum(v["completed_work"] for k, v in D[n].items() if k == self._recipe_for(f, D[n])); va = f"  It works, but nothing uses its output yet: connect it to something{'' if fluid_pipe else ' (or to stock, for a chest)'}, or dismantle it." if unconnected_output else f"  Works{f' ({completed_items} made so far)' if completed_items else ''}."
            if f["site_kind"] == "factory" and not unconnected_output and n not in wrong_ones and (m := D[n].get(self._recipe_for(f, D[n]))) and m["n"] and m["fill_up"] == m["n"]: va = f"  Idle now, because its output is full: it makes more only when {'the labs take' if 'labs' in c else 'something takes'} it" + (f" ({completed_items} made so far)" if completed_items else "") + "."
            if n in wrong_ones: l.append(f"  PROBLEM: {wrong_ones[n]}.")
            elif n in dry_ones: l.append(f"  Worked out: {self.W.reserve_text([[0, 0, 0]])[0].lower()}{self.W.reserve_text([[0, 0, 0]])[1:]}.")
            elif idle_entity:
                l.append(va)
                if not unconnected_output: partials[n] = shortfall + " (" + ", ".join(f"{k} {v['w']}/{v['n']} working: " + ", ".join(f"{b} {a}" for a, b in d_(v["other_items"]).items()) + (f" (missing {', '.join(d_(v['missing_now']))})" if d_(v["missing_now"]) else "") for k, v in D[n].items() if d_(v["other_items"]) and not self._craft_wait(k, v, closed_set)) + ")"
            else:
                l[-1] += va[1:]
                if not unconnected_output: short_entries[n] = shortfall
        fin = [*layout_rows.values(), len(l)][1:]; self.detail = {n: "\n".join(l[a:b]) for (n, a), b in zip(layout_rows.items(), fin)}
        ore_patches, other_options = self.W.free_ore_patches(True)
        if ore_patches: l.append("Free ore patches known in the explored map (no drills of yours on them): " + "; ".join(ore_patches) + ". mine uses the nearest one with room.")
        if (o_ := self.ore_items(reserve_stock, dry_ones)): l.append(o_)
        if other_options: l.append("Other free resources known in the explored map (mine places pumpjacks on fluid wells; no tool sets up fluid-mined ores, so the player has to set those up): " + "; ".join(other_options) + ".")
        segment_length = lambda: sum(map(len, l)) + len(l) > STATUS_LIMIT      # condense a large base section by section while keeping every issue visible: some clients limit how much text the AI can read
        ver = ' inspect with the name of one, for example "F1", shows all about it.'
        def change_setting(prefix_text, txt):
            if (i := next((i for i, q in enumerate(l) if q.startswith(prefix_text)), None)) is not None: l[i] = txt
        if segment_length() and self.W.F:
            is_outside, pending_queue = {i for (n, a), b in zip(layout_rows.items(), fin) if n in short_entries for i in range(a, b)}, []
            if sum(len(q) + 1 for i, q in enumerate(l) if i not in is_outside) + sum(map(len, short_entries.values())) > STATUS_LIMIT:
                for (n, a), b in zip(layout_rows.items(), fin):
                    if n in partials: is_outside |= set(range(a, b))
                if partials: pending_queue.append("These work, but not with all their machines: " + "; ".join(partials.values()) + "." + ("" if short_entries else ver))
                is_outside |= {i for (n, a), b in zip(layout_rows.items(), fin) if n in wrong_ones and (n in C or "power" not in self.W.F[n]["connected_items"]) for i in range(a, b) if l[i].startswith("  Inside: ")}      # if it is broken or unpowered, idle machines tell us nothing new
            is_outside |= {i for (n, a), b in zip(layout_rows.items(), fin) if n in dry_ones and n not in wrong_ones for i in range(a, b)}      # the ore line already lists them
            if short_entries: pending_queue.append("These others work, with everything connected and nothing stopped: " + "; ".join(short_entries.values()) + "." + ver)
            l = [q for i, q in enumerate(l) if i not in is_outside] + pending_queue
        if segment_length():
            M_ = {k: v for k, v in d_(d["machine_box"]).items() if v["missing_now"]}; change_setting("Machines by recipe", "Machines by recipe that lack something at this very moment, base and your factories together (working/total): " + ("; ".join(f"{k} {v['w']}/{v['n']} ({v['missing_now']} lack {', '.join(d_(v.get('request_action'))) or 'input'})" for k, v in M_.items()) or "none") + ". The other recipes lack nothing.")
        if segment_length() and C:
            T_ = Counter(e["name"] for L in C.values() for e in L); top = T_.most_common(6); extra_ones = sum(T_.values()) - sum(k for _, k in top); nc = sum(bool(k) for k in C); rb = [e["name"] for k, L in C.items() if not k for e in L]
            where_at = (f" in {nc} construction{'s' * (nc != 1)}" if nc else "") + (f"{' and' if nc else ' in'} the rest of the base ({', '.join(f'{k} {i}' for i, k in Counter(rb).most_common(3))})" if rb else "")
            change_setting(("ENEMIES HAVE DESTROYED", "SOMETHING, NOT ENEMIES, HAS DESTROYED"), f"{'ENEMIES HAVE' if any(e.get('enemy_unit') for L in C.values() for e in L) else 'SOMETHING, NOT ENEMIES, HAS'} DESTROYED {sum(T_.values())} of your pieces{where_at}, total missing: {', '.join(f'{k} {i}' for i, k in top)}{f' and {extra_ones} more' if extra_ones else ''}. Each one is marked with a ghost that keeps its place. A cut pole or belt also stops what comes after it. {chest_note}")
        folded = False
        def folds_poorly(belts_only, short_id=False):
            nonlocal folded
            i = 0
            while i < len(l):
                if l[i].startswith("- ") and (n := l[i][2:].split()[0].rstrip(":")) in wrong_ones and n not in rocket_silos and (not belts_only or n in C):
                    j = i + 1
                    while j < len(l) and l[j].startswith("  "): j += 1
                    et = n if short_id else shortages[n] + (" (no electricity)" if n in C and "power" in self.W.F[n]["connected_items"] and any(d_(v["other_items"]).get("no_power") for v in D[n].values()) and not any(v["w"] for v in D[n].values()) else "")
                    msg = (f"enemies destroyed {len(C[n])} piece{'s' * (len(C[n]) != 1)}, {self._on_fire(downed_site_risk[n], C[n])}inside range of {downed_site_risk[n][2]} ({downed_site_risk[n][0]:.0f} tiles away{f', range {downed_site_risk[n][1]:.0f} plus a margin of 2.5' if downed_site_risk[n][1] else ''}): repair skips {'those' if self._on_fire(downed_site_risk[n], C[n]) else 'it'} (use clear_nests or dismantle {n})" if n in downed_site_risk else f"{'enemies' if any(e.get('enemy_unit') for e in C[n]) else 'something, not enemies,'} destroyed {len(C[n])} piece{'s' * (len(C[n]) != 1)} (repair)") if n in C else wrong_ones[n]
                    l[i:j] = [f"- {et}: PROBLEM: {msg}."]; folded = True; i += 1
                else: i += 1
        if segment_length() and wrong_ones and C: folds_poorly(True)
        if segment_length() and wrong_ones: folds_poorly(False)
        if folded and not short_entries and not partials: l.append(ver.strip())
        if segment_length() and partials: change_setting("These work, but not with all their machines:", "These work, but not with all their machines: " + "; ".join(shortages[n] for n in partials) + "." + ("" if short_entries else ver))
        if segment_length() and short_entries: change_setting("These others work, with everything connected and nothing stopped:", "These others work, with everything connected and nothing stopped: " + "; ".join(f"{n} {'solar' if self._is_solar(self.W.F[n]) else self.W.F[n]['item'] if self.W.F[n]['site_kind'] in ('factory', 'mine', 'train') else self.W.F[n]['site_kind']}" for n in short_entries) + "." + ver)
        if segment_length() and len(ore_patches) > 6: change_setting("Free ore patches known", "Free ore patches known in the explored map (no drills of yours on them): " + "; ".join(ore_patches[:6]) + f"; and {len(ore_patches) - 6} more. mine uses the nearest one with room.")
        if segment_length() and len(other_options) > 4: change_setting("Other free resources known", "Other free resources known in the explored map (mine places pumpjacks on fluid wells; no tool sets up fluid-mined ores, so the player has to set those up): " + "; ".join(other_options[:4]) + f"; and {len(other_options) - 4} more.")
        if segment_length() and len(l_(d["material_flow"])) > 15: change_setting("Production ", f"Production (made / used per minute, average of the last 10 min, hand work included), top 15 of {len(l_(d['material_flow']))}: " + "; ".join(f"{a} {b}/{c}" for a, b, c in l_(d["material_flow"])[:15]))
        if segment_length() and len(M) > 15: change_setting("Stock", f"Stock (chests, inventories, finished items piling up inside machines, and unconnected output belts), the 15 largest of {len(M)} kinds: " + ", ".join(f"{a} {b}" for a, b in M[:15]))
        if segment_length() and d_(d["tec"]):
            for k, v in d_(d["tec"]).items():
                if len(v) > 4: change_setting(f"- {k}: ", f"- {k}: {', '.join(v[:4])} and {len(v) - 4} more")
        if segment_length() and short_entries: change_setting("These others work, with everything connected and nothing stopped:", "These others work, with everything connected and nothing stopped: " + ", ".join(short_entries) + "." + ver)
        if segment_length() and wrong_ones: folds_poorly(False, True)
        def group_items(ids, txt):
            owner_of = set(ids); idx = [i for i, q in enumerate(l) if q.startswith("- ") and ": " in q and q[2:q.index(": ")] in owner_of]
            if len(idx) < 2: return
            l[idx[0]] = txt
            for i in reversed(idx[1:]): del l[i]
        if segment_length() and wrong_ones and C:
            en_c = [n for n in wrong_ones if n not in rocket_silos and n in C and n not in downed_site_risk and any(e.get("enemy_unit") for e in C[n])]
            if len(en_c) > 1: group_items(en_c, "- Enemies destroyed pieces of these, and repair puts them back: " + ", ".join(f"{n} {len(C[n])}" for n in en_c) + ".")
        if segment_length() and wrong_ones and C:
            ot_c = [n for n in wrong_ones if n not in rocket_silos and n in C and n not in downed_site_risk and not any(e.get("enemy_unit") for e in C[n])]
            if len(ot_c) > 1: group_items(ot_c, "- Something, not enemies, destroyed pieces of these, and repair puts them back: " + ", ".join(f"{n} {len(C[n])}" for n in ot_c) + ".")
        if segment_length() and wrong_ones and downed_site_risk:
            pe_c = [n for n in wrong_ones if n not in rocket_silos and n in downed_site_risk]
            if len(pe_c) > 1: group_items(pe_c, "- Enemies destroyed pieces of these, inside range of an enemy nest or worm, so repair skips them (use clear_nests or dismantle): " + ", ".join(f"{n} {len(C[n])}" for n in pe_c) + ".")
        if segment_length() and wrong_ones:
            gr = {}
            for n in wrong_ones:
                if n not in C and n not in rocket_silos: gr.setdefault(re.sub(rf"\b{re.escape(n)}\b", "each", wrong_ones[n]), []).append(n)
            for txt, ids in sorted(gr.items(), key=lambda q: -(len(q[1]) - 1) * (len(q[0]) + 14)):
                if not segment_length(): break
                if len(ids) > 1: group_items(ids, f"- {', '.join(ids)}: PROBLEM: {txt}.")
        for i_, q_ in enumerate(l):      # name what the broken factory makes so it can be identified without a lookup
            if (z := re.match(r"- (F\d+(?:, F\d+)*)(?=: PROBLEM: )|- (?:Enemies|Something, not enemies,) destroyed pieces of these[^:]*: ", q_)):
                a_, b_ = (0, z.end()) if z[1] else (z.end(), len(q_))
                l[i_] = q_[:a_] + re.sub(r"F\d+", lambda u: f"{u[0]} {self.W.F[u[0]]['item']}" if (self.W.F.get(u[0]) or {}).get("site_kind") == "factory" else u[0], q_[a_:b_]) + q_[b_:]
        tam = lambda: sum(map(len, l)) + max(0, len(l) - 1)
        pass_through = lambda: segment_length() and tam() > MAX_LIMIT
        def trim(prefix_text, cab, items, sep, pending_queue, total=None, zero_amount=None):
            if not pass_through() or not items or (i := next((i for i, q in enumerate(l) if q.startswith(prefix_text)), None)) is None: return
            before_state = l[i]; tot = len(items) if total is None else total
            def add_piece(k): extra_ones = tot - k; l[i] = f"{cab}{sep.join(items[:k])}{f'{sep}and {extra_ones} more' if extra_ones else ''}{pending_queue}" if k else (zero_amount if zero_amount is not None else f"{cab}0, and {tot} more{pending_queue}")
            add_piece(0)
            if len(l[i]) >= len(before_state): l[i] = before_state; return
            if pass_through(): return
            a, b = 0, len(items)
            while a < b:
                m = (a + b + 1) // 2; add_piece(m)
                if pass_through() or len(l[i]) >= len(before_state): b = m - 1
                else: a = m
            add_piece(a)
        if pass_through():
            trim("Free ore patches known", "Free ore patches known: ", ore_patches, "; ", " (mine uses the nearest with room; look shows around a point).", zero_amount=f"Free ore patches known: {len(ore_patches)} patches (mine uses the nearest with room; look shows around a point).")
            trim("Other free resources known", "Other free resources known: ", other_options, "; ", " (mine places pumpjacks on oil wells; look shows around a point).", zero_amount=f"Other free resources known: {len(other_options)} patches (mine places pumpjacks on oil wells; look shows around a point).")
            trim("Stock", f"Stock (largest of {len(M)} kinds): ", [f"{a} {b}" for a, b in M[:15]], ", ", " (status shows more once fewer constructions have problems).", len(M), f"Stock (largest of {len(M)} kinds): {', '.join(f'{a} {b}' for a, b in M[:6])} (status shows more once fewer constructions have problems).")
            fl = l_(d["material_flow"])
            trim("Production ", f"Production (made/used per min, top of {len(fl)}): ", [f"{a} {b}/{c}" for a, b, c in fl[:15]], "; ", " (inspect on a factory shows its machines).", len(fl), f"Production: {len(fl)} items (inspect on a factory shows its machines).")
            trim("These others work", "These others work: ", list(short_entries), ", ", "." + ver, zero_amount=f"These others work: {len(short_entries)} constructions.{ver}")
            if pass_through() and partials:
                change_setting("These work, but not with all their machines:", "These work, but not with all their machines: " + ", ".join(partials) + "." + ("" if short_entries else ver))
                trim("These work, but not with all their machines:", "These work, but not with all their machines: ", list(partials), ", ", "." + ("" if short_entries else ver), zero_amount=f"These work, but not with all their machines: {len(partials)} constructions." + ("" if short_entries else ver))
            if pass_through():
                loose_items, loose_item_indices, i = [], [], 0
                while i < len(l):
                    if l[i].startswith("- ") and ": " in l[i] and (n := l[i][2:l[i].index(": ")]) in self.W.F and n not in wrong_ones:
                        j = i + 1
                        while j < len(l) and l[j].startswith("  "): j += 1
                        loose_items.append(n); loose_item_indices.append((i, j)); i = j
                    else: i += 1
                if loose_items:
                    for a, b in reversed(loose_item_indices[1:]): del l[a:b]
                    l[loose_item_indices[0][0]:loose_item_indices[0][1]] = ["Other working constructions (unconnected output or junctions): " + ", ".join(loose_items) + "." + ("" if short_entries or partials else ver)]
                    trim("Other working constructions", "Other working constructions (unconnected output or junctions): ", loose_items, ", ", "." + ("" if short_entries or partials else ver), zero_amount=f"Other working constructions: {len(loose_items)}." + ("" if short_entries or partials else ver))
            if pass_through() and d_(d["tec"]):
                tk = {f"- {k}: " for k in d["tec"]}; l[:] = [q for q in l if not any(q.startswith(p) for p in tk)]
                it_t = [f"use {k} packs: {', '.join(v[:2])}" + (f" and {len(v) - 2} more" if len(v) > 2 else "") for k, v in d["tec"].items()]
                change_setting("Technologies available now", "Technologies available: " + "; ".join(it_t) + ".")
                trim("Technologies available:", "Technologies available: ", it_t, "; ", ".", zero_amount=f"Technologies available: {sum(map(len, d['tec'].values()))} across {len(it_t)} science groups.")
            if pass_through():
                M_ = {k: v for k, v in d_(d["machine_box"]).items() if v["missing_now"]}
                if M_: trim("Machines by recipe", "Machines lacking input: ", [f"{k} {v['w']}/{v['n']}" for k, v in M_.items()], "; ", " (inspect on a factory shows its machines).", zero_amount=f"Machines lacking input: {len(M_)} recipes (inspect on a factory shows its machines).")
                else: change_setting("Machines by recipe", "Machines lacking input: none.")
            if pass_through() and l_(d["make_items"]): trim("Technologies unlocked by doing something:", "Technologies unlocked by doing something: ", l_(d["make_items"]), ", ", ".", zero_amount=f"Technologies unlocked by doing something: {len(d['make_items'])}.")
            if pass_through() and (i := next((i for i, q in enumerate(l) if q.startswith("Forecast of the queue")), None)) is not None and ". Total " in l[i]: l[i] = "Forecast of the queue: " + l[i].split(". Total ", 1)[1]
            if pass_through() and (i := next((i for i, q in enumerate(l) if q.startswith("Packs for the whole queue: ")), None)) is not None: trim("Packs for the whole queue:", "Packs for the whole queue: ", l[i].split(": ", 1)[1].rstrip(".").split("; "), "; ", ".", zero_amount="Packs for the whole queue: omitted here.")
            if pass_through() and (i := next((i for i, q in enumerate(l) if q.startswith("Science per minute, ")), None)) is not None and (Z_ := re.findall(r"([\w-]+): (\d+) made.*?current technology uses (\d+)", l[i])): l[i] = "Science per minute, made / used with all labs working: " + "; ".join(f"{k} {a}/{b}" for k, a, b in Z_) + "."      # messages explicitly ask for this comparison: always keep it
            if pass_through() and G: trim("Destroyed and NOT marked", "Destroyed and NOT marked (no ore left): ", [f"{n or 'rest of the base'} {len(L)}" for n, L in G.items()], ", ", ".", zero_amount=f"Destroyed and NOT marked (no ore left): {sum(map(len, G.values()))} pieces.")
            if pass_through() and C:
                nc = sum(bool(k) for k in C)
                change_setting(("ENEMIES HAVE DESTROYED", "SOMETHING, NOT ENEMIES, HAS DESTROYED"), f"{'ENEMIES HAVE' if any(e.get('enemy_unit') for L in C.values() for e in L) else 'SOMETHING, NOT ENEMIES, HAS'} DESTROYED {sum(map(len, C.values()))} pieces{f' in {nc} constructions' if nc else ''}. {chest_note}")
            if pass_through(): change_setting("Your constructions (", "Your constructions:" + self.partly_done())
            if pass_through():
                surplus_items = tam() - MAX_LIMIT
                for i in sorted((i for i, q in enumerate(l) if ": PROBLEM: " in q), key=lambda i: -len(l[i].split(": PROBLEM: ", 1)[1])):
                    if surplus_items <= 0: break
                    cab, msg = l[i].split(": PROBLEM: ", 1)
                    if len(msg) <= 42: continue
                    remove_one = min(surplus_items, len(msg) - 42); l[i] = f"{cab}: PROBLEM: {msg[:len(msg) - remove_one - 14]}... (inspect)."; surplus_items -= remove_one
        return "\n".join(l)

    def _coal(self):
        """How long the fuel loaded by hand will last at each steam plant."""
        C = {n: {(p[1], p[2]) for p in f["components"] if p[0] == "boiler"} for n, f in self.W.F.items() if f["site_kind"] == "power" and not self._is_solar(f) and "coal" not in f["connected_items"]}; C = {n: v for n, v in C.items() if v}
        if not C: return {}
        d = self.W.J('''local o={} for _,e in pairs(game.surfaces.nauvis.find_entities_filtered{name="boiler",force="player"}) do local b=e.burner local j,k=b.remaining_burning_fuel,0 for _,i in pairs(b.inventory.get_contents()) do j=j+i.count*prototypes.item[i.name].fuel_value k=k+i.count end o[#o+1]={e.position.x,e.position.y,j/1e6,k} end rcon.print(helpers.table_to_json(o))'''); r = {}
        for n, v in C.items():
            L = [q for q in l_(d) if (q[0], q[1]) in v]; k = sum(q[3] for q in L); j = min((q[2] for q in L), default=0); m = j / 1.8 / 60
            r[n] = f" with {k} fuel left in its boilers, put in by hand: {f'{m:.0f} min' if m >= 1 else 'less than 1 min'} at full power, and longer the less is used" if k or j else " with no fuel in its boilers"
        return r
    def ore_items(self, reserve_stock, dry_ones):
        """How much ore drills can produce now and later as the ground runs out, which mines will run out soon, and which are already empty."""
        T, W = {}, self.W
        for r in reserve_stock.values():
            for it, L in r.items():
                if it: T.setdefault(it, []).extend(L)
        T = {it: [round(W.pace_at(L, h)) for h in (0, 2, 10)] for it, L in T.items()}; T = {it: v for it, v in T.items() if v[0]}; t = []
        if T:
            t.append("Ore your drills can give per minute without pause, now / in 2 h / in 10 h of game, as the ground under them runs out: " + "; ".join(f"{it} {'/'.join(map(str, v))}" for it, v in sorted(T.items(), key=lambda q: -q[1][0])) + ".")
            if (p := [f"{it} {q}" for it, v in T.items() if v[2] < v[0] * .85 and (q := (getattr(W, "nearby_ore_patch", None) or {}).get(it))]): t.append("Free patches nearest to the base, of those that drop: " + "; ".join(p) + ".")
        P = sorted((W.lasts_for(L)[0], n, it) for n, r in reserve_stock.items() if n and n not in dry_ones for it, L in r.items() if it and W.lasts_for(L)[0] < 3 and any(a > 0 for a, _, _ in L))
        Y = ore_deposits.census(W); M = sorted((k for k, v in Y.items() if 0 < ore_deposits.tier_level(v) < 3), key=lambda k: -ore_deposits.tier_level(Y[k]))
        if M: t.append("ORE SITES RUNNING OUT: " + "; ".join(ore_deposits.shortfall(k, Y[k]) for k in M[:5]) + (f"; and {len(M) - 5} more" if len(M) > 5 else "") + ". ore_left says how long each one lasts.")
        if P: t.append("Mines that lose half of it in less than 3 h: " + ", ".join(f"{n} {it} ({h:.1f} h)" for h, n, it in P[:8]) + (f" and {len(P) - 8} more" if len(P) > 8 else "") + ".")
        if dry_ones: t.append("Worked out, nothing left under their drills (dismantle returns their pieces): " + ", ".join(list(dry_ones)[:15]) + (f" and {len(dry_ones) - 15} more" if len(dry_ones) > 15 else "") + ".")
        return " ".join(t)

    @staticmethod
    def _on_fire(p, L):
        """How many destroyed entities are still within range of the nest, if any lie outside it."""
        return f"{p[3]} of them " if len(p) > 3 and p[3] < len(L) else ""

    # --- time
    _broken = frozenset()
    def run_for(self, m, stop_game=None):
        """Runs the game for m minutes and pauses it again. Checks the stop callback often and pauses early if it returns true."""
        fin = int(self.W.L(f"game.tick_paused=false game.speed={self.speed_now} rcon.print(game.tick)")) + round(m * 3600); a = fin - round(m * 3600); t0 = time.time()
        try:
            while int(self.W.L("rcon.print(game.tick)")) < fin and time.time() - t0 < 900 and not (stop_game and stop_game()): time.sleep(.1 if m < 1 else .5)
        finally: b = int(self.W.L("game.tick_paused=true game.speed=1 rcon.print(game.tick)"))
        return (b - a) / 3600
    def _charge_time(self):
        """Pending handcrafting advances game time."""
        s, m = self.W.elapsed_secs, self.W.handcraft_minutes
        if s >= 1: self.W.elapsed_secs = 0.0; m += self.run_for(s / 60)
        self.W.handcraft_seconds = self.W.handcraft_minutes = 0.0
        if not m: return ""
        t = int(self.W.L("rcon.print(game.tick)")) / 3600; return f" The hand work took {m:.1f} minutes. Game time now: " + (f"{t:.0f} min." if t < 120 else f"{t / 60:.1f} h.")
    def _does_not_exist(self, requested_items, r):
        """For each name that is not a technology, shows the technology that unlocks the item or the closest matches."""
        wrong_ones = [n for n in requested_items if isinstance(n, str) and f"{n}: does not exist" in r][:4]
        if not wrong_ones: return ""
        T = d_(self.W.J('''local o={} for n,t in pairs(game.forces.player.technologies) do if t.enabled then local r={} for _,e in pairs(t.prototype.effects or {}) do if e.type=="unlock-recipe" then r[#r+1]=e.recipe end end o[n]={t.researched,r} end end rcon.print(helpers.table_to_json(o))''')); t = []
        for n in wrong_ones:
            if (q := [k for k, (_, L) in T.items() if n in l_(L)]): t.append(f"{n} is an item, not a technology: " + (f"{q[0]} unlocked it and it is already researched" if any(T[k][0] for k in q) else f"the technology that unlocks it is {q[0]}"))
            elif (q := difflib.get_close_matches(n, [k for k, v in T.items() if not v[0]], 3, .5)): t.append(f"the nearest names to {n} are {', '.join(q)}")
        return (". " + "; ".join(t) if t else "") + "."

    # --- actions
    def affordable_belts(self):
        """Belts available for designs: unlocked belts that can be hand-crafted or are in stock. Express belts require lubricant."""
        return self.W.affordable_belts()
    def place_entity(self):
        """Pays for the factory that just passed the test and places it in the best available spot."""
        try: n, t = self._place_entity(self.H, target_area=self._build_area(self.H.nearby_location))
        except CannotDo as e:
            if "no valid spot" in str(e): self.H.nearby_location = None      # it does not fit there: the next build without near can choose any location
            raise
        if n: self.H.nearby_location = None
        return t
    def _place_entity(self, H, nearby_location=None, target_area=None):
        u = H.union if len(H.completed_tasks) > 1 else None
        if len(H.item_list) > 1 and not (u and u["ok"] and u["ents"]): return None, "NOT PLACED on the map: the factories are not joined."
        ents = u["ents"] if u else compile_plan(H.latest_entry["build_design"]); it, q = (H.item_list[-1]["goes_out"], H.item_list[-1]["per_minute"]) if u else H.latest_request; m = lambda e: MACHINES.get(e["name"], 1)
        E_ = [e for e in ents if e["name"] != "electric-energy-interface"]; x1, y1 = min(math.floor(e["x"] - m(e) / 2) for e in E_), min(math.floor(e["y"] - m(e) / 2) for e in E_); w, h = max(math.ceil(e["x"] + m(e) / 2) for e in E_) - x1, max(math.ceil(e["y"] + m(e) / 2) for e in E_) - y1
        if target_area:
            a, b, c, d = self.W._area_box_for(E_)
            S = self.W.sites_in_area(target_area, (-22, -4, w + 4, h + 4), (a - x1, b - y1, c - x1, d - y1))
        else:
            self.W.pay_cost(Counter("pipe" if e["name"] == "infinity-pipe" else e["name"] for e in E_))          # report insufficient materials before looking for a site
            S = self.W.build_locations(w, h, center_point=nearby_location, centered_at=True) if nearby_location else self.W.build_locations(w, h, self.W.source_points(sorted({v for e in ents for v in (e.get("source") or {}).values()})))
        if not S: return None, f"NOT PLACED: no free spot of {w + 26}x{h + 8} near {'the source' if nearby_location else 'the base'}."
        for x, y in S if target_area else S[:6]:
            try: n, g = self.W.craft_item(it, q, E_, x - x1, y - y1, (u or H.latest_entry).get("obtained"), on_placement=nearby_location is not None); break
            except CannotDo as e:
                if target_area and not e.wrong_ones: raise
                latest = e
        else: return None, f"NOT PLACED: {latest}"
        machine_box = self.machine_entities(E_)
        return n, f"PLACED on the map as {n} {self.W.where_at(n, target_area)}. Machines in it: {', '.join(f'{q} {i}' for i, q in machine_box.items())}." + self.W.wait_time(n) + self._g(("", g))

    def check_result(self):
        """Problems still present after the latest build has run for TEST minutes. Leftovers on a belt can make anything start briefly. Returns (problems, minutes waited)."""
        if not self.W.F: return {}, 0
        m = max(0, TEST - (int(self.W.L("rcon.print(game.tick)")) - self.build_site) / 3600) if self.build_site is not None else 0
        if m: self.run_for(m)
        D = self.is_inside(); wrong_ones = self.failures(D)
        if any("stopped now" in t for t in wrong_ones.values()):          # distinguish a brief pause from a full stop by checking if it makes anything else in 3 minutes
            completed_work = lambda D, n: (D[n].get(self._recipe_for(self.W.F[n], D[n])) or D[n].get(self.W.F[n]["item"]) or {}).get("completed_work", 0)
            self.run_for(3); m += 3; D2 = self.is_inside(); wrong_ones = {n: t for n, t in self.failures(D2).items() if not ("stopped now" in t and completed_work(D2, n) > completed_work(D, n))}
        return wrong_ones, m
    def execute_action(self, a):
        """Runs an action and returns text for the AI. Reports program errors without losing the session."""
        self.W.handcraft_seconds = self.W.handcraft_minutes = 0.0; self.W.handcrafts_done = Counter(); self.W.all_completed_tasks = Counter(); self.W.remote_mines = (0, 0)
        n0 = len(self.W.new_ones)
        F0 = set(self.W.F)
        try: t = self._make_item(a)
        except CannotDo as e: t = f"NOT DONE: {e}."
        if t.startswith("NOT DONE") and self.W.all_completed_tasks:      # parts placed and then removed when a build fails go back into stock; they were actually crafted
            T_ = self.W.mod("craft_materials") or {}; self.W.handcrafts_done = Counter({i: q for i, n in self.W.all_completed_tasks.items() if (q := min(n, T_.get(i, 0))) > 0})
        if self.W.handcrafts_done and "stays in stock" not in t: t = t.rstrip(".") + self.W._completed_tasks_notice(self.W.handcrafts_done) + "."
        self.W.handcrafts_done = Counter(); self.W.all_completed_tasks = Counter()
        t += self._charge_time()
        k, m = self.W.remote_mines
        if k: t += f" Picked up {k} land mine{'s' * (k != 1)} in the way and returned {'them' if k != 1 else 'it'} to stock."
        if m: t += f" Cleared {m} spent land mine position{'s' * (m != 1)} in the way."
        if a.get("action") not in ("status", "wait"):
            C = self.W.fallen_pieces()
            if (n := set(C) - self._broken):
                notice_text = "enemies have destroyed pieces of" if any(e.get("enemy_unit") for q in n for e in C[q]) else "pieces are missing from"
                t += f" WARNING: {notice_text} {', '.join(sorted(q or 'the rest of the base' for q in n))}; the status says which."
            self._broken = set(C)
            if a.get("action") not in ("answer", "ore_left", "look", "search"): t += ore_deposits.notice_text(self.W, a.get("action") in ("mine", "dismantle"))
        # briefly advance the paused game so machines can register changes such as power before checking them
        if a.get("action") in ("build", "expand", "refinery", "silo", "connect", "power", "labs", "mine", "train", "power_plant", "place_blueprint", "radar", "repair", "defend", "wall", "dismantle") and not t.startswith("NOT"): self.W.instant(); self.build_site = int(self.W.L("rcon.print(game.tick)"))
        t += self._remaining_cost(a, t, F0)
        if (k := self.W.new_ones[n0:]): t += " Technologies unlocked: " + ", ".join(dict.fromkeys(k)) + "."; self.C.refresh_lookup()
        return t
    def _remaining_cost(self, a, t, F0):
        k = a.get("action"); wrong_ones = t.startswith("NOT"); F = self.W.F
        if k not in ("build", "mine", "labs", "power_plant", "connect", "power") or wrong_ones and not any(q in t for q in ("not enough materials", "not enough ready materials", "by hand would take")): return ""
        n = next((q for q in F if q not in F0), None) if k in ("build", "mine", "labs", "power_plant") else str(a.get("to" if k == "connect" else "factory") or "").strip().upper()
        if n not in F: return ""
        s = ""
        if wrong_ones and k == "connect" and a.get("from") and F[n]["site_kind"] in ("factory", "power"):      # it keeps using one source even though another costs less
            i = self.C.id(a["item"]); origin = str(a["from"]).strip().upper(); single_use, another_one = (self.W.price(lambda: self.W.connect_entities(i, n, *q)) for q in ((origin,), ()))
            expensive = lambda q: sum(self.W.item_counts(q, smelt_materials=True, force_action=False)[3].values())
            if single_use and another_one and expensive(another_one) < .8 * expensive(single_use): s = " Without from, the same connection is cheaper: " + ", ".join(f"{v} {x}" for x, v in another_one.most_common(4)) + "."
        try: return s + self.W.unpaid_text(n, wrong_ones)
        except (CannotDo, DoesNotFit): return s
    def _make_item(self, a):
        k, W = a.get("action"), self.W
        target_area = self._build_area(a.get("near")) if k in ("build", "mine", "labs", "refinery", "silo", "power_plant", "place_blueprint") else None
        area_args = (target_area,) if target_area else ()
        if k in ("status", "wait") or k == "note": self.notified = False if k == "wait" else self.notified
        if k == "status": return self.current_status()
        if k == "ore_left": return ore_deposits.table_text(W, a.get("site"))
        if k == "combat_stats": return combat.table_text(W.J(combat.DATA_DIR), l_(W.mod("fallen_pieces").get("enemy_attacks")))
        if k == "look": return self.T.target_area(round(a["x"]), round(a["y"]), 64)[0]
        if k == "note": return "Noted."
        if k == "wait":      # stop waiting if an intact construction is attacked
            missing_items = lambda: {(n, e["name"], e["x"], e["y"], e["tick"]) for n, L in W.fallen_pieces().items() for e in L}      # track individual entities: another loss at an already damaged construction still counts
            before_state = missing_items(); t = self.run_for(min(30, max(1, a["minutes"])), *(() if a.get("keep_waiting") is True else (lambda: missing_items() - before_state,))); n = {q[0] for q in missing_items() - before_state}
            if n and a.get("keep_waiting") is True: return f"{t:.0f} minutes passed. Meanwhile something destroyed pieces of {', '.join(sorted(q or 'the rest of the base' for q in n))}.\n" + self.current_status()
            return (f"THE WAIT WAS CUT SHORT after {t:.1f} minutes: something is destroying {', '.join(sorted(q or 'the rest of the base' for q in n))}. Time is stopped now; see below what is missing.\n" if n else f"{t:.0f} minutes passed.\n") + self.current_status()
        if k == "power": return self._g(W.lit_lamp(self.fab(a["factory"])))
        if k == "expand": return self._expand(a)
        if k == "dismantle" and str(a["factory"]).strip().lower() == "plan":
            if not self.H.item_list: raise CannotDo("there is no plan in progress")
            x = self.H.item_list[-1]["goes_out"]; self.H.item_list, self.H.completed_tasks, self.H.build_designs, self.H.nearby_location = [], set(), {}, None; return f"PLAN DROPPED: the plan for {x} is forgotten; nothing of it was on the map. build now makes the last requirements on its own."
        if k == "inspect" and (n := str(a["item"]).strip().upper()) in self.W.F:
            self.current_status(); f = W.F[n]; return self.detail[n] + (self._supply_silo(n) if f.get("silo") else "") + (f"\n  {v}" if f["site_kind"] == "mine" and not (f["goes_out"] and f["goes_out"]["entity_kind"] == "pipe") and (v := W.ore_patch(n)) else "")
        if k == "inspect": return W.record(a["item"]) + self._total_cost(a["item"]) + self._in_your_base(a["item"])
        if k == "blueprints": return W.list_plans()
        if k == "place_blueprint": return self._g(W.place_plan(str(a["name"]), target_area=target_area) if target_area else W.place_plan(str(a["name"])))
        if k == "radar": return self._g(W.radar(a["toward"]))
        if k == "defend": return self._g(W.defend_area(self.fab(a["factory"]), int(a["turrets"]), a.get("kind")))
        if k == "wall": return self._g(W.build_walls(self.fab(a["factory"]), 1 if a.get("layers") is None else a["layers"]))
        if k == "clear_nests":
            t, u = a.get("turrets"), a.get("tanks")
            if (t is None) == (u is None): raise CannotDo("give exactly one of turrets or tanks")
            return W.clear_enemy_nests(f"{round(float(q[1]))},{round(float(q[2]))}" if (q := re.fullmatch(r"\s*\(?\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\)?\s*", str(a["near"]))) else self.fab(a["near"]), t if u is None else u, self.run_for, tanks_used=u is not None)
        if k == "repair":      # report what was destroyed during handcrafting here, or it will look like it happened during the next wait
            t0 = int(W.L("rcon.print(game.tick)")); r = self._g(W.repair_site()); C = W.fallen_pieces(); self._broken = set(C)
            if (n := {q or "the rest of the base": z for q, L in C.items() if (z := sum((e.get("tick") or 0) > t0 for e in L))}): r += f" WARNING: during this repair, {sum(n.values())} more piece{'s were' if sum(n.values()) != 1 else ' was'} destroyed: {', '.join(f'{q} {z}' for q, z in sorted(n.items(), key=lambda q: -q[1])[:12])}{f' and {len(n) - 12} more' if len(n) > 12 else ''}."
            return r
        if k == "dismantle": return W.tear_down(self.fab(a["factory"]))
        if k == "mine": return self._g(W.mine_site(self.item(a["item"]), max(1, a["per_min"]), *area_args))
        if k == "train": return self._g(W.train_service([self.fab(q) for q in str(a["from"]).upper().replace("AND", ",").replace(",", " ").split()] or [self.fab("")], None if a["near"].strip().lower() in ("base", "center", "centre", "") else self.fab(a["near"])))
        if k == "power_plant": return self._g(W.central(a["mw"], a.get("kind") or "steam", *area_args))
        if k == "refinery": return self._g(W.refinery_unit(a["refineries"], *area_args))
        if k == "silo": return self._g(W.silo(*area_args))
        if k == "launch":
            n = self.fab(a["factory"])
            if not W.F[n].get("silo"): raise CannotDo(f"{n} is not a rocket silo")
            q = W.silo_status(n, launch_silo_rocket=True)
            if not q.get("launching_rocket"): raise CannotDo(f"{n}: " + (f"the silo refused to launch ({W.silo_text(q)})" if q.get("ready_now") else W.silo_text(q)))
            before_state = q["launched_rockets"]
            count_items = lambda: int(W.L("rcon.print(game.forces.player.rockets_launched)"))
            self.run_for(2, lambda: count_items() > before_state)
            if count_items() <= before_state: raise CannotDo(f"{n} started its launch, but no launch was counted within two minutes")
            return f"LAUNCHED: {n} launched a rocket." + (" The game is won." if not before_state else "")
        if k == "requirements" and self.C.id(a["item"]) == "rocket-part": return self.C.required_items(a["item"], a["per_min"], a.get("available"))
        if k == "labs": return self._g(W.laboratories(a["count"], self.run_for, *area_args))
        if k == "connect":
            it = self.item(a["item"]); de_ = str(a.get("from") or "").strip().lower()
            if de_ == "base": a = {**a, "from": None}      # without "from", look in the base
            elif de_ in ("stock", "chest", "chests", "inventory"): raise CannotDo(f"connect lays a belt or a pipe, and it cannot start from the stock. Put {it} in by hand with feed, or make a steady source of it (mine or a factory) and connect that one")
            to = a["to"].strip(); low = to.lower(); lab = low.startswith("lab"); stk = low in ("stock", "chest", "chests"); d = self.W.J(GAME_STATUS) if lab else {}; t = self._line(it, "labs" if lab else "stock" if stk else self.fab(to), self.fab(a["from"]) if a.get("from") else None); v, w, tot = self.action_pace(d)
            if lab and tot and w == tot == d_(d.get("packs")).get(it.replace("-science-pack", ""), 0): t += f" All {tot} labs were already working and had this science, so more of it does not make research faster by itself: it lasts longer, or lets you feed more labs."
            return t
        if k == "gather":
            it = self.item(a["item"]); n = min(500, a["count"])
            if it != "wood" and (it not in self.C.d["raw_materials"] or it in self.C.d["fluid_items"] or it in (self.C.d.get("with_fluid") or {})):
                raise CannotDo(f"{it} cannot be gathered by hand" + ("; connect brings water automatically from the shore" if it == "water" else "; use mine to place pumpjacks on wells" if it in self.C.d["raw_materials"] and it in self.C.d["fluid_items"] else f"; it needs {self.C.d['with_fluid'][it]} piped into drills (no tool sets up fluid mining)" if it in (self.C.d.get("with_fluid") or {}) else "; use craft"))
            x, y = W.center_point(); r = W.mod("collect", object_item=it, amount_needed=n, x=x, y=y); W.elapsed_secs += r["elapsed_secs"]
            if not r["n"]: raise CannotDo(f"there is no room for {it} in your bag: put things to use first" if r.get("fill_up") else f"no {it} seen near the base")
            return f"GATHERED {r['n']} {it} by hand at {r['location']['x']},{r['location']['y']}. {W.mod('craft_materials').get(it, 0)} in stock now."
        if k == "craft": return self._craft(self.item(a["item"]), min(2000, a["count"]))
        if k == "feed":
            all_items = a["to"].lower().startswith("lab"); towers = a["to"].strip().lower() in ("turrets", "all turrets", "gun-turrets", "gun turrets", "gun-turret", "defence", "defences", "defense", "defenses")
            if towers:      # all gun turrets, regardless of which construction they belong to
                nom = "your base"; f = {"site_kind": "defence", "item": "gun-turret", "components": [p for g in W.F.values() for p in g.get("components", ()) if p[0] == "gun-turret"]}
                if not f["components"]: raise CannotDo("you have placed no gun turrets")
            else: nom = None if all_items else self.fab(a["to"]); f = None if all_items else W.F[nom]
            labs = all_items or f["site_kind"] == "labs"
            if f and f["site_kind"] == "wall": raise CannotDo(f"{nom} is a wall and takes no items")
            if f and is_field(f): raise CannotDo(f"{nom} is a land mine field and takes no ammunition")
            if f and is_flamethrower(f): raise CannotDo(f"{nom} takes {W.combustible_items(f)} through a pipe, and cannot be fed by hand")
            if f and f["site_kind"] == "defence" and f["item"] == "laser-turret": raise CannotDo(f"{nom} has laser turrets that work with electricity")
            it = self.item(a["item"])
            if not labs and f["site_kind"] == "train" and it not in ("coal", "solid-fuel", "rocket-fuel", "nuclear-fuel", "wood"): raise CannotDo("the locomotives take fuel by hand, for example coal; the wagons are filled by the " + ("pumps of the station" if f.get("tanks_used") else "arms of the station"))
            if f and self._is_solar(f): raise CannotDo(f"{nom} is a solar power plant and takes no fuel")
            if labs and not it.endswith("science-pack"): raise CannotDo("labs only take science packs")
            if f and (f["site_kind"] == "defence") != it.endswith("-magazine"): raise CannotDo("turrets take magazines, and nothing else does")
            silo = f and f.get("silo")
            if silo and it not in W.input_ports(f): raise CannotDo(f"{nom} takes only {', '.join(W.input_ports(f))}")
            entity_kinds = ["lab"] if labs else ["ammo-turret"] if f["site_kind"] == "defence" else ["rocket-silo"] if silo else ["boiler", "furnace"]
            where_at = {"en": [silo["c"]]} if silo else {"train_stop": f["train_stop"], "name_text": nom, "coal_item": f.get("coal_item")} if f and f["site_kind"] == "train" else {} if all_items else {"en": en} if f["site_kind"] == "defence" and (en := [p[1:3] for p in f.get("components", ()) if "turret" in p[0]]) else {"area": [f["area_box"][:2], f["area_box"][2:]]}
            if f and f["site_kind"] == "defence": where_at["change_setting"] = True
            v = W.mod("put_in", object_item=it, amount_needed=a["count"], entity_kinds=entity_kinds, check_that=True, **where_at)
            what_kind = "labs" if labs else {"defence": "turrets", "power": "boilers", "train": "fuel chests or locomotives"}.get(f["site_kind"], "machines")
            if not v["build_locations"]:
                broken_entities = W.fallen_pieces(); esp = set(entity_kinds) | ({"container", "train-stop"} if f and f["site_kind"] == "train" else set())
                lost_amt = [e for q in (broken_entities.values() if all_items else (broken_entities.get(nom) or (),)) for e in q if e.get("entity_kind") in esp]
                if lost_amt: raise CannotDo(f"{'there are no standing labs' if all_items else f'{nom} has no standing {what_kind}'} ({'enemies' if any(e.get('enemy_unit') for e in lost_amt) else 'something, not enemies,'} destroyed {', '.join(f'{k} {i}' for i, k in Counter(e['name'] for e in lost_amt).most_common())}): use repair first")
                if all_items: raise CannotDo(f"there are no labs on the map yet: place one with the labs action{self._saved_labs()}, give it power, and then feed it")
                if f["site_kind"] in ("defence", "labs", "power", "train") or any("furnace" in p[0] or "boiler" in p[0] for p in f.get("components", ())): raise CannotDo(f"{nom} has no standing {what_kind} left, and repair has none to put back")
                raise CannotDo(f"nothing there takes {it}")
            if not v["fit_inside"]:
                if v.get("best_option"): raise CannotDo(f"{nom} still has at least five better magazines in each turret that would need a swap")
                if v.get("no_room"): raise CannotDo("there is no room in stock for the magazines that would be replaced")
                raise CannotDo(f"all {v['build_locations']} standing {what_kind} {'there' if all_items else f'of {nom}'} are already full" if v.get("fill_up") else f"nothing there takes {it}")
            T = W.mod("craft_materials"); found_ones = (T if isinstance(T, dict) else {}).get(it, 0); before_state = ""; wanted_amount = min(a["count"], v["open_gap"]) if v.get("open_gap") else a["count"]
            if it.endswith("-magazine") and found_ones < wanted_amount:      # handcraft missing ammo as with belts during a connection; if that is impossible, load whatever is available
                try: before_state = self._craft(it, min(2000, wanted_amount) - found_ones).split(". ")[0] + ". "
                except CannotDo as e:
                    if not found_ones: raise CannotDo(f"there is no {it} in stock, and it was not possible to make it: {e}")
            r = W.mod("put_in", object_item=it, amount_needed=a["count"], entity_kinds=entity_kinds, **where_at)
            if not r["n"]:
                if r.get("no_room"): raise CannotDo("there is no room in stock for the magazines that would be replaced")
                if before_state: raise CannotDo(f"{before_state.rstrip()} Nothing there could take {it} after crafting; what was crafted stays in stock")
                raise CannotDo(f"there is no {it} in stock" + (": gather it first" if it in self.C.d["raw_materials"] else ": make it first with craft" if self.C.craft_recipes(it) else "") if not W.mod("craft_materials").get(it) else f"nothing there takes {it}")
            if f and f["site_kind"] == "train": f["fuel"] = it; W.save_game()
            q0 = W.mod("craft_materials"); q0 = (q0 if isinstance(q0, dict) else {}).get(it, 0)      # what is left after loading: more arrives while time passes
            time_used = self._charge_time()
            if not time_used: self.run_for(.05)          # let a few seconds pass so the status reflects the change
            q = W.mod("craft_materials"); q = (q if isinstance(q, dict) else {}).get(it, 0)
            fin = (f" You asked for {a['count']}: " + ((f"they are full, {q} {it} stay in stock." if q else "they are full now, 0 left in stock.") if r.get("fill_up") else (f"nothing there could take the other {q0} {it} in stock now." if q0 else "there was no more in stock" + (f"; {q} {it} have reached it since then." if q else ".")))) if r["n"] < a["count"] else f" {q} left in stock."
            change_amount = " Swapped magazines and returned " + ", ".join(f"{n} {i}" for i, n in dev.items()) + " to stock." if (dev := d_(r.get("returned_amount"))) else ""
            if r.get("no_room"): fin = " There was no room in stock for all the magazines to replace."
            return f"{before_state}FED {r['n']} {it} by hand into {r['build_locations']} machine{'s' * (r['build_locations'] != 1)}." + change_amount + fin + time_used
        if k == "research":
            r = W.L('''local f=game.forces.player local o,d={},{} local v=f.research_queue f.research_queue={} for _,n in pairs(helpers.json_to_table(%s)) do local t=f.technologies[n] if not t then o[#o+1]=n..": does not exist" elseif t.researched then o[#o+1]=n..": already researched" elseif t.prototype.research_trigger then local g=t.prototype.research_trigger local u={} for _,x in pairs(g.entities or {g.item or g.entity or g.fluid}) do u[#u+1]=type(x)=="table" and x.name or tostring(x) end local m={} for p,q in pairs(t.prerequisites) do if not q.researched then m[#m+1]=p end end o[#o+1]=n..": science does not research it, it unlocks by itself when you do this: "..g.type:gsub("-"," ").." "..(g.count or 1).." "..table.concat(u," or ")..(#m>0 and ", after "..table.concat(m,", ") or "") elseif not f.add_research(n) then local m={} for p,q in pairs(t.prerequisites) do if not q.researched and not d[p] then m[#m+1]=p end end if #f.research_queue>=7 then o[#o+1]=n..": not queued, the queue holds 7 at most and is full" elseif #m>0 then o[#o+1]=n..": refused, first research or queue "..table.concat(m,", ") else o[#o+1]=n..": refused by the game" end else d[n]=true o[#o+1]=n..": queued" end end if #f.research_queue==0 then f.research_queue=v o[#o+1]="nothing queued, the previous queue stays" end rcon.print(table.concat(o,"; "))''' % lua_text(a["names"])); return "Research: " + r + self._does_not_exist(a["names"], r) + (self._time_needed() if ": queued" in r else "")
        if k == "answer":
            wrong_ones, m = self.check_result(); d = self.W.J(GAME_STATUS); d["no_room"] = self._no_room(d) if d_(d.get("labs")) and d_(d.get("spend")) else []; pending_queue = self.stock_forecast(d)[1] if d_(d.get("labs")) else []
            v0, w0, n0 = self.ini or (0, 0, 0); v, w, n = self.action_pace(d); same_value = v0 > 0 and v < 1.02 * v0
            if (wrong_ones or pending_queue or same_value) and not self.notified:
                self.notified = True; t = ["REPORT NOT SENT YET." + (f" The game ran {m:.0f} more minutes to check that your constructions keep working." if m else "")]
                if wrong_ones: t.append("Some of them do not work: " + "; ".join(f"{n}: {t}" for n, t in wrong_ones.items()) + ". If an input ran out, the belt it was taken from held only leftovers or does not get enough. Fix them or dismantle them.")
                if pending_queue: t.append("The research will not keep going while the user is away: " + "; ".join(pending_queue) + ".")
                if same_value: t.append(f"Research is not faster than when you started: {w0} of {n0} labs were working then, {w} of {n} now.")
                return " ".join(t) + " Fix it, or send answer again saying it clearly."
            # always include the verified findings in the report, regardless of what the AI says
            if W.F: a["text"] += f"\n\n[Verified by the program " + (f"after {TEST} game minutes since the last build: " if self.build_site is not None else "right now, without advancing time because nothing has been built in this session: ") + ("not working: " + "; ".join(f"{n}: {t}" for n, t in wrong_ones.items()) if wrong_ones else "all constructions are working") + ".]"
            if n0 or n: a["text"] += f"\n[Working labs: {w0} of {n0} at the start, {w} of {n} now.]"
            if pending_queue: a["text"] += "\n[Research notice from the program: " + "; ".join(pending_queue) + ".]"
            return ""
        owned_item = self._own_steps(a) if k == "build" else ""
        t, r = self.H.execute_action(a)
        t += owned_item
        if k == "build" and "PLAN REJECTED" in t: t += self._which_plan_from(a, t)
        if k == "report_issue": t = t.split(" Do not build this order again.")[0] + " Go on playing: try it in another way."
        if k == "build" and t.startswith("FACTORY DONE ("):      # "done" here means designed; everything goes on the map together at the end
            H = self.H; machine_box = self.machine_entities(compile_plan(r["build_design"])) if r and r.get("build_design") else {}; t += f" Machines in this design: {', '.join(f'{q} {i}' for i, q in machine_box.items())}." if machine_box else ""
            t = f"DESIGN {len(H.completed_tasks)} of {len(H.item_list)} READY, NOTHING PLACED ON THE MAP YET: in the simulator it" + t.split("): it", 1)[1] + " All of them are placed together, already joined, after the last one; until then there is nothing to connect or power."
        if k == "requirements" and "From the final product down" in t:
            v = a.get("available") or []; supplied_items = {i for x in ([v] if isinstance(v, str) else v) if (i := self.C.id(x))}; carries_item = W.carry_items() | {i for f in W.F.values() for i in (list(f["output_ports"]) if f.get("output_ports") else [f["item"]] if f["goes_out"] else [])}
            found_ones = {i for i in carries_item if i != self.C.id(a["item"]) and re.search(rf"(?<![\w-]){re.escape(i)}(?![\w-])", t)}; bring_items = {i: W.can_bring(i) for i in found_ones}; found_ones = {i for i in found_ones if bring_items[i] == "flows"}; item_remnants = sorted(i for i in bring_items if bring_items[i] == "leftovers"); missing_items = {i for i in supplied_items if i not in carries_item or i not in bring_items and i != self.C.id(a["item"]) and not W.can_bring(i) or bring_items.get(i) == ""}
            self.without_bringing = missing_items - set(self.C.d["raw_materials"]) - set(self.C.d["fluid_items"])
            if found_ones: t += f"\nReady to bring with connect, from belts or pipes that exist now: {', '.join(sorted(found_ones))}. What you put in \"available\" will not be built inside the factory. Check in the status that enough of it is made."
            if item_remnants: t += f"\nThe belts that carry {', '.join(item_remnants)} are not being filled: they hold leftovers or empty a chest, so a factory fed from them stops soon. Better let the factory make it inside."
            for i in sorted(i for i in bring_items if bring_items[i] == "splitter"): t += f"\nNot ready to bring: {W.no_splitter(i)}."
            for i in missing_items: t = t.replace(f"{i} (already available)", f"{i} (you said it is available, but connect CANNOT bring it: see the last line)")
            H = self.H; i = self.C.id(a["item"]); P = [f["goes_out"] for f in H.item_list]
            if (x := [p for p in P if p in found_ones and p != i and p in self.C.d["fluid_items"]]) and i == P[-1]: t += f"\nThe plan above makes {', '.join(x)}, which connect can already bring from the base. If the base makes enough of it, add it to \"available\" and ask again: the plan gets shorter."
            if i in P[:-1]: t += f"\nNOTE: this is factory {P.index(i) + 1} of {len(P)} of the plan in progress for {P[-1]}. build designs it as a part of that plan, and nothing is placed until all {len(P)} are designed. To give the plan up and build {i} on its own, send dismantle with factory \"plan\" first."
            with_fluid_flag = self.C.d.get("with_fluid") or {}
            raw_fluids = sorted(i for i in missing_items if i in self.C.d["raw_materials"] and i in with_fluid_flag)
            raw_items = sorted(i for i in missing_items if i in self.C.d["raw_materials"] and i != "water" and i not in with_fluid_flag); missing_items = missing_items - set(raw_items) - set(raw_fluids)
            if raw_items: t += f"\nNothing brings {', '.join(raw_items)} yet: it comes out of the ground, so place a mine of it first (mine) and connect it to the factory."
            if raw_fluids: t += f"\nNo belt in the base brings {', '.join(raw_fluids)} yet, and no tool sets up fluid mining: the player has to set it up first, and then connect can bring it."
            if missing_items: t += f"\nNo belt or pipe with room to take from carries only {', '.join(sorted(missing_items))}, so connect cannot bring it: leave it out of \"available\" and the factory will make it inside."
        if k == "build" and r and r["ok"] and self.H.completed_work:
            self.H.completed_work = False; t = t.split(' Now send "answer"')[0].replace("ORDER COMPLETE. The factory is built and works: it can deliver", "DESIGN READY: in the simulator it delivers") + " " + self.place_entity()
        return t
    def _expand(self, a):
        W, C = self.W, self.C; origin = self.fab(a["factory"]); f = W.F[origin]; C.refresh_lookup()
        output_ports = f.get("output_ports") or ({f["item"]: f["goes_out"]} if f["goes_out"] else {}); deliver_items = f"{origin} delivers {', '.join(output_ports) or 'no material'}"
        try: i = self.item(a["make"])
        except CannotDo as e: raise CannotDo(f"{deliver_items}. {e}") from None
        r = C.craft_recipe(i); R = C.d["craft_recipes"].get(r, {}); ent = list(R.get("e") or ())
        x = next((x for x in ent if x in output_ports), None)
        if not x: raise CannotDo(f"{deliver_items}. " + (f"{i} takes {', '.join(ent) or 'no inputs'}" if r else f"no recipe makes {i}"))
        if not R["ok"]: raise CannotDo(f"the recipe for {i} is locked" + (f" until {t} is researched" if (t := C.tec.get(r)) else ""))
        q = a.get("per_min")
        if q is not None:
            try: q = float(q)
            except (TypeError, ValueError, OverflowError): raise CannotDo("per_min must be a number") from None
            if not 0 < q < 1e6: raise CannotDo("per_min must be above 0 and below a million")
        total_capacity = f.get("upper_cap") or f["per_minute"]
        usa = {f.get("destination_site"), *f.get("graph_branches", ())} & W.F.keys(); available_space = max(0, total_capacity - sum(W.spend(x, n) for n in usa if W.F[n]["site_kind"] != "labs"))
        if "labs" in f["connected_items"]:
            d = W.J(GAME_STATUS); current_entry = next(iter(l_(d.get("plan"))), None); g = d_(current_entry[3]) if current_entry else {}
            if current_entry and current_entry[2]: available_space = max(0, available_space - g.get(x.removesuffix("-science-pack"), 0) * (d.get("speed_now") or 0) / current_entry[2])
        da = available_space * R["p"][i] / R["e"][x]; mqs = sorted(((m, M) for m, M in C.d["machine_entities"].items() if m in MACHINES and R["cat"].keys() & M["cat"].keys()), key=lambda p: (-p[1]["v"], p[1]["w"]))
        if not mqs: raise CannotDo(f"no machine that build can place makes {i}")
        error = None
        for m, M in mqs:
            action_pace = 60 * M["v"] * R["p"][i] * (1 + M["extra"]) / R["s"]; request_spec = q if q is not None else min(60, da or action_pace); n = max(1, math.ceil(request_spec / action_pace - 1e-6))
            try: W.pay_cost({m: n})
            except CannotDo as e: error = error or e; continue
            break
        else: raise error
        E = list(dict.fromkeys([*ent, *(["coal"] if M["coal_item"] and "chemical" in (M["comb"] or {}) else [])])); H = Toolset(C, (i, request_spec, E), self.H.limit_value)
        t, d = H.execute_action({"action": "build", "steps": [{"make": i, "machine": m, "count": n, "inputs": E}]})
        if not (d and d["ok"]): raise CannotDo(t.removeprefix("NOT BUILT: ").rstrip("."))
        n, t = self._place_entity(H, tuple(output_ports[x]["c"]))
        if not n: return "NOT DONE: " + t.partition(": ")[2].rstrip(".") + "."
        W.instant(); missing_now, good_entries, tap = [], [], []
        try: good_entries.append(self._g(W.lit_lamp(n)))
        except CannotDo as e: missing_now.append(f"power ({e})")
        for g in [x, *(g for g in E if g != x)]:
            try: good_entries.append(self._line(g, n, origin if g == x else None, branch_line=g == x))
            except (CannotDo, DoesNotFit) as e: missing_now.append(f"{g} ({e})"); continue
            tap.append(f"{g} from {', '.join(W.supply_input(n, g)) or (origin if g == x else 'the base')}")
        try: good_entries.append(self._line(i, "stock", n))
        except CannotDo as e: missing_now.append(f"output to stock ({e})")
        notice_text = f" {origin} has {available_space:g}/min of {x} to spare, enough for {da:g}/min of {i}. The new factory is designed for {request_spec:g}/min." if request_spec > da + 1e-6 else ""
        summary_text = f"{n} {W.where_at(n)} is set up to make {i}" + (f" and takes {', '.join(tap)}" if tap else "") + (". Its output goes to stock" if W.F[n].get("destination_site") == "stock" else "") + "."
        good_entries = [re.sub(rf" {n} (?:still needs: [^.]*|has all its inputs and power, but its output goes nowhere yet: [^.]*)\.", "", t) for t in good_entries]      # the intermediate state is out of date by the end
        return (f"PLACED: {summary_text} Missing: {'; '.join(missing_now)}." if missing_now else "EXPANDED: " + summary_text) + notice_text + " " + " ".join(good_entries)

    def _make_coal_last(self, completed_work):
        """Anyone who assumes one coal per plate gathers ten times as much as needed."""
        R = self.C.d["craft_recipes"]; F = [(i, R[r]) for i in completed_work if (r := self.C.craft_recipe(i)) in R and "smelting" in R[r]["cat"]]
        return "; 1 coal smelts about " + " or ".join(f"{r['p'][i] / (r['s'] * .0225):.0f} {i}" for i, r in F[:2]) if F else ""
    def _craft(self, it, n):
        timings_list = {}; g, completed_work, seg, missing_now = self.W.item_counts({it: n}, smelt_materials=True, timings_list=timings_list)
        if missing_now or not completed_work: raise CannotDo(f"cannot make {n} {it} by hand: " + ("missing " + ", ".join(f"{b} {a}" for a, b in missing_now.items()) if missing_now and it not in missing_now else self._why_no_handcraft(it)) + (": gather it first" if missing_now and it not in missing_now and all(i in self.C.d["raw_materials"] for i in missing_now) else ""))
        T = self.W.mod("craft_materials"); furnace_entities = max(1, min(8, sum((T if isinstance(T, dict) else {}).get(h, 0) for h in ("stone-furnace", "steel-furnace")))); smelt_items = any("smelting" in (self.C.d["craft_recipes"].get(self.C.craft_recipe(i) or "") or {"cat": ()})["cat"] for i in completed_work)
        if self.W.handcraft_seconds + self.W.elapsed_secs + seg > HANDCRAFT_LIMIT:
            fit_inside = int(n * max(0, HANDCRAFT_LIMIT - self.W.handcraft_seconds - self.W.elapsed_secs) / seg) if seg > 0 else 0
            raise CannotDo(f"crafting {n} {it} by hand would take {(self.W.handcraft_seconds + self.W.elapsed_secs + seg) / 60:.0f} minutes (limit is {HANDCRAFT_LIMIT // 60} minutes per action" + (f" with {furnace_entities} furnace{'s' * (furnace_entities != 1)} in stock; up to 8 stone/steel furnaces work in parallel" if smelt_items and furnace_entities < 8 else "") + ")" + (f": craft at most {fit_inside} at once" if fit_inside else ""))
        # extra crafted items stay in the inventory
        surplus_items = getattr(self.W, "surplus_items", {}); smelting_text = f" Smelted in {furnace_entities} furnace{'s' * (furnace_entities != 1)} at once, all you have in stock (8 at most): with more it takes less{self._make_coal_last(completed_work)}." if smelt_items else ""
        goes_out = {**surplus_items, it: completed_work.get(it, n)}
        if self.W.mod("craft_item", goes_out=goes_out, check_that=True).get("fill_up"): raise CannotDo(f"there is no room for {goes_out[it]:g} {it} in your bag; nothing was spent")
        self.W.mod("charge_cost", q=g); self.W._advance(seg); r = self.W.mod("charge_cost", q={}, goes_out=goes_out, count_items=completed_work, timings_list=timings_list)
        self.W.new_ones += l_(r["new_ones"])
        return f"CRAFTED {goes_out[it]:g} {it} by hand. Used: " + ", ".join(f"{b} {a}" for a, b in g.items()) + f". {self.W.mod('craft_materials').get(it, 0)} {it} in stock now.{smelting_text}"
    def item(self, x):
        i = self.C.id(x)
        if not i: raise CannotDo(self.C.lee(x)[1])
        return i
    def _which_plan_from(self, a, t):
        """build always uses the latest requirements call. If the steps are for another item, the rejection alone does not make that clear."""
        P = getattr(self.H, "request_action", None)
        if not P: return ""
        makes_items = [i for s in a.get("steps") or [] if isinstance(s, dict) and s.get("make") and (i := self.C.id(s["make"]))]; r = f" build always follows your last requirements, which was {P[1]:g}/min of {P[0]}."
        if makes_items and "which is what was ordered" in t:
            r += f" To make {makes_items[-1]} in a factory, send requirements for {makes_items[-1]} first."
            if "lab" in makes_items: r += f" To put labs on the map use the labs action, not build{self._saved_labs()}."
            return r
        if "Only these come from outside" in t: return r + " To bring something else from outside with connect, send requirements again with it in \"available\"; to make it inside, add a step for it."
        return ""
    def _saved_labs(self):
        n = d_(self.W.mod("craft_materials")).get("lab", 0); return f" (you have {n} lab in stock)" if n else ""
    def _why_no_handcraft(self, it):
        """The actual cause, instead of three possibilities."""
        if self.W._blocked(it): return self.W._unopened(it)
        R = self.C.d["craft_recipes"].get(self.C.craft_recipe(it) or "")
        if not R: return "no recipe makes it" + (": use gather" if it in self.C.d["raw_materials"] and it not in self.C.d["fluid_items"] else "")
        if "smelting" in R["cat"]: return "smelting needs a stone-furnace in stock, and there is none: craft one first (5 stone)"
        return "it is not made by hand, only in a machine: use requirements and build"
    def _own_steps(self, a):
        """If the plan makes something the AI assumed was available but connect cannot supply, use that step. Otherwise the layout skips it and the factory goes without."""
        H, P = self.H, [s for s in a.get("steps") or [] if isinstance(s, dict) and s.get("make")]; makes_items = {self.C.id(s["make"]): s for s in P}
        if H.item_list or not H.request_action or H.request_action[0] not in makes_items: return ""
        i, n, base = H.request_action; mine_owned = sorted((set(makes_items) & getattr(self, "without_bringing", set()) & set(base)) - {i})
        if not mine_owned: return ""
        request_action = {self.C.id(x) for m in mine_owned for v in [makes_items[m].get("inputs") or []] for x in ([v] if isinstance(v, str) else v)} - set(makes_items) - {None}
        H.request_action = (i, n, sorted((set(base) - set(mine_owned)) | {x for x in request_action if x in self.C.d["raw_materials"] or self.W.can_bring(x) == "flows"}))
        return f" Note: {', '.join(mine_owned)} was in \"available\", but connect cannot bring it, so your own step for it is used."
    def _uncut(self, it, r):
        """Joining pipes can push the whole network past the game limit and cut off all flow. Add a pump immediately."""
        if it not in getattr(self.C, "d", {}).get("fluid_items", ()): return r
        try: b, m, g = self.W.shorten_pipes()
        except CannotDo as e: b, m, g = [], [str(e)], {}
        return r[0] + "".join(f" This made the network too long, so it was fixed: {q}" for q in b) + "".join(f" WARNING: {q}; use repair." for q in m), dict(Counter(r[1]) + Counter(g))
    def _line(self, it, a, origin=None, branch_line=False):
        """Connects a line. Another line from a newly built factory can fail because its belt is still empty. If it has all its inputs, let the belt fill and retry."""
        def request_one():
            snapshot = self.W.fluid_mix_snapshot(a) if hasattr(self.W, "fluid_mix_snapshot") else None
            try: return self.W.connect_entities(it, a, *([origin] if origin else []), **({"branch_line": True} if branch_line else {}))
            except CannotDo:
                if snapshot: self.W.undo_fluid_mixes(a, snapshot)
                raise
        request_action = lambda: self.W.with_detour(request_one) if hasattr(self.W, "with_detour") else request_one()
        def connect_entities():
            try: return self._uncut(it, request_action())
            except CannotDo as e:      # if the fast belt is too expensive, try a basic belt before giving up
                if not any(q in str(e) for q in ("not enough", "by hand would take")) or it in getattr(self.C, "d", {}).get("fluid_items", ()) or not set(self.W.affordable_belts()) - {"transport-belt"}: raise
                self.W.normal_only = True
                try: t, g = request_action()
                except CannotDo as e2:
                    if str(e2) == str(e): raise e from None
                    x = CannotDo(f"{e}. With plain transport-belt it cannot be done either: {str(e2).split(' (not in the chests')[0].split('; however')[0][:300]}"); x.wrong_ones = e.wrong_ones; raise x from None
                finally: self.W.normal_only = False
                return t + (" It is laid with transport-belt because faster belts could not be paid or made in time." if "It is laid with transport-belt" not in t else ""), g
        try: return self._g(connect_entities())
        except CannotDo as e:
            f = next((n for n, f in self.W.F.items() if origin in (None, n) and f["item"] == it and f["goes_out"] and n != a and (f.get("destination_site") or "labs" in f["connected_items"])), None)
            if not f or "no belt carries it" not in str(e): raise
            if (missing_items := [x for x in [*self.W.input_ports(self.W.F[f]), "power"] if x not in self.W.F[f]["connected_items"]]): raise CannotDo(f"the belt of {f}, which makes {it}, is still empty because {f} needs: {', '.join(missing_items)}. Connect that first, and then this line")
        m = self.run_for(2); return self._g(connect_entities()) + f" ({m:.0f} minutes passed first, so that the belt of {f} had {it} on it.)"
    _seen_techs = None
    def _finished_tasks(self):
        """Technologies completed since the last status check and what they unlock. An empty queue alone shows neither success nor failure."""
        T = d_(self.W.J('''local o={} for n,t in pairs(game.forces.player.technologies) do if t.researched then local r={} for _,e in pairs(t.prototype.effects or {}) do if e.type=="unlock-recipe" then r[#r+1]=e.recipe end end o[n]=table.concat(r,", ") end end rcon.print(helpers.table_to_json(o))'''))
        before_state, self._seen_techs = self._seen_techs, set(T)
        N = sorted(set(T) - before_state) if before_state is not None else []
        if not N: return ""
        q = "; ".join(n + (f" (unlocks {T[n]})" if T[n] else "") for n in N[:6]) + (f"; and {len(N) - 6} more" if len(N) > 6 else "")
        return f"Technologies FINISHED since your last status: {q}."
    def _time_needed(self, another_one=False):
        """How long the research just queued will take, so the wait does not have to be guessed."""
        d = self.W.J('''local f,s=game.forces.player,game.surfaces.nauvis local o={n=0,v=0,q={},p={},l={},w=0} local L=s.find_entities_filtered{force=f,type="lab"} o.n=#L for _,e in pairs(L) do local v,k=e.prototype.get_researching_speed(e.quality)*(1+(e.speed_bonus or 0)),{} o.v=o.v+v if e.status==defines.entity_status.working then o.w=o.w+1 end for _,i in pairs(e.get_inventory(defines.inventory.lab_input).get_contents()) do o.p[i.name]=(o.p[i.name] or 0)+i.count k[#k+1]=i.name end o.l[#o.l+1]={v,e.energy>.05*(e.electric_buffer_size or 0),k} end
         for k,t in pairs(f.research_queue) do local c={} for _,i in pairs(t.research_unit_ingredients) do c[i.name]=i.amount end local u=t.research_unit_count*(1-(k==1 and f.research_progress or t.saved_progress or 0)) o.q[k]={t.name,u,u*t.research_unit_energy/3600,c} end rcon.print(helpers.table_to_json(o))''')
        if not d["n"]: return f". You have no labs yet, so nothing is researched until you place one with the labs action{self._saved_labs()}"
        if not d["v"] or not l_(d["q"]): return ""
        F, P = [], d_(d["p"])
        for n, u, e, c in l_(d["q"]): F.append(f"{n} {max(.1, e / d['v']):.1f} min ({', '.join(f'{u * k:.0f} {i}' for i, k in c.items())})")
        n, u, e, c = d["q"][0]; missing_now = [f"{math.ceil(z - 1e-6)} {i}" for i, k in c.items() if (z := u * k - P.get(i, 0) - k * d["w"]) > 1e-6]      # every working lab has already picked up the pack it is using
        lit_lamp = sum(bool(l[1]) for l in d["l"]); B = [l[0] for l in d["l"] if l[1] and set(c) <= set(l_(l[2]))]      # labs that can research it right now
        if not lit_lamp and not another_one: self.run_for(.05); return self._time_needed(True)      # newly placed or connected buildings take a moment to gain charge
        if not lit_lamp: fin = "NONE of your labs has electricity now, so nothing advances: give them power first"
        elif missing_now: fin = f"The labs hold too few packs to finish {n}: {', '.join(missing_now)} more must reach them"
        elif not B: fin = f"The packs are spread among different labs and NO lab holds all the sciences of {n} together, so it does not advance until one does"
        elif len(B) < d["n"]: fin = f"Only {len(B)} of the {d['n']} labs have electricity and every science of {n} now, so at this rate it takes at least {e / sum(B):.1f} min"
        else: fin = f"The labs already hold every pack {n} needs, so just wait; the next status says when it is finished"
        return f". Time at the full speed of your {d['n']} lab{'s' * (d['n'] != 1)}, with electricity and all the packs: {'; '.join(F)}. " + fin
    def partly_done(self):
        """A request for several factories, some already designed. Nothing is on the map yet."""
        H = getattr(self, "H", None)
        if not H or not H.completed_tasks or len(H.completed_tasks) >= len(H.item_list): return ""
        return f" Order in progress: {len(H.completed_tasks)} of {len(H.item_list)} factories designed ({', '.join(sorted(H.completed_tasks))}), none of them on the map yet. {H._touches()} Send \"build\" for it; they are placed together after the last one."
    def _build_area(self, value_amount):
        if value_amount is None: return None
        s = value_amount.strip().lower() if isinstance(value_amount, str) else ""
        if re.fullmatch(r"[(\[][^()\[\]]*[)\]]", s): s = s[1:-1].strip()      # "(30,-9)" is the same as "30,-9"
        if s == "base": return BuildArea(tuple(self.W.center_point()))
        sides = {"north": (1, -1), "south": (1, 1), "east": (0, 1), "west": (0, -1)}
        if s in sides: return self.W.build_area_edge(*sides[s])
        if re.fullmatch(r"f\d+", s):
            a, b, c, d = self.W.F[self.fab(s)]["area_box"]; return BuildArea(((a + c) / 2, (b + d) / 2))
        num = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)"
        if q := re.fullmatch(rf"({num})\s*,\s*({num})", s):
            p = tuple(map(float, q.groups()))
            if all(map(math.isfinite, p)): return BuildArea(p)
        raise CannotDo('near accepts a construction name, base, north, south, east, west, or a point "x,y"')
    def fab(self, n):
        n = str(n).strip().upper()
        if n not in self.W.F: raise CannotDo(f"unknown construction {n}; you have {', '.join(self.W.F) or 'none'}.{self.partly_done()}".rstrip("."))
        return n
    def _g(self, r):
        if not r[1]: return r[0]
        T = d_(self.W.mod("craft_materials")); return r[0] + " Paid: " + ", ".join(f"{n} {i}" for i, n in r[1].items()) + ". Left in stock of those: " + ", ".join(f"{T.get(i, 0)} {i}" for i in r[1]) + "."
