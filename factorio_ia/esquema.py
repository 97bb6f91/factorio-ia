"""Le explica al modelo lo que ha construido: quién alimenta a quién (calculado por casillas) y un plano pequeño."""
from .sandbox import compilar, MAQUINAS

def esquema(diseno):
    ents = compilar(diseno); en, base = {}, {}
    for e in ents:
        w = MAQUINAS.get(e["name"], 1)
        if e["id"] == "energia": continue
        for a in range(w):
            for b in range(w): en[(int(e["x"] - w / 2 + a), int(e["y"] - w / 2 + b))] = e
    grupos, sale, entra = {}, set(), set()
    capa = lambda e: e["id"].split(".")[0]
    def nombre(e):
        c = diseno["capas"][int(capa(e)[4:]) - 1]
        if c["tipo"] == "cinta":
            return f"{capa(e)}[belt{' OUTPUT' if c.get('salida') else ''}]"
        return f"{capa(e)}[{c['cantidad']}x {c.get('receta') or c['maquina']}]"
    for e in ents:
        if e["kind" if "kind" in e else "id"] != "inserter": continue
        x, y, k = int(e["x"] - .5), int(e["y"] - .5), 2 if "long" in e["name"] else 1
        s = -1 if e["dir"] == 0 else 1                       # lado del que coge
        de, a = en.get((x, y + s * k)), en.get((x, y - s * k))
        if de and de["kind"] == "machine": sale.add(capa(de))
        if a and a.get("kind") == "machine": entra.add(capa(a))
        carril = ""
        if a and a.get("kind") == "belt": carril = " (south lane)" if s == -1 else " (north lane)"
        t = f"{nombre(de) if de else 'NOTHING'} -> {nombre(a) if a else 'NOTHING'}{carril} via {e['name']}"
        grupos[t] = grupos.get(t, 0) + 1
    l = ["Connections:"] + [f"- {t} x{n}" for t, n in grupos.items()]
    for i, c in enumerate(diseno["capas"], 1):
        if c["tipo"] == "maquinas":
            if f"capa{i}" not in entra: l.append(f"! capa{i}: nothing feeds these machines")
            if f"capa{i}" not in sale: l.append(f"! capa{i}: nothing takes their product out")
    xs, ys = [p[0] for p in en], [p[1] for p in en]
    def car(p):
        e = en.get(p)
        if not e: return "."
        if e.get("kind") == "belt": return ">"
        if e.get("kind") == "inserter": return "v" if e["dir"] == 0 else "^"
        return "=" if "pipe" in e["name"] else "+" if "pole" in e["name"] else capa(e)[4:][-1]
    l += ["Map (digit=machine layer, >=belt, v/^=inserter moves south/north, +=pole):"]
    l += ["".join(car((x, y)) for x in range(min(xs), max(xs) + 1)) for y in range(min(ys), max(ys) + 1)]
    return "\n".join(l).replace("capa", "layer")

if __name__ == "__main__":
    i = lambda l, s, t="inserter": {"lado": l, "sentido": s, "tipo": t}
    A = "assembling-machine-1"
    # El diseño de circuitos que Cascade-3 repitió dos veces y que nunca habría funcionado.
    d = {"capas": [{"tipo": "cinta", "carril_norte": "iron-plate", "carril_sur": "copper-plate"},
        {"tipo": "maquinas", "maquina": A, "receta": "copper-cable", "cantidad": 2, "insertadores": [i("norte", "entra")]},
        {"tipo": "maquinas", "maquina": A, "receta": "electronic-circuit", "cantidad": 1, "insertadores": [i("norte", "entra"), i("sur", "entra")]},
        {"tipo": "cinta", "salida": True}]}
    print(esquema(d))
