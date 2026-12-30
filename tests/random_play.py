"""Runs random commands on random maps and records things that should never happen. Rejections due to missing materials, technology, or space are expected.
Usage: python -m tests.random_play [--rounds N] [--seed S] [--actions N] [--minutes M] [--output FOLDER]
Repeat a round with --seed S --rounds 1. Findings with the same signature are counted together."""
import argparse, collections, json, pathlib, random, re, time, traceback
from factorio_ia import config, game_server
from factorio_ia.game_player import GameSession
from factorio_ia.world import CannotDo

S = "local s,f=game.surfaces.nauvis,game.forces.player "
FAB = ["iron-plate", "copper-plate", "steel-plate", "iron-gear-wheel", "copper-cable", "electronic-circuit", "advanced-circuit", "pipe", "transport-belt", "inserter", "firearm-magazine", "piercing-rounds-magazine", "stone-brick", "stone-wall", "automation-science-pack",
       "logistic-science-pack", "military-science-pack", "chemical-science-pack", "sulfur", "sulfuric-acid", "plastic-bar", "battery", "engine-unit", "electric-engine-unit", "lubricant", "solid-fuel", "explosives", "land-mine", "grenade", "concrete", "low-density-structure", "rail", "medium-electric-pole", "gun-turret"]
RAW_MATERIALS = ["iron-ore", "copper-ore", "coal", "stone", "crude-oil"]
BASE = {"tank": 6, "cannon-shell": 300, "iron-plate": 4000, "copper-plate": 3000, "steel-plate": 800, "iron-gear-wheel": 600, "electronic-circuit": 800, "stone-brick": 300, "stone": 300, "coal": 600, "wood": 300, "pipe": 500, "pipe-to-ground": 100, "transport-belt": 2500, "underground-belt": 200, "splitter": 60, "inserter": 300, "long-handed-inserter": 60,
        "assembling-machine-2": 40, "chemical-plant": 15, "oil-refinery": 4, "steel-furnace": 60, "stone-furnace": 30, "electric-mining-drill": 60, "pumpjack": 8, "pump": 10, "small-electric-pole": 200, "medium-electric-pole": 100, "big-electric-pole": 40, "boiler": 10, "steam-engine": 20, "offshore-pump": 4, "lab": 20, "gun-turret": 30,
        "firearm-magazine": 600, "stone-wall": 400, "gate": 20, "land-mine": 60, "radar": 3, "rail": 300, "train-stop": 4, "locomotive": 2, "cargo-wagon": 3, "explosives": 40, "storage-tank": 6, "flamethrower-turret": 4, "laser-turret": 6, "fast-transport-belt": 300,
        "assembling-machine-3": 40, "plastic-bar": 1500, "advanced-circuit": 500, "processing-unit": 250, "engine-unit": 100, "electric-engine-unit": 250, "concrete": 1000, "sulfur": 200, "battery": 100, "solar-panel": 150, "accumulator": 120, "electric-furnace": 40, "fast-inserter": 100, "substation": 10, "automation-science-pack": 200, "logistic-science-pack": 200, "heavy-oil-barrel": 0}

class PlayRound:
    def __init__(self, map_seed, action_specs, ver=False):
        self.ver = ver
        self.map_seed, self.max = map_seed, action_specs; self.r = random.Random(map_seed); self.log, self.findings = [], []
    def point_toward(self, entity_kind, detail, a=None):
        text_body = str(detail); f = re.sub(r"\bF\d+\b", "F#", text_body); f = re.sub(r"-?\d+(\.\d+)?", "#", f)
        self.findings.append({"entity_kind": entity_kind, "call_signature": f"{entity_kind} | {(a or {}).get('action', '-')} | {f[:150]}", "detail": text_body[:3000], "map_seed": self.map_seed, "path_step": len(self.log), "action_details": a, "sort_order": [q["action_details"] for q in self.log]})
    # --- the scenery
    def world(self):
        J, r = self.J, self.r; W = J.W
        if r.random() < .75: W.L(S + "f.research_all_technologies() rcon.print(1)"); self.tec = "run_all"
        else:
            n = r.randint(5, 60); self.tec = n
            W.L(S + "local n=%d local found_ones=true while n>0 and found_ones do found_ones=false for _,t in pairs(f.technologies) do if n>0 and not t.researched and t.enabled then local ok=true for _,p in pairs(t.prerequisites) do ok=ok and p.researched end if ok then t.researched=true n=n-1 found_ones=true end end end end rcon.print(1)" % n)
        k = r.choice((.2, 1, 2, 5)); self.assorted_items = {i: int(n * k * r.uniform(.3, 1.5)) for i, n in BASE.items() if r.random() < .93}
        W.L(S + 'local q=helpers.json_to_table([==[%s]==]) f.chart(s,{{-400,-400},{400,400}}) s.request_to_generate_chunks({0,0},13) s.force_generate_chunk_requests() f.chart(s,{{-400,-400},{400,400}}) local c for i,n in pairs(q) do while n>0 do if not c or not c.valid then c=s.create_entity{name="steel-chest",position=s.find_non_colliding_position("steel-chest",{0,-20},80,1),force=f} end local k=c.insert{name=i,count=n} n=n-k if k==0 then c=nil end end end rcon.print(1)' % json.dumps(self.assorted_items))
        self.enemy_entities = r.random() < .5
        if not self.enemy_entities: W.L(S + 'game.map_settings.enemy_expansion.enabled=false s.peaceful_mode=true for _,e in pairs(s.find_entities_filtered{force="enemy"}) do e.destroy() end local g=s.map_gen_settings g.autoplace_controls["enemy-base"]={frequency=0,size=0} s.map_gen_settings=g rcon.print(1)')
        # player obstacles: belts, walls, chests, pipes, poles, rails, and ponds scattered across the build area
        L = []
        for _ in range(r.choice((0, 0, 6, 20, 45))):
            n = r.choice(["transport-belt", "transport-belt", "stone-wall", "pipe", "iron-chest", "small-electric-pole", "straight-rail", "water"]); x, y = r.randint(-130, 130), r.randint(-130, 130); d = r.choice((0, 4)); L.append([n, x, y, d, r.randint(3, 40)])
        self.blocking_entities = L
        W.L(S + 'for _,q in pairs(helpers.json_to_table([==[%s]==])) do local n,x,y,d,k=q[1],q[2],q[3],q[4],q[5] local dx,dy=d==4 and 1 or 0,d==0 and 1 or 0 if n=="water" then local t={} for i=0,math.min(k,14) do for j=0,5 do if math.max(math.abs(x+i),math.abs(y+j))>24 then t[#t+1]={name="water",position={x+i,y+j}} end end end s.set_tiles(t) else local p=n=="straight-rail" and 2 or n=="small-electric-pole" and 6 or 1 for i=0,k-1 do local z={x+dx*i*p+.5,y+dy*i*p+.5} if s.can_place_entity{name=n,position=z,direction=d,force=f} then s.create_entity{name=n,position=z,direction=d,force=f} end end end end rcon.print(1)' % json.dumps(L))
        J.C.refresh_lookup()
    # --- valid commands
    def craft_item(self, site_kind=None):
        F = [n for n, f in self.J.W.F.items() if not site_kind or f["site_kind"] in site_kind]; return self.r.choice(F) if F else None
    def sort_order(self):
        r, J, W = self.r, self.J, self.J.W; F = list(W.F); P = [("mine", 6), ("craft_item", 9), ("power_plant", 3), ("research", 1), ("look", 1), ("combat_stats", 1), ("ore_left", 1), ("radar", 1), ("train", 1), ("labs", 2), ("refinery", 1), ("craft", 2), ("gather", 1), ("wait", 3), ("repair", 1), ("silo", .3), ("status", 1)]
        if F: P += [("connect", 22), ("power", 9), ("defend", 3), ("wall", 2), ("expand", 3), ("dismantle", 3), ("inspect", 2), ("feed", 1), ("clear_nests", 2 if self.enemy_entities else 0)]
        k = r.choices([p[0] for p in P], [p[1] for p in P])[0]; f = self.craft_item
        if k == "mine": return {"action": k, "item": r.choice(RAW_MATERIALS), "per_min": r.choice((30, 60, 120, 300, 600))}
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
        if k == "connect":      # usually what a build really needs; sometimes any item
            if r.random() < .12: return {"action": k, "item": r.choice(FAB + RAW_MATERIALS), "to": r.choice((f(), "labs", "stock"))}
            missing_now = [(i, n) for n, q in W.F.items() for i in W.input_ports(q) if i not in q["connected_items"] and i != "power"]; makes_items = [(q["item"], r.choice(("stock", "labs"))) for q in W.F.values() if q.get("goes_out")]
            if not missing_now + makes_items: return {"action": "status"}
            i, a = r.choice(missing_now if missing_now and (r.random() < .75 or not makes_items) else makes_items or missing_now); o = {"action": k, "item": i, "to": a}
            if (D := [n for n, q in W.F.items() if q["item"] == i and n != a]) and r.random() < .4: o["from"] = r.choice(D)
            return o
        return {"action": "craft_item"}
    def whole_factory(self):
        """requirements and build as the AI requests them, using the machines listed in the calculation."""
        r = self.r; i, q = r.choice(FAB), r.choice((15, 30, 60, 120, 240)); R = self.J.C.d["craft_recipes"].get(i) or {}; available_inputs = sorted((R.get("e") or {})) if r.random() < .7 else []
        t = self.haz({"action": "requirements", "item": i, "per_min": q, **({"available": available_inputs} if available_inputs else {})})
        if not t or "fits in one factory" not in t: return
        P = [{"make": m[1], "machine": m[3], "count": min(48, int(m[2])), "inputs": [z.split()[-1] for z in m[4].split(" + ")]} for m in re.finditer(r"^- ([\w-]+): [\d.]+/min = (\d+) x ([\w-]+) .*?inputs: ([^\n]*)$", t, re.M)]
        if P: before_state = set(self.J.W.F); self.haz({"action": "build", "steps": P[::-1]}); self.finish_off(before_state)
    def finish_off(self, before_state):
        """Most new builds are finished by adding power and any missing inputs."""
        W = self.J.W
        for n in [n for n in W.F if n not in before_state]:
            if self.r.random() < .15: continue
            if "power" not in W.F[n]["connected_items"] and W.F[n]["site_kind"] not in ("defence", "wall", "power"): self.haz({"action": "power", "factory": n})
            for i in list(W.input_ports(W.F[n])) if n in W.F else ():
                if n in W.F and i != "power" and i not in W.F[n]["connected_items"] and self.r.random() < .9: self.haz({"action": "connect", "item": i, "to": n})
            if n in W.F and W.F[n].get("goes_out") and not W.F[n].get("destination_site") and self.r.random() < .4: self.haz({"action": "connect", "item": W.F[n]["item"], "to": "stock", "from": n})
    # --- what should never happen
    def snapshot(self):
        W = self.J.W; m = W.mod("craft_materials"); n = W.L(S + 'rcon.print(s.count_entities_filtered{force=f}-s.count_entities_filtered{force=f,type={"entity-ghost","character"}})'); return (m if isinstance(m, dict) else {}), int(n), {k: json.dumps(f["components"]) for k, f in W.F.items()}, int(W.L("rcon.print(game.tick)"))
    def missing_items(self):
        """Pieces recorded as part of a build that are missing from the map and are not listed as destroyed. Pieces covered by railway tracks remain assigned to their owner because they return when the tracks are removed."""
        W = self.J.W; C = {(q["name"], q["x"], q["y"]) for L in W.fallen_pieces(**({"spent_actions": True} if hasattr(W, "_mine_placements") else {})).values() for q in L} | {(q["name"], q["x"], q["y"]) for L in (getattr(W, "exhausted_sites", None) or {}).values() for q in L}
        P = [[k, p[0], p[1], p[2]] for k, f in W.F.items() for p in f["components"]]; o = []
        for i in range(0, len(P), 1500):
            z = W.J(S + 'local o={} for i,q in ipairs(helpers.json_to_table([==[%s]==])) do local p=prototypes.entity[q[2]] local c=p and p.type:find("belt",1,true) local z={area={{q[3]-.1,q[4]-.1},{q[3]+.1,q[4]+.1}},force=f} if c then z.type={"transport-belt","underground-belt","splitter"} else z.name=q[2] end if p and s.count_entities_filtered(z)==0 then o[#o+1]=i end end rcon.print(helpers.table_to_json(o))' % json.dumps(P[i:i + 1500])); o += [P[i + j - 1] for j in (z if isinstance(z, list) else [])]
        V = {(k, w[1], w[2]) for k, f in W.F.items() for w in f.get("wall_section", ())}
        return [q for q in o if (q[1], q[2], q[3]) not in C and not any(k != q[0] and (x, y) == (q[2], q[3]) for k, x, y in V)]
    def haz(self, a):
        if a["action"] in ("build", "mine", "labs", "refinery", "silo", "power_plant") and "near" not in a and self.r.random() < .35: a = {**a, "near": self.r.choice(["base", "north", "south", "east", "west", f"{self.r.randint(-300, 300)},{self.r.randint(-300, 300)}", "nowhere", *list(self.J.W.F)[-6:]])}      # random locations
        J = self.J; m0, n0, p0, t0 = self.snapshot(); t = time.time()
        try: res = J.execute_action(dict(a))
        except Exception as e:
            pile = traceback.extract_tb(e.__traceback__)[-1]; self.log.append({"action_details": a, "outcome": "EXCEPTION " + repr(e)[:300]}); self.point_toward("raised_exception", f"{type(e).__name__}: {str(e)[:200]} in {pathlib.Path(pile.filename).name}:{pile.name}\n{traceback.format_exc()[-1800:]}", a); return None
        seg = time.time() - t; self.log.append({"action_details": a, "outcome": res[:1500], "seg": round(seg, 1)}); self.ver and print(f"  {seg:.1f}s {json.dumps(a)[:150]} -> {res[:150]!r}", flush=True); m1, n1, p1, t1 = self.snapshot(); k = a["action"]; no = res.startswith(("NOT ", "Missing:"))
        if seg > 90 and k not in ("wait", "clear_nests"): self.point_toward("slow_one", f"{k} took over 90 s", a)
        if (z := re.search(r"Traceback|\bNone\b(?! of )|\bnan\b|\[object|LuaEntity|attempt to|TOOL ERROR|__\w+__/|\{\}|\(\)", res)): self.point_toward("odd text", f"shows {z[0]!r}: ...{res[max(0, z.start() - 80):z.end() + 80]}", a)
        if no and n1 > n0: self.point_toward("rejected but built", f"reported rejection but placed new pieces on the map. {res[:300]}", a)
        if no and set(p1) - set(p0): self.point_toward("rejected but recorded", f"reported rejection but recorded a new build. {res[:300]}", a)
        if no and t1 - t0 < 120 and (q := {i: m0[i] - m1.get(i, 0) for i in m0 if m0[i] - m1.get(i, 0) > 0}): self.point_toward("rejected but charged", f"reported rejection but spent materials. {res[:200]} :: {q}", a)
        if (q := self.missing_items()) and not self.already_now & {tuple(z) for z in q}: self.point_toward("lost pieces", f"{k} has missing pieces still recorded: {Counter_(q)} {q[:5]} :: {res[:300]}", a)
        self.already_now |= {tuple(z) for z in q}
        if not no and k in ("connect", "power", "expand", "mine", "refinery") and (L := J.W.long_pipes()): self.point_toward("oversized pipe network", f"{k} leaves a network with no flow: {list(L.values())[0]}", a) if not self.long_one else None; self.long_one = True
        return res
    def play_game(self):
        self.already_now, self.long_one = set(), False; self.J = GameSession(); t0 = time.time(); self.world(); self.ver and print(f'  map ready in {time.time() - t0:.0f} s, tech {self.tec}, enemies {self.enemy_entities}', flush=True); t0 = time.time()
        for o in [{"action": "power_plant", "mw": self.r.choice((3.6, 9, 20)), "kind": self.r.choice(("steam", "solar"))}, *({"action": "mine", "item": i, "per_min": self.r.choice((120, 300, 600))} for i in self.r.sample(RAW_MATERIALS, self.r.randint(1, 4)))]: before_state = set(self.J.W.F); self.haz(o); self.finish_off(before_state)
        while len(self.log) < self.max and time.time() - t0 < 600 and sum(q["entity_kind"] == "raised_exception" for q in self.findings) < 5:
            o = self.sort_order(); before_state = set(self.J.W.F)
            if o["action"] == "craft_item": self.whole_factory()
            elif self.haz(o) and o["action"] in ("mine", "refinery", "labs", "defend", "silo", "power_plant"): self.finish_off(before_state)
        # at the end, everything placed can be removed without orphaning pieces
        if self.r.random() < .5:
            W = self.J.W; before_state = {(p[0], p[1], p[2]) for f in W.F.values() for p in f["components"]}
            for n in list(W.F)[::-1]:
                if n in W.F: self.haz({"action": "dismantle", "factory": n})
            if W.F: self.point_toward("cannot be dismantled", f"remaining: {', '.join(f['site_kind'] for f in W.F.values())}: {self.log[-1]['outcome'][:200]}")

def Counter_(q): return dict(collections.Counter(z[1] for z in q).most_common(4))

def main():
    p = argparse.ArgumentParser(); [p.add_argument("--" + option, dest=n, type=t, default=d) for option, n, t, d in (("rounds", "combat_rounds", int, 0), ("seed", "map_seed", int, None), ("actions", "action_specs", int, 25), ("minutes", "elapsed_minutes", float, 0), ("output", "output_port", str, ""))]; p.add_argument("--watch", action="store_true"); q = p.parse_args()
    d = pathlib.Path(q.output_port or config.DATA_DIR / "random_play"); d.mkdir(parents=True, exist_ok=True); s = q.map_seed if q.map_seed is not None else random.SystemRandom().randrange(10 ** 8); t0, k, count_items = time.time(), 0, collections.Counter()
    while (not q.combat_rounds or k < q.combat_rounds) and (not q.elapsed_minutes or time.time() - t0 < q.elapsed_minutes * 60):
        R = PlayRound(s + k, q.action_specs, q.watch); k += 1; t = time.time()
        try: game_server.prepare_game(None, True, str(R.map_seed)); game_server.launch_game(); R.play_game()
        except Exception as e: R.point_toward("round interrupted", f"{type(e).__name__}: {str(e)[:300]}\n{traceback.format_exc()[-1500:]}")
        finally:
            try: game_server.stop_game()
            except Exception: pass
        count_items.update(h["call_signature"] for h in R.findings)
        with open(d / "findings.jsonl", "a", encoding="utf-8") as f: f.writelines(json.dumps(h, ensure_ascii=False) + "\n" for h in R.findings)
        with open(d / "rounds.jsonl", "a", encoding="utf-8") as f: f.write(json.dumps({"map_seed": R.map_seed, "action_specs": len(R.log), "completed_tasks": sum(not x["outcome"].startswith(("NOT", "Missing", "EXC")) for x in R.log), "findings": len(R.findings), "seg": round(time.time() - t), "tec": getattr(R, "tec", None), "enemy_entities": getattr(R, "enemy_entities", None)}) + "\n")
        if R.findings: (d / f"round-{R.map_seed}.json").write_text(json.dumps(R.log, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"round {k} seed {R.map_seed}: {len(R.log)} commands, {len(R.findings)} findings, {time.time() - t:.0f} s", flush=True)
    for f, n in count_items.most_common(): print(n, f)

if __name__ == "__main__": main()
