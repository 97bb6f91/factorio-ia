"""Las acciones que puede hacer la IA: una sola lista para el prompt, para el esquema de respuesta y para el servidor MCP."""
T, NUM, INT = {"type": "string"}, {"type": "number"}, {"type": "integer", "minimum": 1}
L = {"type": "array", "items": T, "maxItems": 12}
PASO = {"type": "object", "properties": {"make": T, "machine": T, "count": {"type": "integer", "minimum": 1, "maximum": 48}, "inputs": L}, "required": ["make", "machine", "count", "inputs"], "additionalProperties": False}

# nombre: (campos, qué hace)
ACCIONES = {
 "status": ({}, "The whole base: research, labs, production, power, stock and your constructions."),
 "look": ({"x": NUM, "y": NUM}, "Terrain, ores, water, enemies and buildings around a point."),
 "search": ({"text": T}, "Finds the internal name of an item."),
 "requirements": ({"item": T, "per_min": NUM, "available": L}, "Full chain for an item at a rate: machine counts, inputs, missing technologies and how to split it into factories. \"available\": items you will bring from outside with connect. Needed before build."),
 "build": ({"steps": {"type": "array", "items": PASO, "minItems": 1, "maxItems": 20}}, "Designs a factory from the last requirements and tests it in a simulator. If the order has several factories, send one build for each; the last one joins them. The result is paid from the stock and placed on a free spot, without power or inputs until you connect them."),
 "connect": ({"item": T, "to": T}, "Lays the belt or pipe that brings an item to one of your factories, for example \"F1\", from another of your constructions that makes it or, if there is none, from a belt of the base. \"to\":\"labs\" sends a science pack made by your factory to the labs."),
 "power": ({"factory": T}, "Joins one of your constructions to the base electric network."),
 "mine": ({"item": T, "per_min": NUM}, "Places electric drills on the nearest free ore with a belt that carries it out. It then works like a factory: give it power, and connect its ore where you want."),
 "power_plant": ({"mw": NUM}, "Builds boilers and steam engines at the shore with their own water. They burn coal: connect coal to it or feed it by hand."),
 "labs": ({"count": INT}, "Adds more labs, so that research can use more packs per minute."),
 "gather": ({"item": T, "count": INT}, "Mines ore, stone or coal, or cuts wood, by hand. It takes game time."),
 "craft": ({"item": T, "count": INT}, "Makes items by hand from the stock, smelting plates too if there are stone furnaces and coal. It takes game time."),
 "feed": ({"item": T, "count": INT, "to": T}, "Puts items by hand into the labs (\"to\":\"labs\") or into the boilers or furnaces of one of your constructions (\"to\":\"F1\")."),
 "research": ({"names": L}, "Replaces the research queue."),
 "wait": ({"minutes": NUM}, "Lets the game run, 1 to 30 minutes, and returns the new status. Time only passes with wait and with hand work."),
 "dismantle": ({"factory": T}, "Removes one of your constructions with its belts and gives the materials back."),
 "note": ({"text": T}, "Writes down your goal and plan so that you remember them later."),
 "report_issue": ({"problem": T, "evidence": T}, "If the tools contradict each other or a result looks wrong. A suspicion is enough. Then go on playing in another way."),
 "answer": ({"text": T}, "Your report to the user, in Spanish: what you decided, what you did, what changed in the numbers and what you would do next. State only what the results show."),
}
def esquema(n):
    p = ACCIONES[n][0]; return {"type": "object", "properties": p, "required": list(p), "additionalProperties": False}
def _molde(n):
    e = esquema(n); return {**e, "properties": {"action": {"const": n}, **e["properties"]}, "required": ["action", *e["required"]]}
MOLDE = {"type": "json_schema", "json_schema": {"name": "action", "strict": True, "schema": {"anyOf": [_molde(n) for n in ACCIONES]}}}

def _ej(n):
    v = lambda t: "[...]" if t.get("type") == "array" else "N" if t.get("type") in ("number", "integer") else '"..."'
    return "{" + ", ".join([f'"action":"{n}"'] + [f'"{k}":{v(t)}' for k, t in ACCIONES[n][0].items()]) + "}"

REGLAS = """A program chooses paths, inserters, belts and positions; you decide what and why. Do not trust your memory for recipes or numbers: the tools read the running game. Everything you place is real and is paid from the stock; nothing runs on free supplies, so a new factory does nothing until it has power and every input connected. After acting, wait and check in the status that it works before you say so. If something fails, change the approach instead of repeating it. Do not leave useless constructions: connect them or dismantle them."""
BUS = """Strategy, a main bus: keep a surplus of raw materials so that every new factory only takes one line from it.
- Plan backwards: from the final product to what it needs, then to what that needs, down to the ore. The first requirements shows the whole chain.
- Before building, compare made and used of each basic material of the chain in the status (plates, steel, gears, circuits, stone, coal). It is a surplus if more is made than used, or if its machines are stopped with output full: do not build more of that.
- If one would run short, make it first and larger than needed today: a mine, a factory of plates from its ore, power. One factory can feed many: connect it to the first, then to the next ones, and each gets its own line.
- Then put those materials in "available", so that the new factory is small and is sure to be fed.
Examples: logistic science with plates, gears and circuits on the bus: build only inserter + transport-belt + the pack. Military science with plates, steel, coal and stone-brick on the bus: build only magazines + grenade + wall + the pack. Chemical science: first a surplus of plates, steel, plastic and circuits, and only then the engines, the advanced circuits and the pack."""
OBJETIVO = "You are the second player in the user's Factorio world (a safe copy). Look at the state, decide by yourself what moves the base forward most, and do it."
SISTEMA = OBJETIVO + " Think briefly and in English. Every reply is exactly one JSON action; its result is the next message:\n" + "\n".join(f"{_ej(n)} {d}" for n, (_, d) in ACCIONES.items()) + '\nEach step of build is {"make":"item","machine":"machine","count":N,"inputs":["item"]}.\n' + REGLAS + "\n" + BUS + "\n" + "If a result looks wrong, say it in one sentence of your thinking and go on: suspicions are saved for the developer by themselves." + " You have a limited number of turns."
