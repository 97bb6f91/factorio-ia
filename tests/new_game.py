"""A fresh unmodded game played end to end using the same actions as the AI, from empty hands to automated red science."""
A = "assembling-machine-1"

def pass_through(J, check_that):
    # This part breaks an exact number of pieces and sends its own attackers. A natural attack, which comes at random, would spoil the
    # count, so pollution and enemy expansion are off here. The enemies themselves stay, and the attacks below are real ones.
    J.W.L("game.map_settings.pollution.enabled=false game.map_settings.enemy_expansion.enabled=false rcon.print(1)")
    def h(a, good_entries=None, **k):
        r = J.execute_action({"action": a, **k}); check_that(f"new: {a} {' '.join(str(v) for v in k.values() if not isinstance(v, list))}".strip(), "TOOL ERROR" not in r and not r.startswith(("NOT ", "REPORT NOT")) and (good_entries is None or good_entries in r), r[-500:]); return r
    F = lambda c: [n for n, f in J.W.F.items() if f["site_kind"] == c][-1]
    def assemble(item, q, found_ones, *plan_steps):
        h("requirements", "BUILD: all of it fits", item=item, per_min=q, available=found_ones); h("build", "PLACED on the map", steps=[{"make": a, "machine": m, "count": n, "inputs": i} for a, m, n, i in plan_steps]); n = F("factory"); h("power", "CONNECTED", factory=n); return n
    def mine_site(item, q): h("mine", "PLACED", item=item, per_min=q); h("power", "CONNECTED", factory=F("mine"))
    h("look", "Water: nearest", x=0, y=0)
    for i, n in (("stone", 210), ("coal", 400), ("iron-ore", 500), ("copper-ore", 400)): h("gather", f"GATHERED {n}", item=i, count=n)
    h("gather", item="wood", count=60); h("craft", item="stone-furnace", count=6); h("craft", "steam-power", item="iron-plate", count=500); h("craft", "electronics", item="copper-plate", count=380)
    h("power_plant", "PLACED", mw=1.8); h("labs", "automation-science-pack", count=2); lit_lamp = F("power"); h("power", factory=lit_lamp); h("feed", "FED", item="coal", count=50, to=lit_lamp); h("power", "CONNECTED", factory=F("labs"))
    # items in a full machine count as materials, and collecting them lets it resume
    S_ = 'local s,f=game.surfaces.nauvis,game.forces.player '; J.W.L(S_ + 'local p=s.find_non_colliding_position("stone-furnace",{0,0},60,1) local e=s.create_entity{name="stone-furnace",position=p,force=f} e.insert{name="coal",count=5} e.insert{name="stone",count=50} e.get_output_inventory().insert{name="stone-brick",count=100} rcon.print(1)')
    J.run_for(.3); a = J.W.mod("craft_materials").get("stone-brick", 0); J.W.mod("charge_cost", q={"stone-brick": 60}); b = J.W.L(S_ + 'local n=0 for _,e in pairs(s.find_entities_filtered{type="furnace",force=f}) do n=n+e.get_output_inventory().get_item_count("stone-brick") end rcon.print(n)'); check_that("new game: collects items that fill a machine", a >= 100 and int(b) == a - 60, (a, b))
    J.W.L(S_ + 'for _,e in pairs(s.find_entities_filtered{type="furnace",force=f}) do if e.get_output_inventory().get_item_count("stone-brick")>0 then e.destroy() end end rcon.print(1)')
    h("gather", item="iron-ore", count=500); h("craft", item="iron-plate", count=500)
    h("craft", item="automation-science-pack", count=55); h("feed", "FED 55", item="automation-science-pack", count=55, to="labs"); h("research", "automation: queued", names=["automation", "electric-mining-drill", "logistics"]); h("feed", item="coal", count=40, to=lit_lamp); h("wait", minutes=14)
    h("gather", item="iron-ore", count=500); h("gather", item="iron-ore", count=500); h("gather", item="coal", count=150); h("craft", item="iron-plate", count=1000); h("feed", item="coal", count=50, to=lit_lamp)
    mine_site("iron-ore", 60); mine_site("copper-ore", 30); mine_site("coal", 60)
    s = assemble("automation-science-pack", 6, ["iron-plate", "copper-plate"], ("iron-gear-wheel", A, 1, ["iron-plate"]), ("automation-science-pack", A, 1, ["iron-gear-wheel", "copper-plate"]))
    p = assemble("iron-plate", 20, ["iron-ore"], ("iron-plate", "stone-furnace", 2, ["iron-ore"])); h("connect", "CONNECTED", item="iron-ore", to=p); h("connect", "CONNECTED", item="coal", to=p); h("connect", "CONNECTED", item="iron-plate", to=s)
    p = assemble("copper-plate", 10, ["copper-ore"], ("copper-plate", "stone-furnace", 1, ["copper-ore"])); h("connect", "CONNECTED", item="copper-ore", to=p); h("connect", "CONNECTED", item="coal", to=p); h("connect", "CONNECTED", item="copper-plate", to=s)
    h("connect", "CONNECTED", item="automation-science-pack", to="labs"); h("connect", "CONNECTED", item="coal", to=lit_lamp); h("research", "queued", names=["logistic-science-pack"]); h("gather", item="coal", count=60); h("feed", item="coal", count=50, to=lit_lamp)      # hand-feed until the belt delivers it
    a = J.W.mod("measurement"); h("wait", minutes=20); b = J.W.mod("measurement"); check_that("new game: labs use factory-made science", (b["science_packs"] or {}).get("automation-science-pack", 0) - (a["science_packs"] or {}).get("automation-science-pack", 0) >= 40, (a, b)); check_that("new game: everything built works", not {n: t for n, t in J.failures().items() if J.W.F[n]["site_kind"] != "labs"}, J.failures())
    # enemies: report damage, repair it, and defend the build
    m = F("mine"); S_ = 'local s,f=game.surfaces.nauvis,game.forces.player '
    h("gather", item="iron-ore", count=500); h("gather", item="iron-ore", count=300); h("gather", item="copper-ore", count=60); h("craft", item="iron-plate", count=750); h("craft", item="copper-plate", count=50); J.W.L(S_ + 'f.technologies["gun-turret"].researched=true rcon.print(1)'); J.C.refresh_lookup()
    J.W.L(S_ + 'local n=0 for _,e in pairs(s.find_entities_filtered{force=f,type={"mining-drill","electric-pole"},area={{%d,%d},{%d,%d}}}) do if n<3 then n=n+1 e.die("enemy") end end rcon.print(n)' % tuple(J.W.F[m]["area_box"]))
    r = h("status", "ENEMIES HAVE DESTROYED 3"); check_that("new game: reports the build under attack", "enemies destroyed" in J.failures().get(m, ""), J.failures())
    fan = lambda: int(J.W.L(S_ + 'rcon.print(s.count_entities_filtered{type="entity-ghost",force=f})')); check_that("new game: destroyed pieces leave ghosts", fan() == 3, fan())
    h("repair", "REPAIRED: " + m); check_that("new game: repair leaves no ghosts", fan() == 0, fan()); J.run_for(1); check_that("new game: the repaired mine works again", m not in J.failures() and not J.W.fallen_pieces(), (J.failures(), J.W.fallen_pieces())); r = J.execute_action({"action": "repair"}); check_that("new game: skips repair if nothing is broken", r.startswith("NOT DONE"), r)
    h("defend", "where enemies attacked it", factory=m, turrets=2); t = F("defence"); c = J.W.F[t]["area_box"]
    J.W.L(S_ + 'for i=1,4 do s.create_entity{name="small-biter",position={%d+i,%d},force="enemy"} end rcon.print(1)' % (c[0], c[1] - 14)); J.run_for(1); q = J.W.turret_entities(t); check_that("new game: turrets kill approaching enemies", q["dead"] >= 4 and q["n"] == 2, q); h("dismantle", "DISMANTLED", factory=t)
    # status reports missing poles even without a recorded attack, and power replaces them
    J.W.L(S_ + 'for _,e in pairs(s.find_entities_filtered{force=f,type="electric-pole",area={{%d,%d},{%d,%d}}}) do e.destroy() end rcon.print(1)' % tuple(J.W.F[m]["area_box"])); J.run_for(.2)
    check_that("new game: status reports missing power", "no electricity" in J.failures().get(m, "") or "no_power" in J.failures().get(m, ""), J.failures()); h("power", "CONNECTED", factory=m); J.run_for(1); check_that("new game: power replaces the poles", not J.W.no_pole(m) and m not in J.failures(), (J.W.no_pole(m), J.failures()))
    # an attack interrupts waiting; a drill with no ore underneath leaves no ghost
    c = J.W.F[m]["area_box"]; J.W.L(S_ + 'for i=1,8 do local b=s.create_entity{name="medium-biter",position={%d+i,%d},force="enemy"} b.commandable.set_command{type=defines.command.attack_area,destination={%d,%d},radius=12,distraction=defines.distraction.by_anything} end rcon.print(1)' % (c[0], c[1] - 6, (c[0] + c[2]) // 2, (c[1] + c[3]) // 2))
    r = J.execute_action({"action": "wait", "minutes": 10}); check_that("new game: an attack interrupts waiting", r.startswith("THE WAIT WAS CUT SHORT"), r[:300]); J.W.L(S_ + 'for _,e in pairs(s.find_entities_filtered{force="enemy"}) do e.destroy() end rcon.print(1)'); J.execute_action({"action": "repair"})
    J.W.L(S_ + 'local e=s.find_entities_filtered{force=f,type="mining-drill",area={{%d,%d},{%d,%d}}}[1] local p={x=e.position.x,y=e.position.y} for _,q in pairs(s.find_entities_filtered{type="resource",position=p,radius=5}) do q.destroy() end e.die("enemy") rcon.print(1)' % tuple(c))
    q = J.W.fallen_pieces(); check_that("new game: a drill with no ore leaves no ghost", m not in q and len(J.W.exhausted_sites.get(m, ())) == 1 and "NOT marked" in J.current_status(), (q, J.W.exhausted_sites)); n = fan(); h("dismantle", "DISMANTLED", factory=m); check_that("new game: removing the build clears its record", m not in J.W.exhausted_sites and not [q for q in J.W.fallen_pieces() if q == m], (n, fan()))
    # shorten a mining row blocked at the end so the whole build can still proceed
    h("gather", item="iron-ore", count=400); h("craft", item="iron-plate", count=380); a = J.execute_action({"action": "mine", "item": "iron-ore", "per_min": 60}); b = J.execute_action({"action": "mine", "item": "iron-ore", "per_min": 240}); check_that("new game: a large mine request still places a smaller mine if it fits", not ("PLACED" in a and "no free row" in b), (a[:300], b[:300]))
    # status reports missing belts without a recorded attack, connect adds no supply to a broken line, and repair replaces the belts
    n, it, L = next(((n, i, L) for n, f in J.W.F.items() for i, L in f.get("text_lines", {}).items() if len(L) > 6 and i in f["connected_items"]), (None, None, [])); check_that("new game: there is a line to cut", bool(n), list(J.W.F))
    if n:
        q = L[2:5]; J.W.L(S_ + 'for _,p in pairs{%s} do for _,e in pairs(s.find_entities_filtered{force=f,type="transport-belt",position=p,radius=.3}) do e.destroy() end end rcon.print(1)' % ",".join(f"{{{x}+.5,{y}+.5}}" for x, y, _ in q)); k = len(J.W.no_belt().get(n, ()))
        check_that("new game: status reports a broken line", k > 0 and "belts of its lines are gone" in J.failures().get(n, ""), (k, J.failures())); r = J.execute_action({"action": "connect", "item": it, "to": n}); check_that("new game: adds no supply to a broken line", "use repair first" in r, r[:300])
        h("gather", item="iron-ore", count=60); h("repair", "REPAIRED: "); check_that("new game: repair replaces missing belts", not J.W.no_belt().get(n), J.W.no_belt())
