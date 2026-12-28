"""Compañero IA de Factorio. Ayuda: python ia.py"""
import argparse, json, sys, time
if sys.version_info < (3, 11): sys.exit("Hace falta Python 3.11 o más nuevo.")
for s in (sys.stdout, sys.stderr): s.reconfigure(encoding="utf-8", errors="replace")
from factorio_ia import config, juego

def jugar(a):
    if a.comando == "jugar":
        if not a.partida and not a.nueva: raise config.Falta("Di qué partida quieres (python ia.py jugar \"mi partida\") o empieza una nueva (python ia.py jugar --nueva).")
        print("Preparando la copia y el simulador (la primera vez tarda)...", flush=True); juego.prepara(a.partida, a.sin_mods, a.semilla)
    from factorio_ia.modelo import Modelo
    M = Modelo() if a.turnos else None; juego.enciende(); from factorio_ia.jugador import Partida; J = Partida()
    if not a.turnos: print(J.estado()); return
    from factorio_ia.bucle import juega
    nombre = a.registro or time.strftime("partida-%Y%m%d-%H%M")
    try: juega(J, M, a.turnos, nombre, lambda t: print(t, flush=True))
    except KeyboardInterrupt: print("Parado por ti.")
    finally: J.pausa(); juego.guarda(nombre); print("Copia guardada en", juego.guarda())

def main():
    p = argparse.ArgumentParser(prog="ia.py", description="Un modelo de IA juega contigo a Factorio, siempre sobre una copia de tu partida."); s = p.add_subparsers(dest="comando", metavar="COMANDO")
    for n, h in (("jugar", "copia una partida tuya (o crea una nueva) y deja que la IA juegue"), ("seguir", "la IA sigue donde lo dejó")):
        q = s.add_parser(n, help=h); q.add_argument("--turnos", type=int, default=40, help="cuántas acciones hace (0: solo preparar y enseñar el estado)"); q.add_argument("--registro", help="nombre del archivo de resultados")
        if n == "jugar": q.add_argument("partida", nargs="?", help="nombre de tu partida guardada"); q.add_argument("--nueva", action="store_true", help="mapa nuevo"); q.add_argument("--sin-mods", action="store_true", help="solo el juego base"); q.add_argument("--semilla", help="semilla del mapa nuevo")
    for n, h in (("estado", "enseña lo que ve la IA"), ("ver", "abre el juego para mirar la copia"), ("guardar", "guarda la copia"), ("encender", "arranca la copia y el simulador"), ("avisos", "enseña las sospechas del modelo y las veces que hubo que cortarlo"), ("parar", "los cierra"), ("modelo", "arranca llama.cpp y enseña en directo lo que piensa"), ("mcp", "servidor MCP para usarlo desde otro programa"), ("probar", "pasa todas las pruebas")):
        q = s.add_parser(n, help=h)
        if n == "mcp": q.add_argument("--config", action="store_true", help="enseña lo que hay que pegar en el programa que lo use")
        if n == "probar": q.add_argument("--rapido", action="store_true", help="solo las que no abren Factorio")
    a = p.parse_args(); c = a.comando
    try:
        if not c: p.print_help()
        elif c in ("jugar", "seguir"): jugar(a)
        elif c == "encender": juego.enciende(); print("Encendido.")
        elif c == "parar": juego.para(); print("Parado.")
        elif c == "avisos":
            from factorio_ia.herramientas import resumen_avisos; print(resumen_avisos())
        elif c == "guardar": print("Guardada en", juego.guarda())
        elif c == "ver": juego.enciende(); juego.ventana(); print("Abriendo Factorio...")
        elif c == "estado":
            juego.enciende(); from factorio_ia.jugador import Partida; print(Partida().estado())
        elif c == "modelo":
            from factorio_ia import vivo; vivo.arranca()
        elif c == "mcp":
            if a.config: print(json.dumps({"mcpServers": {"factorio": {"command": sys.executable, "args": [str(config.RAIZ / "ia.py"), "mcp"]}}}, indent=2, ensure_ascii=False))
            else: from factorio_ia import mcp; mcp.sirve()
        elif c == "probar":
            from pruebas import todas; sys.exit(todas.pasa(a.rapido))
    except config.Falta as e: print("\n" + str(e), file=sys.stderr); sys.exit(2)

if __name__ == "__main__": main()
