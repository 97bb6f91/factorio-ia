"""Todas las pruebas, con 'python ia.py probar'. Usan su propia carpeta y sus propios puertos: no tocan la partida que tengas en marcha, ni gastan modelo."""
import os, subprocess, sys, time

def pasa(rapido=False):
    """Abre otro proceso con su carpeta y sus puertos ya puestos, para que nada apunte a la partida de verdad."""
    from factorio_ia import config
    B = config.RAIZ / "datos" / "pruebas"; e = {**os.environ, "FACTORIO_IA_DATOS": str(B), "FACTORIO_IA_RESULTADOS": str(B / "resultados"), "PYTHONIOENCODING": "utf-8", **{f"FACTORIO_IA_PUERTO_{k}": v for k, v in (("PARTIDA", "34320"), ("PARTIDA_RCON", "27320"), ("SIMULADOR", "34321"), ("SIMULADOR_RCON", "27321"))}}
    return subprocess.run([sys.executable, "-m", "pruebas.todas", *(["--rapido"] if rapido else [])], cwd=config.RAIZ, env=e).returncode

def _pasa(rapido):
    from factorio_ia import config
    assert config.DATOS.name == "pruebas"; fallos, n, t0 = [], [0], time.time()
    def mira(q, bien, det=""):
        n[0] += 1
        if not bien: fallos.append(q); print(f"   MAL  {q}: {str(det)[:700]}", flush=True)
    def parte(t): print(f"[{time.time() - t0:.0f}s] {t}", flush=True)
    from . import sin_juego
    parte("Sin juego: configuración, modelo, MCP, repositorio"); sin_juego.pasa(mira); from . import auditoria, trenes; trenes.planos(mira); auditoria.sin_juego(mira)
    if not rapido:
        from factorio_ia import juego
        try:
            parte("Preparando una partida nueva sin mods"); juego.prepara(None, True, "4242"); juego.enciende()
            parte("Herramientas de diseño: entradas raras, planes imposibles y todos los objetos"); from . import herramientas
            for modo in ("rapidas", "juego"): k, f = herramientas.pasa(modo); n[0] += k; fallos += f
            parte("Partida nueva: de las manos vacías a la ciencia automática"); from factorio_ia.jugador import Partida; from . import partida_nueva, cliente_mcp
            partida_nueva.pasa(Partida(), mira); parte("Servidor MCP con un cliente de prueba"); cliente_mcp.pasa(mira, lambda t: print("      " + t, flush=True))
            for t, f in (("Trenes: una línea entera", trenes.linea), ("Trenes: tres líneas en una red", trenes.red), ("Trenes: dos minas en una línea", trenes.dos), ("Fallos de la auditoría", auditoria.con_juego)):
                parte(t); juego.para(); juego.prepara(None, True, "4242"); juego.enciende(); f(Partida(), mira)
        except Exception as e: import traceback; traceback.print_exc(); mira(f"prueba interrumpida: {type(e).__name__}", False, e)
        finally: juego.para()
    print(f"{n[0] - len(fallos)} de {n[0]} pruebas bien en {time.time() - t0:.0f} s." + (f" FALLAN: {fallos}" if fallos else " Todo pasa.")); return bool(fallos)

if __name__ == "__main__": sys.exit(_pasa("--rapido" in sys.argv))
