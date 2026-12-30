"""Prueba órdenes al azar en mapas al azar y apunta lo que no debería pasar nunca. Lo que el juego no permite (falta material, tecnología o sitio) no cuenta.
uso: python -m pruebas.azar [--rondas N] [--semilla S] [--acciones N] [--minutos M] [--salida CARPETA] [--copias N]
Una ronda se repite igual con --semilla S --rondas 1. Cada hallazgo lleva su firma: los de la misma firma se cuentan juntos."""
import argparse, collections, json, pathlib, random, re, time, traceback
from factorio_ia import config, juego
from factorio_ia.jugador import Partida
from factorio_ia.mundo import NoSePuede

S = "local s,f=game.surfaces.nauvis,game.forces.player "
FAB = ["iron-plate", "copper-plate", "steel-plate", "iron-gear-wheel", "copper-cable", "electronic-circuit", "advanced-circuit", "pipe", "transport-belt", "inserter", "firearm-magazine", "piercing-rounds-magazine", "stone-brick", "stone-wall", "automation-science-pack",
       "logistic-science-pack", "military-science-pack", "chemical-science-pack", "sulfur", "sulfuric-acid", "plastic-bar", "battery", "engine-unit", "electric-engine-unit", "lubricant", "solid-fuel", "explosives", "land-mine", "grenade", "concrete", "low-density-structure", "rail", "medium-electric-pole", "gun-turret"]
CRUDOS = ["iron-ore", "copper-ore", "coal", "stone", "crude-oil"]
BASE = {"tank": 6, "cannon-shell": 300, "iron-plate": 4000, "copper-plate": 3000, "steel-plate": 800, "iron-gear-wheel": 600, "electronic-circuit": 800, "stone-brick": 300, "stone": 300, "coal": 600, "wood": 300, "pipe": 500, "pipe-to-ground": 100, "transport-belt": 2500, "underground-belt": 200, "splitter": 60, "inserter": 300, "long-handed-inserter": 60,
        "assembling-machine-2": 40, "chemical-plant": 15, "oil-refinery": 4, "steel-furnace": 60, "stone-furnace": 30, "electric-mining-drill": 60, "pumpjack": 8, "pump": 10, "small-electric-pole": 200, "medium-electric-pole": 100, "big-electric-pole": 40, "boiler": 10, "steam-engine": 20, "offshore-pump": 4, "lab": 20, "gun-turret": 30,
        "firearm-magazine": 600, "stone-wall": 400, "gate": 20, "land-mine": 60, "radar": 3, "rail": 300, "train-stop": 4, "locomotive": 2, "cargo-wagon": 3, "explosives": 40, "storage-tank": 6, "flamethrower-turret": 4, "laser-turret": 6, "fast-transport-belt": 300,
        "assembling-machine-3": 40, "plastic-bar": 1500, "advanced-circuit": 500, "processing-unit": 250, "engine-unit": 100, "electric-engine-unit": 250, "concrete": 1000, "sulfur": 200, "battery": 100, "solar-panel": 150, "accumulator": 120, "electric-furnace": 40, "fast-inserter": 100, "substation": 10, "automation-science-pack": 200, "logistic-science-pack": 200, "heavy-oil-barrel": 0}

class Ronda:
    def __init__(self, semilla, acciones, ver=False):
        self.ver = ver
        self.semilla, self.max = semilla, acciones; self.r = random.Random(semilla); self.log, self.hallazgos = [], []
    def apunta(self, tipo, detalle, a=None):
        texto = str(detalle); f = re.sub(r"\bF\d+\b", "F#", texto); f = re.sub(r"-?\d+(\.\d+)?", "#", f)
        self.hallazgos.append({"tipo": tipo, "firma": f"{tipo} | {(a or {}).get('action', '-')} | {f[:150]}", "detalle": texto[:3000], "semilla": self.semilla, "paso": len(self.log), "accion": a, "orden": [q["accion"] for q in self.log]})
    # --- el decorado
    def mundo(self):
        J, r = self.J, self.r; W = J.W
        if r.random() < .75: W.L(S + "f.research_all_technologies() rcon.print(1)"); self.tec = "todas"
        else:
            n = r.randint(5, 60); self.tec = n
            W.L(S + "local n=%d local hay=true while n>0 and hay do hay=false for _,t in pairs(f.technologies) do if n>0 and not t.researched and t.enabled then local ok=true for _,p in pairs(t.prerequisites) do ok=ok and p.researched end if ok then t.researched=true n=n-1 hay=true end end end end rcon.print(1)" % n)
        k = r.choice((.2, 1, 2, 5)); self.cosas = {i: int(n * k * r.uniform(.3, 1.5)) for i, n in BASE.items() if r.random() < .93}
        W.L(S + 'local q=helpers.json_to_table([==[%s]==]) f.chart(s,{{-400,-400},{400,400}}) s.request_to_generate_chunks({0,0},13) s.force_generate_chunk_requests() f.chart(s,{{-400,-400},{400,400}}) local c for i,n in pairs(q) do while n>0 do if not c or not c.valid then c=s.create_entity{name="steel-chest",position=s.find_non_colliding_position("steel-chest",{0,-20},80,1),force=f} end local k=c.insert{name=i,count=n} n=n-k if k==0 then c=nil end end end rcon.print(1)' % json.dumps(self.cosas))
        self.enemigos = r.random() < .5
        if not self.enemigos: W.L(S + 'game.map_settings.enemy_expansion.enabled=false s.peaceful_mode=true for _,e in pairs(s.find_entities_filtered{force="enemy"}) do e.destroy() end local g=s.map_gen_settings g.autoplace_controls["enemy-base"]={frequency=0,size=0} s.map_gen_settings=g rcon.print(1)')
        # estorbos del jugador: cintas, muros, cofres, tubos, postes, vías y charcos sueltos por donde se va a construir
        L = []
        for _ in range(r.choice((0, 0, 6, 20, 45))):
            n = r.choice(["transport-belt", "transport-belt", "stone-wall", "pipe", "iron-chest", "small-electric-pole", "straight-rail", "water"]); x, y = r.randint(-130, 130), r.randint(-130, 130); d = r.choice((0, 4)); L.append([n, x, y, d, r.randint(3, 40)])
        self.estorbos = L
        W.L(S + 'for _,q in pairs(helpers.json_to_table([==[%s]==])) do local n,x,y,d,k=q[1],q[2],q[3],q[4],q[5] local dx,dy=d==4 and 1 or 0,d==0 and 1 or 0 if n=="water" then local t={} for i=0,math.min(k,14) do for j=0,5 do if math.max(math.abs(x+i),math.abs(y+j))>24 then t[#t+1]={name="water",position={x+i,y+j}} end end end s.set_tiles(t) else local p=n=="straight-rail" and 2 or n=="small-electric-pole" and 6 or 1 for i=0,k-1 do local z={x+dx*i*p+.5,y+dy*i*p+.5} if s.can_place_entity{name=n,position=z,direction=d,force=f} then s.create_entity{name=n,position=z,direction=d,force=f} end end end end rcon.print(1)' % json.dumps(L))
        J.C.refresca()
    # --- las órdenes, siempre bien escritas
    def fabrica(self, clase=None):
        F = [n for n, f in self.J.W.F.items() if not clase or f["clase"] in clase]; return self.r.choice(F) if F else None
    def orden(self):
        r, J, W = self.r, self.J, self.J.W; F = list(W.F); P = [("mine", 6), ("fabrica", 9), ("power_plant", 3), ("research", 1), ("look", 1), ("combat_stats", 1), ("ore_left", 1), ("radar", 1), ("train", 1), ("labs", 2), ("refinery", 1), ("craft", 2), ("gather", 1), ("wait", 3), ("repair", 1), ("silo", .3), ("status", 1)]
        if F: P += [("connect", 22), ("power", 9), ("defend", 3), ("wall", 2), ("expand", 3), ("dismantle", 3), ("inspect", 2), ("feed", 1), ("clear_nests", 2 if self.enemigos else 0)]
        k = r.choices([p[0] for p in P], [p[1] for p in P])[0]; f = self.fabrica
        if k == "mine": return {"action": k, "item": r.choice(CRUDOS), "per_min": r.choice((30, 60, 120, 300, 600))}
        if k == "power_plant": return {"action": k, "mw": r.choice((1.8, 3.6, 9, 20)), "kind": r.choice(("steam", "steam", "solar"))}
        if k == "research": return {"action": k, "names": r.sample(sorted(J.C.d["tec"].values()) if isinstance(J.C.d["tec"], dict) and all(isinstance(v, str) for v in J.C.d["tec"].values()) else ["automation", "logistics", "gun-turret", "mining-productivity-1", "steel-processing"], 2)}
        if k == "look": return {"action": k, "x": r.randint(-300, 300), "y": r.randint(-300, 300)}
        if k == "radar": return {"action": k, "toward": r.choice(("north", "south", "east", "west", "base"))}
        if k == "train": return {"action": k, "from": f() or "F1", "near": f() or "F1"}
        if k == "labs": return {"action": k, "count": r.randint(1, 20)}
        if k == "refinery": return {"action": k, "refineries": r.randint(1, 4)}
        if k == "craft": return {"action": k, "item": r.choice(FAB), "count": r.choice((1, 5, 20, 100))}
        if k == "gather": return {"action": k, "item": r.choice(("wood", "stone", "coal", "iron-ore")), "count": r.choice((5, 30))}
        if k == "wait": return {"action": k, "minutes": r.choice((1, 1, 2, 5)), "keep_waiting": r.random() < .5}
        if k in ("repair", "silo", "status", "combat_stats", "ore_left"): return {"action": k}
        if k == "power" or k == "dismantle": return {"action": k, "factory": f()}
        if k == "defend": z = r.choice(("gun-turret", "laser-turret", "flamethrower-turret", "land-mine")); return {"action": k, "factory": f(), "turrets": r.randint(1, 50 if z == "land-mine" else 12), "kind": z}
        if k == "wall": return {"action": k, "factory": f(), "layers": r.randint(1, 3)}
        if k == "clear_nests": return {"action": k, "near": f() if r.random() < .6 else f"{r.randint(-400, 400)},{r.randint(-400, 400)}", **({"tanks": r.randint(1, 4)} if r.random() < .35 else {"turrets": r.randint(1, 20)})}
        if k == "inspect": return {"action": k, "item": r.choice((f(), r.choice(FAB)))}
        if k == "feed": return {"action": k, "item": r.choice(("coal", "firearm-magazine", "automation-science-pack")), "count": r.choice((1, 10, 50)), "to": r.choice((f(), "labs", "turrets"))}
        if k == "expand": return {"action": k, "factory": f(), "make": r.choice(FAB)}
        if k == "connect":      # casi siempre lo que de verdad le falta a una construcción; a veces, cualquier cosa
            if r.random() < .12: return {"action": k, "item": r.choice(FAB + CRUDOS), "to": r.choice((f(), "labs", "stock"))}
            falta = [(i, n) for n, q in W.F.items() for i in W.entradas(q) if i not in q["conectado"] and i != "power"]; hace = [(q["item"], r.choice(("stock", "labs"))) for q in W.F.values() if q.get("sale")]
            if not falta + hace: return {"action": "status"}
            i, a = r.choice(falta if falta and (r.random() < .75 or not hace) else hace or falta); o = {"action": k, "item": i, "to": a}
            if (D := [n for n, q in W.F.items() if q["item"] == i and n != a]) and r.random() < .4: o["from"] = r.choice(D)
            return o
        return {"action": "fabrica"}
    def fabrica_entera(self):
        """requirements y build como los pide la IA: con las máquinas que dice la propia cuenta."""
        r = self.r; i, q = r.choice(FAB), r.choice((15, 30, 60, 120, 240)); R = self.J.C.d["recetas"].get(i) or {}; disp = sorted((R.get("e") or {})) if r.random() < .7 else []
        t = self.haz({"action": "requirements", "item": i, "per_min": q, **({"available": disp} if disp else {})})
        if not t or "fits in one factory" not in t: return
        P = [{"make": m[1], "machine": m[3], "count": min(48, int(m[2])), "inputs": [z.split()[-1] for z in m[4].split(" + ")]} for m in re.finditer(r"^- ([\w-]+): [\d.]+/min = (\d+) x ([\w-]+) .*?inputs: ([^\n]*)$", t, re.M)]
        if P: antes = set(self.J.W.F); self.haz({"action": "build", "steps": P[::-1]}); self.remata(antes)
    def remata(self, antes):
        """Lo recién puesto, casi siempre, se termina: luz y lo que le falta."""
        W = self.J.W
        for n in [n for n in W.F if n not in antes]:
            if self.r.random() < .15: continue
            if "power" not in W.F[n]["conectado"] and W.F[n]["clase"] not in ("defence", "wall", "power"): self.haz({"action": "power", "factory": n})
            for i in list(W.entradas(W.F[n])) if n in W.F else ():
                if n in W.F and i != "power" and i not in W.F[n]["conectado"] and self.r.random() < .9: self.haz({"action": "connect", "item": i, "to": n})
            if n in W.F and W.F[n].get("sale") and not W.F[n].get("destino") and self.r.random() < .4: self.haz({"action": "connect", "item": W.F[n]["item"], "to": "stock", "from": n})
    # --- lo que no debería pasar nunca
    def foto(self):
        W = self.J.W; m = W.mod("materiales"); n = W.L(S + 'rcon.print(s.count_entities_filtered{force=f}-s.count_entities_filtered{force=f,type={"entity-ghost","character"}})'); return (m if isinstance(m, dict) else {}), int(n), {k: json.dumps(f["piezas"]) for k, f in W.F.items()}, int(W.L("rcon.print(game.tick)"))
    def faltan(self):
        """Piezas apuntadas a una construcción que no están en el mapa ni figuran como caídas. Lo que tapa la vía de un tren sigue apuntado a su dueño, porque vuelve al quitar la vía."""
        W = self.J.W; C = {(q["name"], q["x"], q["y"]) for L in W.caidos(**({"gastadas": True} if hasattr(W, "_puestos_minas") else {})).values() for q in L} | {(q["name"], q["x"], q["y"]) for L in (getattr(W, "agotados", None) or {}).values() for q in L}
        P = [[k, p[0], p[1], p[2]] for k, f in W.F.items() for p in f["piezas"]]; o = []
        for i in range(0, len(P), 1500):
            z = W.J(S + 'local o={} for i,q in ipairs(helpers.json_to_table([==[%s]==])) do local p=prototypes.entity[q[2]] local c=p and p.type:find("belt",1,true) local z={area={{q[3]-.1,q[4]-.1},{q[3]+.1,q[4]+.1}},force=f} if c then z.type={"transport-belt","underground-belt","splitter"} else z.name=q[2] end if p and s.count_entities_filtered(z)==0 then o[#o+1]=i end end rcon.print(helpers.table_to_json(o))' % json.dumps(P[i:i + 1500])); o += [P[i + j - 1] for j in (z if isinstance(z, list) else [])]
        V = {(k, w[1], w[2]) for k, f in W.F.items() for w in f.get("muro", ())}
        return [q for q in o if (q[1], q[2], q[3]) not in C and not any(k != q[0] and (x, y) == (q[2], q[3]) for k, x, y in V)]
    def haz(self, a):
        if a["action"] in ("build", "mine", "labs", "refinery", "silo", "power_plant") and "near" not in a and self.r.random() < .35: a = {**a, "near": self.r.choice(["base", "north", "south", "east", "west", f"{self.r.randint(-300, 300)},{self.r.randint(-300, 300)}", "nowhere", *list(self.J.W.F)[-6:]])}      # sitios al azar
        J = self.J; m0, n0, p0, t0 = self.foto(); t = time.time()
        try: res = J.ejecuta(dict(a))
        except Exception as e:
            pila = traceback.extract_tb(e.__traceback__)[-1]; self.log.append({"accion": a, "resultado": "EXCEPCIÓN " + repr(e)[:300]}); self.apunta("excepcion", f"{type(e).__name__}: {str(e)[:200]} en {pathlib.Path(pila.filename).name}:{pila.name}\n{traceback.format_exc()[-1800:]}", a); return None
        seg = time.time() - t; self.log.append({"accion": a, "resultado": res[:1500], "seg": round(seg, 1)}); self.ver and print(f"  {seg:.1f}s {json.dumps(a)[:150]} -> {res[:150]!r}", flush=True); m1, n1, p1, t1 = self.foto(); k = a["action"]; no = res.startswith(("NOT ", "Missing:"))
        if seg > 90 and k not in ("wait", "clear_nests"): self.apunta("lenta", f"{k} tardó más de 90 s", a)
        if (z := re.search(r"Traceback|\bNone\b|\bnan\b|\[object|LuaEntity|attempt to|TOOL ERROR|__\w+__/|\{\}|\(\)", res)): self.apunta("texto raro", f"aparece {z[0]!r}: ...{res[max(0, z.start() - 80):z.end() + 80]}", a)
        if no and n1 > n0: self.apunta("no hecho pero construido", f"dice que no, pero hay piezas nuevas en el mapa. {res[:300]}", a)
        if no and set(p1) - set(p0): self.apunta("no hecho pero apuntado", f"dice que no, pero hay una construcción nueva. {res[:300]}", a)
        if no and t1 - t0 < 120 and (q := {i: m0[i] - m1.get(i, 0) for i in m0 if m0[i] - m1.get(i, 0) > 0}): self.apunta("no hecho pero gastado", f"dice que no, pero gastó. {res[:200]} :: {q}", a)
        if (q := self.faltan()) and not self.ya & {tuple(z) for z in q}: self.apunta("piezas perdidas", f"{k} deja piezas apuntadas que no están: {Counter_(q)} {q[:5]} :: {res[:300]}", a)
        self.ya |= {tuple(z) for z in q}
        if not no and k in ("connect", "power", "expand", "mine", "refinery") and (L := J.W.tubos_largos()): self.apunta("red de tubos demasiado larga", f"{k} deja una red que no lleva nada: {list(L.values())[0]}", a) if not self.larga else None; self.larga = True
        return res
    def juega(self):
        self.ya, self.larga = set(), False; self.J = Partida(); t0 = time.time(); self.mundo(); self.ver and print(f'  mapa listo en {time.time() - t0:.0f} s, tec {self.tec}, enemigos {self.enemigos}', flush=True); t0 = time.time()
        for o in [{"action": "power_plant", "mw": self.r.choice((3.6, 9, 20)), "kind": self.r.choice(("steam", "solar"))}, *({"action": "mine", "item": i, "per_min": self.r.choice((120, 300, 600))} for i in self.r.sample(CRUDOS, self.r.randint(1, 4)))]: antes = set(self.J.W.F); self.haz(o); self.remata(antes)
        while len(self.log) < self.max and time.time() - t0 < 600 and sum(q["tipo"] == "excepcion" for q in self.hallazgos) < 5:
            o = self.orden(); antes = set(self.J.W.F)
            if o["action"] == "fabrica": self.fabrica_entera()
            elif self.haz(o) and o["action"] in ("mine", "refinery", "labs", "defend", "silo", "power_plant"): self.remata(antes)
        # al final, todo lo suyo se puede quitar y no queda nada huérfano
        if self.r.random() < .5:
            W = self.J.W; antes = {(p[0], p[1], p[2]) for f in W.F.values() for p in f["piezas"]}
            for n in list(W.F)[::-1]:
                if n in W.F: self.haz({"action": "dismantle", "factory": n})
            if W.F: self.apunta("no se deja desmontar", f"quedan {', '.join(f['clase'] for f in W.F.values())}: {self.log[-1]['resultado'][:200]}")

def Counter_(q): return dict(collections.Counter(z[1] for z in q).most_common(4))

def main():
    p = argparse.ArgumentParser(); [p.add_argument("--" + n, type=t, default=d) for n, t, d in (("rondas", int, 0), ("semilla", int, None), ("acciones", int, 25), ("minutos", float, 0), ("salida", str, ""))]; p.add_argument("--ver", action="store_true"); q = p.parse_args()
    d = pathlib.Path(q.salida or config.DATOS / "azar"); d.mkdir(parents=True, exist_ok=True); s = q.semilla if q.semilla is not None else random.SystemRandom().randrange(10 ** 8); t0, k, cuenta = time.time(), 0, collections.Counter()
    while (not q.rondas or k < q.rondas) and (not q.minutos or time.time() - t0 < q.minutos * 60):
        R = Ronda(s + k, q.acciones, q.ver); k += 1; t = time.time()
        try: juego.prepara(None, True, str(R.semilla)); juego.enciende(); R.juega()
        except Exception as e: R.apunta("ronda interrumpida", f"{type(e).__name__}: {str(e)[:300]}\n{traceback.format_exc()[-1500:]}")
        finally:
            try: juego.para()
            except Exception: pass
        cuenta.update(h["firma"] for h in R.hallazgos)
        with open(d / "hallazgos.jsonl", "a", encoding="utf-8") as f: f.writelines(json.dumps(h, ensure_ascii=False) + "\n" for h in R.hallazgos)
        with open(d / "rondas.jsonl", "a", encoding="utf-8") as f: f.write(json.dumps({"semilla": R.semilla, "acciones": len(R.log), "hechas": sum(not x["resultado"].startswith(("NOT", "Missing", "EXC")) for x in R.log), "hallazgos": len(R.hallazgos), "seg": round(time.time() - t), "tec": getattr(R, "tec", None), "enemigos": getattr(R, "enemigos", None)}) + "\n")
        if R.hallazgos: (d / f"ronda-{R.semilla}.json").write_text(json.dumps(R.log, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"ronda {k} semilla {R.semilla}: {len(R.log)} órdenes, {len(R.hallazgos)} hallazgos, {time.time() - t:.0f} s", flush=True)
    for f, n in cuenta.most_common(): print(n, f)

if __name__ == "__main__": main()
