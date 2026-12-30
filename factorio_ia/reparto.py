"""Reparte una cadena de producción en fábricas que el colocador sabe construir, comprobando cada una antes de proponerla."""
import math, time
from . import colocador as K
from .sandbox import MAQUINAS

def _porque_no(i):
    """Por qué 'build' no puede hacer un objeto ('' si puede)."""
    r = K.receta(i)
    if not r: return "no machine"
    if len(r["out"]) + bool(r["fout"]) > 1 or not [m for m in r["maq"] if m in MAQUINAS]: return "no machine"
    return "too many ingredients" if len(r["in"]) > 6 else ""

def reparte(orden, pide, entra, maquina, fluidos, ajustes=(), cintas=("transport-belt",), tope=6):
    """orden: lo que hay que fabricar, de lo básico al producto final. pide: cuánto por minuto. entra: ingredientes de cada cosa. maquina(objeto) -> máquina.
    Devuelve (fábricas en orden de construcción [{sale, por_min, copias, hace, entra}], {objeto: por qué no se puede})."""
    fin, no = time.time() + tope, {i: p for i in orden if (p := _porque_no(i))}
    entra = {i: set(entra[i]) for i in orden}; usan = {i: {j for j in orden if i in entra[j]} for i in orden}
    def cabe(dentro, sale, q):
        S = []
        for i in dentro:
            r, m = K.receta(i), maquina(i); S.append({"make": i, "machine": m, "count": 1, "max": 60 / r["s"] * K.VEL[m] * {**r["out"], **r["fout"]}[i]})
        ritmo = {sale: q}                       # lo que tiene que hacer cada paso dentro de esta fábrica
        for i in sorted(dentro, key=orden.index, reverse=True):
            for g in entra[i] & set(dentro): ritmo[g] = ritmo.get(g, 0) + ritmo[i] * K.receta(i)["in"][g] / {**K.receta(i)["out"], **K.receta(i)["fout"]}[i]
        for s in S: s["count"] = max(1, math.ceil(ritmo[s["make"]] / s.pop("max") - 1e-6))
        fuera = {g for i in dentro for g in entra[i]} - set(dentro)
        return K.coloca({"steps": S}, sale, q, sorted(fuera | {"coal"}), min(1, max(.2, fin - time.time())), ajustes, cintas, True)[0]["ok"]
    fabricas, pend, vistos = [], [orden[-1]], set()
    while pend:
        o = pend.pop(0)
        if o in vistos: continue
        vistos.add(o); dentro = [o]
        if o not in no:
            copias = next((k for k in (1, 2, 3, 4, 6, 8, 12, 20, 30, 50, 100) if cabe([o], o, pide[o] / k)), None)
            if not copias: no[o] = "too much for one factory"
            else:
                probados = set()
                while len(dentro) < 7 and time.time() < fin:
                    # Un ingrediente se hace aquí mismo solo si no lo necesita nadie más.
                    g = next((g for g in reversed(orden) if g not in probados | set(dentro) | set(no) | set(fluidos) and usan[g] and usan[g] <= set(dentro)), None)
                    if not g: break
                    probados.add(g)
                    if cabe(dentro + [g], o, pide[o] / copias): dentro.append(g); vistos.add(g)
                fabricas.append({"sale": o, "por_min": pide[o] / copias, "copias": copias, "hace": dentro, "entra": sorted({g for i in dentro for g in entra[i]} - set(dentro) | ({"coal"} if any(maquina(i) in ("stone-furnace", "steel-furnace") for i in dentro) else set()))})
        pend += [g for g in reversed(orden) if any(g in entra[i] for i in dentro) and g not in vistos]
    return sorted(fabricas, key=lambda f: orden.index(f["sale"])), no

def texto(fabricas, no, total):
    """Lo mismo, contado a la IA."""
    if len(fabricas) == 1 and fabricas[0]["copias"] == 1 and not no: return "\nBUILD: all of it fits in one factory."
    s = "\nBUILD: this does not fit in one factory" + (" (the rate is not the problem: it has too many different parts to lay them all out together)" if fabricas and not no and all(f["copias"] == 1 for f in fabricas) else "") + "."
    if fabricas:
        s += " Split already checked, build in this order (for each one: requirements with its item and rate, with what comes from outside in \"available\", and then build):"
        for k, f in enumerate(fabricas, 1):
            s += f"\n {k}. {f['por_min']:.4g}/min {f['sale']}" + (f" x{f['copias']} equal factories" if f["copias"] > 1 else "") + (f", making {' and '.join(f['hace'][1:])} inside" if f["hace"][1:] else "") + f"; from outside: {', '.join(f['entra']) or 'nothing'}"
    causa = {"no machine": "build cannot use their machine yet", "too many ingredients": "too many ingredients for one machine, make it by hand", "too much for one factory": "the rate is too high"}
    for c in causa:
        if (l := [i for i in total if no.get(i) == c]): s += f"\n The user has to make {', '.join(reversed(l))}: {causa[c]}."
    return s + "\nIf the user only asked a question, do not build: send \"answer\" with this information."
