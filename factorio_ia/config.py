"""Configuration and paths. Reads config.toml and looks in the usual places for anything missing."""
import errno, functools, os, pathlib, re, secrets, shutil, sys, tomllib

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
DATA_DIR = pathlib.Path(os.environ.get("FACTORIO_AI_DATA") or ROOT_DIR / "data")
RESULTS = pathlib.Path(os.environ.get("FACTORIO_AI_RESULTS") or ROOT_DIR / "results")
class MissingAmount(Exception): """An issue the user needs to fix, explained in plain language."""

_FOLDERS = re.compile(r"""(?:(?<![A-Za-z])[A-Za-z]:[\\/]|\\\\|(?<![\w.:/<])~?/(?=[\w.~-]+/))[^'"\n]*""")
def without_paths(e, upper_cap=400):
    """An error as the model may read it. With a cloud model it leaves this computer, and a path carries the name of the user. The full text stays in the local logs."""
    if isinstance(e, OSError) and e.errno is not None and not isinstance(e, ConnectionError): return f"the computer refused a file or a connection ({errno.errorcode.get(e.errno, 'unknown')})"
    t = _FOLDERS.sub("(path on this computer)", str(e))
    for p in {pathlib.Path.home().name, os.environ.get("USERNAME") or "", os.environ.get("USER") or ""}:
        if len(p) > 2: t = re.sub(rf"(?<!\w){re.escape(p)}(?!\w)", "(user)", t, flags=re.I)
    return t[:upper_cap]

_LEGACY_SECTIONS = {"modelo": "model", "partida": "game", "puertos": "ports"}
_LEGACY_KEYS = {
    "factorio": {"instalacion": "install_dir", "usuario": "user_dir"},
    "model": {"nombre": "name", "clave": "key", "pensar": "thinking",
              "maximo": "max_tokens", "espera": "timeout"},
    "game": {"velocidad": "speed"},
    "ports": {"partida": "game", "partida_rcon": "game_rcon",
              "simulador": "simulator", "simulador_rcon": "simulator_rcon"},
    "local": {"modelo": "model", "contexto": "context",
              "argumentos": "arguments", "ritmo": "rate"},
}

@functools.lru_cache(1)
def lee():
    ej, f = ROOT_DIR / "config.example.toml", pathlib.Path(os.environ.get("FACTORIO_AI_CONFIG") or ROOT_DIR / "config.toml")
    base = tomllib.loads(ej.read_text(encoding="utf-8"))
    if not f.exists(): shutil.copy(ej, f)
    try: own_values = tomllib.loads(f.read_text(encoding="utf-8-sig"))
    except tomllib.TOMLDecodeError as e: raise MissingAmount(f"{f.name} contains an error: {e}. On Windows, use / in paths or put them in single quotes.")
    canonical_settings = set()
    for section, values in own_values.items():
        s = _LEGACY_SECTIONS.get(section, section)
        if s not in base: raise MissingAmount(f"{f.name}: section [{s}] does not exist")
        if not isinstance(values, dict): raise MissingAmount(f"{f.name}: [{section}] must be a table")
        for key, x in values.items():
            k = _LEGACY_KEYS.get(s, {}).get(key, key)
            if k not in base[s]: raise MissingAmount(f"{f.name}: {k} does not exist in [{s}]")
            canonical = (section, key) == (s, k)
            if canonical or (s, k) not in canonical_settings:
                base[s][k] = x
            if canonical:
                canonical_settings.add((s, k))
    return base

def port_number(n): return int(os.environ.get("FACTORIO_AI_PORT_" + n.upper()) or lee()["ports"][n])

def _steam():
    """Steam game folders, as reported by Steam."""
    r = [pathlib.Path(p) for p in ("C:/Program Files (x86)/Steam", "~/.steam/steam", "~/.local/share/Steam", "~/Library/Application Support/Steam")]
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k: r.insert(0, pathlib.Path(winreg.QueryValueEx(k, "SteamPath")[0]))
        except OSError: pass
    for s in r:
        s = s.expanduser(); v = s / "steamapps/libraryfolders.vdf"
        yield s
        if v.exists(): yield from (pathlib.Path(p.replace("\\\\", "/")) for p in re.findall(r'"path"\s+"([^"]+)"', v.read_text(encoding="utf-8", errors="replace")))

@functools.lru_cache(1)
def factorio():
    """Installation folder."""
    q = lee()["factorio"]["install_dir"]; acceptable = lambda c: (c / "data/base/info.json").exists()
    if q:
        c = pathlib.Path(q).expanduser()
        if not acceptable(c): raise MissingAmount(f"Factorio is missing from {c}. Correct install_dir in config.toml.")
        return c
    for c in [s / "steamapps/common/Factorio" for s in _steam()] + [pathlib.Path(p).expanduser() for p in ("C:/Program Files/Factorio", "~/factorio", "/opt/factorio", "/Applications/factorio.app/Contents")]:
        if acceptable(c): return c
    raise MissingAmount("Could not find Factorio. Set its folder under install_dir in config.toml.")

def executable_path():
    for p in ("bin/x64/factorio.exe", "bin/x64/factorio", "MacOS/factorio"):
        if (factorio() / p).exists(): return factorio() / p
    raise MissingAmount(f"Could not find the Factorio executable in {factorio()}")

def user_name():
    """Folder containing the user saves and mods. It is read-only here."""
    q = lee()["factorio"]["user_dir"]
    if q: return pathlib.Path(q).expanduser()
    if sys.platform == "win32": return pathlib.Path(os.environ.get("APPDATA", "~")).expanduser() / "Factorio"
    return pathlib.Path("~/Library/Application Support/factorio" if sys.platform == "darwin" else "~/.factorio").expanduser()

def rcon_key():
    """Password for local servers. Generated on first use and kept on this machine."""
    f = DATA_DIR / "rcon.txt"
    if not f.exists(): f.parent.mkdir(parents=True, exist_ok=True); f.write_text(secrets.token_hex(16))
    return f.read_text().strip()

def api_key():
    c = lee()["model"]["key"]
    if c.startswith("env:"):
        v = os.environ.get(c[4:])
        if not v: raise MissingAmount(f"Environment variable {c[4:]} does not contain the API key")
        return v
    return c
