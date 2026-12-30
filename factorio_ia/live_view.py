"""Start llama-server and show everything the model thinks and writes live, with an optional rate limit.
The player connects to this program at [model] url, and it connects to llama-server on the next port."""
import collections, ctypes, json, os, pathlib, re, select, shutil, signal, socket, subprocess, sys, threading, time, urllib.error, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from . import config
from .loop_detection import in_loop, working_notes
from .config import RESULTS, MissingAmount
GRAY, GREEN, BLUE, RED_TEXT, FIN = "\x1b[90m", "\x1b[92m", "\x1b[96m", "\x1b[91m", "\x1b[0m"
srv = None; URL = ""
def _freeze(si):
    """Pause or resume llama-server. This gives the GPU a break between words without changing its settings."""
    if sys.platform == "win32": (ctypes.windll.ntdll.NtSuspendProcess if si else ctypes.windll.ntdll.NtResumeProcess)(ctypes.c_void_p(int(srv._handle)))
    else: srv.send_signal(signal.SIGSTOP if si else signal.SIGCONT)
turn_number = threading.Lock()   # one conversation at a time for readability

class ProgressBar:
    """Fixed status line at the bottom of the terminal. Text scrolls above it. It stays out of the log and is hidden from the model."""
    def __init__(self): self.p, self.tam, self.latest, self.name_text, self.turn_number, self.v = sys.__stdout__, None, 0, "", 0, collections.deque()
    def _place_entity(self):
        w, h = shutil.get_terminal_size()
        if (w, h) != self.tam: self.p.write(f"\n\x1b[A\x1b7\x1b[1;{h - 1}r\x1b8"); self.tam = (w, h)      # only the text above scrolls
    def draw(self, text_body, already_now=False):
        if not (self.p and self.p.isatty()) or not already_now and time.time() - self.latest < .2: return
        self.latest = time.time(); self._place_entity(); w, h = self.tam; s = f" {self.name_text}  |  {text_body}"[:w - 1]
        self.p.write(f"\x1b7\x1b[{h};1H\x1b[0;97;44m{s:<{w - 1}}\x1b[0m\x1b8"); self.p.flush()
    def begin(self): self.turn_number += 1; self.t0 = time.time(); self.v.clear(); self.draw(f"turn {self.turn_number}  |  reading...", True)
    def record(self, n, run_mode):
        already_now = time.time(); self.v.append((already_now, n))
        while already_now - self.v[0][0] > 2: self.v.popleft()
        s = already_now - self.v[0][0]; r = f"{(n - self.v[0][1]) / s:.0f}" if s > .3 else "..."
        self.draw(f"turn {self.turn_number}  |  {'THINKING' if run_mode[0] == 'r' else 'RESPONDING'}  |  {r} tok/s  |  {n} tokens  |  {already_now - self.t0:.0f} s")
    def finish_response(self, tim, n): self.draw(f"turn {self.turn_number}  |  waiting for the game  |  previous turn: {tim.get('predicted_per_second', 0):.0f} tok/s, {n} tokens, {time.time() - self.t0:.0f} s", True)
    def remove_one(self):
        if self.tam: self.p.write(f"\x1b7\x1b[r\x1b[{self.tam[1]};1H\x1b[2K\x1b8"); self.p.flush(); self.tam = None
progress_bar = ProgressBar()

class P(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send_data(self, cod, b):
        self.send_response(cod); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def _departed(self):
        """Check whether the requesting program disconnected so GPU work can stop."""
        try: return bool(select.select([self.connection], [], [], 0)[0]) and self.connection.recv(1, socket.MSG_PEEK) == b""
        except OSError: return True
    def do_GET(self):
        try: self._send_data(200, urllib.request.urlopen(URL + self.path, timeout=10).read())
        except Exception as e: self._send_data(503, json.dumps({"error": str(e)}).encode())
    def _generate(self, d):
        msg, uso, fin, tim, run_mode, n = {"content": "", "reasoning_content": ""}, {}, None, {}, None, 0; action_pace = config.lee()["local"]["rate"]; prev = None
        q = urllib.request.Request(URL + self.path, json.dumps(d).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(q, timeout=1800) as r:   # close the connection on exit so llama-server stops generating
            for l in r:
                if not l.startswith(b"data: ") or b"[DONE]" in l: continue
                x = json.loads(l[6:])
                if x.get("error"):                # llama-server sometimes cannot parse the model output: use whatever is available
                    print(f"\n{RED_TEXT}### llama-server: {str(x['error'])[:300]}{FIN}", flush=True)
                    raw_item = str((x["error"] or {}).get("message", "") if isinstance(x["error"], dict) else x["error"])
                    if not msg["content"] and "{" in raw_item: msg["content"] = raw_item[raw_item.index("{"):]
                    fin = "error"; continue
                uso = x.get("usage") or uso; tim = x.get("timings") or tim
                for c in x.get("choices", []):
                    fin = c.get("finish_reason") or fin
                    for k, col in (("reasoning_content", GRAY), ("content", GREEN)):
                        t = c["delta"].get(k)
                        if t:
                            if run_mode != k: print(f"\n{col}[{'THINKING' if k[0]=='r' else 'RESPONDING'}] ", end=""); run_mode = k
                            msg[k] += t; n += 1; print(t, end="", flush=True); progress_bar.record(n, k)
                            if action_pace:
                                prev = max(prev + 1 / action_pace, time.time() - .5) if prev else time.time(); surplus_items = prev - time.time()
                                if surplus_items > .02:
                                    _freeze(True)
                                    try: time.sleep(surplus_items)
                                    finally: _freeze(False)
                if n and n % 25 == 0 and self._departed(): raise ConnectionAbortedError("requester disconnected; stopping generation")
                if n and n % 100 == 0:
                    reason_code = in_loop(msg[run_mode])
                    if reason_code:
                        print(f"\n{RED_TEXT}### CUT OFF FOR REPETITION: {reason_code}{FIN}", flush=True)
                        return msg, {"completion_tokens": n, "cutoff": reason_code}, "action_loop", tim
        print(f"{FIN}\n--- {uso.get('completion_tokens', n)} tokens, {tim.get('predicted_per_second', 0):.0f} tok/s, finish: {fin}", flush=True)
        return msg, {"completion_tokens": n, **uso}, fin, tim
    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if not self.path.endswith("/chat/completions"):
            try: return self._send_data(200, urllib.request.urlopen(urllib.request.Request(URL + self.path, json.dumps(d).encode(), {"Content-Type": "application/json"}), timeout=20).read())
            except Exception as e: return self._send_data(503, json.dumps({"error": str(e)}).encode())
        d.update(stream=True, stream_options={"include_usage": True})
        with turn_number:
            progress_bar.begin()
            print(f"\n{BLUE}{'='*70}\n{time.strftime('%H:%M:%S')} >>> {d['messages'][-1]['content']}\n{'='*70}{FIN}", flush=True)
            try:
                msg, uso, fin, tim = self._generate(d)
                if fin == "action_loop":
                    cut_off = msg
                    # Cut it off and ask for a direct answer without more thinking.
                    print(f"\n{RED_TEXT}### Second attempt: answer without further thinking{FIN}", flush=True)
                    d["messages"] = d["messages"] + [{"role": "user", "content": "Your thinking was cut off because it was going in circles. Your notes until then:\n" + working_notes(cut_off["reasoning_content"]) + "\n\nAnswer now, in the required format, with your best solution."}]
                    d["chat_template_kwargs"] = {**d.get("chat_template_kwargs", {}), "enable_thinking": False}
                    msg, uso2, fin, tim = self._generate(d)
                    uso = {"completion_tokens": uso.get("completion_tokens", 0) + uso2.get("completion_tokens", 0), "loop_cutoffs": 1, "cutoff": uso["cutoff"] + (f"; again while answering: {uso2['cutoff']}" if uso2.get("cutoff") else "")}
                    msg["reasoning_content"] = cut_off["reasoning_content"] + "\n[CUT: LOOP]\n" + msg["reasoning_content"]
                progress_bar.finish_response(tim, uso.get("completion_tokens", 0))
            except ConnectionAbortedError as e: print(f"{FIN}\n### {e}", flush=True); return
            except Exception as e:
                if isinstance(e, urllib.error.HTTPError): e = f"{e}: {e.read()[:400].decode(errors='replace')}"
                print(f"{FIN}\nERROR {e}", flush=True); return self._send_data(500, json.dumps({"error": str(e)}).encode())
        try: self._send_data(200, json.dumps({"choices": [{"message": {"role": "assistant", **msg}, "finish_reason": fin}], "usage": uso, "timings": tim}).encode())
        except OSError: print(f"{FIN}\n### requester disconnected; response discarded", flush=True)

class LocalCopy:
    """Save terminal output to a file as well, since the terminal drops older output."""
    def __init__(self, output_screen, train_route, upper_cap=30_000_000):
        self.p, self.train_route, self.upper_cap = output_screen, train_route, upper_cap; train_route.parent.mkdir(exist_ok=True); self.f = open(train_route, "a", encoding="utf-8", errors="replace")
    def write(self, t):
        self.p.write(t); self.f.write(re.sub(r"\x1b\[[0-9;]*m", "", t))
        if self.f.tell() > self.upper_cap: self.f.close(); os.replace(self.train_route, self.train_route.with_suffix(".previous.log")); self.f = open(self.train_route, "a", encoding="utf-8", errors="replace")
    def flush(self): self.p.flush(); self.f.flush()
    def __getattr__(self, k): return getattr(self.p, k)

def start_game():
    global srv, URL
    sys.stdout.reconfigure(encoding="utf-8", errors="replace"); os.system(""); sys.stdout = LocalCopy(sys.stdout, RESULTS / "model.log"); print(time.strftime("\n##### %Y-%m-%d %H:%M:%S"))
    c, m = config.lee()["local"], config.lee()["model"]; u = urllib.parse.urlparse(m["url"]); p = u.port or 80; URL = f"http://127.0.0.1:{p + 1}"
    if u.hostname not in ("127.0.0.1", "localhost"): raise MissingAmount("This command is for a local model, but [model] url points to " + str(u.hostname))
    for k in ("llama_server", "model"):
        if not pathlib.Path(c[k] or "?").exists(): raise MissingAmount(f"Set the path to '{k}' under [local] in config.toml.")
    progress_bar.name_text = pathlib.Path(c["model"]).stem[:40]; RESULTS.mkdir(exist_ok=True); reg = RESULTS / "llama-server.log"
    print(f"Loading {pathlib.Path(c['model']).name}...", flush=True)
    srv = subprocess.Popen([c["llama_server"], "-m", c["model"], "--host", "127.0.0.1", "--port", str(p + 1), "-c", str(c["context"]), "--parallel", "1", "--jinja", "--reasoning-budget", "16384",
                            "--reasoning-budget-message", "\nNo more thinking space. I give my best answer now.\n", *map(str, c["arguments"])], stdout=open(reg, "w"), stderr=subprocess.STDOUT)
    try:
        while srv.poll() is None:
            try: urllib.request.urlopen(URL + "/health", timeout=2); break
            except Exception: time.sleep(1)
        if srv.poll() is not None: raise MissingAmount(f"llama-server failed to start; see {reg}")
        print("Ready. The model activity will appear here live." + (f" Rate limited to {c['rate']} tokens per second." if c["rate"] else ""), flush=True)
        ThreadingHTTPServer(("127.0.0.1", p), P).serve_forever()
    except KeyboardInterrupt: pass
    finally:
        progress_bar.remove_one()
        try: _freeze(False)
        except Exception: pass
        srv.terminate()
