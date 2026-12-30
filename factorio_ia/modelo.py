"""Habla con cualquier modelo que siga la API de OpenAI. Si el servidor no entiende algún campo, se quita y se sigue."""
import json, time, urllib.error, urllib.request
from . import config
from .acciones import MOLDE

class Modelo:
    def __init__(self):
        c = self.c = config.lee()["modelo"]; self.url = c["url"].rstrip("/"); self.clave = config.clave_api(); self.forma, self.tope, self.presupuesto = "esquema", "max_tokens", self._es_llama()
        self.llama = self.presupuesto; self.veto = self._sin_etiqueta() if self.llama else []
    def _pide(self, url, d=None, espera=20):
        h = {"Content-Type": "application/json", **({"Authorization": f"Bearer {self.clave}"} if self.clave else {})}
        with urllib.request.urlopen(urllib.request.Request(url, json.dumps(d).encode() if d is not None else None, h), timeout=espera) as r: return json.load(r)
    def _es_llama(self):
        """llama.cpp es el único que entiende el tope de pensamiento."""
        try: return "default_generation_settings" in self._pide(self.url.removesuffix("/v1") + "/props")
        except Exception: return False
    def _sin_etiqueta(self):
        """Algunos modelos están entrenados para escribir <tool_call> en vez de la orden que se les pide, y llama.cpp da un error 500: se les quita esa ficha."""
        try: t = self._pide(self.url.removesuffix("/v1") + "/tokenize", {"content": "<tool_call>", "add_special": False, "parse_special": True})["tokens"]
        except Exception: return []
        return [[t[0], False]] if len(t) == 1 and isinstance(t[0], int) else []
    def pregunta(self, msgs):
        """Devuelve (mensaje, uso)."""
        c, fallos, vacias = self.c, 0, 0
        if not self.llama: msgs = [{k: v for k, v in m.items() if k != "reasoning_content"} for m in msgs]      # otras API pueden rechazar ese campo
        while True:
            d = {"messages": msgs, self.tope: c["maximo"], **({"model": c["nombre"]} if c["nombre"] else {}), **c["extra"]}
            if self.forma == "esquema": d["response_format"] = MOLDE
            elif self.forma == "json": d["response_format"] = {"type": "json_object"}
            if self.presupuesto: d.update(thinking_budget_tokens=c["pensar"], reasoning_budget_tokens=c["pensar"])
            if self.veto: d["logit_bias"] = self.veto + list(d.get("logit_bias") or [])
            try:
                r = self._pide(self.url + "/chat/completions", d, c["espera"]); m = r["choices"][0]["message"]; fin = r["choices"][0].get("finish_reason")
                if fin == "error" and not m.get("content") and vacias < 2: vacias += 1; continue      # el servidor no entendió lo que escribió: se repite la pregunta, sin gastarle una acción
                return {"content": m.get("content") or "", "reasoning_content": m.get("reasoning_content") or m.get("reasoning") or ""}, {**(r.get("usage") or {}), "fin": fin, **({"repetidas": vacias} if vacias else {})}
            except urllib.error.HTTPError as e:
                t = e.read()[:1500].decode(errors="replace")
                if e.code in (401, 403): raise config.Falta(f"El servidor del modelo no acepta la clave ({e.code}). Revisa [modelo] en config.toml.")
                if e.code == 404: raise config.Falta(f"El servidor del modelo dice que eso no existe ({self.url}, modelo '{c['nombre']}'). Revisa [modelo] en config.toml. Respuesta: {t[:200]}")
                if e.code in (400, 422):
                    if "max_completion_tokens" in t and self.tope == "max_tokens": self.tope = "max_completion_tokens"; continue
                    if self.presupuesto and "budget" in t: self.presupuesto = False; continue
                    if self.forma != "libre": self.forma = "json" if self.forma == "esquema" else "libre"; continue
                    raise config.Falta(f"El servidor del modelo rechaza la petición: {t[:400]}")
                fallos += 1; espera = min(60, 5 * 2 ** fallos)
                if fallos > 5: raise config.Falta(f"El servidor del modelo falla una y otra vez ({e.code}): {t[:300]}")
            except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
                fallos += 1; espera = 5
                if fallos > 3: raise config.Falta(f"No hay ningún modelo respondiendo en {self.url}. Arráncalo o cambia 'url' en config.toml. ({e})")
            time.sleep(espera)
