"""Trains: verify the layouts and check that a live line loads, crosses a wall and belt, and unloads safely."""
import math, time
from factorio_ia import trains as T

def station_blueprints(check_that):
    """Without the game: the track connects the two stations, avoids obstacles, and crosses walls and belts only on straight sections."""
    a, b = (0, 1, 4), (200, 101, 12); wall_section = {(x, y): None for x in (90, 91, 92) for y in range(-300, 400)}; conveyor_belt = {(120, y): 4 for y in range(-300, 400)}; fluid_pipe = {(x, 60): 0 for x in range(-300, 500)}; crosses_track = {**wall_section, **conveyor_belt, **fluid_pipe}; stone_item = {(x, y) for x in range(40, 50) for y in range(-40, 60)}
    r = T.trace_route(a, {b: 0}, lambda c: c in stone_item, lambda p: -100 < p[0] < 300 and -200 < p[1] < 300, crosses_track); check_that("trains: route exists", r and r[0] == b, r)
    if r:
        P, K, _ = T.components(r[1]); d = {(e["x"] + i, e["y"] + j): e["dir"] for e in P if e["name"] == "straight-rail" for i in (-1, 0) for j in (-1, 0)}
        check_that("trains: routes around obstacles", not set(K) & stone_item); check_that("trains: the track does not cross itself", len(set(K)) == len(K)); check_that("trains: crosses walls and belts straight and perpendicularly", all(c in d and crosses_track[c] in (None, d[c]) for c in K if c in crosses_track)); check_that("trains: crosses the wall", any(c in wall_section for c in K))
        check_that("trains: each piece starts where the previous one ends", _continue_play(r[1], a, b))
    check_that("trains: reports when there is no route", T.trace_route(a, {b: 0}, lambda c: c[0] == 60, lambda p: -100 < p[0] < 300 and -200 < p[1] < 300) is None)
    for s in (4, 12):
        for load_amount in (True, False):
            e = T.train_station(1000, 501, s, load_amount, "transport-belt", "inserter", "small-electric-pole", 2.5, "iron-chest"); X, Y, w, h = T.station_box(1000, 501, s); L = [(q["x"], q["y"]) for q in e["ents"]]
            check_that(f"trains: station {s} {load_amount} fits in its box without reusing a tile", all(X <= x <= X + w and Y <= y <= Y + h for x, y in L) and len(set(L)) == len(L), e["ents"])
    # four-way junction: right-hand running, chain signals at entrances, and rail signals at exits
    from factorio_ia import rail_network as R
    c_ = (101, 51); P = R.rail_crossing(c_); K = R.crossing_gap(c_); check_that("trains: the junction fits in its gap", all((int(e["x"]), int(e["y"])) in K for e in P)); check_that("trains: the junction is symmetrical on all four sides", len(P) % 4 == 0 and {(e["name"], *R._mas(c_, T.rotate_entity(e["x"] - 101, e["y"] - 51, 4))) for e in P} == {(e["name"], e["x"], e["y"]) for e in P})
    for d in T.PLAN_STEPS: S = [e for e in R.inserter_arm(c_, d) if "signal" in e["name"]]; check_that(f"trains: junction arm {d}", sorted((e["name"], e["dir"]) for e in S) == sorted([("rail-chain-signal", d), ("rail-signal", (d + 8) % 16)]), S)
    # choose the cheapest researched station inserter that can fill the belt
    class Y(T.TrainManager):
        def L(self, s): return self.pile
    y = Y.__new__(Y)
    for pile, found_ones_, conveyor_belt, goes_out in (("1 1", (), "transport-belt", ("inserter", 612)), ("1 1", ("fast-inserter",), "transport-belt", ("fast-inserter", 1788)), ("2 3", ("fast-inserter",), "transport-belt", ("inserter", 1224)),
                                    ("1 2", ("fast-inserter", "bulk-inserter"), "express-transport-belt", ("bulk-inserter", 3576)), ("2 3", ("fast-inserter", "bulk-inserter"), "express-transport-belt", ("fast-inserter", 3576)), ("3 11", ("fast-inserter",), "fast-transport-belt", ("fast-inserter", 5364))):
        y.pile = pile; q = y._inserter_arm(lambda i, n: i in found_ones_, conveyor_belt); check_that(f"trains: inserter with stack size {pile} and {conveyor_belt}", q == goes_out, q)
def _continue_play(C, a, b):
    s = a
    for t in C:
        if t[1:4] != s: return False
        x, y, d = s; s = (x + T.PLAN_STEPS[d][0], y + T.PLAN_STEPS[d][1], d) if t[0] == "r" else (x + T.TURNS[d, t[4]][2][0], y + T.TURNS[d, t[4]][2][1], T.TURNS[d, t[4]][3])
    return s == (b[0], b[1], (b[2] + 8) % 16)

def route_line(J, check_that):
    """In a fresh game: all research done, ample materials, a distant ore patch, and a wall with a belt in the way."""
    W = J.W; W.networks_ = False; S = "local s,f=game.surfaces.nauvis,game.forces.player "
    def h(a, good_entries, **k): r = J.execute_action({"action": a, **k}); check_that(f"trains: {a} {k}", r.startswith(good_entries), r); return r
    W.L(S + '''s.request_to_generate_chunks({180,0},9) s.force_generate_chunk_requests() f.chart(s,{{-100,-200},{460,200}}) for _,e in pairs(s.find_entities_filtered{area={{-60,-160},{440,160}}}) do if e.force.name~="player" then e.destroy() end end
     local t={} for x=-60,440 do for y=-160,160 do if s.get_tile(x,y).collides_with("water_tile") then t[#t+1]={name="landfill",position={x,y}} end end end s.set_tiles(t)
     for _,e in pairs(s.find_entities_filtered{name="iron-ore"}) do e.destroy() end f.research_all_technologies() for x=300,340 do for y=-6,6 do s.create_entity{name="iron-ore",position={x,y},amount=5000} end end for y=-150,150 do for x=150,151 do s.create_entity{name="stone-wall",position={x+.5,y+.5},force=f} end s.create_entity{name="transport-belt",position={140.5,y+.5},direction=8,force=f} end
     local c=0 for n,q in pairs{rail=600,locomotive=4,["cargo-wagon"]=4,["train-stop"]=4,coal=800,["fast-inserter"]=60,["steel-chest"]=60,["medium-electric-pole"]=80,["big-electric-pole"]=40,["small-electric-pole"]=40,["transport-belt"]=900,["underground-belt"]=60,gate=60,["electric-mining-drill"]=40,["fast-transport-belt"]=200,splitter=10} do local e for i=1,10 do if q>0 then e=s.create_entity{name="steel-chest",position={-50.5+c,-150.5},force=f} c=c+1 q=q-e.insert{name=n,count=q} end end end rcon.print(c)''')
    J.C.refresh_lookup(); wall_sections = lambda: W.L(S + 'local o={} for _,n in pairs{"stone-wall","gate","transport-belt","underground-belt"} do o[#o+1]=n.."="..s.count_entities_filtered{name=n,area={{138,-160},{153,160}}} end rcon.print(table.concat(o," "))')
    before_state = wall_sections(); h("mine", "PLACED", item="iron-ore", per_min=600); m = list(W.F)[-1]
    # fuel chests for a different line are nearby and coal is scarce; distribute only what is available
    ox, oy = W.F[m]["goes_out"]["c"]; C = [[ox + i, oy + j] for i, j in ((-12, -14), (-10, -14), (-12, 14), (-10, 14))]; W.mod("components", ents=[{"name": "steel-chest", "x": x + .5, "y": y + .5, "coal_item": True} for x, y in C]); coal_item = lambda: int(W.L(S + 'local n=0 for _,e in pairs(s.find_entities_filtered{force=f,type={"container","locomotive"}}) do n=n+e.get_item_count("coal") end rcon.print(n)')) + W.mod("craft_materials").get("coal", 0) - int(W.L(S + 'local n=0 for _,e in pairs(s.find_entities_filtered{force=f,type="container"}) do n=n+e.get_item_count("coal") end rcon.print(n)')) + sum(int(W.L(S + 'rcon.print(s.find_entities_filtered{position={%s,%s},radius=.3,type="container"}[1].get_item_count("coal"))' % (x + .5, y + .5))) for x, y in C)
    c0 = coal_item(); r = h("train", "PLACED", **{"from": m, "near": "base"})
    if not r.startswith("PLACED"): return
    t = list(W.F)[-1]; c1 = coal_item() + W.mod("check_train", train_stop=W.F[t]["train_stop"], coal_item=W.F[t]["coal_item"])["reserve_stock"]; check_that("trains: conserves coal and keeps it out of chests on another line", c1 == c0 and all(W.L(S + 'rcon.print(s.find_entities_filtered{position={%s,%s},radius=.3,type="container"}[1].get_item_count("coal"))' % (x + .5, y + .5)) == "0" for x, y in C), (c0, c1)); W.L(S + 'for _,p in pairs{%s} do s.find_entities_filtered{position=p,radius=.3,type="container"}[1].destroy() end rcon.print(1)' % ",".join(f"{{{x}+.5,{y}+.5}}" for x, y in C))
    en = wall_sections(); check_that("trains: crosses the wall through gates and the belt runs underground", "gates" in r and "gate=4" in en and "underground-belt=2" in en, (en, r[:700]))
    x, y = W.F[t]["area_box"][:2]; W.L(S + 'for _,p in pairs(s.find_entities_filtered{type="electric-pole"}) do local q=s.find_non_colliding_position("electric-energy-interface",p.position,3,.5) if q then local e=s.create_entity{name="electric-energy-interface",position=q,force=f} e.electric_buffer_size=1e9 e.power_production=1e7 e.energy=1e9 end end rcon.print(1)')
    for q in (m, t): W.F[q]["connected_items"].append("power")
    W.save_game(); J.run_for(5); v = W.mod("check_train", train_stop=W.F[t]["train_stop"]); check_that("trains: loads, travels, and unloads", v.get("unloaded", 0) > 300 and v["trains"] == 1 and not v["foreign_entities"], v); check_that("trains: runs without issues", not W.check_train(t)[1], W.check_train(t))
    h("train", "NOT DONE", **{"from": m, "near": "base"}); h("train", "NOT DONE", **{"from": t, "near": "base"}); h("feed", "FED", item="coal", count=20, to=t); h("feed", "NOT DONE", item="iron-ore", count=20, to=t)
    v = W.mod("check_train", train_stop=W.F[t]["train_stop"]); en_ = int(W.L(S + 'local n=0 for _,e in pairs(s.find_entities_filtered{type="container",force=f}) do n=n+e.get_item_count("coal") end rcon.print(n)'))
    check_that("trains: coal in locomotive fuel chests does not count as stock", v["reserve_stock"] >= 20 and W.mod("craft_materials").get("coal", 0) == en_ - v["reserve_stock"], (v, en_, W.mod("craft_materials").get("coal")))
    W.L(S + 'for _,e in pairs(s.find_entities_filtered{type="locomotive"}) do e.get_fuel_inventory().clear() e.get_fuel_inventory().insert{name="coal",count=12} end for _,e in pairs(s.find_entities_filtered{type="container",force=f}) do e.remove_item{name="iron-ore",count=99999} end rcon.print(1)'); J.run_for(6); w = W.mod("check_train", train_stop=W.F[t]["train_stop"]); check_that("trains: the station refuels the train", w["reserve_stock"] < v["reserve_stock"] and not w["low_amount"], (v, w))
    W.L(S + 'for _,e in pairs(s.find_entities_filtered{type="locomotive"}) do e.get_fuel_inventory().clear() e.get_fuel_inventory().insert{name="coal",count=6} end for _,e in pairs(s.find_entities_filtered{type="container",force=f}) do e.remove_item{name="coal",count=99999} end rcon.print(1)'); J.run_for(6); w = W.check_train(t); check_that("trains: waits at the station and warns when fuel is too low for the trip", "wait_station" in w[0] and "feed coal" in w[1], w)
    W.L(S + 'local c=s.find_entities_filtered{name="steel-chest",force=f}[1] c.insert{name="coal",count=400} rcon.print(1)'); h("feed", "FED", item="coal", count=300, to=t); J.run_for(3)
    px, py = W.F[t]["train_stop"]; W.L(S + 'local p=s.find_entities_filtered{type="train-stop",position={%s,%s},radius=1}[1] local r=p.connected_rail local k=p.direction==12 and -1 or 1 for i=1,6 do s.create_entity{name="straight-rail",position={r.position.x+2*k*i,r.position.y},direction=4,force=f} end s.create_entity{name="locomotive",position={r.position.x+8*k,r.position.y},direction=4,force=f} rcon.print(1)' % (px, py))
    J.run_for(.2); check_that("trains: detects a foreign track and train, and stops its own train", "DANGER" in W.check_train(t)[1] and "manual" in W.check_train(t)[0], W.check_train(t))
    h("dismantle", "NOT DONE", factory=t); check_that("trains: leaves the other train alone and keeps the line intact", W.L(S + 'local n=0 for _,e in pairs(s.find_entities_filtered{type="locomotive"}) do if #e.train.carriages==1 then n=n+1 end end rcon.print(n)') == "1" and t in W.F and W.mod("check_train", train_stop=W.F[t]["train_stop"]).get("trains") == 2, W.check_train(t))
    W.L(S + 'for _,e in pairs(s.find_entities_filtered{type="locomotive"}) do if #e.train.carriages==1 then e.destroy() end end rcon.print(1)'); h("dismantle", "DISMANTLED", factory=t); check_that("trains: removing the line restores the wall and belt", wall_sections() == before_state, wall_sections()); check_that("trains: no trains remain", W.L(S + 'rcon.print(s.count_entities_filtered{type={"locomotive","cargo-wagon"}})') == "0")

def bad_rail_crossings(W):
    """Independently check each crossing by walking backward along each track to its first signal. Returns (signals that are missing, facing backward, or of the wrong type; number of entrances checked)."""
    d = W.J('''local s=game.surfaces.nauvis local o={r={},s={},c={}} for _,e in pairs(s.find_entities_filtered{type={"straight-rail","curved-rail-a","curved-rail-b"}}) do local q={} for _,k in pairs(defines.rail_direction) do for _,z in pairs(defines.rail_connection_direction) do if z~=defines.rail_connection_direction.none then local v=e.get_connected_rail{rail_direction=k,rail_connection_direction=z} if v then q[#q+1]=v.unit_number end end end end o.r[#o.r+1]={e.unit_number,e.position.x,e.position.y,e.direction,e.name,q} end
     for _,e in pairs(s.find_entities_filtered{type={"rail-signal","rail-chain-signal"}}) do local q={} for _,v in pairs(e.get_connected_rails()) do q[#q+1]=v.unit_number end o.s[#o.s+1]={e.name,e.position.x,e.position.y,e.direction,q} end rcon.print(helpers.table_to_json(o))''')
    R = {r[0]: r for r in d["r"]}; location = {}; wrong_ones = []; origin = {}; seen_items = 0
    for n, x, y, k, q in d["s"]:
        for u in q or []: origin.setdefault(u, []).append((n, x, y, k))
    for r in R.values():
        if r[4] == "straight-rail": location.setdefault((r[1], r[2]), []).append(r)
    is_inside = [f["center_point"] for f in W._network_crossings().values()]; V = {0: (0, -1), 4: (1, 0), 8: (0, 1), 12: (-1, 0)}
    for (x, y), P in location.items():
        if len({p[3] for p in P}) < 2 or any(abs(x - a) < 18 and abs(y - b) < 18 for a, b in is_inside): continue
        for p in P:
            # track direction: its opposite-direction partner is always on the left
            sent = next((s for s in ((0, 8) if p[3] == 0 else (4, 12)) if any(q[3] == p[3] for q in location.get((x + T.rotate_entity(-4, 0, s)[0], y + T.rotate_entity(-4, 0, s)[1]), []))), None)
            if sent is None: wrong_ones.append((x, y, "unpaired")); continue
            ant, act = None, p; behind_point = V[(sent + 8) % 16]; before_state = [u for u in p[5] if (R[u][1] - x) * behind_point[0] + (R[u][2] - y) * behind_point[1] > 0]; prim = True; seen_one = {p[0]}
            while before_state:
                sig, act = act, R[before_state[0]]; va = (sig[1] - act[1], sig[2] - act[2]); seen_one.add(act[0]); S = [q for q in origin.get(act[0], ()) if q[3] is not None]
                if S: seen_items += 1; any(q[0] == "rail-chain-signal" and -math.sin(q[3] * math.pi / 8) * va[0] + math.cos(q[3] * math.pi / 8) * va[1] > 0 for q in S) or wrong_ones.append((x, y, *S[0])); break
                before_state = [u for u in act[5] if u not in seen_one]
            else: wrong_ones.append((x, y, "no signal before crossing"))
    return wrong_ones, seen_items
def red(J, check_that):
    """Three lines on a network with roundabouts: trains share rails safely and stop when the network changes."""
    W = J.W; S = "local s,f=game.surfaces.nauvis,game.forces.player "; V = {"iron-ore": (380, 0), "copper-ore": (300, -260), "coal": (300, 260)}
    def h(a, good_entries, **k): r = J.execute_action({"action": a, **k}); check_that(f"red: {a} {k}", r.startswith(good_entries), r); return r
    W.L(S + '''s.request_to_generate_chunks({150,0},14) s.force_generate_chunk_requests() f.chart(s,{{-290,-440},{590,440}}) for _,e in pairs(s.find_entities_filtered{area={{-290,-440},{590,440}}}) do if e.force.name~="player" then e.destroy() end end
     local t={} for _,q in pairs(s.find_tiles_filtered{area={{-290,-440},{590,440}},collision_mask="water_tile"}) do t[#t+1]={name="landfill",position=q.position} end s.set_tiles(t) f.research_all_technologies()
     local c=0 for n,q in pairs{rail=5000,locomotive=20,["cargo-wagon"]=20,["train-stop"]=12,coal=4000,["fast-inserter"]=200,["steel-chest"]=120,["medium-electric-pole"]=250,["big-electric-pole"]=200,["small-electric-pole"]=60,["transport-belt"]=1500,["underground-belt"]=40,["rail-signal"]=300,["rail-chain-signal"]=80,["electric-mining-drill"]=50} do while q>0 do local e=s.create_entity{name="steel-chest",position={-60.5+c%20,-20.5-math.floor(c/20)},force=f} c=c+1 q=q-e.insert{name=n,count=q} end end rcon.print(c)''')
    for i, (x, y) in V.items(): W.L(S + 'for x=-20,20 do for y=-6,6 do s.create_entity{name="%s",position={%d+x,%d+y},amount=20000} end end rcon.print(1)' % (i, x, y))
    J.C.refresh_lookup(); L = []
    for i in V: h("mine", "PLACED", item=i, per_min=600); m = list(W.F)[-1]; r = h("train", "PLACED", **{"from": m, "near": "base"}); k = list(W.F)[-1]; check_that(f"network: the line for {i} joins the network", W.F[k].get("red"), r[-900:]); L.append((m, k))
    if not all(W.F[k].get("red") for _, k in L): return
    check_that("network: one network for all three lines", len({W._root(k) for _, k in L}) == 1, {k: W._root(k) for _, k in L})
    W.L(S + 'for _,p in pairs(s.find_entities_filtered{type="electric-pole"}) do local q=s.find_non_colliding_position("electric-energy-interface",p.position,3,.5) if q then local e=s.create_entity{name="electric-energy-interface",position=q,force=f} e.electric_buffer_size=1e9 e.power_production=1e7 e.energy=1e9 end end rcon.print(1)')
    for q in L: [W.F[n]["connected_items"].append("power") for n in q]
    W.save_game(); J.run_for(8); ve = lambda k: W.mod("check_train", train_stop=W.F[k]["train_stop"], red=W._planned(W._root(k)))
    for _, k in L: v = ve(k); check_that(f"network: {k} unloads without issues", v.get("unloaded", 0) > 300 and not W.check_train(k)[1], (v, W.check_train(k)))
    wrong_ones, seen_items = bad_rail_crossings(W); cor = sum(len(f.get("cutoffs", ())) for f in W.F.values()); check_that("network: a correctly facing chain signal precedes every track crossing", not wrong_ones and (seen_items > 0) == (cor > 0), (wrong_ones, seen_items, cor)); print(f"      track crossings: {cor}, entrances checked: {seen_items}", flush=True)
    # status reports a severed pole at the distant station even if the local one has power
    k = L[1][1]; W.L(S + 'for _,e in pairs(s.find_entities_filtered{type={"electric-energy-interface","electric-pole"},position={%s,%s},radius=60}) do if e.type=="electric-pole" then storage_p=storage_p or {} storage_p[#storage_p+1]={name=e.name,position=e.position,force=f} end end for _,q in pairs(storage_p) do s.find_entities_filtered{name=q.name,position=q.position,radius=.1}[1].destroy() end rcon.print(#storage_p)' % tuple(W.F[k]["train_stop"])); W.instant(); r = J.failures().get(k, ""); check_that("network: reports unpowered inserters at the distant station", "get no electricity" in r or "have no electricity" in r, r)
    W.L(S + 'for _,q in pairs(storage_p) do s.create_entity(q) end rcon.print(1)'); W.instant()
    k = L[1][1]; q = W.L(S + 'local e=s.find_entities_filtered{type="rail-chain-signal"}[1] storage_q={name=e.name,position=e.position,direction=e.direction,force=f} e.destroy() rcon.print(1)'); check_that("network: one missing signal stops every train", all("DANGER" in W.check_train(n)[1] and "manual" in W.check_train(n)[0] for _, n in L), W.check_train(k))
    W.L(S + 's.create_entity(storage_q) rcon.print(1)'); check_that("network: trains resume automatically when the signal is replaced", not W.check_train(k)[1] and "manual" not in W.check_train(k)[0], W.check_train(k))
    # a regular rail signal in place of a chain signal leaves the count intact but changes the protection
    change_setting = lambda n: W.L(S + 'local e=s.find_entities_filtered{type={"rail-signal","rail-chain-signal"},position=storage_q.position,radius=.3}[1] e.destroy() local q={} for a,b in pairs(storage_q) do q[a]=b end q.name="%s" s.create_entity(q) rcon.print(1)' % n)
    change_setting("rail-signal"); check_that("network: a regular signal in a chain signal slot also stops every train", all("DANGER" in W.check_train(n)[1] and "manual" in W.check_train(n)[0] for _, n in L), W.check_train(k)); change_setting("rail-chain-signal"); check_that("network: trains resume with the chain signal", not W.check_train(k)[1], W.check_train(k))
    # break the track in front of a station: every train brakes immediately, even on the isolated section, and resumes after repair
    px, py = W.F[k]["train_stop"]; r = W.L(S + 'local a=s.find_entities_filtered{type="train-stop",position={%s,%s},radius=.5}[1] local v,c={},{a.connected_rail} local r while #c>0 do r=table.remove(c,1) v[r.unit_number]=true if r.name=="straight-rail" and math.abs(r.position.x-a.position.x)>50 then break end for _,d in pairs(defines.rail_direction) do for _,z in pairs(defines.rail_connection_direction) do if z~=defines.rail_connection_direction.none then local q=r.get_connected_rail{rail_direction=d,rail_connection_direction=z} if q and not v[q.unit_number] then c[#c+1]=q end end end end end r.die("enemy") local n,m=0,0 for _,t in pairs(game.train_manager.get_trains{surface=s}) do n=n+1 if t.manual_mode and t.speed==0 then m=m+1 end end rcon.print(m.." of "..n)' % (px, py))
    check_that("network: a broken track makes all trains brake immediately", r.split(" of ")[0] == r.split(" of ")[1] != "0", r); J.run_for(.05); check_that("network: trains stay stopped until the track is restored", all("DANGER" in W.check_train(n)[1] or "train" in W.check_train(n)[1] for _, n in L) and W.L(S + 'local m=0 for _,t in pairs(game.train_manager.get_trains{surface=s}) do if not t.manual_mode then m=m+1 end end rcon.print(m)') == "0", [W.check_train(n) for _, n in L])
    h("repair", "REPAIRED"); check_that("network: trains resume automatically after track repair", not any(W.check_train(n)[1] for _, n in L) and W.L(S + 'local m=0 for _,t in pairs(game.train_manager.get_trains{surface=s}) do if t.manual_mode then m=m+1 end end rcon.print(m)') == "0", [W.check_train(n) for _, n in L])
    rot = W._root(k); h("dismantle", "NOT DONE", factory=rot); h("dismantle", "DISMANTLED", factory=k); check_that("network: other lines stay running when one is removed", not any(W.check_train(n)[1] for _, n in L if n != k), [W.check_train(n) for _, n in L if n != k])
    J.run_for(3); h("train", "PLACED", **{"from": L[1][0], "near": "base"}); k = list(W.F)[-1]; check_that("network: the new line reuses the free branch", W.F[k].get("red") and not W.check_train(k)[1], W.check_train(k))

def dos(J, check_that):
    """Two mines on one line: each fills one wagon, and the unloading belt carries the output of both."""
    W = J.W; S = "local s,f=game.surfaces.nauvis,game.forces.player "
    def h(a, good_entries, **k): r = J.execute_action({"action": a, **k}); check_that(f"two mines: {a} {k}", r.startswith(good_entries), r); return r
    W.L(S + '''s.request_to_generate_chunks({150,0},14) s.force_generate_chunk_requests() f.chart(s,{{-290,-440},{590,440}}) for _,e in pairs(s.find_entities_filtered{area={{-290,-440},{590,440}}}) do if e.force.name~="player" then e.destroy() end end
     local t={} for _,q in pairs(s.find_tiles_filtered{area={{-290,-440},{590,440}},collision_mask="water_tile"}) do t[#t+1]={name="landfill",position=q.position} end s.set_tiles(t) f.research_all_technologies()
     for _,q in pairs{{380,-30,"iron-ore"},{380,30,"iron-ore"},{380,110,"coal"}} do for x=-20,20 do for y=-6,6 do s.create_entity{name=q[3],position={q[1]+x,q[2]+y},amount=20000} end end end
     local c=0 for n,q in pairs{rail=4000,wood=50,pipe=50,locomotive=8,["cargo-wagon"]=8,["train-stop"]=4,coal=2000,["fast-inserter"]=100,["steel-chest"]=60,["medium-electric-pole"]=250,["big-electric-pole"]=200,["small-electric-pole"]=60,["transport-belt"]=600,["underground-belt"]=60,["fast-transport-belt"]=100,["fast-splitter"]=4,["rail-signal"]=200,["rail-chain-signal"]=60,["electric-mining-drill"]=80} do while q>0 do local e=s.create_entity{name="steel-chest",position={-60.5+c%20,-20.5-math.floor(c/20)},force=f} c=c+1 q=q-e.insert{name=n,count=q} end end rcon.print(c)''')
    J.C.refresh_lookup()
    for i in ("iron-ore", "iron-ore", "coal"): h("mine", "PLACED", item=i, per_min=600)
    a, b, c = list(W.F); r = J.execute_action({"action": "train", "from": f"{a},{c}", "near": "base"}); check_that("two mines: keeps materials separate", r.startswith("NOT DONE") and "single material" in r, r)
    r = h("train", "PLACED", **{"from": f"{a},{b}", "near": "base"}); k = list(W.F)[-1]; f = W.F[k]
    if f["site_kind"] != "train": return
    check_that("two mines: joins the network", f.get("red"), r[-900:])
    check_that("two mines: adds both outputs and chooses a belt with enough capacity", f["per_minute"] > 1100 and f["goes_out"]["entity_kind"] == "fast-transport-belt" and W.F[a]["destination_site"] == W.F[b]["destination_site"] == k, (f["per_minute"], f["goes_out"], r[-700:]))
    W.L(S + 'for _,p in pairs(s.find_entities_filtered{type="electric-pole"}) do local q=s.find_non_colliding_position("electric-energy-interface",p.position,3,.5) if q then local e=s.create_entity{name="electric-energy-interface",position=q,force=f} e.electric_buffer_size=1e9 e.power_production=1e7 e.energy=1e9 end end rcon.print(1)')
    for n in (a, b, k): W.F[n]["connected_items"].append("power")
    # measure actual output with a loader and chest at the end of the unloading belt
    x, y = f["goes_out"]["c"]; W.save_game(); W.L(S + 'local e=s.create_entity{name="express-loader",position={%s,%s},direction=4,type="input",force=f} local q=s.create_entity{name="infinity-chest",position={%s,%s},force=f} q.remove_unfiltered_items=true rcon.print(e and 1 or 0)' % (x + 2, y + .5, x + 3.5, y + .5))
    count_items = lambda: int(W.L(S + 'rcon.print(f.get_item_production_statistics(s).get_input_count("iron-ore"))'))
    is_inside = lambda: int(W.L(S + 'local n=0 for _,e in pairs(s.find_entities_filtered{force=f,type={"container","cargo-wagon","inserter","transport-belt","underground-belt","splitter","loader"}}) do if e.type=="inserter" then local h=e.held_stack if h.valid_for_read and h.name=="iron-ore" then n=n+h.count end elseif e.type:find("belt") or e.type=="splitter" or e.type=="loader" then for l=1,e.get_max_transport_line_index() do n=n+e.get_transport_line(l).get_item_count("iron-ore") end else n=n+e.get_item_count("iron-ore") end end rcon.print(n)'))
    J.run_for(12); m = [count_items(), W.mod("check_train", train_stop=f["train_stop"], red=W._planned(W._root(k)) if f.get("red") else None)]; g0 = is_inside(); J.run_for(6); g1 = is_inside(); goes_out = (count_items() - m[0] - (g1 - g0)) / 6      # ore mined minus ore still in transit gives the actual unloaded amount
    v = W.J(S + 'local o={} for _,t in pairs(game.train_manager.get_trains{}) do for i,w in pairs(t.cargo_wagons) do o[#o+1]=w.get_item_count("iron-ore") end end rcon.print(helpers.table_to_json(o))')
    check_that("two mines: delivers the promised output without halting either mine", goes_out > .9 * f["per_minute"], (goes_out, f["per_minute"], v, W.check_train(k))); check_that("two mines: runs without issues", not W.check_train(k)[1], W.check_train(k))

if __name__ == "__main__":
    import sys
    from factorio_ia import game_server
    from factorio_ia.game_player import GameSession
    F = []; n = [0]; t0 = time.time()
    def check_that(q, b, det=""): n[0] += 1; b or (F.append(q), print("   FAIL ", q, str(det)[:700], flush=True))
    station_blueprints(check_that)
    for q in (route_line, red, dos):      # python -m tests.trains route_line|red  to run just one
        if "--quick" not in sys.argv and (q.__name__ in sys.argv or len(sys.argv) == 1): game_server.prepare_game(None, True, "4242"); game_server.launch_game(); q(GameSession(), check_that); game_server.stop_game()
    print(f"{n[0] - len(F)} of {n[0]} passed in {time.time() - t0:.0f} s"); sys.exit(bool(F))
