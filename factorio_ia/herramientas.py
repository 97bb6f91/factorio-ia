"""Las herramientas que ve la IA, con la entrada comprobada: pase lo que pase devuelven un texto que ayuda, nunca una excepción."""
import json, time, traceback
from .acciones import ACCIONES, OPCIONALES
from .config import RESULTADOS
from .colocador import coloca, coloca_parte
from .consulta import Consulta
from .reparto import reparte, texto
from .unir import une

CAMPOS = {"search": ("text",), "requirements": ("item", "per_min"), "build": ("steps",), "answer": ("text",), "report_issue": ("problem", "evidence")}
AVISOS = RESULTADOS / "avisos.jsonl"
FORMA = {"search": '{"action":"search","text":"name"}', "requirements": '{"action":"requirements","item":"name","per_min":60,"available":["item"]}',
         "build": '{"action":"build","steps":[{"make":"item","machine":"machine","count":1,"inputs":["item"]}]}', "answer": '{"action":"answer","text":"..."}',
         "report_issue": '{"action":"report_issue","problem":"what is wrong with the tools","evidence":"the results that show it"}'}

def guarda_sospecha(partida, turno, frases, jugadas, tipo=None):
    """Un aviso que el modelo pensó pero no mandó (o mandó sin contar qué pasó antes). No le gasta ninguna acción."""
    AVISOS.parent.mkdir(exist_ok=True); u = jugadas[-1]
    with open(AVISOS, "a", encoding="utf-8") as f: f.write(json.dumps({"cuando": time.strftime("%Y-%m-%d %H:%M:%S"), "tipo": tipo or ("reporte" if u["accion"].get("action") == "report_issue" else "sospecha"), "partida": partida, "turno": turno, "frases": frases, "pensado": (u.get("pensado") or "")[-6000:] if tipo else "",
        "historia": [{"accion": x["accion"], "resultado": x["resultado"][:6000]} for x in jugadas[-6:]]}, ensure_ascii=False, default=str) + "\n")

def resumen_avisos(cuantos=15):
    """Lo apuntado en avisos.jsonl, para repasarlo: cuántos hay de cada tipo y los últimos."""
    if not AVISOS.exists(): return "No hay avisos."
    A = [json.loads(l) for l in AVISOS.read_text(encoding="utf-8").splitlines() if l.strip()]; T = {}
    for a in A: T[a.get("tipo") or "reporte"] = T.get(a.get("tipo") or "reporte", 0) + 1
    l = [f"{len(A)} avisos en {AVISOS}: " + ", ".join(f"{n} {t}" for t, n in T.items())]
    for a in A[-cuantos:]:
        h = a.get("historia") or []; l.append(f"{a['cuando']}  {a.get('tipo') or 'reporte'}  {a.get('partida', '')} turno {a.get('turno', '?')}: " + (" | ".join(a.get("frases") or []) or str(a.get("problema", "")))[:220] + (f"\n      tras {json.dumps(h[-1]['accion'], ensure_ascii=False)[:160]}" if h else ""))
    return "\n".join(l)

def accion(m):
    """La orden del modelo. Algunos la escriben al final del pensamiento y dejan la respuesta vacía: vale igual."""
    for txt, final in ((m.get("content") or "", False), (m.get("reasoning_content") or "", True)):
        ult, i, dec = None, txt.find("{"), json.JSONDecoder()
        while i >= 0:
            try: x, fin = dec.raw_decode(txt, i)
            except (ValueError, RecursionError): i = txt.find("{", i + 1); continue
            if isinstance(x, dict) and isinstance(x.get("action"), str) and x["action"] in ACCIONES and set(ACCIONES[x["action"]][0]) - set(OPCIONALES.get(x["action"], ())) <= set(x): ult = x
            if final and ult is x and txt[fin:].strip(" \n\t`.*\"'"): ult = None      # en el pensamiento solo cuenta la orden con la que acaba: lo de antes son ideas, a veces descartadas
            i = txt.find("{", fin)
        if ult: return ult
    return None

class Herramientas:
    """pedido = (objeto, por minuto, lo que entra de fuera). Sin pedido, vale el último 'requirements' que hizo la IA."""
    def __init__(self, consulta, pedido=None, limite=15):
        self.cintas = consulta.cintas      # la partida la cambia por las que además se pueden pagar
        self.C, self.pedido, self.limite, self.fallidos, self.hecho, self.avisado, self.repes = consulta, pedido, limite, {}, False, False, 0; self.historia = []; self.pide = self.ultimo = self.union = self.cerca = self.orden_cerca = None; self.pedidos = {}; self.lista, self.hechas, self.disenos = [], set(), {}      # fábricas de un pedido grande y cuáles están ya

    def ejecuta(self, a):
        """Devuelve (texto para la IA, resultado de construir o None)."""
        try:
            r = self._ejecuta(a); self.historia.append({"accion": a, "resultado": r[0]}); return r
        except Exception as e:
            RESULTADOS.mkdir(exist_ok=True)
            with open(RESULTADOS / "errores.log", "a", encoding="utf-8") as f: f.write(f"{time.ctime()} {json.dumps(a, ensure_ascii=False, default=str)}\n{traceback.format_exc()}\n")
            return f"TOOL ERROR, not your fault ({type(e).__name__}). Try again or do it in another way.", None

    def _ejecuta(self, a):
        q = a.get("action") if isinstance(a, dict) else None
        if not isinstance(q, str) or q not in CAMPOS: return "That is not a valid action. Send one of: " + " | ".join(FORMA.values()), None
        falta = [c for c in CAMPOS[q] if a.get(c) in (None, "", [])]
        if falta: return f"{q} needs {' and '.join(falta)}. Format: {FORMA[q]}", None
        if q == "search": return "; ".join(self.C.busca(a["text"])) or "Nothing found. Search only the name of the item, in Spanish or English, without quantities.", None
        if q == "requirements":
            cad = {}; t = self.C.requisitos(a["item"], a["per_min"], a.get("available"), cad); i = self.C.id(a["item"])
            if cad:
                parte = lambda cintas: reparte(cad["orden"], cad["pide"], cad["entra"], lambda x: self.C.maquina(self.C.receta(x))[0], self.C.d["fluidos"], self.C.ajustes(), cintas); hay = self.cintas(); F, no = parte(hay); t += texto(F, no, cad["orden"])
                if (sin := [c for c in self.C.cintas() if c not in hay]) and texto(*parte(self.C.cintas()), cad["orden"]) != texto(F, no, cad["orden"]): t += f"\nThis split does without {' and '.join(sin)}: there is too little in stock and it cannot be made by hand, only in a factory. With it the factories could be bigger."
                if not any(f["sale"] == i for f in self.lista[:-1]): self.lista, self.hechas, self.disenos, self.cerca = (F if len(F) > 1 else []), set(), {}, None      # preguntar por una de las partes no borra la lista
            if i and "From the final product down" in t:
                self.pide = (i, float(a["per_min"]), cad["base"])       # lo que el propio texto dice que viene de fuera, carbón incluido
                self.pedidos.pop(i, None); self.pedidos[i] = self.pide
            return t, None
        if q == "report_issue":
            # Se guarda con lo último que pasó de verdad, para poder repetirlo sin fiarse solo de lo que cuenta la IA.
            AVISOS.parent.mkdir(exist_ok=True)
            with open(AVISOS, "a", encoding="utf-8") as f: f.write(json.dumps({"cuando": time.strftime("%Y-%m-%d %H:%M:%S"), "problema": a["problem"], "pruebas": a["evidence"], "pedido": self.pedido or self.pide, "historia": self.historia[-8:]}, ensure_ascii=False, default=str) + "\n")
            self.avisado = True
            return "REPORT SAVED for the developer. Do not build this order again. Now send \"answer\": tell the user honestly what happened.", None
        if q == "answer":
            # Que no diga "hecho" sin haber construido nada. Se avisa una vez; si insiste, se acepta.
            if self.hecho or self.avisado or not (self.pedido or self.fallidos or self.hechas): return "", None
            self.avisado = True
            if self.hechas: return f"NOT FINISHED: {len(self.hechas)} of {len(self.lista)} factories are built. {self._toca()} If the rest really cannot be built, send \"answer\" again and say honestly which ones are missing.", None
            return "NOTHING IS BUILT YET, so the user has not received this message. Fix the plan and send \"build\". If it really cannot be built, send \"answer\" again and say so honestly.", None
        return self._construye(a["steps"], a.get("near"))

    def _une(self):
        """Con todas las fábricas hechas, el código las une y prueba el conjunto. Se cuenta tal cual, salga bien o mal."""
        self.union = None; fin = self.lista[-1]; solas = f" All {len(self.lista)} factories work, each one tested on its own, but they are NOT joined to each other: "
        if (k := [f["sale"] for f in self.lista if f["copias"] > 1]): return solas + f"{', '.join(k)} needs several equal factories and the program cannot join those yet. Tell the user."
        self.union = u = une([{"sale": f["sale"], "diseno": self.disenos[f["sale"]]} for f in self.lista], fin["sale"], fin["por_min"])
        if not u["ents"]: return solas + "the program found no path for the belts and pipes between them. Tell the user."
        if not u["ok"]: return solas + f"the program joined them, but together they deliver only {u['conseguido']:g}/min of {fin['sale']} instead of {fin['por_min']:g}. Tell the user."
        sobra = f" Unused by-products were drained in the test and need storage: {', '.join(f'{v:g}/min {k}' for k, v in u['subproductos'].items())}." + (" For advanced-oil-processing without stalling, use the refinery action." if {"heavy-oil", "light-oil", "petroleum-gas"} & set(u["subproductos"]) else "") if u.get("subproductos") else ""
        return f" The program JOINED the {len(self.lista)} factories with belts and pipes and tested them together in the simulator, fed only with {', '.join(sorted(u['crudos']))}: {u['conseguido']:g}/min of {fin['sale']}, in {u['ancho']}x{u['alto']} tiles.{sobra}"

    def _toca(self):
        f = next(f for f in self.lista if f["sale"] not in self.hechas)
        return f"Next factory: {f['por_min']:.4g}/min {f['sale']}, making {' + '.join(f['hace'])}; from outside: {', '.join(f['entra'])}."

    def _construye(self, pasos, cerca=None):
        ped = self.pedido or self.pide
        if not self.pedido and isinstance(pasos, list):
            hace = {self.C.id(s["make"]) for s in pasos if isinstance(s, dict) and s.get("make")}
            f = next((f for f in reversed(self.lista) if f["sale"] in hace), None)      # de las fábricas de la lista, la que hace el producto más avanzado de este plan
            if f: ped = (f["sale"], f["por_min"], f["entra"])
            elif ped and ped[0] not in hace: ped = next((p for i, p in reversed(self.pedidos.items()) if i in hace), ped)      # el plan es de algo que preguntó antes de lo último
        if not ped: return "Call requirements first, so I know which item, how many per minute and what is already available.", None
        parte = not self.pedido and any(f["sale"] == ped[0] for f in self.lista)
        orden = (self.lista[-1]["sale"], self.lista[-1]["por_min"]) if parte else ped[:2]
        if cerca is not None or orden != self.orden_cerca: self.cerca, self.orden_cerca = cerca, orden
        pasos = [pasos] if isinstance(pasos, dict) else pasos; st, notas, malos = [], [], []
        for i, s in enumerate(pasos if isinstance(pasos, list) else [], 1):
            if not isinstance(s, dict) or not s.get("make") or not s.get("machine"): return f"Step {i} needs \"make\" and \"machine\". Format: {FORMA['build']}", None
            ent = s.get("inputs"); ent = [ent] if isinstance(ent, str) else ent if isinstance(ent, list) else None
            n, a = self.C.lee(s["make"]); m, b = self.C.lee(s["machine"], True); r = [self.C.lee(x) for x in ent or []]
            for t, ok in ((a, n in self.C.items), (b, m in self.C.d["maquinas"]), *((y, x in self.C.items) for x, y in r)):
                if t: (notas if ok else malos).append(t if ok else f"step {i}: {t}")
            st.append({"make": n, "machine": m, "count": s.get("count", 1), **({"inputs": [x for x, _ in r]} if ent else {})})
        nota = (" " + " ".join(dict.fromkeys(notas))) if notas else ""
        if malos: return "NOT BUILT: " + " ".join(dict.fromkeys(malos)) + nota, None
        o, n, mat = ped; clave = json.dumps([st, o, n, sorted(mat or [])], sort_keys=True)      # el mismo plan para otro pedido no es el mismo intento
        if clave in self.fallidos:
            self.repes += 1
            if self.repes > 1: return "NOT BUILT: the same failed plan again. Stop building and send \"answer\": tell the user honestly what cannot be built and why. Reason: " + self.fallidos[clave], None
            return "NOT BUILT: this is exactly the same plan as before, so it fails for the same reason. Change it. " + self.fallidos[clave], None
        r, _ = coloca_parte({"steps": st}, o, n, mat, self.limite, self.C.ajustes(), self.cintas(), o == self.lista[-1]["sale"]) if parte else coloca({"steps": st}, o, n, mat, self.limite, self.C.ajustes(), self.cintas())
        if parte and r["ok"]: nota += " The program may add a few spare machines so that the joined factories keep the rate."
        nota += (" Note: " + "; ".join(r["avisos"]) + ".") if r.get("avisos") else ""
        if r["ok"]:
            self.ultimo, self.ultimo_pedido = r, (o, n)
            if self.lista and any(f["sale"] == o for f in self.lista):
                self.hechas.add(o); self.disenos[o] = r["diseno"]; self.fallidos = {}; f = next(f for f in self.lista if f["sale"] == o)
                if len(self.hechas) < len(self.lista):
                    return (f"FACTORY DONE ({len(self.hechas)} of {len(self.lista)}): it can deliver {r['conseguido']:g}/min of {o}, and {n:g}/min were needed" + (f"; the user needs {f['copias']} equal ones, no need to build it again" if f["copias"] > 1 else "") + f".{nota} {self._toca()} Send \"build\" for it."), r
            self.hecho = True
            junto = self._une() if len(self.hechas) > 1 else ""
            return (f"ORDER COMPLETE. The factory is built and works: it can deliver {r['conseguido']:g}/min of {o}, and {n:g}/min were asked. Extra capacity is good: machines pause when the belt or pipe is full, so there is nothing to fix."
                    f"{nota}{junto} Now send \"answer\": one or two sentences in Spanish."), r
        self.fallidos[clave] = r["informe"].split("\n")[0][:700]
        return "NOT BUILT: " + self.fallidos[clave].rstrip(".") + "." + nota, r
