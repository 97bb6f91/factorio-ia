"""Las acciones que puede hacer la IA: una sola lista para el prompt, para el esquema de respuesta y para el servidor MCP."""
T, NUM, INT = {"type": "string"}, {"type": "number"}, {"type": "integer", "minimum": 1}
L = {"type": "array", "items": T, "maxItems": 12}
PASO = {"type": "object", "properties": {"make": T, "machine": T, "count": {"type": "integer", "minimum": 1, "maximum": 48}, "inputs": L}, "required": ["make", "machine", "count", "inputs"], "additionalProperties": False}

# nombre: (campos, qué hace)
ACCIONES = {
 "status": ({}, "The whole base: research, labs, production, power, stock and your constructions."),
 "look": ({"x": NUM, "y": NUM}, "Terrain, ores, water, enemies and buildings around a point."),
 "search": ({"text": T}, "Finds the internal name of an item."),
 "inspect": ({"item": T}, "Everything about an item, fluid or machine, also of mods: recipes, what uses it, size in tiles, energy, modules, where its fluids go in and out, and if build can place it. With one of your constructions (\"item\":\"F1\") it gives its whole status."),
 "blueprints": ({}, "Lists the blueprints that the player has left for you, with what each one makes and takes. It is the way to use machines of mods that build cannot place."),
 "place_blueprint": ({"name": T, "near": T}, "Places one of those blueprints on a free spot of the base (\"near\":\"base\") or as close as it fits to one of your constructions (\"near\":\"F1\"), whole and paid from the stock. It then works like a factory of yours: give it power and connect what it takes."),
 "requirements": ({"item": T, "per_min": NUM, "available": L}, "Full chain for an item at a rate: machine counts, inputs, missing technologies and how to split it into factories. \"available\": items you will bring from outside with connect. Needed before build."),
 "build": ({"steps": {"type": "array", "items": PASO, "minItems": 1, "maxItems": 20}}, "Designs a factory from the last requirements and tests it in a simulator. If the order has several factories, send one build for each; the last one joins them. The result is paid from the stock and placed on a free spot, without power or inputs until you connect them."),
 "connect": ({"item": T, "to": T}, "Lays the belt or pipe that brings an item to one of your factories, for example \"F1\", from another of your constructions that makes it or, if there is none, from a belt of the base. \"to\":\"labs\" sends a science pack made by your factory to the labs; send it again to reach labs that still lack it. \"to\":\"stock\" puts an inserter and a chest at the end of a free output belt that makes it, so it fills stock instead of stopping when the short belt is full. If an input is connected but gets too little, build another factory of that item and connect it to the same place: it joins the line."),
 "power": ({"factory": T}, "Joins one of your constructions to the base electric network."),
 "mine": ({"item": T, "per_min": NUM}, "Places electric drills on the nearest free dry ore (not fluids like crude-oil or fluid-mined ores) with a belt that carries it out. It then works like a factory: give it power, and connect its ore where you want."),
 "train": ({"from": T, "near": T}, "Builds a train line for something far away (more than 150 tiles). It loads the free output of one of your mines or factories (\"from\":\"F5\"), or of two that make the same item and are near each other, a wagon for each (\"from\":\"F5,F7\"), and unloads next to another of your constructions (\"near\":\"F1\") or in the middle of the base (\"near\":\"base\"). The program lays the tracks, both stations, the signals and the trains, and joins the line to your railway network when it can: lines share double tracks, junctions and level crossings, and signals keep the trains apart. Then use power on it, connect the item where you want, and feed it coal when the status says its fuel chests are low."),
 "power_plant": ({"mw": NUM}, "Builds boilers and steam engines at the shore with their own water, in units of 1.8 MW (1 boiler, 2 steam engines). They burn coal: connect coal to it or feed it by hand."),
 "labs": ({"count": INT}, "Adds more labs, so that research can use more packs per minute. The program gives them power and every science that the other labs have; the first labs of a base get neither: use power on them and connect or feed the science."),
 "gather": ({"item": T, "count": INT}, "Mines ore, stone or coal, or cuts wood, by hand. It takes game time."),
 "craft": ({"item": T, "count": INT}, "Makes items by hand from the stock, smelting plates too if there are stone furnaces and coal. It takes game time."),
 "feed": ({"item": T, "count": INT, "to": T}, "Puts items by hand into the labs (\"to\":\"labs\", or \"F2\" for one block of them) into the boilers or furnaces of one of your constructions (\"to\":\"F1\"), or magazines into the turrets of a defence: those are made by hand if there are not enough in stock."),
 "research": ({"names": L}, "Replaces the research queue. It holds 7 technologies at most."),
 "wait": ({"minutes": NUM}, "Lets the game run, 1 to 30 minutes, and returns the new status. It stops early if enemies start to destroy one of your constructions. Time only passes with wait and with hand work."),
 "repair": ({}, "Puts back everything of yours that enemies have destroyed (the status says what is missing, and a ghost keeps the place of each piece), except drills with no ore left under them, paying its materials from the stock."),
 "defend": ({"factory": T, "turrets": INT}, "Places gun turrets with 10 magazines each to protect one of your constructions: where it was attacked in the last 20 minutes, or else next to it on the side of the nearest known enemy nest. When they run low, feed them firearm-magazine."),
 "radar": ({"toward": {"type": "string", "enum": ["north", "south", "east", "west", "base"]}}, "Places a radar at the edge of the base on that side (or in its middle, with \"base\") and gives it power. It uncovers the land around it little by little, up to 450 tiles away, and the status says which free ore patches are known. Several radars share the work and go faster. Each uses 0.3 MW all the time."),
 "dismantle": ({"factory": T}, "Removes one of your constructions with its belts and gives the materials back. With \"factory\":\"plan\" it drops a plan of several factories that is still being designed."),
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
BUS = """Strategy, a giant main bus. A factory is like a food chain, and each level has its own size:
- The bottom, always in excess: mine as much ore as you can, smelt it, and keep far more iron plates and copper plates than anybody uses today, then steel, stone, coal and plastic. Green and red circuits too, because almost everything takes them. Oversizing these is always good: nothing is lost, machines pause when their belt is full.
- The middle, just what the goal needs: gears, pipes, cable, engines, magazines and so on. If a factory of engines needs one machine of gears, a second one is useless. Make them inside the factory that uses them, from the plates of the bus, with the machine counts that requirements gives.
- The top, the final products: enough for who uses them.
What to carry on a belt: compare how many come out with how many go in. If one material gives more pieces than it takes (copper cable, iron sticks), it fills belts: make it right where it is used and carry the plates instead. If many materials become one piece (engines, advanced circuits, science packs), it is compressed: it is fine to make it somewhere else and carry it.
How to do it: plan backwards, from the final product down to the ore; the first requirements shows the whole chain. Look in the status at the spare capacity of the bottom level: made against used, and machines idle with enough made, which are ready to give more. The material with the least to spare is the next one to enlarge: a mine, a factory from its ore, power. One factory can feed many: connect it to the first, then to the next ones, and each gets its own line. Put what the bus has in "available", so that the new factory only takes a line of plates and is sure to be fed.
Examples: logistic science from plates and green circuits: gears, inserters and belts are made inside, only as many as the packs need. Military science from plates, steel, coal and stone. Chemical science from plates, steel, plastic and circuits: gears, pipes and engines inside."""
HABITOS = """Habits of the players that get far:
- Have one long goal and find what limits it now. Work on that limit first; when nothing is urgent, enlarge the ore and plates of the bus. More of a final product than what is used changes nothing.
- When something does not work, find the cause in this order: power, then each input, then the output. Fix the first one that fails. Never apply the same fix twice.
- After each change compare the numbers with the ones before it. If the number you wanted did not move, the limit was another one.
- Check that a part works before you build the next one on top of it, and then make it bigger.
- Work by hand only to start or to get out of a jam, everything in few big actions; what is needed all the time must be made by a factory."""
OBJETIVO = "You are the second player in the user's Factorio world (a safe copy). Look at the state, decide by yourself what moves the base forward most, and do it."
SISTEMA = OBJETIVO + " Think briefly and in English. Every reply is exactly one JSON action; its result is the next message:\n" + "\n".join(f"{_ej(n)} {d}" for n, (_, d) in ACCIONES.items()) + '\nEach step of build is {"make":"item","machine":"machine","count":N,"inputs":["item"]}.\n' + REGLAS + "\n" + BUS + "\n" + HABITOS + "\n" + "The recipes of this game may differ from what you remember: never recall one, requirements gives the real one. Production is the average of the last 10 minutes and the machine counts are of this very moment, so they need not match. The status has already done the sums: What limits research now is the conclusion, act on it. A lab works when it holds one pack of each science that the current technology uses. Think only until you know the next action.\n" + "If a result looks wrong, say it in one sentence of your thinking and go on: suspicions are saved for the developer by themselves." + " You have a limited number of turns."
