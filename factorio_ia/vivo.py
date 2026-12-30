"""Arranca llama-server y enseña en directo todo lo que piensa y escribe el modelo, con el ritmo limitado si se pide.
El jugador habla con este programa en la dirección de [modelo] url, y este con llama-server en el puerto siguiente."""
import collections, ctypes, json, os, pathlib, re, select, shutil, signal, socket, subprocess, sys, threading, time, urllib.error, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from . import config
from .bucles import en_bucle, notas
from .config import RESULTADOS, Falta
GRIS, VERDE, AZUL, ROJO, FIN = "\x1b[90m", "\x1b[92m", "\x1b[96m", "\x1b[91m", "\x1b[0m"
srv = None; URL = ""
def _congela(si):
    """Para o reanuda llama-server. Así la gráfica descansa entre palabras sin tocar su configuración."""
    if sys.platform == "win32": (ctypes.windll.ntdll.NtSuspendProcess if si else ctypes.windll.ntdll.NtResumeProcess)(ctypes.c_void_p(int(srv._handle)))
    else: srv.send_signal(signal.SIGSTOP if si else signal.SIGCONT)
turno = threading.Lock()   # una conversación cada vez, para que se pueda leer

class Barra:
    """La última línea de la terminal, fija: el texto pasa por encima y aquí se ve cómo va. No se escribe en el archivo ni la ve el modelo."""
    def __init__(self): self.p, self.tam, self.ult, self.nombre, self.turno, self.v = sys.__stdout__, None, 0, "", 0, collections.deque()
    def _coloca(self):
        w, h = shutil.get_terminal_size()
        if (w, h) != self.tam: self.p.write(f"\n\x1b[A\x1b7\x1b[1;{h - 1}r\x1b8"); self.tam = (w, h)      # solo se desplaza lo de encima
    def pinta(self, texto, ya=False):
        if not (self.p and self.p.isatty()) or not ya and time.time() - self.ult < .2: return
        self.ult = time.time(); self._coloca(); w, h = self.tam; s = f" {self.nombre}  |  {texto}"[:w - 1]
        self.p.write(f"\x1b7\x1b[{h};1H\x1b[0;97;44m{s:<{w - 1}}\x1b[0m\x1b8"); self.p.flush()
    def empieza(self): self.turno += 1; self.t0 = time.time(); self.v.clear(); self.pinta(f"turno {self.turno}  |  leyendo...", True)
    def ficha(self, n, modo):
        ya = time.time(); self.v.append((ya, n))
        while ya - self.v[0][0] > 2: self.v.popleft()
        s = ya - self.v[0][0]; r = f"{(n - self.v[0][1]) / s:.0f}" if s > .3 else "..."
        self.pinta(f"turno {self.turno}  |  {'PIENSA' if modo[0] == 'r' else 'RESPONDE'}  |  {r} tok/s  |  {n} tokens  |  {ya - self.t0:.0f} s")
    def acaba(self, tim, n): self.pinta(f"turno {self.turno}  |  esperando al juego  |  el turno anterior: {tim.get('predicted_per_second', 0):.0f} tok/s, {n} tokens, {time.time() - self.t0:.0f} s", True)
    def quita(self):
        if self.tam: self.p.write(f"\x1b7\x1b[r\x1b[{self.tam[1]};1H\x1b[2K\x1b8"); self.p.flush(); self.tam = None
barra = Barra()

class P(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _manda(self, cod, b):
        self.send_response(cod); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def _se_fue(self):
        """¿El programa que preguntó ya no está? Entonces no tiene sentido seguir gastando gráfica."""
        try: return bool(select.select([self.connection], [], [], 0)[0]) and self.connection.recv(1, socket.MSG_PEEK) == b""
        except OSError: return True
    def do_GET(self):
        try: self._manda(200, urllib.request.urlopen(URL + self.path, timeout=10).read())
        except Exception as e: self._manda(503, json.dumps({"error": str(e)}).encode())
    def _genera(self, d):
        msg, uso, fin, tim, modo, n = {"content": "", "reasoning_content": ""}, {}, None, {}, None, 0; ritmo = config.lee()["local"]["ritmo"]; prev = None
        q = urllib.request.Request(URL + self.path, json.dumps(d).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(q, timeout=1800) as r:   # al salir se cierra y llama-server deja de generar
            for l in r:
                if not l.startswith(b"data: ") or b"[DONE]" in l: continue
                x = json.loads(l[6:])
                if x.get("error"):                # llama-server a veces no entiende lo que escribió el modelo: se aprovecha lo que haya
                    print(f"\n{ROJO}### llama-server: {str(x['error'])[:300]}{FIN}", flush=True)
                    crudo = str((x["error"] or {}).get("message", "") if isinstance(x["error"], dict) else x["error"])
                    if not msg["content"] and "{" in crudo: msg["content"] = crudo[crudo.index("{"):]
                    fin = "error"; continue
                uso = x.get("usage") or uso; tim = x.get("timings") or tim
                for c in x.get("choices", []):
                    fin = c.get("finish_reason") or fin
                    for k, col in (("reasoning_content", GRIS), ("content", VERDE)):
                        t = c["delta"].get(k)
                        if t:
                            if modo != k: print(f"\n{col}[{'PIENSA' if k[0]=='r' else 'RESPONDE'}] ", end=""); modo = k
                            msg[k] += t; n += 1; print(t, end="", flush=True); barra.ficha(n, k)
                            if ritmo:
                                prev = max(prev + 1 / ritmo, time.time() - .5) if prev else time.time(); sobra = prev - time.time()
                                if sobra > .02:
                                    _congela(True)
                                    try: time.sleep(sobra)
                                    finally: _congela(False)
                if n and n % 25 == 0 and self._se_fue(): raise ConnectionAbortedError("quien preguntó ya no está; dejo de generar")
                if n and n % 100 == 0:
                    motivo = en_bucle(msg[modo])
                    if motivo:
                        print(f"\n{ROJO}### CORTADO POR BUCLE: {motivo}{FIN}", flush=True)
                        return msg, {"completion_tokens": n, "corte": motivo}, "bucle", tim
        print(f"{FIN}\n--- {uso.get('completion_tokens', n)} tokens, {tim.get('predicted_per_second', 0):.0f} tok/s, fin: {fin}", flush=True)
        return msg, {"completion_tokens": n, **uso}, fin, tim
    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if not self.path.endswith("/chat/completions"):
            try: return self._manda(200, urllib.request.urlopen(urllib.request.Request(URL + self.path, json.dumps(d).encode(), {"Content-Type": "application/json"}), timeout=20).read())
            except Exception as e: return self._manda(503, json.dumps({"error": str(e)}).encode())
        d.update(stream=True, stream_options={"include_usage": True})
        with turno:
            barra.empieza()
            print(f"\n{AZUL}{'='*70}\n{time.strftime('%H:%M:%S')} >>> {d['messages'][-1]['content']}\n{'='*70}{FIN}", flush=True)
            try:
                msg, uso, fin, tim = self._genera(d)
                if fin == "bucle":
                    cortado = msg
                    # Se corta y se le pide la respuesta directa, sin volver a pensar.
                    print(f"\n{ROJO}### Segundo intento: responder sin pensar más{FIN}", flush=True)
                    d["messages"] = d["messages"] + [{"role": "user", "content": "Your thinking was cut off because it was going in circles. Your notes until then:\n" + notas(cortado["reasoning_content"]) + "\n\nAnswer now, in the required format, with your best solution."}]
                    d["chat_template_kwargs"] = {**d.get("chat_template_kwargs", {}), "enable_thinking": False}
                    msg, uso2, fin, tim = self._genera(d)
                    uso = {"completion_tokens": uso.get("completion_tokens", 0) + uso2.get("completion_tokens", 0), "cortes_por_bucle": 1, "corte": uso["corte"] + (f"; al responder, otra vez: {uso2['corte']}" if uso2.get("corte") else "")}
                    msg["reasoning_content"] = cortado["reasoning_content"] + "\n[CUT: LOOP]\n" + msg["reasoning_content"]
                barra.acaba(tim, uso.get("completion_tokens", 0))
            except ConnectionAbortedError as e: print(f"{FIN}\n### {e}", flush=True); return
            except Exception as e:
                if isinstance(e, urllib.error.HTTPError): e = f"{e}: {e.read()[:400].decode(errors='replace')}"
                print(f"{FIN}\nERROR {e}", flush=True); return self._manda(500, json.dumps({"error": str(e)}).encode())
        try: self._manda(200, json.dumps({"choices": [{"message": {"role": "assistant", **msg}, "finish_reason": fin}], "usage": uso, "timings": tim}).encode())
        except OSError: print(f"{FIN}\n### quien preguntó ya no está; respuesta descartada", flush=True)

class Copia:
    """Lo que sale por pantalla, también en un archivo: la terminal olvida lo antiguo."""
    def __init__(self, pantalla, ruta, tope=30_000_000):
        self.p, self.ruta, self.tope = pantalla, ruta, tope; ruta.parent.mkdir(exist_ok=True); self.f = open(ruta, "a", encoding="utf-8", errors="replace")
    def write(self, t):
        self.p.write(t); self.f.write(re.sub(r"\x1b\[[0-9;]*m", "", t))
        if self.f.tell() > self.tope: self.f.close(); os.replace(self.ruta, self.ruta.with_suffix(".anterior.log")); self.f = open(self.ruta, "a", encoding="utf-8", errors="replace")
    def flush(self): self.p.flush(); self.f.flush()
    def __getattr__(self, k): return getattr(self.p, k)

def arranca():
    global srv, URL
    sys.stdout.reconfigure(encoding="utf-8", errors="replace"); os.system(""); sys.stdout = Copia(sys.stdout, RESULTADOS / "modelo.log"); print(time.strftime("\n##### %Y-%m-%d %H:%M:%S"))
    c, m = config.lee()["local"], config.lee()["modelo"]; u = urllib.parse.urlparse(m["url"]); p = u.port or 80; URL = f"http://127.0.0.1:{p + 1}"
    if u.hostname not in ("127.0.0.1", "localhost"): raise Falta("Este comando es para un modelo en tu equipo, pero [modelo] url apunta a " + str(u.hostname))
    for k in ("llama_server", "modelo"):
        if not pathlib.Path(c[k] or "?").exists(): raise Falta(f"Escribe en config.toml, en [local], la ruta de '{k}'.")
    barra.nombre = pathlib.Path(c["modelo"]).stem[:40]; RESULTADOS.mkdir(exist_ok=True); reg = RESULTADOS / "llama-server.log"
    print(f"Cargando {pathlib.Path(c['modelo']).name}...", flush=True)
    srv = subprocess.Popen([c["llama_server"], "-m", c["modelo"], "--host", "127.0.0.1", "--port", str(p + 1), "-c", str(c["contexto"]), "--parallel", "1", "--jinja", "--reasoning-budget", "16384",
                            "--reasoning-budget-message", "\nNo more thinking space. I give my best answer now.\n", *map(str, c["argumentos"])], stdout=open(reg, "w"), stderr=subprocess.STDOUT)
    try:
        while srv.poll() is None:
            try: urllib.request.urlopen(URL + "/health", timeout=2); break
            except Exception: time.sleep(1)
        if srv.poll() is not None: raise Falta(f"llama-server no arrancó; mira {reg}")
        print("Listo. Aquí verás en directo lo que hace el modelo." + (f" Ritmo limitado a {c['ritmo']} tokens por segundo." if c["ritmo"] else ""), flush=True)
        ThreadingHTTPServer(("127.0.0.1", p), P).serve_forever()
    except KeyboardInterrupt: pass
    finally:
        barra.quita()
        try: _congela(False)
        except Exception: pass
        srv.terminate()
