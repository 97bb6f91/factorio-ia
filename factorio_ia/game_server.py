"""Starts and stops both Factorio instances: the save copy and the simulator. Never writes to user folders."""
import json, os, pathlib, shutil, socket, subprocess, sys, time
from . import config
from .config import DATA_DIR, ROOT_DIR, MissingAmount
from .sandbox import Rcon

OUR_MODS = ("companero-ia", "simulador-ia"); OFFICIAL_MODS = ("base", "elevated-rails", "quality", "recycler", "space-age")
FOLDER = {"game": DATA_DIR / "game", "simulator": DATA_DIR / "simulator"}

def _copy_file(a, b):
    """Link when possible to save disk space, otherwise copy."""
    try: os.link(a, b)
    except OSError: shutil.copy2(a, b)

def _ini(c):
    c.mkdir(parents=True, exist_ok=True)
    (c / "config.ini").write_text(f"[path]\nread-data={(config.factorio() / 'data').as_posix()}\nwrite-data={c.as_posix()}\n[other]\ncheck-updates=false\n", encoding="utf-8")
    (c / "server.json").write_text(json.dumps({"name": "AI Companion", "description": "", "tags": [], "max_players": 4, "visibility": {"public": False, "lan": False}, "require_user_verification": False,
        "auto_pause": False, "allow_commands": "true", "autosave_interval": 600, "autosave_slots": 1}), encoding="utf-8")

def _our_mods(d):
    """Updates our mods from the repository."""
    for n in OUR_MODS:
        for v in d.glob(n + "_*"): shutil.rmtree(v)
        shutil.copytree(ROOT_DIR / "mods" / n, d / f"{n}_{json.loads((ROOT_DIR / 'mods' / n / 'info.json').read_text(encoding='utf-8'))['version']}")

def _mods(origin):
    """Prepares both mod folders. origin: user mod folder, or None to play without mods."""
    item_list = {"base": True}
    if origin:
        f = origin / "mod-list.json"
        if f.exists(): item_list.update({m["name"]: m["enabled"] for m in json.loads(f.read_text(encoding="utf-8"))["mods"]})
    else: item_list.update({m: False for m in OFFICIAL_MODS[1:] if (config.factorio() / "data" / m).exists()})
    item_storage = FOLDER["game"] / "mods"
    for q in FOLDER:
        d = FOLDER[q] / "mods"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
        if origin:
            for p in sorted(origin.iterdir()):
                n = p.name.rsplit("_", 1)[0]
                if not item_list.get(n, False) and p.name != "mod-settings.dat" or n in OUR_MODS: continue
                if p.is_dir() and (p / "info.json").exists(): shutil.copytree(p, d / p.name)
                elif p.name == "mod-settings.dat": shutil.copy2(p, d)
                elif p.suffix == ".zip": _copy_file(p if q == "game" else item_storage / p.name, d / p.name)
        _our_mods(d)
        (d / "mod-list.json").write_text(json.dumps({"mods": [{"name": n, "enabled": v} for n, v in {**item_list, **{n: True for n in OUR_MODS}}.items()]}, indent=1), encoding="utf-8")

def _factorio(q, *args, wait_time=300):
    """Runs Factorio once and waits for it to exit."""
    c = FOLDER[q]; r = subprocess.run([str(config.executable_path()), "-c", str(c / "config.ini"), "--mod-directory", str(c / "mods"), *map(str, args)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=wait_time, cwd=c)
    return r.returncode, r.stdout + r.stderr

def find_game_session(name_text):
    p = pathlib.Path(name_text).expanduser()
    if p.suffix == ".zip" and p.exists(): return p
    d = config.user_name() / "saves"; p = d / (name_text + ("" if name_text.endswith(".zip") else ".zip"))
    if p.exists(): return p
    raise MissingAmount(f"Save {name_text} does not exist. Available saves: " + (", ".join(sorted(x.stem for x in d.glob("*.zip"))) or "none in " + str(d)))

def prepare_game(game_session=None, without_mods=False, map_seed=None):
    """Prepares a copy of the save or a new map, and sets up the simulator with the same mods."""
    stop_game()
    for q in FOLDER: _ini(FOLDER[q])
    origin_point = find_game_session(game_session) if game_session else None
    m = None if without_mods else config.user_name() / "mods"; _mods(m if m and m.exists() else None)
    s = FOLDER["game"] / "saves"; s.mkdir(exist_ok=True); new_one = s / "start-new.zip"
    # The new game is made complete before replacing the one that was there, and what the AI had played is kept as previous.zip.
    if origin_point: new_one.unlink(missing_ok=True); shutil.copy2(origin_point, new_one)
    else: _create("game", new_one, *(("--map-gen-seed", map_seed) if map_seed else ()))
    _create("simulator", FOLDER["simulator"] / "simulator.zip")
    if (s / "current.zip").exists(): os.replace(s / "current.zip", s / "previous.zip")
    os.replace(new_one, s / "start.zip")

def _create(q, f, *extra):
    f.unlink(missing_ok=True); cod, t = _factorio(q, "--create", f, *extra)
    if not f.exists(): raise MissingAmount("Factorio could not create the map:\n" + "\n".join(t.strip().splitlines()[-12:]))

def _pid(q): return FOLDER[q] / "pid.txt"

def _born(pid):
    """When a Factorio process started, or "" if that process is gone or is another program. A process number alone is not enough: the system reuses them."""
    if sys.platform != "win32":
        r = subprocess.run(["ps", "-p", str(pid), "-o", "lstart=,comm="], capture_output=True, text=True, env={**os.environ, "LC_ALL": "C"}).stdout.strip()
        return r if "factorio" in r.lower() else ""
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32"); k.OpenProcess.restype = wintypes.HANDLE; k.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD); h = k.OpenProcess(0x1000, False, int(pid))
    if not h: return ""
    try:
        h = wintypes.HANDLE(h); T = [wintypes.FILETIME() for _ in range(4)]; b = ctypes.create_unicode_buffer(1024); n = wintypes.DWORD(1024); code = wintypes.DWORD()
        if not k.GetExitCodeProcess(h, ctypes.byref(code)) or code.value != 259 or not k.GetProcessTimes(h, *map(ctypes.byref, T)) or not k.QueryFullProcessImageNameW(h, 0, b, ctypes.byref(n)): return ""
        return str(T[0].dwHighDateTime << 32 | T[0].dwLowDateTime) if "factorio" in pathlib.Path(b.value).name.lower() else ""
    finally: k.CloseHandle(h)

def live_view(q):
    try:
        with socket.create_connection(("127.0.0.1", config.port_number(q + "_rcon")), 1): return True
    except OSError: return False

def start_game(q, saved_game=None):
    if live_view(q): raise MissingAmount(f"Port {config.port_number(q + '_rcon')} is already in use. Run python ia.py stop to stop the running instances, or change the ports in config.toml.")
    c = FOLDER[q]; f = saved_game or (c / "simulator.zip" if q == "simulator" else next((x for x in (c / "saves/current.zip", c / "saves/start.zip") if x.exists()), None))
    if not f or not pathlib.Path(f).exists(): raise MissingAmount("No game is ready. Run python ia.py play SAVE first.")
    _our_mods(c / "mods"); reg = open(c / "server.log", "w", encoding="utf-8")
    p = subprocess.Popen([str(config.executable_path()), "-c", str(c / "config.ini"), "--mod-directory", str(c / "mods"), "--start-server", str(f), "--server-settings", str(c / "server.json"), "--bind", "127.0.0.1", "--port", str(config.port_number(q)),
                          "--rcon-bind", f"127.0.0.1:{config.port_number(q + '_rcon')}", "--rcon-password", config.rcon_key()], stdin=subprocess.DEVNULL, stdout=reg, stderr=subprocess.STDOUT, cwd=c, creationflags=0x08000200 if sys.platform == "win32" else 0, start_new_session=sys.platform != "win32")
    _pid(q).write_text(f"{p.pid}\n{_born(p.pid)}"); t0 = time.time()
    while time.time() - t0 < 300:
        if p.poll() is not None: break
        if live_view(q):
            try:
                r = Rcon(config.port_number(q + "_rcon")); r.lua("rcon.print(1)")
                if r.lua("rcon.print(1)").strip() == "1": return p
            except (OSError, RuntimeError): pass
        time.sleep(.5)
    t = (c / "server.log").read_text(encoding="utf-8", errors="replace").strip().splitlines(); _kill(q)
    raise MissingAmount(f"Factorio ({q}) failed to start. Last lines:\n" + "\n".join(t[-12:]))

def _kill(q):
    """Stops only the process we started: same number, same program and same start time."""
    f = _pid(q)
    if not f.exists(): return
    pid, _, born = f.read_text().strip().partition("\n")
    f.unlink(missing_ok=True)
    if not (pid.isdigit() and born and _born(pid) == born): return
    if sys.platform == "win32": subprocess.run(["taskkill", "/PID", pid, "/F"], capture_output=True)
    else:
        try: os.kill(int(pid), 15)
        except OSError: pass
    t0 = time.time()
    while live_view(q) and time.time() - t0 < 20: time.sleep(.3)

def save_game(name_text="current"):
    """Saves the copy and waits for the file to finish writing."""
    f = FOLDER["game"] / "saves" / f"{name_text}.zip"; before_state = f.stat().st_mtime if f.exists() else 0
    Rcon(config.port_number("game_rcon")).lua(f'game.server_save("{name_text}") rcon.print(1)'); t0 = time.time()
    while time.time() - t0 < 60:
        if f.exists() and f.stat().st_mtime > before_state and not list(f.parent.glob("*.tmp*")):
            n = f.stat().st_size; time.sleep(.6)
            if f.stat().st_size == n: return f
        time.sleep(.3)
    raise RuntimeError("the copy was not saved")

def stop_game():
    for q in FOLDER: _kill(q)

def launch_game():
    for q in FOLDER:
        if not live_view(q): start_game(q)

def game_window():
    """Opens the game to watch the save copy while the AI plays."""
    c = DATA_DIR / "game_window"; _ini(c)
    return subprocess.Popen([str(config.executable_path()), "-c", str(c / "config.ini"), "--mod-directory", str(FOLDER["game"] / "mods"), "--mp-connect", f"127.0.0.1:{config.port_number('game')}"], env={**os.environ, "SteamAppId": "427520", "SteamGameId": "427520"}, cwd=c)
