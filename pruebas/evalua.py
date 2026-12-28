"""¿Mejora la base lo que hizo la IA? Compara su partida con la misma partida sin tocar durante el mismo tiempo de juego.

Regla, fijada antes de jugar:
- Las dos parten del mismo guardado y llegan al mismo instante. Después corren 20 minutos más sin que nadie toque nada: esa es la ventana que se mide.
- 'Trabajo' son minutos de laboratorio normal gastados en investigar. 'Frascos' son los que gastan los laboratorios.
- Mejora si en la ventana el trabajo es al menos un 5 % mayor que el de la partida sin tocar, o si gasta una ciencia que antes no llegaba: ni la gasta la otra (en todo el tiempo observado, por poco que sea) ni la había ya en los laboratorios al empezar.
- No investigar nada nunca es una mejora, aunque la otra tampoco investigue.
- Si la partida sin tocar se queda sin cola de investigación, su ventana valdría cero y ganar sería gratis: se compara con su mejor tramo de 20 minutos.

Uso: python -m pruebas.evalua NOMBRE   (necesita datos/partida/saves/NOMBRE.zip e inicio.zip)"""
import json, sys
from factorio_ia import juego
from factorio_ia.config import RESULTADOS

VENTANA = 20
def _parte(a, b): return {"minutos": round((b["tick"] - a["tick"]) / 3600, 1), "trabajo": round(b["trabajo"] - a["trabajo"], 1), "frascos": {k.replace("-science-pack", ""): round(v - (a["frascos"] or {}).get(k, 0)) for k, v in (b["frascos"] or {}).items() if v - (a["frascos"] or {}).get(k, 0) >= 5}}
def _por_min(p): return p["trabajo"] / p["minutos"] if p["minutos"] else 0

def compara(ini, fin, fin2, marcas, ya):
    """La regla, aplicada a las medidas. ini, fin, fin2: la partida de la IA al empezar, al acabar y tras la ventana. marcas: las medidas seguidas de la partida sin tocar, desde ini; la última cierra su ventana. ya: ciencias que había en los laboratorios."""
    tramos = [_parte(a, b) for a, b in zip(marcas, marcas[1:])]; sola = tramos.pop(); ia = _parte(fin, fin2)
    ref = max([sola, *[t for t in tramos if t["minutos"] >= VENTANA - .5]], key=_por_min)      # solo tramos enteros: uno corto puede ser una racha
    a, b = marcas[0]["frascos"] or {}, marcas[-1]["frascos"] or {}; otras = {k.replace("-science-pack", "") for k, v in b.items() if v > a.get(k, 0)}
    r = {"durante": {"ia": _parte(ini, fin), "sin_tocar": _parte(ini, marcas[-2])}, "ventana": {"ia": ia, "sin_tocar": sola, "mejor_tramo_sin_tocar": ref}, "ciencia_nueva": sorted(set(ia["frascos"]) - otras - ya)}
    r["mejora"] = 0 < _por_min(ia) >= 1.05 * _por_min(ref) or bool(r["ciencia_nueva"]); r["cambio"] = f"{100 * (_por_min(ia) / _por_min(ref) - 1):+.0f}%" if _por_min(ref) else "antes no investigaba"
    return r

def evalua(nombre, di=print):
    from factorio_ia.jugador import ESTADO, Partida
    S = juego.CARPETA["partida"] / "saves"; juego.para(); juego.arranca("simulador")
    juego.arranca("partida", S / "inicio.zip"); J = Partida(); ini = J.W.mod("medida"); ya = {k for k in (J.W.J(ESTADO).get("packs") or {})}; juego._mata("partida")
    juego.arranca("partida", S / f"{nombre}.zip"); J = Partida(); fin = J.W.mod("medida"); J.corre(VENTANA); fin2 = J.W.mod("medida"); fallos = J.fallos(); juego._mata("partida")
    # la misma partida sin tocar, por tramos
    juego.arranca("partida", S / "inicio.zip"); J = Partida(); marcas = [ini]
    while (falta := (fin["tick"] - marcas[-1]["tick"]) / 3600) > .5: J.corre(min(VENTANA, falta)); marcas.append(J.W.mod("medida"))
    J.corre(VENTANA); marcas.append(J.W.mod("medida")); juego.para()
    r = {"nombre": nombre, **compara(ini, fin, fin2, marcas, ya), "sin_funcionar": fallos}
    RESULTADOS.mkdir(exist_ok=True); (RESULTADOS / f"{nombre}-evaluacion.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8"); di(json.dumps(r, ensure_ascii=False, indent=1)); return r

if __name__ == "__main__": evalua(sys.argv[1])
