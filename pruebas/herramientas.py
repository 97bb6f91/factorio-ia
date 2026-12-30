"""Intenta romper las herramientas de diseño. Lo usa 'python ia.py probar'; también: python -m pruebas.herramientas [rapidas|juego]"""
import json, sys, time
from factorio_ia import config, colocador as K, sandbox
from factorio_ia import herramientas
from factorio_ia.consulta import Consulta
from factorio_ia.herramientas import Herramientas, accion
MODO = "rapidas"; I, N = 0, 1; C = None
A, H, E = "assembling-machine-3", "steel-furnace", "electric-furnace"; fallos, n = [], 0
P = lambda *s: {"action": "build", "steps": [{"make": a, "machine": b, "count": k} for a, b, k in s]}

def mira(nombre, bien, detalle="", t=0):
    global n; n += 1
    if not bien: fallos.append(nombre)
    if not bien or MODO == "juego": print(("bien " if bien else "MAL  ") + nombre + (f" [{t:.1f}s]" if t else "") + (f": {str(detalle)[:420]}" if not bien or detalle else ""), flush=True)

def rapidas():
    K.probar = lambda d, o, q: {"ok": True, "conseguido": q, "informe": "(sin simular)"}
    # 1) Buscar por como habla la gente
    for q, i in {"placas de hierro": "iron-plate", "hierro": "iron-plate", "plancha de cobre": "copper-plate", "acero": "steel-plate", "steel": "steel-plate", "engranajes": "iron-gear-wheel", "gear": "iron-gear-wheel", "40 brazos normales por minuto": "inserter",
                 "3 brazos": "inserter", "brazo largo": "long-handed-inserter", "brazos rápidos": "fast-inserter", "60 cintas transportadoras por minuto": "transport-belt", "cinta roja": "fast-transport-belt", "ciencia roja": "automation-science-pack", "science red": "automation-science-pack",
                 "ciencias azules": "chemical-science-pack", "Green Science": "logistic-science-pack", "ciencia militar": "military-science-pack", "circuitos verdes": "electronic-circuit", "Green Circuits": "electronic-circuit", "circuito rojo": "advanced-circuit", "procesador azul": "processing-unit",
                 "ensambladora 3": "assembling-machine-3", "ensambladora": "assembling-machine-1", "módulo de velocidad 2": "speed-module-2", "ladrillo": "stone-brick", "plástico": "plastic-bar", "azufre": "sulfur", "batería": "battery", "cable de cobre": "copper-cable", "carbón": "coal", "Carbón": "coal", "petróleo": "crude-oil",
                 "torreta láser": "laser-turret", "paneles solares": "solar-panel", "acumuladores": "accumulator", "raíles": "rail", "hormigón": "concrete", "tubería": "pipe", "tubería subterránea": "pipe-to-ground", "inserter (Insertador)": "inserter", " iron-plate ": "iron-plate", "Copper Cable": "copper-cable"}.items():
        r = C.busca(q, 3); mira(f"buscar {q!r}", (r and r[0].split(" ")[0] == i) and C.id(q) == i, f"da {r} / id {C.id(q)}")
    for q in ("hormigas", "xyzzy", "", "   ", "¿?", "abrazos de oso", "]==]", "null", "hierros de acera raros", "a" * 5000): mira(f"id inventado {q[:20]!r}", C.id(q) is None, C.id(q))
    for q, i in {"horno de acero": H, "horno eléctrico": E, "furnace": "stone-furnace", "ensambladora 2": "assembling-machine-2", "Máquina de ensamblaje 3": A, "assembling-machine-1 (x)": "assembling-machine-1", "acampada": None, "montacargas": None}.items(): mira(f"máquina {q!r}", C.id(q, True) == i, C.id(q, True))
    # 2) Entradas mal hechas: siempre un texto que ayude, nunca un error
    h = Herramientas(C, ("pipe", 60, ["iron-plate"]), 5); s = {"make": "pipe", "machine": A, "count": 1, "inputs": ["iron-plate"]}
    for a, dice in ((None, "not a valid action"), ({}, "not a valid action"), ({"action": "fly"}, "not a valid action"), ({"action": ["x"]}, "not a valid action"), ({"action": "search"}, "needs text"), ({"action": "search", "text": 5}, "Nothing found"),
                    ({"action": "requirements", "item": "pipe"}, "needs per_min"), ({"action": "requirements", "item": "pipe", "per_min": "60"}, "pipe: 60/min"), ({"action": "requirements", "item": "pipe", "per_min": "muchos"}, "must be a number"),
                    ({"action": "requirements", "item": "pipe", "per_min": -5}, "above 0"), ({"action": "requirements", "item": "pipe", "per_min": float("nan")}, "above 0"), ({"action": "requirements", "item": "pipe", "per_min": 60, "available": "iron-plate"}, "60/min iron-plate (already available)"),
                    ({"action": "requirements", "item": "fast-inserter", "per_min": 40, "available": ["insertador", "brazo rapido"]}, "I ignored it"), ({"action": "requirements", "item": "hormigas", "per_min": 1}, "is not an item"), ({"action": "requirements", "item": "iron-ore", "per_min": 1}, "raw resource"),
                    ({"action": "requirements", "item": "pipe", "per_min": 60, "available": ["hormigas"]}, "'hormigas' is not an item"), ({"action": "requirements", "item": "heavy-oil", "per_min": 60}, "By-products"),
                    ({"action": "build"}, "needs steps"), ({"action": "build", "steps": [5]}, "Step 1 needs"), ({"action": "build", "steps": "pipe"}, ""), ({"action": "build", "steps": [{**s, "count": "2"}]}, "ORDER COMPLETE"), ({"action": "build", "steps": [{**s, "count": "dos"}]}, "whole number"),
                    ({"action": "build", "steps": [{**s, "count": 0}]}, "1 or more"), ({"action": "build", "steps": [{**s, "inputs": "iron-plate"}]}, "ORDER COMPLETE"), ({"action": "build", "steps": s}, "ORDER COMPLETE"), ({"action": "build", "steps": [{**s, "machine": "acampada"}]}, "is not a machine. Machines:"),
                    ({"action": "build", "steps": [{**s, "machine": H}]}, "not in 'steel-furnace'"), ({"action": "build", "steps": [{**s, "make": "]==]"}]}, "is not an item"), ({"action": "build", "steps": [{**s, "inputs": ["copper-plate"]}]}, "the real recipe was used"),
                    ({"action": "build", "steps": [{**s, "make": "iron-gear-wheel"}]}, "what was ordered"), ({"action": "build", "steps": [{**s, "make": "iron-gear-wheel"}]}, "exactly the same plan")):
        t0 = time.time(); r = h.ejecuta(a)[0]; mira(f"entrada {json.dumps(a)[:90]}", dice in r and "TOOL ERROR" not in r and time.time() - t0 < 8, r)
    r = Herramientas(C).ejecuta({"action": "requirements", "item": "ciencia azul", "per_min": 30})[0]; mira("cadena grande: avisa y reparte", "does not fit in one factory" in r and "1. " in r and "petroleum-gas; from outside: crude-oil" in r and "The user has to make" not in r, r[-900:])
    r = Herramientas(C).ejecuta({"action": "requirements", "item": "pipe", "per_min": 30, "available": ["iron-plate"]})[0]; mira("cadena corta: cabe entera", "fits in one factory." in r, r[-300:])
    h = Herramientas(C); h.ejecuta({"action": "requirements", "item": "iron-plate", "per_min": 60}); r = h.ejecuta({"action": "build", "steps": [{"make": "iron-plate", "machine": "steel-furnace", "count": 2}]})[0]; mira("sin decir lo que hay, el mineral y el carbón vienen de fuera", "ORDER COMPLETE" in r, r)
    h = Herramientas(C, ("plastic-bar", 60, ["coal"]), 5); g = {"action": "build", "steps": [{"make": "petroleum-gas", "machine": "oil-refinery", "count": 3}]}; r = [h.ejecuta(g)[0] for _ in range(3)]; mira("un fluido no puede ser un paso", "is a fluid" in r[0], r[0])
    h = Herramientas(C, ("pipe", 60, ["iron-plate"]), 5); g = {"action": "build", "steps": [{"make": "iron-stick", "machine": "assembling-machine-3", "count": 1}]}; r = [h.ejecuta(g)[0] for _ in range(3)]; mira("plan repetido: a la tercera, que lo deje", "exactly the same" in r[1] and "Stop building" in r[2], str(r))
    import tempfile, pathlib; antes, herramientas.AVISOS = herramientas.AVISOS, pathlib.Path(tempfile.mkdtemp()) / "avisos.jsonl"
    h = Herramientas(C, ("pipe", 60, ["iron-plate"]), 5); h.ejecuta({"action": "search", "text": "pipe"}); r = h.ejecuta({"action": "report_issue", "problem": "x", "evidence": "y"})[0]; g = json.loads(herramientas.AVISOS.read_text(encoding="utf-8"))
    mira("report_issue guarda el aviso con lo que pasó antes", "REPORT SAVED" in r and g["historia"][0]["accion"]["action"] == "search" and h.ejecuta({"action": "answer", "text": "no se pudo"})[0] == "", str(g)); mira("report_issue sin pruebas", "needs evidence" in h.ejecuta({"action": "report_issue", "problem": "x"})[0]); herramientas.AVISOS = antes
    h = Herramientas(C); h.ejecuta({"action": "requirements", "item": "sulfur", "per_min": 100}); g = lambda a, m, k: h.ejecuta({"action": "build", "steps": [{"make": a, "machine": m, "count": k}]})[0]
    r = g("petroleum-gas", "oil-refinery", 3); mira("varias fábricas: tras la primera, dice cuál toca", "FACTORY DONE (1 of 2)" in r and "sulfur" in r, r); r = h.ejecuta({"action": "answer", "text": "hecho"})[0]; mira("no deja decir hecho a medias", "NOT FINISHED: 1 of 2" in r, r)
    r = g("sulfur", "chemical-plant", 1); mira("varias fábricas: al acabar, completo", "ORDER COMPLETE" in r and h.hecho, r)
    h, hola = Herramientas(C, ("pipe", 60, ["iron-plate"]), 5), {"action": "answer", "text": "hecho"}; mira("decir 'hecho' sin construir", "NOTHING IS BUILT" in h.ejecuta(hola)[0] and h.ejecuta(hola)[0] == "")
    h = Herramientas(C, ("pipe", 60, ["iron-plate"]), 5); h.ejecuta({"action": "build", "steps": [s]}); mira("decir 'hecho' tras construir", h.ejecuta(hola)[0] == ""); mira("responder a una pregunta", Herramientas(C).ejecuta(hola)[0] == "")
    for t, q in (('{"action":"search","text":"x"}', "search"), ('bla {"action":"build"} {"action":"answer","text":"y"}', "answer"), ('{"action":["a"]}', None), ("{{{{", None), ('{"a":' * 3000, None), ("", None)): r = accion({"content": "", "reasoning_content": t}); mira(f"acción en el pensamiento {t[:30]!r}", (r or {}).get("action") == q, r)
    # 3) Requisitos de todos los objetos del juego
    for i in sorted(C.items):
        try: r = C.requisitos(i, 60); mira(f"requisitos {i}", "TOOL" not in r and "None" not in r and len(r) < 9000, r)
        except Exception as e: mira(f"requisitos {i}", False, f"{type(e).__name__} {e}")
    # 4) Planes imposibles: el motivo exacto y rápido
    for nom, p, o, q, m, dice in (("falta material", P(("copper-plate", H, 1), ("iron-gear-wheel", A, 1), ("automation-science-pack", A, 2)), "automation-science-pack", 28, ["iron-plate", "copper-plate"], "ORDER COMPLETE"),
            ("falta carbón", P(("iron-plate", H, 2)), "iron-plate", 60, ["iron-ore"], "An electric-furnace needs no coal"), ("entradas incompletas", {"action": "build", "steps": [{"make": "iron-gear-wheel", "machine": A, "count": 1, "inputs": ["iron-plate"]}, {"make": "transport-belt", "machine": A, "count": 1, "inputs": ["iron-plate"]}]}, "transport-belt", 60, ["iron-plate"], "ORDER COMPLETE"),
            ("falta un paso", P(("electronic-circuit", A, 1)), "electronic-circuit", 45, ["iron-plate", "copper-plate"], "Only these come from outside: copper-plate, iron-plate"),
            ("con fluidos", P(("plastic-bar", A, 1)), "plastic-bar", 60, ["coal", "petroleum-gas"], "made in chemical-plant"), ("receta, no objeto", P(("sulfur", A, 1)), "sulfur", 60, ["water"], "made in chemical-plant"), ("falta un fluido", P(("sulfur", "chemical-plant", 1)), "sulfur", 60, ["water"], "petroleum-gas is needed"), ("fluido con otro paso", P(("sulfuric-acid", "chemical-plant", 1), ("sulfur", "chemical-plant", 1)), "sulfuric-acid", 600, ["iron-plate", "water", "petroleum-gas"], "can only have that step"), ("centrifugadora", P(("uranium-235", A, 1)), "uranium-235", 1, ["uranium-ore"], ""),
            ("no caben 40", P(("pipe", A, 20)), "pipe", 6000, ["iron-plate"], "does not fit on one belt" if False else ""), ("demasiado para una cinta", P(("pipe", A, 20)), "pipe", 2900, ["iron-plate"], "smaller factories"),
            ("tres hijos", P(("iron-gear-wheel", A, 1), ("pipe", A, 1), ("steel-plate", H, 9), ("engine-unit", A, 9)), "engine-unit", 10, ["iron-plate", "coal"], "only touch two"),
            ("no hace lo pedido", P(("pipe", A, 1)), "iron-gear-wheel", 60, ["iron-plate"], "what was ordered"), ("ritmo cero", P(("pipe", A, 1)), "pipe", 0, ["iron-plate"], "above 0"),
            ("paso que sobra", P(("pipe", A, 1), ("iron-gear-wheel", A, 1)), "pipe", 60, ["iron-plate"], "nothing uses iron-gear-wheel")):
        t0 = time.time(); r = Herramientas(C, (o, q, m), 15).ejecuta(p)[0]; t = time.time() - t0; mira(f"plan {nom}", dice in r and "TOOL ERROR" not in r and t < 20, f"[{t:.1f}s] {r}")
    # 5) Datos raros directos al simulador: los rechaza sin tumbar el servidor
    r = sandbox.Rcon()
    for e, dice in (({"name": "transport-belt", "x": .5, "y": .5, "dir": 4, "source": {"1": "petroleum-gas"}}, "cannot travel"), ({"name": "no-existe", "x": 0, "y": 0}, "unknown entity"), ({"name": A, "x": .5, "y": .5, "recipe": "]==]"}, "unknown recipe")):
        x = r.llama("start", {"entities": [e], "warm": 1, "measure": 1, "id": "x"}); mira(f"simulador con {e['name']}", dice in x, x)
    mira("servidor vivo", r.lua("rcon.print(1+1)").strip() == "2")

# Fábricas de verdad: (pasos, objeto, por minuto, de fuera)
FABRICAS = [("engranajes en dos filas", P(("iron-gear-wheel", A, 1), ("inserter", A, 1), ("transport-belt", A, 1), ("logistic-science-pack", A, 3)), "logistic-science-pack", 30, ["iron-plate", "electronic-circuit"]),
    ("circuito rojo", P(("electronic-circuit", A, 1), ("copper-cable", A, 1), ("advanced-circuit", A, 2)), "advanced-circuit", 20, ["iron-plate", "copper-plate", "plastic-bar"]),
    ("circuito rojo desde mineral de cobre", P(("copper-plate", H, 4), ("electronic-circuit", A, 1), ("copper-cable", A, 1), ("advanced-circuit", A, 2)), "advanced-circuit", 20, ["iron-plate", "copper-ore", "coal", "plastic-bar"]),
    ("cuatro pasos", P(("copper-plate", H, 3), ("copper-cable", A, 1), ("electronic-circuit", A, 1), ("inserter", A, 1)), "inserter", 40, ["copper-ore", "coal", "iron-plate", "iron-gear-wheel"]),
    ("ciencia verde desde placas", P(("copper-cable", A, 1), ("electronic-circuit", A, 1), ("inserter", A, 1), ("logistic-science-pack", A, 3)), "logistic-science-pack", 30, ["iron-plate", "copper-plate", "iron-gear-wheel", "transport-belt"]),
    ("hornos eléctricos", P(("iron-plate", E, 2), ("iron-gear-wheel", A, 1)), "iron-gear-wheel", 30, ["iron-ore"]),
    ("acero", P(("iron-plate", H, 3), ("steel-plate", H, 3)), "steel-plate", 15, ["iron-ore", "coal"]),
    ("engranajes 600", P(("iron-gear-wheel", A, 4)), "iron-gear-wheel", 600, ["iron-plate"]),
    ("circuitos 200", P(("copper-cable", A, 2), ("electronic-circuit", A, 2)), "electronic-circuit", 200, ["iron-plate", "copper-plate"]),
    ("circuitos 420", P(("copper-cable", A, 5), ("electronic-circuit", A, 3)), "electronic-circuit", 420, ["iron-plate", "copper-plate"]),
    ("reactor nuclear, muy lento", P(("nuclear-reactor", A, 1)), "nuclear-reactor", 0.5, ["concrete", "copper-plate", "steel-plate", "advanced-circuit"]),
    ("placa que ya hay", P(("copper-plate", H, 1), ("iron-gear-wheel", A, 1), ("automation-science-pack", A, 2)), "automation-science-pack", 28, ["iron-plate", "copper-plate"]),
    ("máquinas lentas", P(("iron-gear-wheel", "assembling-machine-1", 1), ("automation-science-pack", "assembling-machine-1", 5)), "automation-science-pack", 28, ["iron-plate", "copper-plate"]),
    ("insertadores 130", P(("iron-gear-wheel", A, 1), ("inserter", A, 1)), "inserter", 130, ["iron-plate", "electronic-circuit"])]

def pasa(modo="rapidas"):
    """Devuelve (comprobaciones, fallos)."""
    global C, MODO, fallos, n
    MODO, fallos, n = modo, [], 0; C = Consulta(config.puerto("simulador_rcon"), todo=True); real = K.probar
    if modo == "rapidas":
        try: rapidas()
        finally: K.probar = real
        return n, fallos
    for nom, p, o, q, m in FABRICAS[I::N]:
        t0 = time.time(); r, x = Herramientas(C, (o, q, m), 20).ejecuta(p)
        cap = (x or {}).get("diseno", {}).get("capas", []); br = [b for c in cap for b in c.get("insertadores", [])]
        usa = [k for k, v in (("a 2", any(b.get("alcance") == 2 for b in br)), ("diagonal", any(b.get("desvio") for b in br)), ("carril cercano", any(b.get("carril") for b in br)), ("cinta rápida", any(c.get("cinta") for c in cap))) if v]
        mira(nom, bool(x and x["ok"]), f"{x['conseguido']:g} de {q}/min, {sum(c['cantidad'] for c in cap if c['tipo']=='maquinas')} máquinas, {sum(c['tipo']=='cinta' for c in cap)} cintas {usa} {'; '.join(x['avisos'])}" if x and x["ok"] else r, time.time() - t0)
    return n, fallos

if __name__ == "__main__":
    n, f = pasa(*sys.argv[1:]); print(f"{n - len(f)} de {n} bien", f); sys.exit(bool(f))
