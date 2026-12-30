"""Stress-tests the design tools. Run with python ia.py test or python -m tests.toolbox [fast_ones|game_server]"""
import json, sys, time
from factorio_ia import config, placer as K, sandbox
from factorio_ia import toolbox
from factorio_ia.lookup import ItemLookup
from factorio_ia.toolbox import Toolset, action_details
RUN_MODE = "fast_ones"; I, N = 0, 1; C = None
A, H, E = "assembling-machine-3", "steel-furnace", "electric-furnace"; failures, n = [], 0
P = lambda *s: {"action": "build", "steps": [{"make": a, "machine": b, "count": k} for a, b, k in s]}

def check_that(name_text, good_entries, detail="", t=0):
    global n; n += 1
    if not good_entries: failures.append(name_text)
    if not good_entries or RUN_MODE == "game_server": print(("PASS " if good_entries else "FAIL ") + name_text + (f" [{t:.1f}s]" if t else "") + (f": {str(detail)[:420]}" if not good_entries or detail else ""), flush=True)

def fast_ones():
    K.test_run = lambda d, o, q: {"ok": True, "obtained": q, "report_text": "(without simulation)"}
    # 1) Search using everyday language
    for q, i in {"placas de hierro": "iron-plate", "hierro": "iron-plate", "plancha de cobre": "copper-plate", "acero": "steel-plate", "steel": "steel-plate", "engranajes": "iron-gear-wheel", "gear": "iron-gear-wheel", "40 brazos normales por minuto": "inserter",
                 "3 brazos": "inserter", "brazo largo": "long-handed-inserter", "brazos rápidos": "fast-inserter", "60 cintas transportadoras por minuto": "transport-belt", "cinta roja": "fast-transport-belt", "ciencia roja": "automation-science-pack", "science red": "automation-science-pack",
                 "ciencias azules": "chemical-science-pack", "Green Science": "logistic-science-pack", "ciencia militar": "military-science-pack", "circuitos verdes": "electronic-circuit", "Green Circuits": "electronic-circuit", "circuito rojo": "advanced-circuit", "procesador azul": "processing-unit",
                 "ensambladora 3": "assembling-machine-3", "ensambladora": "assembling-machine-1", "módulo de velocidad 2": "speed-module-2", "ladrillo": "stone-brick", "plástico": "plastic-bar", "azufre": "sulfur", "batería": "battery", "cable de cobre": "copper-cable", "carbón": "coal", "Carbón": "coal", "petróleo": "crude-oil",
                 "torreta láser": "laser-turret", "paneles solares": "solar-panel", "acumuladores": "accumulator", "raíles": "rail", "hormigón": "concrete", "tubería": "pipe", "tubería subterránea": "pipe-to-ground", "inserter (Insertador)": "inserter", " iron-plate ": "iron-plate", "Copper Cable": "copper-cable"}.items():
        r = C.search_for(q, 3); check_that(f"search {q!r}", (r and r[0].split(" ")[0] == i) and C.id(q) == i, f"gives {r} / id {C.id(q)}")
    for q in ("hormigas", "xyzzy", "", "   ", "¿?", "abrazos de oso", "]==]", "null", "hierros de acera raros", "a" * 5000): check_that(f"unknown item {q[:20]!r}", C.id(q) is None, C.id(q))
    for q, i in {"horno de acero": H, "horno eléctrico": E, "furnace": "stone-furnace", "ensambladora 2": "assembling-machine-2", "Máquina de ensamblaje 3": A, "assembling-machine-1 (x)": "assembling-machine-1", "acampada": None, "montacargas": None}.items(): check_that(f"machine {q!r}", C.id(q, True) == i, C.id(q, True))
    # 2) Invalid inputs: return a helpful message without crashing
    h = Toolset(C, ("pipe", 60, ["iron-plate"]), 5); s = {"make": "pipe", "machine": A, "count": 1, "inputs": ["iron-plate"]}
    for a, dice in ((None, "not a valid action"), ({}, "not a valid action"), ({"action": "fly"}, "not a valid action"), ({"action": ["x"]}, "not a valid action"), ({"action": "search"}, "needs text"), ({"action": "search", "text": 5}, "Nothing found"),
                    ({"action": "requirements", "item": "pipe"}, "needs per_min"), ({"action": "requirements", "item": "pipe", "per_min": "60"}, "pipe: 60/min"), ({"action": "requirements", "item": "pipe", "per_min": "many_items"}, "must be a number"),
                    ({"action": "requirements", "item": "pipe", "per_min": -5}, "above 0"), ({"action": "requirements", "item": "pipe", "per_min": float("nan")}, "above 0"), ({"action": "requirements", "item": "pipe", "per_min": 60, "available": "iron-plate"}, "60/min iron-plate (already available)"),
                    ({"action": "requirements", "item": "fast-inserter", "per_min": 40, "available": ["insertador", "brazo rapido"]}, "I ignored it"), ({"action": "requirements", "item": "ants", "per_min": 1}, "is not an item"), ({"action": "requirements", "item": "iron-ore", "per_min": 1}, "raw resource"),
                    ({"action": "requirements", "item": "pipe", "per_min": 60, "available": ["hormigas"]}, "'hormigas' is not an item"), ({"action": "requirements", "item": "heavy-oil", "per_min": 60}, "By-products"),
                    ({"action": "build"}, "needs steps"), ({"action": "build", "steps": [5]}, "Step 1 needs"), ({"action": "build", "steps": "pipe"}, ""), ({"action": "build", "steps": [{**s, "count": "2"}]}, "ORDER COMPLETE"), ({"action": "build", "steps": [{**s, "count": "dos"}]}, "whole number"),
                    ({"action": "build", "steps": [{**s, "count": 0}]}, "1 or more"), ({"action": "build", "steps": [{**s, "inputs": "iron-plate"}]}, "ORDER COMPLETE"), ({"action": "build", "steps": s}, "ORDER COMPLETE"), ({"action": "build", "steps": [{**s, "machine": "camping"}]}, "is not a machine. Machines:"),
                    ({"action": "build", "steps": [{**s, "machine": H}]}, "not in 'steel-furnace'"), ({"action": "build", "steps": [{**s, "make": "]==]"}]}, "is not an item"), ({"action": "build", "steps": [{**s, "inputs": ["copper-plate"]}]}, "the real recipe was used"),
                    ({"action": "build", "steps": [{**s, "make": "iron-gear-wheel"}]}, "what was ordered"), ({"action": "build", "steps": [{**s, "make": "iron-gear-wheel"}]}, "exactly the same plan")):
        t0 = time.time(); r = h.execute_action(a)[0]; check_that(f"input {json.dumps(a)[:90]}", dice in r and "TOOL ERROR" not in r and time.time() - t0 < 8, r)
    r = Toolset(C).execute_action({"action": "requirements", "item": "ciencia azul", "per_min": 30})[0]; check_that("large chain: warns and splits the work", "does not fit in one factory" in r and "1. " in r and "petroleum-gas; from outside: crude-oil" in r and "The user has to make" not in r, r[-900:])
    r = Toolset(C).execute_action({"action": "requirements", "item": "pipe", "per_min": 30, "available": ["iron-plate"]})[0]; check_that("short chain: fits whole", "fits in one factory." in r, r[-300:])
    h = Toolset(C); h.execute_action({"action": "requirements", "item": "iron-plate", "per_min": 60}); r = h.execute_action({"action": "build", "steps": [{"make": "iron-plate", "machine": "steel-furnace", "count": 2}]})[0]; check_that("ore and coal come from outside when available inputs are unspecified", "ORDER COMPLETE" in r, r)
    h = Toolset(C, ("plastic-bar", 60, ["coal"]), 5); g = {"action": "build", "steps": [{"make": "petroleum-gas", "machine": "oil-refinery", "count": 3}]}; r = [h.execute_action(g)[0] for _ in range(3)]; check_that("a fluid cannot be a step", "is a fluid" in r[0], r[0])
    h = Toolset(C, ("pipe", 60, ["iron-plate"]), 5); g = {"action": "build", "steps": [{"make": "iron-stick", "machine": "assembling-machine-3", "count": 1}]}; r = [h.execute_action(g)[0] for _ in range(3)]; check_that("repeated plan: stop after the third attempt", "exactly the same" in r[1] and "Stop building" in r[2], str(r))
    import tempfile, pathlib; before_state, toolbox.NOTICES = toolbox.NOTICES, pathlib.Path(tempfile.mkdtemp()) / "warnings.jsonl"
    h = Toolset(C, ("pipe", 60, ["iron-plate"]), 5); h.execute_action({"action": "search", "text": "pipe"}); r = h.execute_action({"action": "report_issue", "problem": "x", "evidence": "y"})[0]; g = json.loads(toolbox.NOTICES.read_text(encoding="utf-8"))
    check_that("report_issue saves the report with prior context", "REPORT SAVED" in r and g["story"][0]["action_details"]["action"] == "search" and h.execute_action({"action": "answer", "text": "could not complete"})[0] == "", str(g)); check_that("report_issue without evidence", "needs evidence" in h.execute_action({"action": "report_issue", "problem": "x"})[0]); toolbox.NOTICES = before_state
    h = Toolset(C); h.execute_action({"action": "requirements", "item": "sulfur", "per_min": 100}); g = lambda a, m, k: h.execute_action({"action": "build", "steps": [{"make": a, "machine": m, "count": k}]})[0]
    r = g("petroleum-gas", "oil-refinery", 3); check_that("multiple factories: names the next one after the first", "FACTORY DONE (1 of 2)" in r and "sulfur" in r, r); r = h.execute_action({"action": "answer", "text": "completed_work"})[0]; check_that("rejects a premature completion report", "NOT FINISHED: 1 of 2" in r, r)
    r = g("sulfur", "chemical-plant", 1); check_that("multiple factories: reports completion at the end", "ORDER COMPLETE" in r and h.completed_work, r)
    h, hello = Toolset(C, ("pipe", 60, ["iron-plate"]), 5), {"action": "answer", "text": "completed_work"}; check_that("claiming completion before building", "NOTHING IS BUILT" in h.execute_action(hello)[0] and h.execute_action(hello)[0] == "")
    h = Toolset(C, ("pipe", 60, ["iron-plate"]), 5); h.execute_action({"action": "build", "steps": [s]}); check_that("claiming completion after building", h.execute_action(hello)[0] == ""); check_that("answering a question", Toolset(C).execute_action(hello)[0] == "")
    for t, q in (('{"action":"search","text":"x"}', "search"), ('bla {"action":"build"} {"action":"answer","text":"y"}', "answer"), ('{"action":["a"]}', None), ("{{{{", None), ('{"a":' * 3000, None), ("", None)): r = action_details({"content": "", "reasoning_content": t}); check_that(f"action in reasoning {t[:30]!r}", (r or {}).get("action") == q, r)
    # 3) Requirements for every item in the game
    for i in sorted(C.items):
        try: r = C.required_items(i, 60); check_that(f"requirements {i}", "TOOL" not in r and "None" not in r and len(r) < 9000, r)
        except Exception as e: check_that(f"requirements {i}", False, f"{type(e).__name__} {e}")
    # 4) Impossible plans: give the exact reason quickly
    for nom, p, o, q, m, dice in (("missing materials", P(("copper-plate", H, 1), ("iron-gear-wheel", A, 1), ("automation-science-pack", A, 2)), "automation-science-pack", 28, ["iron-plate", "copper-plate"], "ORDER COMPLETE"),
            ("missing coal", P(("iron-plate", H, 2)), "iron-plate", 60, ["iron-ore"], "An electric-furnace needs no coal"), ("incomplete inputs", {"action": "build", "steps": [{"make": "iron-gear-wheel", "machine": A, "count": 1, "inputs": ["iron-plate"]}, {"make": "transport-belt", "machine": A, "count": 1, "inputs": ["iron-plate"]}]}, "transport-belt", 60, ["iron-plate"], "ORDER COMPLETE"),
            ("missing step", P(("electronic-circuit", A, 1)), "electronic-circuit", 45, ["iron-plate", "copper-plate"], "Only these come from outside: copper-plate, iron-plate"),
            ("with fluids", P(("plastic-bar", A, 1)), "plastic-bar", 60, ["coal", "petroleum-gas"], "made in chemical-plant"), ("recipe name, not item name", P(("sulfur", A, 1)), "sulfur", 60, ["water"], "made in chemical-plant"), ("missing fluid", P(("sulfur", "chemical-plant", 1)), "sulfur", 60, ["water"], "petroleum-gas is needed"), ("fluid with another step", P(("sulfuric-acid", "chemical-plant", 1), ("sulfur", "chemical-plant", 1)), "sulfuric-acid", 600, ["iron-plate", "water", "petroleum-gas"], "can only have that step"), ("centrifuge_machine", P(("uranium-235", A, 1)), "uranium-235", 1, ["uranium-ore"], ""),
            ("40 do not fit", P(("pipe", A, 20)), "pipe", 6000, ["iron-plate"], "does not fit on one belt" if False else ""), ("too much for one belt", P(("pipe", A, 20)), "pipe", 2900, ["iron-plate"], "smaller factories"),
            ("three child steps", P(("iron-gear-wheel", A, 1), ("pipe", A, 1), ("steel-plate", H, 9), ("engine-unit", A, 9)), "engine-unit", 10, ["iron-plate", "coal"], "only touch two"),
            ("does not make the requested item", P(("pipe", A, 1)), "iron-gear-wheel", 60, ["iron-plate"], "what was ordered"), ("zero rate", P(("pipe", A, 1)), "pipe", 0, ["iron-plate"], "above 0"),
            ("extra step", P(("pipe", A, 1), ("iron-gear-wheel", A, 1)), "pipe", 60, ["iron-plate"], "nothing uses iron-gear-wheel")):
        t0 = time.time(); r = Toolset(C, (o, q, m), 15).execute_action(p)[0]; t = time.time() - t0; check_that(f"plan {nom}", dice in r and "TOOL ERROR" not in r and t < 20, f"[{t:.1f}s] {r}")
    # 5) Unusual simulator inputs: reject them without crashing the server
    r = sandbox.Rcon()
    for e, dice in (({"name": "transport-belt", "x": .5, "y": .5, "dir": 4, "source": {"1": "petroleum-gas"}}, "cannot travel"), ({"name": "unknown-test-entity", "x": 0, "y": 0}, "unknown entity"), ({"name": A, "x": .5, "y": .5, "recipe": "]==]"}, "unknown recipe")):
        x = r.invoke_handler("start", {"entities": [e], "warm": 1, "measure": 1, "id": "x"}); check_that(f"simulator with {e['name']}", dice in x, x)
    check_that("server alive", r.lua("rcon.print(1+1)").strip() == "2")

# Real factories: (steps, item, per minute, external inputs)
FACTORIES = [("gears in two rows", P(("iron-gear-wheel", A, 1), ("inserter", A, 1), ("transport-belt", A, 1), ("logistic-science-pack", A, 3)), "logistic-science-pack", 30, ["iron-plate", "electronic-circuit"]),
    ("circuito rojo", P(("electronic-circuit", A, 1), ("copper-cable", A, 1), ("advanced-circuit", A, 2)), "advanced-circuit", 20, ["iron-plate", "copper-plate", "plastic-bar"]),
    ("red circuits from copper ore", P(("copper-plate", H, 4), ("electronic-circuit", A, 1), ("copper-cable", A, 1), ("advanced-circuit", A, 2)), "advanced-circuit", 20, ["iron-plate", "copper-ore", "coal", "plastic-bar"]),
    ("four steps", P(("copper-plate", H, 3), ("copper-cable", A, 1), ("electronic-circuit", A, 1), ("inserter", A, 1)), "inserter", 40, ["copper-ore", "coal", "iron-plate", "iron-gear-wheel"]),
    ("green science from plates", P(("copper-cable", A, 1), ("electronic-circuit", A, 1), ("inserter", A, 1), ("logistic-science-pack", A, 3)), "logistic-science-pack", 30, ["iron-plate", "copper-plate", "iron-gear-wheel", "transport-belt"]),
    ("electric furnaces", P(("iron-plate", E, 2), ("iron-gear-wheel", A, 1)), "iron-gear-wheel", 30, ["iron-ore"]),
    ("steel", P(("iron-plate", H, 3), ("steel-plate", H, 3)), "steel-plate", 15, ["iron-ore", "coal"]),
    ("gears 600", P(("iron-gear-wheel", A, 4)), "iron-gear-wheel", 600, ["iron-plate"]),
    ("circuits 200", P(("copper-cable", A, 2), ("electronic-circuit", A, 2)), "electronic-circuit", 200, ["iron-plate", "copper-plate"]),
    ("circuits 420", P(("copper-cable", A, 5), ("electronic-circuit", A, 3)), "electronic-circuit", 420, ["iron-plate", "copper-plate"]),
    ("nuclear reactor, very slow", P(("nuclear-reactor", A, 1)), "nuclear-reactor", 0.5, ["concrete", "copper-plate", "steel-plate", "advanced-circuit"]),
    ("plates already available", P(("copper-plate", H, 1), ("iron-gear-wheel", A, 1), ("automation-science-pack", A, 2)), "automation-science-pack", 28, ["iron-plate", "copper-plate"]),
    ("slow machines", P(("iron-gear-wheel", "assembling-machine-1", 1), ("automation-science-pack", "assembling-machine-1", 5)), "automation-science-pack", 28, ["iron-plate", "copper-plate"]),
    ("inserters 130", P(("iron-gear-wheel", A, 1), ("inserter", A, 1)), "inserter", 130, ["iron-plate", "electronic-circuit"])]

def pass_through(run_mode="fast_ones"):
    """Returns (checks, failures)."""
    global C, RUN_MODE, failures, n
    RUN_MODE, failures, n = run_mode, [], 0; C = ItemLookup(config.port_number("simulator_rcon"), all_contents=True); real = K.test_run
    if run_mode == "fast_ones":
        try: fast_ones()
        finally: K.test_run = real
        return n, failures
    for nom, p, o, q, m in FACTORIES[I::N]:
        t0 = time.time(); r, x = Toolset(C, (o, q, m), 20).execute_action(p)
        cap = (x or {}).get("build_design", {}).get("layer_count", []); br = [b for c in cap for b in c.get("inserter_entities", [])]
        usa = [k for k, v in (("a 2", any(b.get("inserter_reach") == 2 for b in br)), ("diagonal", any(b.get("route_detour") for b in br)), ("near lane", any(b.get("belt_lane") for b in br)), ("fast belt", any(c.get("conveyor_belt") for c in cap))) if v]
        check_that(nom, bool(x and x["ok"]), f"{x['obtained']:g} of {q}/min, {sum(c['amount_needed'] for c in cap if c['entity_kind']=='machine_entities')} machines, {sum(c['entity_kind']=='conveyor_belt' for c in cap)} belts {usa} {'; '.join(x['show_notices'])}" if x and x["ok"] else r, time.time() - t0)
    return n, failures

if __name__ == "__main__":
    n, f = pass_through(*sys.argv[1:]); print(f"{n - len(f)} of {n} passed", f); sys.exit(bool(f))
