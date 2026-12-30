"""Cosas de mods: la ficha de cualquier objeto o máquina, y los planos del jugador para colocarlas. La IA no inventa cómo se monta algo que no conoce: lo consulta y reutiliza un plano que ya funciona."""
import difflib
from collections import Counter
from . import config
from .sandbox import MAQUINAS
from .unir import PASO, SALTO, E

LADO = {0: "north", 4: "east", 8: "south", 12: "west"}

class Planoteca:
    # --- ficha
    def ficha(self, texto):
        C = self.C; i, aviso = C.lee(texto)
        if i not in C.items and i not in C.d["maquinas"]: i2, _ = C.lee(texto, True); i = i2 if i2 in C.d["maquinas"] else i
        d = self.mod("ficha", n=i); e, o = d.get("e"), d.get("objeto"); R = C.d["recetas"]
        if not e and not o and i not in C.d["fluidos"]: return aviso or f"'{texto}' is not an item, a fluid or a machine of this game."
        l = [(aviso + " " if aviso else "") + f"{i} ({C.nom.get(i, i)})" + (f", from the mod {e['mod']}" if e and e.get("mod") not in (None, "base") else "") + "."]
        cuanto = lambda x: ", ".join(f"{n:g} {k}" for k, n in x.items()) or "nothing"
        H = C.recetas(i)
        for r in H[:4]:
            q = R[r]; M = sorted((n for n, m in C.d["maquinas"].items() if set(m["cat"]) & set(q["cat"])), key=lambda n: (not C.d["maquinas"][n]["ok"], n))
            l.append(f"Made {'by hand or ' if 'crafting' in q['cat'] else ''}with recipe {r}: {cuanto(q['e'])} -> {cuanto(q['p'])}, {q['s']:g} s at speed 1. Machines: {', '.join(n + ('' if C.d['maquinas'][n]['ok'] else ' (locked)') for n in M[:6]) or 'none'}." + ("" if q["ok"] else f" LOCKED: research {C.tec.get(r, 'something')} first."))
        if len(H) > 4: l.append(f"{len(H) - 4} more recipes make it: {', '.join(H[4:12])}.")
        if not H:
            req = (C.d.get("con_fluido") or {}).get(i)
            l.append("It is pumped from water shores: connect brings water automatically with an offshore pump when a factory needs it, and power_plant builds its own." if i == "water" else "It is pumped from wells with pumpjacks: mine places pumpjacks on free wells joined by pipes, then give them power and connect can bring it to a factory." if i in C.d["crudos"] and i in C.d["fluidos"] else f"It is mined with electric drills fed with {req}. No tool sets up fluid mining: the player has to set it up, and then connect can bring it from a belt." if req else "It is a raw ore: mine places electric drills on it, or gather mines it by hand." if i in C.d["crudos"] else "No recipe makes it.")
        U = [r for r, q in R.items() if i in q["e"] and not any(z in r for z in ("recycling", "barrel", "parameter-"))]
        if U: l.append(f"Used in {len(U)} recipes: {', '.join(U[:12])}{'...' if len(U) > 12 else ''}.")
        if o: l.append(f"As an item: {o['pila']} per stack" + (f"; it burns: {o['energia'] / 1e6:g} MJ" if o.get("energia") else "") + (f"; module effects: {', '.join(f'{k} {v:+.0%}' for k, v in d['modulo'].items() if isinstance(v, (int, float)))}" if d.get("modulo") else "") + ".")
        if e:
            t = [f"Placed, it is a {e['tipo']} of {e['w']}x{e['h']} tiles"]
            if e.get("electrica"): t.append("runs on electricity" + (f", up to {e['gasto'] / 1000:g} kW" if e.get("gasto") else ""))
            if e.get("quema"): t.append(f"burns {' or '.join(e['quema'])} fuel" + (f", up to {e['gasto'] / 1000:g} kW" if e.get("gasto") else ""))
            for k, f in (("da", lambda v: f"gives up to {v / 1000:g} kW"), ("vel", lambda v: f"crafting speed {v:g}"), ("modulos", lambda v: f"{v} module slots"), ("cofre", lambda v: f"{v} storage slots"), ("cinta", lambda v: f"carries {v:.0f} items/min"), ("salto", lambda v: f"goes underground up to {v:g} tiles"), ("mina", lambda v: f"mining speed {v:g}"), ("radio", lambda v: f"mines {2 * v:g}x{2 * v:g} tiles"), ("alcance", lambda v: f"range {v:g}")):
                if e.get(k): t.append(f(e[k]))
            l.append("; ".join(t) + ".")
            for q in e.get("fluidos") or []:
                if q["c"]: l.append(f"Fluid {q['tipo'] if q['tipo'] != 'none' else 'connection'}" + (f" for {q['filtro']}" if q.get("filtro") else "") + (f", holds {q['vol']:g}" if q.get("vol") else "") + ": " + ", ".join(f"at ({x:g},{y:g}) from its centre, facing {LADO.get(s, s)}" for x, y, s, _ in q["c"]) + " (when it faces north).")
            if e["n"] in C.d["maquinas"]:
                P = sorted(r for r, q in R.items() if set(q["cat"]) & set(C.d["maquinas"][e["n"]]["cat"]) and not any(z in r for z in ("recycling", "barrel", "parameter-"))); S = [r for r in P if R[r]["ok"]]
                l.append(f"It can make {len(P)} recipes, {len(S)} unlocked: {', '.join(S[:25])}{'...' if len(S) > 25 else ''}.")
                l.append("Use the silo action to place the rocket silo." if e["n"] == "rocket-silo" else "build knows how to place it." if e["n"] in MAQUINAS else "build does not know how to place this machine: it only goes on the map inside a blueprint made by the player (see blueprints).")
            elif e["tipo"] == "mining-drill" and e["n"] == "pumpjack":
                l.append("mine places pumpjacks on free fluid wells (such as crude-oil) and joins them with pipes.")
            elif e["tipo"] == "mining-drill" and e["n"] != "electric-mining-drill":
                l.append("mine places electric-mining-drill on dry ores and pumpjack on fluid wells; no tool places this extractor on resource patches (the player has to place it).")
            elif e["n"] in ("solar-panel", "accumulator"):
                l.append('power_plant with kind "solar" places solar panels (and accumulators when available).')
        return "\n".join(l)

    # --- planos
    def _textos(self):
        c = config.RAIZ / "planos"
        return [{"n": p.stem, "t": p.read_text(encoding="utf-8-sig").strip()} for p in sorted(c.glob("*.txt"))] if c.is_dir() else []
    def _balance(self, p):
        """Lo que hace y lo que pide un plano, por minuto a pleno ritmo: (entra, sale, recetas sin desbloquear, ¿hay hornos sin receta?)."""
        n = Counter(); mal = set(); duda = False
        for k, v in (p["rec"] or {}).items():
            m, r = k.split("|"); q = self.C.d["recetas"].get(r); M = self.C.d["maquinas"].get(m)
            if not r: duda = True; continue
            if not q or not M: continue
            if not q["ok"]: mal.add(r)
            c = 60 * v * M["v"] / q["s"]
            for i, x in q["e"].items(): n[i] -= c * x
            for i, x in q["p"].items(): n[i] += c * x * (1 + M["extra"])
        return {i: -x for i, x in n.items() if x < -.01}, {i: x for i, x in n.items() if x > .01}, sorted(mal), duda
    def planos(self):
        r = self.mod("planos", textos=self._textos()); P = r["l"] or []; L = [p if isinstance(p, dict) else {} for p in P]
        return L, r["malos"] or []
    def lista_planos(self):
        P, malos = self.planos()
        if not P: return "The player has left no blueprints yet. They can put them on the shelf of blueprints of this game, or save blueprint strings as .txt files in the folder planos." + (f" These could not be read: {', '.join(malos)}." if malos else "")
        T = self.mod("materiales"); T = T if isinstance(T, dict) else {}; l = []
        for p in P[:40]:
            ent, sal, mal, duda = self._balance(p); c = p["coste"] or {}; q = Counter(p["piezas"]).most_common(7); sin = [i for i in c if T.get(i, 0) < c[i] and not any(self.C.d["recetas"][r]["ok"] for r in self.C.recetas(i))]
            por = lambda d: ", ".join(f"{i} {x:.0f}/min" for i, x in sorted(d.items(), key=lambda z: -z[1])[:8])
            l.append(f"- \"{p['n']}\": {p['w']}x{p['h']} tiles, {p['k']} pieces ({', '.join(f'{n} {i}' for i, n in q)}{'...' if len(p['piezas']) > 7 else ''})." + (f" Makes {por(sal)}." if sal else "") + (f" Takes {por(ent)}." if ent else "") + (" It has furnaces: they smelt whatever you bring." if duda else "") + (f" LOCKED for now: {', '.join([*mal, *sin][:6])}." if mal or sin else ""))
        return "Blueprints made by the player. They are designs that work, also with machines of mods; place_blueprint puts one on the map, paid from the stock:\n" + "\n".join(l) + (f"\n{len(P) - 40} more." if len(P) > 40 else "") + (f"\nCould not be read: {', '.join(malos)}." if malos else "")

    def coloca_plano(self, nombre, junto="base", zona=None):
        from .mundo import NoSePuede
        c = () if junto.lower() == "base" else [((q[0] + q[2]) / 2, (q[1] + q[3]) / 2) for q in [self.F[junto]["caja"]]]
        P, _ = self.planos(); N = {p["n"].lower(): p for p in P}; k = nombre.strip().strip('"').lower()
        if k not in N: c = difflib.get_close_matches(k, N, 1, .75); raise NoSePuede(f"there is no blueprint called {nombre!r}" + (f"; did you mean \"{N[c[0]]['n']}\"?" if c else ". See blueprints"))
        p = N[k]; ent, sal, mal, duda = self._balance(p); coste = p["coste"] or {}
        if p.get("calidad"): raise NoSePuede("this blueprint asks for pieces of a quality above normal, and the stock is counted without quality")
        if mal: raise NoSePuede("these recipes of the blueprint are locked: " + ", ".join(f"{r} (research {self.C.tec.get(r, 'something')})" for r in mal[:6]))
        if (z := [i for i in p["piezas"] if "rail" in i or i in ("train-stop", "locomotive", "cargo-wagon", "fluid-wagon")]): raise NoSePuede(f"it has tracks or trains ({', '.join(z[:3])}): those are only laid by train, which keeps the signals safe")
        g, prepara, cobra = self._paga(coste); textos = self._textos(); giro, r, porque = 0, None, "no free place of that size"
        for _ in range(2):
            w, h = (p["h"], p["w"]) if giro % 8 else (p["w"], p["h"])
            sitios = self.sitios_en_zona(zona, (-22, -4, w + 4, h + 4), (-1, -1, w + 1, h + 1)) if zona else self.sitios(w, h, c)[:6]
            for x, y in sitios:
                r = self.mod("pon_plano", textos=textos, nombre=p["n"], x=x, y=y, dir=giro)
                if not r.get("mal"): break
                porque = "; ".join(r["mal"])[:300]; r = None
            if not r: raise NoSePuede(f"the blueprint does not fit anywhere near the base: {porque}")
            S = [s for s in r["bocas"]["sale"] or [] if len(s["items"]) == 1]
            if giro or not S or any(s["d"] == E for s in S): break
            giro = (E - S[0]["d"]) % 16; self.mod("quita_plano")      # se gira para que su salida mire al este, por donde salen todas las construcciones
        if prepara.hecho:
            self.mod("quita_plano"); hechas = prepara()
            r = self.mod("pon_plano", textos=textos, nombre=p["n"], x=x, y=y, dir=giro)
            if r.get("mal"): raise NoSePuede("the game refuses the blueprint after crafting, nothing was built: " + "; ".join(r["mal"])[:300] + self._aviso_hechas(hechas))
        cobra(); self.mod("vale_plano"); L = r["l"]; B = r["bocas"]; S = sorted((s for s in B["sale"] or [] if len(s["items"]) == 1 and s["d"] == E), key=lambda s: -sal.get(s["items"][0], 0)); F = [q for q in B["fluidos"] or []]
        tubo = next((q for q in F if not q["entra"] and q["fluido"] in sal), None); s = S[0] if S else None
        item = s["items"][0] if s else tubo["fluido"] if tubo else max(sal, key=sal.get) if sal else p["n"]; fabrica = item in sal
        bocas = [{"c": b["c"], "d": b["d"], "items": b["items"] or []} for b in B["entra"] or [] if b["items"]]
        n = self.nueva(clase="factory" if fabrica else "blueprint", item=item, plano=p["n"], por_min=round(sal.get(item, 0), 1), bocas=bocas, fluidos=[{"c": q["c"], "fluido": q["fluido"]} for q in F if q["entra"]],
            sale={"c": s["c"], "tipo": s["tipo"] if s["tipo"] in SALTO else "transport-belt"} if s else {"c": tubo["c"], "tipo": "pipe"} if tubo else None, caja=[x - 1, y - 1, x + w + 1, y + h + 1], piezas=self._lista(L)); self.instante()
        if (tubos := [{"name": "pipe", "x": q["c"][0] + .5, "y": q["c"][1] + .5, "dir": 0} for q in F if q["entra"] or q is tubo]):      # el tubo que espera en cada boca, como en las fábricas propias
            try: g = Counter(g) + Counter(self.construye(tubos, de=n)); self.instante()
            except NoSePuede as e: t_ = f" WARNING: the pipes at its fluid inputs could not be placed: {e}."
            else: t_ = ""
        else: t_ = ""
        if not any("pole" in e["name"] or e["name"] == "substation" for e in L) and not self.sin_luz(n): self.F[n]["conectado"].append("power"); self.guarda()
        t = f"PLACED: {n} is the player's blueprint \"{p['n']}\"" + (f", turned so that its output faces east" if giro else "") + f", with {len(L)} pieces, {self.donde(n, zona)}." + (f" It makes {item}, up to {sal[item]:.0f}/min with everything it takes." if fabrica else "")
        una = [b["items"][0] for b in bocas if len(b["items"]) == 1 and b["items"] != ["?"]]
        if una: t += f" Belts to connect: {', '.join(dict.fromkeys(una))}."
        if any(b["items"] == ["?"] for b in bocas): t += " It has input belts that lead to furnaces: connect the ore you want to them."
        if (m := [b for b in bocas if len(b["items"]) > 1]): t += " WARNING: " + "; ".join(f"the belt that enters at ({b['c'][0]},{b['c'][1]}) carries {' and '.join(b['items'])} mixed, and connect cannot do that" for b in m) + ": the player has to join it."
        if (o := [q for q in B["sale"] or [] if q is not s]): t += " Other outputs, not connected: " + ", ".join(f"{'+'.join(q['items'])} at ({q['c'][0]},{q['c'][1]})" for q in o) + "."
        if (falta := [i for i in ent if i not in {z for b in bocas for z in b["items"]} | {q["fluido"] for q in F}]): t += f" It also takes {', '.join(falta)}, and no free input for that was found: look at how the blueprint gets it."
        if r.get("modulos"): t += " Its modules were not put in: " + ", ".join(f"{v} {i}" for i, v in r["modulos"].items()) + "."
        return t + t_ + self.espera(n), dict(g)
