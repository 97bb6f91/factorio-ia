"""Convert a layered design to tiles, test it in headless Factorio, and report any failures."""
import json, math, socket, struct, time, uuid
from . import config
CONVEYOR_BELTS = {"transport-belt": 450, "fast-transport-belt": 900, "express-transport-belt": 1350}   # items per minute per lane
MACHINES = {"stone-furnace": 2, "steel-furnace": 2, "electric-furnace": 3,
            "assembling-machine-1": 3, "assembling-machine-2": 3, "assembling-machine-3": 3, "chemical-plant": 3, "oil-refinery": 5}
UNDERGROUND = 10      # tiles skipped by a pipe to ground
INSERTER_ENTITIES = ("inserter", "long-handed-inserter", "fast-inserter")
N, E, S = 0, 4, 8
MATERIALS = {"iron-plate": ("iron-ore", "coal"), "iron-gear-wheel": ("iron-plate",), "electronic-circuit": ("iron-plate", "copper-plate")}


def lua_text(data_dir):
    """Data as a Lua long string with a closing delimiter absent from the data, so unusual names cannot break the command."""
    t, n = data_dir if isinstance(data_dir, str) else json.dumps(data_dir), 2
    while "]" + "=" * n + "]" in t: n += 1
    return f"[{'=' * n}[{t}]{'=' * n}]"


class Rcon:
    def __init__(self, port_number=None):
        self.port_number, self.s = port_number or config.port_number("simulator_rcon"), None
        self._connect_entities()

    def _connect_entities(self):
        self.close_session()
        try: self.s = socket.create_connection(("127.0.0.1", self.port_number), 10)
        except OSError as e: raise ConnectionError(f"Factorio is not responding on port {self.port_number}. Is it running? Try: python ia.py start") from e
        self.s.settimeout(60)
        try:
            self._env(3, config.rcon_key())
            if self._rec()[0] == -1:
                raise config.MissingAmount(f"Port {self.port_number} is in use by Factorio from another copy of this program. Stop it there with 'python ia.py stop' or change the ports in config.toml.")
        except BaseException:
            self.close_session(); raise

    def close_session(self):
        if self.s:
            try: self.s.close()
            except OSError: pass
            self.s = None

    def __del__(self):
        try: self.close_session()
        except Exception: pass

    def _env(self, entity_kind, txt):
        b = struct.pack("<ii", 1, entity_kind) + txt.encode() + b"\0\0"
        self.s.sendall(struct.pack("<i", len(b)) + b)

    def _n(self, n):
        b = b""
        while len(b) < n:
            c = self.s.recv(n - len(b))
            if not c:
                raise ConnectionError("Factorio closed the connection")
            b += c
        return b

    def _rec(self):
        b = self._n(struct.unpack("<i", self._n(4))[0])
        return struct.unpack("<i", b[:4])[0], b[8:-2].decode()

    def lua(self, code_text):
        """Run a command. If the connection drops, retry only if Factorio has yet to execute it. Running it twice would charge or place extra items."""
        mark = uuid.uuid4().int % 10 ** 12
        for i in range(3):
            try:
                if not self.s: self._connect_entities()
                if i:
                    self._env(2, "/silent-command rcon.print(_latest_ai or 0)")
                    if self._rec()[1].strip() == str(mark): break
                self._env(2, f"/silent-command _latest_ai='{mark}' {code_text}")
                return self._rec()[1]
            except TimeoutError:
                self.close_session(); raise
            except OSError:
                self.close_session()
                if i == 2: raise
                if i: time.sleep(.5)
        raise ConnectionError("the connection dropped after Factorio executed the command: the response was lost and the command will not be retried")

    def invoke_handler(self, f, data_dir=None):
        arg = "" if data_dir is None else ", " + lua_text(data_dir)
        code_text = f'rcon.print(remote.call("sandbox","{f}"{arg}))'
        # Factorio swallows the first command in a session (achievement warning) and returns an empty response.
        return self.lua(code_text) or self.lua(code_text)


class InvalidDesign(Exception):
    pass


def compile_plan(d):
    """Returns the entity list. Raises InvalidDesign with all errors together."""
    failures, ents, occupied_slots = [], [], {}
    layer_count = d.get("layer_count") if isinstance(d, dict) else None
    if not isinstance(layer_count, list) or not layer_count or not all(isinstance(c, dict) for c in layer_count):
        raise InvalidDesign("missing 'layer_count' list or the list contains non-object entries")

    def add_piece(map_tiles, e):
        for c in map_tiles:
            if c in occupied_slots:
                failures.append(f"{e['id']} overlaps {occupied_slots[c]}")
                return
        for c in map_tiles:
            occupied_slots[c] = e["id"]
        ents.append(e)

    widths = []
    for i, c in enumerate(layer_count, 1):
        if c.get("entity_kind") == "machine_entities":
            if c.get("crafting_machine") not in MACHINES:
                failures.append(f"layer {i}: unknown machine {c.get('crafting_machine')!r}")
            if type(c.get("amount_needed")) is not int or not 1 <= c["amount_needed"] <= 48:
                failures.append(f"layer {i}: 'amount_needed' must be an integer from 1 to 48")
            if "furnace" not in str(c.get("crafting_machine")) and not c.get("craft_recipe"):
                failures.append(f"layer {i}: missing 'craft_recipe'")
            if not isinstance(c.get("inserter_entities", []), list):
                failures.append(f"layer {i}: 'inserter_entities' must be a list")
            if type(c.get("column_index", 0)) is not int or c.get("column_index", 0) < 0:
                failures.append(f"layer {i}: 'column_index' must be an integer of 0 or greater")
            if not failures:
                widths.append(c.get("column_index", 0) + MACHINES[c["crafting_machine"]] * c["amount_needed"])
        elif c.get("entity_kind") == "conveyor_belt":
            if c.get("conveyor_belt", "transport-belt") not in CONVEYOR_BELTS:
                failures.append(f"layer {i}: unknown belt {c.get('conveyor_belt')!r}")
        else:
            failures.append(f"layer {i}: 'entity_kind' must be 'conveyor_belt' or 'machine_entities'")
    if failures:
        raise InvalidDesign("; ".join(failures))
    if not widths:
        raise InvalidDesign("there are no machine layers")
    segment_length = max(widths)

    # Heights: there is always a row of inserters between neighboring machine rows.
    y, inserter_rows = 0, {}
    heights = []
    for i, c in enumerate(layer_count):
        machine_box = c["entity_kind"] == "machine_entities"
        if machine_box or (i and layer_count[i - 1]["entity_kind"] == "machine_entities"):
            inserter_rows[i] = y          # row of inserters north of layer i
            y += 1
        heights.append(y)
        y += MACHINES[c["crafting_machine"]] if machine_box else 1
    if layer_count[-1]["entity_kind"] == "machine_entities":
        inserter_rows[len(layer_count)] = y

    power_poles = set()
    for i, c in enumerate(layer_count):
        nom, y0 = f"layer{i+1}", heights[i]
        if c["entity_kind"] == "conveyor_belt":
            source_point = {k: c[n] for k, n in (("1", "north_belt_lane"), ("2", "south_belt_lane")) if c.get(n)}
            for x in range(-2, segment_length + 2):
                e = {"name": c.get("conveyor_belt", "transport-belt"), "x": x + .5, "y": y0 + .5, "dir": E, "kind": "belt", "id": nom}
                if x == -2 and source_point:
                    e["source"] = source_point
                if x == segment_length + 1 and c.get("output_port"):
                    e["sink"] = True
                add_piece([(x, y0)], e)
            continue
        w, off = MACHINES[c["crafting_machine"]], c.get("column_index", 0)   # column_index: where the row starts
        for facing_side in ("north_side", "south_side"):
            layout_row = inserter_rows[i if facing_side == "north_side" else i + 1]
            ins = [k for k in c.get("inserter_entities", []) if isinstance(k, dict) and k.get("facing_side") == facing_side]
            unoccupied = [x for x in range(w) if x not in {t["x"] for t in c.get("pipe_entities", []) if t["facing_side"] == facing_side}]      # a pipe to ground leaves no room for an inserter; the last slot is for the pole
            if len(ins) > len(unoccupied) - 1:
                failures.append(f"{nom}: {len(unoccupied)-1} inserters fit per machine on the {facing_side} side, but you requested {len(ins)}")
                continue
            for m in range(c["amount_needed"]):
                for j, k in enumerate(ins):
                    if k.get("entity_kind", "inserter") not in INSERTER_ENTITIES or k.get("travel_direction") not in ("goes_in", "goes_out") or k.get("inserter_reach", 1) not in (1, 2) \
                            or k.get("route_detour", 0) not in (-1, 0, 1) or k.get("belt_lane") not in (None, "nearby_location", "far_side"):
                        failures.append(f"{nom}: badly defined inserter {k}")
                        break
                    collect_north = (facing_side == "north_side") == (k["travel_direction"] == "goes_in")
                    x = off + m * w + unoccupied[j]
                    # Reusing a slot occupied by the row above for direct insertion would cause an actual collision.
                    e = {"name": k.get("entity_kind", "inserter"), "x": x + .5, "y": layout_row + .5,
                        "dir": N if collect_north else S, "kind": "inserter",
                        "id": f"{nom}.m{m+1}.{facing_side}{j+1}({k['travel_direction']})"}
                    if k.get("inserter_reach", 1) != 1 or k.get("route_detour") or k.get("belt_lane") == "nearby_location":
                        # Adjustable inserter: 'inserter_reach' and 'route_detour' select the belt tile; 'belt_lane' selects the near or far lane.
                        s, al = -1 if facing_side == "north_side" else 1, k.get("inserter_reach", 1)
                        is_outside, machine_box = [k.get("route_detour", 0), s * al], [0, -s]
                        if k["travel_direction"] == "goes_in": e["pickup"], e["drop"] = is_outside, [0, -s * 1.2]
                        else: e["pickup"], e["drop"] = machine_box, [is_outside[0], s * (al + (-.2 if k.get("belt_lane") == "nearby_location" else .2))]
                    add_piece([(x, layout_row)], e)
                power_poles.add((off + m * w + unoccupied[-1], layout_row))
            power_poles.add((-2, layout_row))
            power_poles.update((x, layout_row) for x in range(off - 1, 0, -5))
        for k in c.get("inserter_entities", []):
            if not isinstance(k, dict) or k.get("facing_side") not in ("north_side", "south_side"):
                failures.append(f"{nom}: inserter missing north/south 'facing_side': {k}")
        for m in range(c["amount_needed"]):
            e = {"name": c["crafting_machine"], "x": off + m * w + w / 2, "y": y0 + w / 2, "dir": c.get("dir", N), "kind": "machine", "id": f"{nom}.m{m+1}"}
            if "furnace" not in c["crafting_machine"]:
                e["recipe"] = c["craft_recipe"]
            add_piece([(off + m * w + a, y0 + b) for a in range(w) for b in range(w)], e)
    for x, layout_row in sorted(power_poles):
        add_piece([(x, layout_row)], {"name": "small-electric-pole", "x": x + .5, "y": layout_row + .5, "dir": N, "id": f"pole{x},{layout_row}"})
    # Pipes: each machine runs its own pipe underground beneath inserters and belts to a header at the factory edge, one per fluid.
    above_side, below_side = min(*heights, *inserter_rows.values()), y + (layer_count[-1]["entity_kind"] == "machine_entities")
    general = {}
    for i, c in enumerate(layer_count):
        for t in c.get("pipe_entities", []):
            north_side = t["facing_side"] == "north_side"; h = general.setdefault((t["facing_side"], t["fluid_type"]), sum(l == t["facing_side"] for l, _ in general))
            s, nearby_location = -1 if north_side else 1, inserter_rows[i if north_side else i + 1]
            outputs_to = above_side - 1 - 2 * h if north_side else below_side + 2 * h
            if abs(outputs_to - nearby_location) > UNDERGROUND: failures.append(f"layer{i+1}: the {t['fluid_type']} pipe cannot reach underground")
            w, off = MACHINES[c["crafting_machine"]], c.get("column_index", 0)
            for m in range(c["amount_needed"]):
                x = off + m * w + t["x"]; nom = f"pipe {t['fluid_type']} layer{i+1}.m{m+1}"
                add_piece([(x, nearby_location)], {"name": "pipe-to-ground", "x": x + .5, "y": nearby_location + .5, "dir": S if north_side else N, "id": nom})
                add_piece([(x, outputs_to)], {"name": "pipe-to-ground", "x": x + .5, "y": outputs_to + .5, "dir": N if north_side else S, "id": nom})
            for x in range(-2, segment_length + 2):
                e = {"name": "pipe", "x": x + .5, "y": outputs_to + s + .5, "dir": N, "id": f"main pipe {t['fluid_type']}"}
                if x == -2 and t["material_flow"] == "input": e.update(name="infinity-pipe", source_point=t["fluid_type"])
                if x == segment_length + 1 and t["material_flow"] == "output": e["drain_point"] = True
                add_piece([(x, outputs_to + s)], e)
    f0 = min(inserter_rows.values())
    ents.append({"name": "electric-energy-interface", "x": -4, "y": f0 + 1, "dir": N, "id": "power_draw"})
    if failures:
        raise InvalidDesign("; ".join(dict.fromkeys(failures)))
    return ents


STATUS_CODES = {"working": "is_working", "normal": "is_working", "no_ingredients": "out of ingredients",
           "item_ingredient_shortage": "missing ingredients", "no_fuel": "out of fuel", "fluid_ingredient_shortage": "missing fluid", "full_output": "output full",
           "waiting_for_source_items": "nothing to pick up", "waiting_for_space_in_destination": "destination full",
           "no_power": "no power", "low_power": "low power", "no_recipe": "no recipe"}


def game_window(build_design, target_goal, per_minute):
    """Warm-up and measurement times (in ticks). Slow outputs need more time to fill the machines and produce at least 10 items."""
    k = sum(c["amount_needed"] for c in build_design["layer_count"] if c["entity_kind"] == "machine_entities" and target_goal in (c.get("craft_recipe"), c.get("output_product"))) or 1
    slow_mode = 3600 / max(per_minute, .05)
    return round(min(216000, max(7200, 5 * k * slow_mode))), round(min(108000, max(7200, 10 * slow_mode)))


def test_run(build_design, target_goal, per_minute, warm_up=None, take_measurement=None):
    """Test a design. Returns a dict with ok, obtained, and a text report for the AI."""
    try:
        ents = compile_plan(build_design)
        # An unknown item would crash the server, and using a disallowed item would be cheating.
        bad_ones = [c[k] for c in build_design["layer_count"] if c["entity_kind"] == "conveyor_belt" for k in ("north_belt_lane", "south_belt_lane")
                 if c.get(k) and c[k] not in MATERIALS[target_goal]]
        if bad_ones:
            raise InvalidDesign(f"raw material not available: {bad_ones}; allowed: {list(MATERIALS[target_goal])}. "
                "north_belt_lane and south_belt_lane are only for external inputs. Set them to null on a belt carrying machine output")
    except InvalidDesign as e:
        return {"ok": False, "obtained": 0, "report_text": f"DESIGN NOT BUILT: {e}"}
    v = game_window(build_design, target_goal, per_minute)
    come_out = {t["fluid_type"] for c in build_design["layer_count"] for t in c.get("pipe_entities", []) if t["material_flow"] == "output"}
    return simulate(ents, target_goal, per_minute, warm_up or v[0], take_measurement or v[1], come_out)


def simulate(ents, target_goal, per_minute, warm_up, take_measurement, come_out=()):
    """Build those entities in Factorio and measure the output. 'come_out': fluids expected in the output."""
    r = Rcon(); t0 = time.time(); own_values = None
    while True:
        if time.time() - t0 > 240:
            raise TimeoutError("the simulator has been busy or has failed to finish for 4 minutes")
        if not own_values:
            own_values = uuid.uuid4().hex
            resp = r.invoke_handler("start", {"entities": ents, "warm": warm_up, "measure": take_measurement, "id": own_values}).strip()
            if resp == "busy":            # another program is running a test: wait for our turn
                own_values = None; time.sleep(.3); continue
            if resp != "ok":
                return {"ok": False, "obtained": 0, "report_text": "DESIGN NOT BUILT: " + resp}
        t = r.invoke_handler("report", {"id": own_values})
        if not t.startswith("{"):
            raise RuntimeError("the simulator replied: " + t[:300])
        inf = json.loads(t)
        if inf["done"]:
            break
        if inf.get("lost_one"): own_values = None   # someone overwrote the test, so run it again
        time.sleep(.2)
    elapsed_minutes = take_measurement / 3600
    delivered_amount = dict(inf["delivered"]) if inf["delivered"] else {}
    completed_work = round(delivered_amount.pop(target_goal, 0) / elapsed_minutes, 1)
    sub = {k: round(delivered_amount.pop(k) / elapsed_minutes, 1) for k in list(delivered_amount) if k in come_out}      # other fluids from the same recipe
    lin = [f"Delivered at output: {completed_work}/min of {target_goal} (target {per_minute}/min)."]
    if inf["errors"]:
        lin.append("Build errors: " + "; ".join(inf["errors"]))
    if delivered_amount:
        lin.append("Unexpected items also reaching the output: " + ", ".join(f"{k} {v/elapsed_minutes:.0f}/min" for k, v in delivered_amount.items()))

    def pct(st):
        return ", ".join(f"{STATUS_CODES.get(k, k)} {100*v//inf['samples']}%" for k, v in sorted(st.items(), key=lambda z: -z[1]))
    lin.append("Machines:")
    for m in inf["machines"]:
        inv = ", ".join(f"{k} {v}" for k, v in m["inv"].items()) if m["inv"] else "nothing_found"
        lin.append(f"- {m['id']}: {pct(m['st'])}; inside: {inv}")
    lin.append("Insertadores:")
    for m in inf["inserters"]:
        lin.append(f"- {m['id']}: {pct(m['st'])}" + (f"; holding {m['held']}" if m.get("held") else ""))
    lin.append("Belts at end of test (north lane | south lane):")
    for k, v in sorted(inf["belts"].items()):
        lin.append(f"- {k}: " + " | ".join(", ".join(f"{a} {b}" for a, b in l.items()) if l else "empty_text" for l in v))
    # Periodic sampling can miss at most one item at each end of the measurement window.
    return {"secondary_products": sub, "ok": completed_work > 0 and completed_work + (per_minute * .01 if target_goal in come_out else 1 / elapsed_minutes) >= per_minute and not delivered_amount and not inf["errors"], "obtained": completed_work,
            "elapsed_secs": round(time.time() - t0, 1), "report_text": "\n".join(lin)}
