"""Herramientas de consulta para la IA. Todo sale del juego en marcha: nombres, recetas, máquinas y tecnologías."""
import difflib, functools, json, math, re, unicodedata, zipfile
from . import config, revision
from .sandbox import CINTAS, MAQUINAS, Rcon
MODS = [config.DATOS / "partida/mods"]
# Cómo los llama la gente y el juego no dice. Una frase por apodo, separadas por comas.
APODOS = {"automation-science-pack": "ciencia roja, red science", "logistic-science-pack": "ciencia verde, green science", "military-science-pack": "ciencia negra, ciencia gris, ciencia militar, black science, gray science",
          "chemical-science-pack": "ciencia azul, blue science", "production-science-pack": "ciencia morada, ciencia violeta, purple science", "utility-science-pack": "ciencia amarilla, yellow science", "space-science-pack": "ciencia blanca, ciencia espacial, white science",
          "electronic-circuit": "circuito verde, green circuit, chip verde, chip, circuito", "advanced-circuit": "circuito rojo, red circuit, chip rojo", "processing-unit": "circuito azul, blue circuit, chip azul, procesador, procesador azul",
          "transport-belt": "cinta amarilla, yellow belt, cinta, belt", "fast-transport-belt": "cinta roja, red belt", "express-transport-belt": "cinta azul, blue belt",
          "inserter": "insertor, brazo, brazo amarillo, brazo normal, brazo robotico, yellow inserter, robotic arm", "fast-inserter": "brazo rapido, brazo azul, blue inserter", "long-handed-inserter": "brazo largo, brazo rojo, red inserter, long inserter",
          "iron-plate": "hierro, iron, placa de hierro, plancha de hierro, lamina de hierro", "copper-plate": "cobre, copper, placa de cobre, plancha de cobre, lamina de cobre", "steel-plate": "acero, steel, placa de acero, plancha de acero",
          "iron-gear-wheel": "engranaje, gear, rueda dentada, rueda de engranaje, gear wheel", "copper-cable": "cable, cable de cobre, wire, copper wire", "stone-brick": "ladrillo, brick", "iron-ore": "mineral de hierro", "copper-ore": "mineral de cobre",
          "coal": "carbon", "plastic-bar": "plastico, plastic", "petroleum-gas": "gas, petroleum", "crude-oil": "petroleo, petroleo crudo, oil", "stone": "piedra",
          "assembling-machine-1": "ensambladora, ensambladora 1, assembler, assembler 1, maquina de ensamblaje, assembling machine", "assembling-machine-2": "ensambladora 2, assembler 2", "assembling-machine-3": "ensambladora 3, assembler 3",
          "stone-furnace": "horno, furnace, horno de piedra", "steel-furnace": "horno de acero", "electric-furnace": "horno electrico"}
VACIAS = set("min minuto minute per normales quiero hazme haz necesito fabrica fabricar dame hacer de del la el los las un una unos unas por para con y a en of the for some i want need make please".split())
LUA = """local f=game.forces.player local o={recetas={},maquinas={},tec={},crudos={},con_fluido={},mods={},fluidos={}}
for n in pairs(prototypes.fluid) do o.fluidos[n]=true end
for n in pairs(script.active_mods) do o.mods[#o.mods+1]=n end
local function lista(t) local r={} for k,v in pairs(t or {}) do if type(k)=='number' then r[v]=true else r[k]=true end end return r end
local function cats(r) local ok,c=pcall(function() return r.categories end) if ok and c then return lista(c) end return {[r.category]=true} end
for n,r in pairs(prototypes.recipe) do if not r.hidden or n=='rocket-part' then local i,p={},{} for _,x in pairs(r.ingredients) do i[x.name]=x.amount end
 for _,x in pairs(r.products) do if x.name then p[x.name]=(p[x.name] or 0)+(x.amount or ((x.amount_min+x.amount_max)/2))*(x.probability or 1) end end
 o.recetas[n]={s=r.energy,cat=cats(r),e=i,p=p,ok=f.recipes[n].enabled,de=prototypes.get_history('recipe',n).created} end end
for _,t in pairs({'assembling-machine','furnace','rocket-silo'}) do for n,m in pairs(prototypes.get_entity_filtered{{filter='type',type=t}}) do if not m.hidden then
 local _,extra=pcall(function() return m.effect_receiver.base_effect.productivity end)
 o.maquinas[n]={v=m.get_crafting_speed(),cat=lista(m.crafting_categories),w=m.get_max_energy_usage()*60,carbon=m.burner_prototype~=nil,comb=m.burner_prototype and lista(m.burner_prototype.fuel_categories) or nil,extra=type(extra)=='number' and extra or 0,ok=f.recipes[n]~=nil and f.recipes[n].enabled} end end end
for n,t in pairs(f.technologies) do local d,a={},{} for _,e in pairs(t.prototype.effects) do if e.type=='unlock-recipe' then a[#a+1]=e.recipe end end for q in pairs(t.prerequisites) do d[#d+1]=q end
 local c={} for _,x in pairs(t.research_unit_ingredients) do c[#c+1]=x.name end o.tec[n]={ok=t.researched,pre=d,da=a,n=t.research_unit_count,c=c} end
for n,e in pairs(prototypes.get_entity_filtered{{filter='type',type='resource'}}) do local rf=e.mineable_properties.required_fluid for _,x in pairs(e.mineable_properties.products or {}) do o.crudos[x.name]=true if rf then o.con_fluido[x.name]=rf end end end
rcon.print(helpers.table_to_json(o))"""
sin = lambda t: "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")
uno = lambda w: w[:-2] if len(w) > 5 and w.endswith("es") and w[-3] not in "aeiou" else w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w      # plural -> singular, a ojo

def palabras(t):
    """Lo que importa de un texto. Los números son cantidades ("40 brazos") salvo al final ("ensambladora 3")."""
    p = re.findall(r"[a-z0-9]+", sin(t)); p = [x for x in p if x not in VACIAS]
    return tuple(uno(x) for i, x in enumerate(p) if not x.isdigit() or i == len(p) - 1 and int(x) <= 3 and i)

def _locales(mod, idioma):
    """Textos de un mod: los del juego están en su carpeta y los demás en carpeta o zip."""
    c = config.factorio() / "data" / mod / "locale" / idioma
    if c.is_dir(): return [p.read_text(encoding="utf-8-sig") for p in sorted(c.glob("*.cfg"))]
    for m in MODS:
        for p in sorted(m.glob(f"{mod}_*"), reverse=True) if m.is_dir() else []:
            if p.is_dir(): return [q.read_text(encoding="utf-8-sig") for q in sorted((p / "locale" / idioma).glob("*.cfg"))]
            try:
                with zipfile.ZipFile(p) as z: return [z.read(n).decode("utf-8-sig") for n in sorted(z.namelist()) if f"/locale/{idioma}/" in n and n.endswith(".cfg")]
            except (zipfile.BadZipFile, OSError): continue
    return []

def _nombres(mods, idioma):
    sal = {}
    for mod in ["base"] + sorted(m for m in mods if m != "base"):
        sec = ""
        for t in _locales(mod, idioma):
            for l in t.splitlines():
                if l.startswith("["): sec = l.strip()
                elif "=" in l and sec in ("[item-name]", "[fluid-name]", "[entity-name]", "[equipment-name]"):
                    k, v = l.strip().split("=", 1); sal.setdefault(k, re.sub(r"\[[^\]]*\]|__\d+__", "", v).strip() or k)
    return sal

class Consulta:
    def __init__(self, puerto, todo=False):
        """todo=True investiga todas las tecnologías (solo en el servidor de pruebas)."""
        self.puerto = puerto; self.elegida = {}; r = self.r = Rcon(puerto); r.lua("rcon.print(1)")
        if todo: r.lua("game.forces.player.research_all_technologies() rcon.print(1)")
        t = r.lua(LUA.replace("\n", " "))
        if not t.startswith("{"): raise RuntimeError(t[:600])
        self.d = json.loads(t); self.d["crudos"] = dict(self.d["crudos"] or {}, water=True); self.d["con_fluido"] = self.d["con_fluido"] if isinstance(self.d.get("con_fluido"), dict) else {}
        ingles = _nombres(self.d["mods"], "en"); self.nom = {**ingles, **_nombres(self.d["mods"], "es-ES")}
        self.items = {x for r in self.d["recetas"].values() for x in (*r["p"], *r["e"])} | set(self.d["crudos"])
        revision.ALIAS.update({i: r for i in self.items if i not in self.d["recetas"] and (r := self.receta(i))})
        self.tec = {r: n for n, t in self.d["tec"].items() for r in t["da"] or []}
        self.frases, self.pal = {}, {}
        for i in self.items | set(self.d["maquinas"]):
            f = [i, self.nom.get(i, i), ingles.get(i, i), *APODOS.get(i, "").split(",")]
            self.frases[i] = {palabras(x) for x in f} - {()}; self.pal[i] = {w for x in f for w in palabras(x)}
        self._mejores = functools.lru_cache(4096)(self._mejores)

    def refresca(self):
        """Vuelve a leer lo que cambia al investigar."""
        t = self.r.lua("""local f=game.forces.player local o={r={},t={}} for n,r in pairs(f.recipes) do o.r[n]=r.enabled end for n,t in pairs(f.technologies) do o.t[n]=t.researched end rcon.print(helpers.table_to_json(o))""")
        d = json.loads(t)
        for n, r in self.d["recetas"].items(): r["ok"] = d["r"].get(n, False)
        for n, m in self.d["maquinas"].items(): m["ok"] = d["r"].get(n, False)
        for n, x in self.d["tec"].items(): x["ok"] = d["t"].get(n, False)

    def _mejores(self, texto, maquinas=False):
        """[(parecido de 0 a 2, nombre interno)] de mejor a peor. 2 = es justo así como se llama."""
        q = palabras(texto); pts = []
        if not q: return []
        for i in (self.d["maquinas"] if maquinas else self.items):
            if texto.strip().lower() in (i, self.nom.get(i, i).lower()): pts.append((2.1, i)); continue     # con sus tildes: "carbón" no es "carbono"
            if q in self.frases[i]: pts.append((2, i)); continue
            def par(p, w): return 1 if p == w else 0 if p.isdigit() or w.isdigit() else difflib.SequenceMatcher(None, w, p).ratio() ** 3
            s = sum(max((par(p, w) for w in self.pal[i]), default=0) for p in q) / len(q)
            pts.append((round(s - .02 * min(len(f) for f in self.frases[i]), 3), i))
        return sorted(pts, key=lambda x: (-x[0], x[1]))

    def _dice(self, i): return f"{i} ({self.nom.get(i, i)}" + (f"; players call it: {', '.join(APODOS[i].split(', ')[:2])}" if i in APODOS else "") + ")"

    def busca(self, texto, n=6):
        """Nombre interno a partir de cómo lo llame la persona, en español o inglés."""
        pts = self._mejores(str(texto))[:n]
        return [self._dice(i) for s, i in pts if s > .5 and (s >= 2 or s > pts[0][0] - .25)]      # si uno gana claramente, no se le mete ruido

    def id(self, x, maquinas=False):
        """Nombre interno, o None si no está claro a qué se refiere."""
        x = str(x).split(" (")[0].strip().strip("'\"`"); pts = self._mejores(x, maquinas)
        return pts[0][1] if pts and pts[0][0] >= .72 else None

    def lee(self, x, maquinas=False):
        """(nombre interno o el texto tal cual, aviso si hubo que interpretarlo o no se entiende)."""
        i = self.id(x, maquinas)
        if i: return i, "" if palabras(str(x).split(" (")[0]) in self.frases[i] else f"I read '{x}' as {i}."
        if maquinas: return str(x), f"'{x}' is not a machine. Machines: {', '.join(m for m in self.d['maquinas'] if m in MAQUINAS)}."
        q = self.busca(x, 3); return str(x), f"'{x}' is not an item of the game." + (f" Did you mean {' or '.join(q)}?" if q else " Use search with another name.")

    def ajustes(self):
        """Qué brazos se pueden usar con lo ya investigado: los especiales del mod bobinserters y los que aún faltan del juego normal."""
        t = {"alcance": "bob-long-inserters-1", "cerca": "bob-near-inserters", "diagonal": "bob-more-inserters-1", "diagonal2": "bob-more-inserters-2"}
        r = [k for k, n in t.items() if self.d["tec"].get(n, {}).get("ok")]
        return (*r, *(k for k, n in (("sin_rapido", "fast-inserter"), ("sin_largo", "long-handed-inserter")) if not self.d["recetas"].get(n, {}).get("ok")))

    def cintas(self):
        """Cintas que ya se pueden fabricar."""
        return tuple(c for c in CINTAS if c == "transport-belt" or self.d["recetas"].get(c, {}).get("ok"))

    def recetas(self, i):
        """Recetas que hacen algo, de la más normal a la más rara: primero lo desbloqueado y lo del propio juego; las de otros mods, al final."""
        R = self.d["recetas"]; propio = lambda n: {"base": 0, "space-age": 1, "quality": 1, "recycler": 1, "elevated-rails": 1}.get(R[n].get("de"), 2)
        c = [n for n, r in R.items() if i in r["p"] and (n == i or "barrel" not in n and "recycling" not in n and i not in r["e"])]
        return sorted(c, key=lambda n: (n != i, not R[n]["ok"], propio(n), n != "basic-oil-processing", n != "solid-fuel-from-light-oil", len(R[n]["e"]), n))      # con petróleo ligero el combustible sólido gasta la mitad

    def receta(self, i): return self.elegida.get(i) or next(iter(self.recetas(i)), None)

    def _elige(self, i, hay):
        """Entre varias recetas de un objeto, la que se hace con lo que ya hay; si ninguna, la normal."""
        self.elegida.pop(i, None); c = self.recetas(i); R = self.d["recetas"]
        if len(c) < 2 or c[0] == i: return self.receta(i)
        r = next((n for n in c if R[n]["ok"] and (e := set(R[n]["e"]) - {"water"}) and e <= hay), c[0])
        if r != c[0]: self.elegida[i] = r
        if revision.ALIAS.get(i) != r: revision.ALIAS[i] = r; revision._rec.pop(i, None)
        return r

    def maquina(self, rec):
        """La más rápida de las que ya se pueden fabricar y el colocador sabe usar; a igual velocidad, la que gasta menos."""
        c = [(n, m) for n, m in self.d["maquinas"].items() if set(m["cat"]) & set(self.d["recetas"][rec]["cat"])]
        libres = [x for x in c if x[1]["ok"]]
        return max(libres, key=lambda x: (x[0] in MAQUINAS, x[1]["v"], -x[1]["w"])) if libres else min(c, key=lambda x: x[1]["v"], default=(None, None))

    def requisitos(self, item, por_min, tengo=(), cadena=None):
        """Toda la cadena hasta lo básico, con ritmos, máquinas y tecnologías que faltan. Si se da un diccionario en 'cadena', deja en él el orden y los ritmos."""
        try: por_min = float(por_min)
        except (TypeError, ValueError): return f"\"per_min\" must be a number, not {por_min!r}."
        if not 0 < por_min < 1e6: return "\"per_min\" must be above 0 and below a million."
        item, a = self.lee(item); avisos = [a]
        if item not in self.items: return a
        tengo = [tengo] if isinstance(tengo, str) else list(tengo or []); hay = set()
        for x in tengo:
            i, a = self.lee(x); avisos.append(a)
            if i == item: avisos.append(f"{item} is what you want to make, so I ignored it in \"available\".")
            elif i in self.items: hay.add(i)
        orden, base, sin_maq = [], set(), set()
        def baja(i, pila=()):
            r = None if i in hay or i in self.d["crudos"] else self._elige(i, hay)
            if r and not self.maquina(r)[0]: sin_maq.add(i); r = None
            if not r or i in pila: base.add(i); return
            for g in self.d["recetas"][r]["e"]: baja(g, pila + (i,))
            if i not in orden: orden.append(i)
        baja(item); pide = {item: por_min}; l, carbon, sobra = [], 0, {}
        avisos = [x for x in dict.fromkeys(avisos) if x]
        if not orden:
            req = (self.d.get("con_fluido") or {}).get(item)
            como = "has a recipe but no machine makes it: it is crafted by hand." if item in sin_maq else "is pumped from water shores automatically by connect (with an offshore pump) when a factory needs it." if item == "water" else "is a raw fluid pumped from wells with pumpjacks: mine places pumpjacks on free wells joined by pipes, then give them power and connect brings it." if item in self.d["fluidos"] else f"is mined with drills supplied with {req} (no tool sets up fluid mining: the player has to set it up)." if req else "is a raw resource: mine places electric drills on it, or gather mines it by hand."
            return " ".join(avisos + [f"{item} ({self.nom.get(item, item)}) " + como])
        for i in reversed(orden):
            r = self.receta(i); R = self.d["recetas"][r]; m, M = self.maquina(r); q = pide[i]; crafts = q / R["p"][i] / (1 + M["extra"])
            for g, k in R["e"].items(): pide[g] = pide.get(g, 0) + crafts * k
            por = 60 / R["s"] * M["v"] * R["p"][i] * (1 + M["extra"]); n = q / por
            quema = M["carbon"] and "chemical" in (M["comb"] or {})
            if quema: carbon += n * M["w"] * 60 / 4e6
            otros = {g: crafts * k for g, k in R["p"].items() if g != i}
            for g, k in otros.items(): sobra[g] = sobra.get(g, 0) + k
            l.append(f"- {i}: {q:.4g}/min = {math.ceil(n - 1e-6)} x {m}{'' if M['ok'] else ' [machine LOCKED]'} (one makes {por:.4g}/min)" + ("" if r == i else f", recipe {r}" + (f" (or {', '.join(otras)}; put its input in \"available\" to use it)" if (otras := [n for n in self.recetas(i) if n != r][:2]) else "")) + "; inputs: " + (" + ".join(f"{crafts*k:.4g}/min {g}" for g, k in R["e"].items()) or "nothing")
                     + (" + coal as fuel" if quema else f" + fuel ({', '.join(M['comb'] or {})})" if M["carbon"] else "") + ("; also makes " + ", ".join(f"{k:.4g}/min {g}" for g, k in otros.items()) if otros else "") + ("" if R["ok"] else " [recipe LOCKED]"))
        if cadena is not None: cadena.update(orden=orden, pide=pide, base=sorted(base | ({"coal"} if carbon else set())), entra={i: list(self.d["recetas"][self.receta(i)]["e"]) for i in orden})
        falta, vis = [], set()
        def tec(t):
            if t in vis or t not in self.d["tec"] or self.d["tec"][t]["ok"]: return
            vis.add(t)
            for p in self.d["tec"][t]["pre"] or []: tec(p)
            falta.append(t)
        for i in orden:
            r = self.receta(i); m, M = self.maquina(r)
            if not self.d["recetas"][r]["ok"]: tec(self.tec.get(r))
            if not M["ok"]: tec(self.tec.get(m))
        def precio(t): T = self.d["tec"][t]; return f"{t} ({T['n']} x {'+'.join(c.replace('-science-pack', '') for c in T['c'] or []) or 'no science'})"
        s = (" ".join(avisos) + "\n" if avisos else "") + f"{item} ({self.nom.get(item, item)}) at {por_min:g}/min. From the final product down:\n" + "\n".join(l)
        s += "\nComes from outside: " + ", ".join(f"{pide.get(b, 0):.4g}/min {b}" + (" (already available)" if b in hay else "") for b in sorted(base)) + (f", {carbon:.3g}/min coal for furnaces" if carbon else "")
        if sobra: s += "\nBy-products that must be used or stored, or production stops: " + ", ".join(f"{k:.4g}/min {g}" for g, k in sobra.items()) + (" (for advanced-oil-processing without stalling, use the refinery action instead of build)" if any(self.receta(i) == "advanced-oil-processing" for i in orden) else "")
        return s + ("\nTechnologies missing, in order: " + ", ".join(map(precio, falta)) if falta else "\nAll technologies researched") + ("\nUse the silo action to place the rocket silo." if item == "rocket-part" else "")
