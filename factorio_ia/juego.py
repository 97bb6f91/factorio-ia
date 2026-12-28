"""Arranca y para los dos Factorio: la copia de la partida y el simulador. Nunca escribe en las carpetas de la persona."""
import json, os, pathlib, shutil, socket, subprocess, sys, time
from . import config
from .config import DATOS, RAIZ, Falta
from .sandbox import Rcon

NUESTROS = ("companero-ia", "simulador-ia"); OFICIALES = ("base", "elevated-rails", "quality", "recycler", "space-age")
CARPETA = {"partida": DATOS / "partida", "simulador": DATOS / "simulador"}

def _copia(a, b):
    """Enlace si se puede (no gasta disco) y, si no, copia."""
    try: os.link(a, b)
    except OSError: shutil.copy2(a, b)

def _ini(c):
    c.mkdir(parents=True, exist_ok=True)
    (c / "config.ini").write_text(f"[path]\nread-data={(config.factorio() / 'data').as_posix()}\nwrite-data={c.as_posix()}\n[other]\ncheck-updates=false\n", encoding="utf-8")
    (c / "server.json").write_text(json.dumps({"name": "Compañero IA", "description": "", "tags": [], "max_players": 4, "visibility": {"public": False, "lan": False}, "require_user_verification": False,
        "auto_pause": False, "allow_commands": "true", "autosave_interval": 600, "autosave_slots": 1}), encoding="utf-8")

def _nuestros(d):
    """Pone nuestros mods al día con los del repositorio."""
    for n in NUESTROS:
        for v in d.glob(n + "_*"): shutil.rmtree(v)
        shutil.copytree(RAIZ / "mods" / n, d / f"{n}_{json.loads((RAIZ / 'mods' / n / 'info.json').read_text(encoding='utf-8'))['version']}")

def _mods(de):
    """Prepara las dos carpetas de mods. 'de': carpeta de mods de la persona, o None para jugar sin mods."""
    lista = {"base": True}
    if de:
        f = de / "mod-list.json"
        if f.exists(): lista.update({m["name"]: m["enabled"] for m in json.loads(f.read_text(encoding="utf-8"))["mods"]})
    else: lista.update({m: False for m in OFICIALES[1:] if (config.factorio() / "data" / m).exists()})
    almacen = CARPETA["partida"] / "mods"
    for q in CARPETA:
        d = CARPETA[q] / "mods"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
        if de:
            for p in sorted(de.iterdir()):
                n = p.name.rsplit("_", 1)[0]
                if not lista.get(n, False) and p.name != "mod-settings.dat" or n in NUESTROS: continue
                if p.is_dir() and (p / "info.json").exists(): shutil.copytree(p, d / p.name)
                elif p.name == "mod-settings.dat": shutil.copy2(p, d)
                elif p.suffix == ".zip": _copia(p if q == "partida" else almacen / p.name, d / p.name)
        _nuestros(d)
        (d / "mod-list.json").write_text(json.dumps({"mods": [{"name": n, "enabled": v} for n, v in {**lista, **{n: True for n in NUESTROS}}.items()]}, indent=1), encoding="utf-8")

def _factorio(q, *args, espera=300):
    """Ejecuta Factorio una vez y espera a que termine."""
    c = CARPETA[q]; r = subprocess.run([str(config.ejecutable()), "-c", str(c / "config.ini"), "--mod-directory", str(c / "mods"), *map(str, args)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=espera, cwd=c)
    return r.returncode, r.stdout + r.stderr

def busca_partida(nombre):
    p = pathlib.Path(nombre).expanduser()
    if p.suffix == ".zip" and p.exists(): return p
    d = config.usuario() / "saves"; p = d / (nombre + ("" if nombre.endswith(".zip") else ".zip"))
    if p.exists(): return p
    raise Falta(f"No existe la partida '{nombre}'. Tienes: " + (", ".join(sorted(x.stem for x in d.glob("*.zip"))) or "ninguna en " + str(d)))

def prepara(partida=None, sin_mods=False, semilla=None):
    """Deja lista una copia de la partida (o un mapa nuevo) y el simulador con los mismos mods."""
    para()
    for q in CARPETA: _ini(CARPETA[q])
    origen = busca_partida(partida) if partida else None
    m = None if sin_mods else config.usuario() / "mods"; _mods(m if m and m.exists() else None)
    s = CARPETA["partida"] / "saves"; s.mkdir(exist_ok=True); inicio = s / "inicio.zip"
    if origen and inicio.exists() and origen.samefile(inicio): pass      # ya es esa: borrarla para copiarla la perdería
    elif origen: inicio.unlink(missing_ok=True); shutil.copy2(origen, inicio)
    else: _crea("partida", inicio, *(("--map-gen-seed", semilla) if semilla else ()))
    (s / "actual.zip").unlink(missing_ok=True); _crea("simulador", CARPETA["simulador"] / "simulador.zip")

def _crea(q, f, *extra):
    f.unlink(missing_ok=True); cod, t = _factorio(q, "--create", f, *extra)
    if not f.exists(): raise Falta("Factorio no pudo crear el mapa:\n" + "\n".join(t.strip().splitlines()[-12:]))

def _pid(q): return CARPETA[q] / "pid.txt"

def vivo(q):
    try:
        with socket.create_connection(("127.0.0.1", config.puerto(q + "_rcon")), 1): return True
    except OSError: return False

def arranca(q, guardado=None):
    if vivo(q): raise Falta(f"El puerto {config.puerto(q + '_rcon')} ya está en uso. Para lo que haya con 'python ia.py parar' o cambia los puertos en config.toml.")
    c = CARPETA[q]; f = guardado or (c / "simulador.zip" if q == "simulador" else next((x for x in (c / "saves/actual.zip", c / "saves/inicio.zip") if x.exists()), None))
    if not f or not pathlib.Path(f).exists(): raise Falta("No hay ninguna partida preparada. Usa primero 'python ia.py jugar NOMBRE'.")
    _nuestros(c / "mods"); reg = open(c / "servidor.log", "w", encoding="utf-8")
    p = subprocess.Popen([str(config.ejecutable()), "-c", str(c / "config.ini"), "--mod-directory", str(c / "mods"), "--start-server", str(f), "--server-settings", str(c / "server.json"), "--bind", "127.0.0.1", "--port", str(config.puerto(q)),
                          "--rcon-bind", f"127.0.0.1:{config.puerto(q + '_rcon')}", "--rcon-password", config.clave_rcon()], stdin=subprocess.DEVNULL, stdout=reg, stderr=subprocess.STDOUT, cwd=c, creationflags=0x08000200 if sys.platform == "win32" else 0, start_new_session=sys.platform != "win32")
    _pid(q).write_text(str(p.pid)); t0 = time.time()
    while time.time() - t0 < 300:
        if p.poll() is not None: break
        if vivo(q):
            try:
                r = Rcon(config.puerto(q + "_rcon")); r.lua("rcon.print(1)")
                if r.lua("rcon.print(1)").strip() == "1": return p
            except (OSError, RuntimeError): pass
        time.sleep(.5)
    t = (c / "servidor.log").read_text(encoding="utf-8", errors="replace").strip().splitlines(); _mata(q)
    raise Falta(f"Factorio ({q}) no arrancó. Últimas líneas:\n" + "\n".join(t[-12:]))

def _mata(q):
    """Cierra solo el proceso que arrancamos nosotros, y solo si de verdad es Factorio."""
    f = _pid(q)
    if not f.exists(): return
    pid = f.read_text().strip()
    if sys.platform == "win32":
        r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="replace").stdout.lower()
        if "factorio" in r: subprocess.run(["taskkill", "/PID", pid, "/F"], capture_output=True)
    else:
        try:
            if "factorio" in subprocess.run(["ps", "-p", pid, "-o", "comm="], capture_output=True, text=True).stdout.lower(): os.kill(int(pid), 15)
        except (OSError, ValueError): pass
    f.unlink(missing_ok=True); t0 = time.time()
    while vivo(q) and time.time() - t0 < 20: time.sleep(.3)

def guarda(nombre="actual"):
    """Guarda la copia y espera a que el archivo esté completo."""
    f = CARPETA["partida"] / "saves" / f"{nombre}.zip"; antes = f.stat().st_mtime if f.exists() else 0
    Rcon(config.puerto("partida_rcon")).lua(f'game.server_save("{nombre}") rcon.print(1)'); t0 = time.time()
    while time.time() - t0 < 60:
        if f.exists() and f.stat().st_mtime > antes and not list(f.parent.glob("*.tmp*")):
            n = f.stat().st_size; time.sleep(.6)
            if f.stat().st_size == n: return f
        time.sleep(.3)
    raise RuntimeError("la copia no se guardó")

def para():
    for q in CARPETA: _mata(q)

def enciende():
    for q in CARPETA:
        if not vivo(q): arranca(q)

def ventana():
    """Abre el juego para mirar la copia mientras la IA juega."""
    c = DATOS / "ventana"; _ini(c)
    return subprocess.Popen([str(config.ejecutable()), "-c", str(c / "config.ini"), "--mod-directory", str(CARPETA["partida"] / "mods"), "--mp-connect", f"127.0.0.1:{config.puerto('partida')}"], env={**os.environ, "SteamAppId": "427520", "SteamGameId": "427520"}, cwd=c)
