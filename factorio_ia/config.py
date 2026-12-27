"""Configuración y rutas. Todo sale de config.toml; si falta algo, se busca en los sitios habituales."""
import functools, os, pathlib, re, secrets, shutil, sys, tomllib

RAIZ = pathlib.Path(__file__).resolve().parent.parent
DATOS = pathlib.Path(os.environ.get("FACTORIO_IA_DATOS") or RAIZ / "datos")
RESULTADOS = pathlib.Path(os.environ.get("FACTORIO_IA_RESULTADOS") or RAIZ / "resultados")
class Falta(Exception): """Algo que tiene que arreglar la persona, explicado para ella."""

@functools.lru_cache(1)
def lee():
    ej, f = RAIZ / "config.ejemplo.toml", pathlib.Path(os.environ.get("FACTORIO_IA_CONFIG") or RAIZ / "config.toml")
    base = tomllib.loads(ej.read_text(encoding="utf-8"))
    if not f.exists(): shutil.copy(ej, f)
    try: mio = tomllib.loads(f.read_text(encoding="utf-8-sig"))
    except tomllib.TOMLDecodeError as e: raise Falta(f"{f.name} tiene un error: {e}. En Windows escribe las rutas con / o entre comillas simples.")
    for s, v in mio.items():
        if s not in base: raise Falta(f"{f.name}: no existe la sección [{s}]")
        for k, x in v.items():
            if k not in base[s]: raise Falta(f"{f.name}: en [{s}] no existe '{k}'")
            base[s][k] = x
    return base

def puerto(n): return int(os.environ.get("FACTORIO_IA_PUERTO_" + n.upper()) or lee()["puertos"][n])

def _steam():
    """Carpetas de juegos de Steam, según el propio Steam."""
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
    """Carpeta de instalación."""
    q = lee()["factorio"]["instalacion"]; vale = lambda c: (c / "data/base/info.json").exists()
    if q:
        c = pathlib.Path(q).expanduser()
        if not vale(c): raise Falta(f"En {c} no está Factorio. Corrige 'instalacion' en config.toml.")
        return c
    for c in [s / "steamapps/common/Factorio" for s in _steam()] + [pathlib.Path(p).expanduser() for p in ("C:/Program Files/Factorio", "~/factorio", "/opt/factorio", "/Applications/factorio.app/Contents")]:
        if vale(c): return c
    raise Falta("No encuentro Factorio. Escribe su carpeta en 'instalacion', dentro de config.toml.")

def ejecutable():
    for p in ("bin/x64/factorio.exe", "bin/x64/factorio", "MacOS/factorio"):
        if (factorio() / p).exists(): return factorio() / p
    raise Falta(f"No encuentro el programa de Factorio dentro de {factorio()}")

def usuario():
    """Carpeta con las partidas y los mods de la persona. Aquí solo se lee."""
    q = lee()["factorio"]["usuario"]
    if q: return pathlib.Path(q).expanduser()
    if sys.platform == "win32": return pathlib.Path(os.environ.get("APPDATA", "~")).expanduser() / "Factorio"
    return pathlib.Path("~/Library/Application Support/factorio" if sys.platform == "darwin" else "~/.factorio").expanduser()

def clave_rcon():
    """Contraseña de los servidores locales. Se inventa la primera vez y no sale de este equipo."""
    f = DATOS / "rcon.txt"
    if not f.exists(): f.parent.mkdir(parents=True, exist_ok=True); f.write_text(secrets.token_hex(16))
    return f.read_text().strip()

def clave_api():
    c = lee()["modelo"]["clave"]
    if c.startswith("env:"):
        v = os.environ.get(c[4:])
        if not v: raise Falta(f"La variable de entorno {c[4:]} no tiene la clave de la API")
        return v
    return c
