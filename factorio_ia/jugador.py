"""Junta los ojos y las manos: ejecuta cada acción de la IA en la copia de la partida y le cuenta el resultado."""
import difflib, json, math, re, time
from collections import Counter
from . import config
from .consulta import Consulta
from .herramientas import Herramientas
from .sandbox import texto_lua
from .mundo import Mundo, NoCabe, NoSePuede, TOPE_MANO, ZonaObra, es_campo, es_lanzallamas
from . import combate, yacimientos
from .sandbox import CINTAS, MAQUINAS, compilar
from .terreno import Terreno

ESTADO = '''local f=game.forces.player local s=game.surfaces.nauvis local P=defines.flow_precision_index.ten_minutes local n={} for k,v in pairs(defines.entity_status) do n[v]=k end local o={}
 local function corto(x) return (x:gsub("%-science%-pack","")) end
 o.hora=string.format("%.1f",game.tick/216000) o.inv=f.current_research and {corto(f.current_research.name),math.floor(100*f.research_progress)} o.cola={} for _,t in pairs(f.research_queue) do o.cola[#o.cola+1]=t.name end
 o.tec={} o.hacer={} for _,t in pairs(f.technologies) do if t.enabled and not t.researched then local ok=true for _,r in pairs(t.prerequisites) do if not r.researched then ok=false end end if ok then local g=t.prototype.research_trigger if g then local q=g.item or g.entity or g.fluid or g.entities if type(q)=="table" then if q.name then q=q.name elseif q[1] then local u={} for _,x in ipairs(q) do u[#u+1]=type(x)=="table" and x.name or tostring(x) end q=table.concat(u,"/") end end o.hacer[#o.hacer+1]=t.name.." ("..g.type.." "..(g.count or 1).." "..tostring(q or "?")..")" else local c={} for _,i in pairs(t.research_unit_ingredients) do c[#c+1]=corto(i.name) end table.sort(c) local k=table.concat(c,"+") o.tec[k]=o.tec[k] or {} table.insert(o.tec[k],t.name.." x"..t.research_unit_count) end end end end
 o.gasta={} for _,t in pairs(f.research_queue) do for _,i in pairs(t.research_unit_ingredients) do o.gasta[corto(i.name)]=1 end end
 o.tope=0 local ct=f.current_research if ct then for _,e in pairs(s.find_entities_filtered{force=f,type="lab"}) do o.tope=o.tope+e.prototype.get_researching_speed(e.quality)*(1+(e.speed_bonus or 0))*3600/ct.research_unit_energy end end
 o.plan={} for k,t in pairs(f.research_queue) do local c={} for _,i in pairs(t.research_unit_ingredients) do c[corto(i.name)]=i.amount end o.plan[k]={t.name,t.research_unit_count*(1-(k==1 and f.research_progress or t.saved_progress or 0)),t.research_unit_energy/3600,c} end
 o.vel=0 o.hay={} local function suma(i,c) if i:find("science%-pack$") then local k=corto(i) o.hay[k]=(o.hay[k] or 0)+c end end
 for _,e in pairs(s.find_entities_filtered{force=f,type="lab"}) do o.vel=o.vel+e.prototype.get_researching_speed(e.quality)*(1+(e.speed_bonus or 0)) for _,i in pairs(e.get_inventory(defines.inventory.lab_input).get_contents()) do suma(i.name,i.count) end end
 for _,e in pairs(s.find_entities_filtered{force=f,type={"transport-belt","underground-belt","splitter"}}) do for l=1,e.get_max_transport_line_index() do for _,i in pairs(e.get_transport_line(l).get_contents()) do suma(i.name,i.count) end end end
 for _,e in pairs(s.find_entities_filtered{force=f,type={"container","logistic-container"}}) do for _,i in pairs(e.get_inventory(defines.inventory.chest).get_contents()) do suma(i.name,i.count) end end
 o.labs={} o.packs={} o.grupos={} for _,e in pairs(s.find_entities_filtered{force=f,type="lab"}) do local k=n[e.status] local c,ya={},{} for _,i in pairs(e.get_inventory(defines.inventory.lab_input).get_contents()) do c[#c+1]=corto(i.name) ya[i.name]=true end if f.current_research and (e.status==defines.entity_status.working or e.status==defines.entity_status.low_power) then for _,i in pairs(f.current_research.research_unit_ingredients) do if not ya[i.name] then c[#c+1]=corto(i.name) end end end o.grupos[#o.grupos+1]={e.prototype.get_researching_speed(e.quality)*(1+(e.speed_bonus or 0)),c,k} o.labs[k]=(o.labs[k] or 0)+1 for _,i in pairs(c) do o.packs[i]=(o.packs[i] or 0)+1 end end
 local st=f.get_item_production_statistics(s) o.flujo={} local vis={} for k in pairs(st.input_counts) do vis[k]=1 end for k in pairs(st.output_counts) do vis[k]=1 end for k in pairs(vis) do local a=st.get_flow_count{name=k,category="input",precision_index=P} local b=st.get_flow_count{name=k,category="output",precision_index=P} if a>=.5 or b>=.5 then o.flujo[#o.flujo+1]={k,math.floor(a+.5),math.floor(b+.5)} end end table.sort(o.flujo,function(a,b) return a[2]+a[3]>b[2]+b[3] end)
 local r={} for _,e in pairs(s.find_entities_filtered{force=f,type={"assembling-machine","furnace"}}) do local q=e.get_recipe() or (e.type=="furnace" and e.previous_recipe and e.previous_recipe.name) q=q and prototypes.recipe[q.name or q] if q then local k=q.name r[k]=r[k] or {n=0,w=0,falta=0,llena=0,pide={}} r[k].n=r[k].n+1 local z=n[e.status] if z=="working" then r[k].w=r[k].w+1 elseif z=="full_output" then r[k].llena=r[k].llena+1 else r[k].falta=r[k].falta+1 if z=="no_fuel" then r[k].pide.fuel=1 elseif z=="no_power" then r[k].pide.power=1 end for _,i in pairs(q.ingredients) do local h=i.type=="fluid" and e.get_fluid_count(i.name) or e.get_item_count(i.name) if h<i.amount then r[k].pide[i.name]=1 end end end end end o.maq=r
 local g=s.find_entities_filtered{force=f,type="generator"} local cap=0 for _,e in pairs(g) do local ok,x=pcall(function() return e.prototype.get_max_power_output(e.quality)*60/1e6 end) x=ok and x or .9 local z=n[e.status] if z=="no_input_fluid" or z=="no_fuel" or z=="not_plugged_in_electric_network" then o.muda=(o.muda or 0)+x else cap=cap+x end end o.cap=cap o.sol=0 for _,e in pairs(s.find_entities_filtered{force=f,type="solar-panel"}) do local ok,x=pcall(function() return e.prototype.get_max_energy_production(e.quality)*60/1e6 end) o.sol=o.sol+(ok and x or .06) end o.acc=0 o.acccap=0 for _,e in pairs(s.find_entities_filtered{force=f,type="accumulator"}) do if e.electric_network_id then o.acc=o.acc+e.energy/1e6 local ok,b=pcall(function() return e.electric_buffer_size end) o.acccap=o.acccap+(ok and b or 5e6)/1e6 end end local redes={} for _,q in pairs{g,s.find_entities_filtered{force=f,type="solar-panel"}} do for _,e in pairs(q) do if e.electric_network_id then redes[e.electric_network_id]=1 end end end for _,e in pairs(s.find_entities_filtered{force=f,type="electric-pole"}) do local id=e.electric_network_id if id and redes[id]==1 then redes[id]=2 local z=e.electric_network_statistics local b=0 for k in pairs(z.output_counts) do b=b+z.get_flow_count{name=k,category="output",precision_index=defines.flow_precision_index.one_minute} end o.mw=(o.mw or 0)+b*60/1e6 end end
 o.menas={} local d=0 for _,e in pairs(s.find_entities_filtered{force=f,type="mining-drill"}) do local t=e.mining_target if t then local m=o.menas[t.name] or {0} m[1]=m[1]+1 o.menas[t.name]=m else d=d+1 end end o.secos=d
 rcon.print(helpers.table_to_json(o))'''
DENTRO = '''local n={} for k,v in pairs(defines.entity_status) do n[v]=k end local r={} for _,e in pairs(game.surfaces.nauvis.find_entities_filtered{force="player",type={"assembling-machine","furnace","mining-drill","generator","boiler","lab"},area={{%d,%d},{%d,%d}}}) do local otra=false for _,p in pairs{%s} do if math.abs(p[1]-e.position.x)<1 and math.abs(p[2]-e.position.y)<1 then otra=true end end if not otra then local q=(e.type=="assembling-machine" or e.type=="furnace") and (e.get_recipe() or (e.type=="furnace" and e.previous_recipe and e.previous_recipe.name)) local k=q and (q.name or q) or (e.type=="furnace" and "idle furnace" or e.name) if type(k)~="string" then k=k.name end local z=r[k] or {n=0,w=0,llena=0,hecho=0,otros={},falta={}} r[k]=z z.n=z.n+1 local s=n[e.status]
 if q then local c=1 local p=prototypes.recipe[k] if p and p.main_product then c=p.main_product.amount or 1 elseif p and #p.products==1 then c=p.products[1].amount or 1 end z.hecho=z.hecho+e.products_finished*c end
 if s=="working" or s=="normal" or s=="low_power" then z.w=z.w+1 elseif s=="full_output" or s=="waiting_for_space_in_destination" or s=="not_plugged_in_electric_network_x" then z.llena=z.llena+1 else z.otros[s]=(z.otros[s] or 0)+1 local p=q and prototypes.recipe[k] if p then for _,i in pairs(p.ingredients) do local h=i.type=="fluid" and e.get_fluid_count(i.name) or e.get_item_count(i.name) if h<i.amount then z.falta[i.name]=(z.falta[i.name] or 0)+1 end end end end end end rcon.print(helpers.table_to_json(r))'''
DENTRO_SOLAR = '''local s,n=game.surfaces.nauvis,{} for k,v in pairs(defines.entity_status) do n[v]=k end local r={} for _,q in pairs(helpers.json_to_table(%s)) do local e=s.find_entity(q[1],{q[2],q[3]}) if e then local z=r[q[1]] or {n=0,w=0,llena=0,hecho=0,otros={},falta={}} r[q[1]]=z z.n=z.n+1 local st=n[e.status] or "" if e.electric_network_id and (e.type=="solar-panel" or st=="fully_charged" or st=="charging" or st=="discharging" or st=="normal" or st=="working" or st=="low_power" or st=="no_power") then z.w=z.w+1 else st=st~="" and st or "not_plugged_in_electric_network" z.otros[st]=(z.otros[st] or 0)+1 end end end rcon.print(helpers.table_to_json(r))'''
d_ = lambda x: x if isinstance(x, dict) else {}
l_ = lambda x: x if isinstance(x, list) else []

PREVISION = 60       # minutos de investigación que tiene que quedar encaminada al terminar
TOPE_ESTADO = 7500   # letras máximas de un estado; algunos clientes MCP cortan salidas más largas
TOPE_MAX = 8500      # tope duro de un estado: por encima el cliente MCP lo corta y deja ciega a la IA
PRUEBA = 15          # minutos de juego que una obra tiene que seguir funcionando antes de darla por buena
class Partida:
    ini = None          # lo que investigaban los laboratorios la primera vez que se miraron
    def __init__(self):
        p = config.puerto("partida_rcon"); self.C = Consulta(p); self.T = Terreno(p); self.W = Mundo(self.C, self.T); self.W._corre = lambda *a, **k: self.corre(*a, **k); nuevo = self.W.mod("empieza").get("nuevo")
        self.H = Herramientas(self.C); self.H.cintas = self.cintas_pagables; self.vel = config.lee()["partida"]["velocidad"]; self.avisado = False; self.obra = None; self.pausa()
        if nuevo: self.corre(.05)          # el mapa explorado no aparece hasta que pasa algún instante
    def pausa(self): self.W.L("game.tick_paused=true rcon.print(1)")

    # --- lo que ve
    @staticmethod
    def _es_solar(f): return f["clase"] == "power" and (bool(f.get("solar")) or any(p[0] == "solar-panel" for p in f.get("piezas", ())))
    def dentro(self):
        """{fábrica: {receta: cuántas trabajan, cuántas están llenas, qué les falta y cuánto llevan hecho}}"""
        def ajenas(n, c):      # las máquinas de otra construcción pegada a esta no son suyas
            return [q[1:3] for k, g in self.W.F.items() if k != n for q in g.get("piezas", ()) if c[0] - 3 < q[1] < c[2] + 3 and c[1] - 3 < q[2] < c[3] + 3 and not re.search("belt|pole|inserter|pipe|splitter|rail|chest", q[0])]
        def uno(n, f):
            if f.get("silo") or f["clase"] == "wall" or es_lanzallamas(f) or es_campo(f): return {}
            if self._es_solar(f):
                P = [p[:3] for p in f.get("piezas", ()) if p[0] in ("solar-panel", "accumulator")]
                return d_(self.W.J(DENTRO_SOLAR % texto_lua(P))) if P else {}
            return d_(self.W.J(DENTRO % (*f["caja"], ",".join(f"{{{x},{y}}}" for x, y in ajenas(n, f["caja"])))))
        return {n: uno(n, f) for n, f in self.W.F.items()}
    @staticmethod
    def ritmo_mina(f, D):
        """Lo que puede sacar ahora una mina: cuentan los taladros o bombas que siguen en pie y con mineral debajo."""
        puestos = sum("mining-drill" in p[0] or p[0] == "pumpjack" or (bool(f["sale"]) and f["sale"]["tipo"] == "pipe" and p[0] != "pump" and not any(z in p[0] for z in ("pipe", "pole", "belt", "splitter", "rail", "chest", "wall", "gate"))) for p in f["piezas"]); vivos = sum(m["n"] - d_(m["otros"]).get("no_minable_resources", 0) for m in D.values())
        return round(f["por_min"] * min(1, vivos / puestos)) if puestos else f["por_min"]
    def _rec_de(self, f, D=()):
        """La receta con la que esa fábrica hace lo suyo: si hay varias posibles, la que de verdad está puesta en sus máquinas."""
        if f.get("refineria"): return "advanced-oil-processing"
        r = self.C.receta(f["item"]) or f["item"]
        return r if not len(D) or r in D or f["item"] in D else next((k for k in getattr(self.C, "recetas", lambda i: ())(f["item"]) if k in D), r)
    @staticmethod
    def _cr_espera(k, v, cerradas):
        flu = {"heavy-oil-cracking": "heavy-oil", "light-oil-cracking": "light-oil"}.get(k)
        return bool(flu and flu in cerradas and d_(v["otros"]) and set(d_(v["otros"])) <= {"fluid_ingredient_shortage", "no_ingredients"} and set(d_(v["falta"])) <= {flu})
    def fallos(self, dentro=None, refs=None, silos=None):
        """Construcciones nuestras que no funcionan, y por qué."""
        dentro = dentro or self.dentro(); r = {}; rotas = self.W.caidos(); pel_c = self.W.peligro_caidos(rotas) if rotas and hasattr(self.W, "peligro_caidos") else {}; cortes = self.W.sin_cinta(); solas = Counter(q[4] for q in self.W.sin_poste()); largos = self.W.tubos_largos() if hasattr(self.W, "tubos_largos") else {}
        bala = None; paradas = {}
        for n, f in self.W.F.items():
            if es_campo(f):
                k = self.W.minas_vivas(n)
                if f['por_min'] and 2 * k <= f['por_min']: r[n] = self.W.texto_minas(n, k)
                continue
            if f["clase"] == "wall":
                if n in rotas: r[n] = f"{len(rotas[n])} pieces missing" + (f" within range of {pel_c[n][2]}" if n in pel_c else "; repair puts them back")
                continue
            if es_lanzallamas(f):
                q = self.W.torretas(n); texto, falta = self.W.estado_combustible(f, q)
                problemas = [f"{len(rotas[n])} pieces missing" + (f" within range of {pel_c[n][2]}" if n in pel_c else "; repair puts them back")] if n in rotas else []
                if falta: problemas.append(largos.get(n, texto))
                if problemas: r[n] = ". ".join(problemas)
                continue
            D = dentro[n]; fal = [i for i in self.W.entradas(f) if i not in f["conectado"]]
            laser = f["clase"] == "defence" and f["item"] == "laser-turret"
            sin_luz = self.W.torretas(n)["sin_luz"] if laser else 0
            for i in [i for i in fal if self.W.alimenta(n, i)]: fal.remove(i); f["conectado"].append(i)      # lo apuntaron mal partidas de versiones anteriores
            # los postes de una vecina también valen: si sus máquinas trabajan y a ninguna le falta luz, ya está conectada
            if "power" not in f["conectado"] and f["clase"] in ("factory", "mine", "labs") and any(m["w"] or m["llena"] for m in D.values()) and not any(d_(m["otros"]).get("no_power") for m in D.values()) and not self.W.sin_luz(n): f["conectado"].append("power"); self.W.guarda()
            if f.get("refineria") and fal and (m_r := D.get("advanced-oil-processing")) and (m_r["w"] or m_r["llena"]):
                for i in list(fal): fal.remove(i); f["conectado"].append(i)
                self.W.guarda()
            if n in rotas:
                piez = ", ".join(f"{k} {i}" for i, k in Counter(e["name"] for e in rotas[n]).most_common())
                if n in pel_c: d, ra, nom = pel_c[n][:3]; k_ = self._en_fuego(pel_c[n], rotas[n]); r[n] = f"enemies destroyed {piez} of it, {k_}inside range of an enemy nest or worm ({nom} {d:.0f} tiles away{f', range {ra:.0f} plus a margin of 2.5' if ra else ''}): repair will not rebuild {'those' if k_ else 'them'} in its fire (use clear_nests near {n}, or dismantle {n})"
                else: r[n] = f"{'enemies' if any(e.get('enemigo') for e in rotas[n]) else 'something, not enemies,'} destroyed {piez} of it: repair puts them back"
                if sin_luz: r[n] += f". {sin_luz} of its standing laser turrets get no electricity"
                continue
            if f.get("silo"):
                q = silos[n] if silos is not None else self.W.estado_silo(n)
                if "partes" not in q: r[n] = "the rocket silo is missing"
                elif not q["cohete"]:
                    if q["sin_luz"] or self.W.sin_luz(n): r[n] = "it has no power at the silo or its inserters"
                    elif q["parado"] and q.get("faltan"): r[n] = "missing " + ", ".join(sorted(q["faltan"]))
                if n not in r and n in cortes: r[n] = f"{len(cortes[n])} belts are missing from its input lines: use repair"
                continue
            if f["clase"] in ("factory", "mine", "power", "labs") and (not D or self._es_solar(f) and "solar-panel" not in D):
                if self._es_solar(f): r[n] = "it has no solar panels left, and repair does not know them: dismantle it, which returns its poles" + (" and accumulators" if "accumulator" in D else "") + ", and build it again if you need it"
                else: r[n] = "it has no machines left" + (", and there is no ore left under them: dismantle it and place a mine elsewhere" if n in (getattr(self.W, "agotados", None) or {}) else f", and repair does not know them: dismantle it, which returns its {'pipes' if f['sale'] and f['sale']['tipo'] == 'pipe' else 'belts'} and poles, and build it again if you need it")
                continue
            if laser:
                if sin_luz: r[n] = f"{sin_luz} of its laser turrets get no electricity"
            elif "power" not in f["conectado"]: r[n] = "it is not connected to the base power network" if self._es_solar(f) else "it has no power"
            elif fal and not (f["clase"] == "power" and any(m["w"] for m in D.values())): r[n] = "not connected: " + ", ".join(fal)
            elif any(p[0] == "pump" for p in f.get("piezas", ())) and (zb := self.W.sin_luz(n, {"pump"})):
                r[n] = f"{len(zb)} pump{'s' * (len(zb) != 1)} of its pipeline, around ({zb[0][0]:.0f},{zb[0][1]:.0f}), {'have' if len(zb) != 1 else 'has'} no electricity: " + (f"use power on {n} again, it puts the missing poles" if solas[n] else f"use power on {n} again, or check the poles along the line")
            elif n in largos: r[n] = largos[n]
            elif f["clase"] == "factory":
                m = D.get(self._rec_de(f, D)) or D.get(f["item"])
                if not m or not m["hecho"]:      # si es que no le llega luz, eso es lo que hay que decir: lo dice la línea de la luz, más abajo
                    if not any(d_(q["otros"]).get("no_power") for q in D.values()): r[n] = f"it has made no {f['item']} yet"
                elif m and not m["w"] and not m["llena"]: 
                    q = self._raiz_falta(f, D, d_(m["falta"])); dentro_ = [i for i in d_(m["falta"]) if i not in q]
                    if q: paradas[n] = q; r[n] = f"it is stopped now: too little {' and '.join(q)} reaches it" + (f", so it cannot make its own {', '.join(dentro_)}" if dentro_ else "")
                    else: r[n] = f"it is stopped now: {', '.join(d_(m['otros'])) or 'not working'}" + (f" (missing {', '.join(d_(m['falta']))})" if d_(m["falta"]) else "")
                elif f.get("refineria") and not m["w"] and m["llena"]:
                    er = (refs.get(n) if refs is not None else None) or self.W.estado_refineria(n); tq = d_(er.get("tanques"))
                    g_amt, g_cap = tq.get("petroleum-gas", [0, 25000]); low = [k for k in ("heavy-oil", "light-oil") if k in tq and tq[k][0] < 8000]
                    if g_amt >= .9 * (g_cap or 25000) and low:
                        r[n] = f"petroleum-gas tank is full so the refineries stopped while {' and '.join(low)} is running low: petroleum-gas needs somewhere to go (plastic-bar, sulfur, or solid-fuel)"
            elif f["clase"] == "defence":
                if (q := self.W.torretas(n))["vacias"]:
                    if bala is None:
                        stock = self.W.mod("materiales") or {}; bala = "uranium-rounds-magazine" if stock.get("uranium-rounds-magazine") else self.W.municion(stock, 1)
                    r[n] = f"{q['vacias']} of its turrets are almost out of ammunition: feed {bala} to {n}, or to \"turrets\", which loads all of them at once"
            elif f["clase"] == "train":
                if (m := self.W.revisa_tren(n)[1]): r[n] = m
                elif (z := self.W.sin_luz(n)): r[n] = f"{len(z)} of its arms, around ({z[0][0]:.0f},{z[0][1]:.0f}), get no electricity"
            elif f["clase"] in ("mine", "power", "labs") and D and not any(m["w"] or m["llena"] for m in D.values()):
                r[n] = "its labs have nothing to research: queue a technology with research" if {k for m in D.values() for k in d_(m["otros"])} == {"no_research_in_progress"} else "none of its machines works: " + ", ".join({k for m in D.values() for k in d_(m["otros"])})
            if n not in r and (z := cortes.get(n)): r[n] = f"{len(z)} belts of its lines are gone, around ({z[0]['x']:.0f},{z[0]['y']:.0f}), so what comes after them gets nothing (broken before anyone was watching, or removed by the player). " + ("Use repair to put them back" if any("dir" in e for e in z) else "Dismantle it and build it again")
            if n not in r and f["clase"] in ("factory", "power") and (k := sum(d_(m["otros"]).get("no_fuel", 0) for m in D.values())) * 2 >= sum(m["n"] for m in D.values() if d_(m["otros"]).get("no_fuel")) > 0:
                r[n] = f"{k} of its machines have no fuel: " + ("too little coal reaches it, so give it more coal (another coal mine, or feed it by hand meanwhile)" if "coal" in f["conectado"] else "connect coal to it or feed it by hand")
            if n not in r and "power" in f["conectado"] and (k := max(solas[n], sum(d_(m["otros"]).get("no_power", 0) for m in D.values()))): r[n] = f"{k} of its machines and arms have no electricity: " + (f"use power on {n} again, it puts the missing poles" if solas[n] else "the poles are there, but the network gives none")
            if f["clase"] == "labs" and D and any("missing_science_packs" in d_(m["otros"]) for m in D.values()):
                r[n] = f"{sum(d_(m['otros']).get('missing_science_packs', 0) for m in D.values())} of its labs lack a science" + "".join(f". {i}{q}" for i in f["conectado"] if i.endswith("science-pack") and not (q := self.W._llegan(i, n)).startswith(", and all"))
        llenas = {k for k, D in dentro.items() if self.W.F[k]["clase"] == "factory" and (m := D.get(self._rec_de(self.W.F[k], D)) or D.get(self.W.F[k]["item"])) and m["llena"] and not m["w"]} if paradas else ()
        for n, q in paradas.items():
            otras = [i for m in dentro[n].values() if not m["w"] for i in d_(m["falta"]) if i in self.W.entradas(self.W.F[n]) and i not in q]; r[n] += (f". It also lacks {', '.join(dict.fromkeys(otras))}" if otras else "")
            tapa = self.W.atascos(n, q) if hasattr(self.W, "atascos") else []; sucio = self.W.restos(n) if hasattr(self.W, "restos") else []
            if tapa: r[n] = f"it is stopped now: its {tapa[0][0]} belt is blocked by {', '.join(tapa[0][2])}, which it does not use and nothing takes off" + (f"; they get in at {tapa[0][3][0]['x']:.0f},{tapa[0][3][0]['y']:.0f}" if tapa[0][3] else "") + ". Use repair: it takes them off the belt" + (" and cuts the leak" if tapa[0][3] else "") + (f". It also lacks {', '.join(dict.fromkeys(otras))}" if otras else "")
            else: r[n] += "".join(self._de_donde(n, i, r, llenas) for i in q[:3])
            if sucio: r[n] += f". Its {sucio[0]['quiere']} pipe holds {sucio[0]['hay']}, which keeps the {sucio[0]['quiere']} out" + (": use repair, which flushes it" if sucio[0]["poco"] else "")
        return r
    def _raiz_falta(self, f, D, falta):
        """De lo que le falta a una fábrica, las entradas suyas que no llegan: lo que hace ella misma por dentro se sigue hasta lo que necesita."""
        ent = set(self.W.entradas(f)); R = getattr(self.C, "d", {}).get("recetas", {}); pila, vistas, q = list(falta), set(), []
        while pila:
            i = pila.pop(0)
            if i in vistas: continue
            vistas.add(i)
            if i in ent: q.append(i); continue
            for k, m in D.items():
                if k == i or i in (R.get(k) or {}).get("p", ()): pila += list(d_(m["falta"])) + (["coal"] if "coal" in ent and d_(m["otros"]).get("no_fuel") else [])
        return q
    def margen_luz(self, d, q):
        """El margen de electricidad: el pico de la última hora contra lo que dan las plantas de noche, y un aviso antes de que se quede corta."""
        pico = max(q["pico"], d.get("mw", 0)); sol = d.get("sol") or 0; cubre = min(1, (d.get("acccap") or 0) / (70 * sol)) if sol else 0; cap = d["cap"] + .7 * sol * cubre      # 70 MJ de acumuladores por MW de panel cubren la noche
        if pico < .05: return ""
        noche = "" if not sol else " on average, with solar panels and accumulators" if cubre > .5 else " at night, without the solar panels"; t = f" Peak of the last hour: {pico:.1f} MW, so {max(cap - pico, 0):.1f} MW are free{noche}."
        if q["todo"] > cap + d.get("sol", 0): t += f" If everything built worked at the same time it would ask for {q['todo']:.0f} MW: what is stopped now will need more when it starts."
        if q["flojas"]: return t + f" PROBLEM: there is not enough electricity now and {q['flojas']} machines and arms work slowly: build another power plant."
        return t + (f" WARNING: that is {100 * pick / cap:.0f} % of what the plants give{noche}: build another power plant before adding more machines." if (pick := min(pico, cap)) > .85 * cap else "")
    def _abastece_silo(self, n):
        """Quién le manda cada cosa al silo, o que nadie."""
        mal = self.fallos(); t = []
        for i in sorted({v for e in self.W.F[n].get("entra") or () for v in e["lados"].values()}):
            t.append(q[2:] if (q := self._de_donde(n, i, mal)) else f"Its {i} comes from a belt of the base that is not one of your constructions" if i in self.W.F[n]["conectado"] else f"Nothing sends it {i} yet: use connect")
        return "\n  " + ". ".join(t) + "." if t else ""
    QUIEN_LO_PONE = {"lab": "labs", "electric-mining-drill": "mine", "boiler": "power_plant", "steam-engine": "power_plant", "offshore-pump": "power_plant", "rocket-silo": "silo", **{f"assembling-machine-{n}": "build" for n in (1, 2, 3)}}
    def _desde_placas(self, i):
        """Lo que cuesta una tanda de la receta contada en placas y materias primas, con todas las piezas de en medio. None si no se hace a mano."""
        D = self.C.d; total, sobra = Counter(), Counter()
        def baja(x, n, nivel):
            r = self.C.receta(x); R = D["recetas"].get(r or "")
            if nivel and (not R or x in D["crudos"] or "smelting" in R["cat"]): total[x] += n; return True
            if nivel > 9 or not R or "crafting" not in R["cat"] or any(g in D["fluidos"] for g in (*R["e"], *R["p"])): return False
            ya = min(n, sobra[x]); sobra[x] -= ya; n -= ya
            if n <= 0: return True
            v = math.ceil(n / R["p"][x] - 1e-9); sobra[x] += v * R["p"][x] - n
            return all(baja(a, v * q, nivel + 1) for a, q in R["e"].items())
        R = D["recetas"].get(self.C.receta(i) or "")
        return (R["p"][i], dict(total)) if R and i in R["p"] and baja(i, R["p"][i], 0) else None
    def _coste_total(self, texto):
        """inspect da la receta de un solo paso; quien suma de memoria las piezas de en medio se equivoca y recoge de más."""
        i = self.C.id(texto)
        if not i: return ""
        t = ""; c = self._desde_placas(i)
        if c:
            sal, tot = c; R = self.C.d["recetas"][self.C.receta(i)]
            if set(R["e"]) != set(tot): t += f"\nAll its parts included, {sal:g} {i} take{'s' if sal == 1 else ''} {', '.join(f'{n:g} {x}' for x, n in tot.items())}; craft makes the parts on the way."
            if R["ok"]:
                falta = self.W.cuentas({i: sal}, fundir=True)[3]
                t += f"\nBy hand right now: " + (f"for {sal:g} you are missing {', '.join(f'{n} {x}' for x, n in falta.items())}." if falta else f"your stock is enough for {sal:g} or more.")
        if i in self.QUIEN_LO_PONE: t += f"\nThe {self.QUIEN_LO_PONE[i]} action puts it on the map and makes by itself the parts that are missing: no need to craft it before."
        return t
    def _en_tu_base(self, texto):
        """Quién hace y quién gasta ese material en la base, para no tener que ir preguntando construcción por construcción."""
        try: i = self.item(texto)
        except NoSePuede: return ""
        F = self.W.F; hacen = [n for n, f in F.items() if f["clase"] in ("factory", "mine", "train") and (f.get("item") == i or i in (f.get("salidas") or {}))]
        gastan = [n for n, f in F.items() if n not in hacen and i in (f.get("conectado") or ())]
        if not hacen and not gastan: return "\nNone of your constructions makes it or takes it."
        mal = self.fallos()
        def lista(L): return ", ".join(n + (f" ({F[n]['item']})" if F[n].get("item") not in (None, i) else "") + (" STOPPED" if n in mal else "") for n in L[:12]) + (f" and {len(L) - 12} more" if len(L) > 12 else "")
        pide = [n for n, m in mal.items() if n in gastan and i in m]
        return f"\nIn your base: made by {lista(hacen) or 'none of your constructions'}; taken by {lista(gastan) or 'none of your constructions'}." + (f" Short of it now: {', '.join(pide[:12])}." if pide else "")
    def _de_donde(self, n, i, mal, llenas=()):
        """Quién le manda esa entrada a la fábrica y cómo está, para saber si hay que arreglar al que la hace o hacer más."""
        L = [k for k, g in self.W.F.items() if n in (g.get("destino"), *g.get("ramas", ())) and (g["item"] == i or i in (g.get("salidas") or {}))]
        if not L and i in self.C.d["fluidos"] and hasattr(self.W, "manda_fluido"): L = self.W.manda_fluido(n, i)
        if not L: return ""
        t = []
        for k in L[:3]:
            g = self.W.F[k]; otras = {z for z in (g.get("destino"), *g.get("ramas", ())) if z and z != n and z in self.W.F}
            t.append(k + (" (it has a problem of its own)" if k in mal else " (its output is full: it makes enough and nothing takes it, so the belt between them does not flow)" if k in llenas else f" (it works, planned for {g['por_min']:g}/min" + (f", and {len(otras)} more construction{'s' * (len(otras) != 1)} take{'s' * (len(otras) == 1)} from it" if otras else "") + ")" if g["item"] == i and g.get("por_min") else " (it works)"))
        return f". Its {i} comes from {', '.join(t)}" + (f" and {len(L) - 3} more" if len(L) > 3 else "")
    @staticmethod
    def maquinas(ents):
        """Cuántas máquinas de cada clase lleva un diseño. Los hornos no llevan receta puesta: se cuentan sin decir de qué."""
        return Counter(f"{e['name']} for {e['recipe']}" if e.get("recipe") else e["name"] for e in ents if e.get("recipe") or "furnace" in e["name"])
    @staticmethod
    def prevision(d):
        """Qué pasará con la cola de investigación: (texto para la IA, problemas, minutos que dura)."""
        P = l_(d.get("plan")); vel = d.get("vel") or 0
        if not P: return "", ["the research queue is empty, so the labs do nothing"], 0
        if not vel: return "", [], 0
        hecho = {a.replace("-science-pack", ""): b for a, b, _ in l_(d["flujo"]) if a.endswith("-science-pack")}; hay = d_(d.get("hay")); t = 0; pide = Counter(); antes = {}; para = None; filas = []; pocos = {}; G = d.get("grupos")
        tot = sum(d_(d.get("labs")).values()); packs = d.get("packs"); w = d_(d.get("labs")).get("working", 0); tiene = lambda k: d_(packs).get(k, 0) if packs is not None else tot          # laboratorios que tienen ahora esa ciencia
        for n, u, e, c in P:
            k0 = min(c, key=tiene, default=None); n0 = tiene(k0) if k0 else tot; f0 = n0 / tot if tot else 0          # solo investigan los que tienen todas sus ciencias a la vez
            if isinstance(G, list): B = [q for q in G if set(c) <= set(l_(q[1]))]; n0 = len(B); f0 = sum(q[0] for q in B) / vel
            m = u * e / vel / (f0 or 1)
            if tot and d_(d.get("labs")).get("no_power", 0) == tot and not para: para = (n, True, "no lab has electricity", "until they get power")
            if not n0 and tot and not para: para = (n, not filas)      # aquí se para: ningún laboratorio las tiene todas
            if n0 < tot and k0 not in pocos: pocos[k0] = (n, t, n0)
            t0, t = t, t + m; pide.update({k: u * v for k, v in c.items()}); filas.append(f"{n} {m:.0f} min ({', '.join(f'{u * v:.0f} {k}' for k, v in c.items())}" + (f"; {f'ONLY {n0} of {tot} labs have' if n0 else 'NO lab has'} {k0 if n0 == tiene(k0) else 'all its sciences together'} now, {'the others cannot work on it' if n0 else f'and the {w} that work now are using up the last packs they took: they stop unless more arrive; this is the time once all labs have them' if w and not filas else 'so it does not advance; this is the time once all labs have them'}" if n0 < tot else "") + ")")
            for k in c:
                if k not in antes and pide[k] > hay.get(k, 0) + hecho.get(k, 0) * t: antes[k] = (n, t0)      # cuándo empieza, no cuándo acaba
        s = "Forecast of the queue at the full speed of the labs you have that hold its sciences (each technology spends a different time per pack): " + "; ".join(filas) + (f". Total {t:.0f} min, then research stops unless you queue more." if not para else f". Total unknown: {para[2] if len(para) > 2 else f'no lab holds all the sciences of {para[0]} together'} now, so research " + ((f"stops when the {w} labs that still work use up their last packs" if w else "is stopped") if para[1] else f"stops when it gets to {para[0]}") + f", {para[3] if len(para) > 3 else 'until those sciences reach the same labs'} (it would then take {t:.0f} min).") + "\nPacks for the whole queue: " + "; ".join(f"{k} needs {v:.0f}, there are {hay.get(k, 0)} on belts, in chests and in labs, made {hecho.get(k, 0)}/min" + (f" -> NOT ENOUGH, it slows down or stops at {antes[k][0]}" if k in antes else "") for k, v in pide.items()) + "."
        mal = [f"the research queue lasts only {t:.0f} minutes, then the labs stop: queue more technologies"] if t < PREVISION and not para else []
        # una ciencia que frena algo que empieza dentro de la previsión
        mal += [f"{k} science is not enough for {n} ({hay.get(k, 0)} left, {hecho.get(k, 0)}/min made), so the labs will slow down or stop there: make more of it, or queue first technologies that do not need it" for k, (n, m) in antes.items() if m < PREVISION]
        sin = set(l_(d.get("sin_sitio")))
        mal += [f"{f'only {q} of {tot} labs have' if q else 'no lab has'} {k} science, which {n} needs in about {m:.0f} min, so the other labs will stand still then: take {k} to more labs ({'their belts have both lanes busy with other sciences, so use labs to add labs with room or feed' if k in sin else 'connect a factory of yours that makes it, or feed'}), or queue first technologies that do not need it" for k, (n, m, q) in pocos.items() if m < PREVISION and q < .8 * tot]
        return s, mal, t
    def _sin_sitio(self, d, tapadas=None):
        """Ciencias de la cola que faltan en laboratorios cuyas cintas ya tienen los dos carriles ocupados."""
        tot = sum(d_(d.get("labs")).values()); packs = d_(d.get("packs")); r = []
        for k in d_(d.get("gasta")):
            if packs.get(k, 0) >= tot: continue
            it = k + "-science-pack"; t = self.W._cintas_labs(it); pobres = [g for g in t["g"] or [] if g.get("sin")]
            con = {tuple(c) for q in self.W.F.values() for z in q.get("carriles", []) if z["item"] == it for c in z["c"]}
            libres = [g for g in pobres if g.get("bloque") and not g.get("boca") or g.get("tiene") or con & {tuple(c[:2]) for c in g["cinta"]} or self.W._carriles(g, it)]
            if pobres and not libres: r.append(k)
            if tapadas is not None:
                falta = {u for g in pobres for u in l_(g.get("faltan"))}
                libre = {u for g in libres for u in l_(g.get("faltan"))}
                if 2 * len(falta - libre) > tot: tapadas.append(k)
        return r
    @staticmethod
    def limite(d):
        """Qué frena la investigación, con la cuenta hecha: antes el modelo tenía que cruzar varios números y se perdía."""
        labs = d_(d.get("labs")); tot = sum(labs.values()); w = labs.get("working", 0); vel = d.get("vel") or 0; hecho = {a: b for a, b, _ in l_(d["flujo"])}; maq = d_(d.get("maq")); hay = d_(d.get("hay")); packs = d_(d.get("packs")); sin = set(l_(d.get("sin_sitio"))); C = {}
        for i, (n, u, e, c) in enumerate(l_(d.get("plan"))):
            for k, v in d_(c).items():
                x = C.setdefault(k, [0, 0]); uso = v * vel / e if e else 0; x[0] = uso if not i else x[0]; x[1] = max(x[1], uso)
        def puede(k):                              # las máquinas paradas con la salida llena también cuentan: arrancan en cuanto haya sitio
            m = maq.get(k + "-science-pack"); h = hecho.get(k + "-science-pack", 0); return h * (m["w"] + m["llena"]) / m["w"] if m and m["w"] and m["llena"] else h
        P = {k: puede(k) for k in C}; ya = [k for k in C if C[k][0]]; l = []
        cortas = [k for k in ya if P[k] < .95 * C[k][0]]; faltan = [k for k in ya if packs.get(k, 0) < tot]
        s = "What limits research now: "; paradas = {"no_power": "have no electricity", "low_power": "have too little electricity", "frozen": "are frozen", "disabled_by_control_behavior": "are switched off", "no_research_in_progress": "have nothing to research"}
        if (z := {k: v for k, v in labs.items() if k in paradas and k != "low_power"}): s += " and ".join(f"{v} of {tot} labs {paradas[k]}" for k, v in z.items()) + ": solve that first, science alone does not start them."
        elif w < tot and faltan:
            s += f"{tot - w} of {tot} labs do not work, because " + " and ".join(f"only {packs.get(k, 0)} of them have {k} science" for k in faltan) + ". "
            tapadas = [k for k in faltan if k in sin]; libres = [k for k in faltan if k not in sin]; cl = [k for k in cortas if k not in sin]; ct = [k for k in cortas if k in sin]
            if tapadas:
                partes = [f"The belts of the labs that lack {', '.join(tapadas)} have both lanes busy with other sciences, so connect cannot bring it to them (use labs to add labs with their own belts, or feed them by hand)."]
                if ct: partes.append(f"Also, too little {', '.join(ct)} is made for all {tot} labs.")
                if cl: partes.append(f"Too little is made of {', '.join(cl)}: make more, and connect it to labs.")
                if (z := [k for k in libres if k not in cl]): partes.append(f"Enough {' and '.join(z)} is made now, but it does not reach every lab yet: wait a few minutes, and if that does not change, connect it to the labs that lack it.")
                s += " ".join(partes)
            else: s += (f"Too little is made of {', '.join(cortas)}: make more, and connect it to labs." + (f" Enough {' and '.join(z)} is made now, but it does not reach every lab yet: wait a few minutes, and if that does not change, connect it to the labs that lack it." if (z := [k for k in faltan if k not in cortas]) else "") if cortas else "Enough is made, so the problem is that it does not reach them: see the labs below, and connect it to the block of labs that lacks it.")
        elif w < tot: s += f"only {w} of {tot} labs work now."
        elif cortas: s += f"THE SCIENCE MADE. All {tot} labs work, but they use up more {', '.join(cortas)} than is made, and live on what was stored. Make more of it before adding labs."
        else:
            f = min((P[k] / C[k][0] for k in ya), default=1); mas = int(tot * f) - tot; f2 = min((P[k] / C[k][1] for k in C if C[k][1]), default=1); luego = "" if f2 >= f * .95 else f" with the current technology, but later ones in the queue use more science per lab, and for them it is enough for only {int(tot * f2)} labs in all" if int(tot * f2) else " with the current technology, but almost none of a science that later ones in the queue need is made"
            s += f"THE LABS. All {tot} work, and enough science is made for them: more science alone changes nothing. " + (f"The science made is enough for about {mas} more labs" + luego + "." if mas > 0 else "To go faster you need more labs and also more science, both.")
        if any(k in faltan and (P[k] > 0 or k + "-science-pack" in l_(d.get("ciencias_hechas"))) for k in l_(d.get("mayoria_sin_sitio"))):
            s += f" A new labs block with {min(tot, 20)} labs has a lane for every science, and dismantling the old groups returns their labs."
        l.append(s + " A science that no lab receives blocks every technology that needs it.")
        if C: l.append("Science per minute, each technology uses it at its own speed: " + "; ".join(f"{k}: {hecho.get(k + '-science-pack', 0):.0f} made" + (f" (up to {P[k]:.0f} if there is room, some machines only wait for it)" if P[k] > hecho.get(k + "-science-pack", 0) else "") + f", the current technology uses {a:.0f} with all labs working" + (f", a later one {b:.0f}" if b > a else "") for k, (a, b) in C.items()) + ".")
        return l
    @staticmethod
    def ritmo(d):
        """Lo que investigan ahora los laboratorios: (velocidad, cuántos trabajan, cuántos hay)."""
        labs = d_(d.get("labs")); tot = sum(labs.values()); w = labs.get("working", 0); G = d.get("grupos"); return (sum(q[0] for q in G if q[2] == "working") if isinstance(G, list) else (d.get("vel") or 0) * w / tot if tot else 0, w, tot)
    def estado(self):
        if not self.ini: self.W.instante()      # al abrir una partida, lo que muestran las máquinas puede ser viejo
        self.C.refresca(); d = self.W.J(ESTADO); self.ini = self.ini or self.ritmo(d); l = [f"Game time {d['hora']} h."]
        for n, f in self.W.F.items():
            if f.get("silo") and self.W.estado_silo(n).get("listo"): l.append(f"ROCKET READY: the rocket of {n} is built and waiting. Use launch with factory {n}.")
        mano = self.W.mod("mano")
        if mano["segundos"] >= 120:
            largos = ", ".join(f"{i} {mano['hechas'][i]:.0f}" for i, _ in Counter(mano["tiempos"]).most_common(4)); l.append(f"Hand crafting in the last hour: {mano['segundos'] / 60:.0f} min ({largos}).")
        if (n_t := self._terminadas()): l.append(n_t)
        l.append(f"Research: {d['inv'][0]} at {d['inv'][1]}%; queue: {', '.join(l_(d['cola'])) or 'empty'}." if d.get("inv") else "Research: NOTHING is being researched; the queue is empty.")
        labs = d_(d["labs"]); tot = sum(labs.values()); l.append(f"Labs: {tot} ({', '.join(f'{v} {k}' for k, v in labs.items())}). Science packs inside them: {', '.join(f'{k} in {v} labs' for k, v in d_(d['packs']).items()) or 'none'}." if tot else f"Labs: none on the map{self._labs_guardados()}; place them with the labs action.")
        if tot and d_(d.get("gasta")):
            d["mayoria_sin_sitio"] = []; d["sin_sitio"] = self._sin_sitio(d, d["mayoria_sin_sitio"])
            if d["mayoria_sin_sitio"]: d["ciencias_hechas"] = list(self.W._ciencias_labs()[0])
        if d.get("inv") and tot: l += self.limite(d)
        if d.get("inv"): l.append(f"Sciences that the queued research uses: {', '.join(d_(d['gasta']))}.")
        if tot and (pre := self.prevision(d)[0]): l += pre.split("\n")
        l.append("Technologies available now to research, grouped by the science packs they use up (x10 = 10 packs of each):"); l += [f"- use {k.replace('+', ' + ')} packs: {', '.join(v)}" for k, v in d_(d["tec"]).items()] or ["- none"]
        cf = self.C.d.get("con_fluido") or {}; d["hacer"] = [h + (" [no tool of yours can do this]" if h.startswith(tuple(f"{h.split(' (')[0]} (mine-entity {n} {o})" for o in cf for n in [h.split("mine-entity ")[-1].split(" ")[0]])) else "") for h in l_(d["hacer"])]      # menas que piden un fluido: mine no las saca
        if l_(d["hacer"]): l.append("Technologies unlocked by doing something: " + ", ".join(d["hacer"]))
        l.append("Production (made / used per minute, average of the last 10 min, hand work included): " + ("; ".join(f"{a} {b}/{c}" for a, b, c in l_(d["flujo"])[:38]) or "nothing"))
        l.append("Machines by recipe at this very moment, base and your factories together (working/total). Idle with enough made is good: they start again by themselves when somebody takes more: " + ("; ".join(f"{k} {v['w']}/{v['n']}" + (f" ({v['falta']} lack {', '.join(d_(v.get('pide'))) or 'input'})" if v["falta"] else "") + (f" ({v['llena']} idle, enough made)" if v["llena"] else "") for k, v in sorted(d_(d["maq"]).items(), key=lambda q: -q[1]["n"])) or "none"))
        muda = f" Another {d['muda']:.1f} MW is built but gives nothing: its engines get no steam or are not connected." if d.get("muda") else ""
        mj = lambda v: f"{v:.0f}" if v >= 10 else f"{v:.1f}"
        sol = f" of steam, solar panels ({d['sol']:.1f} MW at midday, {d['sol'] * 0.7:.1f} MW average) and accumulators ({mj(d.get('acc', 0))}/{mj(d['acccap'])} MJ)" if d.get("sol") and d.get("acccap") else f" of steam, and solar panels that give {d['sol']:.1f} MW at midday and nothing at night" if d.get("sol") else f" of steam, and accumulators ({mj(d.get('acc', 0))}/{mj(d['acccap'])} MJ)" if d.get("acccap") else ""
        pide = " Nothing asks for electricity now, which does not mean that the plants fail: they burn and give only what the machines use." if d.get("mw", 0) < .05 and d["cap"] and tot else ""
        margen = self.margen_luz(d, self.W.mod("luz")) if d["cap"] else ""
        l.append(f"Power: {d.get('mw', 0):.1f} MW used of {d['cap']:.1f} MW capacity{sol}.{muda}{pide}{margen} Drills on ore: {', '.join(f'{k} {v[0]}' for k, v in d_(d['menas']).items()) or 'none'}; {d['secos']} drills with nothing left to mine.")
        M = sorted(d_(self.W.mod("materiales")).items(), key=lambda q: -q[1]); l.append(("Stock (chests, inventories, finished items piling up inside machines, and unconnected output belts): " if len(M) <= 40 else f"Stock (chests, inventories, finished items piling up inside machines, and unconnected output belts), the 40 largest of {len(M)} kinds: ") + (", ".join(f"{a} {b}" for a, b in M[:40]) or "empty"))
        if not d["cap"] and not muda and not d.get("sol"):                           # sin electricidad no hay investigación: la lista entera, para no ir a por cada cosa por separado
            c = {"offshore-pump": 1, "boiler": 1, "steam-engine": 2, "burner-inserter": 1, "pipe": 4, "small-electric-pole": 12, "automation-science-pack": 10, "stone-furnace": 1, **({} if tot else {"lab": 1, "transport-belt": 40, "inserter": 1})}
            f = {i: -(-n * 5 // 4) for i, n in self.W.cuentas(c, fundir=True, forzar=False, todo=True)[3].items() if n > 0}; f["coal"] = f.get("coal", 0) + 50
            abre = [q for i in ("offshore-pump", "lab") if not self.C.d["recetas"].get(i, {}).get("ok") and (t := self.C.tec.get(i)) and (q := self.W.abre_haciendo(t))]; abre = f" ({'; '.join(abre)})" if abre else ""
            l.append("There is no electricity yet, and labs need it. To start research by hand you need a power plant (power_plant with mw 1.8: one boiler, 2 steam engines, pump), " + ("" if tot else "a lab, ") + f"poles and 10 automation-science-pack. With what you have, still to gather for ALL of it, fuel included: about {', '.join(f'{n} {i}' for i, n in f.items())}. Gather each one in a single action, craft 1 more stone-furnace (the boiler takes one and you still need another to smelt), craft the plates in one go{abre}, then power_plant, labs, power for both, feed coal to the plant, craft and feed the packs, and research.")
        pel_c = self.W.peligro_caidos(C) if (C := self.W.caidos()) else {}
        ene = self.W.J(combate.DATOS); q_a = self.W.mod("caidos")
        if ene["evo"] >= .1 or l_(q_a.get("ataques")): l.append(combate.resumen(ene, l_(q_a.get("ataques")), self.W.sitios_atacados(l_(q_a.get("sitios")))))
        if (q_b := combate.municion(ene, d_(self.W.mod("materiales")))): l.append(q_b)
        nota_c = "repair will not rebuild pieces inside range of an enemy nest or worm: use clear_nests or dismantle them." if pel_c and set(C) <= set(pel_c) else "repair puts safe pieces back if you have the materials (it skips pieces inside enemy nest or worm range: use clear_nests), and defend puts turrets where a construction was attacked." if pel_c else "repair puts everything back if you have the materials, and defend puts turrets where a construction was attacked."
        if C: l.append(f"{'ENEMIES HAVE' if any(e.get('enemigo') for L in C.values() for e in L) else 'SOMETHING, NOT ENEMIES, HAS'} DESTROYED {sum(map(len, C.values()))} of your pieces, now missing: " + "; ".join(f"{n or 'rest of the base'} {', '.join(f'{k} {i}' for i, k in Counter(e['name'] for e in L).most_common(4))}{f' and {z} more' if (z := len(L) - sum(k for _, k in Counter(e['name'] for e in L).most_common(4))) else ''}" for n, L in C.items()) + ". Each one is marked with a ghost that keeps its place. A cut pole or belt also stops what comes after it. " + nota_c)
        self._rotas = set(C)
        if (G := getattr(self.W, "agotados", None)): l.append("Destroyed and NOT marked, because no ore is left under them: " + "; ".join(f"{n or 'rest of the base'} {', '.join(f'{k} {i}' for i, k in Counter(e['name'] for e in L).items())}" for n, L in G.items()) + ".")
        l.append(("Your constructions (their required power and inputs are connected, and nothing is stopped, unless their line says so):" if self.W.F else "Your constructions: none yet.") + self.a_medias()); D = self.dentro(); carga = self._carbon(); reserva = self.W.reservas(); secas = {n: sum(map(len, r.values())) for n, r in reserva.items() if n and not any(a > 0 for L in r.values() for a, _, _ in L)}; refs = {n: self.W.estado_refineria(n) for n, f in self.W.F.items() if f.get("refineria")}; silos = {n: self.W.estado_silo(n) for n, f in self.W.F.items() if f.get("silo")}; mal = {n: q for n, q in self.fallos(D, refs, silos).items() if n not in secas or n in C}; breves, medias, filas, cortos = {}, {}, {}, {}
        def usan(n):
            u = []
            while mas := [k for k, q in self.W.F.items() if q.get("via") in (n, *u) and k not in u]: u += mas
            return u
        for n, f in self.W.F.items():
            if es_campo(f):
                filas[n] = len(l); cortos[n] = f"{n} land mine field"
                l.append(f"- {n}: " + (f"PROBLEM: {mal[n]}" if n in mal else self.W.texto_minas(n)) + ".")
                continue
            if f["clase"] == "wall":
                filas[n] = len(l); cortos[n] = f"{n} wall around {f['destino']}"; l.append(f"- {n}: {self.W.texto_muro(n, len(C.get(n, ())))}." + (f" Within range of {pel_c[n][2]}." if n in pel_c else ""))
                if n not in mal: breves[n] = cortos[n]
                continue
            if es_lanzallamas(f):
                filas[n] = len(l); cortos[n] = f"{n} flamethrower turrets"; q = self.W.torretas(n); fuel, _ = self.W.estado_combustible(f, q); protege = f" that protect {f['destino']}" if f.get("destino") else ""
                l.append(f"- {n}: {f['por_min']} flamethrower turrets{protege}, {q['n']} standing, {q['muertos']} enemies killed. {mal.get(n, fuel)}.")
                if n not in mal: breves[n] = cortos[n]
                continue
            if n in silos:
                filas[n] = len(l); cortos[n] = f"{n} rocket silo"
                l.append(f"- {n}: rocket silo {self.W.donde(n)}, {self.W.texto_silo(silos[n])}.")
                if n in mal: l.append(f"  PROBLEM: {mal[n]}.")
                continue
            c = f["conectado"]; ent = self.W.entradas(f); fal = [i for i in ent if i not in c]; sitio = self.W.donde(n); u = usan(n); via = f.get("via"); pozo = f["clase"] == "mine" and f["sale"] and f["sale"]["tipo"] == "pipe"; tubo = bool(f["sale"] and f["sale"]["tipo"] == "pipe")
            np_ = sum(p[0] != "pump" and not any(z in p[0] for z in ("pipe", "pole", "belt", "splitter", "rail", "chest", "wall", "gate")) for p in f["piezas"]) if pozo else 0
            es_sol = self._es_solar(f); np_s = sum(p[0] == "solar-panel" for p in f.get("piezas", ())) if es_sol else 0; na_s = sum(p[0] == "accumulator" for p in f.get("piezas", ())) if es_sol else 0
            es_ref = bool(f.get("refineria")); laser = f["clase"] == "defence" and f["item"] == "laser-turret"
            t = {"factory": f"advanced refinery ({f['refineria']['R']} refineries with cracking): makes heavy-oil, light-oil and petroleum-gas (up to {f['por_min']:g}/min gas)" if es_ref else f"makes {f['item']}, planned for {f['por_min']:g}/min", "mine": (f"{np_ or 1} pumpjack{'s' * (np_ != 1)} on {f['item']} wells, up to {self.ritmo_mina(f, D[n]):.0f}/min" if pozo else f"mine of {f['item']}, up to {self.ritmo_mina(f, D[n]):.0f}/min") + (f" ({f['por_min']:g}/min when it was placed)" if self.ritmo_mina(f, D[n]) < f['por_min'] * .99 else ""), "radar": "radar", "blueprint": f"the player's blueprint \"{f.get('plano')}\"", "power": f"solar power plant of {f['por_min']:g} MW average ({np_s} solar panels, {f'{na_s} accumulators' if na_s else 'no accumulators'})" if es_sol else f"power plant of {f['por_min']:g} MW", "junction": f"railway junction, {len(f.get('usa', ()))} of 4 arms in use", "train": f"train line of {f['item']} from {f.get('origen')}, up to {f['por_min']:g}/min", "labs": f"{f['por_min']} labs", "defence": f"{f['por_min']} gun turrets" + (f" that protect {f['destino']}" if f.get("destino") else "")}[f["clase"]]
            filas[n] = len(l); cortos[n] = corto = (f"{n} solar {f['por_min']:g} MW" if es_sol else f"{n} refinery (heavy-oil, light-oil, petroleum-gas)" if es_ref else f"{n} {f['item'] if f['clase'] in ('factory', 'mine', 'train') else f['clase']}{' ' + ('wells' if pozo else f['clase']) if f['clase'] in ('mine', 'train') else ''}") + (f" {self.ritmo_mina(f, D[n]) if f['clase'] == 'mine' else f['por_min']:.4g}/min" if f["sale"] else "") + (" to " + ", ".join([f["destino"], *f.get("ramas", ())]) if f.get("destino") and f["clase"] != "defence" else " to the labs" if "labs" in c else "") + (f" via {via}" if via else "") + (f" ({'pipe' if tubo else 'belt'} used by {', '.join(u)})" if u else "")
            if n in carga: t += carga[n]
            l.append(f"- {n}: {t}, {sitio}." + (f" {self.W.texto_reserva(max(reserva[n].values(), key=len))}." if f["clase"] == "mine" and n in reserva and not (n in secas and n not in mal) else "") + (" Power: NOT connected." if 'power' not in c else " Power: joined to the network, but no electricity arrives." if any(d_(m['otros']).get('no_power') for m in D[n].values()) and not any(m['w'] for m in D[n].values()) else "") + (f" Connected inputs: {', '.join(i for i in ent if i in c) or 'none'}." if fal else f" Takes {', '.join(ent)}." if ent else "") + (f" NOT connected: {', '.join(fal)}." if fal else "")
                     + ("" if f["clase"] in ("power", "labs", "radar", "blueprint") else (" Output: goes to the labs" if "labs" in c else f" Output: goes to {f['destino']}{', and branches of its ' + ('pipe' if tubo else 'belt') + ' also feed ' + ', '.join(f['ramas']) if f.get('ramas') else ''}{f' (via {via})' if via else ''}" if f.get("destino") else " Output: not connected") + (f"; {', '.join(u)} also {'use' if len(u) > 1 else 'uses'} its {'pipe' if tubo else 'belt'}" if u else "") + "."))
            cerr = set(l_((refs.get(n) or {}).get("cerradas"))) if es_ref else set()
            if es_ref and (tq := d_((refs.get(n) or {}).get("tanques"))):
                l.append("  Tanks: " + ", ".join(f"{fl} {tq[fl][0]}/{tq[fl][1]} ({100 * tq[fl][0] // max(1, tq[fl][1])}%)" for fl in ("heavy-oil", "light-oil", "petroleum-gas") if fl in tq) + ".")
            quieta = n in mal or any(d_(v["otros"]) and not self._cr_espera(k, v, cerr) for k, v in D[n].items())
            nueva = f["clase"] == "factory" and not f.get("destino") and "labs" not in f["conectado"]      # sin salida conectada: que se vea si ya produce
            if D[n] and (quieta or nueva): l.append("  Inside: " + "; ".join(f"{k} {v['w']}/{v['n']} working" + (f", {v['llena']} idle, enough made" if v["llena"] else "") + (", waiting for pump (>10000)" if self._cr_espera(k, v, cerr) else (", " + ", ".join(f"{b} {a}" for a, b in d_(v["otros"]).items()) if d_(v["otros"]) else "") + (" (missing: " + ", ".join(d_(v["falta"])) + ")" if d_(v["falta"]) else "")) + (f", {v['hecho']} made so far" if v["hecho"] else "") for k, v in D[n].items() if (d_(v["otros"]) and not self._cr_espera(k, v, cerr)) or n in mal or nueva) + ".")
            if f["clase"] == "junction": l[-1] = f"- {n}: {t}, {sitio}."; continue
            if f["clase"] == "defence":
                q = self.W.torretas(n); mun = "" if laser else f"{q['balas']} magazines, "
                if laser: t = f"{f['por_min']} laser turrets" + (f" that protect {f['destino']}" if f.get("destino") else ""); cortos[n] = corto = f"{n} laser turrets"
                l[-1] = f"- {n}: {t}, {sitio}. {q['n']} standing, {mun}{q['muertos']} enemies killed."
            if f["clase"] == "radar": l[-1] += self.W.explora(n)
            if f["clase"] == "train": l.append(f"  Now: {self.W.revisa_tren(n)[0]}.")
            if f.get("cofre"): l[-1] += " A chest beside its belt fills stock."
            suelta = f["clase"] in ("factory", "mine", "train") and not (f.get("destino") or f.get("cofre")) and "labs" not in c
            hechos = sum(v["hecho"] for k, v in D[n].items() if k == self._rec_de(f, D[n])); va = f"  It works, but nothing uses its output yet: connect it to something{'' if tubo else ' (or to stock, for a chest)'}, or dismantle it." if suelta else f"  Works{f' ({hechos} made so far)' if hechos else ''}."
            if f["clase"] == "factory" and not suelta and n not in mal and (m := D[n].get(self._rec_de(f, D[n]))) and m["n"] and m["llena"] == m["n"]: va = f"  Idle now, because its output is full: it makes more only when {'the labs take' if 'labs' in c else 'something takes'} it" + (f" ({hechos} made so far)" if hechos else "") + "."
            if n in mal: l.append(f"  PROBLEM: {mal[n]}.")
            elif n in secas: l.append(f"  Worked out: {self.W.texto_reserva([[0, 0, 0]])[0].lower()}{self.W.texto_reserva([[0, 0, 0]])[1:]}.")
            elif quieta:
                l.append(va)
                if not suelta: medias[n] = corto + " (" + ", ".join(f"{k} {v['w']}/{v['n']} working: " + ", ".join(f"{b} {a}" for a, b in d_(v["otros"]).items()) + (f" (missing {', '.join(d_(v['falta']))})" if d_(v["falta"]) else "") for k, v in D[n].items() if d_(v["otros"]) and not self._cr_espera(k, v, cerr)) + ")"
            else:
                l[-1] += va[1:]
                if not suelta: breves[n] = corto
        fin = [*filas.values(), len(l)][1:]; self.detalle = {n: "\n".join(l[a:b]) for (n, a), b in zip(filas.items(), fin)}
        vetas, otras = self.W.vetas_libres(True)
        if vetas: l.append("Free ore patches known in the explored map (no drills of yours on them): " + "; ".join(vetas) + ". mine uses the nearest one with room.")
        if (o_ := self.menas(reserva, secas)): l.append(o_)
        if otras: l.append("Other free resources known in the explored map (mine places pumpjacks on fluid wells; no tool sets up fluid-mined ores, so the player has to set those up): " + "; ".join(otras) + ".")
        largo = lambda: sum(map(len, l)) + len(l) > TOPE_ESTADO      # una base grande se pliega por partes, sin ocultar ningún problema: algunos programas no dejan leer a la IA un texto más largo
        ver = ' inspect with the name of one, for example "F1", shows all about it.'
        def cambia(pref, txt):
            if (i := next((i for i, q in enumerate(l) if q.startswith(pref)), None)) is not None: l[i] = txt
        if largo() and self.W.F:
            fuera, cola = {i for (n, a), b in zip(filas.items(), fin) if n in breves for i in range(a, b)}, []
            if sum(len(q) + 1 for i, q in enumerate(l) if i not in fuera) + sum(map(len, breves.values())) > TOPE_ESTADO:
                for (n, a), b in zip(filas.items(), fin):
                    if n in medias: fuera |= set(range(a, b))
                if medias: cola.append("These work, but not with all their machines: " + "; ".join(medias.values()) + "." + ("" if breves else ver))
                fuera |= {i for (n, a), b in zip(filas.items(), fin) if n in mal and (n in C or "power" not in self.W.F[n]["conectado"]) for i in range(a, b) if l[i].startswith("  Inside: ")}      # rota o sin luz: que sus máquinas estén paradas no dice nada más
            fuera |= {i for (n, a), b in zip(filas.items(), fin) if n in secas and n not in mal for i in range(a, b)}      # la línea del mineral ya las nombra
            if breves: cola.append("These others work, with everything connected and nothing stopped: " + "; ".join(breves.values()) + "." + ver)
            l = [q for i, q in enumerate(l) if i not in fuera] + cola
        if largo():
            M_ = {k: v for k, v in d_(d["maq"]).items() if v["falta"]}; cambia("Machines by recipe", "Machines by recipe that lack something at this very moment, base and your factories together (working/total): " + ("; ".join(f"{k} {v['w']}/{v['n']} ({v['falta']} lack {', '.join(d_(v.get('pide'))) or 'input'})" for k, v in M_.items()) or "none") + ". The other recipes lack nothing.")
        if largo() and C:
            T_ = Counter(e["name"] for L in C.values() for e in L); top = T_.most_common(6); mas = sum(T_.values()) - sum(k for _, k in top); nc = sum(bool(k) for k in C); rb = [e["name"] for k, L in C.items() if not k for e in L]
            donde = (f" in {nc} construction{'s' * (nc != 1)}" if nc else "") + (f"{' and' if nc else ' in'} the rest of the base ({', '.join(f'{k} {i}' for i, k in Counter(rb).most_common(3))})" if rb else "")
            cambia(("ENEMIES HAVE DESTROYED", "SOMETHING, NOT ENEMIES, HAS DESTROYED"), f"{'ENEMIES HAVE' if any(e.get('enemigo') for L in C.values() for e in L) else 'SOMETHING, NOT ENEMIES, HAS'} DESTROYED {sum(T_.values())} of your pieces{donde}, total missing: {', '.join(f'{k} {i}' for i, k in top)}{f' and {mas} more' if mas else ''}. Each one is marked with a ghost that keeps its place. A cut pole or belt also stops what comes after it. {nota_c}")
        plego = False
        def pliega_mal(solo_c, corto_id=False):
            nonlocal plego
            i = 0
            while i < len(l):
                if l[i].startswith("- ") and (n := l[i][2:].split()[0].rstrip(":")) in mal and n not in silos and (not solo_c or n in C):
                    j = i + 1
                    while j < len(l) and l[j].startswith("  "): j += 1
                    et = n if corto_id else cortos[n] + (" (no electricity)" if n in C and "power" in self.W.F[n]["conectado"] and any(d_(v["otros"]).get("no_power") for v in D[n].values()) and not any(v["w"] for v in D[n].values()) else "")
                    msg = (f"enemies destroyed {len(C[n])} piece{'s' * (len(C[n]) != 1)}, {self._en_fuego(pel_c[n], C[n])}inside range of {pel_c[n][2]} ({pel_c[n][0]:.0f} tiles away{f', range {pel_c[n][1]:.0f} plus a margin of 2.5' if pel_c[n][1] else ''}): repair skips {'those' if self._en_fuego(pel_c[n], C[n]) else 'it'} (use clear_nests or dismantle {n})" if n in pel_c else f"{'enemies' if any(e.get('enemigo') for e in C[n]) else 'something, not enemies,'} destroyed {len(C[n])} piece{'s' * (len(C[n]) != 1)} (repair)") if n in C else mal[n]
                    l[i:j] = [f"- {et}: PROBLEM: {msg}."]; plego = True; i += 1
                else: i += 1
        if largo() and mal and C: pliega_mal(True)
        if largo() and mal: pliega_mal(False)
        if plego and not breves and not medias: l.append(ver.strip())
        if largo() and medias: cambia("These work, but not with all their machines:", "These work, but not with all their machines: " + "; ".join(cortos[n] for n in medias) + "." + ("" if breves else ver))
        if largo() and breves: cambia("These others work, with everything connected and nothing stopped:", "These others work, with everything connected and nothing stopped: " + "; ".join(f"{n} {'solar' if self._es_solar(self.W.F[n]) else self.W.F[n]['item'] if self.W.F[n]['clase'] in ('factory', 'mine', 'train') else self.W.F[n]['clase']}" for n in breves) + "." + ver)
        if largo() and len(vetas) > 6: cambia("Free ore patches known", "Free ore patches known in the explored map (no drills of yours on them): " + "; ".join(vetas[:6]) + f"; and {len(vetas) - 6} more. mine uses the nearest one with room.")
        if largo() and len(otras) > 4: cambia("Other free resources known", "Other free resources known in the explored map (mine places pumpjacks on fluid wells; no tool sets up fluid-mined ores, so the player has to set those up): " + "; ".join(otras[:4]) + f"; and {len(otras) - 4} more.")
        if largo() and len(l_(d["flujo"])) > 15: cambia("Production ", f"Production (made / used per minute, average of the last 10 min, hand work included), top 15 of {len(l_(d['flujo']))}: " + "; ".join(f"{a} {b}/{c}" for a, b, c in l_(d["flujo"])[:15]))
        if largo() and len(M) > 15: cambia("Stock", f"Stock (chests, inventories, finished items piling up inside machines, and unconnected output belts), the 15 largest of {len(M)} kinds: " + ", ".join(f"{a} {b}" for a, b in M[:15]))
        if largo() and d_(d["tec"]):
            for k, v in d_(d["tec"]).items():
                if len(v) > 4: cambia(f"- {k}: ", f"- {k}: {', '.join(v[:4])} and {len(v) - 4} more")
        if largo() and breves: cambia("These others work, with everything connected and nothing stopped:", "These others work, with everything connected and nothing stopped: " + ", ".join(breves) + "." + ver)
        if largo() and mal: pliega_mal(False, True)
        def agrupa(ids, txt):
            quien = set(ids); idx = [i for i, q in enumerate(l) if q.startswith("- ") and ": " in q and q[2:q.index(": ")] in quien]
            if len(idx) < 2: return
            l[idx[0]] = txt
            for i in reversed(idx[1:]): del l[i]
        if largo() and mal and C:
            en_c = [n for n in mal if n not in silos and n in C and n not in pel_c and any(e.get("enemigo") for e in C[n])]
            if len(en_c) > 1: agrupa(en_c, "- Enemies destroyed pieces of these, and repair puts them back: " + ", ".join(f"{n} {len(C[n])}" for n in en_c) + ".")
        if largo() and mal and C:
            ot_c = [n for n in mal if n not in silos and n in C and n not in pel_c and not any(e.get("enemigo") for e in C[n])]
            if len(ot_c) > 1: agrupa(ot_c, "- Something, not enemies, destroyed pieces of these, and repair puts them back: " + ", ".join(f"{n} {len(C[n])}" for n in ot_c) + ".")
        if largo() and mal and pel_c:
            pe_c = [n for n in mal if n not in silos and n in pel_c]
            if len(pe_c) > 1: agrupa(pe_c, "- Enemies destroyed pieces of these, inside range of an enemy nest or worm, so repair skips them (use clear_nests or dismantle): " + ", ".join(f"{n} {len(C[n])}" for n in pe_c) + ".")
        if largo() and mal:
            gr = {}
            for n in mal:
                if n not in C and n not in silos: gr.setdefault(re.sub(rf"\b{re.escape(n)}\b", "each", mal[n]), []).append(n)
            for txt, ids in sorted(gr.items(), key=lambda q: -(len(q[1]) - 1) * (len(q[0]) + 14)):
                if not largo(): break
                if len(ids) > 1: agrupa(ids, f"- {', '.join(ids)}: PROBLEM: {txt}.")
        for i_, q_ in enumerate(l):      # una avería sin decir qué fábrica es obliga a mirarla: se dice lo que hace
            if (z := re.match(r"- (F\d+(?:, F\d+)*)(?=: PROBLEM: )|- (?:Enemies|Something, not enemies,) destroyed pieces of these[^:]*: ", q_)):
                a_, b_ = (0, z.end()) if z[1] else (z.end(), len(q_))
                l[i_] = q_[:a_] + re.sub(r"F\d+", lambda u: f"{u[0]} {self.W.F[u[0]]['item']}" if (self.W.F.get(u[0]) or {}).get("clase") == "factory" else u[0], q_[a_:b_]) + q_[b_:]
        tam = lambda: sum(map(len, l)) + max(0, len(l) - 1)
        pasa = lambda: largo() and tam() > TOPE_MAX
        def recorta(pref, cab, items, sep, cola, total=None, cero=None):
            if not pasa() or not items or (i := next((i for i, q in enumerate(l) if q.startswith(pref)), None)) is None: return
            antes = l[i]; tot = len(items) if total is None else total
            def pon(k): mas = tot - k; l[i] = f"{cab}{sep.join(items[:k])}{f'{sep}and {mas} more' if mas else ''}{cola}" if k else (cero if cero is not None else f"{cab}0, and {tot} more{cola}")
            pon(0)
            if len(l[i]) >= len(antes): l[i] = antes; return
            if pasa(): return
            a, b = 0, len(items)
            while a < b:
                m = (a + b + 1) // 2; pon(m)
                if pasa() or len(l[i]) >= len(antes): b = m - 1
                else: a = m
            pon(a)
        if pasa():
            recorta("Free ore patches known", "Free ore patches known: ", vetas, "; ", " (mine uses the nearest with room; look shows around a point).", cero=f"Free ore patches known: {len(vetas)} patches (mine uses the nearest with room; look shows around a point).")
            recorta("Other free resources known", "Other free resources known: ", otras, "; ", " (mine places pumpjacks on oil wells; look shows around a point).", cero=f"Other free resources known: {len(otras)} patches (mine places pumpjacks on oil wells; look shows around a point).")
            recorta("Stock", f"Stock (largest of {len(M)} kinds): ", [f"{a} {b}" for a, b in M[:15]], ", ", " (status shows more once fewer constructions have problems).", len(M), f"Stock (largest of {len(M)} kinds): {', '.join(f'{a} {b}' for a, b in M[:6])} (status shows more once fewer constructions have problems).")
            fl = l_(d["flujo"])
            recorta("Production ", f"Production (made/used per min, top of {len(fl)}): ", [f"{a} {b}/{c}" for a, b, c in fl[:15]], "; ", " (inspect on a factory shows its machines).", len(fl), f"Production: {len(fl)} items (inspect on a factory shows its machines).")
            recorta("These others work", "These others work: ", list(breves), ", ", "." + ver, cero=f"These others work: {len(breves)} constructions.{ver}")
            if pasa() and medias:
                cambia("These work, but not with all their machines:", "These work, but not with all their machines: " + ", ".join(medias) + "." + ("" if breves else ver))
                recorta("These work, but not with all their machines:", "These work, but not with all their machines: ", list(medias), ", ", "." + ("" if breves else ver), cero=f"These work, but not with all their machines: {len(medias)} constructions." + ("" if breves else ver))
            if pasa():
                sueltas, idx_s, i = [], [], 0
                while i < len(l):
                    if l[i].startswith("- ") and ": " in l[i] and (n := l[i][2:l[i].index(": ")]) in self.W.F and n not in mal:
                        j = i + 1
                        while j < len(l) and l[j].startswith("  "): j += 1
                        sueltas.append(n); idx_s.append((i, j)); i = j
                    else: i += 1
                if sueltas:
                    for a, b in reversed(idx_s[1:]): del l[a:b]
                    l[idx_s[0][0]:idx_s[0][1]] = ["Other working constructions (unconnected output or junctions): " + ", ".join(sueltas) + "." + ("" if breves or medias else ver)]
                    recorta("Other working constructions", "Other working constructions (unconnected output or junctions): ", sueltas, ", ", "." + ("" if breves or medias else ver), cero=f"Other working constructions: {len(sueltas)}." + ("" if breves or medias else ver))
            if pasa() and d_(d["tec"]):
                tk = {f"- {k}: " for k in d["tec"]}; l[:] = [q for q in l if not any(q.startswith(p) for p in tk)]
                it_t = [f"use {k} packs: {', '.join(v[:2])}" + (f" and {len(v) - 2} more" if len(v) > 2 else "") for k, v in d["tec"].items()]
                cambia("Technologies available now", "Technologies available: " + "; ".join(it_t) + ".")
                recorta("Technologies available:", "Technologies available: ", it_t, "; ", ".", cero=f"Technologies available: {sum(map(len, d['tec'].values()))} across {len(it_t)} science groups.")
            if pasa():
                M_ = {k: v for k, v in d_(d["maq"]).items() if v["falta"]}
                if M_: recorta("Machines by recipe", "Machines lacking input: ", [f"{k} {v['w']}/{v['n']}" for k, v in M_.items()], "; ", " (inspect on a factory shows its machines).", cero=f"Machines lacking input: {len(M_)} recipes (inspect on a factory shows its machines).")
                else: cambia("Machines by recipe", "Machines lacking input: none.")
            if pasa() and l_(d["hacer"]): recorta("Technologies unlocked by doing something:", "Technologies unlocked by doing something: ", l_(d["hacer"]), ", ", ".", cero=f"Technologies unlocked by doing something: {len(d['hacer'])}.")
            if pasa() and (i := next((i for i, q in enumerate(l) if q.startswith("Forecast of the queue")), None)) is not None and ". Total " in l[i]: l[i] = "Forecast of the queue: " + l[i].split(". Total ", 1)[1]
            if pasa() and (i := next((i for i, q in enumerate(l) if q.startswith("Packs for the whole queue: ")), None)) is not None: recorta("Packs for the whole queue:", "Packs for the whole queue: ", l[i].split(": ", 1)[1].rstrip(".").split("; "), "; ", ".", cero="Packs for the whole queue: omitted here.")
            if pasa() and (i := next((i for i, q in enumerate(l) if q.startswith("Science per minute, ")), None)) is not None and (Z_ := re.findall(r"([\w-]+): (\d+) made.*?current technology uses (\d+)", l[i])): l[i] = "Science per minute, made / used with all labs working: " + "; ".join(f"{k} {a}/{b}" for k, a, b in Z_) + "."      # los mensajes mandan compararlo: no se quita nunca
            if pasa() and G: recorta("Destroyed and NOT marked", "Destroyed and NOT marked (no ore left): ", [f"{n or 'rest of the base'} {len(L)}" for n, L in G.items()], ", ", ".", cero=f"Destroyed and NOT marked (no ore left): {sum(map(len, G.values()))} pieces.")
            if pasa() and C:
                nc = sum(bool(k) for k in C)
                cambia(("ENEMIES HAVE DESTROYED", "SOMETHING, NOT ENEMIES, HAS DESTROYED"), f"{'ENEMIES HAVE' if any(e.get('enemigo') for L in C.values() for e in L) else 'SOMETHING, NOT ENEMIES, HAS'} DESTROYED {sum(map(len, C.values()))} pieces{f' in {nc} constructions' if nc else ''}. {nota_c}")
            if pasa(): cambia("Your constructions (", "Your constructions:" + self.a_medias())
            if pasa():
                sobra = tam() - TOPE_MAX
                for i in sorted((i for i, q in enumerate(l) if ": PROBLEM: " in q), key=lambda i: -len(l[i].split(": PROBLEM: ", 1)[1])):
                    if sobra <= 0: break
                    cab, msg = l[i].split(": PROBLEM: ", 1)
                    if len(msg) <= 42: continue
                    quita = min(sobra, len(msg) - 42); l[i] = f"{cab}: PROBLEM: {msg[:len(msg) - quita - 14]}... (inspect)."; sobra -= quita
        return "\n".join(l)

    def _carbon(self):
        """Lo que dura el combustible puesto a mano en cada central de vapor."""
        C = {n: {(p[1], p[2]) for p in f["piezas"] if p[0] == "boiler"} for n, f in self.W.F.items() if f["clase"] == "power" and not self._es_solar(f) and "coal" not in f["conectado"]}; C = {n: v for n, v in C.items() if v}
        if not C: return {}
        d = self.W.J('''local o={} for _,e in pairs(game.surfaces.nauvis.find_entities_filtered{name="boiler",force="player"}) do local b=e.burner local j,k=b.remaining_burning_fuel,0 for _,i in pairs(b.inventory.get_contents()) do j=j+i.count*prototypes.item[i.name].fuel_value k=k+i.count end o[#o+1]={e.position.x,e.position.y,j/1e6,k} end rcon.print(helpers.table_to_json(o))'''); r = {}
        for n, v in C.items():
            L = [q for q in l_(d) if (q[0], q[1]) in v]; k = sum(q[3] for q in L); j = min((q[2] for q in L), default=0); m = j / 1.8 / 60
            r[n] = f" with {k} fuel left in its boilers, put in by hand: {f'{m:.0f} min' if m >= 1 else 'less than 1 min'} at full power, and longer the less is used" if k or j else " with no fuel in its boilers"
        return r
    def menas(self, reserva, secas):
        """Cuánto mineral pueden dar los taladros ahora y más adelante, según se agota lo que tienen debajo, qué minas se acaban pronto y cuáles ya no tienen nada."""
        T, W = {}, self.W
        for r in reserva.values():
            for it, L in r.items():
                if it: T.setdefault(it, []).extend(L)
        T = {it: [round(W.ritmo_en(L, h)) for h in (0, 2, 10)] for it, L in T.items()}; T = {it: v for it, v in T.items() if v[0]}; t = []
        if T:
            t.append("Ore your drills can give per minute without pause, now / in 2 h / in 10 h of game, as the ground under them runs out: " + "; ".join(f"{it} {'/'.join(map(str, v))}" for it, v in sorted(T.items(), key=lambda q: -q[1][0])) + ".")
            if (p := [f"{it} {q}" for it, v in T.items() if v[2] < v[0] * .85 and (q := (getattr(W, "veta_cerca", None) or {}).get(it))]): t.append("Free patches nearest to the base, of those that drop: " + "; ".join(p) + ".")
        P = sorted((W.dura(L)[0], n, it) for n, r in reserva.items() if n and n not in secas for it, L in r.items() if it and W.dura(L)[0] < 3 and any(a > 0 for a, _, _ in L))
        Y = yacimientos.censo(W); M = sorted((k for k, v in Y.items() if 0 < yacimientos.nivel(v) < 3), key=lambda k: -yacimientos.nivel(Y[k]))
        if M: t.append("ORE SITES RUNNING OUT: " + "; ".join(yacimientos.corto(k, Y[k]) for k in M[:5]) + (f"; and {len(M) - 5} more" if len(M) > 5 else "") + ". ore_left says how long each one lasts.")
        if P: t.append("Mines that lose half of it in less than 3 h: " + ", ".join(f"{n} {it} ({h:.1f} h)" for h, n, it in P[:8]) + (f" and {len(P) - 8} more" if len(P) > 8 else "") + ".")
        if secas: t.append("Worked out, nothing left under their drills (dismantle returns their pieces): " + ", ".join(list(secas)[:15]) + (f" and {len(secas) - 15} more" if len(secas) > 15 else "") + ".")
        return " ".join(t)

    @staticmethod
    def _en_fuego(p, L):
        """Cuántas de las piezas caídas quedan al alcance del nido, si no son todas."""
        return f"{p[3]} of them " if len(p) > 3 and p[3] < len(L) else ""

    # --- el tiempo
    _rotas = frozenset()
    def corre(self, m, para=None):
        """Deja correr el juego 'm' minutos y lo vuelve a parar. para: se pregunta a menudo y, si dice que sí, se para antes."""
        fin = int(self.W.L(f"game.tick_paused=false game.speed={self.vel} rcon.print(game.tick)")) + round(m * 3600); a = fin - round(m * 3600); t0 = time.time()
        try:
            while int(self.W.L("rcon.print(game.tick)")) < fin and time.time() - t0 < 900 and not (para and para()): time.sleep(.1 if m < 1 else .5)
        finally: b = int(self.W.L("game.tick_paused=true game.speed=1 rcon.print(game.tick)"))
        return (b - a) / 3600
    def _cobra_tiempo(self):
        """El trabajo a mano pendiente pasa como tiempo de juego."""
        s, m = self.W.segundos, self.W.mano_min
        if s >= 1: self.W.segundos = 0.0; m += self.corre(s / 60)
        self.W.mano_seg = self.W.mano_min = 0.0
        if not m: return ""
        t = int(self.W.L("rcon.print(game.tick)")) / 3600; return f" The hand work took {m:.1f} minutes. Game time now: " + (f"{t:.0f} min." if t < 120 else f"{t / 60:.1f} h.")
    def _no_existe(self, pedidas, r):
        """Para cada nombre que no es una tecnología: qué tecnología abre ese objeto, o cuáles se le parecen."""
        mal = [n for n in pedidas if isinstance(n, str) and f"{n}: does not exist" in r][:4]
        if not mal: return ""
        T = d_(self.W.J('''local o={} for n,t in pairs(game.forces.player.technologies) do if t.enabled then local r={} for _,e in pairs(t.prototype.effects or {}) do if e.type=="unlock-recipe" then r[#r+1]=e.recipe end end o[n]={t.researched,r} end end rcon.print(helpers.table_to_json(o))''')); t = []
        for n in mal:
            if (q := [k for k, (_, L) in T.items() if n in l_(L)]): t.append(f"{n} is an item, not a technology: " + (f"{q[0]} unlocked it and it is already researched" if any(T[k][0] for k in q) else f"the technology that unlocks it is {q[0]}"))
            elif (q := difflib.get_close_matches(n, [k for k, v in T.items() if not v[0]], 3, .5)): t.append(f"the nearest names to {n} are {', '.join(q)}")
        return (". " + "; ".join(t) if t else "") + "."

    # --- lo que hace
    def cintas_pagables(self):
        """Las cintas con las que se puede diseñar: las desbloqueadas, menos las que ni se hacen a mano (la exprés lleva lubricante) ni están en el almacén."""
        return self.W.cintas_pagables()
    def coloca(self):
        """La fábrica que acaba de pasar la prueba se paga y se pone en el sitio libre mejor situado."""
        try: n, t = self._coloca(self.H, zona=self._zona_obra(self.H.cerca))
        except NoSePuede as e:
            if "no valid spot" in str(e): self.H.cerca = None      # ahí no cabe: el siguiente build sin near es libre
            raise
        if n: self.H.cerca = None
        return t
    def _coloca(self, H, cerca=None, zona=None):
        u = H.union if len(H.hechas) > 1 else None
        if len(H.lista) > 1 and not (u and u["ok"] and u["ents"]): return None, "NOT PLACED on the map: the factories are not joined."
        ents = u["ents"] if u else compilar(H.ultimo["diseno"]); it, q = (H.lista[-1]["sale"], H.lista[-1]["por_min"]) if u else H.ultimo_pedido; m = lambda e: MAQUINAS.get(e["name"], 1)
        E_ = [e for e in ents if e["name"] != "electric-energy-interface"]; x1, y1 = min(math.floor(e["x"] - m(e) / 2) for e in E_), min(math.floor(e["y"] - m(e) / 2) for e in E_); w, h = max(math.ceil(e["x"] + m(e) / 2) for e in E_) - x1, max(math.ceil(e["y"] + m(e) / 2) for e in E_) - y1
        if zona:
            a, b, c, d = self.W._caja_de(E_)
            S = self.W.sitios_en_zona(zona, (-22, -4, w + 4, h + 4), (a - x1, b - y1, c - x1, d - y1))
        else:
            self.W.paga(Counter("pipe" if e["name"] == "infinity-pipe" else e["name"] for e in E_))          # si no se puede pagar, se dice antes de buscar sitio
            S = self.W.sitios(w, h, centro=cerca, centrado=True) if cerca else self.W.sitios(w, h, self.W.fuentes(sorted({v for e in ents for v in (e.get("source") or {}).values()})))
        if not S: return None, f"NOT PLACED: no free spot of {w + 26}x{h + 8} near {'the source' if cerca else 'the base'}."
        for x, y in S if zona else S[:6]:
            try: n, g = self.W.fabrica(it, q, E_, x - x1, y - y1, (u or H.ultimo).get("conseguido"), al_colocar=cerca is not None); break
            except NoSePuede as e:
                if zona and not e.mal: raise
                ult = e
        else: return None, f"NOT PLACED: {ult}"
        maq = self.maquinas(E_)
        return n, f"PLACED on the map as {n} {self.W.donde(n, zona)}. Machines in it: {', '.join(f'{q} {i}' for i, q in maq.items())}." + self.W.espera(n) + self._g(("", g))

    def comprueba(self):
        """Fallos que siguen ahí cuando la última obra lleva PRUEBA minutos en marcha: con lo que quedaba en una cinta cualquiera arranca. Devuelve (fallos, minutos esperados)."""
        if not self.W.F: return {}, 0
        m = max(0, PRUEBA - (int(self.W.L("rcon.print(game.tick)")) - self.obra) / 3600) if self.obra is not None else 0
        if m: self.corre(m)
        D = self.dentro(); mal = self.fallos(D)
        if any("stopped now" in t for t in mal.values()):          # parada un momento o parada del todo: se mira si en 3 minutos hace algo más
            hecho = lambda D, n: (D[n].get(self._rec_de(self.W.F[n], D[n])) or D[n].get(self.W.F[n]["item"]) or {}).get("hecho", 0)
            self.corre(3); m += 3; D2 = self.dentro(); mal = {n: t for n, t in self.fallos(D2).items() if not ("stopped now" in t and hecho(D2, n) > hecho(D, n))}
        return mal, m
    def ejecuta(self, a):
        """Hace una acción y devuelve el texto para la IA. Un fallo del programa se cuenta como tal, sin tirar la partida."""
        self.W.mano_seg = self.W.mano_min = 0.0; self.W.hechas_mano = Counter(); self.W.hechas_todo = Counter(); self.W.minas_apartadas = (0, 0)
        n0 = len(self.W.nuevas)
        F0 = set(self.W.F)
        try: t = self._hace(a)
        except NoSePuede as e: t = f"NOT DONE: {e}."
        if t.startswith("NOT DONE") and self.W.hechas_todo:      # lo que se puso y se quitó al no poder acabar también vuelve al almacén, y se fabricó de verdad
            T_ = self.W.mod("materiales") or {}; self.W.hechas_mano = Counter({i: q for i, n in self.W.hechas_todo.items() if (q := min(n, T_.get(i, 0))) > 0})
        if self.W.hechas_mano and "stays in stock" not in t: t = t.rstrip(".") + self.W._aviso_hechas(self.W.hechas_mano) + "."
        self.W.hechas_mano = Counter(); self.W.hechas_todo = Counter()
        t += self._cobra_tiempo()
        k, m = self.W.minas_apartadas
        if k: t += f" Picked up {k} land mine{'s' * (k != 1)} in the way and returned {'them' if k != 1 else 'it'} to stock."
        if m: t += f" Cleared {m} spent land mine position{'s' * (m != 1)} in the way."
        if a.get("action") not in ("status", "wait"):
            C = self.W.caidos()
            if (n := set(C) - self._rotas):
                aviso = "enemies have destroyed pieces of" if any(e.get("enemigo") for q in n for e in C[q]) else "pieces are missing from"
                t += f" WARNING: {aviso} {', '.join(sorted(q or 'the rest of the base' for q in n))}; the status says which."
            self._rotas = set(C)
            if a.get("action") not in ("answer", "ore_left", "look", "search"): t += yacimientos.aviso(self.W, a.get("action") in ("mine", "dismantle"))
        # el juego está en pausa: unos instantes para que las máquinas se enteren de lo nuevo (la luz, por ejemplo) antes de mirarlas
        if a.get("action") in ("build", "expand", "refinery", "silo", "connect", "power", "labs", "mine", "train", "power_plant", "place_blueprint", "radar", "repair", "defend", "wall", "dismantle") and not t.startswith("NOT"): self.W.instante(); self.obra = int(self.W.L("rcon.print(game.tick)"))
        t += self._lo_que_falta_pagar(a, t, F0)
        if (k := self.W.nuevas[n0:]): t += " Technologies unlocked: " + ", ".join(dict.fromkeys(k)) + "."; self.C.refresca()
        return t
    def _lo_que_falta_pagar(self, a, t, F0):
        k = a.get("action"); mal = t.startswith("NOT"); F = self.W.F
        if k not in ("build", "mine", "labs", "power_plant", "connect", "power") or mal and not any(q in t for q in ("not enough materials", "not enough ready materials", "by hand would take")): return ""
        n = next((q for q in F if q not in F0), None) if k in ("build", "mine", "labs", "power_plant") else str(a.get("to" if k == "connect" else "factory") or "").strip().upper()
        if n not in F: return ""
        s = ""
        if mal and k == "connect" and a.get("from") and F[n]["clase"] in ("factory", "power"):      # se empeña en sacarlo de un sitio y de otro sale más barato
            i = self.C.id(a["item"]); de = str(a["from"]).strip().upper(); una, otra = (self.W.precio(lambda: self.W.conecta(i, n, *q)) for q in ((de,), ()))
            caro = lambda q: sum(self.W.cuentas(q, fundir=True, forzar=False)[3].values())
            if una and otra and caro(otra) < .8 * caro(una): s = " Without from, the same connection is cheaper: " + ", ".join(f"{v} {x}" for x, v in otra.most_common(4)) + "."
        try: return s + self.W.texto_por_pagar(n, mal)
        except (NoSePuede, NoCabe): return s
    def _hace(self, a):
        k, W = a.get("action"), self.W
        zona = self._zona_obra(a.get("near")) if k in ("build", "mine", "labs", "refinery", "silo", "power_plant", "place_blueprint") else None
        args_zona = (zona,) if zona else ()
        if k in ("status", "wait") or k == "note": self.avisado = False if k == "wait" else self.avisado
        if k == "status": return self.estado()
        if k == "ore_left": return yacimientos.tabla(W, a.get("site"))
        if k == "combat_stats": return combate.tabla(W.J(combate.DATOS), l_(W.mod("caidos").get("ataques")))
        if k == "look": return self.T.zona(round(a["x"]), round(a["y"]), 64)[0]
        if k == "note": return "Noted."
        if k == "wait":      # si atacan algo que estaba entero, no se espera más
            faltan = lambda: {(n, e["name"], e["x"], e["y"], e["tick"]) for n, L in W.caidos().items() for e in L}      # pieza a pieza: también cuenta otra baja de una construcción que ya tenía
            antes = faltan(); t = self.corre(min(30, max(1, a["minutes"])), *(() if a.get("keep_waiting") is True else (lambda: faltan() - antes,))); n = {q[0] for q in faltan() - antes}
            if n and a.get("keep_waiting") is True: return f"{t:.0f} minutes passed. Meanwhile something destroyed pieces of {', '.join(sorted(q or 'the rest of the base' for q in n))}.\n" + self.estado()
            return (f"THE WAIT WAS CUT SHORT after {t:.1f} minutes: something is destroying {', '.join(sorted(q or 'the rest of the base' for q in n))}. Time is stopped now; see below what is missing.\n" if n else f"{t:.0f} minutes passed.\n") + self.estado()
        if k == "power": return self._g(W.luz(self.fab(a["factory"])))
        if k == "expand": return self._amplia(a)
        if k == "dismantle" and str(a["factory"]).strip().lower() == "plan":
            if not self.H.lista: raise NoSePuede("there is no plan in progress")
            x = self.H.lista[-1]["sale"]; self.H.lista, self.H.hechas, self.H.disenos, self.H.cerca = [], set(), {}, None; return f"PLAN DROPPED: the plan for {x} is forgotten; nothing of it was on the map. build now makes the last requirements on its own."
        if k == "inspect" and (n := str(a["item"]).strip().upper()) in self.W.F:
            self.estado(); f = W.F[n]; return self.detalle[n] + (self._abastece_silo(n) if f.get("silo") else "") + (f"\n  {v}" if f["clase"] == "mine" and not (f["sale"] and f["sale"]["tipo"] == "pipe") and (v := W.veta(n)) else "")
        if k == "inspect": return W.ficha(a["item"]) + self._coste_total(a["item"]) + self._en_tu_base(a["item"])
        if k == "blueprints": return W.lista_planos()
        if k == "place_blueprint": return self._g(W.coloca_plano(str(a["name"]), zona=zona) if zona else W.coloca_plano(str(a["name"])))
        if k == "radar": return self._g(W.radar(a["toward"]))
        if k == "defend": return self._g(W.defiende(self.fab(a["factory"]), int(a["turrets"]), a.get("kind")))
        if k == "wall": return self._g(W.amuralla(self.fab(a["factory"]), 1 if a.get("layers") is None else a["layers"]))
        if k == "clear_nests":
            t, u = a.get("turrets"), a.get("tanks")
            if (t is None) == (u is None): raise NoSePuede("give exactly one of turrets or tanks")
            return W.limpia_nidos(f"{round(float(q[1]))},{round(float(q[2]))}" if (q := re.fullmatch(r"\s*\(?\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\)?\s*", str(a["near"]))) else self.fab(a["near"]), t if u is None else u, self.corre, tanques=u is not None)
        if k == "repair":      # lo que rompen mientras se trabaja a mano se dice aquí: si no, parecería que ha pasado en la espera siguiente
            t0 = int(W.L("rcon.print(game.tick)")); r = self._g(W.repara()); C = W.caidos(); self._rotas = set(C)
            if (n := {q or "the rest of the base": z for q, L in C.items() if (z := sum((e.get("tick") or 0) > t0 for e in L))}): r += f" WARNING: during this repair, {sum(n.values())} more piece{'s were' if sum(n.values()) != 1 else ' was'} destroyed: {', '.join(f'{q} {z}' for q, z in sorted(n.items(), key=lambda q: -q[1])[:12])}{f' and {len(n) - 12} more' if len(n) > 12 else ''}."
            return r
        if k == "dismantle": return W.desmonta(self.fab(a["factory"]))
        if k == "mine": return self._g(W.mina(self.item(a["item"]), max(1, a["per_min"]), *args_zona))
        if k == "train": return self._g(W.tren([self.fab(q) for q in str(a["from"]).upper().replace("AND", ",").replace(",", " ").split()] or [self.fab("")], None if a["near"].strip().lower() in ("base", "center", "centre", "") else self.fab(a["near"])))
        if k == "power_plant": return self._g(W.central(a["mw"], a.get("kind") or "steam", *args_zona))
        if k == "refinery": return self._g(W.refineria(a["refineries"], *args_zona))
        if k == "silo": return self._g(W.silo(*args_zona))
        if k == "launch":
            n = self.fab(a["factory"])
            if not W.F[n].get("silo"): raise NoSePuede(f"{n} is not a rocket silo")
            q = W.estado_silo(n, lanza=True)
            if not q.get("lanzando"): raise NoSePuede(f"{n}: " + (f"the silo refused to launch ({W.texto_silo(q)})" if q.get("listo") else W.texto_silo(q)))
            antes = q["lanzados"]
            cuenta = lambda: int(W.L("rcon.print(game.forces.player.rockets_launched)"))
            self.corre(2, lambda: cuenta() > antes)
            if cuenta() <= antes: raise NoSePuede(f"{n} started its launch, but no launch was counted within two minutes")
            return f"LAUNCHED: {n} launched a rocket." + (" The game is won." if not antes else "")
        if k == "requirements" and self.C.id(a["item"]) == "rocket-part": return self.C.requisitos(a["item"], a["per_min"], a.get("available"))
        if k == "labs": return self._g(W.laboratorios(a["count"], self.corre, *args_zona))
        if k == "connect":
            it = self.item(a["item"]); de_ = str(a.get("from") or "").strip().lower()
            if de_ == "base": a = {**a, "from": None}      # sin "from" ya se busca en la base
            elif de_ in ("stock", "chest", "chests", "inventory"): raise NoSePuede(f"connect lays a belt or a pipe, and it cannot start from the stock. Put {it} in by hand with feed, or make a steady source of it (mine or a factory) and connect that one")
            to = a["to"].strip(); low = to.lower(); lab = low.startswith("lab"); stk = low in ("stock", "chest", "chests"); d = self.W.J(ESTADO) if lab else {}; t = self._linea(it, "labs" if lab else "stock" if stk else self.fab(to), self.fab(a["from"]) if a.get("from") else None); v, w, tot = self.ritmo(d)
            if lab and tot and w == tot == d_(d.get("packs")).get(it.replace("-science-pack", ""), 0): t += f" All {tot} labs were already working and had this science, so more of it does not make research faster by itself: it lasts longer, or lets you feed more labs."
            return t
        if k == "gather":
            it = self.item(a["item"]); n = min(500, a["count"])
            if it != "wood" and (it not in self.C.d["crudos"] or it in self.C.d["fluidos"] or it in (self.C.d.get("con_fluido") or {})):
                raise NoSePuede(f"{it} cannot be gathered by hand" + ("; connect brings water automatically from the shore" if it == "water" else "; use mine to place pumpjacks on wells" if it in self.C.d["crudos"] and it in self.C.d["fluidos"] else f"; it needs {self.C.d['con_fluido'][it]} piped into drills (no tool sets up fluid mining)" if it in (self.C.d.get("con_fluido") or {}) else "; use craft"))
            x, y = W.centro(); r = W.mod("recoge", objeto=it, cantidad=n, x=x, y=y); W.segundos += r["segundos"]
            if not r["n"]: raise NoSePuede(f"there is no room for {it} in your bag: put things to use first" if r.get("llena") else f"no {it} seen near the base")
            return f"GATHERED {r['n']} {it} by hand at {r['sitio']['x']},{r['sitio']['y']}. {W.mod('materiales').get(it, 0)} in stock now."
        if k == "craft": return self._fabrica(self.item(a["item"]), min(2000, a["count"]))
        if k == "feed":
            todos = a["to"].lower().startswith("lab"); torres = a["to"].strip().lower() in ("turrets", "all turrets", "gun-turrets", "gun turrets", "gun-turret", "defence", "defences", "defense", "defenses")
            if torres:      # todas las torretas de balas, sean de la construcción que sean
                nom = "your base"; f = {"clase": "defence", "item": "gun-turret", "piezas": [p for g in W.F.values() for p in g.get("piezas", ()) if p[0] == "gun-turret"]}
                if not f["piezas"]: raise NoSePuede("you have placed no gun turrets")
            else: nom = None if todos else self.fab(a["to"]); f = None if todos else W.F[nom]
            labs = todos or f["clase"] == "labs"
            if f and f["clase"] == "wall": raise NoSePuede(f"{nom} is a wall and takes no items")
            if f and es_campo(f): raise NoSePuede(f"{nom} is a land mine field and takes no ammunition")
            if f and es_lanzallamas(f): raise NoSePuede(f"{nom} takes {W.combustibles(f)} through a pipe, and cannot be fed by hand")
            if f and f["clase"] == "defence" and f["item"] == "laser-turret": raise NoSePuede(f"{nom} has laser turrets that work with electricity")
            it = self.item(a["item"])
            if not labs and f["clase"] == "train" and it not in ("coal", "solid-fuel", "rocket-fuel", "nuclear-fuel", "wood"): raise NoSePuede("the locomotives take fuel by hand, for example coal; the wagons are filled by the " + ("pumps of the station" if f.get("tanques") else "arms of the station"))
            if f and self._es_solar(f): raise NoSePuede(f"{nom} is a solar power plant and takes no fuel")
            if labs and not it.endswith("science-pack"): raise NoSePuede("labs only take science packs")
            if f and (f["clase"] == "defence") != it.endswith("-magazine"): raise NoSePuede("turrets take magazines, and nothing else does")
            silo = f and f.get("silo")
            if silo and it not in W.entradas(f): raise NoSePuede(f"{nom} takes only {', '.join(W.entradas(f))}")
            tipos = ["lab"] if labs else ["ammo-turret"] if f["clase"] == "defence" else ["rocket-silo"] if silo else ["boiler", "furnace"]
            donde = {"en": [silo["c"]]} if silo else {"parada": f["parada"], "nombre": nom, "carbon": f.get("carbon")} if f and f["clase"] == "train" else {} if todos else {"en": en} if f["clase"] == "defence" and (en := [p[1:3] for p in f.get("piezas", ()) if "turret" in p[0]]) else {"area": [f["caja"][:2], f["caja"][2:]]}
            if f and f["clase"] == "defence": donde["cambia"] = True
            v = W.mod("mete", objeto=it, cantidad=a["count"], tipos=tipos, mira=True, **donde)
            que = "labs" if labs else {"defence": "turrets", "power": "boilers", "train": "fuel chests or locomotives"}.get(f["clase"], "machines")
            if not v["sitios"]:
                rotas = W.caidos(); esp = set(tipos) | ({"container", "train-stop"} if f and f["clase"] == "train" else set())
                perd = [e for q in (rotas.values() if todos else (rotas.get(nom) or (),)) for e in q if e.get("tipo") in esp]
                if perd: raise NoSePuede(f"{'there are no standing labs' if todos else f'{nom} has no standing {que}'} ({'enemies' if any(e.get('enemigo') for e in perd) else 'something, not enemies,'} destroyed {', '.join(f'{k} {i}' for i, k in Counter(e['name'] for e in perd).most_common())}): use repair first")
                if todos: raise NoSePuede(f"there are no labs on the map yet: place one with the labs action{self._labs_guardados()}, give it power, and then feed it")
                if f["clase"] in ("defence", "labs", "power", "train") or any("furnace" in p[0] or "boiler" in p[0] for p in f.get("piezas", ())): raise NoSePuede(f"{nom} has no standing {que} left, and repair has none to put back")
                raise NoSePuede(f"nothing there takes {it}")
            if not v["caben"]:
                if v.get("mejor"): raise NoSePuede(f"{nom} still has at least five better magazines in each turret that would need a swap")
                if v.get("sin_sitio"): raise NoSePuede("there is no room in stock for the magazines that would be replaced")
                raise NoSePuede(f"all {v['sitios']} standing {que} {'there' if todos else f'of {nom}'} are already full" if v.get("llena") else f"nothing there takes {it}")
            T = W.mod("materiales"); hay = (T if isinstance(T, dict) else {}).get(it, 0); antes = ""; quiero = min(a["count"], v["hueco"]) if v.get("hueco") else a["count"]
            if it.endswith("-magazine") and hay < quiero:      # la munición que falte se hace a mano, como las cintas al conectar; si no se puede, se mete la que haya
                try: antes = self._fabrica(it, min(2000, quiero) - hay).split(". ")[0] + ". "
                except NoSePuede as e:
                    if not hay: raise NoSePuede(f"there is no {it} in stock, and it was not possible to make it: {e}")
            r = W.mod("mete", objeto=it, cantidad=a["count"], tipos=tipos, **donde)
            if not r["n"]:
                if r.get("sin_sitio"): raise NoSePuede("there is no room in stock for the magazines that would be replaced")
                if antes: raise NoSePuede(f"{antes.rstrip()} Nothing there could take {it} after crafting; what was crafted stays in stock")
                raise NoSePuede(f"there is no {it} in stock" + (": gather it first" if it in self.C.d["crudos"] else ": make it first with craft" if self.C.recetas(it) else "") if not W.mod("materiales").get(it) else f"nothing there takes {it}")
            if f and f["clase"] == "train": f["fuel"] = it; W.guarda()
            q0 = W.mod("materiales"); q0 = (q0 if isinstance(q0, dict) else {}).get(it, 0)      # lo que queda al terminar de meterlo: mientras pasa el rato llega más
            tiempo = self._cobra_tiempo()
            if not tiempo: self.corre(.05)          # unos segundos, para que el estado ya lo cuente
            q = W.mod("materiales"); q = (q if isinstance(q, dict) else {}).get(it, 0)
            fin = (f" You asked for {a['count']}: " + ((f"they are full, {q} {it} stay in stock." if q else "they are full now, 0 left in stock.") if r.get("llena") else (f"nothing there could take the other {q0} {it} in stock now." if q0 else "there was no more in stock" + (f"; {q} {it} have reached it since then." if q else ".")))) if r["n"] < a["count"] else f" {q} left in stock."
            cambio = " Swapped magazines and returned " + ", ".join(f"{n} {i}" for i, n in dev.items()) + " to stock." if (dev := d_(r.get("devuelto"))) else ""
            if r.get("sin_sitio"): fin = " There was no room in stock for all the magazines to replace."
            return f"{antes}FED {r['n']} {it} by hand into {r['sitios']} machine{'s' * (r['sitios'] != 1)}." + cambio + fin + tiempo
        if k == "research":
            r = W.L('''local f=game.forces.player local o,d={},{} local v=f.research_queue f.research_queue={} for _,n in pairs(helpers.json_to_table(%s)) do local t=f.technologies[n] if not t then o[#o+1]=n..": does not exist" elseif t.researched then o[#o+1]=n..": already researched" elseif t.prototype.research_trigger then local g=t.prototype.research_trigger local u={} for _,x in pairs(g.entities or {g.item or g.entity or g.fluid}) do u[#u+1]=type(x)=="table" and x.name or tostring(x) end local m={} for p,q in pairs(t.prerequisites) do if not q.researched then m[#m+1]=p end end o[#o+1]=n..": science does not research it, it unlocks by itself when you do this: "..g.type:gsub("-"," ").." "..(g.count or 1).." "..table.concat(u," or ")..(#m>0 and ", after "..table.concat(m,", ") or "") elseif not f.add_research(n) then local m={} for p,q in pairs(t.prerequisites) do if not q.researched and not d[p] then m[#m+1]=p end end if #f.research_queue>=7 then o[#o+1]=n..": not queued, the queue holds 7 at most and is full" elseif #m>0 then o[#o+1]=n..": refused, first research or queue "..table.concat(m,", ") else o[#o+1]=n..": refused by the game" end else d[n]=true o[#o+1]=n..": queued" end end if #f.research_queue==0 then f.research_queue=v o[#o+1]="nothing queued, the previous queue stays" end rcon.print(table.concat(o,"; "))''' % texto_lua(a["names"])); return "Research: " + r + self._no_existe(a["names"], r) + (self._tarda() if ": queued" in r else "")
        if k == "answer":
            mal, m = self.comprueba(); d = self.W.J(ESTADO); d["sin_sitio"] = self._sin_sitio(d) if d_(d.get("labs")) and d_(d.get("gasta")) else []; cola = self.prevision(d)[1] if d_(d.get("labs")) else []
            v0, w0, n0 = self.ini or (0, 0, 0); v, w, n = self.ritmo(d); igual = v0 > 0 and v < 1.02 * v0
            if (mal or cola or igual) and not self.avisado:
                self.avisado = True; t = ["REPORT NOT SENT YET." + (f" The game ran {m:.0f} more minutes to check that your constructions keep working." if m else "")]
                if mal: t.append("Some of them do not work: " + "; ".join(f"{n}: {t}" for n, t in mal.items()) + ". If an input ran out, the belt it was taken from held only leftovers or does not get enough. Fix them or dismantle them.")
                if cola: t.append("The research will not keep going while the user is away: " + "; ".join(cola) + ".")
                if igual: t.append(f"Research is not faster than when you started: {w0} of {n0} labs were working then, {w} of {n} now.")
                return " ".join(t) + " Fix it, or send answer again saying it clearly."
            # lo comprobado va siempre con el informe, diga lo que diga la IA
            if W.F: a["text"] += f"\n\n[Comprobado por el programa " + (f"tras {PRUEBA} minutos de juego desde la última obra: " if self.obra is not None else "ahora mismo, sin dejar correr tiempo porque en esta sesión no se ha construido nada: ") + ("no funcionan " + "; ".join(f"{n}: {t}" for n, t in mal.items()) if mal else "todas las construcciones funcionan") + ".]"
            if n0 or n: a["text"] += f"\n[Laboratorios trabajando: {w0} de {n0} al empezar, {w} de {n} ahora.]"
            if cola: a["text"] += "\n[Aviso del programa sobre la investigación: " + "; ".join(cola) + ".]"
            return ""
        propio = self._pasos_propios(a) if k == "build" else ""
        t, r = self.H.ejecuta(a)
        t += propio
        if k == "build" and "PLAN REJECTED" in t: t += self._de_que_plan(a, t)
        if k == "report_issue": t = t.split(" Do not build this order again.")[0] + " Go on playing: try it in another way."
        if k == "build" and t.startswith("FACTORY DONE ("):      # aquí "hecha" es solo diseñada: en el mapa se pone todo junto al final
            H = self.H; maq = self.maquinas(compilar(r["diseno"])) if r and r.get("diseno") else {}; t += f" Machines in this design: {', '.join(f'{q} {i}' for i, q in maq.items())}." if maq else ""
            t = f"DESIGN {len(H.hechas)} of {len(H.lista)} READY, NOTHING PLACED ON THE MAP YET: in the simulator it" + t.split("): it", 1)[1] + " All of them are placed together, already joined, after the last one; until then there is nothing to connect or power."
        if k == "requirements" and "From the final product down" in t:
            v = a.get("available") or []; dado = {i for x in ([v] if isinstance(v, str) else v) if (i := self.C.id(x))}; lleva = W.llevan() | {i for f in W.F.values() for i in (list(f["salidas"]) if f.get("salidas") else [f["item"]] if f["sale"] else [])}
            hay = {i for i in lleva if i != self.C.id(a["item"]) and re.search(rf"(?<![\w-]){re.escape(i)}(?![\w-])", t)}; trae = {i: W.traible(i) for i in hay}; hay = {i for i in hay if trae[i] == "flows"}; restos = sorted(i for i in trae if trae[i] == "leftovers"); faltan = {i for i in dado if i not in lleva or i not in trae and i != self.C.id(a["item"]) and not W.traible(i) or trae.get(i) == ""}
            self.sin_traer = faltan - set(self.C.d["crudos"]) - set(self.C.d["fluidos"])
            if hay: t += f"\nReady to bring with connect, from belts or pipes that exist now: {', '.join(sorted(hay))}. What you put in \"available\" will not be built inside the factory. Check in the status that enough of it is made."
            if restos: t += f"\nThe belts that carry {', '.join(restos)} are not being filled: they hold leftovers or empty a chest, so a factory fed from them stops soon. Better let the factory make it inside."
            for i in sorted(i for i in trae if trae[i] == "splitter"): t += f"\nNot ready to bring: {W.sin_divisor(i)}."
            for i in faltan: t = t.replace(f"{i} (already available)", f"{i} (you said it is available, but connect CANNOT bring it: see the last line)")
            H = self.H; i = self.C.id(a["item"]); P = [f["sale"] for f in H.lista]
            if (x := [p for p in P if p in hay and p != i and p in self.C.d["fluidos"]]) and i == P[-1]: t += f"\nThe plan above makes {', '.join(x)}, which connect can already bring from the base. If the base makes enough of it, add it to \"available\" and ask again: the plan gets shorter."
            if i in P[:-1]: t += f"\nNOTE: this is factory {P.index(i) + 1} of {len(P)} of the plan in progress for {P[-1]}. build designs it as a part of that plan, and nothing is placed until all {len(P)} are designed. To give the plan up and build {i} on its own, send dismantle with factory \"plan\" first."
            con_f = self.C.d.get("con_fluido") or {}
            crudas_fl = sorted(i for i in faltan if i in self.C.d["crudos"] and i in con_f)
            crudas = sorted(i for i in faltan if i in self.C.d["crudos"] and i != "water" and i not in con_f); faltan = faltan - set(crudas) - set(crudas_fl)
            if crudas: t += f"\nNothing brings {', '.join(crudas)} yet: it comes out of the ground, so place a mine of it first (mine) and connect it to the factory."
            if crudas_fl: t += f"\nNo belt in the base brings {', '.join(crudas_fl)} yet, and no tool sets up fluid mining: the player has to set it up first, and then connect can bring it."
            if faltan: t += f"\nNo belt or pipe with room to take from carries only {', '.join(sorted(faltan))}, so connect cannot bring it: leave it out of \"available\" and the factory will make it inside."
        if k == "build" and r and r["ok"] and self.H.hecho:
            self.H.hecho = False; t = t.split(' Now send "answer"')[0].replace("ORDER COMPLETE. The factory is built and works: it can deliver", "DESIGN READY: in the simulator it delivers") + " " + self.coloca()
        return t
    def _amplia(self, a):
        W, C = self.W, self.C; de = self.fab(a["factory"]); f = W.F[de]; C.refresca()
        salidas = f.get("salidas") or ({f["item"]: f["sale"]} if f["sale"] else {}); entrega = f"{de} delivers {', '.join(salidas) or 'no material'}"
        try: i = self.item(a["make"])
        except NoSePuede as e: raise NoSePuede(f"{entrega}. {e}") from None
        r = C.receta(i); R = C.d["recetas"].get(r, {}); ent = list(R.get("e") or ())
        x = next((x for x in ent if x in salidas), None)
        if not x: raise NoSePuede(f"{entrega}. " + (f"{i} takes {', '.join(ent) or 'no inputs'}" if r else f"no recipe makes {i}"))
        if not R["ok"]: raise NoSePuede(f"the recipe for {i} is locked" + (f" until {t} is researched" if (t := C.tec.get(r)) else ""))
        q = a.get("per_min")
        if q is not None:
            try: q = float(q)
            except (TypeError, ValueError, OverflowError): raise NoSePuede("per_min must be a number") from None
            if not 0 < q < 1e6: raise NoSePuede("per_min must be above 0 and below a million")
        capacidad = f.get("tope") or f["por_min"]
        usa = {f.get("destino"), *f.get("ramas", ())} & W.F.keys(); libre = max(0, capacidad - sum(W.gasta(x, n) for n in usa if W.F[n]["clase"] != "labs"))
        if "labs" in f["conectado"]:
            d = W.J(ESTADO); actual = next(iter(l_(d.get("plan"))), None); g = d_(actual[3]) if actual else {}
            if actual and actual[2]: libre = max(0, libre - g.get(x.removesuffix("-science-pack"), 0) * (d.get("vel") or 0) / actual[2])
        da = libre * R["p"][i] / R["e"][x]; mqs = sorted(((m, M) for m, M in C.d["maquinas"].items() if m in MAQUINAS and R["cat"].keys() & M["cat"].keys()), key=lambda p: (-p[1]["v"], p[1]["w"]))
        if not mqs: raise NoSePuede(f"no machine that build can place makes {i}")
        error = None
        for m, M in mqs:
            ritmo = 60 * M["v"] * R["p"][i] * (1 + M["extra"]) / R["s"]; pedido = q if q is not None else min(60, da or ritmo); n = max(1, math.ceil(pedido / ritmo - 1e-6))
            try: W.paga({m: n})
            except NoSePuede as e: error = error or e; continue
            break
        else: raise error
        E = list(dict.fromkeys([*ent, *(["coal"] if M["carbon"] and "chemical" in (M["comb"] or {}) else [])])); H = Herramientas(C, (i, pedido, E), self.H.limite)
        t, d = H.ejecuta({"action": "build", "steps": [{"make": i, "machine": m, "count": n, "inputs": E}]})
        if not (d and d["ok"]): raise NoSePuede(t.removeprefix("NOT BUILT: ").rstrip("."))
        n, t = self._coloca(H, tuple(salidas[x]["c"]))
        if not n: return "NOT DONE: " + t.partition(": ")[2].rstrip(".") + "."
        W.instante(); falta, bien, toma = [], [], []
        try: bien.append(self._g(W.luz(n)))
        except NoSePuede as e: falta.append(f"power ({e})")
        for g in [x, *(g for g in E if g != x)]:
            try: bien.append(self._linea(g, n, de if g == x else None, ramal=g == x))
            except (NoSePuede, NoCabe) as e: falta.append(f"{g} ({e})"); continue
            toma.append(f"{g} from {', '.join(W.alimenta(n, g)) or (de if g == x else 'the base')}")
        try: bien.append(self._linea(i, "stock", n))
        except NoSePuede as e: falta.append(f"output to stock ({e})")
        aviso = f" {de} has {libre:g}/min of {x} to spare, enough for {da:g}/min of {i}. The new factory is designed for {pedido:g}/min." if pedido > da + 1e-6 else ""
        resumen = f"{n} {W.donde(n)} is set up to make {i}" + (f" and takes {', '.join(toma)}" if toma else "") + (". Its output goes to stock" if W.F[n].get("destino") == "stock" else "") + "."
        bien = [re.sub(rf" {n} (?:still needs: [^.]*|has all its inputs and power, but its output goes nowhere yet: [^.]*)\.", "", t) for t in bien]      # lo de en medio ya no es verdad al acabar
        return (f"PLACED: {resumen} Missing: {'; '.join(falta)}." if falta else "EXPANDED: " + resumen) + aviso + " " + " ".join(bien)

    def _cunde_carbon(self, hecho):
        """Quien no lo sabe cuenta un carbón por placa y recoge diez veces más del que hace falta."""
        R = self.C.d["recetas"]; F = [(i, R[r]) for i in hecho if (r := self.C.receta(i)) in R and "smelting" in R[r]["cat"]]
        return "; 1 coal smelts about " + " or ".join(f"{r['p'][i] / (r['s'] * .0225):.0f} {i}" for i, r in F[:2]) if F else ""
    def _fabrica(self, it, n):
        tiempos = {}; g, hecho, seg, falta = self.W.cuentas({it: n}, fundir=True, tiempos=tiempos)
        if falta or not hecho: raise NoSePuede(f"cannot make {n} {it} by hand: " + ("missing " + ", ".join(f"{b} {a}" for a, b in falta.items()) if falta and it not in falta else self._por_que_no_a_mano(it)) + (": gather it first" if falta and it not in falta and all(i in self.C.d["crudos"] for i in falta) else ""))
        T = self.W.mod("materiales"); hornos = max(1, min(8, sum((T if isinstance(T, dict) else {}).get(h, 0) for h in ("stone-furnace", "steel-furnace")))); funde = any("smelting" in (self.C.d["recetas"].get(self.C.receta(i) or "") or {"cat": ()})["cat"] for i in hecho)
        if self.W.mano_seg + self.W.segundos + seg > TOPE_MANO:
            caben = int(n * max(0, TOPE_MANO - self.W.mano_seg - self.W.segundos) / seg) if seg > 0 else 0
            raise NoSePuede(f"crafting {n} {it} by hand would take {(self.W.mano_seg + self.W.segundos + seg) / 60:.0f} minutes (limit is {TOPE_MANO // 60} minutes per action" + (f" with {hornos} furnace{'s' * (hornos != 1)} in stock; up to 8 stone/steel furnaces work in parallel" if funde and hornos < 8 else "") + ")" + (f": craft at most {caben} at once" if caben else ""))
        # lo que se fabrica de más se queda en la bolsa
        sobra = getattr(self.W, "sobra", {}); fund = f" Smelted in {hornos} furnace{'s' * (hornos != 1)} at once, all you have in stock (8 at most): with more it takes less{self._cunde_carbon(hecho)}." if funde else ""
        sale = {**sobra, it: hecho.get(it, n)}
        if self.W.mod("fabrica", sale=sale, mira=True).get("llena"): raise NoSePuede(f"there is no room for {sale[it]:g} {it} in your bag; nothing was spent")
        self.W.mod("cobra", q=g); self.W._avanza(seg); r = self.W.mod("cobra", q={}, sale=sale, cuenta=hecho, tiempos=tiempos)
        self.W.nuevas += l_(r["nuevas"])
        return f"CRAFTED {sale[it]:g} {it} by hand. Used: " + ", ".join(f"{b} {a}" for a, b in g.items()) + f". {self.W.mod('materiales').get(it, 0)} {it} in stock now.{fund}"
    def item(self, x):
        i = self.C.id(x)
        if not i: raise NoSePuede(self.C.lee(x)[1])
        return i
    def _de_que_plan(self, a, t):
        """build sigue siempre el último requirements: si los pasos son de otra cosa, el rechazo solo no lo deja ver."""
        P = getattr(self.H, "pide", None)
        if not P: return ""
        hace = [i for s in a.get("steps") or [] if isinstance(s, dict) and s.get("make") and (i := self.C.id(s["make"]))]; r = f" build always follows your last requirements, which was {P[1]:g}/min of {P[0]}."
        if hace and "which is what was ordered" in t:
            r += f" To make {hace[-1]} in a factory, send requirements for {hace[-1]} first."
            if "lab" in hace: r += f" To put labs on the map use the labs action, not build{self._labs_guardados()}."
            return r
        if "Only these come from outside" in t: return r + " To bring something else from outside with connect, send requirements again with it in \"available\"; to make it inside, add a step for it."
        return ""
    def _labs_guardados(self):
        n = d_(self.W.mod("materiales")).get("lab", 0); return f" (you have {n} lab in stock)" if n else ""
    def _por_que_no_a_mano(self, it):
        """Una sola causa, la de verdad, en vez de tres posibles."""
        if self.W._bloqueado(it): return self.W._sin_abrir(it)
        R = self.C.d["recetas"].get(self.C.receta(it) or "")
        if not R: return "no recipe makes it" + (": use gather" if it in self.C.d["crudos"] and it not in self.C.d["fluidos"] else "")
        if "smelting" in R["cat"]: return "smelting needs a stone-furnace in stock, and there is none: craft one first (5 stone)"
        return "it is not made by hand, only in a machine: use requirements and build"
    def _pasos_propios(self, a):
        """Si el plan fabrica algo que la IA dio por disponible y connect no puede traer, manda el paso: si no, el diseño se lo saltaría y la fábrica quedaría sin ello."""
        H, P = self.H, [s for s in a.get("steps") or [] if isinstance(s, dict) and s.get("make")]; hace = {self.C.id(s["make"]): s for s in P}
        if H.lista or not H.pide or H.pide[0] not in hace: return ""
        i, n, base = H.pide; mios = sorted((set(hace) & getattr(self, "sin_traer", set()) & set(base)) - {i})
        if not mios: return ""
        pide = {self.C.id(x) for m in mios for v in [hace[m].get("inputs") or []] for x in ([v] if isinstance(v, str) else v)} - set(hace) - {None}
        H.pide = (i, n, sorted((set(base) - set(mios)) | {x for x in pide if x in self.C.d["crudos"] or self.W.traible(x) == "flows"}))
        return f" Note: {', '.join(mios)} was in \"available\", but connect cannot bring it, so your own step for it is used."
    def _sin_cortar(self, it, r):
        """Empalmar un tubo puede dejar la red entera más larga de lo que admite el juego, y entonces no llega nada a nadie: se le pone su bomba en el acto."""
        if it not in getattr(self.C, "d", {}).get("fluidos", ()): return r
        try: b, m, g = self.W.acorta_tubos()
        except NoSePuede as e: b, m, g = [], [str(e)], {}
        return r[0] + "".join(f" This made the network too long, so it was fixed: {q}" for q in b) + "".join(f" WARNING: {q}; use repair." for q in m), dict(Counter(r[1]) + Counter(g))
    def _linea(self, it, a, de=None, ramal=False):
        """Conecta. Otra línea desde una fábrica nuestra recién puesta falla porque su cinta sigue vacía: si ya tiene todo, se la deja llenar y se repite."""
        def pide_una():
            foto = self.W.foto_mezclas(a) if hasattr(self.W, "foto_mezclas") else None
            try: return self.W.conecta(it, a, *([de] if de else []), **({"ramal": True} if ramal else {}))
            except NoSePuede:
                if foto: self.W.deshaz_mezclas(a, foto)
                raise
        pide = lambda: self.W.con_rodeo(pide_una) if hasattr(self.W, "con_rodeo") else pide_una()
        def conecta():
            try: return self._sin_cortar(it, pide())
            except NoSePuede as e:      # con la cinta rápida no se puede pagar: se prueba con la normal antes de rendirse
                if not any(q in str(e) for q in ("not enough", "by hand would take")) or it in getattr(self.C, "d", {}).get("fluidos", ()) or not set(self.W.cintas_pagables()) - {"transport-belt"}: raise
                self.W.solo_normal = True
                try: t, g = pide()
                except NoSePuede as e2:
                    if str(e2) == str(e): raise e from None
                    x = NoSePuede(f"{e}. With plain transport-belt it cannot be done either: {str(e2).split(' (not in the chests')[0].split('; however')[0][:300]}"); x.mal = e.mal; raise x from None
                finally: self.W.solo_normal = False
                return t + (" It is laid with transport-belt because faster belts could not be paid or made in time." if "It is laid with transport-belt" not in t else ""), g
        try: return self._g(conecta())
        except NoSePuede as e:
            f = next((n for n, f in self.W.F.items() if de in (None, n) and f["item"] == it and f["sale"] and n != a and (f.get("destino") or "labs" in f["conectado"])), None)
            if not f or "no belt carries it" not in str(e): raise
            if (faltan := [x for x in [*self.W.entradas(self.W.F[f]), "power"] if x not in self.W.F[f]["conectado"]]): raise NoSePuede(f"the belt of {f}, which makes {it}, is still empty because {f} needs: {', '.join(faltan)}. Connect that first, and then this line")
        m = self.corre(2); return self._g(conecta()) + f" ({m:.0f} minutes passed first, so that the belt of {f} had {it} on it.)"
    _tec_vistas = None
    def _terminadas(self):
        """Tecnologías acabadas desde el último estado y lo que abren: una cola vacía no dice si se terminó o si falló."""
        T = d_(self.W.J('''local o={} for n,t in pairs(game.forces.player.technologies) do if t.researched then local r={} for _,e in pairs(t.prototype.effects or {}) do if e.type=="unlock-recipe" then r[#r+1]=e.recipe end end o[n]=table.concat(r,", ") end end rcon.print(helpers.table_to_json(o))'''))
        antes, self._tec_vistas = self._tec_vistas, set(T)
        N = sorted(set(T) - antes) if antes is not None else []
        if not N: return ""
        q = "; ".join(n + (f" (unlocks {T[n]})" if T[n] else "") for n in N[:6]) + (f"; and {len(N) - 6} more" if len(N) > 6 else "")
        return f"Technologies FINISHED since your last status: {q}."
    def _tarda(self, otra=False):
        """Cuánto tarda lo que se acaba de poner en cola, para no tener que adivinar la espera."""
        d = self.W.J('''local f,s=game.forces.player,game.surfaces.nauvis local o={n=0,v=0,q={},p={},l={},w=0} local L=s.find_entities_filtered{force=f,type="lab"} o.n=#L for _,e in pairs(L) do local v,k=e.prototype.get_researching_speed(e.quality)*(1+(e.speed_bonus or 0)),{} o.v=o.v+v if e.status==defines.entity_status.working then o.w=o.w+1 end for _,i in pairs(e.get_inventory(defines.inventory.lab_input).get_contents()) do o.p[i.name]=(o.p[i.name] or 0)+i.count k[#k+1]=i.name end o.l[#o.l+1]={v,e.energy>.05*(e.electric_buffer_size or 0),k} end
         for k,t in pairs(f.research_queue) do local c={} for _,i in pairs(t.research_unit_ingredients) do c[i.name]=i.amount end local u=t.research_unit_count*(1-(k==1 and f.research_progress or t.saved_progress or 0)) o.q[k]={t.name,u,u*t.research_unit_energy/3600,c} end rcon.print(helpers.table_to_json(o))''')
        if not d["n"]: return f". You have no labs yet, so nothing is researched until you place one with the labs action{self._labs_guardados()}"
        if not d["v"] or not l_(d["q"]): return ""
        F, P = [], d_(d["p"])
        for n, u, e, c in l_(d["q"]): F.append(f"{n} {max(.1, e / d['v']):.1f} min ({', '.join(f'{u * k:.0f} {i}' for i, k in c.items())})")
        n, u, e, c = d["q"][0]; falta = [f"{math.ceil(z - 1e-6)} {i}" for i, k in c.items() if (z := u * k - P.get(i, 0) - k * d["w"]) > 1e-6]      # cada laboratorio que trabaja ya ha cogido el paquete que está gastando
        luz = sum(bool(l[1]) for l in d["l"]); B = [l[0] for l in d["l"] if l[1] and set(c) <= set(l_(l[2]))]      # los que pueden con ella ahora mismo
        if not luz and not otra: self.corre(.05); return self._tarda(True)      # recién puestos o recién enchufados: hasta que pasa un momento no tienen carga
        if not luz: fin = "NONE of your labs has electricity now, so nothing advances: give them power first"
        elif falta: fin = f"The labs hold too few packs to finish {n}: {', '.join(falta)} more must reach them"
        elif not B: fin = f"The packs are spread among different labs and NO lab holds all the sciences of {n} together, so it does not advance until one does"
        elif len(B) < d["n"]: fin = f"Only {len(B)} of the {d['n']} labs have electricity and every science of {n} now, so at this rate it takes at least {e / sum(B):.1f} min"
        else: fin = f"The labs already hold every pack {n} needs, so just wait; the next status says when it is finished"
        return f". Time at the full speed of your {d['n']} lab{'s' * (d['n'] != 1)}, with electricity and all the packs: {'; '.join(F)}. " + fin
    def a_medias(self):
        """Un pedido de varias fábricas con algunas ya diseñadas: todavía no hay nada en el mapa."""
        H = getattr(self, "H", None)
        if not H or not H.hechas or len(H.hechas) >= len(H.lista): return ""
        return f" Order in progress: {len(H.hechas)} of {len(H.lista)} factories designed ({', '.join(sorted(H.hechas))}), none of them on the map yet. {H._toca()} Send \"build\" for it; they are placed together after the last one."
    def _zona_obra(self, valor):
        if valor is None: return None
        s = valor.strip().lower() if isinstance(valor, str) else ""
        if re.fullmatch(r"[(\[][^()\[\]]*[)\]]", s): s = s[1:-1].strip()      # "(30,-9)" es lo mismo que "30,-9"
        if s == "base": return ZonaObra(tuple(self.W.centro()))
        lados = {"north": (1, -1), "south": (1, 1), "east": (0, 1), "west": (0, -1)}
        if s in lados: return self.W.borde_obra(*lados[s])
        if re.fullmatch(r"f\d+", s):
            a, b, c, d = self.W.F[self.fab(s)]["caja"]; return ZonaObra(((a + c) / 2, (b + d) / 2))
        num = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)"
        if q := re.fullmatch(rf"({num})\s*,\s*({num})", s):
            p = tuple(map(float, q.groups()))
            if all(map(math.isfinite, p)): return ZonaObra(p)
        raise NoSePuede('near accepts a construction name, base, north, south, east, west, or a point "x,y"')
    def fab(self, n):
        n = str(n).strip().upper()
        if n not in self.W.F: raise NoSePuede(f"unknown construction {n}; you have {', '.join(self.W.F) or 'none'}.{self.a_medias()}".rstrip("."))
        return n
    def _g(self, r):
        if not r[1]: return r[0]
        T = d_(self.W.mod("materiales")); return r[0] + " Paid: " + ", ".join(f"{n} {i}" for i, n in r[1].items()) + ". Left in stock of those: " + ", ".join(f"{T.get(i, 0)} {i}" for i in r[1]) + "."
