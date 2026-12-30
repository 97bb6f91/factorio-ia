"""Works with any model that follows the OpenAI API. If the server does not understand a field, drops it and continues."""
import json, time, urllib.error, urllib.request
from . import config
from .action_specs import SCHEMA_TEMPLATE

class Model:
    def __init__(self):
        c = self.c = config.lee()["model"]; self.url = c["url"].rstrip("/"); self.key_name = config.api_key(); self.item_form, self.upper_cap, self.budget_limit = "action_schema", "max_tokens", self._is_llama()
        self.invoke_handler = self.budget_limit; self.token_bans = self._strip_tag() if self.invoke_handler else []
    def _request_action(self, url, d=None, wait_time=20):
        h = {"Content-Type": "application/json", **({"Authorization": f"Bearer {self.key_name}"} if self.key_name else {})}
        with urllib.request.urlopen(urllib.request.Request(url, json.dumps(d).encode() if d is not None else None, h), timeout=wait_time) as r: return json.load(r)
    def _is_llama(self):
        """Only llama.cpp understands the reasoning limit."""
        try: return "default_generation_settings" in self._request_action(self.url.removesuffix("/v1") + "/props")
        except Exception: return False
    def _strip_tag(self):
        """Some models are trained to emit <tool_call> instead of the requested command, which causes a llama.cpp 500 error. Ban that token for them."""
        try: t = self._request_action(self.url.removesuffix("/v1") + "/tokenize", {"content": "<tool_call>", "add_special": False, "parse_special": True})["tokens"]
        except Exception: return []
        return [[t[0], False]] if len(t) == 1 and isinstance(t[0], int) else []
    def question_text(self, msgs):
        """Returns (message, usage)."""
        c, failures, empty_entries = self.c, 0, 0
        if not self.invoke_handler: msgs = [{k: v for k, v in m.items() if k != "reasoning_content"} for m in msgs]      # other APIs may reject this field
        while True:
            d = {"messages": msgs, self.upper_cap: c["max_tokens"], **({"model": c["name"]} if c["name"] else {}), **c["extra"]}
            if self.item_form == "action_schema": d["response_format"] = SCHEMA_TEMPLATE
            elif self.item_form == "json": d["response_format"] = {"type": "json_object"}
            if self.budget_limit: d.update(thinking_budget_tokens=c["thinking"], reasoning_budget_tokens=c["thinking"])
            if self.token_bans: d["logit_bias"] = self.token_bans + list(d.get("logit_bias") or [])
            try:
                r = self._request_action(self.url + "/chat/completions", d, c["timeout"]); m = r["choices"][0]["message"]; fin = r["choices"][0].get("finish_reason")
                if fin == "error" and not m.get("content") and empty_entries < 2: empty_entries += 1; continue      # if the server could not parse the output, ask again without charging an action
                return {"content": m.get("content") or "", "reasoning_content": m.get("reasoning_content") or m.get("reasoning") or ""}, {**(r.get("usage") or {}), "finish_reason": fin, **({"repeated": empty_entries} if empty_entries else {})}
            except urllib.error.HTTPError as e:
                t = e.read()[:1500].decode(errors="replace")
                if e.code in (401, 403): raise config.MissingAmount(f"The model server rejected the key ({e.code}). Check [model] in config.toml.")
                if e.code == 404: raise config.MissingAmount(f"The model server could not find the requested resource ({self.url}, model {c['name']}). Check [model] in config.toml. Response: {t[:200]}")
                if e.code in (400, 422):
                    if "max_completion_tokens" in t and self.upper_cap == "max_tokens": self.upper_cap = "max_completion_tokens"; continue
                    if self.budget_limit and "budget" in t: self.budget_limit = False; continue
                    if self.item_form != "available_space": self.item_form = "json" if self.item_form == "action_schema" else "available_space"; continue
                    raise config.MissingAmount(f"The model server rejected the request: {t[:400]}")
                failures += 1; wait_time = min(60, 5 * 2 ** failures)
                if failures > 5: raise config.MissingAmount(f"The model server keeps failing ({e.code}): {t[:300]}")
            except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
                failures += 1; wait_time = 5
                if failures > 3: raise config.MissingAmount(f"No model is responding at {self.url}. Start it or change url in config.toml. ({e})")
            time.sleep(wait_time)
