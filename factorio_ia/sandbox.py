"""Convierte un diseño por capas en casillas, lo prueba en el Factorio sin gráficos y explica qué falla."""
import json, math, socket, struct, time, uuid
from . import config
CINTAS = {"transport-belt": 450, "fast-transport-belt": 900, "express-transport-belt": 1350}   # objetos por minuto y carril
MAQUINAS = {"stone-furnace": 2, "steel-furnace": 2, "electric-furnace": 3,
            "assembling-machine-1": 3, "assembling-machine-2": 3, "assembling-machine-3": 3, "chemical-plant": 3, "oil-refinery": 5}
SUBTERRANEO = 10      # casillas que salta un tubo subterráneo
INSERTADORES = ("inserter", "long-handed-inserter", "fast-inserter")
N, E, S = 0, 4, 8
MATERIAS = {"iron-plate": ("iron-ore", "coal"), "iron-gear-wheel": ("iron-plate",), "electronic-circuit": ("iron-plate", "copper-plate")}


def texto_lua(datos):
    """Datos como texto largo de Lua, con un cierre que no aparezca dentro: así ningún nombre raro puede romper la orden."""
    t, n = datos if isinstance(datos, str) else json.dumps(datos), 2
    while "]" + "=" * n + "]" in t: n += 1
    return f"[{'=' * n}[{t}]{'=' * n}]"


class Rcon:
    def __init__(self, puerto=None):
        self.puerto, self.s = puerto or config.puerto("simulador_rcon"), None
        self._conecta()

    def _conecta(self):
        self.cierra()
        try: self.s = socket.create_connection(("127.0.0.1", self.puerto), 10)
        except OSError as e: raise ConnectionError(f"Factorio no responde en el puerto {self.puerto}: ¿está arrancado? Prueba con: python ia.py encender") from e
        self.s.settimeout(60)
        try:
            self._env(3, config.clave_rcon())
            if self._rec()[0] == -1:
                raise config.Falta(f"El puerto {self.puerto} lo usa el Factorio de otra copia de este programa. Ciérralo allí con 'python ia.py parar' o cambia los puertos en config.toml.")
        except BaseException:
            self.cierra(); raise

    def cierra(self):
        if self.s:
            try: self.s.close()
            except OSError: pass
            self.s = None

    def __del__(self):
        try: self.cierra()
        except Exception: pass

    def _env(self, tipo, txt):
        b = struct.pack("<ii", 1, tipo) + txt.encode() + b"\0\0"
        self.s.sendall(struct.pack("<i", len(b)) + b)

    def _n(self, n):
        b = b""
        while len(b) < n:
            c = self.s.recv(n - len(b))
            if not c:
                raise ConnectionError("Factorio cerró la conexión")
            b += c
        return b

    def _rec(self):
        b = self._n(struct.unpack("<i", self._n(4))[0])
        return struct.unpack("<i", b[:4])[0], b[8:-2].decode()

    def lua(self, codigo):
        """Ejecuta una orden. Si se corta la conexión, la repite solo si Factorio no llegó a ejecutarla: hacerla dos veces cobraría o pondría cosas de más."""
        marca = uuid.uuid4().int % 10 ** 12
        for i in range(3):
            try:
                if not self.s: self._conecta()
                if i:
                    self._env(2, "/silent-command rcon.print(_ia_ultima or 0)")
                    if self._rec()[1].strip() == str(marca): break
                self._env(2, f"/silent-command _ia_ultima='{marca}' {codigo}")
                return self._rec()[1]
            except TimeoutError:
                self.cierra(); raise
            except OSError:
                self.cierra()
                if i == 2: raise
                if i: time.sleep(.5)
        raise ConnectionError("se cortó la conexión y Factorio ya había ejecutado la orden: no se repite, pero su respuesta se ha perdido")

    def llama(self, f, datos=None):
        arg = "" if datos is None else ", " + texto_lua(datos)
        codigo = f'rcon.print(remote.call("sandbox","{f}"{arg}))'
        # Factorio se traga el primer comando de una partida (aviso de logros) y responde vacío.
        return self.lua(codigo) or self.lua(codigo)


class DisenoInvalido(Exception):
    pass


def compilar(d):
    """Devuelve la lista de entidades. Lanza DisenoInvalido con todos los fallos juntos."""
    fallos, ents, ocupadas = [], [], {}
    capas = d.get("capas") if isinstance(d, dict) else None
    if not isinstance(capas, list) or not capas or not all(isinstance(c, dict) for c in capas):
        raise DisenoInvalido("falta la lista 'capas' o no contiene objetos")

    def pon(casillas, e):
        for c in casillas:
            if c in ocupadas:
                fallos.append(f"{e['id']} choca con {ocupadas[c]}")
                return
        for c in casillas:
            ocupadas[c] = e["id"]
        ents.append(e)

    anchos = []
    for i, c in enumerate(capas, 1):
        if c.get("tipo") == "maquinas":
            if c.get("maquina") not in MAQUINAS:
                fallos.append(f"capa {i}: máquina desconocida {c.get('maquina')!r}")
            if type(c.get("cantidad")) is not int or not 1 <= c["cantidad"] <= 48:
                fallos.append(f"capa {i}: 'cantidad' debe ser un entero de 1 a 48")
            if "furnace" not in str(c.get("maquina")) and not c.get("receta"):
                fallos.append(f"capa {i}: falta 'receta'")
            if not isinstance(c.get("insertadores", []), list):
                fallos.append(f"capa {i}: 'insertadores' debe ser una lista")
            if type(c.get("columna", 0)) is not int or c.get("columna", 0) < 0:
                fallos.append(f"capa {i}: 'columna' debe ser un entero desde 0")
            if not fallos:
                anchos.append(c.get("columna", 0) + MAQUINAS[c["maquina"]] * c["cantidad"])
        elif c.get("tipo") == "cinta":
            if c.get("cinta", "transport-belt") not in CINTAS:
                fallos.append(f"capa {i}: cinta desconocida {c.get('cinta')!r}")
        else:
            fallos.append(f"capa {i}: 'tipo' debe ser 'cinta' o 'maquinas'")
    if fallos:
        raise DisenoInvalido("; ".join(fallos))
    if not anchos:
        raise DisenoInvalido("no hay ninguna capa de máquinas")
    largo = max(anchos)

    # Alturas: entre una fila de máquinas y su vecina hay siempre una fila de insertadores.
    y, filas_ins = 0, {}
    alturas = []
    for i, c in enumerate(capas):
        maq = c["tipo"] == "maquinas"
        if maq or (i and capas[i - 1]["tipo"] == "maquinas"):
            filas_ins[i] = y          # fila de insertadores al norte de la capa i
            y += 1
        alturas.append(y)
        y += MAQUINAS[c["maquina"]] if maq else 1
    if capas[-1]["tipo"] == "maquinas":
        filas_ins[len(capas)] = y

    postes = set()
    for i, c in enumerate(capas):
        nom, y0 = f"capa{i+1}", alturas[i]
        if c["tipo"] == "cinta":
            fuente = {k: c[n] for k, n in (("1", "carril_norte"), ("2", "carril_sur")) if c.get(n)}
            for x in range(-2, largo + 2):
                e = {"name": c.get("cinta", "transport-belt"), "x": x + .5, "y": y0 + .5, "dir": E, "kind": "belt", "id": nom}
                if x == -2 and fuente:
                    e["source"] = fuente
                if x == largo + 1 and c.get("salida"):
                    e["sink"] = True
                pon([(x, y0)], e)
            continue
        w, off = MAQUINAS[c["maquina"]], c.get("columna", 0)   # columna: dónde empieza la fila
        for lado in ("norte", "sur"):
            fila = filas_ins[i if lado == "norte" else i + 1]
            ins = [k for k in c.get("insertadores", []) if isinstance(k, dict) and k.get("lado") == lado]
            libres = [x for x in range(w) if x not in {t["x"] for t in c.get("tubos", []) if t["lado"] == lado}]      # donde baja un tubo no cabe un brazo; el último hueco es del poste
            if len(ins) > len(libres) - 1:
                fallos.append(f"{nom}: caben {len(libres)-1} insertadores por máquina al {lado}, pediste {len(ins)}")
                continue
            for m in range(c["cantidad"]):
                for j, k in enumerate(ins):
                    if k.get("tipo", "inserter") not in INSERTADORES or k.get("sentido") not in ("entra", "sale") or k.get("alcance", 1) not in (1, 2) \
                            or k.get("desvio", 0) not in (-1, 0, 1) or k.get("carril") not in (None, "cerca", "lejos"):
                        fallos.append(f"{nom}: insertador mal definido {k}")
                        break
                    recoge_norte = (lado == "norte") == (k["sentido"] == "entra")
                    x = off + m * w + libres[j]
                    # Un hueco igual ya puesto por la fila de arriba (inserción directa) sería un choque real.
                    e = {"name": k.get("tipo", "inserter"), "x": x + .5, "y": fila + .5,
                        "dir": N if recoge_norte else S, "kind": "inserter",
                        "id": f"{nom}.m{m+1}.{lado}{j+1}({k['sentido']})"}
                    if k.get("alcance", 1) != 1 or k.get("desvio") or k.get("carril") == "cerca":
                        # Brazo ajustable: 'alcance' y 'desvio' dicen qué casilla de la cinta toca; 'carril' cerca o lejos.
                        s, al = -1 if lado == "norte" else 1, k.get("alcance", 1)
                        fuera, maq = [k.get("desvio", 0), s * al], [0, -s]
                        if k["sentido"] == "entra": e["pickup"], e["drop"] = fuera, [0, -s * 1.2]
                        else: e["pickup"], e["drop"] = maq, [fuera[0], s * (al + (-.2 if k.get("carril") == "cerca" else .2))]
                    pon([(x, fila)], e)
                postes.add((off + m * w + libres[-1], fila))
            postes.add((-2, fila))
            postes.update((x, fila) for x in range(off - 1, 0, -5))
        for k in c.get("insertadores", []):
            if not isinstance(k, dict) or k.get("lado") not in ("norte", "sur"):
                fallos.append(f"{nom}: insertador sin 'lado' norte/sur: {k}")
        for m in range(c["cantidad"]):
            e = {"name": c["maquina"], "x": off + m * w + w / 2, "y": y0 + w / 2, "dir": c.get("dir", N), "kind": "machine", "id": f"{nom}.m{m+1}"}
            if "furnace" not in c["maquina"]:
                e["recipe"] = c["receta"]
            pon([(off + m * w + a, y0 + b) for a in range(w) for b in range(w)], e)
    for x, fila in sorted(postes):
        pon([(x, fila)], {"name": "small-electric-pole", "x": x + .5, "y": fila + .5, "dir": N, "id": f"poste{x},{fila}"})
    # Tubos: cada máquina baja el suyo bajo tierra por debajo de brazos y cintas hasta un tubo general, uno por fluido, en el borde de la fábrica.
    arriba, abajo = min(*alturas, *filas_ins.values()), y + (capas[-1]["tipo"] == "maquinas")
    general = {}
    for i, c in enumerate(capas):
        for t in c.get("tubos", []):
            norte = t["lado"] == "norte"; h = general.setdefault((t["lado"], t["fluido"]), sum(l == t["lado"] for l, _ in general))
            s, cerca = -1 if norte else 1, filas_ins[i if norte else i + 1]
            sale_a = arriba - 1 - 2 * h if norte else abajo + 2 * h
            if abs(sale_a - cerca) > SUBTERRANEO: fallos.append(f"capa{i+1}: el tubo de {t['fluido']} no llega bajo tierra")
            w, off = MAQUINAS[c["maquina"]], c.get("columna", 0)
            for m in range(c["cantidad"]):
                x = off + m * w + t["x"]; nom = f"tubo {t['fluido']} capa{i+1}.m{m+1}"
                pon([(x, cerca)], {"name": "pipe-to-ground", "x": x + .5, "y": cerca + .5, "dir": S if norte else N, "id": nom})
                pon([(x, sale_a)], {"name": "pipe-to-ground", "x": x + .5, "y": sale_a + .5, "dir": N if norte else S, "id": nom})
            for x in range(-2, largo + 2):
                e = {"name": "pipe", "x": x + .5, "y": sale_a + s + .5, "dir": N, "id": f"tubo general {t['fluido']}"}
                if x == -2 and t["flujo"] == "input": e.update(name="infinity-pipe", fuente=t["fluido"])
                if x == largo + 1 and t["flujo"] == "output": e["sumidero"] = True
                pon([(x, sale_a + s)], e)
    f0 = min(filas_ins.values())
    ents.append({"name": "electric-energy-interface", "x": -4, "y": f0 + 1, "dir": N, "id": "energia"})
    if fallos:
        raise DisenoInvalido("; ".join(dict.fromkeys(fallos)))
    return ents


ESTADOS = {"working": "trabajando", "normal": "trabajando", "no_ingredients": "sin ingredientes",
           "item_ingredient_shortage": "le faltan ingredientes", "no_fuel": "sin combustible", "fluid_ingredient_shortage": "le falta fluido", "full_output": "salida llena",
           "waiting_for_source_items": "sin nada que coger", "waiting_for_space_in_destination": "el destino no acepta más",
           "no_power": "sin electricidad", "low_power": "poca electricidad", "no_recipe": "sin receta"}


def ventana(diseno, objetivo, por_min):
    """Cuánto calentar y medir (en ticks). Lo que sale despacio necesita más: llenar las máquinas y ver salir al menos 10."""
    k = sum(c["cantidad"] for c in diseno["capas"] if c["tipo"] == "maquinas" and objetivo in (c.get("receta"), c.get("producto"))) or 1
    lento = 3600 / max(por_min, .05)
    return round(min(216000, max(7200, 5 * k * lento))), round(min(108000, max(7200, 10 * lento)))


def probar(diseno, objetivo, por_min, calentar=None, medir=None):
    """Prueba un diseño. Devuelve dict con ok, conseguido y un informe en texto para la IA."""
    try:
        ents = compilar(diseno)
        # Un objeto inexistente tumbaría el servidor, y uno no permitido sería hacer trampa.
        malos = [c[k] for c in diseno["capas"] if c["tipo"] == "cinta" for k in ("carril_norte", "carril_sur")
                 if c.get(k) and c[k] not in MATERIAS[objetivo]]
        if malos:
            raise DisenoInvalido(f"materia prima no disponible: {malos}; permitidas: {list(MATERIAS[objetivo])}. "
                "carril_norte y carril_sur son solo para material que entra de fuera; en una cinta que recibe lo que fabrican las máquinas van a null")
    except DisenoInvalido as e:
        return {"ok": False, "conseguido": 0, "informe": f"DISEÑO NO CONSTRUIDO: {e}"}
    v = ventana(diseno, objetivo, por_min)
    salen = {t["fluido"] for c in diseno["capas"] for t in c.get("tubos", []) if t["flujo"] == "output"}
    return simular(ents, objetivo, por_min, calentar or v[0], medir or v[1], salen)


def simular(ents, objetivo, por_min, calentar, medir, salen=()):
    """Construye esas entidades en Factorio y mide lo que sale. 'salen': fluidos que es normal que salgan."""
    r = Rcon(); t0 = time.time(); mio = None
    while True:
        if time.time() - t0 > 240:
            raise TimeoutError("el simulador lleva 4 minutos ocupado o sin terminar")
        if not mio:
            mio = uuid.uuid4().hex
            resp = r.llama("start", {"entities": ents, "warm": calentar, "measure": medir, "id": mio}).strip()
            if resp == "busy":            # otro programa está probando algo: se espera el turno
                mio = None; time.sleep(.3); continue
            if resp != "ok":
                return {"ok": False, "conseguido": 0, "informe": "DISEÑO NO CONSTRUIDO: " + resp}
        t = r.llama("report", {"id": mio})
        if not t.startswith("{"):
            raise RuntimeError("el simulador respondió: " + t[:300])
        inf = json.loads(t)
        if inf["done"]:
            break
        if inf.get("perdido"): mio = None   # alguien pisó la prueba: se repite
        time.sleep(.2)
    minutos = medir / 3600
    entregado = dict(inf["delivered"]) if inf["delivered"] else {}
    hecho = round(entregado.pop(objetivo, 0) / minutos, 1)
    sub = {k: round(entregado.pop(k) / minutos, 1) for k in list(entregado) if k in salen}      # otros fluidos de la misma receta
    lin = [f"Entregado en la salida: {hecho}/min de {objetivo} (objetivo {por_min}/min)."]
    if inf["errors"]:
        lin.append("Errores al construir: " + "; ".join(inf["errors"]))
    if entregado:
        lin.append("También sale por la salida, y no debería: " + ", ".join(f"{k} {v/minutos:.0f}/min" for k, v in entregado.items()))

    def pct(st):
        return ", ".join(f"{ESTADOS.get(k, k)} {100*v//inf['samples']}%" for k, v in sorted(st.items(), key=lambda z: -z[1]))
    lin.append("Máquinas:")
    for m in inf["machines"]:
        inv = ", ".join(f"{k} {v}" for k, v in m["inv"].items()) if m["inv"] else "nada"
        lin.append(f"- {m['id']}: {pct(m['st'])}; dentro: {inv}")
    lin.append("Insertadores:")
    for m in inf["inserters"]:
        lin.append(f"- {m['id']}: {pct(m['st'])}" + (f"; lleva {m['held']} en la mano" if m.get("held") else ""))
    lin.append("Cintas al final (carril norte | carril sur):")
    for k, v in sorted(inf["belts"].items()):
        lin.append(f"- {k}: " + " | ".join(", ".join(f"{a} {b}" for a, b in l.items()) if l else "vacío" for l in v))
    # Al medir a ratos se puede perder como mucho un objeto en cada extremo de la ventana.
    return {"subproductos": sub, "ok": hecho > 0 and hecho + (por_min * .01 if objetivo in salen else 1 / minutos) >= por_min and not entregado and not inf["errors"], "conseguido": hecho,
            "segundos": round(time.time() - t0, 1), "informe": "\n".join(lin)}
