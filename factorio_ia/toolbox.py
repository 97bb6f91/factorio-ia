"""Tools exposed to the AI, with validated input. They always return a helpful message and never raise an exception."""
import json, time, traceback
from .action_specs import ACTION_SPECS, OPTIONAL_FIELDS
from .config import RESULTS
from .placer import place_entity, place_section
from .lookup import ItemLookup
from .workload_split import distribute_items, text_body
from .belt_router import une

FIELDS = {"search": ("text",), "requirements": ("item", "per_min"), "build": ("steps",), "answer": ("text",), "report_issue": ("problem", "evidence")}
NOTICES = RESULTS / "warnings.jsonl"
FORM = {"search": '{"action":"search","text":"name"}', "requirements": '{"action":"requirements","item":"name","per_min":60,"available":["item"]}',
         "build": '{"action":"build","steps":[{"make":"item","machine":"machine","count":1,"inputs":["item"]}]}', "answer": '{"action":"answer","text":"..."}',
         "report_issue": '{"action":"report_issue","problem":"what is wrong with the tools","evidence":"the results that show it"}'}

def save_suspicion(game_session, turn_number, phrases, player_moves, entity_kind=None):
    """A concern the model considered but did not send, or sent without saying what happened beforehand. Costs no action."""
    NOTICES.parent.mkdir(exist_ok=True); u = player_moves[-1]
    with open(NOTICES, "a", encoding="utf-8") as f: f.write(json.dumps({"when_at": time.strftime("%Y-%m-%d %H:%M:%S"), "entity_kind": entity_kind or ("report_details" if u["action_details"].get("action") == "report_issue" else "suspected_issue"), "game_session": game_session, "turn_number": turn_number, "phrases": phrases, "deliberation": u.get("deliberation") or "",
        "story": [{"action_details": x["action_details"], "outcome": x["outcome"][:6000]} for x in player_moves[-6:]]}, ensure_ascii=False, default=str) + "\n")

def notice_summary(how_many=15):
    """Entries in warnings.jsonl for review: totals by type and the latest entries."""
    if not NOTICES.exists(): return "No warnings."
    A = [json.loads(l) for l in NOTICES.read_text(encoding="utf-8").splitlines() if l.strip()]; T = {}
    for a in A: T[a.get("entity_kind") or "report_details"] = T.get(a.get("entity_kind") or "report_details", 0) + 1
    l = [f"{len(A)} warnings in {NOTICES}: " + ", ".join(f"{n} {t}" for t, n in T.items())]
    for a in A[-how_many:]:
        h = a.get("story") or []; l.append(f"{a['when_at']}  {a.get('entity_kind') or 'report_details'}  {a.get('game_session', '')} turn {a.get('turn_number', '?')}: " + (" | ".join(a.get("phrases") or []) or str(a.get("issue_detail", "")))[:220] + (f"\n      after {json.dumps(h[-1]['action_details'], ensure_ascii=False)[:160]}" if h else ""))
    return "\n".join(l)

def action_details(m):
    """The model command. Some models put it at the end of their reasoning and leave the response empty. That works too."""
    for txt, final in ((m.get("content") or "", False), (m.get("reasoning_content") or "", True)):
        latest, i, dec = None, txt.find("{"), json.JSONDecoder()
        while i >= 0:
            try: x, fin = dec.raw_decode(txt, i)
            except (ValueError, RecursionError): i = txt.find("{", i + 1); continue
            if isinstance(x, dict) and isinstance(x.get("action"), str) and x["action"] in ACTION_SPECS and set(ACTION_SPECS[x["action"]][0]) - set(OPTIONAL_FIELDS.get(x["action"], ())) <= set(x): latest = x
            if final and latest is x and txt[fin:].strip(" \n\t`.*\"'"): latest = None      # only the final command in the reasoning counts: earlier commands are ideas the model may have discarded
            i = txt.find("{", fin)
        if latest: return latest
    return None

class Toolset:
    """request_spec = (item, per minute, external inputs). Defaults to the last requirements call from the AI."""
    def __init__(self, lookup, request_spec=None, limit_value=15):
        self.conveyor_belts = lookup.conveyor_belts      # the game session substitutes options it can also afford
        self.C, self.request_spec, self.limit_value, self.failed_ones, self.completed_work, self.notified, self.repeat_count = lookup, request_spec, limit_value, {}, False, False, 0; self.story = []; self.request_action = self.latest_entry = self.union = self.nearby_location = self.order_by_distance = None; self.request_specs = {}; self.item_list, self.completed_tasks, self.build_designs = [], set(), {}      # factories in a large request and which ones are already in place

    def execute_action(self, a):
        """Returns (text for the AI, build result or None)."""
        try:
            r = self._execute_action(a); self.story.append({"action_details": a, "outcome": r[0]}); return r
        except Exception as e:
            RESULTS.mkdir(exist_ok=True)
            with open(RESULTS / "errors.log", "a", encoding="utf-8") as f: f.write(f"{time.ctime()} {json.dumps(a, ensure_ascii=False, default=str)}\n{traceback.format_exc()}\n")
            return f"TOOL ERROR, not your fault ({type(e).__name__}). Try again or do it in another way.", None

    def _execute_action(self, a):
        q = a.get("action") if isinstance(a, dict) else None
        if not isinstance(q, str) or q not in FIELDS: return "That is not a valid action. Send one of: " + " | ".join(FORM.values()), None
        missing_now = [c for c in FIELDS[q] if a.get(c) in (None, "", [])]
        if missing_now: return f"{q} needs {' and '.join(missing_now)}. Format: {FORM[q]}", None
        if q == "search": return "; ".join(self.C.search_for(a["text"])) or "Nothing found. Search only the name of the item, in Spanish or English, without quantities.", None
        if q == "requirements":
            cad = {}; t = self.C.required_items(a["item"], a["per_min"], a.get("available"), cad); i = self.C.id(a["item"])
            if cad:
                build_section = lambda conveyor_belts: distribute_items(cad["sort_order"], cad["request_action"], cad["goes_in"], lambda x: self.C.crafting_machine(self.C.craft_recipe(x))[0], self.C.d["fluid_items"], self.C.placement_settings(), conveyor_belts); found_ones = self.conveyor_belts(); F, no = build_section(found_ones); t += text_body(F, no, cad["sort_order"])
                if (sin := [c for c in self.C.conveyor_belts() if c not in found_ones]) and text_body(*build_section(self.C.conveyor_belts()), cad["sort_order"]) != text_body(F, no, cad["sort_order"]): t += f"\nThis split does without {' and '.join(sin)}: there is too little in stock and it cannot be made by hand, only in a factory. With it the factories could be bigger."
                if not any(f["goes_out"] == i for f in self.item_list[:-1]): self.item_list, self.completed_tasks, self.build_designs, self.nearby_location = (F if len(F) > 1 else []), set(), {}, None      # asking about one part keeps the list intact
            if i and "From the final product down" in t:
                self.request_action = (i, float(a["per_min"]), cad["base"])       # external inputs named in the text itself, including coal
                self.request_specs.pop(i, None); self.request_specs[i] = self.request_action
            return t, None
        if q == "report_issue":
            # Save it with the most recent actual events so it can be replayed using more than the AI account.
            NOTICES.parent.mkdir(exist_ok=True)
            with open(NOTICES, "a", encoding="utf-8") as f: f.write(json.dumps({"when_at": time.strftime("%Y-%m-%d %H:%M:%S"), "issue_detail": a["problem"], "tests": a["evidence"], "request_spec": self.request_spec or self.request_action, "story": self.story[-8:]}, ensure_ascii=False, default=str) + "\n")
            self.notified = True
            return "REPORT SAVED for the developer. Do not build this order again. Now send \"answer\": tell the user honestly what happened.", None
        if q == "answer":
            # If the AI says "done" without building anything, warn once and accept if it insists.
            if self.completed_work or self.notified or not (self.request_spec or self.failed_ones or self.completed_tasks): return "", None
            self.notified = True
            if self.completed_tasks: return f"NOT FINISHED: {len(self.completed_tasks)} of {len(self.item_list)} factories are built. {self._touches()} If the rest really cannot be built, send \"answer\" again and say honestly which ones are missing.", None
            return "NOTHING IS BUILT YET, so the user has not received this message. Fix the plan and send \"build\". If it really cannot be built, send \"answer\" again and say so honestly.", None
        return self._build(a["steps"], a.get("near"))

    def _une(self):
        """Once all factories are built, the code connects them and tests the whole setup. It reports what happens either way."""
        self.union = None; fin = self.item_list[-1]; on_their_own = f" All {len(self.item_list)} factories work, each one tested on its own, but they are NOT joined to each other: "
        if (k := [f["goes_out"] for f in self.item_list if f["copy_count"] > 1]): return on_their_own + f"{', '.join(k)} needs several equal factories and the program cannot join those yet. Tell the user."
        self.union = u = une([{"goes_out": f["goes_out"], "build_design": self.build_designs[f["goes_out"]]} for f in self.item_list], fin["goes_out"], fin["per_minute"])
        if not u["ents"]: return on_their_own + "the program found no path for the belts and pipes between them. Tell the user."
        if not u["ok"]: return on_their_own + f"the program joined them, but together they deliver only {u['obtained']:g}/min of {fin['goes_out']} instead of {fin['per_minute']:g}. Tell the user."
        surplus_items = f" Unused by-products were drained in the test and need storage: {', '.join(f'{v:g}/min {k}' for k, v in u['secondary_products'].items())}." + (" For advanced-oil-processing without stalling, use the refinery action." if {"heavy-oil", "light-oil", "petroleum-gas"} & set(u["secondary_products"]) else "") if u.get("secondary_products") else ""
        return f" The program JOINED the {len(self.item_list)} factories with belts and pipes and tested them together in the simulator, fed only with {', '.join(sorted(u['raw_materials']))}: {u['obtained']:g}/min of {fin['goes_out']}, in {u['span_width']}x{u['span_height']} tiles.{surplus_items}"

    def _touches(self):
        f = next(f for f in self.item_list if f["goes_out"] not in self.completed_tasks)
        return f"Next factory: {f['per_minute']:.4g}/min {f['goes_out']}, making {' + '.join(f['makes_items'])}; from outside: {', '.join(f['goes_in'])}."

    def _build(self, plan_steps, nearby_location=None):
        ped = self.request_spec or self.request_action
        if not self.request_spec and isinstance(plan_steps, list):
            makes_items = {self.C.id(s["make"]) for s in plan_steps if isinstance(s, dict) and s.get("make")}
            f = next((f for f in reversed(self.item_list) if f["goes_out"] in makes_items), None)      # the factory on the list that makes the most advanced product in this plan
            if f: ped = (f["goes_out"], f["per_minute"], f["goes_in"])
            elif ped and ped[0] not in makes_items: ped = next((p for i, p in reversed(self.request_specs.items()) if i in makes_items), ped)      # the plan is for something the AI asked about before its latest request
        if not ped: return "Call requirements first, so I know which item, how many per minute and what is already available.", None
        build_section = not self.request_spec and any(f["goes_out"] == ped[0] for f in self.item_list)
        sort_order = (self.item_list[-1]["goes_out"], self.item_list[-1]["per_minute"]) if build_section else ped[:2]
        if nearby_location is not None or sort_order != self.order_by_distance: self.nearby_location, self.order_by_distance = nearby_location, sort_order
        plan_steps = [plan_steps] if isinstance(plan_steps, dict) else plan_steps; st, working_notes, bad_ones = [], [], []
        for i, s in enumerate(plan_steps if isinstance(plan_steps, list) else [], 1):
            if not isinstance(s, dict) or not s.get("make") or not s.get("machine"): return f"Step {i} needs \"make\" and \"machine\". Format: {FORM['build']}", None
            ent = s.get("inputs"); ent = [ent] if isinstance(ent, str) else ent if isinstance(ent, list) else None
            n, a = self.C.lee(s["make"]); m, b = self.C.lee(s["machine"], True); r = [self.C.lee(x) for x in ent or []]
            for t, ok in ((a, n in self.C.items), (b, m in self.C.d["machine_entities"]), *((y, x in self.C.items) for x, y in r)):
                if t: (working_notes if ok else bad_ones).append(t if ok else f"step {i}: {t}")
            st.append({"make": n, "machine": m, "count": s.get("count", 1), **({"inputs": [x for x, _ in r]} if ent else {})})
        note_text = (" " + " ".join(dict.fromkeys(working_notes))) if working_notes else ""
        if bad_ones: return "NOT BUILT: " + " ".join(dict.fromkeys(bad_ones)) + note_text, None
        o, n, mat = ped; key_name = json.dumps([st, o, n, sorted(mat or [])], sort_keys=True)      # reusing the plan for a different request counts as a new attempt
        if key_name in self.failed_ones:
            self.repeat_count += 1
            if self.repeat_count > 1: return "NOT BUILT: the same failed plan again. Stop building and send \"answer\": tell the user honestly what cannot be built and why. Reason: " + self.failed_ones[key_name], None
            return "NOT BUILT: this is exactly the same plan as before, so it fails for the same reason. Change it. " + self.failed_ones[key_name], None
        r, _ = place_section({"steps": st}, o, n, mat, self.limit_value, self.C.placement_settings(), self.conveyor_belts(), o == self.item_list[-1]["goes_out"]) if build_section else place_entity({"steps": st}, o, n, mat, self.limit_value, self.C.placement_settings(), self.conveyor_belts())
        if build_section and r["ok"]: note_text += " The program may add a few spare machines so that the joined factories keep the rate."
        note_text += (" Note: " + "; ".join(r["show_notices"]) + ".") if r.get("show_notices") else ""
        if r["ok"]:
            self.latest_entry, self.latest_request = r, (o, n)
            if self.item_list and any(f["goes_out"] == o for f in self.item_list):
                self.completed_tasks.add(o); self.build_designs[o] = r["build_design"]; self.failed_ones = {}; f = next(f for f in self.item_list if f["goes_out"] == o)
                if len(self.completed_tasks) < len(self.item_list):
                    return (f"FACTORY DONE ({len(self.completed_tasks)} of {len(self.item_list)}): it can deliver {r['obtained']:g}/min of {o}, and {n:g}/min were needed" + (f"; the user needs {f['copy_count']} equal ones, no need to build it again" if f["copy_count"] > 1 else "") + f".{note_text} {self._touches()} Send \"build\" for it."), r
            self.completed_work = True
            adjacent_to = self._une() if len(self.completed_tasks) > 1 else ""
            return (f"ORDER COMPLETE. The factory is built and works: it can deliver {r['obtained']:g}/min of {o}, and {n:g}/min were asked. Extra capacity is good: machines pause when the belt or pipe is full, so there is nothing to fix."
                    f"{note_text}{adjacent_to} Now send \"answer\": one or two sentences in Spanish."), r
        self.failed_ones[key_name] = r["report_text"].split("\n")[0][:700]
        return "NOT BUILT: " + self.failed_ones[key_name].rstrip(".") + "." + note_text, r
