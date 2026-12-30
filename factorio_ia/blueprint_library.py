"""Mod data: details for any item or machine, and player blueprints for placing them. The AI looks up unfamiliar builds and reuses a blueprint that already works."""
import difflib
from collections import Counter
from . import config
from .sandbox import MACHINES
from .belt_router import STEP_DELTA, CROSSING, E

SIDE = {0: "north", 4: "east", 8: "south", 12: "west"}

class BlueprintLibrary:
    # --- details
    def record(self, text_body):
        C = self.C; i, notice_text = C.lee(text_body)
        if i not in C.items and i not in C.d["machine_entities"]: i2, _ = C.lee(text_body, True); i = i2 if i2 in C.d["machine_entities"] else i
        d = self.mod("record", n=i); e, o = d.get("e"), d.get("object_item"); R = C.d["craft_recipes"]
        if not e and not o and i not in C.d["fluid_items"]: return notice_text or f"'{text_body}' is not an item, a fluid or a machine of this game."
        l = [(notice_text + " " if notice_text else "") + f"{i} ({C.nom.get(i, i)})" + (f", from the mod {e['mod']}" if e and e.get("mod") not in (None, "base") else "") + "."]
        how_much = lambda x: ", ".join(f"{n:g} {k}" for k, n in x.items()) or "nothing"
        H = C.craft_recipes(i)
        for r in H[:4]:
            q = R[r]; M = sorted((n for n, m in C.d["machine_entities"].items() if set(m["cat"]) & set(q["cat"])), key=lambda n: (not C.d["machine_entities"][n]["ok"], n))
            l.append(f"Made {'by hand or ' if 'crafting' in q['cat'] else ''}with recipe {r}: {how_much(q['e'])} -> {how_much(q['p'])}, {q['s']:g} s at speed 1. Machines: {', '.join(n + ('' if C.d['machine_entities'][n]['ok'] else ' (locked)') for n in M[:6]) or 'none'}." + ("" if q["ok"] else f" LOCKED: research {C.tec.get(r, 'something')} first."))
        if len(H) > 4: l.append(f"{len(H) - 4} more recipes make it: {', '.join(H[4:12])}.")
        if not H:
            req = (C.d.get("with_fluid") or {}).get(i)
            l.append("It is pumped from water shores: connect brings water automatically with an offshore pump when a factory needs it, and power_plant builds its own." if i == "water" else "It is pumped from wells with pumpjacks: mine places pumpjacks on free wells joined by pipes, then give them power and connect can bring it to a factory." if i in C.d["raw_materials"] and i in C.d["fluid_items"] else f"It is mined with electric drills fed with {req}. No tool sets up fluid mining: the player has to set it up, and then connect can bring it from a belt." if req else "It is a raw ore: mine places electric drills on it, or gather mines it by hand." if i in C.d["raw_materials"] else "No recipe makes it.")
        U = [r for r, q in R.items() if i in q["e"] and not any(z in r for z in ("recycling", "barrel", "parameter-"))]
        if U: l.append(f"Used in {len(U)} recipes: {', '.join(U[:12])}{'...' if len(U) > 12 else ''}.")
        if o: l.append(f"As an item: {o['pile']} per stack" + (f"; it burns: {o['power_draw'] / 1e6:g} MJ" if o.get("power_draw") else "") + (f"; module effects: {', '.join(f'{k} {v:+.0%}' for k, v in d['upgrade_module'].items() if isinstance(v, (int, float)))}" if d.get("upgrade_module") else "") + ".")
        if e:
            t = [f"Placed, it is a {e['entity_kind']} of {e['w']}x{e['h']} tiles"]
            if e.get("electric_machine"): t.append("runs on electricity" + (f", up to {e['items_consumed'] / 1000:g} kW" if e.get("items_consumed") else ""))
            if e.get("fuel_burn"): t.append(f"burns {' or '.join(e['fuel_burn'])} fuel" + (f", up to {e['items_consumed'] / 1000:g} kW" if e.get("items_consumed") else ""))
            for k, f in (("da", lambda v: f"gives up to {v / 1000:g} kW"), ("speed_now", lambda v: f"crafting speed {v:g}"), ("upgrade_modules", lambda v: f"{v} module slots"), ("storage_chest", lambda v: f"{v} storage slots"), ("conveyor_belt", lambda v: f"carries {v:.0f} items/min"), ("crossing_step", lambda v: f"goes underground up to {v:g} tiles"), ("mine_site", lambda v: f"mining speed {v:g}"), ("search_radius", lambda v: f"mines {2 * v:g}x{2 * v:g} tiles"), ("inserter_reach", lambda v: f"range {v:g}")):
                if e.get(k): t.append(f(e[k]))
            l.append("; ".join(t) + ".")
            for q in e.get("fluid_items") or []:
                if q["c"]: l.append(f"Fluid {q['entity_kind'] if q['entity_kind'] != 'none' else 'connection'}" + (f" for {q['filter_spec']}" if q.get("filter_spec") else "") + (f", holds {q['vol']:g}" if q.get("vol") else "") + ": " + ", ".join(f"at ({x:g},{y:g}) from its centre, facing {SIDE.get(s, s)}" for x, y, s, _ in q["c"]) + " (when it faces north).")
            if e["n"] in C.d["machine_entities"]:
                P = sorted(r for r, q in R.items() if set(q["cat"]) & set(C.d["machine_entities"][e["n"]]["cat"]) and not any(z in r for z in ("recycling", "barrel", "parameter-"))); S = [r for r in P if R[r]["ok"]]
                l.append(f"It can make {len(P)} recipes, {len(S)} unlocked: {', '.join(S[:25])}{'...' if len(S) > 25 else ''}.")
                l.append("Use the silo action to place the rocket silo." if e["n"] == "rocket-silo" else "build knows how to place it." if e["n"] in MACHINES else "build does not know how to place this machine: it only goes on the map inside a blueprint made by the player (see blueprints).")
            elif e["entity_kind"] == "mining-drill" and e["n"] == "pumpjack":
                l.append("mine places pumpjacks on free fluid wells (such as crude-oil) and joins them with pipes.")
            elif e["entity_kind"] == "mining-drill" and e["n"] != "electric-mining-drill":
                l.append("mine places electric-mining-drill on dry ores and pumpjack on fluid wells; no tool places this extractor on resource patches (the player has to place it).")
            elif e["n"] in ("solar-panel", "accumulator"):
                l.append('power_plant with kind "solar" places solar panels (and accumulators when available).')
        return "\n".join(l)

    # --- blueprints
    def _text_bodies(self):
        c = config.ROOT_DIR / "blueprints"
        def read_one(p):
            try: return p.read_text(encoding="utf-8-sig").strip()
            except (OSError, UnicodeDecodeError): return None      # deleted, locked or not text: the others still work
        return [{"n": p.stem, "t": t} for p in sorted(c.glob("*.txt")) if (t := read_one(p)) is not None] if c.is_dir() else []
    def _balance(self, p):
        """What a blueprint consumes and produces per minute at full speed: (inputs, outputs, locked recipes, any furnaces without a recipe?)."""
        n = Counter(); wrong_ones = set(); doubt = False
        for k, v in (p["rec"] or {}).items():
            m, r = k.split("|"); q = self.C.d["craft_recipes"].get(r); M = self.C.d["machine_entities"].get(m)
            if not r: doubt = True; continue
            if not q or not M: continue
            if not q["ok"]: wrong_ones.add(r)
            c = 60 * v * M["v"] / q["s"]
            for i, x in q["e"].items(): n[i] -= c * x
            for i, x in q["p"].items(): n[i] += c * x * (1 + M["extra"])
        return {i: -x for i, x in n.items() if x < -.01}, {i: x for i, x in n.items() if x > .01}, sorted(wrong_ones), doubt
    def station_blueprints(self):
        r = self.mod("station_blueprints", text_bodies=self._text_bodies()); P = r["l"] or []; L = [p if isinstance(p, dict) else {} for p in P]
        return L, r["bad_ones"] or []
    def list_plans(self):
        P, bad_ones = self.station_blueprints()
        if not P: return "The player has left no blueprints yet. They can put them on the shelf of blueprints of this game, or save blueprint strings as .txt files in the blueprints/ folder." + (f" These could not be read: {', '.join(bad_ones)}." if bad_ones else "")
        T = self.mod("craft_materials"); T = T if isinstance(T, dict) else {}; l = []
        for p in P[:40]:
            ent, sal, wrong_ones, doubt = self._balance(p); c = p["cost_amount"] or {}; q = Counter(p["components"]).most_common(7); sin = [i for i in c if T.get(i, 0) < c[i] and not any(self.C.d["craft_recipes"][r]["ok"] for r in self.C.craft_recipes(i))]
            reason_why = lambda d: ", ".join(f"{i} {x:.0f}/min" for i, x in sorted(d.items(), key=lambda z: -z[1])[:8])
            l.append(f"- \"{p['n']}\": {p['w']}x{p['h']} tiles, {p['k']} pieces ({', '.join(f'{n} {i}' for i, n in q)}{'...' if len(p['components']) > 7 else ''})." + (f" Makes {reason_why(sal)}." if sal else "") + (f" Takes {reason_why(ent)}." if ent else "") + (" It has furnaces: they smelt whatever you bring." if doubt else "") + (f" LOCKED for now: {', '.join([*wrong_ones, *sin][:6])}." if wrong_ones or sin else ""))
        return "Blueprints made by the player. They are designs that work, also with machines of mods; place_blueprint puts one on the map, paid from the stock:\n" + "\n".join(l) + (f"\n{len(P) - 40} more." if len(P) > 40 else "") + (f"\nCould not be read: {', '.join(bad_ones)}." if bad_ones else "")

    def place_plan(self, name_text, adjacent_to="base", target_area=None):
        from .world import CannotDo
        c = () if adjacent_to.lower() == "base" else [((q[0] + q[2]) / 2, (q[1] + q[3]) / 2) for q in [self.F[adjacent_to]["area_box"]]]
        P, _ = self.station_blueprints(); N = {p["n"].lower(): p for p in P}; k = name_text.strip().strip('"').lower()
        if k not in N: c = difflib.get_close_matches(k, N, 1, .75); raise CannotDo(f"there is no blueprint called {name_text!r}" + (f"; did you mean \"{N[c[0]]['n']}\"?" if c else ". See blueprints"))
        p = N[k]; ent, sal, wrong_ones, doubt = self._balance(p); cost_amount = p["cost_amount"] or {}
        if p.get("item_quality"): raise CannotDo("this blueprint asks for pieces of a quality above normal, and the stock is counted without quality")
        if wrong_ones: raise CannotDo("these recipes of the blueprint are locked: " + ", ".join(f"{r} (research {self.C.tec.get(r, 'something')})" for r in wrong_ones[:6]))
        if (z := [i for i in p["components"] if "rail" in i or i in ("train-stop", "locomotive", "cargo-wagon", "fluid-wagon")]): raise CannotDo(f"it has tracks or trains ({', '.join(z[:3])}): those are only laid by train, which keeps the signals safe")
        g, prepare_game, charge_cost = self._pay(cost_amount); text_bodies = self._text_bodies(); turn_piece, r, reason_given = 0, None, "no free place of that size"
        for _ in range(2):
            w, h = (p["h"], p["w"]) if turn_piece % 8 else (p["w"], p["h"])
            build_locations = self.sites_in_area(target_area, (-22, -4, w + 4, h + 4), (-1, -1, w + 1, h + 1)) if target_area else self.build_locations(w, h, c)[:6]
            for x, y in build_locations:
                r = self.mod("place_blueprint_plan", text_bodies=text_bodies, name_text=p["n"], x=x, y=y, dir=turn_piece)
                if not r.get("wrong_ones"): break
                reason_given = "; ".join(r["wrong_ones"])[:300]; r = None
            if not r: raise CannotDo(f"the blueprint does not fit anywhere near the base: {reason_given}")
            S = [s for s in r["connection_openings"]["goes_out"] or [] if len(s["items"]) == 1]
            if turn_piece or not S or any(s["d"] == E for s in S): break
            turn_piece = (E - S[0]["d"]) % 16; self.mod("remove_blueprint")      # rotate it so the output faces east, like all builds
        if prepare_game.completed_work:
            self.mod("remove_blueprint"); completed_tasks = prepare_game()
            r = self.mod("place_blueprint_plan", text_bodies=text_bodies, name_text=p["n"], x=x, y=y, dir=turn_piece)
            if r.get("wrong_ones"): raise CannotDo("the game refuses the blueprint after crafting, nothing was built: " + "; ".join(r["wrong_ones"])[:300] + self._completed_tasks_notice(completed_tasks))
        charge_cost(); self.mod("validate_blueprint"); L = r["l"]; B = r["connection_openings"]; S = sorted((s for s in B["goes_out"] or [] if len(s["items"]) == 1 and s["d"] == E), key=lambda s: -sal.get(s["items"][0], 0)); F = [q for q in B["fluid_items"] or []]
        fluid_pipe = next((q for q in F if not q["goes_in"] and q["fluid_type"] in sal), None); s = S[0] if S else None
        item = s["items"][0] if s else fluid_pipe["fluid_type"] if fluid_pipe else max(sal, key=sal.get) if sal else p["n"]; craft_item = item in sal
        connection_openings = [{"c": b["c"], "d": b["d"], "items": b["items"] or []} for b in B["goes_in"] or [] if b["items"]]
        n = self.new_one(site_kind="factory" if craft_item else "blueprint", item=item, layout_blueprint=p["n"], per_minute=round(sal.get(item, 0), 1), connection_openings=connection_openings, fluid_items=[{"c": q["c"], "fluid_type": q["fluid_type"]} for q in F if q["goes_in"]],
            goes_out={"c": s["c"], "entity_kind": s["entity_kind"] if s["entity_kind"] in CROSSING else "transport-belt"} if s else {"c": fluid_pipe["c"], "entity_kind": "pipe"} if fluid_pipe else None, area_box=[x - 1, y - 1, x + w + 1, y + h + 1], components=self._item_list(L)); self.instant()
        if (pipe_entities := [{"name": "pipe", "x": q["c"][0] + .5, "y": q["c"][1] + .5, "dir": 0} for q in F if q["goes_in"] or q is fluid_pipe]):      # the pipe waiting at each port, as in our own factories
            try: g = Counter(g) + Counter(self.build_entities(pipe_entities, origin=n)); self.instant()
            except CannotDo as e: t_ = f" WARNING: the pipes at its fluid inputs could not be placed: {e}."
            else: t_ = ""
        else: t_ = ""
        if not any("pole" in e["name"] or e["name"] == "substation" for e in L) and not self.without_power(n): self.F[n]["connected_items"].append("power"); self.save_game()
        t = f"PLACED: {n} is the player's blueprint \"{p['n']}\"" + (f", turned so that its output faces east" if turn_piece else "") + f", with {len(L)} pieces, {self.where_at(n, target_area)}." + (f" It makes {item}, up to {sal[item]:.0f}/min with everything it takes." if craft_item else "")
        single_use = [b["items"][0] for b in connection_openings if len(b["items"]) == 1 and b["items"] != ["?"]]
        if single_use: t += f" Belts to connect: {', '.join(dict.fromkeys(single_use))}."
        if any(b["items"] == ["?"] for b in connection_openings): t += " It has input belts that lead to furnaces: connect the ore you want to them."
        if (m := [b for b in connection_openings if len(b["items"]) > 1]): t += " WARNING: " + "; ".join(f"the belt that enters at ({b['c'][0]},{b['c'][1]}) carries {' and '.join(b['items'])} mixed, and connect cannot do that" for b in m) + ": the player has to join it."
        if (o := [q for q in B["goes_out"] or [] if q is not s]): t += " Other outputs, not connected: " + ", ".join(f"{'+'.join(q['items'])} at ({q['c'][0]},{q['c'][1]})" for q in o) + "."
        if (missing_now := [i for i in ent if i not in {z for b in connection_openings for z in b["items"]} | {q["fluid_type"] for q in F}]): t += f" It also takes {', '.join(missing_now)}, and no free input for that was found: look at how the blueprint gets it."
        if r.get("upgrade_modules"): t += " Its modules were not put in: " + ", ".join(f"{v} {i}" for i, v in r["upgrade_modules"].items()) + "."
        return t + t_ + self.wait_time(n), dict(g)
