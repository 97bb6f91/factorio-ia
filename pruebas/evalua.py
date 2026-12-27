"""¿Mejora la base lo que hizo la IA? Compara su partida con la misma partida sin tocar durante el mismo tiempo de juego.

Regla, fijada antes de jugar:
- Las dos parten del mismo guardado y llegan al mismo instante. Después corren 20 minutos más sin que nadie toque nada: esa es la ventana que se mide.
- 'Trabajo' son minutos de laboratorio normal gastados en investigar. 'Frascos' son los que gastan los laboratorios.
- Mejora si en la ventana el trabajo es al menos un 5 % mayor que el de la partida sin tocar, o si gasta una ciencia que antes no llegaba: ni la gasta la otra ni la había ya en los laboratorios al empezar.
- Si la partida sin tocar se queda sin cola de investigación, su ventana valdría cero y ganar sería gratis: se compara con su mejor tramo de 20 minutos.

Uso: python -m pruebas.evalua NOMBRE   (necesita datos/partida/saves/NOMBRE.zip e inicio.zip)"""
import json, sys
from factorio_ia import juego
from factorio_ia.config import RESULTADOS

VENTANA = 20
def _parte(a, b): return {"minutos": round((b["tick"] - a["tick"]) / 3600, 1), "trabajo": round(b["trabajo"] - a["trabajo"], 1), "frascos": {k.replace("-science-pack", ""): round(v - (a["frascos"] or {}).get(k, 0)) for k, v in (b["frascos"] or {}).items() if v - (a["frascos"] or {}).get(k, 0) >= 5}}
def _por_min(p): return p["trabajo"] / p["minutos"] if p["minutos"] else 0

def evalua(nombre, di=print):
    from factorio_ia.jugador import ESTADO, Partida
    S = juego.CARPETA["partida"] / "saves"; juego.para(); juego.arranca("simulador")
    juego.arranca("partida", S / "inicio.zip"); J = Partida(); ini = J.W.mod("medida"); ya = {k for k in (J.W.J(ESTADO).get("packs") or {})}; juego._mata("partida")
    juego.arranca("partida", S / f"{nombre}.zip"); J = Partida(); fin = J.W.mod("medida"); J.corre(VENTANA); fin2 = J.W.mod("medida"); fallos = J.fallos(); juego._mata("partida")
    # la misma partida sin tocar, por tramos
    juego.arranca("partida", S / "inicio.zip"); J = Partida(); tramos = []; a = ini
    while (falta := (fin["tick"] - a["tick"]) / 3600) > .5: J.corre(min(VENTANA, falta)); b = J.W.mod("medida"); tramos.append(_parte(a, b)); a = b
    J.corre(VENTANA); c = J.W.mod("medida"); juego.para()
    ia, sola = _parte(fin, fin2), _parte(a, c); ref = max([sola, *[t for t in tramos if t["minutos"] >= 10]], key=_por_min); otras = set(sola["frascos"]).union(*(t["frascos"] for t in tramos))
    r = {"nombre": nombre, "durante": {"ia": _parte(ini, fin), "sin_tocar": _parte(ini, a)}, "ventana": {"ia": ia, "sin_tocar": sola, "mejor_tramo_sin_tocar": ref}, "ciencia_nueva": sorted(set(ia["frascos"]) - otras - ya), "sin_funcionar": fallos}
    r["mejora"] = _por_min(ia) >= 1.05 * _por_min(ref) or bool(r["ciencia_nueva"]); r["cambio"] = f"{100 * (_por_min(ia) / _por_min(ref) - 1):+.0f}%" if _por_min(ref) else "antes no investigaba"
    RESULTADOS.mkdir(exist_ok=True); (RESULTADOS / f"{nombre}-evaluacion.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8"); di(json.dumps(r, ensure_ascii=False, indent=1)); return r

if __name__ == "__main__": evalua(sys.argv[1])
