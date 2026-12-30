"""Lookup tools for the AI. Names, recipes, machines, and technologies all come from the running game."""
import difflib, functools, json, math, re, unicodedata, zipfile
from . import config, design_review
from .sandbox import CONVEYOR_BELTS, MACHINES, Rcon
MODS = [config.DATA_DIR / "game/mods"]
# Common player names missing from the game. One phrase per nickname, separated by commas.
NICKNAMES = {"automation-science-pack": "ciencia roja, red science", "logistic-science-pack": "ciencia verde, green science", "military-science-pack": "ciencia negra, ciencia gris, ciencia militar, black science, gray science",
          "chemical-science-pack": "ciencia azul, blue science", "production-science-pack": "ciencia morada, ciencia violeta, purple science", "utility-science-pack": "ciencia amarilla, yellow science", "space-science-pack": "ciencia blanca, ciencia espacial, white science",
          "electronic-circuit": "circuito verde, green circuit, chip verde, chip, circuito", "advanced-circuit": "circuito rojo, red circuit, chip rojo", "processing-unit": "circuito azul, blue circuit, chip azul, procesador, procesador azul",
          "transport-belt": "cinta amarilla, yellow belt, cinta, belt", "fast-transport-belt": "cinta roja, red belt", "express-transport-belt": "cinta azul, blue belt",
          "inserter": "insertor, brazo, brazo amarillo, brazo normal, brazo robotico, yellow inserter, robotic arm", "fast-inserter": "brazo rapido, brazo azul, blue inserter", "long-handed-inserter": "brazo largo, brazo rojo, red inserter, long inserter",
          "iron-plate": "hierro, iron, placa de hierro, plancha de hierro, lamina de hierro", "copper-plate": "cobre, copper, placa de cobre, plancha de cobre, lamina de cobre", "steel-plate": "acero, steel, placa de acero, plancha de acero",
          "iron-gear-wheel": "engranaje, gear, rueda dentada, rueda de engranaje, gear wheel", "copper-cable": "cable, cable de cobre, wire, copper wire", "stone-brick": "ladrillo, brick", "iron-ore": "mineral de hierro", "copper-ore": "mineral de cobre",
          "coal": "carbon", "plastic-bar": "plastico, plastic", "petroleum-gas": "gas, petroleum", "crude-oil": "petroleo, petroleo crudo, oil", "stone": "piedra",
          "assembling-machine-1": "ensambladora, ensambladora 1, assembler, assembler 1, maquina de ensamblaje, assembling machine", "assembling-machine-2": "ensambladora 2, assembler 2", "assembling-machine-3": "ensambladora 3, assembler 3",
          "stone-furnace": "horno, furnace, horno de piedra", "steel-furnace": "horno de acero", "electric-furnace": "horno electrico"}
EMPTY_ENTRIES = set("min minuto minute per normales quiero hazme haz necesito fabrica fabricar dame hacer de del la el los las un una unos unas por para con y a en of the for some i want need make please".split())
LUA = """local f=game.forces.player local o={craft_recipes={},machine_entities={},tec={},raw_materials={},with_fluid={},mods={},fluid_items={}}
for n in pairs(prototypes.fluid) do o.fluid_items[n]=true end
for n in pairs(script.active_mods) do o.mods[#o.mods+1]=n end
local function item_list(t) local r={} for k,v in pairs(t or {}) do if type(k)=='number' then r[v]=true else r[k]=true end end return r end
local function cats(r) local ok,c=pcall(function() return r.categories end) if ok and c then return item_list(c) end return {[r.category]=true} end
for n,r in pairs(prototypes.recipe) do if not r.hidden or n=='rocket-part' then local i,p={},{} for _,x in pairs(r.ingredients) do i[x.name]=x.amount end
 for _,x in pairs(r.products) do if x.name then p[x.name]=(p[x.name] or 0)+(x.amount or ((x.amount_min+x.amount_max)/2))*(x.probability or 1) end end
 o.craft_recipes[n]={s=r.energy,cat=cats(r),e=i,p=p,ok=f.recipes[n].enabled,origin=prototypes.get_history('recipe',n).created} end end
for _,t in pairs({'assembling-machine','furnace','rocket-silo'}) do for n,m in pairs(prototypes.get_entity_filtered{{filter='type',type=t}}) do if not m.hidden then
 local _,extra=pcall(function() return m.effect_receiver.base_effect.productivity end)
 o.machine_entities[n]={v=m.get_crafting_speed(),cat=item_list(m.crafting_categories),w=m.get_max_energy_usage()*60,coal_item=m.burner_prototype~=nil,comb=m.burner_prototype and item_list(m.burner_prototype.fuel_categories) or nil,extra=type(extra)=='number' and extra or 0,ok=f.recipes[n]~=nil and f.recipes[n].enabled} end end end
for n,t in pairs(f.technologies) do local d,a={},{} for _,e in pairs(t.prototype.effects) do if e.type=='unlock-recipe' then a[#a+1]=e.recipe end end for q in pairs(t.prerequisites) do d[#d+1]=q end
 local c={} for _,x in pairs(t.research_unit_ingredients) do c[#c+1]=x.name end o.tec[n]={ok=t.researched,pre=d,da=a,n=t.research_unit_count,c=c} end
for n,e in pairs(prototypes.get_entity_filtered{{filter='type',type='resource'}}) do local rf=e.mineable_properties.required_fluid for _,x in pairs(e.mineable_properties.products or {}) do o.raw_materials[x.name]=true if rf then o.with_fluid[x.name]=rf end end end
rcon.print(helpers.table_to_json(o))"""
sin = lambda t: "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")
uno = lambda w: w[:-2] if len(w) > 5 and w.endswith("es") and w[-3] not in "aeiou" else w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w      # plural -> singular, using a rough heuristic

def words(t):
    """Meaningful parts of the text. Numbers are amounts ("40 inserters") unless they come at the end ("assembler 3")."""
    p = re.findall(r"[a-z0-9]+", sin(t)); p = [x for x in p if x not in EMPTY_ENTRIES]
    return tuple(uno(x) for i, x in enumerate(p) if not x.isdigit() or i == len(p) - 1 and int(x) <= 3 and i)

def _localized(mod, language_code):
    """Mod strings: base game strings are in its folder, and the rest are in folders or ZIP files."""
    c = config.factorio() / "data" / mod / "locale" / language_code
    if c.is_dir(): return [p.read_text(encoding="utf-8-sig") for p in sorted(c.glob("*.cfg"))]
    for m in MODS:
        for p in sorted(m.glob(f"{mod}_*"), reverse=True) if m.is_dir() else []:
            if p.is_dir(): return [q.read_text(encoding="utf-8-sig") for q in sorted((p / "locale" / language_code).glob("*.cfg"))]
            try:
                with zipfile.ZipFile(p) as z: return [z.read(n).decode("utf-8-sig") for n in sorted(z.namelist()) if f"/locale/{language_code}/" in n and n.endswith(".cfg")]
            except (zipfile.BadZipFile, OSError): continue
    return []

def _names(mods, language_code):
    sal = {}
    for mod in ["base"] + sorted(m for m in mods if m != "base"):
        sec = ""
        for t in _localized(mod, language_code):
            for l in t.splitlines():
                if l.startswith("["): sec = l.strip()
                elif "=" in l and sec in ("[item-name]", "[fluid-name]", "[entity-name]", "[equipment-name]"):
                    k, v = l.strip().split("=", 1); sal.setdefault(k, re.sub(r"\[[^\]]*\]|__\d+__", "", v).strip() or k)
    return sal

class ItemLookup:
    def __init__(self, port_number, all_contents=False):
        """all_contents=True researches all technologies (test server only)."""
        self.port_number = port_number; self.chosen_option = {}; r = self.r = Rcon(port_number); r.lua("rcon.print(1)")
        if all_contents: r.lua("game.forces.player.research_all_technologies() rcon.print(1)")
        t = r.lua(LUA.replace("\n", " "))
        if not t.startswith("{"): raise RuntimeError(t[:600])
        self.d = json.loads(t); self.d["raw_materials"] = dict(self.d["raw_materials"] or {}, water=True); self.d["with_fluid"] = self.d["with_fluid"] if isinstance(self.d.get("with_fluid"), dict) else {}
        english = _names(self.d["mods"], "en"); self.nom = {**english, **_names(self.d["mods"], "es-ES")}
        self.items = {x for r in self.d["craft_recipes"].values() for x in (*r["p"], *r["e"])} | set(self.d["raw_materials"])
        design_review.ALIAS.update({i: r for i in self.items if i not in self.d["craft_recipes"] and (r := self.craft_recipe(i))})
        self.tec = {r: n for n, t in self.d["tec"].items() for r in t["da"] or []}
        self.phrases, self.pal = {}, {}
        for i in self.items | set(self.d["machine_entities"]):
            f = [i, self.nom.get(i, i), english.get(i, i), *NICKNAMES.get(i, "").split(",")]
            self.phrases[i] = {words(x) for x in f} - {()}; self.pal[i] = {w for x in f for w in words(x)}
        self._best_matches = functools.lru_cache(4096)(self._best_matches)

    def refresh_lookup(self):
        """Reloads data that changes with research."""
        t = self.r.lua("""local f=game.forces.player local o={r={},t={}} for n,r in pairs(f.recipes) do o.r[n]=r.enabled end for n,t in pairs(f.technologies) do o.t[n]=t.researched end rcon.print(helpers.table_to_json(o))""")
        d = json.loads(t)
        for n, r in self.d["craft_recipes"].items(): r["ok"] = d["r"].get(n, False)
        for n, m in self.d["machine_entities"].items(): m["ok"] = d["r"].get(n, False)
        for n, x in self.d["tec"].items(): x["ok"] = d["t"].get(n, False)

    def _best_matches(self, text_body, machine_entities=False):
        """[(similarity from 0 to 2, internal name)] from best to worst. 2 means an exact match."""
        q = words(text_body); pts = []
        if not q: return []
        for i in (self.d["machine_entities"] if machine_entities else self.items):
            if text_body.strip().lower() in (i, self.nom.get(i, i).lower()): pts.append((2.1, i)); continue     # keep accents: "carbón" is different from "carbono"
            if q in self.phrases[i]: pts.append((2, i)); continue
            def par(p, w): return 1 if p == w else 0 if p.isdigit() or w.isdigit() else difflib.SequenceMatcher(None, w, p).ratio() ** 3
            s = sum(max((par(p, w) for w in self.pal[i]), default=0) for p in q) / len(q)
            pts.append((round(s - .02 * min(len(f) for f in self.phrases[i]), 3), i))
        return sorted(pts, key=lambda x: (-x[0], x[1]))

    def _reads(self, i): return f"{i} ({self.nom.get(i, i)}" + (f"; players call it: {', '.join(NICKNAMES[i].split(', ')[:2])}" if i in NICKNAMES else "") + ")"

    def search_for(self, text_body, n=6):
        """Internal name from the name the user gives in Spanish or English."""
        pts = self._best_matches(str(text_body))[:n]
        return [self._reads(i) for s, i in pts if s > .5 and (s >= 2 or s > pts[0][0] - .25)]      # if one match clearly wins, skip the distracting alternatives

    def id(self, x, machine_entities=False):
        """Internal name, or None if the reference is unclear."""
        x = str(x).split(" (")[0].strip().strip("'\"`"); pts = self._best_matches(x, machine_entities)
        return pts[0][1] if pts and pts[0][0] >= .72 else None

    def lee(self, x, machine_entities=False):
        """(internal name or original text, notice if the text needed interpretation or was unclear)."""
        i = self.id(x, machine_entities)
        if i: return i, "" if words(str(x).split(" (")[0]) in self.phrases[i] else f"I read '{x}' as {i}."
        if machine_entities: return str(x), f"'{x}' is not a machine. Machines: {', '.join(m for m in self.d['machine_entities'] if m in MACHINES)}."
        q = self.search_for(x, 3); return str(x), f"'{x}' is not an item of the game." + (f" Did you mean {' or '.join(q)}?" if q else " Use search with another name.")

    def placement_settings(self):
        """Inserters available with current research: special bobinserters inserters and any vanilla ones still missing."""
        t = {"inserter_reach": "bob-long-inserters-1", "nearby_location": "bob-near-inserters", "diagonal": "bob-more-inserters-1", "diagonal2": "bob-more-inserters-2"}
        r = [k for k, n in t.items() if self.d["tec"].get(n, {}).get("ok")]
        return (*r, *(k for k, n in (("no_fast_inserter", "fast-inserter"), ("no_long_reach", "long-handed-inserter")) if not self.d["craft_recipes"].get(n, {}).get("ok")))

    def conveyor_belts(self):
        """Belts that can already be crafted."""
        return tuple(c for c in CONVEYOR_BELTS if c == "transport-belt" or self.d["craft_recipes"].get(c, {}).get("ok"))

    def craft_recipes(self, i):
        """Recipes that make the item, from most common to least: unlocked and base game recipes first, other mods last."""
        R = self.d["craft_recipes"]; owned_item = lambda n: {"base": 0, "space-age": 1, "quality": 1, "recycler": 1, "elevated-rails": 1}.get(R[n].get("origin"), 2)
        c = [n for n, r in R.items() if i in r["p"] and (n == i or "barrel" not in n and "recycling" not in n and i not in r["e"])]
        return sorted(c, key=lambda n: (n != i, not R[n]["ok"], owned_item(n), n != "basic-oil-processing", n != "solid-fuel-from-light-oil", len(R[n]["e"]), n))      # making solid fuel from light oil uses half as much fluid

    def craft_recipe(self, i): return self.chosen_option.get(i) or next(iter(self.craft_recipes(i)), None)

    def _choose(self, i, found_ones):
        """Of the recipes for an item, use one that can be made from what is on hand, or the standard one if none qualify."""
        self.chosen_option.pop(i, None); c = self.craft_recipes(i); R = self.d["craft_recipes"]
        if len(c) < 2 or c[0] == i: return self.craft_recipe(i)
        r = next((n for n in c if R[n]["ok"] and (e := set(R[n]["e"]) - {"water"}) and e <= found_ones), c[0])
        if r != c[0]: self.chosen_option[i] = r
        if design_review.ALIAS.get(i) != r: design_review.ALIAS[i] = r; design_review._rec.pop(i, None)
        return r

    def crafting_machine(self, rec):
        """The fastest belt that can be crafted and placed by the placer. If speeds tie, use the cheaper one."""
        c = [(n, m) for n, m in self.d["machine_entities"].items() if set(m["cat"]) & set(self.d["craft_recipes"][rec]["cat"])]
        unoccupied = [x for x in c if x[1]["ok"]]
        return max(unoccupied, key=lambda x: (x[0] in MACHINES, x[1]["v"], -x[1]["w"])) if unoccupied else min(c, key=lambda x: x[1]["v"], default=(None, None))

    def required_items(self, item, per_minute, on_hand=(), recipe_chain=None):
        """The full chain down to raw materials, with rates, machines, and missing technologies. If recipe_chain is a dictionary, writes the order and rates to it."""
        try: per_minute = float(per_minute)
        except (TypeError, ValueError): return f"\"per_min\" must be a number, not {per_minute!r}."
        if not 0 < per_minute < 1e6: return "\"per_min\" must be above 0 and below a million."
        item, a = self.lee(item); show_notices = [a]
        if item not in self.items: return a
        on_hand = [on_hand] if isinstance(on_hand, str) else list(on_hand or []); found_ones = set()
        for x in on_hand:
            i, a = self.lee(x); show_notices.append(a)
            if i == item: show_notices.append(f"{item} is what you want to make, so I ignored it in \"available\".")
            elif i in self.items: found_ones.add(i)
        sort_order, base, no_machine = [], set(), set()
        def lower_value(i, pile=()):
            r = None if i in found_ones or i in self.d["raw_materials"] else self._choose(i, found_ones)
            if r and not self.crafting_machine(r)[0]: no_machine.add(i); r = None
            if not r or i in pile: base.add(i); return
            for g in self.d["craft_recipes"][r]["e"]: lower_value(g, pile + (i,))
            if i not in sort_order: sort_order.append(i)
        lower_value(item); request_action = {item: per_minute}; l, coal_item, surplus_items = [], 0, {}
        show_notices = [x for x in dict.fromkeys(show_notices) if x]
        if not sort_order:
            req = (self.d.get("with_fluid") or {}).get(item)
            as_item = "has a recipe but no machine makes it: it is crafted by hand." if item in no_machine else "is pumped from water shores automatically by connect (with an offshore pump) when a factory needs it." if item == "water" else "is a raw fluid pumped from wells with pumpjacks: mine places pumpjacks on free wells joined by pipes, then give them power and connect brings it." if item in self.d["fluid_items"] else f"is mined with drills supplied with {req} (no tool sets up fluid mining: the player has to set it up)." if req else "is a raw resource: mine places electric drills on it, or gather mines it by hand."
            return " ".join(show_notices + [f"{item} ({self.nom.get(item, item)}) " + as_item])
        for i in reversed(sort_order):
            r = self.craft_recipe(i); R = self.d["craft_recipes"][r]; m, M = self.crafting_machine(r); q = request_action[i]; crafts = q / R["p"][i] / (1 + M["extra"])
            for g, k in R["e"].items(): request_action[g] = request_action.get(g, 0) + crafts * k
            reason_why = 60 / R["s"] * M["v"] * R["p"][i] * (1 + M["extra"]); n = q / reason_why
            fuel_burn = M["coal_item"] and "chemical" in (M["comb"] or {})
            if fuel_burn: coal_item += n * M["w"] * 60 / 4e6
            other_items = {g: crafts * k for g, k in R["p"].items() if g != i}
            for g, k in other_items.items(): surplus_items[g] = surplus_items.get(g, 0) + k
            l.append(f"- {i}: {q:.4g}/min = {math.ceil(n - 1e-6)} x {m}{'' if M['ok'] else ' [machine LOCKED]'} (one makes {reason_why:.4g}/min)" + ("" if r == i else f", recipe {r}" + (f" (or {', '.join(other_options)}; put its input in \"available\" to use it)" if (other_options := [n for n in self.craft_recipes(i) if n != r][:2]) else "")) + "; inputs: " + (" + ".join(f"{crafts*k:.4g}/min {g}" for g, k in R["e"].items()) or "nothing")
                     + (" + coal as fuel" if fuel_burn else f" + fuel ({', '.join(M['comb'] or {})})" if M["coal_item"] else "") + ("; also makes " + ", ".join(f"{k:.4g}/min {g}" for g, k in other_items.items()) if other_items else "") + ("" if R["ok"] else " [recipe LOCKED]"))
        if recipe_chain is not None: recipe_chain.update(sort_order=sort_order, request_action=request_action, base=sorted(base | ({"coal"} if coal_item else set())), goes_in={i: list(self.d["craft_recipes"][self.craft_recipe(i)]["e"]) for i in sort_order})
        missing_now, vis = [], set()
        def tec(t):
            if t in vis or t not in self.d["tec"] or self.d["tec"][t]["ok"]: return
            vis.add(t)
            for p in self.d["tec"][t]["pre"] or []: tec(p)
            missing_now.append(t)
        for i in sort_order:
            r = self.craft_recipe(i); m, M = self.crafting_machine(r)
            if not self.d["craft_recipes"][r]["ok"]: tec(self.tec.get(r))
            if not M["ok"]: tec(self.tec.get(m))
        def price(t): T = self.d["tec"][t]; return f"{t} ({T['n']} x {'+'.join(c.replace('-science-pack', '') for c in T['c'] or []) or 'no science'})"
        s = (" ".join(show_notices) + "\n" if show_notices else "") + f"{item} ({self.nom.get(item, item)}) at {per_minute:g}/min. From the final product down:\n" + "\n".join(l)
        s += "\nComes from outside: " + ", ".join(f"{request_action.get(b, 0):.4g}/min {b}" + (" (already available)" if b in found_ones else "") for b in sorted(base)) + (f", {coal_item:.3g}/min coal for furnaces" if coal_item else "")
        if surplus_items: s += "\nBy-products that must be used or stored, or production stops: " + ", ".join(f"{k:.4g}/min {g}" for g, k in surplus_items.items()) + (" (for advanced-oil-processing without stalling, use the refinery action instead of build)" if any(self.craft_recipe(i) == "advanced-oil-processing" for i in sort_order) else "")
        return s + ("\nTechnologies missing, in order: " + ", ".join(map(price, missing_now)) if missing_now else "\nAll technologies researched") + ("\nUse the silo action to place the rocket silo." if item == "rocket-part" else "")
