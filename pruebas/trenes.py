"""Trenes: que los planos cumplan las reglas y que una línea de verdad cargue, cruce una muralla y una cinta, descargue y no pueda chocar."""
import math, time
from factorio_ia import trenes as T

def planos(mira):
    """Sin juego: la vía sale de una estación, llega a la otra, no pisa nada y solo cruza muros y cintas en recto."""
    a, b = (0, 1, 4), (200, 101, 12); muro = {(x, y): None for x in (90, 91, 92) for y in range(-300, 400)}; cinta = {(120, y): 4 for y in range(-300, 400)}; tubo = {(x, 60): 0 for x in range(-300, 500)}; cruza = {**muro, **cinta, **tubo}; piedra = {(x, y) for x in range(40, 50) for y in range(-40, 60)}
    r = T.traza(a, {b: 0}, lambda c: c in piedra, lambda p: -100 < p[0] < 300 and -200 < p[1] < 300, cruza); mira("trenes: hay camino", r and r[0] == b, r)
    if r:
        P, K, _ = T.piezas(r[1]); d = {(e["x"] + i, e["y"] + j): e["dir"] for e in P if e["name"] == "straight-rail" for i in (-1, 0) for j in (-1, 0)}
        mira("trenes: rodea lo que estorba", not set(K) & piedra); mira("trenes: no se cruza a sí misma", len(set(K)) == len(K)); mira("trenes: muros y cintas, solo en recto y de través", all(c in d and cruza[c] in (None, d[c]) for c in K if c in cruza)); mira("trenes: cruza la muralla", any(c in muro for c in K))
        mira("trenes: cada pieza empieza donde acaba la anterior", _continua(r[1], a, b))
    mira("trenes: si no hay paso, lo dice", T.traza(a, {b: 0}, lambda c: c[0] == 60, lambda p: -100 < p[0] < 300 and -200 < p[1] < 300) is None)
    for s in (4, 12):
        for carga in (True, False):
            e = T.estacion(1000, 501, s, carga, "transport-belt", "inserter", "small-electric-pole", 2.5, "iron-chest"); X, Y, w, h = T.caja_estacion(1000, 501, s); L = [(q["x"], q["y"]) for q in e["ents"]]
            mira(f"trenes: estación {s} {carga} cabe en su caja y no repite sitio", all(X <= x <= X + w and Y <= y <= Y + h for x, y in L) and len(set(L)) == len(L), e["ents"])
    # el cruce de cuatro brazos: por la derecha, y con semáforo de cadena en las entradas y normal en las salidas
    from factorio_ia import redes as R
    c_ = (101, 51); P = R.cruce(c_); K = R.hueco_cruce(c_); mira("trenes: el cruce cabe en su hueco", all((int(e["x"]), int(e["y"])) in K for e in P)); mira("trenes: el cruce es igual por los cuatro lados", len(P) % 4 == 0 and {(e["name"], *R._mas(c_, T.gira(e["x"] - 101, e["y"] - 51, 4))) for e in P} == {(e["name"], e["x"], e["y"]) for e in P})
    for d in T.PASOS: S = [e for e in R.brazo(c_, d) if "signal" in e["name"]]; mira(f"trenes: brazo {d} del cruce", sorted((e["name"], e["dir"]) for e in S) == sorted([("rail-chain-signal", d), ("rail-signal", (d + 8) % 16)]), S)
    # el brazo de la estación según lo investigado: el más barato que llena la cinta
    class Y(T.Trenes):
        def L(self, s): return self.pila
    y = Y.__new__(Y)
    for pila, hay_, cinta, sale in (("1 1", (), "transport-belt", ("inserter", 612)), ("1 1", ("fast-inserter",), "transport-belt", ("fast-inserter", 1788)), ("2 3", ("fast-inserter",), "transport-belt", ("inserter", 1224)),
                                    ("1 2", ("fast-inserter", "bulk-inserter"), "express-transport-belt", ("bulk-inserter", 3576)), ("2 3", ("fast-inserter", "bulk-inserter"), "express-transport-belt", ("fast-inserter", 3576)), ("3 11", ("fast-inserter",), "fast-transport-belt", ("fast-inserter", 5364))):
        y.pila = pila; q = y._brazo(lambda i, n: i in hay_, cinta); mira(f"trenes: brazo con pila {pila} y {cinta}", q == sale, q)
def _continua(C, a, b):
    s = a
    for t in C:
        if t[1:4] != s: return False
        x, y, d = s; s = (x + T.PASOS[d][0], y + T.PASOS[d][1], d) if t[0] == "r" else (x + T.GIROS[d, t[4]][2][0], y + T.GIROS[d, t[4]][2][1], T.GIROS[d, t[4]][3])
    return s == (b[0], b[1], (b[2] + 8) % 16)

def linea(J, mira):
    """En una partida nueva: todo investigado, materiales de sobra, una veta lejos y una muralla con una cinta por medio."""
    W = J.W; W.redes_ = False; S = "local s,f=game.surfaces.nauvis,game.forces.player "
    def h(a, bien, **k): r = J.ejecuta({"action": a, **k}); mira(f"trenes: {a} {k}", r.startswith(bien), r); return r
    W.L(S + '''s.request_to_generate_chunks({180,0},9) s.force_generate_chunk_requests() f.chart(s,{{-100,-200},{460,200}}) for _,e in pairs(s.find_entities_filtered{area={{-60,-160},{440,160}}}) do if e.force.name~="player" then e.destroy() end end
     local t={} for x=-60,440 do for y=-160,160 do if s.get_tile(x,y).collides_with("water_tile") then t[#t+1]={name="landfill",position={x,y}} end end end s.set_tiles(t)
     for _,e in pairs(s.find_entities_filtered{name="iron-ore"}) do e.destroy() end f.research_all_technologies() for x=300,340 do for y=-6,6 do s.create_entity{name="iron-ore",position={x,y},amount=5000} end end for y=-150,150 do for x=150,151 do s.create_entity{name="stone-wall",position={x+.5,y+.5},force=f} end s.create_entity{name="transport-belt",position={140.5,y+.5},direction=8,force=f} end
     local c=0 for n,q in pairs{rail=600,locomotive=4,["cargo-wagon"]=4,["train-stop"]=4,coal=800,["fast-inserter"]=60,["steel-chest"]=60,["medium-electric-pole"]=80,["big-electric-pole"]=40,["small-electric-pole"]=40,["transport-belt"]=900,["underground-belt"]=60,gate=60,["electric-mining-drill"]=40,["fast-transport-belt"]=200,splitter=10} do local e for i=1,10 do if q>0 then e=s.create_entity{name="steel-chest",position={-50.5+c,-150.5},force=f} c=c+1 q=q-e.insert{name=n,count=q} end end end rcon.print(c)''')
    J.C.refresca(); muros = lambda: W.L(S + 'local o={} for _,n in pairs{"stone-wall","gate","transport-belt","underground-belt"} do o[#o+1]=n.."="..s.count_entities_filtered{name=n,area={{138,-160},{153,160}}} end rcon.print(table.concat(o," "))')
    antes = muros(); h("mine", "PLACED", item="iron-ore", per_min=600); m = list(W.F)[-1]
    # cofres de combustible de otra línea al lado, y poco carbón: no se puede repartir más del que hay
    ox, oy = W.F[m]["sale"]["c"]; C = [[ox + i, oy + j] for i, j in ((-12, -14), (-10, -14), (-12, 14), (-10, 14))]; W.mod("piezas", ents=[{"name": "steel-chest", "x": x + .5, "y": y + .5, "carbon": True} for x, y in C]); carbon = lambda: int(W.L(S + 'local n=0 for _,e in pairs(s.find_entities_filtered{force=f,type={"container","locomotive"}}) do n=n+e.get_item_count("coal") end rcon.print(n)')) + W.mod("materiales").get("coal", 0) - int(W.L(S + 'local n=0 for _,e in pairs(s.find_entities_filtered{force=f,type="container"}) do n=n+e.get_item_count("coal") end rcon.print(n)')) + sum(int(W.L(S + 'rcon.print(s.find_entities_filtered{position={%s,%s},radius=.3,type="container"}[1].get_item_count("coal"))' % (x + .5, y + .5))) for x, y in C)
    c0 = carbon(); r = h("train", "PLACED", **{"from": m, "near": "base"})
    if not r.startswith("PLACED"): return
    t = list(W.F)[-1]; c1 = carbon() + W.mod("revisa_tren", parada=W.F[t]["parada"], carbon=W.F[t]["carbon"])["reserva"]; mira("trenes: el carbón se conserva y no va a los cofres de otra línea", c1 == c0 and all(W.L(S + 'rcon.print(s.find_entities_filtered{position={%s,%s},radius=.3,type="container"}[1].get_item_count("coal"))' % (x + .5, y + .5)) == "0" for x, y in C), (c0, c1)); W.L(S + 'for _,p in pairs{%s} do s.find_entities_filtered{position=p,radius=.3,type="container"}[1].destroy() end rcon.print(1)' % ",".join(f"{{{x}+.5,{y}+.5}}" for x, y in C))
    en = muros(); mira("trenes: la muralla se cruza con puertas y la cinta por debajo", "gates" in r and "gate=4" in en and "underground-belt=2" in en, (en, r[:700]))
    x, y = W.F[t]["caja"][:2]; W.L(S + 'for _,p in pairs(s.find_entities_filtered{type="electric-pole"}) do local q=s.find_non_colliding_position("electric-energy-interface",p.position,3,.5) if q then local e=s.create_entity{name="electric-energy-interface",position=q,force=f} e.electric_buffer_size=1e9 e.power_production=1e7 e.energy=1e9 end end rcon.print(1)')
    for q in (m, t): W.F[q]["conectado"].append("power")
    W.guarda(); J.corre(5); v = W.mod("revisa_tren", parada=W.F[t]["parada"]); mira("trenes: carga, viaja y descarga", v.get("descargado", 0) > 300 and v["trenes"] == 1 and not v["ajenas"], v); mira("trenes: sin problemas", not W.revisa_tren(t)[1], W.revisa_tren(t))
    h("train", "NOT DONE", **{"from": m, "near": "base"}); h("train", "NOT DONE", **{"from": t, "near": "base"}); h("feed", "FED", item="coal", count=20, to=t); h("feed", "NOT DONE", item="iron-ore", count=20, to=t)
    v = W.mod("revisa_tren", parada=W.F[t]["parada"]); en_ = int(W.L(S + 'local n=0 for _,e in pairs(s.find_entities_filtered{type="container",force=f}) do n=n+e.get_item_count("coal") end rcon.print(n)'))
    mira("trenes: el carbón de los cofres de las locomotoras no cuenta como almacén", v["reserva"] >= 20 and W.mod("materiales").get("coal", 0) == en_ - v["reserva"], (v, en_, W.mod("materiales").get("coal")))
    W.L(S + 'for _,e in pairs(s.find_entities_filtered{type="locomotive"}) do e.get_fuel_inventory().clear() e.get_fuel_inventory().insert{name="coal",count=12} end for _,e in pairs(s.find_entities_filtered{type="container",force=f}) do e.remove_item{name="iron-ore",count=99999} end rcon.print(1)'); J.corre(6); w = W.mod("revisa_tren", parada=W.F[t]["parada"]); mira("trenes: la estación repone el combustible", w["reserva"] < v["reserva"] and not w["poco"], (v, w))
    W.L(S + 'for _,e in pairs(s.find_entities_filtered{type="locomotive"}) do e.get_fuel_inventory().clear() e.get_fuel_inventory().insert{name="coal",count=6} end for _,e in pairs(s.find_entities_filtered{type="container",force=f}) do e.remove_item{name="coal",count=99999} end rcon.print(1)'); J.corre(6); w = W.revisa_tren(t); mira("trenes: sin combustible para el viaje espera en la estación y avisa", "wait_station" in w[0] and "feed coal" in w[1], w)
    W.L(S + 'local c=s.find_entities_filtered{name="steel-chest",force=f}[1] c.insert{name="coal",count=400} rcon.print(1)'); h("feed", "FED", item="coal", count=300, to=t); J.corre(3)
    px, py = W.F[t]["parada"]; W.L(S + 'local p=s.find_entities_filtered{type="train-stop",position={%s,%s},radius=1}[1] local r=p.connected_rail local k=p.direction==12 and -1 or 1 for i=1,6 do s.create_entity{name="straight-rail",position={r.position.x+2*k*i,r.position.y},direction=4,force=f} end s.create_entity{name="locomotive",position={r.position.x+8*k,r.position.y},direction=4,force=f} rcon.print(1)' % (px, py))
    J.corre(.2); mira("trenes: detecta otra vía y otro tren, y para el suyo", "DANGER" in W.revisa_tren(t)[1] and "manual" in W.revisa_tren(t)[0], W.revisa_tren(t))
    h("dismantle", "NOT DONE", factory=t); mira("trenes: no se lleva el tren de otro ni deja la línea a medias", W.L(S + 'local n=0 for _,e in pairs(s.find_entities_filtered{type="locomotive"}) do if #e.train.carriages==1 then n=n+1 end end rcon.print(n)') == "1" and t in W.F and W.mod("revisa_tren", parada=W.F[t]["parada"]).get("trenes") == 2, W.revisa_tren(t))
    W.L(S + 'for _,e in pairs(s.find_entities_filtered{type="locomotive"}) do if #e.train.carriages==1 then e.destroy() end end rcon.print(1)'); h("dismantle", "DISMANTLED", factory=t); mira("trenes: al quitarla, la muralla y la cinta quedan como estaban", muros() == antes, muros()); mira("trenes: no queda ningún tren", W.L(S + 'rcon.print(s.count_entities_filtered{type={"locomotive","cargo-wagon"}})') == "0")

def cruces_mal(W):
    """Sin fiarse del programa: desde cada sitio donde se atraviesan dos vías se retrocede raíl a raíl hasta el primer semáforo. Devuelve (los que no son de cadena, miran al revés o no están; cuántas entradas se han mirado)."""
    d = W.J('''local s=game.surfaces.nauvis local o={r={},s={},c={}} for _,e in pairs(s.find_entities_filtered{type={"straight-rail","curved-rail-a","curved-rail-b"}}) do local q={} for _,k in pairs(defines.rail_direction) do for _,z in pairs(defines.rail_connection_direction) do if z~=defines.rail_connection_direction.none then local v=e.get_connected_rail{rail_direction=k,rail_connection_direction=z} if v then q[#q+1]=v.unit_number end end end end o.r[#o.r+1]={e.unit_number,e.position.x,e.position.y,e.direction,e.name,q} end
     for _,e in pairs(s.find_entities_filtered{type={"rail-signal","rail-chain-signal"}}) do local q={} for _,v in pairs(e.get_connected_rails()) do q[#q+1]=v.unit_number end o.s[#o.s+1]={e.name,e.position.x,e.position.y,e.direction,q} end rcon.print(helpers.table_to_json(o))''')
    R = {r[0]: r for r in d["r"]}; sitio = {}; mal = []; de = {}; vistos = 0
    for n, x, y, k, q in d["s"]:
        for u in q or []: de.setdefault(u, []).append((n, x, y, k))
    for r in R.values():
        if r[4] == "straight-rail": sitio.setdefault((r[1], r[2]), []).append(r)
    dentro = [f["centro"] for f in W._cruces_red().values()]; V = {0: (0, -1), 4: (1, 0), 8: (0, 1), 12: (-1, 0)}
    for (x, y), P in sitio.items():
        if len({p[3] for p in P}) < 2 or any(abs(x - a) < 18 and abs(y - b) < 18 for a, b in dentro): continue
        for p in P:
            # el sentido de esa vía: la compañera, que va al revés, queda siempre a su izquierda
            sent = next((s for s in ((0, 8) if p[3] == 0 else (4, 12)) if any(q[3] == p[3] for q in sitio.get((x + T.gira(-4, 0, s)[0], y + T.gira(-4, 0, s)[1]), []))), None)
            if sent is None: mal.append((x, y, "sin pareja")); continue
            ant, act = None, p; atras = V[(sent + 8) % 16]; antes = [u for u in p[5] if (R[u][1] - x) * atras[0] + (R[u][2] - y) * atras[1] > 0]; prim = True; visto = {p[0]}
            while antes:
                sig, act = act, R[antes[0]]; va = (sig[1] - act[1], sig[2] - act[2]); visto.add(act[0]); S = [q for q in de.get(act[0], ()) if q[3] is not None]
                if S: vistos += 1; any(q[0] == "rail-chain-signal" and -math.sin(q[3] * math.pi / 8) * va[0] + math.cos(q[3] * math.pi / 8) * va[1] > 0 for q in S) or mal.append((x, y, *S[0])); break
                antes = [u for u in act[5] if u not in visto]
            else: mal.append((x, y, "sin semáforo antes"))
    return mal, vistos
def red(J, mira):
    """Tres líneas en una red con rotondas: comparten vías sin tocarse, y cualquier cambio en la red las para."""
    W = J.W; S = "local s,f=game.surfaces.nauvis,game.forces.player "; V = {"iron-ore": (380, 0), "copper-ore": (300, -260), "coal": (300, 260)}
    def h(a, bien, **k): r = J.ejecuta({"action": a, **k}); mira(f"red: {a} {k}", r.startswith(bien), r); return r
    W.L(S + '''s.request_to_generate_chunks({150,0},14) s.force_generate_chunk_requests() f.chart(s,{{-290,-440},{590,440}}) for _,e in pairs(s.find_entities_filtered{area={{-290,-440},{590,440}}}) do if e.force.name~="player" then e.destroy() end end
     local t={} for _,q in pairs(s.find_tiles_filtered{area={{-290,-440},{590,440}},collision_mask="water_tile"}) do t[#t+1]={name="landfill",position=q.position} end s.set_tiles(t) f.research_all_technologies()
     local c=0 for n,q in pairs{rail=5000,locomotive=20,["cargo-wagon"]=20,["train-stop"]=12,coal=4000,["fast-inserter"]=200,["steel-chest"]=120,["medium-electric-pole"]=250,["big-electric-pole"]=200,["small-electric-pole"]=60,["transport-belt"]=1500,["underground-belt"]=40,["rail-signal"]=300,["rail-chain-signal"]=80,["electric-mining-drill"]=50} do while q>0 do local e=s.create_entity{name="steel-chest",position={-60.5+c%20,-20.5-math.floor(c/20)},force=f} c=c+1 q=q-e.insert{name=n,count=q} end end rcon.print(c)''')
    for i, (x, y) in V.items(): W.L(S + 'for x=-20,20 do for y=-6,6 do s.create_entity{name="%s",position={%d+x,%d+y},amount=20000} end end rcon.print(1)' % (i, x, y))
    J.C.refresca(); L = []
    for i in V: h("mine", "PLACED", item=i, per_min=600); m = list(W.F)[-1]; r = h("train", "PLACED", **{"from": m, "near": "base"}); k = list(W.F)[-1]; mira(f"red: la línea de {i} entra en la red", W.F[k].get("red"), r[-900:]); L.append((m, k))
    if not all(W.F[k].get("red") for _, k in L): return
    mira("red: una sola red para las tres", len({W._raiz(k) for _, k in L}) == 1, {k: W._raiz(k) for _, k in L})
    W.L(S + 'for _,p in pairs(s.find_entities_filtered{type="electric-pole"}) do local q=s.find_non_colliding_position("electric-energy-interface",p.position,3,.5) if q then local e=s.create_entity{name="electric-energy-interface",position=q,force=f} e.electric_buffer_size=1e9 e.power_production=1e7 e.energy=1e9 end end rcon.print(1)')
    for q in L: [W.F[n]["conectado"].append("power") for n in q]
    W.guarda(); J.corre(8); ve = lambda k: W.mod("revisa_tren", parada=W.F[k]["parada"], red=W._previsto(W._raiz(k)))
    for _, k in L: v = ve(k); mira(f"red: {k} descarga y no hay problemas", v.get("descargado", 0) > 300 and not W.revisa_tren(k)[1], (v, W.revisa_tren(k)))
    mal, vistos = cruces_mal(W); cor = sum(len(f.get("cortes", ())) for f in W.F.values()); mira("red: donde dos vías se atraviesan, el semáforo de antes es de cadena y mira a su sentido", not mal and (vistos > 0) == (cor > 0), (mal, vistos, cor)); print(f"      cruces entre vías: {cor}, entradas miradas: {vistos}", flush=True)
    # un poste cortado en la estación lejana: el estado lo dice aunque la de aquí tenga luz
    k = L[1][1]; W.L(S + 'for _,e in pairs(s.find_entities_filtered{type={"electric-energy-interface","electric-pole"},position={%s,%s},radius=60}) do if e.type=="electric-pole" then storage_p=storage_p or {} storage_p[#storage_p+1]={name=e.name,position=e.position,force=f} end end for _,q in pairs(storage_p) do s.find_entities_filtered{name=q.name,position=q.position,radius=.1}[1].destroy() end rcon.print(#storage_p)' % tuple(W.F[k]["parada"])); W.instante(); r = J.fallos().get(k, ""); mira("red: avisa de los brazos sin luz de la estación lejana", "get no electricity" in r or "have no electricity" in r, r)
    W.L(S + 'for _,q in pairs(storage_p) do s.create_entity(q) end rcon.print(1)'); W.instante()
    k = L[1][1]; q = W.L(S + 'local e=s.find_entities_filtered{type="rail-chain-signal"}[1] storage_q={name=e.name,position=e.position,direction=e.direction,force=f} e.destroy() rcon.print(1)'); mira("red: si falta un semáforo se paran todos", all("DANGER" in W.revisa_tren(n)[1] and "manual" in W.revisa_tren(n)[0] for _, n in L), W.revisa_tren(k))
    W.L(S + 's.create_entity(storage_q) rcon.print(1)'); mira("red: al reponerlo siguen solos", not W.revisa_tren(k)[1] and "manual" not in W.revisa_tren(k)[0], W.revisa_tren(k))
    # uno normal en el sitio de uno de cadena: los hay todos, pero ya no protegen igual
    cambia = lambda n: W.L(S + 'local e=s.find_entities_filtered{type={"rail-signal","rail-chain-signal"},position=storage_q.position,radius=.3}[1] e.destroy() local q={} for a,b in pairs(storage_q) do q[a]=b end q.name="%s" s.create_entity(q) rcon.print(1)' % n)
    cambia("rail-signal"); mira("red: un semáforo normal donde iba uno de cadena también para todo", all("DANGER" in W.revisa_tren(n)[1] and "manual" in W.revisa_tren(n)[0] for _, n in L), W.revisa_tren(k)); cambia("rail-chain-signal"); mira("red: con el de cadena siguen", not W.revisa_tren(k)[1], W.revisa_tren(k))
    # se rompe la vía delante de una estación: todos frenan en ese instante, también los del trozo suelto, y al reponerla siguen
    px, py = W.F[k]["parada"]; r = W.L(S + 'local a=s.find_entities_filtered{type="train-stop",position={%s,%s},radius=.5}[1] local v,c={},{a.connected_rail} local r while #c>0 do r=table.remove(c,1) v[r.unit_number]=true if r.name=="straight-rail" and math.abs(r.position.x-a.position.x)>50 then break end for _,d in pairs(defines.rail_direction) do for _,z in pairs(defines.rail_connection_direction) do if z~=defines.rail_connection_direction.none then local q=r.get_connected_rail{rail_direction=d,rail_connection_direction=z} if q and not v[q.unit_number] then c[#c+1]=q end end end end end r.die("enemy") local n,m=0,0 for _,t in pairs(game.train_manager.get_trains{surface=s}) do n=n+1 if t.manual_mode and t.speed==0 then m=m+1 end end rcon.print(m.." de "..n)' % (px, py))
    mira("red: al romperse la vía frenan todos en ese instante", r.split(" de ")[0] == r.split(" de ")[1] != "0", r); J.corre(.05); mira("red: y siguen parados mientras falta", all("DANGER" in W.revisa_tren(n)[1] or "train" in W.revisa_tren(n)[1] for _, n in L) and W.L(S + 'local m=0 for _,t in pairs(game.train_manager.get_trains{surface=s}) do if not t.manual_mode then m=m+1 end end rcon.print(m)') == "0", [W.revisa_tren(n) for _, n in L])
    h("repair", "REPAIRED"); mira("red: al reparar la vía siguen solos", not any(W.revisa_tren(n)[1] for _, n in L) and W.L(S + 'local m=0 for _,t in pairs(game.train_manager.get_trains{surface=s}) do if t.manual_mode then m=m+1 end end rcon.print(m)') == "0", [W.revisa_tren(n) for _, n in L])
    rot = W._raiz(k); h("dismantle", "NOT DONE", factory=rot); h("dismantle", "DISMANTLED", factory=k); mira("red: al quitar una línea las demás siguen", not any(W.revisa_tren(n)[1] for _, n in L if n != k), [W.revisa_tren(n) for _, n in L if n != k])
    J.corre(3); h("train", "PLACED", **{"from": L[1][0], "near": "base"}); k = list(W.F)[-1]; mira("red: la línea nueva reutiliza el brazo libre", W.F[k].get("red") and not W.revisa_tren(k)[1], W.revisa_tren(k))

def dos(J, mira):
    """Dos minas en una línea: cada una llena un vagón, y la cinta de descarga lleva lo de las dos."""
    W = J.W; S = "local s,f=game.surfaces.nauvis,game.forces.player "
    def h(a, bien, **k): r = J.ejecuta({"action": a, **k}); mira(f"dos: {a} {k}", r.startswith(bien), r); return r
    W.L(S + '''s.request_to_generate_chunks({150,0},14) s.force_generate_chunk_requests() f.chart(s,{{-290,-440},{590,440}}) for _,e in pairs(s.find_entities_filtered{area={{-290,-440},{590,440}}}) do if e.force.name~="player" then e.destroy() end end
     local t={} for _,q in pairs(s.find_tiles_filtered{area={{-290,-440},{590,440}},collision_mask="water_tile"}) do t[#t+1]={name="landfill",position=q.position} end s.set_tiles(t) f.research_all_technologies()
     for _,q in pairs{{380,-30,"iron-ore"},{380,30,"iron-ore"},{380,110,"coal"}} do for x=-20,20 do for y=-6,6 do s.create_entity{name=q[3],position={q[1]+x,q[2]+y},amount=20000} end end end
     local c=0 for n,q in pairs{rail=4000,wood=50,pipe=50,locomotive=8,["cargo-wagon"]=8,["train-stop"]=4,coal=2000,["fast-inserter"]=100,["steel-chest"]=60,["medium-electric-pole"]=250,["big-electric-pole"]=200,["small-electric-pole"]=60,["transport-belt"]=600,["underground-belt"]=60,["fast-transport-belt"]=100,["fast-splitter"]=4,["rail-signal"]=200,["rail-chain-signal"]=60,["electric-mining-drill"]=80} do while q>0 do local e=s.create_entity{name="steel-chest",position={-60.5+c%20,-20.5-math.floor(c/20)},force=f} c=c+1 q=q-e.insert{name=n,count=q} end end rcon.print(c)''')
    J.C.refresca()
    for i in ("iron-ore", "iron-ore", "coal"): h("mine", "PLACED", item=i, per_min=600)
    a, b, c = list(W.F); r = J.ejecuta({"action": "train", "from": f"{a},{c}", "near": "base"}); mira("dos: no mezcla materiales", r.startswith("NOT DONE") and "single material" in r, r)
    r = h("train", "PLACED", **{"from": f"{a},{b}", "near": "base"}); k = list(W.F)[-1]; f = W.F[k]
    if f["clase"] != "train": return
    mira("dos: entra en la red", f.get("red"), r[-900:])
    mira("dos: suma las dos minas y elige una cinta que llegue", f["por_min"] > 1100 and f["sale"]["tipo"] == "fast-transport-belt" and W.F[a]["destino"] == W.F[b]["destino"] == k, (f["por_min"], f["sale"], r[-700:]))
    W.L(S + 'for _,p in pairs(s.find_entities_filtered{type="electric-pole"}) do local q=s.find_non_colliding_position("electric-energy-interface",p.position,3,.5) if q then local e=s.create_entity{name="electric-energy-interface",position=q,force=f} e.electric_buffer_size=1e9 e.power_production=1e7 e.energy=1e9 end end rcon.print(1)')
    for n in (a, b, k): W.F[n]["conectado"].append("power")
    # se mide lo que sale de verdad: un cargador y un cofre al final de la cinta de descarga
    x, y = f["sale"]["c"]; W.guarda(); W.L(S + 'local e=s.create_entity{name="express-loader",position={%s,%s},direction=4,type="input",force=f} local q=s.create_entity{name="infinity-chest",position={%s,%s},force=f} q.remove_unfiltered_items=true rcon.print(e and 1 or 0)' % (x + 2, y + .5, x + 3.5, y + .5))
    cuenta = lambda: int(W.L(S + 'rcon.print(f.get_item_production_statistics(s).get_input_count("iron-ore"))'))
    dentro = lambda: int(W.L(S + 'local n=0 for _,e in pairs(s.find_entities_filtered{force=f,type={"container","cargo-wagon","inserter","transport-belt","underground-belt","splitter","loader"}}) do if e.type=="inserter" then local h=e.held_stack if h.valid_for_read and h.name=="iron-ore" then n=n+h.count end elseif e.type:find("belt") or e.type=="splitter" or e.type=="loader" then for l=1,e.get_max_transport_line_index() do n=n+e.get_transport_line(l).get_item_count("iron-ore") end else n=n+e.get_item_count("iron-ore") end end rcon.print(n)'))
    J.corre(12); m = [cuenta(), W.mod("revisa_tren", parada=f["parada"], red=W._previsto(W._raiz(k)) if f.get("red") else None)]; g0 = dentro(); J.corre(6); g1 = dentro(); sale = (cuenta() - m[0] - (g1 - g0)) / 6      # lo extraído menos lo que se haya quedado por el camino: lo que de verdad pasa por la descarga
    v = W.J(S + 'local o={} for _,t in pairs(game.train_manager.get_trains{}) do for i,w in pairs(t.cargo_wagons) do o[#o+1]=w.get_item_count("iron-ore") end end rcon.print(helpers.table_to_json(o))')
    mira("dos: sale lo prometido, sin que las minas se paren", sale > .9 * f["por_min"], (sale, f["por_min"], v, W.revisa_tren(k))); mira("dos: sin problemas", not W.revisa_tren(k)[1], W.revisa_tren(k))

if __name__ == "__main__":
    import sys
    from factorio_ia import juego
    from factorio_ia.jugador import Partida
    F = []; n = [0]; t0 = time.time()
    def mira(q, b, det=""): n[0] += 1; b or (F.append(q), print("   MAL ", q, str(det)[:700], flush=True))
    planos(mira)
    for q in (linea, red, dos):      # python -m pruebas.trenes linea|red  para una sola
        if "--rapido" not in sys.argv and (q.__name__ in sys.argv or len(sys.argv) == 1): juego.prepara(None, True, "4242"); juego.enciende(); q(Partida(), mira); juego.para()
    print(f"{n[0] - len(F)} de {n[0]} bien en {time.time() - t0:.0f} s"); sys.exit(bool(F))
