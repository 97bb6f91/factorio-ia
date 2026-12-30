"""Los fallos que encontró la auditoría externa del 28 de diciembre de 2026, uno a uno, para que no vuelvan."""
import json, re, time
from collections import Counter

def sin_juego(mira):
    from factorio_ia.jugador import Partida
    from factorio_ia.herramientas import Herramientas, accion
    from factorio_ia import mcp, mundo
    P = lambda grupos, packs, **k: Partida.prevision({"vel": sum(g[0] for g in grupos), "flujo": [], "hay": {"A": 999, "L": 999}, "labs": {"working": len(grupos)}, "packs": packs, "grupos": grupos, "plan": [["x", 100, 1, {"A": 1, "L": 1}]], **k})
    r = P([[1, ["A"], "working"], [1, ["L"], "working"]], {"A": 1, "L": 1}); mira("auditoría: dos laboratorios con ciencias distintas no investigan", "NO lab has all its sciences together" in r[0], r)
    r = P([[1, ["A", "L"], "working"], [1, [], "working"]], {"A": 1, "L": 1}); mira("auditoría: solo cuenta el laboratorio que las tiene todas", "x 100 min" in r[0], r)
    r = P([[3, ["A", "L"], "working"], [1, [], "working"]], {"A": 1, "L": 1}); mira("auditoría: cada laboratorio cuenta con su velocidad", "x 33 min" in r[0], r)
    r = Partida.prevision({"vel": 10, "flujo": [], "hay": {"R": 5}, "labs": {"working": 10}, "packs": {"R": 5}, "grupos": [[1, ["R"], "working"]] * 5 + [[1, [], "working"]] * 5, "plan": [["t", 1000, 1, {"R": 1}]]}); mira("auditoría: avisa también de que la ciencia no alcanza", any("R science is not enough" in q for q in r[1]), r)
    r = P([[1, ["L"], "working"], [1, [], "missing_science_packs"]], {"L": 1}, labs={"working": 1, "missing_science_packs": 1}); mira("previsión: si alguno trabaja con el último frasco, no dice que no avanza", "using up the last packs" in r[0] and "does not advance" not in r[0], r)
    r = P([[1, [], "missing_science_packs"]], {}, labs={"missing_science_packs": 1}); mira("previsión: si ninguno trabaja, dice que no avanza", "does not advance" in r[0], r)
    r = Partida.limite({"vel": 2, "labs": {"working": 1, "missing_science_packs": 1}, "flujo": [["A-science-pack", 200, 0], ["L-science-pack", 1, 0]], "packs": {"A": 1, "L": 1}, "plan": [["x", 10, 1, {"A": 1, "L": 1}]]}); mira("límite: separa la ciencia que falta de la que no llega", "Too little is made of L:" in r[0] and "Enough A is made now" in r[0], r)
    mira("auditoría: el ritmo suma la velocidad de los que trabajan", Partida.ritmo({"vel": 4, "labs": {"working": 1, "no_power": 1}, "grupos": [[3, ["A"], "working"], [1, [], "no_power"]]})[0] == 3)
    r = Partida.limite({"vel": 2, "labs": {"no_power": 2}, "flujo": [["A-science-pack", 20, 0]], "packs": {}, "plan": [["x", 10, 1, {"A": 1}]]}); mira("auditoría: laboratorios sin corriente, eso es lo primero", "2 of 2 labs have no electricity" in r[0], r)
    f = accion({"content": "", "reasoning_content": 'I must avoid {"action":"dismantle","factory":"F1"} because it feeds the labs. Let me think more.'}); mira("auditoría: una idea descartada no es una orden", f is None, f)
    f = accion({"content": "", "reasoning_content": 'Not {"action":"dismantle","factory":"F1"}. So:\n```{"action":"status"}```'}); mira("auditoría: vale la orden con la que acaba", f == {"action": "status"}, f)
    S = mcp.Servidor(); D = []
    class J:
        def ejecuta(self, a): D.append(a); return "DESIGN READY: in the simulator it delivers 5/min. NOT PLACED: no free spot"
    S.J = J(); r = S.llama("status", {"action": "look", "x": 0, "y": 0}); mira("auditoría: el servidor rechaza campos de más", r[1] and not D, (r, D))
    r = S.llama("build", {"steps": []}); mira("auditoría: diseñada pero sin colocar es un fallo", r[1], r)
    H = Herramientas.__new__(Herramientas); H.union = {"ents": [1], "ok": True}; H.lista = [{"sale": "a", "copias": 2, "por_min": 1}, {"sale": "b", "copias": 1, "por_min": 1}]; H._une(); mira("auditoría: no queda el plano de un pedido anterior", H.union is None, H.union)

    # la fábrica que nunca ha hecho su producto no pasa por buena
    class W:
        F = {"F1": {"clase": "factory", "item": "iron-plate", "conectado": ["power"], "entra": [], "fluidos": []}}
        caidos = sin_cinta = lambda s: {}
        sin_poste = lambda s, n=None: []
        entradas = lambda s, f: []
        alimenta = lambda s, n, i: []
    class C: receta = staticmethod(lambda i: i)
    p = Partida.__new__(Partida); p.W, p.C = W(), C(); r = p.fallos({"F1": {"idle furnace": {"n": 1, "w": 0, "llena": 0, "hecho": 0, "otros": {"no_ingredients": 1}, "falta": {}}}}); mira("auditoría: una fábrica sin producto no se da por buena", "made no iron-plate" in r.get("F1", ""), r)
    # el aviso de última acción sobrevive al resumen
    from factorio_ia import bucle; V = []
    class M:
        def pregunta(self, m): V.append(m[-1]["content"]); return {"content": '{"action":"wait","minutes":1}', "reasoning_content": ""}, {}
    class J2:
        avisado = False
        def estado(self): return "ESTADO"
        def ejecuta(self, a): return "x" * 91000
        def pausa(self): pass
    import pathlib, tempfile; viejo = bucle.RESULTADOS; bucle.RESULTADOS = pathlib.Path(tempfile.mkdtemp()); bucle.juega(J2(), M(), 2, "prueba", lambda t: None); bucle.RESULTADOS = viejo; mira("auditoría: el resumen conserva el aviso de última acción", len(V) == 2 and "LAST ACTION" in V[1] and len(V[1]) < 5000, [v[-200:] for v in V])
    # semáforos: se paga y se deshace justo lo cambiado, y nada de una obra anterior
    from factorio_ia.redes import Redes; from factorio_ia.mundo import NoSePuede; L = []
    class R(Redes):
        F = {}
        def mod(self, f, **d): L.append((f, d)); return {"s": [[1, 2, 0], [3, 4, 0]], "faltan": []} if f == "semaforos_antes" else {"hechas": d["s"][:1]} if f == "cambia_semaforos" else {}
        def paga(self, c): L.append(("paga", c)); return c, lambda: L.append(("cobra", c))
        def construye(self, e): return {}
        def _cablea(self, c): raise NoSePuede("cable")
        def _muro(self, m): pass
        def _lista(self, e): return []
    q = R(); e = [{"name": "rail-signal", "x": x, "y": y} for x, y in ((1, 2), (3, 4))]
    try: q._cadenas([[0, 0]], e); mal = ""
    except NoSePuede as x: mal = str(x)
    mira("auditoría: solo se cobra el semáforo que se cambió", "refused" in mal and [c for f, c in L if f == "cobra"] == [{"rail-chain-signal": 1}] and [z["name"] for z in e] == ["rail-chain-signal", "rail-signal"], (mal, L))
    L.clear(); q._cadenas([[0, 0]], e, False); mira("auditoría: y solo ese se deshace", [d["s"] for f, d in L if f == "cambia_semaforos"] == [[[1, 2, 0]]] and e[0]["name"] == "rail-signal", L)
    L.clear(); q._cambiadas = [[9, 9, 0]]
    try: q._pon_red(["F1"], "x", {"parada": [0, 0]}, {}, [], [], [], [], [], None, [], [], [], 1, 1, 1, "", "coal", [], [[0, 0]], 4)
    except NoSePuede: pass
    mira("auditoría: deshacer una línea no toca semáforos de otra", not any(f == "cambia_semaforos" for f, _ in L), L)

    # el evaluador mide lo que dice su regla
    from .evalua import compara
    def serie(*q):      # (minutos, trabajo, frascos militares) de cada tramo -> medidas acumuladas
        t = w = m = 0; l = [{"tick": 0, "trabajo": 0, "frascos": {}}]
        for a, b, c in q: t += a; w += b; m += c; l.append({"tick": t * 3600, "trabajo": w, "frascos": {"military-science-pack": m} if m else {}})
        return l
    def juzga(base, ia, ya=()): B = serie(*base); I = serie((B[-2]["tick"] / 3600, 0, 0), (20, *ia)); return compara(B[0], I[1], I[2], B, set(ya))
    r = juzga([(20, 100, 0), (10, 100, 0), (20, 100, 0)], (110, 0)); mira("evaluador: la referencia es un tramo de 20 minutos", r["mejora"] and r["ventana"]["mejor_tramo_sin_tocar"]["minutos"] == 20, r)
    r = juzga([(20, 100, 0), (20, 200, 0), (20, 100, 0)], (110, 0)); mira("evaluador: sigue valiendo el mejor tramo entero", not r["mejora"] and r["ventana"]["mejor_tramo_sin_tocar"]["trabajo"] == 200, r)
    r = juzga([(20, 100, 4), (20, 100, 4), (20, 100, 4)], (50, 5)); mira("evaluador: una ciencia que la base ya gastaba no es nueva", not r["mejora"] and not r["ciencia_nueva"], r)
    r = juzga([(20, 100, 0), (20, 100, 0)], (50, 5)); mira("evaluador: una que no gastaba, sí", r["mejora"] and r["ciencia_nueva"] == ["military"], r)
    r = juzga([(20, 0, 0), (20, 0, 0)], (0, 0)); mira("evaluador: de cero a cero no es mejora", r["mejora"] is False, r)
    r = juzga([(20, 0, 0), (20, 0, 0)], (10, 0)); mira("evaluador: empezar a investigar, sí", r["mejora"] is True, r)
    mira("evaluador: el listón sigue en el 5 %", [juzga([(20, 100, 0), (20, 100, 0)], (w, 0))["mejora"] for w in (104, 105)] == [False, True])

def con_juego(J, mira):
    W = J.W; S = "local s,f=game.surfaces.nauvis,game.forces.player "
    def h(a, bien, **k): r = J.ejecuta({"action": a, **k}); mira(f"auditoría: {a} {k}", r.startswith(bien), r); return r
    hay = lambda: (lambda m: m if isinstance(m, dict) else {})(W.mod("materiales"))
    W.L(S + '''f.research_all_technologies() local n=s.find_non_colliding_position("steel-chest",{-30,-30},50,1) local c=s.create_entity{name="steel-chest",position=n,force=f} for i,q in pairs{["iron-plate"]=200,["iron-gear-wheel"]=50,["copper-plate"]=100,wood=40,coal=50,rail=200,["train-stop"]=2,["stone-furnace"]=2,["gun-turret"]=4,["firearm-magazine"]=60} do c.insert{name=i,count=q} end rcon.print(1)'''); J.C.refresca()
    # una receta que da varias piezas: la que sobra vuelve
    a = hay(); W.paga({"transport-belt": 1})[1](); b = hay(); mira("auditoría: la cinta que sobra del lote vuelve", b.get("transport-belt", 0) - a.get("transport-belt", 0) == 1 and a["iron-plate"] - b["iron-plate"] == 1, (a, b))
    W.segundos = .5; t0 = W.L("rcon.print(game.tick)"); J._cobra_tiempo(); mira("auditoría: medio segundo de trabajo no se perdona", W.segundos == .5, W.segundos); W.segundos = 0.0
    r = W.mod("cobra", q={"iron-plate": 10 ** 6}); mira("auditoría: un cobro incompleto se nota", r.get("falta", {}).get("iron-plate", 0) > 0, r); W.L(S + 's.find_entities_filtered{name="steel-chest"}[1].insert{name="iron-plate",count=300} rcon.print(1)')
    # madera: el árbol entero
    W.L(S + 'for _,e in pairs(s.find_entities_filtered{type="tree"}) do e.destroy() end for i=1,3 do local p=s.find_non_colliding_position("tree-01",{20,20+3*i},40,1) s.create_entity{name="tree-01",position=p} end rcon.print(1)')
    a = hay().get("wood", 0); h("gather", "GATHERED 4 wood", item="wood", count=1); mira("auditoría: el árbol da toda su madera", hay().get("wood", 0) - a == 4, (a, hay().get("wood")))
    # dos raíles rectos cruzados: al quitar uno caído, el otro sigue apuntado; y la parada vuelve con su nombre
    x, y = json.loads(W.L(S + '''local p for i=0,200 do local q={2*(i%20)*3-59,-61-6*math.floor(i/20)} if s.count_entities_filtered{area={{q[1]-9,q[2]-9},{q[1]+9,q[2]+9}},type={"tree","simple-entity","cliff","resource"}}==0 and s.count_tiles_filtered{area={{q[1]-9,q[2]-9},{q[1]+9,q[2]+9}},collision_mask="water_tile"}==0 then p=q break end end
     for _,d in pairs{0,4} do s.create_entity{name="straight-rail",position=p,direction=d,force=f} end for i=1,3 do s.create_entity{name="straight-rail",position={p[1]+2*i,p[2]},direction=4,force=f} end local t=s.create_entity{name="train-stop",position={p[1]+6,p[2]+2},direction=4,force=f} t.backer_name="Mi parada" t.trains_limit=3 t.die("enemy") for _,e in pairs(s.find_entities_filtered{name="straight-rail",position=p,radius=.1}) do e.die("enemy") end rcon.print(helpers.table_to_json(p))'''))
    J.corre(.01); W.mod("desmonta", piezas=[["straight-rail", x, y, 0]]); L = [(q["name"], q["dir"]) for L in W.caidos().values() for q in L]; mira("auditoría: el raíl que lo cruza sigue apuntado", ("straight-rail", 4) in L and ("straight-rail", 0) not in L, L)
    h("repair", "REPAIRED"); r = W.L(S + 'local t=s.find_entities_filtered{type="train-stop"}[1] rcon.print(t.backer_name.." "..t.trains_limit)'); mira("auditoría: la parada recupera nombre y cupo", r == "Mi parada 3", r)
    # un fantasma no se pierde porque el plano sea malo
    W.L(S + 'local c=s.create_entity{name="iron-chest",position={%s,%s},force=f} c.die("enemy") rcon.print(1)' % (x - 5.5, y + 5.5)); J.corre(.01); W.mod("piezas", ents=[{"name": "iron-chest", "x": x - 5.5, "y": y + 5.5}, {"name": "no-existe", "x": 0, "y": 0}]); r = W.L(S + 'rcon.print(s.count_entities_filtered{type="entity-ghost",position={%s,%s},radius=.5})' % (x - 5.5, y + 5.5)); mira("auditoría: el fantasma sigue tras un plano rechazado", r == "1", r); h("repair", "REPAIRED")
    # si la obra falla a medias, la cinta que se quitó vuelve con lo que llevaba
    W.L(S + 'local b=s.create_entity{name="transport-belt",position={%s,%s},direction=4,force=f} b.get_transport_line(1).insert_at_back{name="iron-plate",count=1} rcon.print(1)' % (x - 5.5, y - 5.5))
    r = W.mod("piezas", ents=[{"name": "transport-belt", "x": x - 5.5, "y": y - 5.5, "dir": 0}, {"name": "rail-signal", "x": x + 40.5, "y": y + 40.5, "dir": 0}, {"name": "locomotive", "x": x - 5.5, "y": y - 8.5, "dir": 0}], quita=[[x - 5.5, y - 5.5]])
    n = W.L(S + 'local b=s.find_entities_filtered{name="transport-belt",position={%s,%s},radius=.4}[1] rcon.print(b and (b.direction..":"..b.get_item_count("iron-plate")) or "no")' % (x - 5.5, y - 5.5)); mira("auditoría: la cinta vuelve con su carga", r["ok"] or n == "4:1", (r, n))
    # torretas junto a otra que ya estaba
    a = W.mod("piezas", ents=[{"name": "gun-turret", "x": x - 20, "y": y, "dir": 0}]); a = hay().get("firearm-magazine", 0); W.F["F900"] = {"clase": "factory", "item": "x", "por_min": 1, "entra": [], "fluidos": [], "sale": None, "conectado": ["power"], "piezas": [], "caja": [x - 14, y - 2, x - 10, y + 2]}
    r = J.ejecuta({"action": "defend", "factory": "F900", "turrets": 2}); t = [n for n in W.F if W.F[n]["clase"] == "defence"]; d = hay().get("firearm-magazine", 0)
    if t: q = json.loads(W.L(S + 'local o={} for _,p in pairs{%s} do o[#o+1]=s.find_entities_filtered{name="gun-turret",position=p,radius=.4}[1].get_item_count("firearm-magazine") end rcon.print(helpers.table_to_json(o))' % ",".join(f"{{{p[1]},{p[2]}}}" for p in W.F[t[0]]["piezas"]))); mira("auditoría: cada torreta nueva recibe sus diez cargadores", q == [10, 10] and a - d == 20, (r, q, a, d)); W.desmonta(t[0])
    # otra pieza caída de la misma construcción corta la espera; y una muerte que no es de enemigos no es un ataque
    W.F["F900"]["piezas"] = [["iron-chest", x - 5.5, y + 5.5], ["transport-belt", x - 5.5, y - 5.5]]; W.L(S + 'for _,p in pairs{{%s,%s}} do for _,e in pairs(s.find_entities_filtered{position=p,radius=.4,force=f}) do e.die("enemy") end end rcon.print(1)' % (x - 5.5, y + 5.5)); J.corre(.01)
    n0 = len(W.mod("caidos")["ataques"]); W.L("/c" and S + 'script.on_nth_tick(7,nil) rcon.print(1)'); real = J.corre
    def corre(m, para=None):
        W.L(S + 'for _,e in pairs(s.find_entities_filtered{name="transport-belt",position={%s,%s},radius=.4}) do e.die("player") end rcon.print(1)' % (x - 5.5, y - 5.5)); return real(m, para)
    J.corre = corre; r = J.ejecuta({"action": "wait", "minutes": 5}); J.corre = real; mira("auditoría: otra baja de la misma construcción corta la espera", "CUT SHORT" in r, r[:200]); mira("auditoría: lo que no rompen los enemigos no cuenta como ataque", len(W.mod("caidos")["ataques"]) == n0, W.mod("caidos")["ataques"]); W.F.pop("F900", None)
    # una mina no se pone pegada a un nido
    W.L(S + 'for _,e in pairs(s.find_entities_filtered{name="uranium-ore"}) do e.destroy() end for i=0,20 do for j=-3,3 do s.create_entity{name="iron-ore",position={%s+i,%s+j},amount=5000} end end for _,e in pairs(s.find_entities_filtered{type="resource",name="iron-ore"}) do if math.abs(e.position.x-(%s)-10)>14 or math.abs(e.position.y-(%s))>6 then e.destroy() end end s.create_entity{name="biter-spawner",position={%s+10,%s-25},force="enemy"} s.find_entities_filtered{name="steel-chest"}[1].insert{name="electric-mining-drill",count=8} s.find_entities_filtered{name="steel-chest"}[1].insert{name="transport-belt",count=80} s.find_entities_filtered{name="steel-chest"}[1].insert{name="small-electric-pole",count=20} rcon.print(1)' % ((x - 10, y + 40) * 3)); J.corre(.01)
    r = J.ejecuta({"action": "mine", "item": "iron-ore", "per_min": 60}); mira("auditoría: no pone una mina pegada a un nido", r.startswith("NOT DONE") and "nest" in r, r); W.L(S + 'for _,e in pairs(s.find_entities_filtered{force="enemy"}) do e.destroy() end rcon.print(1)')
    r = h("mine", "PLACED", item="iron-ore", per_min=60); n = list(W.F)[-1]; mira("auditoría: sin nido, sí", n in W.F and W.F[n]["clase"] == "mine", r)
    # un lado de la cinta da un carril; dos minas a la vez no se pisan bajo tierra; una tubería mira la red a la que se une
    from factorio_ia.mundo import E as _E, SALTO, NoSePuede
    M0 = W.mapa; visto = []
    class Fin(Exception): pass
    def mapa(*q, **k): m = M0(*q, **k); L0 = m.larga; m.larga = lambda *z: (visto.append(set(m.tramos)), L0(*z))[1]; return m
    W.mapa = mapa; u = [{"name": "underground-belt", "x": x + .5, "y": y + 60.5, "dir": 4, "boca": "input", "id": "o"}, {"name": "underground-belt", "x": x + 4.5, "y": y + 60.5, "dir": 4, "boca": "output", "id": "o"}]
    try: W.lleva("iron-ore", [((int(x) + 10, int(y) + 70), _E)], ((int(x) - 10, int(y) + 70), _E), extra=u)
    except NoSePuede: pass
    finally: W.mapa = M0
    mira("auditoría: el túnel de la otra mina se tiene en cuenta", visto and (4, (int(x) + 2, int(y) + 60)) in visto[0], visto[:1] and sorted(visto[0])[:9])
    # lo que sale por un tubo no va en estos vagones; una entrada libre se conecta en llano; y lo construido se apunta en el acto
    base = {"por_min": 1, "entra": [], "fluidos": [], "sale": None, "piezas": [], "conectado": ["power"], "caja": [0, 0, 1, 1]}; W.F["F920"] = {**base, "clase": "factory", "item": "crude-oil", "sale": {"c": [900, 0], "tipo": "pipe"}}
    r = J.ejecuta({"action": "train", "from": "F920", "near": "base"}); mira("auditoría: un tren para un fluido se explica", r.startswith("NOT DONE") and "pipe" in r, r); W.F.pop("F920")
    s0 = [int(x) + 30, int(y) - 60]; W.L(S + 'local t={} for i=-42,10 do for j=-34,34 do local q={%d+i,%d+j} t[#t+1]={name="landfill",position=q} end end s.set_tiles(t) for _,e in pairs(s.find_entities_filtered{area={{%d-42,%d-34},{%d+10,%d+34}}}) do if e.type~="character" then e.destroy() end end s.find_entities_filtered{name="steel-chest"}[1].insert{name="transport-belt",count=100} s.create_entity{name="transport-belt",position={%d+.5,%d+.5},direction=4,force=f} rcon.print(1)' % (*s0, *s0, *s0, *s0))
    W.F["F921"] = {**base, "clase": "factory", "item": "x", "caja": [s0[0], s0[1] - 2, s0[0] + 4, s0[1] + 2], "entra": [{"c": s0, "tipo": "transport-belt", "lados": {"1": "iron-ore", "2": "coal"}, "mezcla": None}]}
    try: W.mezclas("F921"); r = [q[0] for q in W.F["F921"]["piezas"]]
    except NoSePuede as e: r = [str(e)]
    mira("auditoría: una entrada libre se conecta en llano", r and set(r) == {"transport-belt"}, Counter(r)); g = json.loads(W.r.lua('rcon.print(remote.call("companero_ia","registro"))')); mira("auditoría: lo construido queda apuntado en la partida", len(g.get("F921", {}).get("piezas", ())) == len(r) and g["F921"]["entra"][0]["mezcla"], g.get("F921")); W.desmonta("F921")
    # desmontar quien hace una ciencia: los laboratorios que la recibían ya no la tienen conectada
    base = {"por_min": 1, "entra": [], "fluidos": [], "sale": None, "piezas": [], "caja": [0, 0, 1, 1]}
    W.F["F910"] = {**base, "clase": "labs", "item": "research", "conectado": ["power", "automation-science-pack"]}; W.F["F911"] = {**base, "clase": "factory", "item": "automation-science-pack", "conectado": ["power", "labs"], "bloques": ["F910"]}; W.desmonta("F911")
    mira("auditoría: al quitar una ciencia, sus laboratorios se quedan sin ella", W.F["F910"]["conectado"] == ["power"], W.F["F910"]); W.F.pop("F910")
    # estados largos: lo que va bien se resume y no se pierde ninguna construcción
    from factorio_ia import jugador
    t = J.estado(); v = jugador.TOPE_ESTADO; jugador.TOPE_ESTADO = 10; W.F[n]["destino"] = "F1"; W.F[n]["conectado"] = ["power"]; r = J.estado(); jugador.TOPE_ESTADO = v; W.F[n].pop("destino"); mira("auditoría: el estado resumido nombra todas las construcciones", all(k in r for k in W.F), r[-600:]); mira("auditoría: el estado resumido no pliega ningún problema", r.count("PROBLEM:") == t.count("PROBLEM:"), r[-900:]); q = J.ejecuta({"action": "inspect", "item": n}); mira("ficha: una construcción por su nombre", q.startswith(f"- {n}: ") and "\n- " not in q, q)
    # una veta estrecha de norte a sur: la mina se pone de pie y saca mineral; y una cinta que podría cruzar la veta la rodea
    c0 = [int(x) + 14, int(y) - 60]; guardado = W.J(S + 'local o={} for _,e in pairs(s.find_entities_filtered{name="iron-ore"}) do o[#o+1]={e.position.x,e.position.y,e.amount} e.destroy() end rcon.print(helpers.table_to_json(o))')
    W.L(S + 'for i=0,5 do for j=-14,14 do s.create_entity{name="iron-ore",position={%d+i,%d+j},amount=5000} end end local c=s.find_entities_filtered{name="steel-chest"}[1] c.insert{name="electric-mining-drill",count=8} c.insert{name="transport-belt",count=60} c.insert{name="small-electric-pole",count=20} rcon.print(1)' % tuple(c0))
    M = W.mapa((c0[0] - 25, c0[1] - 25, c0[0] + 30, c0[1] + 25)); M.larga((c0[0] - 6, c0[1]), 4, (c0[0] + 12, c0[1]), 4, "transport-belt", "o"); r = [e for e in M.ents if (int(e["x"] // 1), int(e["y"] // 1)) in M.mineral]; mira("cintas: rodean el mineral o pasan por debajo", M.ents and len(r) <= 2 and len(M.mineral) == 174, r)
    r = h("mine", "PLACED", item="iron-ore", per_min=330); n = list(W.F)[-1]; q = W.F[n]["caja"]; mira("mina: de pie cuando la veta va de norte a sur", q[3] - q[1] > q[2] - q[0] and "8 electric drills" in r and any(e[0] == "underground-belt" for e in W.F[n]["piezas"]), (r, q))
    p = next(e for e in W.F[n]["piezas"] if e[0] == "small-electric-pole"); W.L(S + 's.create_entity{name="electric-energy-interface",position={%s-5,%s},force=f} s.create_entity{name="medium-electric-pole",position={%s-7,%s},force=f} local l=s.find_entities_filtered{name="medium-electric-pole"} rcon.print(1)' % (p[1], p[2], p[1], p[2])); J.ejecuta({"action": "power", "factory": n}); J.corre(1.5)
    r = W.L(S + 'local e=s.find_entities_filtered{position={%s+.5,%s+.5},type="transport-belt"}[1] rcon.print(e and (e.direction.." "..e.get_item_count("iron-ore")) or "nada")' % tuple(W.F[n]["sale"]["c"])).split(); mira("mina: de pie también saca el mineral, hacia el este", r[0] == "4" and int(r[1]) > 0, (r, J.dentro().get(n), J.fallos().get(n)))
    W.L(S + 'for _,e in pairs(s.find_entities_filtered{type={"transport-belt","underground-belt"},area={{%d,%d},{%d,%d}}}) do for l=1,e.get_max_transport_line_index() do e.get_transport_line(l).clear() end end rcon.print(1)' % tuple(W.F[n]["caja"])); J.corre(.03); r = [v for v in J.dentro().get(n, {}).values()]; mira("mina compacta: trabajan todos los taladros", sum(v["w"] for v in r) == 8, r); W.desmonta(n)
    W.L(S + 'for _,e in pairs(s.find_entities_filtered{name="iron-ore"}) do e.destroy() end for _,q in pairs(%s) do s.create_entity{name="iron-ore",position={q[1],q[2]},amount=q[3]} end rcon.print(1)' % ("{" + ",".join("{%s,%s,%s}" % tuple(q) for q in guardado) + "}"))
    # en una veta ocupada, los huecos se llenan con taladros que descargan en la cinta que ya hay
    c = W.F["F902"]["sale"]["c"]; W.L(S + 'for i=-5,0 do for j=-3,3 do if s.count_entities_filtered{name="iron-ore",position={%d+i+.5,%d+j+.5},radius=.3}==0 then s.create_entity{name="iron-ore",position={%d+i,%d+j},amount=5000} end end end rcon.print(1)' % (*c, *c))
    k = {z: len(f["piezas"]) for z, f in W.F.items() if f["clase"] == "mine"}; v = [r for _ in range(8) if "went into the gaps" in (r := J.ejecuta({"action": "mine", "item": "iron-ore", "per_min": 500}))]; mas = [z for z in k if len(W.F[z]["piezas"]) > k[z]]
    mira("mina: aprovecha los huecos de una veta ocupada", v and mas, (r, k)); r = W.J(S + 'local o={0,0} for _,e in pairs(s.find_entities_filtered{type="mining-drill",force=f}) do o[1]=o[1]+1 local t=s.find_entities_filtered{position=e.drop_position,radius=.2,type={"transport-belt","underground-belt","furnace","container"}} if #t==0 then o[2]=o[2]+1 end end rcon.print(helpers.table_to_json(o))'); mira("mina: todos los taladros descargan en algo", r[0] > 8 and r[1] == 0, r)
    # cuando no cabe otra mina se dice cuánto queda, quién lo tiene ya y si se conoce otra veta
    W.L(S + 'local c=s.find_entities_filtered{name="steel-chest"}[1] c.insert{name="electric-mining-drill",count=60} c.insert{name="transport-belt",count=400} c.insert{name="small-electric-pole",count=60} rcon.print(1)')
    for _ in range(25):
        r = J.ejecuta({"action": "mine", "item": "iron-ore", "per_min": 240})
        if "PLACED" not in r: break
    mira("mina: el rechazo dice lo que queda y de quién es", "no free row" in r and "k left" in r and "within reach of drills" in r and "No other iron-ore patch is known" in r, r)
    # planos del jugador: se leen, se giran para que la salida mire al este, se pagan, se conectan y producen
    W.L(S + 'f.technologies["electronics"].researched=true f.technologies["automation"].researched=true rcon.print(1)'); J.C.refresca(); ox, oy = int(x) + 400, int(y) + 400
    def plano(ents, nombre):
        return {"n": nombre, "t": W.L(S + 's.request_to_generate_chunks({%d,%d},2) s.force_generate_chunk_requests() for _,e in pairs(s.find_entities_filtered{area={{%d-12,%d-12},{%d+12,%d+12}}}) do if e.type~="character" then e.destroy() end end local t={} for i=-12,12 do for j=-12,12 do t[#t+1]={name="grass-1",position={%d+i,%d+j}} end end s.set_tiles(t) for _,q in pairs(helpers.json_to_table([=[%s]=])) do s.create_entity{name=q[1],position={%d+q[2],%d+q[3]},direction=q[4],recipe=q[5],type=q[6],force=f} end local i=game.create_inventory(1) i[1].set_stack("blueprint") i[1].create_blueprint{surface=s,force=f,area={{%d-12,%d-12},{%d+12,%d+12}}} local r=i[1].export_stack() i.destroy() for _,e in pairs(s.find_entities_filtered{force=f,area={{%d-12,%d-12},{%d+12,%d+12}}}) do e.destroy() end rcon.print(r)' % (ox, oy, *(ox, oy) * 2, ox, oy, json.dumps(ents), ox, oy, *(ox, oy) * 4))}
    A1 = [["assembling-machine-1", .5, .5, 0, "iron-gear-wheel"], ["inserter", -1.5, .5, 12], ["inserter", 2.5, .5, 12], ["small-electric-pole", -1.5, 1.5, 0], ["small-electric-pole", 2.5, 1.5, 0]] + [["transport-belt", -2.5, i + .5, 0] for i in range(-3, 4)] + [["transport-belt", 3.5, i + .5, 0] for i in range(-3, 4)]
    T = [plano(A1, "engranajes")]; W._textos = lambda: T; r = J.ejecuta({"action": "blueprints"}); mira("planos: la lista dice qué hace y qué pide", '"engranajes"' in r and "Makes iron-gear-wheel" in r and "Takes iron-plate" in r, r)
    W.L(S + 'local c=s.find_entities_filtered{name="steel-chest"}[1] for k,v in pairs{["assembling-machine-1"]=2,inserter=6,["transport-belt"]=300,["small-electric-pole"]=30,["underground-belt"]=20,splitter=4} do c.insert{name=k,count=v} end rcon.print(1)')
    antes = W.mod("materiales").get("assembling-machine-1", 0); r = J.ejecuta({"action": "place_blueprint", "name": "Engranajes", "near": "base"}); n = list(W.F)[-1]; f = W.F[n]; mira("planos: se coloca girado, pagado y como fábrica", r.startswith("PLACED") and "turned" in r and f["clase"] == "factory" and f["item"] == "iron-gear-wheel" and f["sale"] and antes - W.mod("materiales").get("assembling-machine-1", 0) == 1 and [b["items"] for b in f["bocas"]] == [["iron-plate"]], (r, f.get("bocas"), f["sale"]))
    if f.get("bocas"):
        c = f["caja"]; W.L(S + 'local a,b=%d,%d for _,q in pairs{{"electric-energy-interface",0},{"medium-electric-pole",3},{"solar-panel",6}} do local p=s.find_non_colliding_position(q[1],{a+q[2],b},6,.5) s.create_entity{name=q[1],position=p,force=f} end rcon.print(1)' % (c[2] + 12, c[3] + 8)); J.corre(.02)
        r = J.ejecuta({"action": "power", "factory": n}); mira("planos: se conecta la luz", r.startswith("CONNECTED"), r)
        c = f["caja"]; q = W.L(S + 'local n=0 for j=0,25 do for _,x0 in pairs{%d-24,%d-30,%d-36} do local ok=true for i=0,5 do if not s.can_place_entity{name="transport-belt",position={x0+i+.5,%d+j+.5},force=f} then ok=false end end if ok and n==0 then n=1 for i=0,5 do local b=s.create_entity{name="transport-belt",position={x0+i+.5,%d+j+.5},direction=4,force=f} for l=1,2 do for k=1,4 do b.get_transport_line(l).insert_at_back{name="iron-plate",count=1} end end end rcon.print(x0+5 .." "..%d+j) return end end end rcon.print("no")' % (c[0], c[0], c[0], c[1], c[1], c[1])).split()
        W.F["F940"] = {**base, "conectado": ["power"], "clase": "factory", "item": "iron-plate", "sale": {"c": [int(q[0]), int(q[1])], "tipo": "transport-belt"}, "por_min": 60}; r = J.ejecuta({"action": "connect", "item": "iron-plate", "to": n}); mira("planos: se conecta su entrada", r.startswith("CONNECTED"), r); J.corre(1.5); r = J.dentro()[n]; mira("planos: produce", any(v["hecho"] > 0 for v in r.values()), (r, J.fallos().get(n), J.estado()[-600:])); W.F.pop("F940")
        r = J.ejecuta({"action": "dismantle", "factory": n}); mira("planos: se desmonta", r.startswith("DISMANTLED") and n not in W.F, r)
    W.L(S + 'f.technologies["oil-processing"].researched=true f.technologies["sulfur-processing"].researched=true local c=s.find_entities_filtered{name="steel-chest"}[1] c.insert{name="chemical-plant",count=1} c.insert{name="pipe",count=20} rcon.print(1)'); J.C.refresca()
    T[:] = [plano([["chemical-plant", .5, .5, 0, "sulfuric-acid"]], "acido")]; r = J.ejecuta({"action": "place_blueprint", "name": "acido", "near": "base"}); n = list(W.F)[-1]; f = W.F[n]; q = [(z["c"][0] + .5, z["c"][1] + .5) for z in f["fluidos"]]; mira("planos: en la boca de cada fluido queda su tubo", r.startswith("PLACED") and [z["fluido"] for z in f["fluidos"]] == ["water"] and f["sale"] and f["sale"]["tipo"] == "pipe" and W.L(S + 'local e=s.find_entity("chemical-plant",{%s,%s}) local n=0 for i=1,e.fluids_count do for _,k in pairs(e.get_fluid_box_pipe_connections(i)) do if k.target then n=n+1 end end end rcon.print(n)' % next((z[1], z[2]) for z in f["piezas"] if z[0] == "chemical-plant")) == "2" and "iron-plate, sulfur" in r.replace("sulfur, iron-plate", "iron-plate, sulfur"), (r, f["fluidos"], f["sale"], q)); J.ejecuta({"action": "dismantle", "factory": n}); W.mod("cobra", q={"pipe": W.mod("materiales").get("pipe", 0)})
    r = J.ejecuta({"action": "place_blueprint", "name": "nada", "near": "base"}); mira("planos: uno que no existe se dice", r.startswith("NOT DONE") and "no blueprint" in r, r); r = J.ejecuta({"action": "inspect", "item": "chemical-plant"}); mira("ficha: medidas, energía y fluidos", "3x3 tiles" in r and "210 kW" in r and r.count("Fluid output") == 2 and "build knows" in r and "parameter" not in r, r)
    W.F["F950"] = {**base, "clase": "power", "item": "electricity", "conectado": ["water", "coal"]}; r = W.espera("F950"); W.F["F950"]["conectado"].append("power"); mira("central: con carbón pero sin unir a la red, se dice que falta la luz", "still needs: power" in r and "everything it needs" in W.espera("F950"), (r, W.espera("F950"))); W.F.pop("F950")
    # laboratorios en cadena: cuentan todos, y si falta ciencia no se aconseja hacer más laboratorios
    lx, ly = int(x) + 480, int(y) + 400; W.L(S + 's.request_to_generate_chunks({%d,%d},2) s.force_generate_chunk_requests() local X,Y=%d,%d for _,e in pairs(s.find_entities_filtered{area={{X-24,Y-10},{X+16,Y+10}}}) do if e.type~="character" then e.destroy() end end local t={} for i=-24,16 do for j=-10,10 do t[#t+1]={name="grass-1",position={X+i,Y+j}} end end s.set_tiles(t) for i=-20,0 do local b=s.create_entity{name="transport-belt",position={X+i+.5,Y+.5},direction=4,force=f} b.get_transport_line(1).insert_at_back{name="automation-science-pack",count=1} end s.create_entity{name="inserter",position={X+.5,Y-.5},direction=8,force=f} s.create_entity{name="lab",position={X+.5,Y-2.5},force=f} s.create_entity{name="inserter",position={X+2.5,Y-2.5},direction=12,force=f} s.create_entity{name="lab",position={X+4.5,Y-2.5},force=f} rcon.print(1)' % (lx, ly, lx, ly)); J.corre(.02)
    t = W._cintas_labs("automation-science-pack"); g = next((g for g in t["g"] or [] if g["cinta"][0][1] == ly), None); mira("laboratorios: la cinta cuenta también los que reciben de otro laboratorio", g and g["labs"] == 2 and g["sin"] == 2 and t["sin"] >= 2, t)
    W.F["F951"] = {**base, "clase": "factory", "item": "automation-science-pack", "conectado": ["power", "labs"], "sale": {"c": [lx - 30, ly], "tipo": "transport-belt"}}; r = J.ejecuta({"action": "connect", "item": "automation-science-pack", "to": "labs"}); mira("laboratorios: si llega poca ciencia, se dice que hay que hacer más, no más laboratorios", "More labs would not help" in r and "F951" in r, r)
    W.L(S + 'for _,l in pairs(s.find_entities_filtered{force=f,type="lab"}) do l.insert{name="automation-science-pack",count=2} end rcon.print(1)'); r = J.ejecuta({"action": "connect", "item": "automation-science-pack", "to": "labs"}); mira("laboratorios: con todos servidos, sí se aconsejan más", "build more labs" in r, r); W.F.pop("F951")
    W.L(S + 'for _,e in pairs(s.find_entities_filtered{force=f,area={{%d-24,%d-10},{%d+16,%d+10}}}) do e.destroy() end rcon.print(1)' % (lx, ly, lx, ly))
    # la línea de la fábrica está rodeada: la mina nueva entra por la cinta de otra mina que ya la alimenta; y al quitar esa, se dice
    W.L(S + 'local X,Y=%d,%d local function b(x,y,d) s.create_entity{name="transport-belt",position={X+x+.5,Y+y+.5},direction=d,force=f} end for i=-20,-8 do b(i,0,4) end for i=-7,2 do b(i,0,4) for _,j in pairs{-2,-1,1,2} do s.create_entity{name="stone-wall",position={X+i+.5,Y+j+.5},force=f} end end s.create_entity{name="stone-wall",position={X+3.5,Y+.5},force=f} b(-18,6,4) rcon.print(1)' % (lx, ly))
    caj = lambda a, b, c, d: [lx + a, ly + b, lx + c, ly + d]; W.F["F960"] = {**base, "clase": "factory", "item": "iron-plate", "conectado": ["power", "iron-ore"], "caja": caj(4, -2, 8, 2), "lineas": {"iron-ore": [[lx + i, ly, 4] for i in range(2, -8, -1)]}}
    W.F["F961"] = {**base, "clase": "mine", "item": "iron-ore", "conectado": ["power"], "destino": "F960", "sale": {"c": [lx - 20, ly], "tipo": "transport-belt"}, "caja": caj(-20, -1, -8, 1), "piezas": [["transport-belt", lx + i + .5, ly + .5] for i in range(-20, -7)]}
    W.F["F962"] = {**base, "clase": "mine", "item": "iron-ore", "conectado": ["power"], "sale": {"c": [lx - 18, ly + 6], "tipo": "transport-belt"}, "caja": caj(-18, 6, -17, 7), "piezas": [["transport-belt", lx - 17.5, ly + 6.5]]}
    r = J.ejecuta({"action": "connect", "item": "iron-ore", "to": "F960"}); mira("mina: si la línea está rodeada, entra por la cinta de otra que ya la alimenta", r.startswith("CONNECTED") and "belt of F961" in r and W.F["F962"].get("destino") == "F960", r)
    r = J.ejecuta({"action": "dismantle", "factory": "F961"}); mira("mina: al quitar la otra, se dice que esta ya no llega", "F962" in r and "connect it again" in r and not W.F["F962"].get("destino") and "iron-ore" not in W.F["F960"]["conectado"], (r, W.F["F962"]))
    W.F.pop("F960"); W.F.pop("F962"); W.L(S + 'for _,e in pairs(s.find_entities_filtered{force=f,area={{%d-24,%d-10},{%d+16,%d+10}}}) do e.destroy() end rcon.print(1)' % (lx, ly, lx, ly))
    # se quita la mina que llenaba una línea: se dice a quién deja sin nada, y otra mina alarga la línea que sigue en pie, con lo que también vive quien bebe de ella
    W.L(S + 'local X,Y=%d,%d local function b(x,y,d) s.create_entity{name="transport-belt",position={X+x+.5,Y+y+.5},direction=d,force=f} end for i=-20,2 do b(i,0,4) end b(-12,6,4) rcon.print(1)' % (lx, ly)); ent = {"c": [lx + 12, ly - 1], "tipo": "transport-belt", "lados": {"1": "iron-ore"}, "mezcla": [lx + 3, ly + 1]}
    W.F["F970"] = {**base, "clase": "factory", "item": "iron-plate", "conectado": ["power", "iron-ore"], "caja": caj(4, -2, 8, 2), "entra": [ent], "lineas": {"iron-ore": [[lx + i, ly, 4] for i in range(2, -16, -1)]}}
    W.F["F971"] = {**base, "clase": "factory", "item": "steel-plate", "conectado": ["power", "iron-ore"], "caja": caj(9, -2, 12, 2), "entra": [{**ent}], "lineas": {"iron-ore": [[lx + i, ly, 4] for i in range(0, -4, -1)]}}
    W.F["F972"] = {**base, "clase": "mine", "item": "iron-ore", "conectado": ["power"], "destino": "F970", "ramas": ["F971"], "sale": {"c": [lx - 16, ly], "tipo": "transport-belt"}, "caja": caj(-20, -1, -16, 1), "piezas": [["transport-belt", lx + i + .5, ly + .5] for i in range(-20, -15)]}
    W.F["F973"] = {**base, "clase": "mine", "item": "iron-ore", "conectado": ["power"], "sale": {"c": [lx - 12, ly + 6], "tipo": "transport-belt"}, "caja": caj(-13, 5, -11, 7), "piezas": [["transport-belt", lx - 11.5, ly + 6.5]]}
    r = J.ejecuta({"action": "dismantle", "factory": "F972"}); mira("línea vieja: al quitar la mina se dice a quién deja sin nada", "F970, F971 took iron-ore from it" in r, r)
    r = J.ejecuta({"action": "connect", "item": "iron-ore", "to": "F970"}); D = W._duenos([lx + 2, ly], "iron-ore"); mira("línea vieja: la mina nueva la alarga en vez de chocar con ella", r.startswith("CONNECTED") and "old iron-ore line" in r and D == ["F973"] and W.F["F973"].get("destino") == "F970" and "iron-ore" in W.F["F970"]["conectado"], (r, D)); mira("línea vieja: también revive quien bebía de ella", "F971" in r and "iron-ore" in W.F["F971"]["conectado"] and "F971" in W.F["F973"].get("ramas", ()), r)
    W.F["F971"]["conectado"].remove("iron-ore"); W.F["F973"]["ramas"] = []; r = J.ejecuta({"action": "connect", "item": "iron-ore", "to": "F971"}); mira("línea vieja: si sigue unida, solo lo apunta", "Nothing had to be built" in r and W.F["F973"]["ramas"] == ["F971"], r)
    for k in ("F970", "F971", "F973"): W.F.pop(k)
    W.L(S + 'for _,e in pairs(s.find_entities_filtered{force=f,area={{%d-24,%d-10},{%d+16,%d+10}}}) do e.destroy() end rcon.print(1)' % (lx, ly, lx, ly))
    # desmontar no apaga a los demás: se quedan los postes que unen o iluminan algo de otro, y solo esos
    W.L(S + 'local X,Y=%d,%d local function p(n,x,y) return s.create_entity{name=n,position={X+x,Y+y},force=f} end p("electric-energy-interface",-18,0) for _,x in pairs{-15.5,-10.5,-5.5,-.5} do p("small-electric-pole",x,.5) end p("small-electric-pole",-10.5,5.5) p("lab",2.5,2.5) p("assembling-machine-1",-10.5,8.5) rcon.print(1)' % (lx, ly))
    P = lambda *q: [["small-electric-pole", lx + x, ly + y] for x, y in q]; W.F["F980"] = {**base, "clase": "factory", "item": "iron-plate", "conectado": ["power"], "caja": caj(-12, 0, -4, 10), "piezas": P((-10.5, .5), (-5.5, .5), (-10.5, 5.5)) + [["assembling-machine-1", lx - 10.5, ly + 8.5]]}; W.F["F981"] = {**base, "clase": "labs", "item": "research", "conectado": ["power"], "caja": caj(-1, 0, 4, 4), "piezas": P((-.5, .5)) + [["lab", lx + 2.5, ly + 2.5]]}
    J.corre(.05); r = J.ejecuta({"action": "dismantle", "factory": "F980"}); J.corre(.05); q = W.L(S + 'local l=s.find_entity("lab",{%s,%s}) rcon.print(tostring(l.status~=defines.entity_status.no_power and l.is_connected_to_electric_network()).." "..s.count_entities_filtered{name="small-electric-pole",area={{%d-24,%d-10},{%d+16,%d+10}}}.." "..s.count_entities_filtered{name="assembling-machine-1",area={{%d-24,%d-10},{%d+16,%d+10}}})' % (lx + 2.5, ly + 2.5, *(lx, ly) * 4)); mira("desmontar: los postes que dan luz a otros se quedan, y solo esos", q == "true 4 0" and "2 of its electric poles stay" in r and len(W.F["F981"]["piezas"]) == 4, (q, r, W.F["F981"]["piezas"]))
    r = J.ejecuta({"action": "dismantle", "factory": "F981"}); mira("desmontar: cuando ya nadie los usa, se van", "stay" not in r and W.L(S + 'rcon.print(s.count_entities_filtered{name="small-electric-pole",area={{%d-24,%d-10},{%d+16,%d+10}}})' % (*(lx, ly) * 2,)) == "1", r)
    W.L(S + 'for _,e in pairs(s.find_entities_filtered{force=f,area={{%d-24,%d-10},{%d+16,%d+10}}}) do e.destroy() end rcon.print(1)' % (lx, ly, lx, ly))
    # una fábrica de ciencia que solo sirve a laboratorios que van sobrados da un ramal a la línea de los que no tienen
    W.L(S + 'local X,Y=%d,%d local A="automation-science-pack" local function p(n,x,y,d) return s.create_entity{name=n,position={X+x,Y+y},direction=d,force=f} end for i=-20,4 do p("transport-belt",i+.5,-5.5,4) p("transport-belt",i+.5,5.5,4) end p("steel-chest",-21.5,-5.5).insert{name=A,count=200} p("inserter",-20.5,-5.5,12) for i=-20,4 do s.find_entity("transport-belt",{X+i+.5,Y-5.5}).get_transport_line(1).insert_at_back{name=A,count=1} end s.find_entity("transport-belt",{X+4.5,Y+5.5}).get_transport_line(1).insert_at_back{name=A,count=1} p("inserter",4.5,-6.5,8) p("lab",4.5,-8.5).insert{name=A,count=5} p("inserter",4.5,4.5,8) p("lab",4.5,2.5) rcon.print(1)' % (lx, ly))
    J.corre(.02)
    A = "automation-science-pack"; cin = lambda y: [["transport-belt", lx + i + .5, ly + y + .5] for i in range(-20, 5)]; car = lambda y: [{"item": A, "l": 0, "c": [[lx + i, ly + y] for i in range(4, -21, -1)]}]
    W.F["F990"] = {**base, "clase": "factory", "item": A, "por_min": 24, "conectado": ["power", "labs"], "sale": {"c": [lx - 20, ly - 6], "tipo": "transport-belt"}, "caja": caj(-24, -7, -21, -4), "piezas": cin(-6), "carriles": car(-6)}; W.F["F991"] = {**base, "clase": "factory", "item": A, "por_min": 12, "conectado": ["power", "labs"], "sale": {"c": [lx - 20, ly + 5], "tipo": "transport-belt"}, "caja": caj(-24, 4, -21, 7), "piezas": cin(5), "carriles": car(5)}
    r = J.ejecuta({"action": "connect", "item": A, "to": "labs"}); D = W._duenos([lx + 4, ly + 5], A); mira("laboratorios: el ramal sale de la que va sobrada y llega a los que no tienen", r.startswith("CONNECTED: F990") and D == ["F990", "F991"], (r, D))
    for k in ("F990", "F991"): W.F.pop(k)
    W.L(S + 'for _,e in pairs(s.find_entities_filtered{force=f,area={{%d-24,%d-10},{%d+16,%d+10}}}) do e.destroy() end rcon.print(1)' % (lx, ly, lx, ly))
    # una fábrica con piezas intermedias gasta lo que pide el producto final, no lo que gastarían todas sus máquinas a tope
    W.L(S + 'local X,Y=%d,%d for i,r in pairs{"automation-science-pack","iron-gear-wheel"} do s.create_entity{name="assembling-machine-1",position={X-20+4*i+.5,Y+.5},force=f,recipe=r} end rcon.print(1)' % (lx, ly))
    W.F["F995"] = {**base, "clase": "factory", "item": "automation-science-pack", "caja": caj(-20, -4, 0, 4)}; r = [round(W.gasta(i, "F995"), 1) for i in ("iron-plate", "copper-plate")]; W.F.pop("F995")
    mira("gasto: lo marca el producto final, no las máquinas intermedias", r == [12, 6], r)      # la máquina de engranajes sola gastaría 120
    W.L(S + 'for _,e in pairs(s.find_entities_filtered{force=f,area={{%d-24,%d-10},{%d+16,%d+10}}}) do e.destroy() end rcon.print(1)' % (lx, ly, lx, ly))
    # el ritmo de una mina es el mismo en el estado largo, en el resumido y en su ficha, y no cuenta los taladros sin mineral
    W.F["F996"] = {**base, "clase": "mine", "item": "iron-ore", "por_min": 240, "conectado": ["power"], "destino": "F1", "sale": {"c": [lx, ly], "tipo": "transport-belt"}, "caja": caj(-20, -4, 0, 4), "piezas": [["electric-mining-drill", 0, 0]] * 8}; dv = J.dentro
    J.dentro = lambda: {**dv(), "F996": {"electric-mining-drill": {"n": 7, "w": 5, "llena": 0, "hecho": 0, "otros": {"no_minable_resources": 2}, "falta": {}}}}
    v = jugador.TOPE_ESTADO; jugador.TOPE_ESTADO = 10**6; a = J.estado(); jugador.TOPE_ESTADO = 10; b = J.estado(); jugador.TOPE_ESTADO = v; J.dentro = dv; W.F.pop("F996")
    mira("mina: su ritmo es el mismo en todos los informes y no cuenta los taladros agotados", "F996: mine of iron-ore, up to 150/min (240/min when it was placed)" in a and "F996 iron-ore mine 150/min to F1" in b, (a[-900:], b[-900:]))
    # si se corta el socket RCON, reconecta sin perder la sesión ni tirar answer; si no vuelve, avisa claro
    import contextlib, io
    from factorio_ia import mcp
    s_ = mcp.Servidor(); s_.J = J; ob_, av_ = J.obra, J.avisado; J.obra, J.avisado = None, True
    class _Roto:
        def sendall(self, b): pass
        def recv(self, n): raise ConnectionResetError(10054, "reset")
        def close(self): pass
    viejo_s = W.r.s; viejo_s.close(); W.r.s = _Roto()
    try: r, mal = s_.llama("answer", {"text": "ok"})
    finally:
        J.obra, J.avisado = ob_, av_
        if isinstance(W.r.s, _Roto): W.r = type(W.r)(getattr(W.r, "puerto", J.C.puerto))
    mira("rcon: reconecta tras un corte de socket sin perder la sesión", not mal and r.startswith("Report accepted.") and s_.J is J and W.L("rcon.print(1)") == "1", (mal, r))
    class _Tarde:      # la orden llega y se ejecuta, pero la respuesta se pierde
        def __init__(self, s): self.s = s
        def sendall(self, b): self.s.sendall(b)
        def recv(self, n): self.s.recv(n); raise ConnectionResetError(10054, "reset")
        def close(self): self.s.close()
    W.L("_ia_veces=0 rcon.print(1)"); W.r.s = _Tarde(W.r.s)
    try: W.L("_ia_veces=_ia_veces+1 rcon.print(1)"); aviso = ""
    except ConnectionError as e: aviso = str(e)
    veces = W.L("rcon.print(_ia_veces)")
    mira("rcon: una orden que ya se ejecutó no se repite aunque se pierda su respuesta", veces == "1" and "no se repite" in aviso, (veces, aviso))
    s2 = mcp.Servidor(); s2.J = type("J", (), {"ejecuta": lambda *a: (_ for _ in ()).throw(ConnectionResetError(10054, "reset"))})()
    with contextlib.redirect_stderr(io.StringIO()): r2, mal2 = s2.llama("answer", {"text": "ok"})
    mira("mcp: si Factorio no vuelve, devuelve error reintentable y limpia la sesión", mal2 and "lost connection to Factorio" in r2 and "Try again" in r2 and s2.J is None, (mal2, r2))
    # estado con muchas construcciones averiadas o atacadas: se pliega bajo el tope sin ocultar problemas ni perder inspect
    ks = [f"F{700 + i}" for i in range(30)]; ca_, de_, ro_ = W.caidos, J.dentro, J._rotas
    try:
        for k in ks: W.F[k] = {**base, "clase": "factory", "item": "iron-plate", "por_min": 60, "conectado": ["power", "iron-ore", "coal"], "destino": "F1", "sale": {"c": [lx, ly], "tipo": "transport-belt"}, "caja": caj(-20, -4, 0, 4)}
        W.caidos = lambda: {"": [{"name": "splitter", "enemigo": True}], **{k: [{"name": p, "enemigo": True} for p in ("transport-belt", "underground-belt", "small-electric-pole", "steel-furnace", "inserter", "fast-inserter") * 3] for k in ks[:25]}}
        J.dentro = lambda: {**de_(), **{k: {"iron-plate": {"n": 4, "w": 0, "llena": 0, "hecho": 10, "otros": {"no_power": 4}, "falta": {}}} for k in ks}}
        r = J.estado(); det = J.ejecuta({"action": "inspect", "item": ks[0]})
    finally:
        W.caidos, J.dentro, J._rotas = ca_, de_, ro_
        for k in ks: W.F.pop(k, None)
    mira("estado: muchas averías y bajas caben bajo TOPE_ESTADO sin perder problemas ni detalle", len(r) <= jugador.TOPE_ESTADO and all(k in r for k in ks) and r.count("PROBLEM:") >= len(ks) and "total missing:" in r and "rest of the base" in r and "transport-belt" in det and det.startswith(f"- {ks[0]}: "), (len(r), r.count("PROBLEM:"), det[:200]))
    # un divisor caído sobre una cinta ajena no la duplica al reparar, se repone aunque haya cinta debajo y un rechazo no dice nil
    W.L(S + 'local c=s.find_entities_filtered{name="steel-chest"}[1] for k,v in pairs{splitter=4,["transport-belt"]=10,["iron-chest"]=2} do c.insert{name=k,count=v} end s.create_entity{name="transport-belt",position={%s,%s},direction=8,force=f} s.create_entity{name="transport-belt",position={%s,%s},direction=8,force=f} s.create_entity{name="splitter",position={%s,%s},direction=8,force=f}.die("enemy") rcon.print(1)' % (lx + .5, ly - .5, lx + .5, ly + 1.5, lx + 1, ly + .5)); J.corre(.01)
    W.F["F964"] = {**base, "clase": "factory", "item": "coal", "conectado": ["power", "coal"], "caja": caj(-2, -2, 3, 3), "piezas": [["transport-belt", lx + .5, ly + i + .5] for i in (-1, 0, 1)], "lineas": {"coal": [[lx, ly + i, 8] for i in (-1, 0, 1)]}}
    sc_ = W.sin_cinta(); r1 = J.ejecuta({"action": "repair"}); d1 = W.L(S + 'local e=s.find_entity("splitter",{%s,%s}) rcon.print(e and e.direction or "no")' % (lx + 1, ly + .5))
    W.L(S + 'local e=s.find_entity("splitter",{%s,%s}) if e then e.die("enemy") end rcon.print(1)' % (lx + 1, ly + .5)); J.corre(.01)
    W.L(S + 's.create_entity{name="transport-belt",position={%s,%s},direction=8,force=f} rcon.print(1)' % (lx + .5, ly + .5))
    r2 = J.ejecuta({"action": "repair"}); d2 = W.L(S + 'local e=s.find_entity("splitter",{%s,%s}) rcon.print(e and e.direction or "no")' % (lx + 1, ly + .5))
    W.L(S + 's.create_entity{name="stone-wall",position={%s,%s},force=f} s.create_entity{name="transport-belt",position={%s,%s},direction=8,force=f} rcon.print(1)' % (lx + 4.5, ly + .5, lx + 4.5, ly + 2.5))
    r3 = W.mod("piezas", ents=[{"name": "splitter", "x": lx + 4, "y": ly + .5, "dir": 8, "cambia": True}]); r4 = W.mod("piezas", ents=[{"name": "splitter", "x": lx + 5, "y": ly + 2.5, "dir": 8}])
    W.F.pop("F964", None); W.L(S + 'for _,e in pairs(s.find_entities_filtered{area={{%d,%d},{%d,%d}}}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % (lx - 2, ly - 3, lx + 7, ly + 4)); W.caidos()
    mira("reparar: un divisor caído no choca con su cinta ni devuelve nil", "F964" not in sc_ and r1.startswith("REPAIRED") and "Still missing" not in r1 and d1 == "8" and r2.startswith("REPAIRED") and "Still missing" not in r2 and d2 == "8" and not r3["ok"] and "stone-wall" in " ".join(r3["mal"]) and not r4["ok"] and "nil" not in " ".join(r4["mal"]) and "transport-belt" in " ".join(r4["mal"]), (sc_.get("F964"), r1, d1, r2, d2, r3, r4))
    # reparar no gasta el último horno antes de fundir, pide uno si no queda y dice qué funde y el total a recoger
    for i in ("stone-furnace", "steel-furnace", "stone-brick", "stone"):
        if (k := hay().get(i, 0)): W.mod("cobra", q={i: k})
    W.L(S + 'local c=s.find_entities_filtered{name="steel-chest"}[1] for k,v in pairs{["stone-furnace"]=1,stone=20,["steel-plate"]=30,coal=20,["transport-belt"]=10} do c.insert{name=k,count=v} end s.create_entity{name="stone-furnace",position={%d,%d},force=f}.die("enemy") s.create_entity{name="steel-furnace",position={%d,%d},force=f}.die("enemy") for i=0,2 do s.create_entity{name="transport-belt",position={%s+i,%s},direction=4,force=f}.die("enemy") end rcon.print(1)' % (lx, ly, lx + 4, ly, lx + 3.5, ly + 2.5)); J.corre(.01)
    W.F["F965"] = {**base, "clase": "factory", "item": "stone-brick", "conectado": ["power"], "caja": caj(-2, -2, 2, 2), "piezas": [["stone-furnace", lx, ly]]}
    W.F["F966"] = {**base, "clase": "factory", "item": "iron-plate", "conectado": ["power"], "caja": caj(2, -2, 7, 4), "piezas": [["steel-furnace", lx + 4, ly]] + [["transport-belt", lx + 3.5 + i, ly + 2.5] for i in range(3)]}
    r1 = J.ejecuta({"action": "repair"})
    for i in ("stone-furnace", "steel-furnace", "stone-brick", "stone"):
        if (k := hay().get(i, 0)): W.mod("cobra", q={i: k})
    W.L(S + 's.find_entities_filtered{name="steel-chest"}[1].insert{name="stone",count=25} s.find_entity("steel-furnace",{%d,%d}).die("enemy") rcon.print(1)' % (lx + 4, ly)); J.corre(.01)
    r0 = J.ejecuta({"action": "repair"}); W.mod("cobra", q={"stone": 5}); W.L(S + 's.find_entities_filtered{name="steel-chest"}[1].insert{name="stone-furnace",count=1} rcon.print(1)')      # pide un horno, y con uno basta
    r2 = J.ejecuta({"action": "repair"}); h2 = hay().get("stone-furnace", 0)
    for i in ("stone-furnace", "steel-furnace", "stone-brick", "stone"):
        if (k := hay().get(i, 0)): W.mod("cobra", q={i: k})
    W.L(S + 's.find_entities_filtered{name="steel-chest"}[1].insert{name="stone",count=10} s.find_entity("steel-furnace",{%d,%d}).die("enemy") s.create_entity{name="steel-furnace",position={%d,%d},force=f}.die("enemy") rcon.print(1)' % (lx + 4, ly, lx + 7, ly)); J.corre(.01)
    W.F["F965"]["piezas"].append(["steel-furnace", lx + 7, ly]); r3 = J.ejecuta({"action": "repair"})
    W.desmonta("F965"); W.desmonta("F966"); W.L(S + 's.find_entities_filtered{name="steel-chest"}[1].insert{name="stone-furnace",count=2} rcon.print(1)')
    mira("reparar: funde antes de gastar el último horno, pide uno si no hay, le basta con ese, y suma lo que falta", r0.startswith("NOT DONE") and "craft 1 stone-furnace" in r0 and r1.startswith("REPAIRED") and "Still missing" not in r1 and "F965" in r1 and "F966" in r1 and r2.startswith("REPAIRED") and "Still missing" not in r2 and h2 == 1 and r3.startswith("NOT DONE") and "stone-brick" in r3 and "plates" not in r3 and "for all of them together: 35 stone" in r3, (r1, r0, r2, h2, r3))
    # una salida sin conectar no se tapa su propia segunda casilla; y una salida encerrada no cuenta como libre
    W.L(S + 'local X,Y=%d,%d for _,e in pairs(s.find_entities_filtered{area={{X-22,Y-9},{X+14,Y+9}}}) do if e.type~="character" then e.destroy() end end for _,p in pairs{{1,-1},{1,1},{2,-1}} do s.create_entity{name="stone-wall",position={X+p[1]+.5,Y+p[2]+.5},force=f} end for i=3,12 do s.create_entity{name="stone-wall",position={X+i+.5,Y+.5},force=f} end s.find_entities_filtered{name="steel-chest"}[1].insert{name="transport-belt",count=20} rcon.print(1)' % (lx, ly))
    s1 = W.mapa((lx - 22, ly - 9, lx + 14, ly + 9)).sale((lx, ly), 4, "transport-belt")
    W.L(S + 's.create_entity{name="stone-wall",position={%s,%s},force=f} rcon.print(1)' % (lx + 2.5, ly + 1.5))
    s2 = W.mapa((lx - 22, ly - 9, lx + 14, ly + 9)).sale((lx, ly), 4, "transport-belt")
    W.L(S + 'local X,Y=%d,%d s.find_entity("stone-wall",{X+2.5,Y+1.5}).destroy() s.create_entity{name="transport-belt",position={X+.5,Y+.5},direction=4,force=f} for i=-6,6 do s.create_entity{name="transport-belt",position={X+i+.5,Y+5.5},direction=4,force=f} end rcon.print(1)' % (lx, ly))
    W.F["F967"] = {**base, "clase": "mine", "item": "coal", "conectado": ["power"], "sale": {"c": [lx, ly], "tipo": "transport-belt"}, "caja": caj(-2, -1, 1, 1), "piezas": [["transport-belt", lx + .5, ly + .5]]}
    W.F["F968"] = {**base, "clase": "factory", "item": "iron-plate", "conectado": ["power", "coal"], "caja": caj(8, 3, 12, 7), "lineas": {"coal": [[lx + i, ly + 5, 4] for i in range(-6, 7)]}}
    r = J.ejecuta({"action": "connect", "item": "coal", "to": "F968"})
    W.desmonta("F967"); W.F.pop("F968", None); W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities_filtered{area={{%d-22,%d-9},{%d+14,%d+9}}}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % (lx, ly, lx, ly))
    mira("salida: una mina no se tapa su segunda casilla ni se coloca encerrada", s1 and not s2 and r.startswith("CONNECTED"), (s1, s2, r))
    # el estado separa petróleo y minerales con fluido de las vetas que mina mine, y mine e inspect explican que no hay herramienta para poner bombas extractoras
    cx_, cy_ = W.centro(); px_, py_ = map(int, W.L(S + 'local cx,cy=%d,%d local px,py for i=-8,8 do for j=-8,8 do local cx0,cy0=math.floor(cx/32)+i,math.floor(cy/32)+j local tx,ty=cx0*32+16,cy0*32+16 if s.is_chunk_generated({cx0,cy0}) and (tx-cx)^2+(ty-cy)^2<140000 and s.count_entities_filtered{type="mining-drill",area={{tx-16,ty-16},{tx+16,ty+16}},limit=1}==0 and s.count_entities_filtered{type="resource",name={"crude-oil","uranium-ore"},area={{tx-16,ty-16},{tx+16,ty+16}},limit=1}==0 then px,py=tx,ty break end end if px then break end end s.create_entity{name="crude-oil",position={px+.5,py+.5},amount=300000} s.create_entity{name="uranium-ore",position={px+4.5,py+.5},amount=5000} rcon.print(px.." "..py)' % (cx_, cy_)).split())
    W.F["F969"] = {**base, "clase": "radar", "item": "radar", "conectado": ["power"], "caja": caj(-1, -1, 1, 1), "piezas": [["radar", lx, ly]]}
    st_ = J.estado(); lo_ = next((q for q in st_.splitlines() if q.startswith("Free ore patches known")), ""); lt_ = next((q for q in st_.splitlines() if q.startswith("Other free resources known")), "")
    ro_ = J.ejecuta({"action": "mine", "item": "crude-oil", "per_min": 60}); ru_ = J.ejecuta({"action": "mine", "item": "uranium-ore", "per_min": 60}); ri_ = J.ejecuta({"action": "inspect", "item": "crude-oil"}); rp_ = J.ejecuta({"action": "inspect", "item": "pumpjack"})
    for k in [k for k, f in W.F.items() if any(p[0] == "pumpjack" for p in f["piezas"])]: W.desmonta(k)
    W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k in ("pumpjack", "pipe", "pipe-to-ground")})
    W.F.pop("F969", None); W.L(S + 'for _,e in pairs(s.find_entities_filtered{type="resource",name={"crude-oil","uranium-ore"},area={{%d-2,%d-2},{%d+8,%d+2}}}) do e.destroy() end rcon.print(1)' % (px_, py_, px_, py_))
    mira("petróleo: status lo separa de mine, y mine e inspect explican cómo se extrae", "crude-oil" not in lo_ and "uranium-ore" not in lo_ and "crude-oil" in lt_ and "uranium-ore" in lt_ and "pumpjack" in lt_ and "pumpjack" in ro_ and "o tool" not in ro_ and ru_.startswith("NOT DONE") and "sulfuric-acid" in ru_ and "pumpjack" in ri_ and "connect" in ri_ and "mine" in rp_ and "o tool places" not in rp_, (lo_, lt_, ro_, ru_, ri_, rp_))
    # tren: si un lado de la mina está tapado busca estación hacia el otro (y si todo cierra, dice qué y dónde); y status distingue carriles de laboratorio llenos de poca producción
    tx_, ty_ = cx_ - 200, cy_ + 200
    W.L(S + 'local ox,oy,cx,cy=%d,%d,%d,%d s.request_to_generate_chunks({(ox+cx)/2,(oy+cy)/2},10) s.force_generate_chunk_requests() f.chart(s,{{ox-160,cy-140},{cx+140,oy+140}}) for _,e in pairs(s.find_entities_filtered{area={{ox-120,cy-100},{cx+100,oy+100}}}) do if e.force.name~="player" and e.type~="resource" then e.destroy() end end local t={} for _,q in pairs(s.find_tiles_filtered{area={{ox-120,cy-100},{cx+100,oy+100}},collision_mask="water_tile"}) do t[#t+1]={name="grass-1",position=q.position} end for x=ox-40,ox+68 do for _,y in pairs{oy-58,oy-57,oy-56,oy-55,oy+55,oy+56,oy+57,oy+58} do t[#t+1]={name="water",position={x,y}} end end for y=oy-58,oy+58 do for x=ox+65,ox+68 do t[#t+1]={name="water",position={x,y}} end end s.set_tiles(t) for x=ox-20,ox-4 do for y=oy-3,oy+7 do s.create_entity{name="stone-wall",position={x+.5,y+.5},force=f} end end s.find_entities_filtered{name="steel-chest"}[1].insert{name="coal",count=50} rcon.print(1)' % (tx_, ty_, cx_, cy_))
    W.F["F974"] = {**base, "clase": "mine", "item": "iron-ore", "por_min": 180, "conectado": ["power"], "sale": {"c": [tx_, ty_], "tipo": "transport-belt"}, "caja": [tx_ - 20, ty_ - 3, tx_, ty_ + 7]}
    rt1 = J.ejecuta({"action": "train", "from": "F974", "near": "base"})
    W.L(S + 'local ox,oy=%d,%d local t={} for x=ox-72,ox-40 do for _,y in pairs{oy-58,oy-57,oy-56,oy-55,oy+55,oy+56,oy+57,oy+58} do t[#t+1]={name="water",position={x,y}} end end for y=oy-58,oy+58 do for x=ox-72,ox-69 do t[#t+1]={name="water",position={x,y}} end end s.set_tiles(t) rcon.print(1)' % (tx_, ty_))
    rt2 = J.ejecuta({"action": "train", "from": "F974", "near": "base"})
    W.F.pop("F974", None); W.L(S + 'local ox,oy=%d,%d local t={} for x=ox-74,ox+70 do for y=oy-60,oy+60 do if s.get_tile(x,y).collides_with("water_tile") then t[#t+1]={name="grass-1",position={x,y}} end end end s.set_tiles(t) for _,e in pairs(s.find_entities_filtered{name="stone-wall",area={{ox-22,oy-5},{ox+2,oy+9}},force=f}) do e.destroy() end rcon.print(1)' % (tx_, ty_))
    W.L(S + 'local X,Y=%d,%d for _,e in pairs(s.find_entities_filtered{area={{X-22,Y-8},{X+8,Y+4}}}) do if e.type~="character" then e.destroy() end end for i=-18,0 do local b=s.create_entity{name="transport-belt",position={X+i+.5,Y+.5},direction=4,force=f} b.get_transport_line(1).insert_at_back{name="automation-science-pack",count=1} b.get_transport_line(2).insert_at_back{name="logistic-science-pack",count=1} end s.create_entity{name="inserter",position={X+.5,Y-.5},direction=8,force=f} local l=s.create_entity{name="lab",position={X+.5,Y-2.5},force=f} l.insert{name="automation-science-pack",count=2} l.insert{name="logistic-science-pack",count=2} rcon.print(1)' % (lx, ly)); J.corre(.02)
    ss_ = J._sin_sitio({"labs": {"missing_science_packs": 1}, "packs": {"automation": 1, "logistic": 1}, "gasta": {"automation": 1, "logistic": 1, "military": 1}})
    lm_ = jugador.Partida.limite({"vel": 2, "labs": {"working": 1, "missing_science_packs": 1}, "flujo": [["automation-science-pack", 200, 0], ["logistic-science-pack", 200, 0], ["military-science-pack", 1, 0]], "packs": {"automation": 2, "logistic": 2, "military": 1}, "plan": [["x", 10, 1, {"automation": 1, "logistic": 1, "military": 1}]], "sin_sitio": ss_})
    pr_ = jugador.Partida.prevision({"vel": 2, "labs": {"working": 1, "missing_science_packs": 1}, "flujo": [["military-science-pack", 10, 0]], "hay": {"military": 100}, "packs": {"military": 1}, "grupos": [[1, ["military"], "working"], [1, [], "missing_science_packs"]], "plan": [["x", 10, 1, {"military": 1}]], "sin_sitio": ss_})
    W.L(S + 'for _,e in pairs(s.find_entities_filtered{force=f,area={{%d-22,%d-8},{%d+8,%d+4}}}) do e.destroy() end rcon.print(1)' % (lx, ly, lx, ly))
    mira("tren y labs: el tren sale por el lado libre o dice qué lo tapa, y status avisa si las cintas de los labs están llenas", "not enough materials" in rt1 and "blocked around (" in rt2 and "water" in rt2 and ss_ == ["military"] and "both lanes busy" in lm_[0] and "connect it to labs" not in lm_[0] and "too little military" in lm_[0] and any("both lanes busy" in q and "connect a factory" not in q for q in pr_[1]), (rt1, rt2, ss_, lm_, pr_))
    # salidas sin conectar: lo de su cinta cuenta y se cobra como almacén, _esperar avisa por cada material y si está llena, y connect a stock pone cofre (y luego se puede conectar a otra fábrica)
    if (k := hay().get("engine-unit", 0)): W.mod("cobra", q={"engine-unit": k})
    W.L(S + 'local X,Y=%d,%d for _,e in pairs(s.find_entities_filtered{area={{X-18,Y-8},{X+16,Y+8}}}) do if e.type~="character" then e.destroy() end end local c=s.find_entities_filtered{name="steel-chest"}[1] for k,v in pairs{["iron-chest"]=4,inserter=6,["small-electric-pole"]=10,["transport-belt"]=60} do c.insert{name=k,count=v} end s.create_entity{name="electric-energy-interface",position={X-11,Y+1},force=f} s.create_entity{name="solar-panel",position={X-10.5,Y-2.5},force=f} s.create_entity{name="medium-electric-pole",position={X-8.5,Y-.5},force=f} s.create_entity{name="small-electric-pole",position={X-3.5,Y-.5},force=f} for i=-4,0 do local b=s.create_entity{name="transport-belt",position={X+i+.5,Y+.5},direction=4,force=f} for k=0,3 do b.get_transport_line(2).insert_at(k/4,{name="engine-unit",count=1}) end end local m=s.create_entity{name="assembling-machine-2",position={X-2.5,Y-2.5},force=f,recipe="engine-unit"} m.insert{name="steel-plate",count=5} m.insert{name="iron-gear-wheel",count=5} m.insert{name="pipe",count=10} m.get_output_inventory().insert{name="engine-unit",count=50} m.crafting_progress=0.99 local ins=s.create_entity{name="inserter",position={X-1.5,Y-.5},direction=0,force=f} ins.held_stack.set_stack{name="engine-unit",count=3} s.create_entity{name="transport-belt",position={X+8.5,Y+.5},direction=4,force=f} s.create_entity{name="transport-belt",position={X+10.5,Y+.5},direction=4,force=f} rcon.print(1)' % (lx, ly))
    W.F["F975"] = {**base, "clase": "factory", "item": "engine-unit", "por_min": 4.5, "conectado": ["power"], "sale": {"c": [lx, ly], "tipo": "transport-belt"}, "caja": caj(-6, -5, 2, 2), "piezas": [["assembling-machine-2", lx - 2.5, ly - 2.5], ["inserter", lx - 1.5, ly - .5], ["small-electric-pole", lx - 3.5, ly - .5]] + [["transport-belt", lx + i + .5, ly + .5] for i in range(-4, 1)]}
    W.F["F976"] = {**base, "clase": "factory", "item": "iron-plate", "conectado": ["power"], "destino": "F1", "caja": caj(-2, -2, 0, 0)}
    W.F["F977"] = {**base, "clase": "factory", "item": "iron-plate", "conectado": ["power"], "destino": "F1", "caja": caj(-2, -2, 0, 0)}
    W.F["F978"] = {**base, "clase": "factory", "item": "locomotive", "conectado": ["power"], "caja": caj(10, -2, 14, 2), "entra": [{"c": [lx + 10, ly], "tipo": "transport-belt", "lados": {"1": "engine-unit"}, "mezcla": [lx + 8, ly]}]}
    W.guarda(); J.corre(.05)
    h1_ = hay().get("engine-unit", 0); esp_ = W._esperar({"iron-plate": 100, "engine-unit": 100})
    rc_ = W.mod("cobra", q={"engine-unit": 58}); h2_ = hay().get("engine-unit", 0)
    rs1_ = J.ejecuta({"action": "connect", "item": "engine-unit", "to": "stock"}); J.corre(.12)
    en_c_ = int(W.L(S + 'local n=0 for _,e in pairs(s.find_entities_filtered{force=f,type="container",area={{%d,%d},{%d,%d}}}) do n=n+e.get_item_count("engine-unit") end rcon.print(n)' % (lx - 1, ly - 3, lx + 4, ly + 4)))
    sp_ = W.sin_poste("F975"); h3_ = hay().get("engine-unit", 0)
    rs2_ = J.ejecuta({"action": "connect", "item": "engine-unit", "to": "F978"}); h4_ = hay().get("engine-unit", 0)
    for k in ("F975", "F976", "F977", "F978"): W.F.pop(k, None)
    W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities_filtered{area={{%d-18,%d-8},{%d+16,%d+8}}}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % (lx, ly, lx, ly))
    if (k := hay().get("engine-unit", 0)): W.mod("cobra", q={"engine-unit": k})
    mira("stock: cinta suelta cuenta y se cobra, _esperar avisa y connect a stock pone cofre reutilizable", h1_ == 70 and not rc_.get("falta") and h1_ - h2_ == 58 and "F976" in esp_ and "F975" in esp_ and "connect engine-unit to stock" in esp_ and rs1_.startswith("CONNECTED:") and en_c_ > 0 and not sp_ and h3_ >= h2_ and rs2_.startswith("CONNECTED:") and h4_ >= en_c_, (h1_, rc_, h2_, esp_, rs1_, en_c_, sp_, h3_, rs2_, h4_))
    # feed en torretas destruidas o llenas: rechaza antes de fabricar o gastar tiempo, manda a repair y tras reparar avisa si caen de nuevo
    if (k := hay().get("firearm-magazine", 0)): W.mod("cobra", q={"firearm-magazine": k})
    W.L(S + 'local c=s.find_entities_filtered{name="steel-chest"}[1] c.insert{name="iron-plate",count=100} c.insert{name="gun-turret",count=4} for _,x in pairs{%d,%d} do s.create_entity{name="gun-turret",position={x,%d},force=f}.die("enemy") end rcon.print(1)' % (lx, lx + 3, ly)); J.corre(.01)
    W.F["F979"] = {**base, "clase": "defence", "item": "firearm-magazine", "por_min": 2, "conectado": ["power"], "caja": [lx - 2, ly - 2, lx + 5, ly + 2], "piezas": [["gun-turret", lx, ly], ["gun-turret", lx + 3, ly]]}; W.guarda(); J._rotas = set(W.caidos())
    p0_, m0_, t0_ = hay().get("iron-plate", 0), hay().get("firearm-magazine", 0), int(W.L("rcon.print(game.tick)"))
    rf1_ = J.ejecuta({"action": "feed", "item": "firearm-magazine", "count": 10, "to": "F979"})
    p1_, m1_, t1_ = hay().get("iron-plate", 0), hay().get("firearm-magazine", 0), int(W.L("rcon.print(game.tick)"))
    rr1_ = J.ejecuta({"action": "repair"})
    W.L(S + 's.find_entity("gun-turret",{%d,%d}).die("enemy") rcon.print(1)' % (lx, ly)); J.corre(.01)
    rn1_ = J.ejecuta({"action": "note", "text": "x"}); J.ejecuta({"action": "repair"})
    W.L(S + 'for _,x in pairs{%d,%d} do s.find_entity("gun-turret",{x,%d}).insert{name="firearm-magazine",count=prototypes.item["firearm-magazine"].stack_size} end rcon.print(1)' % (lx, lx + 3, ly))
    p2_, t2_ = hay().get("iron-plate", 0), int(W.L("rcon.print(game.tick)"))
    rf2_ = J.ejecuta({"action": "feed", "item": "firearm-magazine", "count": 10, "to": "F979"})
    p3_, t3_ = hay().get("iron-plate", 0), int(W.L("rcon.print(game.tick)"))
    W.F.pop("F979", None); W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities_filtered{area={{%d,%d},{%d,%d}}}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % (lx - 3, ly - 3, lx + 6, ly + 3)); W.caidos(); J._rotas = set(W.caidos())
    mira("feed: en defensa destruida o llena no fabrica ni gasta tiempo y pide repair", rf1_.startswith("NOT DONE") and "no standing turrets" in rf1_ and "2 gun-turret" in rf1_ and "repair" in rf1_ and "hand work" not in rf1_ and p1_ == p0_ and m1_ == m0_ and t1_ == t0_ and rr1_.startswith("REPAIRED") and "WARNING:" in rn1_ and "F979" in rn1_ and rf2_.startswith("NOT DONE") and "already full" in rf2_ and "hand work" not in rf2_ and p3_ == p2_ and t3_ == t2_, (rf1_, p0_, p1_, m0_, m1_, t0_, t1_, rr1_, rn1_, rf2_, p2_, p3_, t2_, t3_))
    # reparar torretas las carga con 10 cargadores cada una (y avisa si falta material para cargarlas)
    ip0_, io0_ = hay().get("iron-plate", 0), hay().get("iron-ore", 0)
    for i in ("firearm-magazine", "iron-plate", "iron-ore"):
        if (k := hay().get(i, 0)): W.mod("cobra", q={i: k})
    W.L(S + 'local c=s.find_entities_filtered{name="steel-chest"}[1] c.insert{name="iron-plate",count=100} c.insert{name="gun-turret",count=2} for _,x in pairs{%d,%d} do s.create_entity{name="gun-turret",position={x,%d},force=f}.die("enemy") end rcon.print(1)' % (lx, lx + 3, ly)); J.corre(.01)
    W.F["F982"] = {**base, "clase": "defence", "item": "firearm-magazine", "por_min": 2, "conectado": ["power"], "caja": [lx - 2, ly - 2, lx + 5, ly + 2], "piezas": [["gun-turret", lx, ly], ["gun-turret", lx + 3, ly]]}; W.guarda()
    rt1_ = J.ejecuta({"action": "repair"}); qt1_ = W.torretas("F982"); ft1_ = J.fallos()
    for i in ("firearm-magazine", "iron-plate", "iron-ore"):
        if (k := hay().get(i, 0)): W.mod("cobra", q={i: k})
    W.L(S + 'local c=s.find_entities_filtered{name="steel-chest"}[1] c.insert{name="iron-plate",count=20} c.insert{name="gun-turret",count=2} for _,x in pairs{%d,%d} do s.find_entity("gun-turret",{x,%d}).die("enemy") end rcon.print(1)' % (lx, lx + 3, ly)); J.corre(.01)
    rt2_ = J.ejecuta({"action": "repair"}); qt2_ = W.torretas("F982")
    for i in ("firearm-magazine", "iron-plate", "iron-ore"):
        if (k := hay().get(i, 0)): W.mod("cobra", q={i: k})
    W.L(S + 'local c=s.find_entities_filtered{name="steel-chest"}[1] c.insert{name="gun-turret",count=2} for _,x in pairs{%d,%d} do s.find_entity("gun-turret",{x,%d}).die("enemy") end rcon.print(1)' % (lx, lx + 3, ly)); J.corre(.01)
    rt3_ = J.ejecuta({"action": "repair"}); qt3_ = W.torretas("F982")
    W.F.pop("F982", None); W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities_filtered{area={{%d,%d},{%d,%d}}}) do if e.type~="character" then e.destroy() end end local c=s.find_entities_filtered{name="steel-chest"}[1] if %d>0 then c.insert{name="iron-plate",count=%d} end if %d>0 then c.insert{name="iron-ore",count=%d} end rcon.print(1)' % (lx - 3, ly - 3, lx + 6, ly + 3, max(ip0_, 100), max(ip0_, 100), io0_, io0_)); W.caidos(); J._rotas = set(W.caidos())
    mira("reparar: carga 10 cargadores por torreta repuesta y avisa si no alcanza", rt1_.startswith("REPAIRED") and "loaded 10 firearm-magazine each" in rt1_ and "80 iron-plate" in rt1_ and qt1_["n"] == 2 and qt1_["balas"] == 20 and not qt1_["vacias"] and "F982" not in ft1_ and rt2_.startswith("REPAIRED") and "loaded only 5 firearm-magazine" in rt2_ and "WARNING:" in rt2_ and "feed firearm-magazine to F982" in rt2_ and qt2_["balas"] == 5 and rt3_.startswith("REPAIRED") and "0 magazines" in rt3_ and "WARNING:" in rt3_ and "feed firearm-magazine to F982" in rt3_ and qt3_["n"] == 2 and qt3_["balas"] == 0, (rt1_, qt1_, ft1_.get("F982"), rt2_, qt2_, rt3_, qt3_))
    # reforzar elige el tramo más cercano (también el de un afluente aunque la línea propia esté abierta), ignora cintas de entrada de fábricas y _esperar lista todas las fábricas
    W.L(S + 'local X,Y=%d,%d for _,e in pairs(s.find_entities_filtered{area={{X-22,Y-9},{X+15,Y+9}}}) do if e.type~="character" then e.destroy() end end local c=s.find_entities_filtered{name="steel-chest"}[1] c.insert{name="transport-belt",count=40} local function b(x,y,d) s.create_entity{name="transport-belt",position={X+x+.5,Y+y+.5},direction=d,force=f} end for i=6,12 do b(i,-6,4) end for i=-18,5 do b(i,0,4) end b(6,0,0) for j=-5,-1 do b(6,j,0) end b(10,-8,4) for i=-19,-13 do b(i,6,4) end b(-16,4,4) rcon.print(1)' % (lx, ly))
    W.F["F983"] = {**base, "clase": "factory", "item": "iron-plate", "conectado": ["power", "iron-ore"], "caja": caj(12, -8, 14, -4), "lineas": {"iron-ore": [[lx + i, ly - 6, 4] for i in range(6, 13)]}}
    W.F["F984"] = {**base, "clase": "mine", "item": "iron-ore", "conectado": ["power"], "destino": "F983", "sale": {"c": [lx - 18, ly], "tipo": "transport-belt"}, "caja": caj(-20, -1, -17, 1), "piezas": [["transport-belt", lx + i + .5, ly + .5] for i in range(-18, 7)] + [["transport-belt", lx + 6.5, ly + j + .5] for j in range(-5, 0)]}
    W.F["F986"] = {**base, "clase": "factory", "item": "iron-ore", "conectado": ["power"], "destino": "F983", "sale": {"c": [lx + 10, ly - 8], "tipo": "transport-belt"}, "caja": caj(8, -9, 11, -7), "piezas": [["transport-belt", lx + 10.5, ly - 8.5]] + [["transport-belt", lx + i + .5, ly + 6.5] for i in range(-19, -12)]}
    W.F["F985"] = {**base, "clase": "mine", "item": "iron-ore", "conectado": ["power"], "sale": {"c": [lx - 16, ly + 4], "tipo": "transport-belt"}, "caja": caj(-18, 3, -15, 5), "piezas": [["transport-belt", lx - 16.5, ly + 4.5]]}
    rc1_ = J.ejecuta({"action": "connect", "item": "iron-ore", "to": "F983"}); np_ = len(W.F["F985"]["piezas"]); via_ = W.F["F985"].get("via"); dst_ = W.F["F985"].get("destino")
    for k in ("F987", "F988", "F989", "F992"): W.F[k] = {**base, "clase": "factory", "item": "iron-gear-wheel", "conectado": ["power"], "destino": "F983", "caja": caj(0, 0, 1, 1)}
    es_ = W._esperar({"iron-gear-wheel": 50})
    for k in ("F983", "F984", "F985", "F986", "F987", "F988", "F989", "F992"): W.F.pop(k, None)
    W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities_filtered{area={{%d-22,%d-9},{%d+15,%d+9}}}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % (lx, ly, lx, ly))
    mira("refuerza: se une al afluente más cercano sin tocar entradas ajenas y _esperar no recorta fábricas", rc1_.startswith("CONNECTED") and "belt of F984" in rc1_ and via_ == "F984" and dst_ == "F983" and np_ <= 12 and all(k in es_ for k in ("F987", "F988", "F989", "F992")), (rc1_, via_, dst_, np_, es_))
    # una cinta compartida por via se muestra en status e inspect, y al desmontar quien la presta se puede reconectar desde el cabo que quedó abierto
    W.L(S + 'local X,Y=%d,%d for _,e in pairs(s.find_entities_filtered{area={{X-22,Y-9},{X+15,Y+9}}}) do if e.type~="character" then e.destroy() end end local c=s.find_entities_filtered{name="steel-chest"}[1] c.insert{name="transport-belt",count=40} local function b(x,y,d) s.create_entity{name="transport-belt",position={X+x+.5,Y+y+.5},direction=d,force=f} end for i=-18,-7 do b(i,0,4) end for i=-6,6 do b(i,0,4) for _,j in pairs{-2,-1,1,2} do s.create_entity{name="stone-wall",position={X+i+.5,Y+j+.5},force=f} end end s.create_entity{name="stone-wall",position={X+7.5,Y+.5},force=f} b(-16,6,4) rcon.print(1)' % (lx, ly))
    W.F["F993"] = {**base, "clase": "factory", "item": "iron-plate", "conectado": ["power", "iron-ore"], "caja": caj(8, -2, 12, 2), "entra": [{"c": [lx + 10, ly], "tipo": "transport-belt", "lados": {"1": "iron-ore"}, "mezcla": [lx + 8, ly]}], "lineas": {"iron-ore": [[lx + i, ly, 4] for i in range(6, -7, -1)]}}
    W.F["F994"] = {**base, "clase": "mine", "item": "iron-ore", "por_min": 30, "conectado": ["power"], "destino": "F993", "sale": {"c": [lx - 18, ly], "tipo": "transport-belt"}, "caja": caj(-19, -1, -7, 1), "piezas": [["transport-belt", lx + i + .5, ly + .5] for i in range(-18, -6)]}
    W.F["F997"] = {**base, "clase": "mine", "item": "iron-ore", "por_min": 120, "conectado": ["power"], "sale": {"c": [lx - 16, ly + 6], "tipo": "transport-belt"}, "caja": caj(-18, 5, -15, 7), "piezas": [["transport-belt", lx - 15.5, ly + 6.5]]}
    rc2_ = J.ejecuta({"action": "connect", "item": "iron-ore", "to": "F993"})
    v_ = jugador.TOPE_ESTADO; jugador.TOPE_ESTADO = 10**6; st2_ = J.estado(); jugador.TOPE_ESTADO = v_
    in1_ = J.ejecuta({"action": "inspect", "item": "F994"}); in2_ = J.ejecuta({"action": "inspect", "item": "F997"})
    rd2_ = J.ejecuta({"action": "dismantle", "factory": "F994"}); sal2_ = dict(W.F["F997"]["sale"])
    rc3_ = J.ejecuta({"action": "connect", "item": "iron-ore", "to": "F993"}); dst3_ = W.F["F997"].get("destino"); con3_ = list(W.F["F993"]["conectado"])
    for k in ("F993", "F994", "F997"): W.F.pop(k, None)
    W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities_filtered{area={{%d-22,%d-9},{%d+15,%d+9}}}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % (lx, ly, lx, ly))
    mira("via: status e inspect muestran quien comparte cinta y tras desmontar se puede reconectar", rc2_.startswith("CONNECTED") and "F997 also uses its belt" in st2_ and "F997 also uses its belt" in in1_ and "(via F994)" in in2_ and "F997 used its belt" in rd2_ and sal2_["c"] != [lx - 16, ly + 6] and sal2_.get("d") == 0 and rc3_.startswith("CONNECTED") and dst3_ == "F993" and "iron-ore" in con3_, (rc2_, in1_, in2_, rd2_, sal2_, rc3_, dst3_, con3_))
    # desmontar el destino de un refuerzo actualiza el cabo de la mina; connect recupera cabos viejos, prueba otras fuentes libres y dice qué tapa el paso
    W.L(S + 'local X,Y=%d,%d for _,e in pairs(s.find_entities_filtered{area={{X-22,Y-9},{X+15,Y+9}}}) do if e.type~="character" then e.destroy() end end local c=s.find_entities_filtered{name="steel-chest"}[1] c.insert{name="transport-belt",count=80} local function b(x,y,d) s.create_entity{name="transport-belt",position={X+x+.5,Y+y+.5},direction=d,force=f} end for i=-6,6 do b(i,0,4) b(i,-6,4) end b(-16,4,4) rcon.print(1)' % (lx, ly))
    W.F["F952"] = {**base, "clase": "factory", "item": "copper-plate", "conectado": ["power", "copper-ore"], "caja": caj(8, -2, 12, 2), "piezas": [["transport-belt", lx + i + .5, ly + .5] for i in range(-6, 7)], "lineas": {"copper-ore": [[lx + i, ly, 4] for i in range(-6, 7)]}}
    W.F["F953"] = {**base, "clase": "factory", "item": "copper-plate", "conectado": ["power", "copper-ore"], "caja": caj(8, -8, 12, -4), "piezas": [["transport-belt", lx + i + .5, ly - 5.5] for i in range(-6, 7)], "lineas": {"copper-ore": [[lx + i, ly - 6, 4] for i in range(-6, 7)]}}
    W.F["F954"] = {**base, "clase": "mine", "item": "copper-ore", "por_min": 120, "conectado": ["power"], "sale": {"c": [lx - 16, ly + 4], "tipo": "transport-belt"}, "caja": caj(-18, 3, -15, 5), "piezas": [["transport-belt", lx - 15.5, ly + 4.5]]}
    r0_ = J.ejecuta({"action": "connect", "item": "copper-ore", "to": "F952"}); J.ejecuta({"action": "dismantle", "factory": "F952"}); sal0_ = dict(W.F["F954"]["sale"])
    W.F["F954"]["sale"] = {"c": [lx - 16, ly + 4], "tipo": "transport-belt"}
    r1_ = J.ejecuta({"action": "connect", "item": "copper-ore", "to": "F953"}); d1_ = W.F["F954"].get("destino"); J.ejecuta({"action": "dismantle", "factory": "F954"}); W.F["F953"]["conectado"] = ["power", "copper-ore"]
    W.L(S + 'local X,Y=%d,%d s.create_entity{name="transport-belt",position={X-9.5,Y+4.5},direction=4,force=f} s.create_entity{name="stone-wall",position={X-8.5,Y+4.5},force=f} s.create_entity{name="transport-belt",position={X-13.5,Y+6.5},direction=4,force=f} rcon.print(1)' % (lx, ly))
    W.F["F955"] = {**base, "clase": "mine", "item": "copper-ore", "por_min": 120, "conectado": ["power"], "sale": {"c": [lx - 10, ly + 4], "tipo": "transport-belt"}, "caja": caj(-12, 3, -9, 5), "piezas": [["transport-belt", lx - 9.5, ly + 4.5]]}
    r2_ = J.ejecuta({"action": "connect", "item": "copper-ore", "to": "F953"})
    W.F["F956"] = {**base, "clase": "mine", "item": "copper-ore", "por_min": 120, "conectado": ["power"], "sale": {"c": [lx - 14, ly + 6], "tipo": "transport-belt"}, "caja": caj(-16, 5, -13, 7), "piezas": [["transport-belt", lx - 13.5, ly + 6.5]]}
    r3_ = J.ejecuta({"action": "connect", "item": "copper-ore", "to": "F953"}); d3_ = W.F["F956"].get("destino"); d3b_ = W.F["F955"].get("destino")
    for k in ("F952", "F953", "F954", "F955", "F956"): W.F.pop(k, None)
    W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities_filtered{area={{%d-22,%d-9},{%d+15,%d+9}}}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % (lx, ly, lx, ly))
    mira("connect: actualiza cabo al desmontar, recupera salida vieja, prueba otras minas libres y dice qué tapa", r0_.startswith("CONNECTED") and sal0_["c"] != [lx - 16, ly + 4] and r1_.startswith("CONNECTED") and d1_ == "F953" and r2_.startswith("NOT DONE") and "blocked at" in r2_ and "stone-wall" in r2_ and r3_.startswith("CONNECTED") and "F956" in r3_ and d3_ == "F953" and not d3b_, (r0_, sal0_, r1_, d1_, r2_, r3_, d3_, d3b_))
    # feed con una torreta casi llena y otra casi vacía mete todo lo pedido en la vacía (en cualquier orden) y no culpa al stock
    if (k := hay().get("firearm-magazine", 0)): W.mod("cobra", q={"firearm-magazine": k})
    W.L(S + 'local c=s.find_entities_filtered{name="steel-chest"}[1] c.insert{name="iron-plate",count=200} local st=prototypes.item["firearm-magazine"].stack_size local a=s.create_entity{name="gun-turret",position={%d,%d},force=f} local b=s.create_entity{name="gun-turret",position={%d,%d},force=f} a.insert{name="firearm-magazine",count=1} b.insert{name="firearm-magazine",count=st-6} rcon.print(1)' % (lx, ly, lx + 3, ly))
    W.F["F958"] = {**base, "clase": "defence", "item": "firearm-magazine", "por_min": 2, "conectado": ["power"], "caja": [lx - 2, ly - 2, lx + 5, ly + 2], "piezas": [["gun-turret", lx, ly], ["gun-turret", lx + 3, ly]]}; W.guarda()
    rf_a = J.ejecuta({"action": "feed", "item": "firearm-magazine", "count": 15, "to": "F958"})
    ca_ = W.J(S + 'local o={} for _,x in pairs{%d,%d} do o[#o+1]=s.find_entity("gun-turret",{x,%d}).get_item_count("firearm-magazine") end rcon.print(helpers.table_to_json(o))' % (lx, lx + 3, ly))
    W.L(S + 'local st=prototypes.item["firearm-magazine"].stack_size for _,q in pairs{{%d,st-6},{%d,1}} do local e=s.find_entity("gun-turret",{q[1],%d}) e.get_inventory(defines.inventory.turret_ammo).clear() e.insert{name="firearm-magazine",count=q[2]} end rcon.print(1)' % (lx, lx + 3, ly))
    rf_b = J.ejecuta({"action": "feed", "item": "firearm-magazine", "count": 15, "to": "F958"})
    cb_ = W.J(S + 'local o={} for _,x in pairs{%d,%d} do o[#o+1]=s.find_entity("gun-turret",{x,%d}).get_item_count("firearm-magazine") end rcon.print(helpers.table_to_json(o))' % (lx, lx + 3, ly))
    W.L(S + 'local st=prototypes.item["firearm-magazine"].stack_size for _,x in pairs{%d,%d} do local e=s.find_entity("gun-turret",{x,%d}) e.get_inventory(defines.inventory.turret_ammo).clear() e.insert{name="firearm-magazine",count=st-3} end rcon.print(1)' % (lx, lx + 3, ly))
    rf_c = J.ejecuta({"action": "feed", "item": "firearm-magazine", "count": 15, "to": "F958"})
    W.F.pop("F958", None); W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities_filtered{name="gun-turret",area={{%d,%d},{%d,%d}}}) do e.destroy() end rcon.print(1)' % (lx - 2, ly - 2, lx + 5, ly + 2))
    mira("feed: reparte primero en la más vacía y no pierde carga junto a otra casi llena", "CRAFTED 15" in rf_a and "FED 15" in rf_a and "You asked for" not in rf_a and ca_[0] == 16 and "CRAFTED 15" in rf_b and "FED 15" in rf_b and "You asked for" not in rf_b and cb_[1] == 16 and "CRAFTED 6" in rf_c and "FED 6" in rf_c and "they are full now, 0 left in stock." in rf_c, (rf_a, ca_, rf_b, cb_, rf_c))
    # defend ve nidos y gusanos en terreno explorado sin jugador (igual que look) y orienta las torretas hacia ellos
    W.L(S + 'local X,Y=%d,%d for _,e in pairs(s.find_entities_filtered{force="enemy"}) do e.destroy() end for _,e in pairs(s.find_entities_filtered{area={{X-42,Y-15},{X+42,Y+15}}}) do if e.type~="character" then e.destroy() end end local t={} for i=-42,42 do for j=-15,15 do t[#t+1]={name="grass-1",position={X+i,Y+j}} end end s.set_tiles(t) local c=s.find_entities_filtered{name="steel-chest"}[1] c.insert{name="gun-turret",count=4} c.insert{name="firearm-magazine",count=40} s.create_entity{name="biter-spawner",position={X-38,Y},force="enemy"} rcon.print(1)' % (lx, ly))
    W.F["F959"] = {**base, "clase": "factory", "item": "steel-plate", "conectado": ["power"], "caja": caj(-2, -1, 2, 1)}; W.guarda()
    lk_ = J.ejecuta({"action": "look", "x": lx, "y": ly}); rd1_ = J.ejecuta({"action": "defend", "factory": "F959", "turrets": 2}); nd1_ = next((k for k, f in W.F.items() if f["clase"] == "defence" and f.get("destino") == "F959"), None); p1_ = [p[1] for p in W.F[nd1_]["piezas"]] if nd1_ else []
    if nd1_: W.desmonta(nd1_)
    W.L(S + 'local X,Y=%d,%d for _,e in pairs(s.find_entities_filtered{force="enemy"}) do e.destroy() end s.create_entity{name="small-worm-turret",position={X+38,Y},force="enemy"} rcon.print(1)' % (lx, ly))
    rd2_ = J.ejecuta({"action": "defend", "factory": "F959", "turrets": 2}); nd2_ = next((k for k, f in W.F.items() if f["clase"] == "defence" and f.get("destino") == "F959"), None); p2_ = [p[1] for p in W.F[nd2_]["piezas"]] if nd2_ else []
    if nd2_: W.desmonta(nd2_)
    W.F.pop("F959", None); W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities_filtered{force="enemy"}) do e.destroy() end rcon.print(1)')
    mira("defend: detecta nidos y gusanos en mapa explorado sin jugador y coloca torretas de su lado", "biter-spawner" in lk_ and rd1_.startswith("PLACED") and "nearest known enemy nest" in rd1_ and "no known enemy nest" not in rd1_ and p1_ and all(q < lx - 2 for q in p1_) and rd2_.startswith("PLACED") and "nearest known enemy nest" in rd2_ and p2_ and all(q > lx + 2 for q in p2_), (lk_[-200:], rd1_, p1_, rd2_, p2_))
    # cintas con piezas destruidas (fantasmas) entre medias: contar lo suelto y seguir las cintas no falla
    W.L(S + 'local X,Y=%d,%d for _,e in pairs(s.find_entities_filtered{area={{X-12,Y-5},{X+12,Y+5}}}) do if e.type~="character" then e.destroy() end end for _,y in pairs{0,2} do local function p(q) q.position={X+q.x+.5,Y+y+.5} q.direction=4 q.force=f return s.create_entity(q) end p{name="transport-belt",x=-6} p{name="underground-belt",x=-5,type="input"} p{name="underground-belt",x=-2,type="output"} p{name="transport-belt",x=-1} p{name="transport-belt",x=0} end s.create_entity{name="splitter",position={X-7+.5,Y+1},direction=4,force=f} for _,y in pairs{0,2} do s.find_entity("transport-belt",{X+.5,Y+y+.5}).get_transport_line(1).insert_at_back{name="engine-unit",count=1} end rcon.print(1)' % (lx, ly))
    for k, y in (("F947", 0), ("F948", 2)): W.F[k] = {**base, "clase": "factory", "item": "engine-unit", "por_min": 4, "conectado": ["power"], "sale": {"c": [lx, ly + y], "tipo": "transport-belt"}, "caja": caj(-6, y, 1, y + 1), "piezas": [["transport-belt", lx + i + .5, ly + y + .5] for i in (-6, -1, 0)] + [["underground-belt", lx + i + .5, ly + y + .5] for i in (-5, -2)]}
    W.guarda(); m0_ = hay().get("engine-unit", 0)
    vec_ = W.J(S + 'local X,Y=%d,%d local o={} for _,q in pairs{{-5,0},{-1,2}} do for _,e in pairs(s.find_entities_filtered{position={X+q[1]+.5,Y+q[2]+.5},radius=.3,force=f}) do local n,p,d,t=e.name,e.position,e.direction,e.type=="underground-belt" and "input" or nil e.destroy() s.create_entity{name="entity-ghost",inner_name=n,position=p,direction=d,force=f,type=t} end end local u=s.find_entity("underground-belt",{X-1.5,Y+.5}) o[1]=u.underground_belt_neighbour and u.underground_belt_neighbour.type or "nada" for _,q in pairs(s.find_entity("transport-belt",{X+.5,Y+2.5}).belt_neighbours.inputs) do o[#o+1]=q.type end rcon.print(helpers.table_to_json(o))' % (lx, ly))
    try: m1_ = hay().get("engine-unit", 0); aj_ = W.ajenos([lx, ly], "coal"), W.ajenos([lx, ly + 2], "coal"); er_ = ""
    except Exception as e: m1_ = aj_ = None; er_ = str(e)[:200]
    for k in ("F947", "F948"): W.F.pop(k, None)
    W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities_filtered{area={{%d-12,%d-5},{%d+12,%d+5}}}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % (lx, ly, lx, ly))
    mira("cintas: un fantasma en medio no rompe la cuenta del almacén", not er_ and m0_ and m1_ == m0_ and aj_ == ([], []), (m0_, m1_, aj_, vec_, er_))
    # radar en terreno ya explorado: rehúsa colocarlo sin cobrar, inspect dice que acabó y _reparto no manda poner radar
    rcx_, rcy_ = W.centro(); W.L(S + '_ia_ch0={} for c in s.get_chunks() do if s.is_chunk_generated({c.x,c.y}) then _ia_ch0[c.x..","..c.y]=true end end rcon.print(1)')
    rx_, ry_ = W.J(S + 'local cx,cy=%d,%d local q for i=-6,6 do for j=-6,6 do local a,b=cx+i*14,cy+j*14 if s.count_entities_filtered{type="electric-pole",position={a,b},radius=25}==0 and s.count_entities_filtered{area={{a-7,b-7},{a+7,b+7}},force=f}==0 and s.count_tiles_filtered{area={{a-7,b-7},{a+7,b+7}},collision_mask="water_tile"}==0 then q={a,b} break end end if q then break end end for _,e in pairs(s.find_entities_filtered{area={{q[1]-6,q[2]-6},{q[1]+6,q[2]+6}},type={"tree","simple-entity","cliff"}}) do e.destroy() end _ia_te={} local function pon(n,dx,dy) _ia_te[#_ia_te+1]=s.create_entity{name=n,position={q[1]+dx,q[2]+dy},force=f} end pon("medium-electric-pole",.5,.5) pon("radar",2.5,.5) pon("electric-energy-interface",-1,2) pon("solar-panel",-2.5,-1.5) pon("solar-panel",1.5,-2.5) pon("solar-panel",2.5,3.5) s.find_entities_filtered{name="steel-chest"}[1].insert{name="radar",count=1} for i=-15,15 do for j=-15,15 do s.request_to_generate_chunks({q[1]+i*32,q[2]+j*32},0) end end for i=-14,14 do for j=-14,14 do s.request_to_generate_chunks({cx+i*32,cy+j*32},0) end end s.force_generate_chunk_requests() rcon.print(helpers.table_to_json(q))' % (rcx_, rcy_))
    W.F["F946"] = {**base, "clase": "radar", "item": "radar", "conectado": ["power"], "caja": [rx_, ry_ - 2, rx_ + 5, ry_ + 3], "piezas": [["radar", rx_ + 2.5, ry_ + .5]]}; W.guarda(); J.corre(.05)
    r0_, nf0_, f0_ = hay().get("radar", 0), len(W.F), set(W.F)
    rr_ = J.ejecuta({"action": "radar", "toward": "west"}); er_ = W.explora("F946"); ir_ = J.ejecuta({"action": "inspect", "item": "F946"}); rep_ = W._reparto("coal", [(rcx_, rcy_, 5000)]); r1_, nf1_ = hay().get("radar", 0), len(W.F)
    for k in list(set(W.F) - f0_): W.desmonta(k)
    W.F.pop("F946", None); W.guarda(); W.L(S + 'for _,e in pairs(_ia_te or {}) do if e.valid then e.destroy() end end _ia_te=nil local del={} for c in s.get_chunks() do if not _ia_ch0[c.x..","..c.y] then del[#del+1]={c.x,c.y} end end for _,c in pairs(del) do s.delete_chunk(c) end _ia_ch0=nil rcon.print(1)'); J.corre(.02)
    mira("radar: en terreno ya explorado rehúsa sin cobrar, inspect dice que acabó y _reparto no pide radar", rr_.startswith("NOT DONE") and "already explored" in rr_ and "841 of 841" in rr_ and r1_ == r0_ and nf1_ == nf0_ and "finished exploring" in er_ and "is exploring" not in er_ and "841 of the 841" in er_ and "finished exploring" in ir_ and "is exploring" not in ir_ and "a radar uncovers it" not in rep_ and "already explored" in rep_, (rr_, r0_, r1_, nf0_, nf1_, er_, ir_, rep_))
    # gasto en cadena: respeta el cuello de botella intermedio, el límite de los brazos y el tope medido en el simulador
    b0_ = int(W.L(S + 'rcon.print(f.inserter_stack_size_bonus)')); ca0_ = W.caudal
    try:
        W.L(S + 'local X,Y=%d,%d f.inserter_stack_size_bonus=0 for _,e in pairs(s.find_entities_filtered{area={{X-12,Y-8},{X+10,Y+6}}}) do if e.type~="character" then e.destroy() end end for _,q in pairs{{-6.5,"iron-gear-wheel"},{-1.5,"transport-belt"},{3.5,"underground-belt"}} do s.create_entity{name="assembling-machine-2",position={X+q[1],Y-2.5},force=f,recipe=q[2]} end rcon.print(1)' % (lx, ly))
        W.F["F945"] = {**base, "clase": "factory", "item": "underground-belt", "por_min": 12, "caja": caj(-9, -6, 6, 1)}
        g1_ = round(W.gasta("iron-plate", "F945"), 1)
        W.L(S + 'local X,Y=%d,%d for _,q in pairs{{-6.5,-4.5,"inserter"},{-6.5,-.5,"inserter"},{-1.5,-4.5,"inserter"},{-1.5,-.5,"inserter"},{3.5,-4.5,"fast-inserter"},{3.5,-.5,"inserter"}} do s.create_entity{name=q[3],position={X+q[1],Y+q[2]},direction=0,force=f} end rcon.print(1)' % (lx, ly)); J.corre(.02)
        g2_ = round(W.gasta("iron-plate", "F945"), 1); W.F["F945"]["tope"] = 19.0; g3_ = round(W.gasta("iron-plate", "F945"), 2)
        W.caudal = lambda p, it: (506, 0); fl1_ = W._flujo((lx, ly), "iron-plate", "F945", g3_)
        W.caudal = lambda p, it: (100, 0); fl2_ = W._flujo((lx, ly), "iron-plate", "F945", g3_)
        W.L(S + 'f.inserter_stack_size_bonus=%d rcon.print(1)' % b0_); J.corre(.02); g4_ = round(W.gasta("iron-plate", "F945"), 1)
    finally:
        W.caudal = ca0_; W.F.pop("F945", None)
        W.L(S + 'f.inserter_stack_size_bonus=%d for _,e in pairs(s.find_entities_filtered{area={{%d-12,%d-8},{%d+10,%d+6}}}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % (b0_, lx, ly, lx, ly))
    mira("gasto: cuenta el cuello de botella intermedio, los brazos y el tope del simulador sin falsos avisos", g1_ == 630.0 and g2_ == 168.0 and g3_ == 166.25 and "not enough" not in fl1_ and "uses up to 166/min" in fl2_ and "not enough" in fl2_ and g4_ == min(630.0, round(168.0 * (1 + b0_), 1)), (g1_, g2_, g3_, fl1_, fl2_, g4_, b0_))
    # el estado sigue listando las vetas libres y otros recursos conocidos aunque no quede ningún radar en pie
    cx_, cy_ = W.centro(); ox_, oy_ = map(int, W.L(S + 'local cx,cy=%d,%d local px,py for i=-8,8 do for j=-8,8 do local cx0,cy0=math.floor(cx/32)+i,math.floor(cy/32)+j local tx,ty=cx0*32+16,cy0*32+16 if s.is_chunk_generated({cx0,cy0}) and (tx-cx)^2+(ty-cy)^2<140000 and s.count_entities_filtered{type="mining-drill",area={{tx-48,ty-48},{tx+48,ty+48}},limit=1}==0 and s.count_entities_filtered{type="resource",area={{tx-16,ty-16},{tx+16,ty+16}},limit=1}==0 then px,py=tx,ty break end end if px then break end end s.create_entity{name="crude-oil",position={px+.5,py+.5},amount=300000} s.create_entity{name="stone",position={px+4.5,py+.5},amount=50000} rcon.print(px.." "..py)' % (cx_, cy_)).split())
    W.F["F944"] = {**base, "clase": "radar", "item": "radar", "conectado": ["power"], "caja": caj(-1, -1, 1, 1), "piezas": [["radar", lx, ly]]}; W.guarda()
    try:
        s1_ = J.estado(); J.ejecuta({"action": "dismantle", "factory": "F944"}); s2_ = J.estado()
    finally:
        W.F.pop("F944", None); W.guarda()
        W.L(S + 'for _,e in pairs(s.find_entities_filtered{type="resource",name={"crude-oil","stone"},area={{%d-2,%d-2},{%d+8,%d+2}}}) do e.destroy() end rcon.print(1)' % (ox_, oy_, ox_, oy_))
    l1_ = [q for q in s1_.splitlines() if q.startswith(("Free ore patches known", "Other free resources known"))]
    l2_ = [q for q in s2_.splitlines() if q.startswith(("Free ore patches known", "Other free resources known"))]
    mira("estado: mantiene las vetas y recursos conocidos tras desmontar los radares", len(l1_) == 2 and l2_ == l1_ and not any(f["clase"] == "radar" for f in W.F.values()) and "crude-oil" in l2_[1], (l1_, l2_))
    # defend no mete torretas en alcance de nidos/gusanos ni avanza hacia el nido al reforzar una defensa
    f0_ = set(W.F)
    try:
        W.L(S + 'local X,Y=%d,%d s.request_to_generate_chunks({X+12,Y+8},2) s.force_generate_chunk_requests() for _,e in pairs(s.find_entities_filtered{force="enemy"}) do e.destroy() end for _,e in pairs(s.find_entities_filtered{area={{X-20,Y-20},{X+46,Y+34}}}) do if e.type~="character" then e.destroy() end end local t={} for i=-20,46 do for j=-20,34 do t[#t+1]={name="grass-1",position={X+i,Y+j}} end end s.set_tiles(t) local c=s.find_entities_filtered{name="steel-chest"}[1] c.insert{name="gun-turret",count=12} c.insert{name="firearm-magazine",count=120} for _,dx in pairs{-2,2} do s.create_entity{name="gun-turret",position={X+dx,Y},force=f}.insert{name="firearm-magazine",count=10} end s.create_entity{name="small-worm-turret",position={X+13,Y+27},force="enemy"} s.create_entity{name="spitter-spawner",position={X+18,Y+25},force="enemy"} rcon.print(1)' % (lx, ly))
        W.F["F943"] = {**base, "clase": "defence", "item": "firearm-magazine", "por_min": 2, "conectado": ["power"], "caja": [lx - 3, ly - 1, lx + 3, ly + 1], "piezas": [["gun-turret", lx - 2, ly], ["gun-turret", lx + 2, ly]]}
        W.F["F942"] = {**base, "clase": "factory", "item": "iron-plate", "conectado": ["power"], "caja": [lx + 11, ly + 13, lx + 15, ly + 17]}
        W.guarda(); rd_a = J.ejecuta({"action": "defend", "factory": "F943", "turrets": 4})
        nd_a = next((k for k in W.F if k not in f0_ and W.F[k]["clase"] == "defence" and W.F[k].get("destino") == "F943"), None)
        pa_ = [p[1:3] for p in W.F[nd_a]["piezas"]] if nd_a else []; J.corre(.25)
        viv_a = int(W.L(S + 'local n=0 for _,p in pairs{%s} do if s.find_entity("gun-turret",p) then n=n+1 end end rcon.print(n)' % ",".join(f"{{{p[0]},{p[1]}}}" for p in pa_))) if pa_ else 0; ca_a = W.caidos()
        rd_b = J.ejecuta({"action": "defend", "factory": "F942", "turrets": 2}); nb_ = any(W.F[k].get("destino") == "F942" for k in W.F if k not in f0_)
        W.L(S + 'local X,Y=%d,%d for _,e in pairs(s.find_entities_filtered{force="enemy"}) do e.destroy() end s.create_entity{name="biter-spawner",position={X+40,Y},force="enemy"} rcon.print(1)' % (lx, ly))
        W.F["F941"] = {**base, "clase": "defence", "item": "firearm-magazine", "por_min": 1, "conectado": ["power"], "caja": [lx - 1, ly - 1, lx + 1, ly + 1], "piezas": [["gun-turret", lx, ly]]}; W.guarda()
        rd_c = J.ejecuta({"action": "defend", "factory": "F941", "turrets": 2})
        nd_c = next((k for k in W.F if k not in f0_ and W.F[k]["clase"] == "defence" and W.F[k].get("destino") == "F941"), None)
        pc_ = [p[1:3] for p in W.F[nd_c]["piezas"]] if nd_c else []
    finally:
        for k in list(set(W.F) - f0_):
            if k in W.F and k not in ("F943", "F942", "F941"): W.desmonta(k)
        for k in ("F943", "F942", "F941"): W.F.pop(k, None)
        W.guarda(); W.L(S + 'local X,Y=%d,%d for _,e in pairs(s.find_entities_filtered{force="enemy"}) do e.destroy() end for _,e in pairs(s.find_entities_filtered{area={{X-20,Y-20},{X+46,Y+34}}}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % (lx, ly)); W.caidos(); J._rotas = set(W.caidos())
    mira("defend: evita el alcance de nidos y gusanos y no avanza al reforzar una defensa", rd_a.startswith("PLACED") and "WARNING:" not in rd_a and len(pa_) == 4 and all(((p[0] - lx - 13) ** 2 + (p[1] - ly - 27) ** 2) ** .5 >= 29 and ((p[0] - lx - 18) ** 2 + (p[1] - ly - 25) ** 2) ** .5 >= 26 for p in pa_) and viv_a == 4 and nd_a not in ca_a and rd_b.startswith("NOT DONE") and "enemy nest or worm" in rd_b and not nb_ and rd_c.startswith("PLACED") and len(pc_) == 2 and all(((p[0] - lx - 40) ** 2 + (p[1] - ly) ** 2) ** .5 >= 40 for p in pc_), (rd_a, pa_, viv_a, ca_a.get(nd_a), rd_b, nb_, rd_c, pc_))
    # tren sin luz con su estación de carga lejos: sin_poste solo mira si hay poste (no si ya llega corriente) y power lo conecta también si falta un poste lejos
    try:
        W.L(S + 'local X,Y=%d,%d s.request_to_generate_chunks({X+50,Y},4) s.force_generate_chunk_requests() for _,e in pairs(s.find_entities_filtered{area={{X-26,Y-16},{X+126,Y+16}}}) do if e.type~="character" then e.destroy() end end local t={} for i=-26,126 do for j=-16,16 do t[#t+1]={name="grass-1",position={X+i,Y+j}} end end s.set_tiles(t) local c=s.find_entities_filtered{name="steel-chest"}[1] c.insert{name="medium-electric-pole",count=20} s.create_entity{name="electric-energy-interface",position={X-18,Y+3},force=f} s.create_entity{name="solar-panel",position={X-18.5,Y-3.5},force=f} s.create_entity{name="medium-electric-pole",position={X-18.5,Y+.5},force=f} s.create_entity{name="medium-electric-pole",position={X+.5,Y+.5},force=f} s.create_entity{name="fast-inserter",position={X+1.5,Y+.5},direction=4,force=f} for _,dx in pairs{8,38,68,98} do s.create_entity{name="big-electric-pole",position={X+dx,Y+1},force=f} end s.create_entity{name="medium-electric-pole",position={X+104.5,Y+.5},force=f} s.create_entity{name="fast-inserter",position={X+105.5,Y+.5},direction=4,force=f} rcon.print(1)' % (lx, ly))
        W.F["F939"] = {**base, "clase": "train", "item": "iron-ore", "conectado": [], "caja": [lx - 2, ly - 2, lx + 4, ly + 2], "piezas": [["fast-inserter", lx + 1.5, ly + .5], ["fast-inserter", lx + 105.5, ly + .5], ["medium-electric-pole", lx + .5, ly + .5], ["medium-electric-pole", lx + 104.5, ly + .5], ["big-electric-pole", lx + 8, ly + 1], ["big-electric-pole", lx + 38, ly + 1], ["big-electric-pole", lx + 68, ly + 1], ["big-electric-pole", lx + 98, ly + 1]]}; W.guarda(); J.corre(.05)
        sp1_ = W.sin_poste("F939"); rp1_ = J.ejecuta({"action": "power", "factory": "F939"}); sl1_ = W.sin_luz("F939")
        W.L(S + 's.create_entity{name="fast-inserter",position={%s,%s},direction=4,force=f} rcon.print(1)' % (lx + 112.5, ly + .5))
        W.F["F939"]["piezas"].append(["fast-inserter", lx + 112.5, ly + .5]); W.guarda(); J.corre(.02)
        sp2_ = W.sin_poste("F939"); rp2_ = J.ejecuta({"action": "power", "factory": "F939"}); sl2_ = W.sin_luz("F939")
    finally:
        W.F.pop("F939", None); W.guarda()
        W.L(S + 'local X,Y=%d,%d for _,e in pairs(s.find_entities_filtered{area={{X-26,Y-16},{X+126,Y+16}}}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % (lx, ly))
    mira("power: un tren sin corriente no finge brazos sin poste y también pone los que falten lejos", sp1_ == [] and rp1_.startswith("CONNECTED") and "WARNING:" not in rp1_ and sl1_ == [] and len(sp2_) == 1 and rp2_.startswith("CONNECTED") and "WARNING:" not in rp2_ and sl2_ == [], (sp1_, rp1_, sl1_, sp2_, rp2_, sl2_))
    # defensas solapadas: torretas, inspect y feed solo cuentan y cargan las piezas de esa defensa, no las ajenas en su caja
    try:
        W.L(S + 'local X,Y=%d,%d local c=s.find_entities_filtered{name="steel-chest"}[1] c.insert{name="firearm-magazine",count=20} s.create_entity{name="gun-turret",position={X-4,Y},force=f}.insert{name="firearm-magazine",count=10} s.create_entity{name="gun-turret",position={X,Y},force=f}.insert{name="firearm-magazine",count=20} s.create_entity{name="gun-turret",position={X,Y+8},force=f}.insert{name="firearm-magazine",count=5} for _,y in pairs{1,4,8} do s.create_entity{name="gun-turret",position={X+8,Y+y},force=f}.die("enemy") end rcon.print(1)' % (lx, ly)); J.corre(.01)
        W.F["F937"] = {**base, "clase": "defence", "item": "firearm-magazine", "por_min": 2, "conectado": ["power"], "caja": [lx - 5, ly - 1, lx + 1, ly + 1], "piezas": [["gun-turret", lx - 4, ly], ["gun-turret", lx, ly]]}
        W.F["F938"] = {**base, "clase": "defence", "item": "firearm-magazine", "por_min": 4, "conectado": ["power"], "destino": "F937", "caja": [lx - 1, ly, lx + 9, ly + 9], "piezas": [["gun-turret", lx, ly + 8], ["gun-turret", lx + 8, ly + 1], ["gun-turret", lx + 8, ly + 4], ["gun-turret", lx + 8, ly + 8]]}; W.guarda()
        qt_a = W.torretas("F938"); ins_d = J.ejecuta({"action": "inspect", "item": "F938"})
        W.L(S + 's.find_entity("gun-turret",{%d,%d}).get_inventory(defines.inventory.turret_ammo).clear() rcon.print(1)' % (lx, ly))
        qt_b = W.torretas("F938"); qt_c = W.torretas("F937")
        rfd_1 = J.ejecuta({"action": "feed", "item": "firearm-magazine", "count": 6, "to": "F938"})
        ba_ = W.J(S + 'rcon.print(helpers.table_to_json{s.find_entity("gun-turret",{%d,%d}).get_item_count("firearm-magazine"),s.find_entity("gun-turret",{%d,%d}).get_item_count("firearm-magazine")})' % (lx, ly, lx, ly + 8))
        W.L(S + 's.find_entity("gun-turret",{%d,%d}).die("enemy") rcon.print(1)' % (lx, ly + 8)); J.corre(.01)
        rfd_2 = J.ejecuta({"action": "feed", "item": "firearm-magazine", "count": 5, "to": "F938"})
    finally:
        for k in ("F937", "F938"):
            if k in W.F: W.desmonta(k)
        W.L(S + 'local X,Y=%d,%d for _,e in pairs(s.find_entities_filtered{area={{X-6,Y-2},{X+10,Y+10}}}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % (lx, ly)); W.caidos(); J._rotas = set(W.caidos())
    mira("defensa: torretas, inspect y feed ignoran torretas de otra defensa dentro de su caja", qt_a["n"] == 1 and qt_a["balas"] == 5 and "1 standing, 5 magazines" in ins_d and "enemies destroyed 3 gun-turret" in ins_d and qt_b["vacias"] == 0 and qt_c["vacias"] == 1 and "FED 6 firearm-magazine by hand into 1 machine." in rfd_1 and ba_ == [0, 11] and rfd_2.startswith("NOT DONE") and "no standing turrets" in rfd_2 and "4 gun-turret" in rfd_2, (qt_a, ins_d, qt_b, qt_c, rfd_1, ba_, rfd_2))
    # tren: el aviso de combustible cuenta locomotoras y cofres juntos, no salta al vaciar los cofres hacia las locomotoras y respeta la energía de cada combustible
    tx_, ty_ = (lx // 2) * 2 + 20, (ly // 2) * 2 + 1
    try:
        W.L(S + 'local X,Y=%d,%d s.request_to_generate_chunks({X-14,Y},2) s.force_generate_chunk_requests() for _,e in pairs(s.find_entities_filtered{area={{X-34,Y-6},{X+4,Y+8}}}) do if e.type~="character" then e.destroy() end end local t={} for i=-34,4 do for j=-6,8 do t[#t+1]={name="grass-1",position={X+i,Y+j}} end end s.set_tiles(t) for i=0,14 do s.create_entity{name="straight-rail",position={X-1-2*i,Y},direction=4,force=f} end local p=s.create_entity{name="train-stop",position={X-29,Y-2},direction=12,force=f} p.backer_name="F936 iron-ore load" local e1=s.create_entity{name="locomotive",position={X-26,Y},direction=12,force=f} s.create_entity{name="cargo-wagon",position={X-19,Y},direction=12,force=f} s.create_entity{name="cargo-wagon",position={X-12,Y},direction=12,force=f} local e2=s.create_entity{name="locomotive",position={X-5,Y},direction=4,force=f} e1.insert{name="coal",count=2} e2.insert{name="coal",count=2} e1.train.schedule={current=1,records={{station="F936 iron-ore load",wait_conditions={{type="full",compare_type="or"}}}}} e1.train.manual_mode=false for _,dx in pairs{-24.5,-6.5} do s.create_entity{name="fast-inserter",position={X+dx,Y+1.5},direction=8,force=f} end for _,dx in pairs{-22.5,-15.5,-8.5} do s.create_entity{name="medium-electric-pole",position={X+dx,Y+2.5},force=f} end local pw=s.create_entity{name="electric-energy-interface",position={X-15.5,Y+4.5},force=f} pw.electric_buffer_size=1e9 pw.power_production=1e7 pw.energy=1e9 rcon.print(1)' % (tx_, ty_))
        cb_ = [[tx_ - 24.5, ty_ + 2.5], [tx_ - 6.5, ty_ + 2.5]]; W.mod("piezas", ents=[{"name": "steel-chest", "x": a, "y": b, "dir": 0, "carbon": True} for a, b in cb_])
        W.F["F936"] = {**base, "clase": "train", "item": "iron-ore", "por_min": 120, "conectado": ["power"], "piezas": [], "caja": [tx_ - 31, ty_ - 4, tx_ + 1, ty_ + 6], "parada": [tx_ - 29, ty_ - 2], "fuel": "coal", "carbon": cb_, "cofres": []}; W.guarda(); J.corre(.05)
        W.L(S + 'local L=s.find_entities_filtered{type="locomotive",area={{%d-32,%d-4},{%d+2,%d+4}}} L[1].get_fuel_inventory().clear() L[1].insert{name="coal",count=117} L[2].get_fuel_inventory().clear() L[2].insert{name="coal",count=118} rcon.print(1)' % (tx_, ty_, tx_, ty_))
        tr1_ = W.revisa_tren("F936"); fl1_ = J.fallos()
        W.L(S + 'for _,e in pairs(s.find_entities_filtered{type="locomotive",area={{%d-32,%d-4},{%d+2,%d+4}}}) do e.get_fuel_inventory().clear() e.insert{name="coal",count=30} end rcon.print(1)' % (tx_, ty_, tx_, ty_))
        W.mod("cobra", q={}, sale={"coal": 100}); tr2_ = W.revisa_tren("F936"); rft_ = J.ejecuta({"action": "feed", "item": "coal", "count": 100, "to": "F936"}); J.corre(.2)
        rt3_ = W.mod("revisa_tren", parada=W.F["F936"]["parada"], nombre="F936", item="iron-ore", fuel="coal", carbon=cb_); tr3_ = W.revisa_tren("F936")
        W.L(S + 'local L=s.find_entities_filtered{type="locomotive",area={{%d-32,%d-4},{%d+2,%d+4}}} L[1].get_fuel_inventory().clear() L[1].insert{name="coal",count=150} L[2].get_fuel_inventory().clear() L[2].insert{name="coal",count=5} rcon.print(1)' % (tx_, ty_, tx_, ty_))
        tr4_ = W.revisa_tren("F936")
        W.L(S + 'for _,e in pairs(s.find_entities_filtered{type="locomotive",area={{%d-32,%d-4},{%d+2,%d+4}}}) do e.get_fuel_inventory().clear() e.insert{name="nuclear-fuel",count=2} end rcon.print(1)' % (tx_, ty_, tx_, ty_))
        W.F["F936"]["fuel"] = "nuclear-fuel"; tr5_ = W.revisa_tren("F936")
    finally:
        W.F.pop("F936", None); W.guarda()
        W.L(S + 'local X,Y=%d,%d for _,e in pairs(s.find_entities_filtered{area={{X-34,Y-6},{X+4,Y+8}}}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % (tx_, ty_))
    mira("tren: el aviso de combustible cuenta locomotoras y cofres juntos y no reaparece al absorberlo", not tr1_[1] and "235/300 in the locomotives" in tr1_[0] and "F936" not in fl1_ and "low on fuel" in tr2_[1] and "60/300 in the locomotives" in tr2_[1] and "feed coal to F936" in tr2_[1] and rft_.startswith("FED 100 coal") and rt3_["reserva"] == 0 and rt3_["fuel"] == 160 and not tr3_[1] and "low on fuel" in tr4_[1] and "feed coal to F936" in tr4_[1] and not tr5_[1] and "4/6 in the locomotives" in tr5_[0], (tr1_, fl1_.get("F936"), tr2_, rft_, rt3_, tr3_, tr4_, tr5_))
    # trabajo a mano acotado (paga/craft/a_mano), tren comprueba combustible con el resto de materiales y sin_cinta ignora cintas soterradas por un tren
    cl_ = ("coal", "wood", "solid-fuel", "rocket-fuel", "stone", "steel-plate", "iron-plate", "stone-furnace", "steel-furnace", "rail", "locomotive", "cargo-wagon", "steel-chest")
    bak_ = {i: n for i in cl_ if (n := hay().get(i, 0))}; red0_ = W.redes_
    try:
        if bak_: W.mod("cobra", q=bak_)
        W.mod("cobra", q={}, sale={"stone-furnace": 1, "iron-plate": 2000, "coal": 200})
        tk0_ = int(W.L("rcon.print(game.tick)"))
        rc_t = J.ejecuta({"action": "craft", "item": "steel-plate", "count": 100})
        tk1_ = int(W.L("rcon.print(game.tick)"))
        try: W.paga({"steel-chest": 15}); rp_t = ""
        except NoSePuede as e: rp_t = str(e)
        am_t = W.a_mano({"steel-chest": 15, "rail": 200})
        W.mod("cobra", q={}, sale={"stone-furnace": 7})
        try: W.paga({"steel-chest": 15}); ok8_ = True
        except NoSePuede: ok8_ = False
        W.mod("cobra", q={i: n for i in cl_ if (n := hay().get(i, 0))})
        W.redes_ = False; W.F["F935"] = {**base, "clase": "mine", "item": "iron-ore", "por_min": 180, "conectado": ["power"], "sale": {"c": [cx_ - 200, cy_ + 200], "tipo": "transport-belt"}, "caja": [cx_ - 220, cy_ + 197, cx_ - 200, cy_ + 207]}
        rt_f = J.ejecuta({"action": "train", "from": "F935", "near": "base"})
        W.L(S + 'local X,Y=%d,%d for _,e in pairs(s.find_entities_filtered{area={{X-2,Y-2},{X+6,Y+2}}}) do if e.type~="character" then e.destroy() end end s.create_entity{name="underground-belt",position={X+.5,Y+.5},direction=4,type="input",force=f} s.create_entity{name="underground-belt",position={X+3.5,Y+.5},direction=4,type="output",force=f} rcon.print(1)' % (lx, ly))
        W.F["F934"] = {**base, "clase": "mine", "item": "iron-ore", "conectado": ["power"], "caja": caj(-1, -1, 5, 1), "piezas": [["transport-belt", lx + i + .5, ly + .5] for i in range(4)]}
        W.F["F933"] = {**base, "clase": "train", "item": "iron-ore", "conectado": ["power"], "caja": caj(-1, -1, 5, 1), "piezas": [["underground-belt", lx + .5, ly + .5], ["underground-belt", lx + 3.5, ly + .5]], "muro": [["transport-belt", lx + i + .5, ly + .5, 4] for i in range(4)]}
        sc1_ = W.sin_cinta()
        W.L(S + 'local e=s.find_entity("underground-belt",{%s,%s}) if e then e.destroy() end rcon.print(1)' % (lx + .5, ly + .5))
        sc2_ = W.sin_cinta()
    finally:
        W.redes_ = red0_
        for k in ("F933", "F934", "F935"): W.F.pop(k, None)
        W.guarda(); W.L(S + 'local X,Y=%d,%d for _,e in pairs(s.find_entities_filtered{area={{X-2,Y-2},{X+6,Y+2}}}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % (lx, ly))
        if (q_ := {i: n for i in cl_ if (n := hay().get(i, 0))}): W.mod("cobra", q=q_)
        if bak_: W.mod("cobra", q={}, sale=bak_)
    mira("mano y tren: acota trabajo a mano, pide carbón con lo demás y sin_cinta ignora cruces de tren", rc_t.startswith("NOT DONE") and "limit" in rc_t and tk1_ == tk0_ and "ready materials" in rp_t and "1 furnace" in rp_t and "limit" in am_t and ok8_ and rt_f.startswith("NOT DONE") and "not enough materials" in rt_f and "coal" in rt_f and "steel-plate" in rt_f and "F934" not in sc1_ and "F933" not in sc1_ and "F934" not in sc2_ and "F933" in sc2_, (rc_t, tk0_, tk1_, rp_t, am_t, ok8_, rt_f, sc1_, sc2_))
    # defend/repair/status detectan piezas dentro del alcance de un gusano/nido; status nombra triggers con entities; connect cuenta también el tramo de entrada
    f0_ = set(W.F); tp0_ = jugador.TOPE_ESTADO
    try:
        W.L(S + 'local X,Y=%d,%d s.request_to_generate_chunks({X,Y},2) s.force_generate_chunk_requests() for _,e in pairs(s.find_entities_filtered{force="enemy"}) do e.destroy() end for _,e in pairs(s.find_entities_filtered{area={{X-32,Y-36},{X+28,Y+26}}}) do if e.type~="character" then e.destroy() end end local t={} for i=-32,28 do for j=-36,26 do t[#t+1]={name="grass-1",position={X+i,Y+j}} end end s.set_tiles(t) local c=s.find_entities_filtered{name="steel-chest"}[1] c.insert{name="gun-turret",count=8} c.insert{name="firearm-magazine",count=80} c.insert{name="transport-belt",count=120} s.create_entity{name="small-worm-turret",position={X+16,Y+15},force="enemy"} s.create_entity{name="gun-turret",position={X,Y},force=f}.die("enemy") s.create_entity{name="gun-turret",position={X,Y-4},force=f}.insert{name="firearm-magazine",count=10} s.create_entity{name="transport-belt",position={X-20.5,Y-20.5},direction=4,force=f}.die("enemy") s.create_entity{name="transport-belt",position={X-22.5,Y-10.5},direction=4,force=f} s.create_entity{name="transport-belt",position={X+10.5,Y-10.5},direction=4,force=f} f.technologies["oil-processing"].researched=false rcon.print(1)' % (lx, ly)); J.corre(.01)
        W.F["F932"] = {**base, "clase": "defence", "item": "firearm-magazine", "por_min": 2, "conectado": ["power"], "caja": [lx - 1, ly - 5, lx + 1, ly + 1], "piezas": [["gun-turret", lx, ly], ["gun-turret", lx, ly - 4]]}
        W.F["F931"] = {**base, "clase": "mine", "item": "stone", "conectado": ["power"], "caja": [lx - 22, ly - 22, lx - 19, ly - 19], "piezas": [["transport-belt", lx - 20.5, ly - 20.5]]}
        W.F["F929"] = {**base, "clase": "mine", "item": "stone", "conectado": ["power"], "sale": {"c": [lx - 23, ly - 11], "tipo": "transport-belt"}, "caja": [lx - 25, ly - 12, lx - 22, ly - 9], "piezas": [["transport-belt", lx - 22.5, ly - 10.5]]}
        W.F["F930"] = {**base, "clase": "factory", "item": "stone-brick", "conectado": ["power"], "caja": [lx + 10, ly - 13, lx + 14, ly - 9], "entra": [{"c": [lx + 10, ly - 11], "tipo": "transport-belt", "lados": {"1": "stone", "2": "coal"}, "mezcla": None}], "piezas": [["transport-belt", lx + 10.5, ly - 10.5]]}
        W.guarda(); W.caidos(); J._rotas = set(W.caidos())
        rd_w = J.ejecuta({"action": "defend", "factory": "F932", "turrets": 4}); nd_w = [k for k in W.F if k not in f0_ and W.F[k]["clase"] == "defence" and k != "F932"]
        fl_w = J.fallos().get("F932", ""); ins_w = J.ejecuta({"action": "inspect", "item": "F932"})
        jugador.TOPE_ESTADO = 10; st_w = J.estado(); jugador.TOPE_ESTADO = tp0_
        rr_w1 = J.ejecuta({"action": "repair"}); rr_w2 = J.ejecuta({"action": "repair"})
        rc_m = J.ejecuta({"action": "connect", "item": "stone", "to": "F930"})
        m_p = re.search(r"with (\d+) pieces", rc_m); m_g = re.search(r"Paid: (\d+) transport-belt", rc_m)
        tr_m = len((W.F["F930"]["entra"][0].get("tramo") or ()))
    finally:
        jugador.TOPE_ESTADO = tp0_
        for k in list(set(W.F) - f0_):
            if k in W.F: W.desmonta(k)
        W.L(S + 'local X,Y=%d,%d f.technologies["oil-processing"].researched=true for _,e in pairs(s.find_entities_filtered{force="enemy"}) do e.destroy() end for _,e in pairs(s.find_entities_filtered{area={{X-32,Y-36},{X+28,Y+26}}}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % (lx, ly)); W.caidos(); J._rotas = set(W.caidos())
    mira("defensa/reparar/estado: avisa y frena en alcance de gusano, nombra oil-processing y cuadra piezas de connect", rd_w.startswith("NOT DONE") and "enemy nest or worm" in rd_w and "small-worm-turret" in rd_w and not nd_w and "small-worm-turret" in fl_w and "dismantle F932" in fl_w and "small-worm-turret" in ins_w and "small-worm-turret" in st_w and "repair skips it" in st_w and "oil-processing (mine-entity 1 crude-oil)" in st_w and rr_w1.startswith("REPAIRED: F931") and "Still missing: F932" in rr_w1 and "enemy nest or worm" in rr_w1 and rr_w2.startswith("NOT DONE") and "enemy nest or worm" in rr_w2 and tr_m > 0 and m_p and m_g and m_p[1] == m_g[1], (rd_w, nd_w, fl_w, ins_w, st_w[-900:], rr_w1, rr_w2, rc_m, tr_m))
    # seguridad: un nombre preparado para salirse del texto no puede ejecutar nada en el juego
    MALO_ = 'x"]]]=]]==]) game.forces.player.friendly_fire=false --'
    W.L(S + 'f.friendly_fire=true rcon.print(1)'); mz_ = []
    for g_ in range(5): mz_.append(J.ejecuta({"action": "research", "names": ["x]" + "=" * g_ + ']) or {}) do end game.forces.player.friendly_fire=false --']}))
    for a_ in ({"action": "inspect", "item": MALO_}, {"action": "craft", "item": MALO_, "count": 1}, {"action": "power", "factory": MALO_}, {"action": "place_blueprint", "name": MALO_, "near": "base"}, {"action": "radar", "toward": MALO_}, {"action": "connect", "item": MALO_, "to": MALO_}): mz_.append(J.ejecuta(a_))
    mira("seguridad: ningún texto de la IA se ejecuta como orden del juego", W.L(S + 'rcon.print(tostring(f.friendly_fire))') == "true" and all("does not exist" in q for q in mz_[:5]), mz_)
    # POZOS (prueba de aceptación del encargo, escrita por Claude): mine pone bombas de petróleo en los pozos, unidas por tubo, y todo lo demás las entiende
    lxy_ = lx, ly; lx, ly = int(x) - 250, int(y) + 230; W.L(S + 's.request_to_generate_chunks({%d,%d},3) s.force_generate_chunk_requests() f.chart(s,{{%d,%d},{%d,%d}}) rcon.print(1)' % (lx, ly, lx - 60, ly - 60, lx + 60, ly + 60)); J.corre(.05)      # a menos de 450 del centro, que es lo que mira mine
    W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k in ("pumpjack", "pipe", "pipe-to-ground")})
    mira("pozos: el sitio de la prueba está libre y cerca", (lx - W.centro()[0]) ** 2 + (ly - W.centro()[1]) ** 2 < 400 ** 2 and W.L(S + 'rcon.print(s.count_entities_filtered{force=f,area={{%d,%d},{%d,%d}}})' % (lx - 34, ly - 18, lx + 34, ly + 18)) == "0", (lx, ly, W.centro()))
    W.L(S + 'for _,e in pairs(s.find_entities_filtered{type="resource",name="crude-oil"}) do e.destroy() end local X,Y=%d,%d for _,e in pairs(s.find_entities_filtered{area={{X-34,Y-18},{X+34,Y+18}}}) do if e.type~="character" then e.destroy() end end local t={} for i=-34,34 do for j=-18,18 do t[#t+1]={name="grass-1",position={X+i,Y+j}} end end s.set_tiles(t) local c=s.find_entities_filtered{name="steel-chest"}[1] for k,v in pairs{pumpjack=5,pipe=150,["pipe-to-ground"]=20,["medium-electric-pole"]=30,["small-electric-pole"]=30} do c.insert{name=k,count=v} end for _,q in pairs{{0,0,300000},{9,3,600000},{-8,7,150000}} do s.create_entity{name="crude-oil",position={X+q[1]+.5,Y+q[2]+.5},amount=q[3]} end for i=-3,3 do s.create_entity{name="stone-wall",position={X+4.5,Y+i+.5},force=f} end s.create_entity{name="electric-energy-interface",position={X-15,Y-9},force=f} s.create_entity{name="medium-electric-pole",position={X-12.5,Y-7.5},force=f} s.create_entity{name="solar-panel",position={X-14.5,Y-5.5},force=f} s.create_entity{name="pipe",position={X+22.5,Y+.5},force=f} rcon.print(1)' % (lx, ly))
    bo_ = 1 + float(W.L(S + "rcon.print(f.mining_drill_productivity_bonus)"))
    def pozos_(): return [k for k, f in W.F.items() if f["item"] == "crude-oil" and any(p[0] == "pumpjack" for p in f["piezas"])]
    def bombas_(): return W.J(S + 'local o={} for _,e in pairs(s.find_entities_filtered{name="pumpjack",force=f}) do o[#o+1]={math.floor(e.position.x),math.floor(e.position.y),e.status==defines.entity_status.working or e.status==defines.entity_status.waiting_for_space_in_destination,e.get_fluid_box_pipe_connections(1)[1].target and 1 or 0,e.direction} end table.sort(o,function(a,b) return a[1]<b[1] end) rcon.print(helpers.table_to_json(o))') or []
    W.L(S + 'f.recipes["pumpjack"].enabled=false s.find_entities_filtered{name="steel-chest"}[1].remove_item{name="pumpjack",count=5} rcon.print(1)'); J.C.refresca()
    po0_ = J.ejecuta({"action": "mine", "item": "crude-oil", "per_min": 900}); mira("pozos: sin la bomba investigada lo dice y no pone nada", po0_.startswith("NOT DONE") and "pumpjack is not researched" in po0_ and not pozos_(), po0_)
    W.L(S + 'f.recipes["pumpjack"].enabled=true s.find_entities_filtered{name="steel-chest"}[1].insert{name="pumpjack",count=5} s.create_entity{name="biter-spawner",position={%d,%d},force="enemy"} rcon.print(1)' % (lx + 9, ly - 12)); J.C.refresca()
    po1_ = J.ejecuta({"action": "mine", "item": "crude-oil", "per_min": 900}); mira("pozos: junto a un nido no se ponen, y lo dice", po1_.startswith("NOT DONE") and "enemy nest" in po1_ and not pozos_(), po1_)
    W.L(S + 'for _,e in pairs(s.find_entities_filtered{force="enemy"}) do e.destroy() end rcon.print(1)')
    st1_ = J.estado(); mira("pozos: el estado dice que mine los pone", "3 wells" in st1_ and "no tool places pumpjacks" not in st1_, st1_[-1500:])
    po2_ = J.ejecuta({"action": "mine", "item": "crude-oil", "per_min": 900}); k2_ = pozos_(); b2_ = bombas_()
    mira("pozos: para 900/min basta el mejor pozo", po2_.startswith("PLACED") and len(k2_) == 1 and [q[:2] for q in b2_] == [[lx + 9, ly + 3]] and abs(W.F[k2_[0]]["por_min"] - 1200 * bo_) <= 12 and "belt" not in po2_, (po2_, b2_))
    po3_ = J.ejecuta({"action": "mine", "item": "crude-oil", "per_min": 50000}); k3_ = [k for k in pozos_() if k not in k2_]; b3_ = bombas_()
    mira("pozos: pide más y pone los dos que quedan, y dice que no llega", po3_.startswith("PLACED") and len(k3_) == 1 and len(b3_) == 3 and abs(W.F[k3_[0]]["por_min"] - 900 * bo_) <= 12 and "fewer" in po3_, (po3_, b3_))
    if k2_ and k3_:
        a_, b_ = k2_[0], k3_[0]; po4_ = J.ejecuta({"action": "mine", "item": "crude-oil", "per_min": 100}); mira("pozos: sin pozos libres no pone nada", po4_.startswith("NOT DONE") and len(bombas_()) == 3, po4_)
        fa_ = J.fallos(); mira("pozos: sin luz es un problema", "power" in fa_.get(a_, "") and "power" in fa_.get(b_, ""), fa_)
        W.F["F943"] = {**base, "clase": "factory", "item": "petroleum-gas", "conectado": ["power"], "fluidos": [{"c": [lx + 22, ly], "fluido": "crude-oil"}], "caja": caj(20, -2, 25, 3), "piezas": [["pipe", lx + 22.5, ly + .5]]}; W.guarda()
        pc_ = J.ejecuta({"action": "connect", "item": "crude-oil", "to": "F943"}); mira("pozos: connect tiende el tubo aunque aún no haya salido petróleo", pc_.startswith("CONNECTED"), pc_)
        pl_ = [J.ejecuta({"action": "power", "factory": k}) for k in (a_, b_)]; J.corre(1); b4_ = bombas_(); mira("pozos: con luz bombean los tres", all(p.startswith("CONNECTED") for p in pl_) and len(b4_) == 3 and all(q[2] for q in b4_), (pl_, b4_))
        cr_ = W.J(S + 'local e=s.find_entities_filtered{name="pipe",position={%d+.5,%d+.5},radius=.3}[1] local x=e and e.get_fluid(1) rcon.print(helpers.table_to_json{x and x.name or "",x and x.amount or 0})' % (lx + 22, ly)); mira("pozos: el petróleo llega a la fábrica", cr_[0] == "crude-oil" and cr_[1] > 0, cr_)
        seg_ = W.J(S + 'local o={} for _,p in pairs(helpers.json_to_table([=[%s]=])) do local e=s.find_entities_filtered{name="pipe",position={p[2],p[3]},radius=.3}[1] if e then o[tostring(e.get_fluid_segment_id(1))]=true end end local n=0 for _ in pairs(o) do n=n+1 end rcon.print(helpers.table_to_json{n})' % json.dumps([p for p in W.F[b_]["piezas"] if p[0] == "pipe"])); mira("pozos: las bombas de un grupo comparten tubería", seg_ == [1] and all(q[3] for q in b4_), (seg_, b4_))
        in_ = J.ejecuta({"action": "inspect", "item": b_}); st2_ = J.estado(); mira("pozos: inspect y status los describen bien", "pumpjack" in in_ and "belt" not in in_ and "PROBLEM" not in in_ and "wells around" not in next((q for q in st2_.splitlines() if q.startswith("Other free resources")), "") and a_ not in J.fallos() and b_ not in J.fallos(), (in_, J.fallos()))
        d0_ = [q[:2] + q[4:] for q in b4_]; W.L(S + 's.find_entities_filtered{name="pumpjack",position={%d+.5,%d+.5},radius=1}[1].die("enemy") rcon.print(1)' % (lx, ly)); J.corre(.05); fr_ = J.fallos().get(b_, ""); rr_ = J.ejecuta({"action": "repair"}); J.corre(.5); b5_ = bombas_()
        mira("pozos: una bomba destruida se avisa y se repara igual que estaba", "pumpjack" in fr_ and [q[:2] + q[4:] for q in b5_] == d0_ and all(q[2] for q in b5_), (fr_, rr_, b5_))
        h0_ = hay().get("pumpjack", 0); rd_ = J.ejecuta({"action": "dismantle", "factory": b_}); mira("pozos: desmontar los devuelve", len(bombas_()) == 1 and hay().get("pumpjack", 0) == h0_ + 2 and b_ not in W.F, (rd_, h0_, hay().get("pumpjack", 0)))
        st3_ = J.estado(); mira("pozos: los que quedan libres vuelven a salir en el estado", "2 wells" in st3_, [q for q in st3_.splitlines() if "wells" in q])
    for k in pozos_(): W.desmonta(k)
    W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k in ("pumpjack", "pipe", "pipe-to-ground")})
    W.F.pop("F943", None); W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities_filtered{area={{%d-34,%d-18},{%d+34,%d+18}}}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % (lx, ly, lx, ly))
    lx, ly = lxy_
    # TUBERIAS (prueba de aceptación del encargo, escrita por Claude): connect tiende tuberías más largas que el límite del juego, con bombas y luz
    lxy_ = lx, ly; lx, ly = int(x) - 200, int(y) + 700
    W.L(S + 'local X,Y=%d,%d for i=-1,24 do s.request_to_generate_chunks({X+i*32,Y},2) end s.force_generate_chunk_requests() f.chart(s,{{X-60,Y-70},{X+780,Y+70}}) for _,e in pairs(s.find_entities_filtered{force="enemy",area={{X-120,Y-120},{X+840,Y+120}}}) do e.destroy() end for v=1,2 do for _,e in pairs(s.find_entities{{X-50,Y-24},{X+770,Y+24}}) do if e.valid and e.type~="character" then e.destroy() end end local t={} for i=-50,770 do for j=-24,24 do t[#t+1]={name="grass-1",position={X+i,Y+j}} end end s.set_tiles(t) end local c0=s.find_entities_filtered{name="steel-chest"}[1] local c=s.create_entity{name="steel-chest",position=s.find_non_colliding_position("steel-chest",c0.position,30,1),force=f} for k,n in pairs{pump=6,pipe=1800,["pipe-to-ground"]=300,["medium-electric-pole"]=250} do c.insert{name=k,count=n} end for j=-6,6 do s.create_entity{name="stone-wall",position={X+290.5,Y+j+.5},force=f} end local q=s.create_entity{name="infinity-pipe",position={X-.5,Y+.5},force=f} q.set_infinity_pipe_filter{name="crude-oil",percentage=1} s.create_entity{name="pipe",position={X+.5,Y+.5},force=f} s.create_entity{name="pipe",position={X+700.5,Y+.5},force=f} s.create_entity{name="storage-tank",position={X+702.5,Y+1.5},force=f} s.create_entity{name="electric-energy-interface",position={X+702,Y-8},force=f} s.create_entity{name="solar-panel",position={X+702.5,Y-12.5},force=f} s.create_entity{name="medium-electric-pole",position={X+699.5,Y-8.5},force=f} s.create_entity{name="medium-electric-pole",position={X+699.5,Y-3.5},force=f} s.create_entity{name="chemical-plant",position={X+702.5,Y-3.5},force=f} rcon.print(1)' % (lx, ly))
    W.F["F971"] = {**base, "clase": "mine", "item": "crude-oil", "por_min": 600, "conectado": [], "sale": {"c": [lx, ly], "tipo": "pipe"}, "caja": [lx - 2, ly - 2, lx + 2, ly + 2], "piezas": [["pipe", lx + .5, ly + .5]]}
    W.F["F972"] = {**base, "clase": "factory", "item": "petroleum-gas", "conectado": ["power"], "fluidos": [{"c": [lx + 700, ly], "fluido": "crude-oil"}], "caja": [lx + 698, ly - 6, lx + 706, ly + 5], "piezas": [["pipe", lx + 700.5, ly + .5], ["storage-tank", lx + 702.5, ly + 1.5], ["chemical-plant", lx + 702.5, ly - 3.5], ["medium-electric-pole", lx + 699.5, ly - 3.5]]}; W.guarda(); J.corre(.1)
    zona_ = "area={{%d,%d},{%d,%d}}" % (lx - 40, ly - 80, lx + 760, ly + 80)
    def bombeo_(): return W.J(S + 'local o={} for _,e in pairs(s.find_entities_filtered{name="pump",' + zona_ + '}) do o[#o+1]={e.position.x,e.position.y,e.direction,e.status~=defines.entity_status.no_power and e.is_connected_to_electric_network()} end table.sort(o,function(a,b) return a[1]<b[1] end) rcon.print(helpers.table_to_json(o))') or []
    def tanque_(c): z = W.J(S + 'local e=s.find_entities_filtered{name="storage-tank",position={%d+2.5,%d+1.5},radius=1}[1] local z=e and e.get_fluid(1) rcon.print(helpers.table_to_json{z and z.amount or 0})' % c); return z[0]
    def largo_(): return float(W.L(S + 'local m=0 for _,e in pairs(s.find_entities_filtered{name={"pipe","pipe-to-ground"},' + zona_ + '}) do local b=e.get_fluid_segment_extent_bounding_box(1) if b then m=math.max(m,b.right_bottom.x-b.left_top.x,b.right_bottom.y-b.left_top.y) end end rcon.print(m)'))
    def tubos_(): return int(W.L(S + 'rcon.print(s.count_entities_filtered{name={"pipe","pipe-to-ground","pump"},' + zona_ + '})'))
    n0_ = tubos_(); W.L(S + 'f.recipes["pump"].enabled=false s.find_entities_filtered{name="steel-chest"}[1].remove_item{name="pump",count=6} rcon.print(1)'); W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k == "pump"}); J.C.refresca()
    tu0_ = J.ejecuta({"action": "connect", "item": "crude-oil", "to": "F972"}); mira("tuberías: sin la bomba investigada lo dice y no pone nada", tu0_.startswith("NOT DONE") and "pump" in tu0_ and "fluid-handling" in tu0_ and tubos_() == n0_, tu0_)
    W.L(S + 'f.recipes["pump"].enabled=true s.find_entities_filtered{name="steel-chest"}[1].insert{name="pump",count=6} rcon.print(1)'); J.C.refresca(); p0_ = hay().get("pump", 0)
    tu1_ = J.ejecuta({"action": "connect", "item": "crude-oil", "to": "F972"}); J.corre(.05); bo1_ = bombeo_()
    mira("tuberías: 700 casillas con dos bombas, que miran a la fábrica", tu1_.startswith("CONNECTED") and "2 pumps" in tu1_ and [q[2] for q in bo1_] == [4, 4] and hay().get("pump", 0) == p0_ - 2, (tu1_, bo1_))
    mira("tuberías: ningún tramo pasa de 300", len(bo1_) == 2 and 0 < largo_() <= 302, largo_())
    mira("tuberías: connect les da luz si la fábrica ya la tenía", len(bo1_) == 2 and all(q[3] for q in bo1_), bo1_)
    J.corre(1.5); mira("tuberías: el petróleo llega al otro lado", tanque_((lx + 700, ly)) > 1000 and "pump" not in J.fallos().get("F972", ""), (tanque_((lx + 700, ly)), J.fallos().get("F972")))
    if len(bo1_) == 2:
        W.L(S + 's.find_entities_filtered{name="pump",' + zona_ + '}[1].die("enemy") rcon.print(1)'); J.corre(.05); fb_ = J.fallos().get("F972", ""); rb_ = J.ejecuta({"action": "repair"}); J.corre(.1); bo2_ = bombeo_()
        mira("tuberías: una bomba rota se avisa y se repara igual que estaba", "pump" in fb_ and bo2_ == bo1_, (fb_, rb_, bo2_))
        W.L(S + 'for _,e in pairs(s.find_entities_filtered{type="electric-pole",position={%s,%s},radius=6}) do e.destroy() end rcon.print(1)' % tuple(bo1_[0][:2])); J.corre(.05); fl_ = J.fallos().get("F972", ""); pw_ = J.ejecuta({"action": "power", "factory": "F972"}); J.corre(.05)
        mira("tuberías: una bomba sin luz se avisa, y power lo arregla", ("power" in fl_ or "electric" in fl_) and all(q[3] for q in bombeo_()), (fl_, pw_, bombeo_()))
    W.L(S + 's.create_entity{name="pipe",position={%d+650.5,%d+15.5},force=f} s.create_entity{name="storage-tank",position={%d+652.5,%d+16.5},force=f} rcon.print(1)' % (lx, ly, lx, ly))
    W.F["F973"] = {**base, "clase": "factory", "item": "petroleum-gas", "conectado": [], "fluidos": [{"c": [lx + 650, ly + 15], "fluido": "crude-oil"}], "caja": [lx + 648, ly + 13, lx + 656, ly + 20], "piezas": [["pipe", lx + 650.5, ly + 15.5], ["storage-tank", lx + 652.5, ly + 16.5]]}; W.guarda()
    tu2_ = J.ejecuta({"action": "connect", "item": "crude-oil", "to": "F973"}); J.corre(.5); mira("tuberías: otra fábrica al lado se une a la misma línea sin más bombas", tu2_.startswith("CONNECTED") and "pumps" not in tu2_ and len(bombeo_()) == 2 and tanque_((lx + 650, ly + 15)) > 100 and largo_() <= 302, (tu2_, len(bombeo_()), tanque_((lx + 650, ly + 15))))
    p1_ = hay().get("pump", 0); J.ejecuta({"action": "dismantle", "factory": "F973"}); td_ = J.ejecuta({"action": "dismantle", "factory": "F972"}); mira("tuberías: desmontar devuelve las bombas", td_.startswith("DISMANTLED") and not bombeo_() and hay().get("pump", 0) == p1_ + 2, (td_, p1_, hay().get("pump", 0)))
    for k in ("F971", "F972", "F973"): W.F.pop(k, None)
    W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities_filtered{' + zona_ + '}) do if e.valid and e.type~="character" then e.destroy() end end rcon.print(1)')
    W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k in ("pump", "pipe", "pipe-to-ground", "storage-tank")}); lx, ly = lxy_
    # tuberías largas: tramos rectos de pipe, obstáculo en el corte, sin sitio recto y descripción de connect
    from factorio_ia.unir import Plano as _Pl
    from factorio_ia.acciones import ACCIONES as _AC
    _p1 = _Pl(); _p1.limites = (-5, -5, 420, 5); _t1 = [((i, 0), (i + 1, 0), None) for i in range(400)]
    _e1, _nb1 = W._corta_tubo(_p1, _t1, "crude-oil", set(), {}, (0, 0, 1, 1), (400, 0, 401, 1), 320)
    _p2 = _Pl(); _p2.limites = (-5, -5, 420, 5); _ll2 = {(i, 0) for i in range(1, 400)}
    try: W._corta_tubo(_p2, _t1, "crude-oil", _ll2, {}, (0, 0, 1, 1), (400, 0, 401, 1), 320); _mal2 = ""
    except NoSePuede as _e: _mal2 = str(_e)
    mira("tuberías: corta tramo recto de pipe, rechaza si no hay sitio y connect menciona bombas", _nb1 == 1 and any(e["name"] == "pump" and e["dir"] == 4 for e in _e1) and "pump" in _mal2 and "pump" in _AC["connect"][1] and jugador.Partida.ritmo_mina({"por_min": 600, "sale": {"tipo": "pipe"}, "piezas": [["pumpjack", 0, 0], ["pump", 5, 0]]}, {"pumpjack": {"n": 1, "otros": {}}}) == 600, (_nb1, _mal2))
    # REFUERZO (caso que encontró Dot en el código): unir un segundo campo cuenta la red entera que queda, no solo la rama nueva
    lxy_ = lx, ly; lx, ly = int(x) - 200, int(y) + 700
    for fin_, bombas_n in ((310, 0), (350, 1)):
        W.L(S + 'local X,Y=%d,%d for i=-1,13 do s.request_to_generate_chunks({X+i*32,Y},1) end s.force_generate_chunk_requests() f.chart(s,{{X-60,Y-40},{X+420,Y+40}}) for _,e in pairs(s.find_entities_filtered{force="enemy",area={{X-120,Y-120},{X+480,Y+120}}}) do e.destroy() end for v=1,2 do for _,e in pairs(s.find_entities{{X-20,Y-20},{X+390,Y+20}}) do if e.valid and e.type~="character" then e.destroy() end end local t={} for i=-20,390 do for j=-20,20 do t[#t+1]={name="grass-1",position={X+i,Y+j}} end end s.set_tiles(t) end local c0=s.find_entities_filtered{name="steel-chest"}[1] local c=s.create_entity{name="steel-chest",position=s.find_non_colliding_position("steel-chest",c0.position,30,1),force=f} for k,n in pairs{pump=3,pipe=400,["pipe-to-ground"]=100,["medium-electric-pole"]=50} do c.insert{name=k,count=n} end for i=0,280 do s.create_entity{name="pipe",position={X+i+.5,Y+.5},force=f} end for i=290,%d do s.create_entity{name="pipe",position={X+i+.5,Y+.5},force=f} end local q=s.create_entity{name="infinity-pipe",position={X-.5,Y+.5},force=f} q.set_infinity_pipe_filter{name="crude-oil",percentage=1} s.create_entity{name="storage-tank",position={X+278.5,Y+2.5},force=f} s.create_entity{name="chemical-plant",position={X+278.5,Y-3.5},force=f} s.create_entity{name="electric-energy-interface",position={X+278,Y-12},force=f} s.create_entity{name="solar-panel",position={X+278.5,Y-15.5},force=f} s.create_entity{name="medium-electric-pole",position={X+275.5,Y-8.5},force=f} s.create_entity{name="medium-electric-pole",position={X+275.5,Y-3.5},force=f} rcon.print(1)' % (lx, ly, fin_))
        W.F["F981"] = {**base, "clase": "mine", "item": "crude-oil", "por_min": 600, "destino": "F982", "conectado": [], "sale": {"c": [lx, ly], "tipo": "pipe"}, "caja": [lx - 2, ly - 2, lx + 2, ly + 2], "piezas": [["pipe", lx + .5, ly + .5]]}
        W.F["F982"] = {**base, "clase": "factory", "item": "petroleum-gas", "conectado": ["power", "crude-oil"], "fluidos": [{"c": [lx + 280, ly], "fluido": "crude-oil", "puesto": True}], "caja": [lx + 274, ly - 6, lx + 282, ly + 5], "piezas": [["pipe", lx + i + .5, ly + .5] for i in range(1, 281)] + [["chemical-plant", lx + 278.5, ly - 3.5], ["medium-electric-pole", lx + 275.5, ly - 3.5]]}
        W.F["F983"] = {**base, "clase": "mine", "item": "crude-oil", "por_min": 600, "conectado": [], "sale": {"c": [lx + 290, ly], "tipo": "pipe"}, "caja": [lx + 289, ly - 2, lx + fin_ + 2, ly + 2], "piezas": [["pipe", lx + i + .5, ly + .5] for i in range(290, fin_ + 1)]}; W.guarda(); J.corre(.1)
        red_ = lambda: W.J(S + 'local m,mal,n=0,0,0 for _,e in pairs(s.find_entities_filtered{name={"pipe","pipe-to-ground"},area={{%d,%d},{%d,%d}}}) do n=n+1 local b=e.get_fluid_segment_extent_bounding_box(1) if b then m=math.max(m,b.right_bottom.x-b.left_top.x) end if e.status==defines.entity_status.pipeline_overextended then mal=mal+1 end end local t=s.find_entities_filtered{name="storage-tank",position={%d+278.5,%d+2.5},radius=1}[1] local st="" for a,b in pairs(defines.entity_status) do if t and t.status==b then st=a end end rcon.print(helpers.table_to_json{largo=m,cortados=mal,tubos=n,bombas=s.count_entities_filtered{name="pump",area={{%d,%d},{%d,%d}}},tanque=st})' % (lx - 10, ly - 18, lx + 385, ly + 18, lx, ly, lx - 10, ly - 18, lx + 385, ly + 18))
        an_ = red_(); re_ = J.ejecuta({"action": "connect", "item": "crude-oil", "to": "F982"}); J.corre(.1); de_ = red_()
        mira(f"refuerzo: un segundo campo hasta {fin_} se une sin cortar la red", re_.startswith("CONNECTED") and de_["bombas"] == bombas_n and de_["largo"] <= 322 and not de_["cortados"] and de_["tanque"] != "pipeline_overextended" and W.F["F983"].get("destino") == "F982", (re_, an_, de_))
        if bombas_n:      # un tercer pozo, pasada la bomba: se une a lo que tiene al lado, sin volver hasta la entrada
            W.F["F984"] = {**base, "clase": "mine", "item": "crude-oil", "por_min": 600, "conectado": [], "sale": {"c": [lx + fin_ + 8, ly], "tipo": "pipe"}, "caja": [lx + fin_ + 7, ly - 2, lx + fin_ + 11, ly + 2], "piezas": [["pipe", lx + fin_ + 8.5, ly + .5]]}
            W.L(S + 'rcon.print(s.create_entity{name="pipe",position={%d.5,%d.5},force=f} and 1 or 0)' % (lx + fin_ + 8, ly)); W.guarda(); J.corre(.1)
            re_ = J.ejecuta({"action": "connect", "item": "crude-oil", "to": "F982"}); J.corre(.1); d3_ = red_()
            mira("refuerzo: un pozo al otro lado de la bomba se une al tubo de al lado", re_.startswith("CONNECTED") and d3_["bombas"] == de_["bombas"] and 0 < d3_["tubos"] - de_["tubos"] <= 15 and not d3_["cortados"] and W.F["F984"].get("destino") == "F982", (re_, de_, d3_)); W.F.pop("F984", None)
            mira("red larga: con la red bien no avisa", "F982" not in W.tubos_largos(), W.tubos_largos())
            W.L(S + 'for _,e in pairs(s.find_entities_filtered{name="pump",area={{%d,%d},{%d,%d}}}) do local p,d=e.position,e.direction e.destroy() local h=(d==4 or d==12) for q=-1,1,2 do s.create_entity{name="pipe",position={p.x+(h and q*.5 or 0),p.y+(h and 0 or q*.5)},force=f} end end rcon.print(1)' % (lx - 10, ly - 18, lx + 385, ly + 18)); J.corre(.1)
            mira("red larga: si pasa del límite, dice cuál y qué hacer", "over the game's limit" in W.tubos_largos().get("F982", "") and "dismantle F983" in W.tubos_largos().get("F982", ""), W.tubos_largos())
            rl_ = J.ejecuta({"action": "repair"}); J.corre(.1); d4_ = red_()
            mira("red larga: reparar le mete una bomba y vuelve a correr", "1 pump at" in rl_ and d4_["bombas"] == 1 and d4_["largo"] <= 322 and not d4_["cortados"] and not W.tubos_largos(), (rl_, d4_, W.tubos_largos()))
        for k in ("F981", "F982", "F983"): W.F.pop(k, None)
        W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end rcon.print(1)' % (lx - 20, ly - 20, lx + 390, ly + 20))
    W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k in ("pump", "pipe", "pipe-to-ground", "storage-tank")}); lx, ly = lxy_
    # ACANTILADOS: su caja viene sin girar; el mapa tiene que cerrar justo lo que cierra el juego
    ax_, ay_ = int(x) - 200, int(y) + 780
    W.L(S + 'local X,Y=%d,%d for i=-1,3 do s.request_to_generate_chunks({X+i*32,Y},1) end s.force_generate_chunk_requests() for _,e in pairs(s.find_entities{{X-12,Y-12},{X+72,Y+12}}) do if e.valid and e.type~="character" then e.destroy() end end local t={} for i=-12,72 do for j=-12,12 do t[#t+1]={name="grass-1",position={X+i,Y+j}} end end s.set_tiles(t) for _,e in pairs(s.find_entities{{X-12,Y-12},{X+72,Y+12}}) do if e.valid and e.type~="character" then e.destroy() end end for i,o in pairs{"none-to-south","east-to-south","north-to-west","north-to-south","west-to-east"} do s.create_entity{name="cliff",position={X+(i-1)*14,Y},cliff_orientation=o} end rcon.print(1)' % (ax_, ay_))
    M_ = W.mapa((ax_ - 8, ay_ - 8, ax_ + 66, ay_ + 8))
    no_ = W.J(S + 'local o={} for i=-8,66 do for j=-8,8 do if not s.can_place_entity{name="transport-belt",position={%d+i+.5,%d+j+.5},force=f,build_check_type=defines.build_check_type.manual} then o[#o+1]={%d+i,%d+j} end end end rcon.print(helpers.table_to_json(o))' % (ax_, ay_, ax_, ay_))
    fal_ = [q for q in no_ if tuple(q) not in M_.lleno]
    mira("acantilados: el mapa no da por libre ninguna casilla que el juego rechace", len(no_) > 15 and not fal_, (len(no_), fal_[:10]))
    W.L(S + 'for _,e in pairs(s.find_entities_filtered{type="cliff",area={{%d,%d},{%d,%d}}}) do e.destroy() end rcon.print(1)' % (ax_ - 12, ay_ - 12, ax_ + 72, ay_ + 12))
    # REFUERZO 2 (segundo caso de Dot): una red que ya mide casi el máximo también admite otro campo, con la bomba en el hueco que queda
    lxy_ = lx, ly; lx, ly = int(x) - 200, int(y) + 700
    for fin_, bombas_n in ((309, 1), (20, 1)):
        W.L(S + 'local X,Y=%d,%d for i=-1,13 do s.request_to_generate_chunks({X+i*32,Y},1) end s.force_generate_chunk_requests() f.chart(s,{{X-60,Y-40},{X+420,Y+40}}) for _,e in pairs(s.find_entities_filtered{force="enemy",area={{X-120,Y-120},{X+480,Y+120}}}) do e.destroy() end for v=1,2 do for _,e in pairs(s.find_entities{{X-20,Y-20},{X+390,Y+20}}) do if e.valid and e.type~="character" then e.destroy() end end local t={} for i=-20,390 do for j=-20,20 do t[#t+1]={name="grass-1",position={X+i,Y+j}} end end s.set_tiles(t) end local c0=s.find_entities_filtered{name="steel-chest"}[1] local c=s.create_entity{name="steel-chest",position=s.find_non_colliding_position("steel-chest",c0.position,30,1),force=f} for k,n in pairs{pump=3,pipe=400,["pipe-to-ground"]=100,["medium-electric-pole"]=50} do c.insert{name=k,count=n} end for i=0,%d do s.create_entity{name="pipe",position={X+i+.5,Y+.5},force=f} end for i=330,350 do s.create_entity{name="pipe",position={X+i+.5,Y+.5},force=f} end local q=s.create_entity{name="infinity-pipe",position={X-.5,Y+.5},force=f} q.set_infinity_pipe_filter{name="crude-oil",percentage=1} s.create_entity{name="storage-tank",position={X+278.5,Y+2.5},force=f} s.create_entity{name="chemical-plant",position={X+278.5,Y-3.5},force=f} s.create_entity{name="electric-energy-interface",position={X+278,Y-12},force=f} s.create_entity{name="solar-panel",position={X+278.5,Y-15.5},force=f} s.create_entity{name="medium-electric-pole",position={X+275.5,Y-8.5},force=f} s.create_entity{name="medium-electric-pole",position={X+275.5,Y-3.5},force=f} rcon.print(1)' % (lx, ly, fin_))
        W.F["F981"] = {**base, "clase": "mine", "item": "crude-oil", "por_min": 600, "destino": "F982", "conectado": [], "sale": {"c": [lx, ly], "tipo": "pipe"}, "caja": [lx - 2, ly - 2, lx + 2, ly + 2], "piezas": [["pipe", lx + .5, ly + .5]]}
        W.F["F982"] = {**base, "clase": "factory", "item": "petroleum-gas", "conectado": ["power", "crude-oil"], "fluidos": [{"c": [lx + fin_, ly], "fluido": "crude-oil", "puesto": True}], "caja": [lx + 274, ly - 6, lx + 282, ly + 5], "piezas": [["pipe", lx + i + .5, ly + .5] for i in range(1, fin_ + 1)] + [["chemical-plant", lx + 278.5, ly - 3.5], ["medium-electric-pole", lx + 275.5, ly - 3.5]]}
        W.F["F983"] = {**base, "clase": "mine", "item": "crude-oil", "por_min": 600, "conectado": [], "sale": {"c": [lx + 330, ly], "tipo": "pipe"}, "caja": [lx + 329, ly - 2, lx + 352, ly + 2], "piezas": [["pipe", lx + i + .5, ly + .5] for i in range(330, 351)]}; W.guarda(); J.corre(.1)
        red_ = lambda: W.J(S + 'local m,mal,n=0,0,0 for _,e in pairs(s.find_entities_filtered{name={"pipe","pipe-to-ground"},area={{%d,%d},{%d,%d}}}) do n=n+1 local b=e.get_fluid_segment_extent_bounding_box(1) if b then m=math.max(m,b.right_bottom.x-b.left_top.x) end if e.status==defines.entity_status.pipeline_overextended then mal=mal+1 end end local t=s.find_entities_filtered{name="storage-tank",position={%d+278.5,%d+2.5},radius=1}[1] local st="" for a,b in pairs(defines.entity_status) do if t and t.status==b then st=a end end rcon.print(helpers.table_to_json{largo=m,cortados=mal,tubos=n,bombas=s.count_entities_filtered{name="pump",area={{%d,%d},{%d,%d}}},tanque=st})' % (lx - 10, ly - 18, lx + 385, ly + 18, lx, ly, lx - 10, ly - 18, lx + 385, ly + 18))
        an_ = red_(); re_ = J.ejecuta({"action": "connect", "item": "crude-oil", "to": "F982"}); J.corre(.1); de_ = red_()
        mira(f"refuerzo: una red de {fin_ + 1} casillas admite otro campo a 330, con una bomba y sin cortarse", re_.startswith("CONNECTED") and de_["bombas"] == bombas_n and de_["largo"] <= 322 and not de_["cortados"] and de_["tanque"] != "pipeline_overextended" and W.F["F983"].get("destino") == "F982", (re_, an_, de_))
        for k in ("F981", "F982", "F983"): W.F.pop(k, None)
        W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end rcon.print(1)' % (lx - 20, ly - 20, lx + 390, ly + 20))
    W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k in ("pump", "pipe", "pipe-to-ground", "storage-tank")}); lx, ly = lxy_
    # LEJOS (prueba de aceptación del encargo, escrita por Claude): las vetas conocidas a más de 450 casillas también se ven, se minan y reciben luz
    lxy_ = lx, ly; cx_, cy_ = (int(v) for v in W.centro()); lx, ly = cx_ + 600, cy_
    guarda_ = W.J(S + 'local o={} for _,e in pairs(s.find_entities_filtered{type="resource",name="coal"}) do o[#o+1]={e.position.x,e.position.y,e.amount} e.destroy() end rcon.print(helpers.table_to_json(o))')
    W.L(S + 'local X,Y=%d,%d for i=-14,2 do s.request_to_generate_chunks({X+i*32,Y},2) end s.force_generate_chunk_requests() f.chart(s,{{X-460,Y-70},{X+70,Y+70}}) for v=1,2 do for _,e in pairs(s.find_entities_filtered{area={{X-440,Y-60},{X+60,Y+60}}}) do if e.valid and e.type~="character" and (e.force.name~="player") then e.destroy() end end local t={} for i=-440,60 do for j=-60,60 do t[#t+1]={name="grass-1",position={X+i,Y+j}} end end s.set_tiles(t) end for i=-14,14 do for j=-10,10 do s.create_entity{name="coal",position={X+i+.5,Y+j+.5},amount=5000} end end s.create_entity{name="electric-energy-interface",position={X-400,Y},force=f} s.create_entity{name="solar-panel",position={X-400.5,Y-4.5},force=f} s.create_entity{name="medium-electric-pole",position={X-397.5,Y-2.5},force=f} local c0=s.find_entities_filtered{name="steel-chest"}[1] local c=s.create_entity{name="steel-chest",position=s.find_non_colliding_position("steel-chest",c0.position,30,1),force=f} for k,n in pairs{["electric-mining-drill"]=40,["transport-belt"]=300,["medium-electric-pole"]=150,["small-electric-pole"]=50,["underground-belt"]=40} do c.insert{name=k,count=n} end rcon.print(1)' % (lx, ly)); J.corre(.02)
    ev_ = " ".join(l for l in J.estado().splitlines() if "ore patches" in l); mira("lejos: el estado enseña la veta de carbón a 600 casillas, con su distancia", "coal" in ev_ and re.search(r"coal[^;]*\b(59\d|60\d) tiles away", ev_) is not None and "within 450 tiles" not in ev_, ev_[:600])
    antes_ = set(W.F); r = J.ejecuta({"action": "mine", "item": "coal", "per_min": 120}); nl_ = next(iter(set(W.F) - antes_), None); J.corre(.02)
    mira("lejos: sin nada cerca, mine usa la veta lejana y dice a qué distancia está", r.startswith("PLACED") and nl_ is not None and abs(W.F[nl_]["caja"][0] - lx) < 40 and re.search(r"\b(5[5-9]\d|6[0-4]\d) tiles", r) is not None, r)
    r2_ = J.ejecuta({"action": "power", "factory": nl_}) if nl_ else "sin mina"; J.corre(.3)
    mira("lejos: power le lleva la luz aunque la red esté a unas 400 casillas", r2_.startswith("CONNECTED") and "power" in W.F[nl_]["conectado"] and not W.sin_luz(nl_), r2_)
    # con una veta cerca de la base se usa esa, como siempre
    X0_, Y0_ = W.J(S + 'local q=s.find_non_colliding_position("rocket-silo",{%d,%d},120,4) rcon.print(helpers.table_to_json{math.floor(q.x),math.floor(q.y)})' % (cx_ + 90, cy_ - 90))
    W.L(S + 'local X,Y=%d,%d for _,e in pairs(s.find_entities_filtered{area={{X-9,Y-9},{X+9,Y+9}},type={"tree","simple-entity","cliff","resource"}}) do e.destroy() end local t={} for i=-9,9 do for j=-9,9 do t[#t+1]={name="grass-1",position={X+i,Y+j}} end end s.set_tiles(t) f.chart(s,{{X-9,Y-9},{X+9,Y+9}}) for i=-7,7 do for j=-5,5 do s.create_entity{name="coal",position={X+i+.5,Y+j+.5},amount=5000} end end rcon.print(1)' % (X0_, Y0_))
    antes_ = set(W.F); r3_ = J.ejecuta({"action": "mine", "item": "coal", "per_min": 60}); nc_ = next(iter(set(W.F) - antes_), None)
    mira("lejos: con sitio en una veta cercana, mine sigue eligiendo la cercana", r3_.startswith("PLACED") and nc_ is not None and abs(W.F[nc_]["caja"][0] - X0_) < 40, (r3_, X0_, Y0_))
    for n in (nc_, nl_):
        if n: J.ejecuta({"action": "dismantle", "factory": n})
    W.L(S + 'for _,e in pairs(s.find_entities_filtered{name="coal"}) do e.destroy() end for _,p in pairs(helpers.json_to_table(%s)) do s.create_entity{name="coal",position={p[1],p[2]},amount=p[3]} end for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end rcon.print(1)' % ("[==[" + json.dumps(guarda_ if isinstance(guarda_, list) else []) + "]==]", lx - 410, ly - 60, lx + 60, ly + 60)); W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k in ("electric-mining-drill",)}); lx, ly = lxy_
    # SOLAR (prueba de aceptación del encargo, escrita por Claude): power_plant con kind=solar pone paneles, y acumuladores si los hay
    lxy_ = lx, ly; lx, ly = (int(v) for v in W.centro()); ly -= 60
    n0_ = {k: n for k, n in W.mod("materiales").items() if k in ("solar-panel", "accumulator")}
    if n0_: W.mod("cobra", q=n0_)
    W.L(S + 'for _,t in pairs{"solar-energy","electric-energy-accumulators"} do f.technologies[t].researched=false end rcon.print(1)'); J.C.refresca(); an_ = set(W.F)
    r = J.ejecuta({"action": "power_plant", "mw": .42, "kind": "solar"})
    mira("solar: sin investigar lo dice y no pone nada", r.startswith("NOT DONE") and "solar-energy" in r and set(W.F) == an_, r)
    W.L(S + 'for _,t in pairs{"solar-energy","electric-energy-accumulators"} do f.technologies[t].researched=true end local X,Y=%d,%d for v=1,2 do for _,e in pairs(s.find_entities_filtered{area={{X-45,Y-30},{X+45,Y+30}},force="player",invert=true}) do if e.valid and e.type~="character" and e.type~="resource" then e.destroy() end end local t={} for i=-45,45 do for j=-30,30 do if s.get_tile(X+i,Y+j).collides_with("water_tile") then t[#t+1]={name="grass-1",position={X+i,Y+j}} end end end s.set_tiles(t) end local c0=s.find_entities_filtered{name="steel-chest"}[1] local c=s.create_entity{name="steel-chest",position=s.find_non_colliding_position("steel-chest",c0.position,30,1),force=f} for k,n in pairs{["solar-panel"]=60,accumulator=40,["medium-electric-pole"]=60} do c.insert{name=k,count=n} end rcon.print(1)' % (lx, ly)); J.C.refresca()
    solar_ = lambda n: W.J(S + 'local o={p=0,a=0,m=0,redes={},choca=0,cubre=0} for _,q in pairs(helpers.json_to_table(%s)) do local e=s.find_entity(q[1],{q[2],q[3]}) if e and (e.type=="solar-panel" or e.type=="accumulator") then if e.type=="accumulator" then o.a=o.a+1 o.m=o.m+e.energy/1e6 else o.p=o.p+1 end o.redes[tostring(e.electric_network_id or 0)]=true end end local k=0 for _ in pairs(o.redes) do k=k+1 end o.redes=k rcon.print(helpers.table_to_json(o))' % ("[==[" + json.dumps([p[:3] for p in W.F[n]["piezas"]]) + "]==]"))
    nueva_ = lambda an: next(iter(set(W.F) - an), None)
    an_ = set(W.F); r = J.ejecuta({"action": "power_plant", "mw": .42, "kind": "solar"}); s1_ = nueva_(an_); J.corre(.05); v_ = solar_(s1_) if s1_ else {}
    mira("solar: 0,42 MW de media son 10 paneles o alguno más, con acumuladores para la noche y todo en una red", r.startswith("PLACED") and s1_ and 10 <= v_["p"] <= 14 and 8 <= v_["a"] <= 14 and v_["redes"] == 1 and "accumulator" in r and W.F[s1_]["clase"] == "power", (r, v_))
    if s1_:
        x0_, y0_, x1_, y1_ = W.F[s1_]["caja"]
        r2_ = J.ejecuta({"action": "power", "factory": s1_}) if "power" not in W.F[s1_]["conectado"] else "CONNECTED"
        W.L(S + 's.daytime=.8 rcon.print(1)'); J.corre(1.5); lleno_ = solar_(s1_)["m"]; ff_ = J.fallos().get(s1_, ""); es_ = J.estado()
        mira("solar: de día carga los acumuladores y no sale como estropeada", (r2_.startswith("CONNECTED") or "first power plant" in r2_) and lleno_ > 10 and not ff_ and re.search(r"solar", es_) is not None, (r2_, lleno_, ff_, [l for l in es_.splitlines() if "Power" in l or l.startswith(f"- {s1_}:")]))
        in_ = J.ejecuta({"action": "inspect", "item": s1_}); mira("solar: inspect la describe sin pedir carbón", "solar" in in_ and "coal" not in in_ and "PROBLEM" not in in_, in_)
        g_ = {k: W.mod("materiales").get(k, 0) for k in ("solar-panel", "accumulator")}; rd_ = J.ejecuta({"action": "dismantle", "factory": s1_}); h_ = {k: W.mod("materiales").get(k, 0) for k in g_}
        mira("solar: desmontar devuelve paneles y acumuladores", h_["solar-panel"] - g_["solar-panel"] == v_["p"] and h_["accumulator"] - g_["accumulator"] == v_["a"], (rd_, g_, h_))
    W.mod("cobra", q={"accumulator": W.mod("materiales").get("accumulator", 0)}) if W.mod("materiales").get("accumulator", 0) else None
    W.L(S + 'f.technologies["electric-energy-accumulators"].researched=false rcon.print(1)'); J.C.refresca(); an_ = set(W.F)
    r = J.ejecuta({"action": "power_plant", "mw": .42, "kind": "solar"}); s2_ = nueva_(an_); v_ = solar_(s2_) if s2_ else {}
    mira("solar: sin acumuladores pone los paneles y avisa de que de noche no da nada", r.startswith("PLACED") and v_.get("a") == 0 and v_.get("p", 0) >= 10 and "night" in r, (r, v_))
    pn_ = W.mod("materiales").get("solar-panel", 0); an_ = set(W.F); W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k == "steel-plate"}) if W.mod("materiales").get("steel-plate", 0) else None
    r = J.ejecuta({"action": "power_plant", "mw": 8, "kind": "solar"})
    mira("solar: si faltan paneles dice cuántos y no pone ninguno", r.startswith("NOT DONE") and set(W.F) == an_ and W.mod("materiales").get("solar-panel", 0) == pn_, (r, pn_))
    r = J.ejecuta({"action": "power_plant", "mw": 0, "kind": "solar"}); mira("solar: cero megavatios se rechaza", r.startswith("NOT DONE") and set(W.F) == an_, r)
    if s2_: J.ejecuta({"action": "dismantle", "factory": s2_})
    W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k in ("solar-panel", "accumulator")}); W.L(S + 'f.technologies["electric-energy-accumulators"].researched=true rcon.print(1)'); J.C.refresca(); lx, ly = lxy_
    # solar extra: noche, línea Power en MJ, reparar y sin paneles, poste pequeño y varios rectángulos
    tz0_ = W.T.zona; mp0_ = hay().get("medium-electric-pole", 0); ns_ = []
    try:
        W.L(S + 'local c=s.find_entities_filtered{name="steel-chest"}[1] for k,n in pairs{["solar-panel"]=30,accumulator=30,["medium-electric-pole"]=30,["small-electric-pole"]=30} do c.insert{name=k,count=n} end rcon.print(1)')
        an_ = set(W.F); r = J.ejecuta({"action": "power_plant", "mw": .42, "kind": "solar"}); ns1_ = nueva_(an_)
        if ns1_:
            ns_.append(ns1_); J.ejecuta({"action": "power", "factory": ns1_}) if "power" not in W.F[ns1_]["conectado"] else None
            W.L(S + 's.daytime=.8 rcon.print(1)'); J.corre(1); pw1_ = next((l for l in J.estado().splitlines() if l.startswith("Power:")), "")
            W.L(S + 's.daytime=.5 rcon.print(1)'); J.corre(.15); fn_ = J.fallos().get(ns1_, "")
            p0_s = next(p for p in W.F[ns1_]["piezas"] if p[0] == "solar-panel"); a0_s = next(p for p in W.F[ns1_]["piezas"] if p[0] == "accumulator")
            W.L(S + 's.find_entity("solar-panel",{%s,%s}).die("enemy") s.find_entity("accumulator",{%s,%s}).die("enemy") rcon.print(1)' % (p0_s[1], p0_s[2], a0_s[1], a0_s[2])); J.corre(.05)
            fr_s = J.fallos().get(ns1_, ""); rr_s = J.ejecuta({"action": "repair"}); vr_s = solar_(ns1_)
            W.L(S + 'for _,q in pairs(helpers.json_to_table(%s)) do local e=s.find_entity(q[1],{q[2],q[3]}) if e then e.destroy() end end rcon.print(1)' % ("[==[" + json.dumps([p[:3] for p in W.F[ns1_]["piezas"] if p[0] == "solar-panel"]) + "]==]"))
            fp_s = J.fallos().get(ns1_, ""); J.ejecuta({"action": "dismantle", "factory": ns1_}); ns_.remove(ns1_)
        else: pw1_ = fn_ = fr_s = rr_s = fp_s = ""; vr_s = {}
        mira("solar: noche, Power en MJ, reparar y sin paneles como fallo", "MJ)" in pw1_ and "nothing at night" not in pw1_ and not fn_ and "solar-panel" in fr_s and rr_s.startswith("REPAIRED") and vr_s.get("p") == 10 and vr_s.get("a") == 9 and "no solar panels left" in fp_s, (pw1_, fn_, fr_s, rr_s, vr_s, fp_s))
        mp_k = hay().get("medium-electric-pole", 0)
        if mp_k: W.mod("cobra", q={"medium-electric-pole": mp_k})
        W.L(S + 'f.recipes["medium-electric-pole"].enabled=false rcon.print(1)'); J.C.refresca(); an_ = set(W.F)
        rs_ = J.ejecuta({"action": "power_plant", "mw": .42, "kind": "solar"}); ns2_ = nueva_(an_); J.corre(.05)
        vs2_ = solar_(ns2_) if ns2_ else {}; sp2_ = W.sin_poste(ns2_) if ns2_ else [1]
        if ns2_: ns_.append(ns2_); J.ejecuta({"action": "dismantle", "factory": ns2_}); ns_.remove(ns2_)
        W.L(S + 'f.recipes["medium-electric-pole"].enabled=true local c=s.find_entities_filtered{name="steel-chest"}[1] c.insert{name="medium-electric-pole",count=30} rcon.print(1)'); J.C.refresca()
        mira("solar: sin poste mediano usa poste pequeño cubriendo todo en una red", rs_.startswith("PLACED") and "small-electric-pole" in rs_ and vs2_.get("p") == 10 and vs2_.get("a") == 9 and vs2_.get("redes") == 1 and not sp2_, (rs_, vs2_, sp2_))
        cx_s, cy_s = W.centro(); h_s = next((h for px, py in ((cx_s, cy_s), (cx_s, cy_s - 120), (cx_s + 120, cy_s), (cx_s - 120, cy_s), (cx_s, cy_s + 120)) for h in (tz0_(px, py, 80)[1]["huecos"] or []) if h["ancho"] >= 48 and h["alto"] >= 22), None)
        if h_s:
            sub_ = [{"x": h_s["x"], "y": h_s["y"], "ancho": 23, "alto": 22, "arboles": 0, "rocas": 0}, {"x": h_s["x"] + 25, "y": h_s["y"], "ancho": 23, "alto": 22, "arboles": 0, "rocas": 0}]
            W.T.zona = lambda *a, **kw: ("", {"huecos": sub_}); an_ = set(W.F)
            rm_ = J.ejecuta({"action": "power_plant", "mw": .42, "kind": "solar"}); ns3_ = nueva_(an_); W.T.zona = tz0_
            if ns3_:
                ns_.append(ns3_); rpm_ = J.ejecuta({"action": "power", "factory": ns3_}) if "power" not in W.F[ns3_]["conectado"] else "CONNECTED"; J.corre(.05)
                vm3_ = solar_(ns3_); fm3_ = J.fallos().get(ns3_, ""); J.ejecuta({"action": "dismantle", "factory": ns3_}); ns_.remove(ns3_)
            else: rpm_ = fm3_ = ""; vm3_ = {}
            mira("solar: en varios rectángulos es una sola construcción y power une todos", rm_.startswith("PLACED") and "separate blocks" in rm_ and (rpm_.startswith("CONNECTED") or "first power plant" in rpm_) and vm3_.get("p") == 10 and vm3_.get("a") == 9 and vm3_.get("redes") == 1 and not fm3_, (rm_, rpm_, vm3_, fm3_))
    finally:
        W.T.zona = tz0_
        for k in list(ns_):
            if k in W.F: J.ejecuta({"action": "dismantle", "factory": k})
        W.L(S + 'f.recipes["medium-electric-pole"].enabled=true s.daytime=0 rcon.print(1)'); J.C.refresca()
        W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k in ("solar-panel", "accumulator")})
        if (dm_ := hay().get("medium-electric-pole", 0) - mp0_) > 0: W.mod("cobra", q={"medium-electric-pole": dm_})
    # NIDOS (prueba de aceptación del encargo, escrita por Claude): clear_nests avanza con torretas hasta acabar con un grupo de nidos y las recoge
    dan_ = W.J(S + 'local o={f.get_ammo_damage_modifier("bullet"),f.get_turret_attack_modifier("gun-turret"),f.get_gun_speed_modifier("bullet")} f.set_ammo_damage_modifier("bullet",.6) f.set_turret_attack_modifier("gun-turret",.6) f.set_gun_speed_modifier("bullet",.8) rcon.print(helpers.table_to_json(o))')      # como en la partida larga: con todo investigado, una torreta sola puede con cualquier nido
    lxy_ = lx, ly; cx_, cy_ = (int(v) for v in W.centro()); lx, ly = cx_ + 520, cy_ - 520
    W.L(S + 'local X,Y=%d,%d s.request_to_generate_chunks({X,Y},7) s.force_generate_chunk_requests() for _,e in pairs(s.find_entities_filtered{force="enemy",position={X,Y},radius=330}) do e.destroy() end for v=1,2 do for _,e in pairs(s.find_entities{{X-100,Y-80},{X+80,Y+80}}) do if e.valid and e.type~="character" then e.destroy() end end local t={} for i=-100,80 do for j=-80,80 do t[#t+1]={name="grass-1",position={X+i,Y+j}} end end s.set_tiles(t) end for _,q in pairs{{"biter-spawner",0,0},{"spitter-spawner",9,4},{"small-worm-turret",-7,3},{"small-worm-turret",3,-8}} do s.create_entity{name=q[1],position={X+q[2],Y+q[3]},force="enemy"} end s.create_entity{name="iron-chest",position={X-70.5,Y+.5},force=f} local c0=s.find_entities_filtered{name="steel-chest"}[1] local c=s.create_entity{name="steel-chest",position=s.find_non_colliding_position("steel-chest",c0.position,30,1),force=f} c.insert{name="gun-turret",count=40} c.insert{name="firearm-magazine",count=1000} rcon.print(1)' % (lx, ly))
    W.F["F991"] = {**base, "clase": "factory", "item": "iron-gear-wheel", "conectado": ["power"], "caja": [lx - 71, ly, lx - 70, ly + 1], "piezas": [["iron-chest", lx - 70.5, ly + .5]]}; W.guarda()
    zon_ = lambda t, fz: int(W.L(S + 'rcon.print(s.count_entities_filtered{type=%s,force="%s",area={{%d,%d},{%d,%d}}})' % (t, fz, lx - 100, ly - 80, lx + 80, ly + 80))); hay_ = lambda: {k: W.mod("materiales").get(k, 0) for k in ("gun-turret", "firearm-magazine", "piercing-rounds-magazine")}
    h0_ = hay_()
    W.L(S + 'f.chart(s,{{%d,%d},{%d,%d}}) rcon.print(1)' % (lx - 90, ly - 70, lx + 70, ly + 70)); J.corre(.05)
    r = J.ejecuta({"action": "clear_nests", "near": "F991", "turrets": 0}); r2_ = J.ejecuta({"action": "clear_nests", "near": "F991", "turrets": 500})
    mira("nidos: un número de torretas sin sentido se rechaza sin gastar", r.startswith("NOT DONE") and r2_.startswith("NOT DONE") and hay_() == h0_, (r, r2_))
    F0_ = set(W.F); t0_ = int(W.L("rcon.print(game.tick)")); r = J.ejecuta({"action": "clear_nests", "near": "F991", "turrets": 8}); h1_ = hay_(); min_ = (int(W.L("rcon.print(game.tick)")) - t0_) / 3600
    mira("nidos: acaba con los dos nidos y los dos gusanos", r.startswith("CLEARED") and zon_('{"unit-spawner","turret"}', "enemy") == 0 and .1 < min_ < 10, (r, min_, zon_('{"unit-spawner","turret"}', "enemy")))
    per_ = h0_["gun-turret"] - h1_["gun-turret"]; bal_ = h0_["firearm-magazine"] - h1_["firearm-magazine"]
    mira("nidos: recoge las torretas que quedan y la munición sin usar, y cuenta lo gastado", zon_('"ammo-turret"', "player") == 0 and 0 <= per_ < 30 and 0 < bal_ < 600 and str(per_) in r and str(bal_) in r, (r, h0_, h1_, zon_('"ammo-turret"', "player")))
    cai_ = W.caidos(); mira("nidos: las torretas perdidas no quedan como averías que reparar, ni aparece una construcción nueva", set(W.F) == F0_ and not any("turret" in q["name"] for v in cai_.values() for q in v if abs(q["x"] - lx) < 100 and abs(q["y"] - ly) < 80), (set(W.F) - F0_, str(cai_)[:300]))
    r = J.ejecuta({"action": "clear_nests", "near": "F991", "turrets": 8}); mira("nidos: sin nidos conocidos cerca lo dice y no gasta", r.startswith("NOT DONE") and hay_() == h1_, r)
    # un ataque que no puede salir bien: para pronto, recoge lo que quede y dice lo que sigue en pie
    W.L(S + 'for _,q in pairs{{"biter-spawner",0,0},{"big-worm-turret",-6,3},{"big-worm-turret",-6,-4},{"big-worm-turret",3,-8},{"big-worm-turret",4,7},{"big-worm-turret",-10,0}} do s.create_entity{name=q[1],position={%d+q[2],%d+q[3]},force="enemy"} end rcon.print(1)' % (lx, ly)); J.corre(.05)
    h2_ = hay_(); r = J.ejecuta({"action": "clear_nests", "near": "F991", "turrets": 1}); h3_ = hay_()
    mira("nidos: un ataque perdido se corta a tiempo, no dice que lo ha conseguido y cuenta lo que queda", not r.startswith("CLEARED") and "big-worm-turret" in r and h2_["gun-turret"] - h3_["gun-turret"] <= 4 and zon_('"ammo-turret"', "player") == 0, (r, h2_, h3_))
    W.F.pop("F991", None); W.guarda(); W.L(S + 'f.set_ammo_damage_modifier("bullet",%s) f.set_turret_attack_modifier("gun-turret",%s) f.set_gun_speed_modifier("bullet",%s) rcon.print(1)' % tuple(dan_)); W.L(S + 'for _,e in pairs(s.find_entities_filtered{force="enemy",position={%d,%d},radius=330}) do e.destroy() end for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end rcon.print(1)' % (lx, ly, lx - 100, ly - 80, lx + 80, ly + 80)); W.mod("cobra", q={k: n for k, n in hay_().items() if n}); lx, ly = lxy_
    # nidos extra: munición perforante si hay para una oleada, rodea agua/cintas y los avisos nombran clear_nests
    lxy_ = lx, ly; lx, ly = cx_ + 520, cy_ - 520
    try:
        W.L(S + 'local X,Y=%d,%d f.set_ammo_damage_modifier("bullet",.6) f.set_turret_attack_modifier("gun-turret",.6) f.set_gun_speed_modifier("bullet",.8) local t={} for i=-30,30 do for j=-30,30 do t[#t+1]={name=(i>=-20 and i<=-10 and j>=-10 and j<=10) and "water" or "grass-1",position={X+i,Y+j}} end end s.set_tiles(t) for j=-6,6 do s.create_entity{name="transport-belt",position={X-22+.5,Y+j+.5},direction=4,force=f} end s.create_entity{name="small-worm-turret",position={X,Y},force="enemy"} s.create_entity{name="biter-spawner",position={X+5,Y+4},force="enemy"} s.create_entity{name="iron-chest",position={X-50.5,Y+.5},force=f} s.create_entity{name="gun-turret",position={X-15,Y-15},force=f}.die("enemy") local c=s.find_entities_filtered{name="steel-chest"}[1] c.insert{name="gun-turret",count=12} c.insert{name="piercing-rounds-magazine",count=160} c.insert{name="firearm-magazine",count=200} rcon.print(1)' % (lx, ly)); J.corre(.05)
        W.F["F991"] = {**base, "clase": "factory", "item": "iron-gear-wheel", "conectado": ["power"], "caja": [lx - 51, ly, lx - 50, ly + 1], "piezas": [["iron-chest", lx - 50.5, ly + .5]]}
        W.F["F990"] = {**base, "clase": "defence", "item": "firearm-magazine", "por_min": 1, "conectado": ["power"], "caja": [lx - 16, ly - 16, lx - 14, ly - 14], "piezas": [["gun-turret", lx - 15, ly - 15]]}; W.guarda()
        rd_n = J.ejecuta({"action": "defend", "factory": "F990", "turrets": 2}); fl_n = J.fallos().get("F990", ""); rr_n = J.ejecuta({"action": "repair"}); es_n = J.estado()
        hp0_ = hay_(); rp_ = J.ejecuta({"action": "clear_nests", "near": "F991", "turrets": 6}); hp1_ = hay_()
        cin_ = int(W.L(S + 'rcon.print(s.count_entities_filtered{name="transport-belt",area={{%d-24,%d-8},{%d-20,%d+8}}})' % (lx, ly, lx, ly)))
        mira("nidos: usa perforante si hay para una oleada, evita agua y cintas, y los avisos nombran clear_nests", rp_.startswith("CLEARED") and "piercing-rounds-magazine" in rp_ and hp0_["piercing-rounds-magazine"] > hp1_["piercing-rounds-magazine"] > 0 and hp0_["firearm-magazine"] == hp1_["firearm-magazine"] and cin_ == 13 and zon_('"ammo-turret"', "player") == 0 and all("clear_nests" in q and "no tool can clear" not in q for q in (rd_n, fl_n, rr_n, es_n)), (rp_, hp0_, hp1_, cin_, rd_n, fl_n, rr_n))
    finally:
        if "F990" in W.F: W.desmonta("F990")
        W.F.pop("F991", None); W.guarda(); W.L(S + 'f.set_ammo_damage_modifier("bullet",%s) f.set_turret_attack_modifier("gun-turret",%s) f.set_gun_speed_modifier("bullet",%s) rcon.print(1)' % tuple(dan_)); W.L(S + 'local X,Y=%d,%d for _,e in pairs(s.find_entities_filtered{force="enemy",position={X,Y},radius=330}) do e.destroy() end for _,e in pairs(s.find_entities{{X-60,Y-40},{X+40,Y+40}}) do if e.valid and e.type~="character" then e.destroy() end end local t={} for i=-30,30 do for j=-30,30 do t[#t+1]={name="grass-1",position={X+i,Y+j}} end end s.set_tiles(t) rcon.print(1)' % (lx, ly))
        W.mod("cobra", q={k: n for k, n in hay_().items() if n}); W.caidos(); J._rotas = set(W.caidos()); lx, ly = lxy_
    # LOTE1 (escrita por Claude): el mapa conoce las casillas que de verdad tapan las vías curvas y en diagonal
    lxy_ = lx, ly; lx, ly = int(x) - 260, int(y) - 420; mal_ = {}; pue_ = 0
    W.L(S + 'local X,Y=%d,%d s.request_to_generate_chunks({X+40,Y+20},3) s.force_generate_chunk_requests() for v=1,2 do for _,e in pairs(s.find_entities{{X-10,Y-10},{X+100,Y+50}}) do if e.valid and e.type~="character" then e.destroy() end end local t={} for i=-10,100 do for j=-10,50 do t[#t+1]={name="grass-1",position={X+i,Y+j}} end end s.set_tiles(t) end rcon.print(1)' % (lx, ly))
    for fi_, nom_ in enumerate(("curved-rail-a", "curved-rail-b", "half-diagonal-rail")):
        for d_g in range(0, 16, 2):
            px_, py_ = lx + 6 + d_g * 6, ly + 6 + fi_ * 16
            if W.L(S + 'local e=s.create_entity{name="%s",position={%d,%d},direction=%d,force=f} rcon.print(e and 1 or 0)' % (nom_, px_, py_, d_g)).strip() != "1": continue
            pue_ += 1; M_ = W.mapa((px_ - 7, py_ - 7, px_ + 7, py_ + 7))
            ver_ = W.J(S + 'local o={} for a=%d,%d do for b=%d,%d do if not s.can_place_entity{name="transport-belt",position={a+.5,b+.5},force=f,build_check_type=defines.build_check_type.manual} then o[#o+1]={a,b} end end end rcon.print(helpers.table_to_json(o))' % (px_ - 6, px_ + 5, py_ - 6, py_ + 5))
            fal_ = [q for q in ver_ if tuple(q) not in M_.lleno]; de_mas_ = [q for q in M_.lleno if px_ - 6 <= q[0] <= px_ + 5 and py_ - 6 <= q[1] <= py_ + 5 and list(q) not in ver_]
            if fal_ or len(de_mas_) > 4: mal_[f"{nom_} {d_g}"] = (fal_, len(de_mas_))
    mira("vías: el mapa da por ocupadas todas las casillas de las curvas y diagonales, y casi ninguna de más", pue_ >= 16 and not mal_, (pue_, mal_))
    W.L(S + 'for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end rcon.print(1)' % (lx - 10, ly - 10, lx + 100, ly + 50)); lx, ly = lxy_
    # tren con material de sobra en sus cofres de descarga: connect reparte un ramal de su cinta, pero no si casi no tiene espera
    tx_, ty_ = (lx // 2) * 2, (ly // 2) * 2 + 1
    try:
        W.L(S + 'local X,Y=%d,%d s.request_to_generate_chunks({X-10,Y+4},2) s.force_generate_chunk_requests() for _,e in pairs(s.find_entities_filtered{area={{X-34,Y-6},{X+20,Y+16}}}) do if e.type~="character" then e.destroy() end end local t={} for i=-34,20 do for j=-6,16 do t[#t+1]={name="grass-1",position={X+i,Y+j}} end end s.set_tiles(t) local c=s.find_entities_filtered{name="steel-chest"}[1] for k,v in pairs{splitter=4,["transport-belt"]=60} do c.insert{name=k,count=v} end for i=0,14 do s.create_entity{name="straight-rail",position={X-1-2*i,Y},direction=4,force=f} end local p=s.create_entity{name="train-stop",position={X-29,Y-2},direction=12,force=f} p.backer_name="F925 coal unload" local e1=s.create_entity{name="locomotive",position={X-26,Y},direction=12,force=f} s.create_entity{name="cargo-wagon",position={X-19,Y},direction=12,force=f} s.create_entity{name="cargo-wagon",position={X-12,Y},direction=12,force=f} local e2=s.create_entity{name="locomotive",position={X-5,Y},direction=4,force=f} e1.insert{name="coal",count=50} e2.insert{name="coal",count=50} e1.train.schedule={current=1,records={{station="F925 coal unload",wait_conditions={{type="full",compare_type="or"}}}}} e1.train.manual_mode=false local ch=s.create_entity{name="steel-chest",position={X-16.5,Y+2.5},force=f} ch.insert{name="coal",count=100} s.create_entity{name="inserter",position={X-16.5,Y+3.5},direction=0,force=f} s.create_entity{name="medium-electric-pole",position={X-16.5,Y+1.5},force=f} s.create_entity{name="electric-energy-interface",position={X-14.5,Y+1.5},force=f} for i=-17,12 do local b=s.create_entity{name="transport-belt",position={X+i+.5,Y+4.5},direction=4,force=f} b.get_transport_line(1).insert_at_back{name="coal",count=4} end for i=-6,6 do s.create_entity{name="transport-belt",position={X+i+.5,Y+10.5},direction=4,force=f} end rcon.print(1)' % (tx_, ty_))
        W.F["F925"] = {**base, "clase": "train", "item": "coal", "por_min": 180, "conectado": ["power"], "destino": "F926", "sale": {"c": [tx_ - 15, ty_ + 4], "tipo": "transport-belt"}, "caja": [tx_ - 31, ty_ - 4, tx_ - 14, ty_ + 6], "piezas": [], "parada": [tx_ - 29, ty_ - 2], "fuel": "coal", "carbon": [], "cofres": [[tx_ - 16.5, ty_ + 2.5]]}
        W.F["F926"] = {**base, "clase": "power", "item": "electricity", "conectado": ["power", "water", "coal"], "caja": [tx_ + 13, ty_ + 2, tx_ + 16, ty_ + 6], "piezas": [], "lineas": {"coal": [[tx_ + i, ty_ + 4, 4] for i in range(-14, 13)]}}
        W.F["F927"] = {**base, "clase": "factory", "item": "iron-plate", "conectado": ["power", "coal"], "caja": [tx_ + 7, ty_ + 8, tx_ + 11, ty_ + 12], "piezas": [], "lineas": {"coal": [[tx_ + i, ty_ + 10, 4] for i in range(-6, 7)]}}
        W.guarda(); J.corre(.05)
        rt_no = J.ejecuta({"action": "connect", "item": "coal", "to": "F927"})
        W.L(S + 's.find_entity("steel-chest",{%s,%s}).insert{name="coal",count=800} rcon.print(1)' % (tx_ - 16.5, ty_ + 2.5))
        rt_si = J.ejecuta({"action": "connect", "item": "coal", "to": "F927"})
        du_tr = W._duenos([tx_ + 6, ty_ + 10], "coal"); rm_tr = list(W.F["F925"].get("ramas", ()))
    finally:
        for k in ("F925", "F926", "F927"): W.F.pop(k, None)
        W.guarda(); W.L(S + 'local X,Y=%d,%d for _,e in pairs(s.find_entities_filtered{area={{X-34,Y-6},{X+20,Y+16}}}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % (tx_, ty_)); W.caidos()
    mira("tren: con carbón de sobra en sus cofres de descarga, connect saca un ramal de su cinta", rt_no.startswith("NOT DONE") and "to spare" in rt_no and rt_si.startswith("CONNECTED: F925 had coal to spare") and "F927" in rm_tr and "F925" in du_tr, (rt_no, rt_si, rm_tr, du_tr))
    # mine junto a postes con corriente (mina y pozos): apunta power y dice que ya tiene luz; sin postes cerca sigue diciendo que le falta
    mx_, my_ = int(x) - 250, int(y) + 230; f0_m = set(W.F)
    gc_m = W.J(S + 'local o={} for _,e in pairs(s.find_entities_filtered{type="resource",name="coal"}) do o[#o+1]={e.position.x,e.position.y,e.amount} e.destroy() end rcon.print(helpers.table_to_json(o))')
    try:
        W.L(S + 'local X,Y=%d,%d s.request_to_generate_chunks({X,Y},2) s.force_generate_chunk_requests() f.chart(s,{{X-24,Y-20},{X+24,Y+24}}) for _,e in pairs(s.find_entities_filtered{type="resource",name="crude-oil"}) do e.destroy() end for _,e in pairs(s.find_entities_filtered{area={{X-20,Y-16},{X+22,Y+22}}}) do if e.type~="character" then e.destroy() end end local t={} for i=-20,22 do for j=-16,22 do t[#t+1]={name="grass-1",position={X+i,Y+j}} end end s.set_tiles(t) local c=s.find_entities_filtered{name="steel-chest"}[1] for k,v in pairs{["electric-mining-drill"]=10,["transport-belt"]=60,["small-electric-pole"]=20,pumpjack=4,pipe=40} do c.insert{name=k,count=v} end for i=0,5 do for j=0,5 do s.create_entity{name="coal",position={X+i+.5,Y+j+.5},amount=5000} end end s.create_entity{name="electric-energy-interface",position={X-5.5,Y+2.5},force=f} s.create_entity{name="solar-panel",position={X-5.5,Y-1.5},force=f} s.create_entity{name="medium-electric-pole",position={X-2.5,Y+2.5},force=f} s.create_entity{name="medium-electric-pole",position={X+2.5,Y-2.5},force=f} s.create_entity{name="medium-electric-pole",position={X+2.5,Y+7.5},force=f} s.create_entity{name="medium-electric-pole",position={X+.5,Y-10.5},force=f} s.create_entity{name="crude-oil",position={X+2.5,Y-8.5},amount=300000} rcon.print(1)' % (mx_, my_)); J.corre(.05)
        rm_l = J.ejecuta({"action": "mine", "item": "coal", "per_min": 60}); nm_l = next(iter(set(W.F) - f0_m), None)
        cm_l = list(W.F[nm_l]["conectado"]) if nm_l else []; slm_l = W.sin_luz(nm_l) if nm_l else [1]
        f1_m = set(W.F); rp_l = J.ejecuta({"action": "mine", "item": "crude-oil", "per_min": 300}); np_l = next(iter(set(W.F) - f1_m), None)
        cp_l = list(W.F[np_l]["conectado"]) if np_l else []; slp_l = W.sin_luz(np_l) if np_l else [1]
        W.L(S + 's.create_entity{name="crude-oil",position={%s,%s},amount=300000} rcon.print(1)' % (mx_ + 12.5, my_ + 16.5))
        f2_m = set(W.F); rp_s = J.ejecuta({"action": "mine", "item": "crude-oil", "per_min": 300}); np_s = next(iter(set(W.F) - f2_m), None)
        cp_s = list(W.F[np_s]["conectado"]) if np_s else []
    finally:
        for k in list(set(W.F) - f0_m):
            if k in W.F: W.desmonta(k)
        W.L(S + 'for _,e in pairs(s.find_entities_filtered{type="resource",name={"coal","crude-oil"}}) do e.destroy() end for _,p in pairs(helpers.json_to_table(%s)) do s.create_entity{name="coal",position={p[1],p[2]},amount=p[3]} end for _,e in pairs(s.find_entities_filtered{area={{%d-20,%d-16},{%d+22,%d+22}}}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % ("[==[" + json.dumps(gc_m if isinstance(gc_m, list) else []) + "]==]", mx_, my_, mx_, my_))
        W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k in ("pumpjack", "pipe", "pipe-to-ground")}); W.caidos()
    mira("mine: si ya nace con corriente apunta power y lo dice, en minas y pozos", rm_l.startswith("PLACED") and "already has power" in rm_l and "once it has power" not in rm_l and "power" in cm_l and not slm_l and rp_l.startswith("PLACED") and "already has power" in rp_l and "once powered" not in rp_l and "give it power" not in rp_l and "power" in cp_l and not slp_l and rp_s.startswith("PLACED") and "once powered" in rp_s and "already has power" not in rp_s and "power" not in cp_s, (rm_l, cm_l, slm_l, rp_l, cp_l, slp_l, rp_s, cp_s))
    # LOTE2 (escrita por Claude): con un ataque a media base, el estado sigue cabiendo en una respuesta y nombra todo lo roto
    F0_ = dict(W.F); cai_ = W.caidos
    try:
        for i_ in range(800, 920): W.F[f"F{i_}"] = {**base, "clase": "factory", "item": "advanced-circuit", "por_min": 120, "conectado": ["power"], "caja": [lx + i_, ly, lx + i_ + 9, ly + 9], "piezas": [["assembling-machine-2", lx + i_ + 1.5, ly + 1.5]]}
        rot_ = {f"F{i_}": [{"name": "transport-belt", "x": lx + i_, "y": ly, "enemigo": True}] * (i_ - 795) for i_ in range(800, 920)}
        W.caidos = lambda *a, **k: {**rot_}
        es_ = J.estado()
    finally: W.F.clear(); W.F.update(F0_); W.caidos = cai_; W.guarda()
    mira("estado: con 120 construcciones rotas a la vez cabe en una respuesta (8500 letras)", len(es_) <= 8500, len(es_))
    mira("estado: y nombra cada una de las rotas, y dice que repair las rehace", all(re.search(rf"\b{n_}\b", es_) for n_ in rot_) and "ENEMIES HAVE DESTROYED" in es_ and "repair" in es_, [n_ for n_ in rot_ if not re.search(rf"\b{n_}\b", es_)][:9])
    # MANO (regla del dueño, escrita por Claude): lo que falta se fabrica a mano ANTES de colocarlo; lo que ya está hecho se pone al momento
    F0_ = dict(W.F); cor_ = J.corre; vis_ = []; quita_ = W.mod("materiales").get("gun-turret", 0); nmin_ = lambda: int(W.L(S + 'rcon.print(s.count_entities_filtered{name="gun-turret",force=f})'))
    try:
        sit_ = W.J(S + 'local q=s.find_non_colliding_position("rocket-silo",{%d,%d},200,4) rcon.print(helpers.table_to_json{math.floor(q.x),math.floor(q.y)})' % (int(W.centro()[0]) + 60, int(W.centro()[1]) + 120)); xm_, ym_ = sit_
        W.L(S + 'for _,e in pairs(s.find_entities_filtered{force=f,type={"container","logistic-container"}}) do e.remove_item{name="gun-turret",count=100000} end for _,p in pairs(game.players) do p.remove_item{name="gun-turret",count=100000} end local c0=s.find_entities_filtered{name="steel-chest"}[1] local c=s.create_entity{name="steel-chest",position=s.find_non_colliding_position("steel-chest",c0.position,30,1),force=f} for k,n in pairs{["iron-plate"]=600,["copper-plate"]=300,["iron-gear-wheel"]=200,["firearm-magazine"]=200} do c.insert{name=k,count=n} end rcon.print(1)')
        W.F["F970"] = {**base, "clase": "factory", "item": "iron-plate", "por_min": 60, "conectado": ["power"], "caja": [xm_ - 3, ym_ - 3, xm_ + 3, ym_ + 3], "piezas": []}; W.guarda(); t0_ = nmin_(); hay_ = W.mod("materiales").get("gun-turret", 0)
        def espia_(m, *a, **k): vis_.append((round(m * 60), nmin_() - t0_)); return cor_(m, *a, **k)
        J.corre = espia_; tk_ = int(W.L("rcon.print(game.tick)")); ra_ = J.ejecuta({"action": "defend", "factory": "F970", "turrets": 2}); tk2_ = int(W.L("rcon.print(game.tick)")); pas_ = [v for v in vis_ if v[0] >= 5]
        mira("mano: sin torretas hechas, primero pasa el tiempo de fabricarlas y después se colocan", hay_ == 0 and ra_.startswith("PLACED") and nmin_() - t0_ == 2 and pas_ and all(v[1] == 0 for v in pas_) and (tk2_ - tk_) / 60 >= 15 and ra_.count("hand work took") == 1, (hay_, ra_, vis_, (tk2_ - tk_) / 60))
        for n_ in [n for n in W.F if n not in F0_ and n != "F970"]: W.quita(n_) if hasattr(W, "quita") else None
        W.L(S + 'local c=s.find_entities_filtered{name="steel-chest"}[1] for _,c in pairs(s.find_entities_filtered{name="steel-chest"}) do if c.can_insert{name="gun-turret",count=2} then c.insert{name="gun-turret",count=2} break end end rcon.print(1)')
        vis_.clear(); t0_ = nmin_(); rb_ = J.ejecuta({"action": "defend", "factory": "F970", "turrets": 2}); mira("mano: con las torretas ya hechas se colocan al momento, sin gastar tiempo", rb_.startswith("PLACED") and nmin_() - t0_ == 2 and not [v for v in vis_ if v[0] >= 5] and "hand work" not in rb_, (rb_, vis_))
        W.L(S + 'for _,e in pairs(s.find_entities_filtered{force=f,type={"container","logistic-container"}}) do e.remove_item{name="gun-turret",count=100000} end rcon.print(1)'); mt_ = W.mod("materiales").get("iron-plate", 0); tk_ = int(W.L("rcon.print(game.tick)")); rc_ = J.ejecuta({"action": "clear_nests", "near": "F970", "turrets": 4}) if not W._enemigos() else "NOT DONE: hay nidos"
        mira("mano: lo que se rechaza no fabrica nada ni gasta tiempo", rc_.startswith("NOT DONE") and W.mod("materiales").get("iron-plate", 0) == mt_ and int(W.L("rcon.print(game.tick)")) - tk_ < 120, (rc_, mt_, W.mod("materiales").get("iron-plate", 0)))
    finally:
        J.corre = cor_; W.L(S + 'for _,e in pairs(s.find_entities_filtered{name="gun-turret",area={{%d,%d},{%d,%d}}}) do e.destroy() end rcon.print(1)' % (xm_ - 40, ym_ - 40, xm_ + 40, ym_ + 40)); W.F.clear(); W.F.update(F0_); W.guarda(); W.caidos()
    # mano extra: clear_nests fabrica torretas y munición antes de poner ninguna; si el mapa cambia mientras fabrica, lo fabricado queda en stock
    F0_ = dict(W.F); cor_ = J.corre; lxy_ = lx, ly; cx_, cy_ = (int(v) for v in W.centro()); lx, ly = cx_ + 520, cy_ - 520
    dan_ = W.J(S + 'local o={f.get_ammo_damage_modifier("bullet"),f.get_turret_attack_modifier("gun-turret"),f.get_gun_speed_modifier("bullet")} f.set_ammo_damage_modifier("bullet",.6) f.set_turret_attack_modifier("gun-turret",.6) f.set_gun_speed_modifier("bullet",.8) rcon.print(helpers.table_to_json(o))')
    vis_n = []
    try:
        for k_ in ("gun-turret", "firearm-magazine", "piercing-rounds-magazine"):
            if (q_ := hay().get(k_, 0)): W.mod("cobra", q={k_: q_})
        W.L(S + 'local X,Y=%d,%d s.request_to_generate_chunks({X,Y},7) s.force_generate_chunk_requests() for _,e in pairs(s.find_entities_filtered{force="enemy",position={X,Y},radius=330}) do e.destroy() end for v=1,2 do for _,e in pairs(s.find_entities{{X-100,Y-80},{X+80,Y+80}}) do if e.valid and e.type~="character" then e.destroy() end end local t={} for i=-100,80 do for j=-80,80 do t[#t+1]={name="grass-1",position={X+i,Y+j}} end end s.set_tiles(t) end for _,q in pairs{{"biter-spawner",0,0},{"small-worm-turret",-7,3}} do s.create_entity{name=q[1],position={X+q[2],Y+q[3]},force="enemy"} end s.create_entity{name="iron-chest",position={X-70.5,Y+.5},force=f} f.chart(s,{{X-90,Y-70},{X+70,Y+70}}) local c0=s.find_entities_filtered{name="steel-chest"}[1] local c=s.create_entity{name="steel-chest",position=s.find_non_colliding_position("steel-chest",c0.position,30,1),force=f} for k,n in pairs{["iron-plate"]=600,["copper-plate"]=300,["iron-gear-wheel"]=200} do c.insert{name=k,count=n} end rcon.print(1)' % (lx, ly)); J.corre(.05)
        W.F["F991"] = {**base, "clase": "factory", "item": "iron-gear-wheel", "conectado": ["power"], "caja": [lx - 71, ly, lx - 70, ly + 1], "piezas": [["iron-chest", lx - 70.5, ly + .5]]}; W.guarda()
        zon_m = lambda t, fz: int(W.L(S + 'rcon.print(s.count_entities_filtered{type=%s,force="%s",area={{%d,%d},{%d,%d}}})' % (t, fz, lx - 100, ly - 80, lx + 80, ly + 80)))
        def espia_n(m, *a, **k): vis_n.append((round(m * 60), zon_m('"ammo-turret"', "player"), zon_m('{"unit-spawner","turret"}', "enemy"))); return cor_(m, *a, **k)
        J.corre = espia_n; rn_ = J.ejecuta({"action": "clear_nests", "near": "F991", "turrets": 4})
        mano_n = [v for v in vis_n if v[0] >= 10]
        mira("mano: clear_nests fabrica antes de colocar ninguna torreta del ataque", rn_.startswith("CLEARED") and mano_n and vis_n[0][0] >= 10 and vis_n[0][2] == 2 and all(v[1] == 0 for v in mano_n) and zon_m('{"unit-spawner","turret"}', "enemy") == 0 and zon_m('"ammo-turret"', "player") == 0 and rn_.count("The hand work took") == 1, (rn_, vis_n))
    finally:
        J.corre = cor_; W.F.clear(); W.F.update(F0_); W.guarda(); W.L(S + 'f.set_ammo_damage_modifier("bullet",%s) f.set_turret_attack_modifier("gun-turret",%s) f.set_gun_speed_modifier("bullet",%s) rcon.print(1)' % tuple(dan_)); W.L(S + 'for _,e in pairs(s.find_entities_filtered{force="enemy",position={%d,%d},radius=330}) do e.destroy() end for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end rcon.print(1)' % (lx, ly, lx - 100, ly - 80, lx + 80, ly + 80))
        for k_ in ("gun-turret", "firearm-magazine", "piercing-rounds-magazine"):
            if (q_ := hay().get(k_, 0)): W.mod("cobra", q={k_: q_})
        W.caidos(); J._rotas = set(W.caidos()); lx, ly = lxy_
    F0_ = dict(W.F); cor_ = J.corre; puesto_m = []
    try:
        for k_ in ("gun-turret",):
            if (q_ := hay().get(k_, 0)): W.mod("cobra", q={k_: q_})
        W.L(S + 'local c0=s.find_entities_filtered{name="steel-chest"}[1] local c=s.create_entity{name="steel-chest",position=s.find_non_colliding_position("steel-chest",c0.position,30,1),force=f} for k,n in pairs{["iron-plate"]=400,["copper-plate"]=200,["iron-gear-wheel"]=100,["firearm-magazine"]=100} do c.insert{name=k,count=n} end rcon.print(1)')
        W.F["F970"] = {**base, "clase": "factory", "item": "iron-plate", "por_min": 60, "conectado": ["power"], "caja": [xm_ - 3, ym_ - 3, xm_ + 3, ym_ + 3], "piezas": []}; W.guarda()
        h0_m = hay(); n0_m = int(W.L(S + 'rcon.print(s.count_entities_filtered{name="gun-turret",force=f})'))
        def espia_m(m, *a, **k):
            if not puesto_m and m * 60 >= 5:
                puesto_m.append(1); W.L(S + 'local X,Y=%d,%d for i=-13,13 do for j=-13,13 do if math.abs(i)>3 or math.abs(j)>3 then s.create_entity{name="stone-wall",position={X+i+.5,Y+j+.5},force=f} end end end rcon.print(1)' % (xm_, ym_))
            return cor_(m, *a, **k)
        J.corre = espia_m; rm_ = J.ejecuta({"action": "defend", "factory": "F970", "turrets": 2}); h1_m = hay(); n1_m = int(W.L(S + 'rcon.print(s.count_entities_filtered{name="gun-turret",force=f})'))
        mira("mano: si el mapa cambia mientras fabrica y se rechaza la obra, lo fabricado queda en stock y se avisa", puesto_m and rm_.startswith("NOT DONE") and "stays in stock" in rm_ and "gun-turret" in rm_ and rm_.count("The hand work took") == 1 and h1_m.get("gun-turret", 0) == 2 and h1_m.get("firearm-magazine", 0) == h0_m.get("firearm-magazine", 0) and n1_m == n0_m and set(W.F) == set(F0_) | {"F970"}, (rm_, h0_m.get("gun-turret"), h1_m.get("gun-turret"), h0_m.get("firearm-magazine"), h1_m.get("firearm-magazine"), n0_m, n1_m))
    finally:
        J.corre = cor_; W.L(S + 'for _,e in pairs(s.find_entities_filtered{name={"gun-turret","stone-wall"},area={{%d,%d},{%d,%d}}}) do e.destroy() end rcon.print(1)' % (xm_ - 16, ym_ - 16, xm_ + 16, ym_ + 16)); W.F.clear(); W.F.update(F0_); W.guarda()
        if (q_ := hay().get("gun-turret", 0)): W.mod("cobra", q={"gun-turret": q_})
        W.caidos(); J._rotas = set(W.caidos())
    # AGUA (written by Claude): with the shore full, the steam plant goes to free ground and a pipe brings the water
    lxy_ = lx, ly; cen_ = W.centro; F0_ = dict(W.F); lx, ly = int(cen_()[0]) + 700, int(cen_()[1]) + 500
    try:
        W.L(S + 'local X,Y=%d,%d for i=-6,6 do s.request_to_generate_chunks({X+i*32,Y},5) end s.force_generate_chunk_requests() for v=1,2 do for _,e in pairs(s.find_entities{{X-170,Y-130},{X+170,Y+130}}) do if e.valid and e.type~="character" then e.destroy() end end local t={} for i=-170,170 do for j=-130,130 do t[#t+1]={name=(math.abs(i)<=6 and math.abs(j)<=6) and "water" or "grass-1",position={X+i,Y+j}} end end s.set_tiles(t) end f.chart(s,{{X-170,Y-130},{X+170,Y+130}}) for i=-80,80,4 do for j=-80,80,4 do if math.abs(i)>9 or math.abs(j)>9 then s.create_entity{name="stone-wall",position={X+i+.5,Y+j+.5},force=f} end end end local c0=s.find_entities_filtered{name="steel-chest"}[1] local c=s.create_entity{name="steel-chest",position=s.find_non_colliding_position("steel-chest",c0.position,30,1),force=f} for k,n in pairs{boiler=6,["steam-engine"]=12,["offshore-pump"]=2,pipe=400,["pipe-to-ground"]=100,["burner-inserter"]=10,["transport-belt"]=50,["small-electric-pole"]=30,pump=4} do c.insert{name=k,count=n} end rcon.print(1)' % (lx, ly))
        W.centro = lambda: (lx, ly); ra_ = J.ejecuta({"action": "power_plant", "mw": 5.4, "kind": "steam"}); n_ = next((n for n in W.F if n not in F0_), None); J.corre(.5)
        ag_ = W.J(S + 'local o={n=0,agua=0,cerca=0,mal=0} for _,e in pairs(s.find_entities_filtered{name="boiler",area={{%d,%d},{%d,%d}}}) do o.n=o.n+1 local q=e.get_fluid(1) if q and q.name=="water" and q.amount>50 then o.agua=o.agua+1 end end for _,e in pairs(s.find_entities_filtered{name={"pipe","pipe-to-ground"},area={{%d,%d},{%d,%d}}}) do if e.status==defines.entity_status.pipeline_overextended then o.mal=o.mal+1 end end o.muros=s.count_entities_filtered{name="stone-wall",area={{%d,%d},{%d,%d}}} rcon.print(helpers.table_to_json(o))' % ((lx - 170, ly - 130, lx + 170, ly + 130) * 3))
        mira("agua: con la orilla ocupada, la central va a terreno libre y una tubería le lleva el agua", ra_.startswith("PLACED") and n_ is not None and ag_["n"] == 3 and ag_["agua"] == 3 and not ag_["mal"], (ra_[:500], ag_))
        mira("agua: no quita nada de lo que había", ag_["muros"] == W.J(S + 'local n=0 for i=-80,80,4 do for j=-80,80,4 do if math.abs(i)>9 or math.abs(j)>9 then n=n+1 end end end rcon.print(helpers.table_to_json{n=n})')["n"], ag_)
    finally:
        W.centro = cen_; W.F.clear(); W.F.update(F0_); W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end rcon.print(1)' % (lx - 170, ly - 130, lx + 170, ly + 130)); W.caidos(); lx, ly = lxy_
    # la fábrica sale con cinta rápida y no hay para tanta: se lleva con la normal, y se dice
    from factorio_ia.mundo import NoSePuede as NSP_; F0_ = dict(W.F); caja_ = (lx - 45, ly - 12, lx + 45, ly + 12); W.L(S + 's.request_to_generate_chunks({%d,%d},3) s.force_generate_chunk_requests() for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) for i=0,2 do s.create_entity{name="fast-transport-belt",position={%d+i+.5,%d+.5},direction=4,force=f} end s.create_entity{name="transport-belt",position={%d+.5,%d+.5},direction=4,force=f} rcon.print(1)' % (lx, ly, *caja_, caja_[0], caja_[2], caja_[1], caja_[3], lx - 42, ly, lx + 40, ly)); W.instante()
    a_ = W.nueva(clase="factory", item="iron-gear-wheel", por_min=60, sale={"c": [lx - 40, ly], "d": 4, "tipo": "fast-transport-belt"}, caja=[lx - 43, ly - 1, lx - 39, ly + 2], piezas=[["fast-transport-belt", lx - 42 + i + .5, ly + .5] for i in range(3)])
    b_ = W.nueva(clase="factory", item="pipe", por_min=60, bocas=[{"c": [lx + 39, ly], "d": 4, "items": ["iron-gear-wheel"]}], caja=[lx + 40, ly - 1, lx + 42, ly + 2], piezas=[["transport-belt", lx + 40.5, ly + .5]]); vp_ = W._paga
    def cara_(c, *a, **k):
        if c.get("fast-transport-belt", 0) > 20: raise NSP_("not enough materials: missing 3604 iron-plate")
        return vp_(c, *a, **k)
    W._paga = cara_
    try: rl_ = J.ejecuta({"action": "connect", "item": "iron-gear-wheel", "to": b_})
    finally: W._paga = vp_
    cl_ = W.J(S + 'local n=s.count_entities_filtered{name="transport-belt",area={{%d,%d},{%d,%d}}} rcon.print(helpers.table_to_json{n=n})' % caja_)["n"]
    mira("sin material para cinta rápida, la línea se hace con la normal y se dice por qué", rl_.startswith("CONNECTED") and "laid with transport-belt" in rl_ and cl_ > 60, (rl_, cl_))
    W.F.clear(); W.F.update(F0_); W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end rcon.print(1)' % caja_); W.caidos()
    # dos fábricas dan lo mismo: si el camino de la primera no se puede pagar, se prueba la otra (aviso de Dot)
    from factorio_ia.mundo import NoSePuede as NSP_
    F0_ = dict(W.F); caja_ = (lx - 10, ly - 45, lx + 60, ly + 45); W.L(S + 's.request_to_generate_chunks({%d,%d},4) s.force_generate_chunk_requests() for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end local X,Y=%d,%d local t={} for i=-10,60 do for j=-45,45 do t[#t+1]={name=(i>=15 and i<=24 and math.abs(j)<=20) and "water" or "grass-1",position={X+i,Y+j}} end end s.set_tiles(t) for _,q in pairs{{10,0},{36,34},{40,0}} do s.create_entity{name="transport-belt",position={X+q[1]+.5,Y+q[2]+.5},direction=4,force=f} end rcon.print(1)' % (lx, ly, *caja_, lx, ly)); W.instante()
    def fuente_(dx, dy): return W.nueva(clase="factory", item="iron-gear-wheel", por_min=60, sale={"c": [lx + dx, ly + dy], "d": 4, "tipo": "transport-belt"}, caja=[lx + dx - 1, ly + dy - 1, lx + dx + 1, ly + dy + 2], piezas=[["transport-belt", lx + dx + .5, ly + dy + .5]])
    a_, a2_ = fuente_(10, 0), fuente_(36, 34); b_ = W.nueva(clase="factory", item="pipe", por_min=60, bocas=[{"c": [lx + 39, ly], "d": 4, "items": ["?"]}], caja=[lx + 40, ly - 1, lx + 42, ly + 2], piezas=[["transport-belt", lx + 40.5, ly + .5]]); vp_ = W._paga
    def cara_(tope_):
        def p_(c, *a, **k):
            if c.get("transport-belt", 0) > tope_: raise NSP_("not enough materials: missing 90 iron-plate")
            return vp_(c, *a, **k)
        return p_
    try:
        W._paga = cara_(5); rn_ = J.ejecuta({"action": "connect", "item": "iron-gear-wheel", "to": b_})
        mira("si no se puede pagar ningún camino, no se apunta nada", rn_.startswith("NOT DONE") and "not enough materials" in rn_ and W.F[b_]["bocas"][0]["items"] == ["?"] and not W.F[a_].get("destino") and not W.F[a2_].get("destino"), (rn_, W.F[b_]))
        W._paga = cara_(55); rl_ = J.ejecuta({"action": "connect", "item": "iron-gear-wheel", "to": b_})
    finally: W._paga = vp_
    mira("si el camino de la primera fábrica no se puede pagar, se prueba la otra", rl_.startswith("CONNECTED") and W.F[a2_].get("destino") == b_ and not W.F[a_].get("destino"), (rl_, W.F[a_].get("destino")))
    W.F.clear(); W.F.update(F0_); W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end rcon.print(1)' % caja_); W.caidos()
    # REFINA (written by Claude): advanced refinery with cracking, tanks and pumps that open by level
    lxy_ = lx, ly; cen_ = W.centro; F0_ = dict(W.F); lx, ly = int(cen_()[0]) - 700, int(cen_()[1]) + 500; BO_ = (lx - 110, ly - 110, lx + 110, ly + 110)
    def ref_(): return W.J(S + 'local o={ref=0,pes=0,lig=0,tan=0,bom=0,cond=0,cic=0,para=0} for _,e in pairs(s.find_entities_filtered{force=f,area={{%d,%d},{%d,%d}}}) do if e.type=="assembling-machine" then local r=e.get_recipe() r=r and r.name or "-" if r=="advanced-oil-processing" then o.ref=o.ref+1 o.cic=o.cic+e.products_finished if e.status~=defines.entity_status.working then o.para=o.para+1 end elseif r=="heavy-oil-cracking" then o.pes=o.pes+1 elseif r=="light-oil-cracking" then o.lig=o.lig+1 end elseif e.type=="storage-tank" then o.tan=o.tan+1 local q=e.get_fluid(1) if q then o[q.name]=math.floor(q.amount) end elseif e.name=="pump" then o.bom=o.bom+1 local c=e.get_control_behavior() local k=c and c.circuit_enable_disable and c.circuit_condition if k and k.constant==10000 and k.first_signal and e.get_circuit_network(defines.wire_connector_id.circuit_red) then o.cond=o.cond+1 end end end rcon.print(helpers.table_to_json(o))' % BO_)
    def grifo_(c, flu, pct, modo): W.L(S + 'for _,e in pairs(s.find_entities_filtered{name={"pipe","infinity-pipe"},position={%s,%s},radius=.3}) do e.destroy() end local p=s.create_entity{name="infinity-pipe",position={%s,%s},force=f} p.set_infinity_pipe_filter{name="%s",percentage=%s,mode="%s"} rcon.print(1)' % (c[0] + .5, c[1] + .5, c[0] + .5, c[1] + .5, flu, pct, modo))
    def llena_(**q): W.L(S + 'for _,t in pairs(s.find_entities_filtered{name="storage-tank",area={{%d,%d},{%d,%d}}}) do local z=t.get_fluid(1) local k=z and helpers.json_to_table([==[%s]==])[z.name] if k then t.clear_fluid_segment_fluid(1) t.add_fluid_segment_fluid(1,{name=z.name,amount=k}) end end rcon.print(1)' % (*BO_, json.dumps({k.replace("_", "-"): v for k, v in q.items()})))
    try:
        W.L(S + 'local X,Y=%d,%d s.request_to_generate_chunks({X,Y},5) s.force_generate_chunk_requests() for v=1,2 do for _,e in pairs(s.find_entities{{X-110,Y-110},{X+110,Y+110}}) do if e.valid and e.type~="character" then e.destroy() end end local t={} for i=-110,110 do for j=-110,110 do t[#t+1]={name="grass-1",position={X+i,Y+j}} end end s.set_tiles(t) end f.chart(s,{{X-110,Y-110},{X+110,Y+110}}) local c0=s.find_entities_filtered{name="steel-chest"}[1] for v=1,2 do local c=s.create_entity{name="steel-chest",position=s.find_non_colliding_position("steel-chest",c0.position,30,1),force=f} for k,n in pairs{["oil-refinery"]=2,["chemical-plant"]=3,["storage-tank"]=2,pump=2,pipe=200,["pipe-to-ground"]=100,["medium-electric-pole"]=30,substation=6,["copper-cable"]=50,["electronic-circuit"]=50} do c.insert{name=k,count=n} end end rcon.print(1)' % (lx, ly))
        W.centro = lambda: (lx, ly)
        for m_ in (0, 9): mira(f"refina: {m_} refinerías no vale", not J.ejecuta({"action": "refinery", "refineries": m_}).startswith("PLACED") and not ref_()["ref"])
        vp_ = W._paga      # el trazado de tuberías sale con todos los tamaños: se llega a la cuenta de materiales
        def para_(c, *b, **k): raise NSP_("trial stop")
        try:
            W._paga = para_; rs_ = {}
            for m_ in range(1, 7):
                try: rs_[m_] = J.ejecuta({"action": "refinery", "refineries": m_})
                except Exception as e: rs_[m_] = repr(e)
        finally: W._paga = vp_
        mira("refina: hay trazado para los seis tamaños", all("trial stop" in r for r in rs_.values()), rs_)
        rr_ = J.ejecuta({"action": "refinery", "refineries": 2}); n_ = next((n for n in W.F if n not in F0_), None); q_ = ref_()
        mira("refina: pone 2 refinerías, 1 craqueo de pesado, 2 de ligero, 3 tanques y 2 bombas con su condición", rr_.startswith("PLACED") and [q_[k] for k in ("ref", "pes", "lig", "tan", "bom", "cond")] == [2, 1, 2, 3, 2, 2], (rr_[:500], q_))
        if n_:
            f_ = W.F[n_]; sa_ = f_.get("salidas") or {}; en_ = {x["fluido"]: x["c"] for x in f_["fluidos"]}
            mira("refina: una sola construcción con dos entradas y tres salidas", len([n for n in W.F if n not in F0_]) == 1 and set(en_) == {"water", "crude-oil"} and set(sa_) == {"heavy-oil", "light-oil", "petroleum-gas"} and f_["item"] == "petroleum-gas", f_.get("salidas"))
            W.L(S + 'local a=nil for _,e in pairs(s.find_entities_filtered{type="electric-pole",force=f,area={{%d,%d},{%d,%d}}}) do if not a or e.position.y>a.position.y then a=e end end local p=s.find_non_colliding_position("electric-energy-interface",{a.position.x,a.position.y+14},6,1) s.create_entity{name="electric-energy-interface",position=p,force=f} local b=s.create_entity{name="substation",position=s.find_non_colliding_position("substation",{p.x+3,p.y},4,1),force=f} local w=defines.wire_connector_id.pole_copper b.get_wire_connector(w,true).connect_to(a.get_wire_connector(w,true),false) rcon.print(1)' % BO_)
            J.corre(.1); grifo_(en_["water"], "water", 1, "at-least"); grifo_(en_["crude-oil"], "crude-oil", 1, "at-least"); J.corre(1); q1_ = ref_()
            mira("refina: los tres líquidos llegan a su tanque y no se mezclan", all(q1_.get(k, 0) > 0 for k in ("heavy-oil", "light-oil", "petroleum-gas")), q1_)
            # lubricante: una planta química de verdad que pide pesado
            W.L(S + 'local e=s.create_entity{name="chemical-plant",position={%d,%d},direction=0,force=f} e.set_recipe("lubricant") rcon.print(1)' % (lx + 80, ly + 80))
            bo_ = W.J(S + 'local e=s.find_entities_filtered{name="chemical-plant",position={%d,%d},radius=1}[1] local o={} for i=1,3 do pcall(function() for _,c in pairs(e.get_fluid_box_pipe_connections(i)) do if c.flow_direction=="input" then o[#o+1]={math.floor(c.target_position.x),math.floor(c.target_position.y)} end end end) end rcon.print(helpers.table_to_json(o))' % (lx + 80, ly + 80))
            W.L(S + 's.create_entity{name="pipe",position={%s,%s},force=f} rcon.print(1)' % (bo_[0][0] + .5, bo_[0][1] + .5)); nl_ = W.nueva(clase="factory", item="lubricant", por_min=60, fluidos=[{"c": bo_[0], "fluido": "heavy-oil"}], caja=[lx + 77, ly + 77, lx + 84, ly + 84], piezas=[["chemical-plant", lx + 80.5, ly + 80.5]]); W.instante()
            rc_ = J.ejecuta({"action": "connect", "item": "heavy-oil", "to": nl_}); J.corre(1)
            hl_ = W.L(S + 'local e=s.find_entities_filtered{name="chemical-plant",position={%d,%d},radius=1}[1] local n=0 for i=1,3 do pcall(function() local q=e.get_fluid(i) if q and q.name=="heavy-oil" then n=q.amount end end) end rcon.print(math.floor(n))' % (lx + 80, ly + 80))
            mira("refina: connect lleva el pesado a una fábrica", rc_.startswith("CONNECTED") and int(float(hl_)) > 0, (rc_[:400], hl_))
            # solo se gasta gas: no se para
            grifo_(sa_["petroleum-gas"]["c"], "petroleum-gas", 0, "exactly"); llena_(heavy_oil=24000, light_oil=24000, petroleum_gas=0); J.corre(.5); a_ = ref_(); J.corre(2); b_ = ref_()
            mira("refina: gastando solo gas no se para, y guarda pesado y ligero", b_["cic"] - a_["cic"] >= 40 and b_.get("heavy-oil", 0) > 8000 and b_.get("light-oil", 0) > 8000, (a_, b_))
            es_ = J.estado(); ls_ = es_.split("\n"); i_ = next((i for i, l in enumerate(ls_) if l.startswith(f"- {n_}")), 0); li_ = "\n".join(ls_[i_:i_ + 1] + [l for l in ls_[i_ + 1:i_ + 6] if l.startswith("  ")]); mira("refina: el estado enseña los tres niveles y no da falsa alarma", all(k in li_ for k in ("heavy", "light", "gas")) and "somewhere to go" not in li_, li_[:900])
            # gas lleno y falta pesado: avisa
            W.L(S + 'for _,e in pairs(s.find_entities_filtered{name="infinity-pipe",position={%s,%s},radius=.3}) do e.destroy() end s.create_entity{name="pipe",position={%s,%s},force=f} rcon.print(1)' % ((sa_["petroleum-gas"]["c"][0] + .5, sa_["petroleum-gas"]["c"][1] + .5) * 2)); J.corre(.05); llena_(heavy_oil=1, light_oil=24900, petroleum_gas=60000); J.corre(1); es_ = J.estado()
            mira("refina: con el gas lleno y sin pesado, el estado dice que el gas necesita salida", "somewhere to go" in es_, es_[-1500:])
            # rota y reparada: vuelven el cable, la condición y la receta
            W.L(S + 'for _,k in pairs{"pump","oil-refinery","storage-tank"} do local e=s.find_entities_filtered{name=k,force=f,area={{%d,%d},{%d,%d}}}[1] e.die("enemy") end rcon.print(1)' % BO_); J.corre(.05); rp_ = J.ejecuta({"action": "repair"}); J.corre(.1); q3_ = ref_()
            mira("refina: repair devuelve recetas, cables y condiciones", [q3_[k] for k in ("ref", "pes", "lig", "tan", "bom", "cond")] == [2, 1, 2, 3, 2, 2], (rp_[:400], q3_))
            rd_ = J.ejecuta({"action": "dismantle", "factory": n_}); q4_ = ref_(); mira("refina: dismantle la quita entera", n_ not in W.F and not q4_["ref"] and not q4_["tan"] and not q4_["bom"], (rd_[:300], q4_))
    finally:
        W.centro = cen_; W.F.clear(); W.F.update(F0_); W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end rcon.print(1)' % BO_); W.caidos(); lx, ly = lxy_
        W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k in ("pipe", "pipe-to-ground")})      # lo que devolvió dismantle no se queda a medias en la bolsa
    # CISTERNA: la misma acción 'train' lleva crudo en vagones cisterna, de unos pozos lejanos a una fábrica
    cx_, cy_ = int(x) - 200, int(y) + 1000; Fc_ = dict(W.F); caja_c = (cx_ - 60, cy_ - 90, cx_ + 470, cy_ + 90)
    W.L(S + 'for i=-2,15 do for j=-3,3 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() f.chart(s,{{%d,%d},{%d,%d}}) for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) end for _,e in pairs(s.find_entities_filtered{force="enemy",area={{%d,%d},{%d,%d}}}) do e.destroy() end rcon.print(1)' % (cx_, cy_, *caja_c, *caja_c, caja_c[0], caja_c[2], caja_c[1], caja_c[3], cx_ - 160, cy_ - 190, cx_ + 570, cy_ + 190))
    W.L(S + 'local c=0 for n,q in pairs{rail=900,locomotive=4,["fluid-wagon"]=4,["cargo-wagon"]=4,["train-stop"]=4,coal=800,["fast-inserter"]=60,["inserter"]=20,["steel-chest"]=30,["storage-tank"]=20,pump=20,pipe=600,["pipe-to-ground"]=200,["medium-electric-pole"]=120,["big-electric-pole"]=60,["small-electric-pole"]=20,["rail-signal"]=100,["rail-chain-signal"]=40} do while q>0 do local e=s.create_entity{name="steel-chest",position={%d+c,%d},force=f} c=c+1 local k=e.insert{name=n,count=q} q=q-k if k==0 then break end end end rcon.print(c)' % (cx_ - 55, cy_ - 85))
    # tres pozos de verdad a 400 casillas, unidos por tubos, y un depósito que hace de fábrica
    W.L(S + 'local X,Y=%d,%d for i=0,2 do s.create_entity{name="crude-oil",position={X+400.5+i*6,Y+.5},amount=1500000} s.create_entity{name="pumpjack",position={X+400.5+i*6,Y+.5},direction=0,force=f} end for i=396,416 do s.create_entity{name="pipe",position={X+i+.5,Y-1.5},force=f} end s.create_entity{name="medium-electric-pole",position={X+403.5,Y+.5},force=f} s.create_entity{name="medium-electric-pole",position={X+409.5,Y+.5},force=f} s.create_entity{name="storage-tank",position={X+60.5,Y+30.5},direction=0,force=f} s.create_entity{name="pipe",position={X+58.5,Y+29.5},force=f} rcon.print(1)' % (cx_, cy_))
    pozo_ = W.nueva(clase="mine", item="crude-oil", por_min=3000, conectado=["power"], sale={"c": [cx_ + 396, cy_ - 2], "tipo": "pipe"}, caja=[cx_ + 396, cy_ - 2, cx_ + 417, cy_ + 2], piezas=[["pumpjack", cx_ + 400.5 + i * 6, cy_ + .5] for i in range(3)] + [["pipe", cx_ + i + .5, cy_ - 1.5] for i in range(396, 417)] + [["medium-electric-pole", cx_ + 403.5, cy_ + .5], ["medium-electric-pole", cx_ + 409.5, cy_ + .5]])
    gasta_ = W.nueva(clase="factory", item="petroleum-gas", conectado=["power"], fluidos=[{"c": [cx_ + 58, cy_ + 29], "fluido": "crude-oil"}], caja=[cx_ + 58, cy_ + 28, cx_ + 62, cy_ + 32], piezas=[["storage-tank", cx_ + 60.5, cy_ + 30.5], ["pipe", cx_ + 58.5, cy_ + 29.5]]); W.guarda(); W.instante()
    cuenta_ = lambda n: int(W.L(S + 'rcon.print(s.count_entities_filtered{name="%s",force=f,area={{%d,%d},{%d,%d}}})' % (n, *caja_c)))
    luz_c = lambda: W.L(S + 'for _,p in pairs(s.find_entities_filtered{type="electric-pole",area={{%d,%d},{%d,%d}}}) do if s.count_entities_filtered{name="electric-energy-interface",position=p.position,radius=5}==0 then local q=s.find_non_colliding_position("electric-energy-interface",p.position,3,.5) if q then local e=s.create_entity{name="electric-energy-interface",position=q,force=f} e.electric_buffer_size=1e9 e.power_production=1e7 e.energy=1e9 end end end rcon.print(1)' % caja_c)
    try:
        W.L(S + 'f.recipes["fluid-wagon"].enabled=false rcon.print(1)'); W.mod("cobra", q={"fluid-wagon": 4}); J.C.refresca(); rc_ = J.ejecuta({"action": "train", "from": pozo_, "near": gasta_})
        mira("cisterna: sin la tecnología lo dice y no pone nada", rc_.startswith("NOT DONE") and "fluid-wagon" in rc_ and not cuenta_("train-stop") and not cuenta_("straight-rail"), rc_)
        W.L(S + 'f.recipes["fluid-wagon"].enabled=true for _,e in pairs(s.find_entities_filtered{name="steel-chest",area={{%d,%d},{%d,%d}}}) do if e.get_inventory(defines.inventory.chest).is_empty() then e.insert{name="fluid-wagon",count=4} break end end rcon.print(1)' % (caja_c[0], cy_ - 86, caja_c[2], cy_ - 83)); J.C.refresca()
        rc_ = J.ejecuta({"action": "train", "from": pozo_, "near": gasta_}); tc_ = list(W.F)[-1]; ft_ = W.F[tc_]
        mira("cisterna: se pone la línea", rc_.startswith("PLACED") and ft_["clase"] == "train" and ft_["item"] == "crude-oil" and (ft_.get("sale") or {}).get("tipo") == "pipe" and W.F[pozo_].get("destino") == tc_, rc_)
        if ft_["clase"] == "train":
            mira("cisterna: dos vagones cisterna, ninguno de carga, y bombas y depósitos en las dos estaciones", cuenta_("fluid-wagon") == 2 and not cuenta_("cargo-wagon") and cuenta_("locomotive") == 2 and cuenta_("pump") >= 4 and cuenta_("storage-tank") >= 5, [(n, cuenta_(n)) for n in ("fluid-wagon", "cargo-wagon", "locomotive", "pump", "storage-tank")])
            mira("cisterna: no promete más de lo que dan los pozos", 0 < ft_["por_min"] <= 3000, ft_["por_min"])
            luz_c(); ft_["conectado"].append("power"); W.guarda(); re_c = J.ejecuta({"action": "connect", "item": "crude-oil", "to": gasta_}); luz_c()
            mira("cisterna: lo que trae el tren se conecta con un tubo", re_c.startswith("CONNECTED") and tc_ in re_c, re_c)
            J.corre(9)
            lleno_ = float(W.L(S + 'rcon.print(s.find_entities_filtered{name="storage-tank",position={%d+.5,%d+.5},radius=.4}[1].get_fluid_count("crude-oil"))' % (cx_ + 60, cy_ + 30)))
            mira("cisterna: carga, viaja, descarga y llega a la fábrica", lleno_ > 4000, (lleno_, W.revisa_tren(tc_)))
            mira("cisterna: sin problemas y el estado habla de crudo", not W.revisa_tren(tc_)[1] and "crude-oil" in W.revisa_tren(tc_)[0], W.revisa_tren(tc_))
            mira("cisterna: ningún otro líquido ni tubo cortado", W.L(S + 'local m=0 for _,e in pairs(s.find_entities_filtered{type={"pipe","pipe-to-ground","storage-tank","pump"},area={{%d,%d},{%d,%d}}}) do local q=e.get_fluid(1) if q and q.name~="crude-oil" or e.status==defines.entity_status.pipeline_overextended then m=m+1 end end rcon.print(m)' % caja_c) == "0")
            # se rompen una bomba y un depósito de la línea: reparar lo deja como estaba
            n0_ = (cuenta_("pump"), cuenta_("storage-tank")); W.caidos(); W.L(S + 'for _,n in pairs{"pump","storage-tank"} do for _,e in pairs(s.find_entities_filtered{name=n,force=f,area={{%d,%d},{%d,%d}}}) do if math.abs(e.position.x-(%d+.5))>3 then e.die("enemy") break end end end rcon.print(1)' % (*caja_c, cx_ + 60)); J.corre(.05)
            rr_ = J.ejecuta({"action": "repair"}); mira("cisterna: reparar repone la bomba y el depósito", (cuenta_("pump"), cuenta_("storage-tank")) == n0_, (rr_, n0_, cuenta_("pump"), cuenta_("storage-tank")))
            J.corre(3); mira("cisterna: y sigue funcionando", not W.revisa_tren(tc_)[1], W.revisa_tren(tc_))
            # retren: destruyen el tren entero, y después solo una locomotora; reparar lo repone y sigue
            mata_ = lambda cond: W.L(S + 'for _,e in pairs(s.find_entities_filtered{type={"locomotive","fluid-wagon","cargo-wagon"},force=f,area={{%d,%d},{%d,%d}}}) do if %s then e.die("enemy") if %s then break end end end rcon.print(1)' % (*caja_c, *cond))
            mata_(("true", "false")); J.corre(.05); mal_ = W.revisa_tren(tc_)[1]
            mira("retren: sin tren, el estado dice que se use repair", "train is gone" in mal_ and "repair" in mal_, mal_)
            W.L(S + 'f.recipes["locomotive"].enabled=false rcon.print(1)'); W.mod("cobra", q={"locomotive": W.mod("materiales").get("locomotive", 0)}); W.L(S + 'for _,e in pairs(s.find_entities_filtered{type="container",force=f}) do e.remove_item{name="locomotive",count=50} end rcon.print(1)'); J.C.refresca(); rt_ = J.ejecuta({"action": "repair"})
            mira("retren: si no se puede pagar lo dice y no deja medio tren", "locomotive" in rt_ and not cuenta_("locomotive") and not cuenta_("fluid-wagon"), rt_)
            W.L(S + 'f.recipes["locomotive"].enabled=true local c=s.find_entities_filtered{name="steel-chest",area={{%d,%d},{%d,%d}}} for _,e in pairs(c) do if e.can_insert{name="locomotive",count=1} then e.insert{name="locomotive",count=6} break end end rcon.print(1)' % (caja_c[0], cy_ - 86, caja_c[2], cy_ - 83)); W.L(S + 'for _,e in pairs(s.find_entities_filtered{name="steel-chest",area={{%d,%d},{%d,%d}}}) do if e.can_insert{name="fluid-wagon",count=1} then e.insert{name="fluid-wagon",count=6} break end end rcon.print(1)' % (caja_c[0], cy_ - 86, caja_c[2], cy_ - 83)); J.C.refresca()
            rt_ = J.ejecuta({"action": "repair"}); mira("retren: repone el tren entero", "REPAIRED" in rt_ and (cuenta_("locomotive"), cuenta_("fluid-wagon"), cuenta_("cargo-wagon")) == (2, 2, 0), (rt_, cuenta_("locomotive"), cuenta_("fluid-wagon")))
            q0_ = W.mod("revisa_tren", parada=ft_["parada"], nombre=tc_, item="crude-oil"); J.corre(4); q1_ = W.revisa_tren(tc_); mira("retren: el tren nuevo tiene combustible y horario, y viaja", not q1_[1] and "manual" not in q1_[0] and "no_path" not in q1_[0] and q0_.get("fuel", 0) > 0, (q0_, q1_))
            mata_(('e.type=="locomotive"', "true")); J.corre(.05); mal_ = W.revisa_tren(tc_)[1]; h0_ = W.mod("materiales"); rt_ = J.ejecuta({"action": "repair"}); h1_ = W.mod("materiales")
            mira("retren: con una sola locomotora perdida lo dice y repone solo esa", "repair" in mal_ and (cuenta_("locomotive"), cuenta_("fluid-wagon")) == (2, 2) and h0_.get("locomotive", 0) - h1_.get("locomotive", 0) == 1 and h0_.get("fluid-wagon", 0) == h1_.get("fluid-wagon", 0), (mal_, rt_, h0_.get("locomotive"), h1_.get("locomotive"), h0_.get("fluid-wagon"), h1_.get("fluid-wagon")))
            J.corre(3); mira("retren: y vuelve a funcionar", not W.revisa_tren(tc_)[1], W.revisa_tren(tc_)); rt_ = J.ejecuta({"action": "repair"}); mira("retren: sin nada roto no hace nada", rt_.startswith("NOT DONE"), rt_)
            # retren, aviso de Dot: con dos trenes y el que queda parado en la carga, el otro se repone en la descarga
            mata_(("true", "false")); ft_["trenes"] = 2; W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities_filtered{name="steel-chest",area={{%d,%d},{%d,%d}}}) do e.insert{name="locomotive",count=6} e.insert{name="fluid-wagon",count=6} end rcon.print(1)' % (caja_c[0], cy_ - 86, caja_c[2], cy_ - 83))
            rt_ = J.ejecuta({"action": "repair"}); mira("retren: dos trenes perdidos, uno en cada estación", (cuenta_("locomotive"), cuenta_("fluid-wagon")) == (4, 4), rt_)
            px_, py_ = ft_["parada"]; vivo_ = lambda: W.J(S + 'local o={} for _,e in pairs(s.find_entities_filtered{type="locomotive",position={%s,%s},radius=34}) do o[#o+1]=e.unit_number end table.sort(o) rcon.print(helpers.table_to_json(o))' % (px_, py_))
            W.L(S + 'for _,e in pairs(s.find_entities_filtered{type={"locomotive","fluid-wagon"},area={{%d,%d},{%d,%d}}}) do if math.abs(e.position.x-(%s))>34 or math.abs(e.position.y-(%s))>8 then e.die("enemy") end end rcon.print(1)' % (*caja_c, px_, py_)); v0_ = vivo_()
            rt_ = J.ejecuta({"action": "repair"}); mira("retren: el que falta va a la descarga y el otro ni se toca", "REPAIRED" in rt_ and (cuenta_("locomotive"), cuenta_("fluid-wagon")) == (4, 4) and len(v0_) == 2 and vivo_() == v0_, (rt_, v0_, vivo_(), cuenta_("locomotive")))
            rd_ = J.ejecuta({"action": "dismantle", "factory": tc_}); mira("cisterna: se desmonta entera", rd_.startswith("DISMANTLED") and not cuenta_("fluid-wagon") and not cuenta_("locomotive") and not cuenta_("train-stop") and cuenta_("storage-tank") == 1 and not W.F[pozo_].get("destino"), (rd_, [(n, cuenta_(n)) for n in ("fluid-wagon", "locomotive", "train-stop", "storage-tank", "pump")]))
    finally:
        W.F.clear(); W.F.update(Fc_); W.guarda()
        W.L(S + 'f.recipes["fluid-wagon"].enabled=true for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end rcon.print(1)' % caja_c); W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k in ("pipe", "pipe-to-ground", "pump", "storage-tank", "rail", "locomotive", "fluid-wagon", "cargo-wagon", "train-stop", "rail-signal", "rail-chain-signal", "fast-inserter", "inserter", "steel-chest", "medium-electric-pole", "big-electric-pole", "small-electric-pole")}); J.C.refresca(); W.caidos()
    # SEIS CIENCIAS: un bloque de laboratorios que recibe las seis, cada una por su carril
    l6x, l6y = int(x) - 200, int(y) + 1000; F6_ = dict(W.F); C6_ = ["automation", "logistic", "military", "chemical", "production", "utility"]; caja6 = (l6x - 60, l6y - 70, l6x + 160, l6y + 70)
    W.L(S + 'for i=-3,6 do for j=-3,3 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() f.chart(s,{{%d,%d},{%d,%d}}) for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) end for _,l in pairs(s.find_entities_filtered{type="lab",force=f}) do l.force="neutral" end rcon.print(1)' % (l6x, l6y, *caja6, *caja6, caja6[0], caja6[2], caja6[1], caja6[3]))
    W.L(S + 'local c=0 for n,q in pairs{lab=30,inserter=80,["long-handed-inserter"]=80,["fast-inserter"]=40,["transport-belt"]=3000,["underground-belt"]=200,splitter=20,["small-electric-pole"]=100,["medium-electric-pole"]=100} do while q>0 do local e=s.create_entity{name="steel-chest",position={%d+c,%d},force=f} c=c+1 local k=e.insert{name=n,count=q} q=q-k if k==0 then break end end end rcon.print(c)' % (l6x - 55, l6y - 65))
    fab6 = {}
    for i_, q_ in enumerate(C6_):      # seis fábricas de mentira: un cofre sin fondo y un brazo que echa la ciencia a su cinta
        X_, Y_ = l6x - 50, l6y - 40 + i_ * 9
        W.L(S + 'local X,Y=%d,%d local c=s.create_entity{name="infinity-chest",position={X+.5,Y+.5},force=f} c.set_infinity_container_filter(1,{name="%s-science-pack",count=200}) s.create_entity{name="fast-inserter",position={X+1.5,Y+.5},direction=12,force=f} for i=2,6 do s.create_entity{name="transport-belt",position={X+i+.5,Y+.5},direction=4,force=f} end s.create_entity{name="medium-electric-pole",position={X+1.5,Y+1.5},force=f} local e=s.create_entity{name="electric-energy-interface",position={X,Y+4},force=f} e.electric_buffer_size=1e9 e.power_production=1e7 e.energy=1e9 rcon.print(1)' % (X_, Y_, q_))
        fab6[q_] = W.nueva(clase="factory", item=q_ + "-science-pack", por_min=60, conectado=["power"], sale={"c": [X_ + 6, Y_], "d": 4, "tipo": "transport-belt"}, caja=[X_, Y_, X_ + 6, Y_ + 1], piezas=[["fast-inserter", X_ + 1.5, Y_ + .5], ["medium-electric-pole", X_ + 1.5, Y_ + 1.5]] + [["transport-belt", X_ + i + .5, Y_ + .5] for i in range(2, 7)])
    W.guarda(); J.C.refresca(); J.corre(.3); centro_ = W.centro
    luz6 = lambda: W.L(S + 'for _,p in pairs(s.find_entities_filtered{type="electric-pole",area={{%d,%d},{%d,%d}}}) do if s.count_entities_filtered{name="electric-energy-interface",position=p.position,radius=6}==0 then local q=s.find_non_colliding_position("electric-energy-interface",p.position,4,.5) if q then local e=s.create_entity{name="electric-energy-interface",position=q,force=f} e.electric_buffer_size=1e9 e.power_production=1e7 e.energy=1e9 end end end rcon.print(1)' % caja6)
    llevan_ = lambda: W.J(S + 'local o={} for _,l in pairs(s.find_entities_filtered{type="lab",force=f}) do local n=0 for _,i in pairs(l.get_inventory(defines.inventory.lab_input).get_contents()) do if i.count>0 then n=n+1 end end o[#o+1]=n end rcon.print(helpers.table_to_json(o))')
    try:
        W.centro = lambda: (l6x + 40, l6y)
        r6_ = J.ejecuta({"action": "labs", "count": 8}); b6_ = [n for n, q in W.F.items() if q["clase"] == "labs" and n not in F6_]
        mira("seis ciencias: pone el bloque", r6_.startswith("PLACED") and len(b6_) == 1 and len(llevan_()) == 8, r6_)
        if b6_:
            J.ejecuta({"action": "power", "factory": b6_[0]}); luz6(); R6_ = {q_: J.ejecuta({"action": "connect", "item": q_ + "-science-pack", "to": "labs"}) for q_ in C6_}
            mira("seis ciencias: las seis se conectan", all(r.startswith("CONNECTED") for r in R6_.values()), {k: r[:160] for k, r in R6_.items() if not r.startswith("CONNECTED")})
            J.corre(6); n6_ = llevan_(); mira("seis ciencias: cada laboratorio tiene las seis", len(n6_) == 8 and all(n >= 6 for n in n6_), n6_)
            mez_ = W.J(S + 'local o=0 for _,b in pairs(s.find_entities_filtered{type="transport-belt",force=f,area={{%d,%d},{%d,%d}}}) do for l=1,2 do local c=b.get_transport_line(l).get_contents() if #c>1 then o=o+1 end end end rcon.print(helpers.table_to_json{o})' % caja6)
            mira("seis ciencias: ningún carril lleva dos ciencias", mez_ == [0], mez_)
            rm_ = J.ejecuta({"action": "labs", "count": 6}); luz6(); J.corre(8); n6_ = llevan_(); mira("seis ciencias: los que se añaden también las reciben todas", len(n6_) == 14 and all(n >= 6 for n in n6_), (rm_, n6_))
            rd_ = J.ejecuta({"action": "dismantle", "factory": b6_[0]}); mira("seis ciencias: el bloque se desmonta", rd_.startswith("DISMANTLED"), rd_)
    finally:
        W.centro = centro_; W.F.clear(); W.F.update(F6_); W.guarda()
        W.L(S + 'for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end for _,l in pairs(s.find_entities_filtered{type="lab",force="neutral"}) do l.force=f end rcon.print(1)' % caja6)
        W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k in ("lab", "inserter", "long-handed-inserter", "fast-inserter", "transport-belt", "underground-belt", "splitter", "small-electric-pole", "medium-electric-pole")}); J.C.refresca(); W.caidos()
    # Cinco ciencias desbloqueadas y ninguna en uso bastan para un bloque ancho. Si ya tiene luz, power la confirma sin construir.
    from types import SimpleNamespace
    from factorio_ia.mundo import Mundo, NoSePuede, PASO
    Wa_ = Mundo.__new__(Mundo); Ea_ = []; Wa_.F = {}; Wa_.C = SimpleNamespace(d={"recetas": {"lab": {"ok": True}, "long-handed-inserter": {"ok": True}}})
    Wa_.J = lambda _: []; Wa_.guarda = lambda: None; Wa_.poste = lambda: ("small-electric-pole", 7.5, 2.5)
    Wa_.sitios = lambda *a, **k: [(0, 0)]; Wa_._enemigos = lambda: []; Wa_._mapa_labs = lambda c, e: SimpleNamespace(limites=c, lleno=set())
    Wa_._ciencias_labs = lambda: (set(), {q + "-science-pack" for q in C6_[:5]}, set())
    Wa_.construye = lambda ents, **k: Ea_.extend(ents) or {}
    ra_, _ = Wa_.laboratorios(2); na_, fa_ = next(iter(Wa_.F.items())); fa_["conectado"].append("power")
    Ba_ = {(e["x"], e["y"]) for e in Ea_ if e["name"] == "transport-belt"}
    La_ = {(e["x"], e["y"]): set() for e in Ea_ if e["name"] == "lab"}
    for e in Ea_:
        if e["name"] in ("inserter", "long-handed-inserter"):
            dx, dy = PASO[e["dir"]]; k = 1 if e["name"] == "inserter" else 2
            xa_, ya_ = e["x"] + k * dx, e["y"] + k * dy
            for lx_, ly_ in La_:
                if (xa_, ya_) in Ba_ and abs(e["x"] - k * dx - lx_) <= 1 and abs(e["y"] - k * dy - ly_) <= 1: La_[lx_, ly_].add(ya_)
    pa_ = len(Ea_); p_a = next(e for e in Ea_ if e["name"] == "small-electric-pole")
    Wa_.sin_poste = lambda _: []; Wa_.postes = lambda c, **k: [[fa_["caja"][0] - 1, p_a["y"], 1, 7.5, 2.5, 1], [p_a["x"], p_a["y"], 1, 7.5, 2.5, 1]]
    try: luz_a, gasto_a = Wa_.luz(na_)
    except NoSePuede as e: luz_a, gasto_a = str(e), {}
    mira("laboratorios: cinco ciencias desbloqueadas tienen carriles propios y power confirma la luz existente", ra_.startswith("PLACED") and len(La_) == 2 and all(len(cintas) >= 3 for cintas in La_.values()) and len(fa_["reserva"]) >= 6 and luz_a.startswith("CONNECTED") and not gasto_a and len(Ea_) == pa_, (ra_, La_, fa_["reserva"], luz_a))
    # RED PARTIDA: dos mitades con generadores, y la de la fábrica sin dar corriente (paneles de noche)
    rx_, ry_ = int(x) - 200, int(y) + 1500; Fr_ = dict(W.F); caja_r = (rx_ - 40, ry_ - 40, rx_ + 80, ry_ + 40)
    W.L(S + 'for i=-2,3 do for j=-2,2 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() f.chart(s,{{%d,%d},{%d,%d}}) for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) end rcon.print(1)' % (rx_, ry_, *caja_r, *caja_r, caja_r[0], caja_r[2], caja_r[1], caja_r[3]))
    hora_ = W.L(S + 'rcon.print(s.daytime)')
    try:
        W.L(S + 'local X,Y=%d,%d s.daytime=0.5 s.freeze_daytime=true local m=s.create_entity{name="assembling-machine-2",position={X+1.5,Y+1.5},force=f,recipe="iron-gear-wheel"} m.insert{name="iron-plate",count=50} s.create_entity{name="medium-electric-pole",position={X+3.5,Y+.5},force=f} s.create_entity{name="solar-panel",position={X+6.5,Y+1.5},force=f} s.create_entity{name="medium-electric-pole",position={X+8.5,Y+.5},force=f} s.create_entity{name="solar-panel",position={X+10.5,Y+1.5},force=f} s.create_entity{name="medium-electric-pole",position={X+40.5,Y+.5},force=f} s.create_entity{name="solar-panel",position={X+43.5,Y+1.5},force=f} local e=s.create_entity{name="electric-energy-interface",position={X+40,Y+4},force=f} e.electric_buffer_size=1e9 e.power_production=1e7 e.energy=1e9 local c=s.create_entity{name="steel-chest",position={X-10.5,Y+.5},force=f} c.insert{name="medium-electric-pole",count=30} rcon.print(1)' % (rx_, ry_))
        nr_ = W.nueva(clase="factory", item="iron-gear-wheel", por_min=60, conectado=["power"], caja=[rx_, ry_, rx_ + 4, ry_ + 3], piezas=[["assembling-machine-2", rx_ + 1.5, ry_ + 1.5], ["medium-electric-pole", rx_ + 3.5, ry_ + .5]]); W.guarda(); J.corre(.1)
        s0_ = W.sin_luz(nr_); rp_ = J.ejecuta({"action": "power", "factory": nr_}); J.corre(.1); s1_ = W.sin_luz(nr_)
        mira("red partida: power une las dos mitades y la corriente llega", len(s0_) == 1 and not s1_ and rp_.startswith("CONNECTED") and "joined again" in rp_, (s0_, rp_, s1_))
        rp_ = J.ejecuta({"action": "power", "factory": nr_}); mira("red partida: después no repite el arreglo", "already on the base network" in rp_ and "joined again" not in rp_, rp_)
        W.L(S + 'for _,e in pairs(s.find_entities_filtered{name="electric-energy-interface",area={{%d,%d},{%d,%d}}}) do e.destroy() end rcon.print(1)' % caja_r); J.corre(.1)
        rp_ = J.ejecuta({"action": "power", "factory": nr_}); mira("red partida: si nada da corriente, no dice que todo está bien", "no electricity arrives" in rp_ and "has everything it needs" not in rp_, rp_)
    finally:
        W.F.clear(); W.F.update(Fr_); W.guarda(); W.L(S + 's.freeze_daytime=false s.daytime=%s for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end rcon.print(1)' % (hora_, *caja_r))
        W.mod("cobra", q={"medium-electric-pole": W.mod("materiales").get("medium-electric-pole", 0)}); J.C.refresca(); W.caidos()
    # TRONCO: la línea de una fábrica es un ramal sin hueco y otra mina se une antes, en la cinta de la que sale
    tx_, ty_ = int(x) - 200, int(y) + 1500; Ft_ = dict(W.F); caja_t = (tx_ - 40, ty_ - 40, tx_ + 80, ty_ + 40)
    W.L(S + 'for i=-2,3 do for j=-2,2 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() f.chart(s,{{%d,%d},{%d,%d}}) for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) end rcon.print(1)' % (tx_, ty_, *caja_t, *caja_t, caja_t[0], caja_t[2], caja_t[1], caja_t[3]))
    try:
        # una cinta larga hacia el este con un divisor en X+30; su salida de abajo baja 3 casillas entre cofres y es la línea de la fábrica
        W.L(S + 'local X,Y=%d,%d local function b(n,x,y,d) return s.create_entity{name=n,position={x,y},direction=d,force=f} end for i=0,29 do b("transport-belt",X+i+.5,Y+.5,4) end b("splitter",X+30.5,Y+1,4) for i=31,40 do b("transport-belt",X+i+.5,Y+.5,4) end b("transport-belt",X+31.5,Y+1.5,8) for j=2,4 do b("transport-belt",X+31.5,Y+j+.5,8) end for j=2,4 do b("steel-chest",X+30.5,Y+j+.5,0) b("steel-chest",X+32.5,Y+j+.5,0) end for i=0,3 do b("transport-belt",X+i+.5,Y+15.5,4) end for i=0,29 do s.find_entities_filtered{name="transport-belt",position={X+i+.5,Y+.5}}[1].get_transport_line(1).insert_at_back{name="copper-ore",count=1} end local c=b("steel-chest",X-10.5,Y+.5,0) c.insert{name="transport-belt",count=200} c.insert{name="underground-belt",count=20} rcon.print(1)' % (tx_, ty_))
        ct_ = lambda P: [["transport-belt", a + .5, b + .5] for a, b in P]
        ft_a = W.nueva(clase="factory", item="copper-plate", por_min=60, conectado=["power", "copper-ore"], entra=[{"c": [tx_ + 31, ty_ + 4], "tipo": "transport-belt", "lados": {"1": "copper-ore"}, "mezcla": None}], lineas={"copper-ore": [[tx_ + 31, ty_ + j, 8] for j in (2, 3, 4)]}, caja=[tx_ + 28, ty_ + 5, tx_ + 36, ty_ + 9], piezas=[])
        ft_b = W.nueva(clase="mine", item="copper-ore", por_min=60, conectado=["power"], sale={"c": [tx_ + 40, ty_], "tipo": "transport-belt"}, destino="stock", ramas=[ft_a], caja=[tx_, ty_, tx_ + 2, ty_], piezas=ct_([(tx_ + i, ty_) for i in range(30)]))
        ft_c = W.nueva(clase="mine", item="copper-ore", por_min=60, conectado=["power"], sale={"c": [tx_ + 3, ty_ + 15], "tipo": "transport-belt"}, caja=[tx_, ty_ + 15, tx_ + 3, ty_ + 15], piezas=ct_([(tx_ + i, ty_ + 15) for i in range(4)])); W.guarda()
        rt_ = J.ejecuta({"action": "connect", "item": "copper-ore", "to": ft_a})
        mira("tronco: sin hueco en el ramal, la mina entra antes, en la cinta de la que sale", rt_.startswith("CONNECTED") and W.F[ft_c].get("destino") == ft_a and W.F[ft_c].get("via") == ft_b, rt_)
        W.L(S + 'for _,e in pairs(s.find_entities_filtered{type={"transport-belt","underground-belt","splitter"},area={{%d,%d},{%d,%d}}}) do e.clear_items_inside() end local c=s.create_entity{name="infinity-chest",position={%d-1.5,%d+15.5},force=f} c.set_infinity_container_filter(1,{name="copper-ore",count=50}) local l=s.create_entity{name="loader-1x1",position={%d-.5,%d+15.5},direction=4,force=f,type="output"} rcon.print(l and 1 or 0)' % (*caja_t, *((tx_, ty_) * 2))); J.corre(1.5)
        llega_ = W.L(S + 'local n=0 for j=2,4 do local e=s.find_entities_filtered{name="transport-belt",position={%d+31.5,%d+j+.5}}[1] n=n+e.get_item_count("copper-ore") end rcon.print(n)' % (tx_, ty_)); mira("tronco: y su mineral llega al ramal", int(llega_) >= 12, llega_)
    finally:
        W.F.clear(); W.F.update(Ft_); W.guarda(); W.L(S + 'for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end rcon.print(1)' % caja_t)
        W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k in ("transport-belt", "underground-belt", "copper-ore")}); J.C.refresca(); W.caidos()
    # NIDO QUE TAPA: clear_nests va primero a por lo que impide reponer piezas, aunque haya otro nido más cerca
    nx_, ny_ = int(x) - 200, int(y) + 1500; Fn_ = dict(W.F); caja_n = (nx_ - 60, ny_ - 60, nx_ + 220, ny_ + 60)
    dn_ = W.J(S + 'local o={f.get_ammo_damage_modifier("bullet"),f.get_turret_attack_modifier("gun-turret"),f.get_gun_speed_modifier("bullet")} f.set_ammo_damage_modifier("bullet",.6) f.set_turret_attack_modifier("gun-turret",.6) f.set_gun_speed_modifier("bullet",.8) rcon.print(helpers.table_to_json(o))')
    W.L(S + 'for i=-3,8 do for j=-3,3 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() f.chart(s,{{%d,%d},{%d,%d}}) for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) end rcon.print(1)' % (nx_, ny_, *caja_n, *caja_n, caja_n[0], caja_n[2], caja_n[1], caja_n[3]))
    try:
        W.L(S + 'local X,Y=%d,%d s.create_entity{name="iron-chest",position={X+.5,Y+.5},force=f} for i=0,2 do s.create_entity{name="transport-belt",position={X+150.5+i,Y+.5},direction=4,force=f} end s.create_entity{name="biter-spawner",position={X+45,Y},force="enemy"} s.create_entity{name="small-worm-turret",position={X+160,Y},force="enemy"} local c=s.create_entity{name="steel-chest",position={X-20.5,Y+.5},force=f} c.insert{name="gun-turret",count=20} c.insert{name="firearm-magazine",count=400} c.insert{name="transport-belt",count=20} rcon.print(1)' % (nx_, ny_))
        W.F["F992"] = {**base, "clase": "factory", "item": "iron-gear-wheel", "conectado": ["power"], "caja": [nx_, ny_, nx_ + 1, ny_ + 1], "piezas": [["iron-chest", nx_ + .5, ny_ + .5]] + [["transport-belt", nx_ + 150.5 + i, ny_ + .5] for i in range(3)]}; W.guarda()
        W.L(S + 'for _,e in pairs(s.find_entities_filtered{name="transport-belt",area={{%d,%d},{%d,%d}}}) do e.die("enemy") end rcon.print(1)' % (nx_ + 150, ny_, nx_ + 154, ny_ + 1)); J.corre(.05)
        ra_ = J.ejecuta({"action": "repair"}); rc_ = J.ejecuta({"action": "clear_nests", "near": "F992", "turrets": 8}); rb_ = J.ejecuta({"action": "repair"})
        quedan_ = W.J(S + 'local function n(t) return s.count_entities_filtered{name=t,force="enemy",area={{%d,%d},{%d,%d}}} end rcon.print(helpers.table_to_json{n("small-worm-turret"),n("biter-spawner"),s.count_entities_filtered{name="transport-belt",area={{%d,%d},{%d,%d}}}})' % (*caja_n, nx_ + 150, ny_, nx_ + 154, ny_ + 1))
        mira("nido que tapa: ataca al que impide reparar y repair repone las piezas", "clear_nests near F992" in ra_ and rc_.startswith("CLEARED") and quedan_ == [0, 1, 3], (ra_, rc_, rb_, quedan_))
    finally:
        W.F.clear(); W.F.update(Fn_); W.guarda(); W.L(S + 'f.set_ammo_damage_modifier("bullet",%s) f.set_turret_attack_modifier("gun-turret",%s) f.set_gun_speed_modifier("bullet",%s) rcon.print(1)' % tuple(dn_))
        W.L(S + 'for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end rcon.print(1)' % caja_n)
        W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k in ("gun-turret", "firearm-magazine", "transport-belt")}); J.C.refresca(); W.caidos()
    # SILO: se pone, se llena por tres cintas, se lanza y no pierde lo que lleva hecho
    six, siy = int(x) + 500, int(y) + 1000; Fs_ = dict(W.F); caja_s = (six - 60, siy - 60, six + 100, siy + 60); Is_ = ["processing-unit", "low-density-structure", "rocket-fuel"]
    W.L(S + 'for i=-3,5 do for j=-3,3 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() f.chart(s,{{%d,%d},{%d,%d}}) for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) end rcon.print(1)' % (six, siy, *caja_s, *caja_s, caja_s[0], caja_s[2], caja_s[1], caja_s[3]))
    W.L(S + 'local c=0 for n,q in pairs{["rocket-silo"]=1,inserter=30,["fast-inserter"]=30,["transport-belt"]=1500,["underground-belt"]=100,splitter=10,["small-electric-pole"]=100,["medium-electric-pole"]=100} do while q>0 do local e=s.create_entity{name="steel-chest",position={%d+c,%d},force=f} c=c+1 local k=e.insert{name=n,count=q} q=q-k if k==0 then break end end end rcon.print(c)' % (six - 55, siy - 55))
    for i_, q_ in enumerate(Is_):
        X_, Y_ = six - 50, siy - 30 + i_ * 12
        W.L(S + 'local X,Y=%d,%d local c=s.create_entity{name="infinity-chest",position={X+.5,Y+.5},force=f} c.set_infinity_container_filter(1,{name="%s",count=200}) s.create_entity{name="fast-inserter",position={X+1.5,Y+.5},direction=12,force=f} for i=2,6 do s.create_entity{name="transport-belt",position={X+i+.5,Y+.5},direction=4,force=f} end s.create_entity{name="medium-electric-pole",position={X+1.5,Y+1.5},force=f} local e=s.create_entity{name="electric-energy-interface",position={X,Y+4},force=f} e.electric_buffer_size=1e9 e.power_production=1e7 e.energy=1e9 rcon.print(1)' % (X_, Y_, q_))
        W.nueva(clase="factory", item=q_, por_min=60, conectado=["power"], sale={"c": [X_ + 6, Y_], "d": 4, "tipo": "transport-belt"}, caja=[X_, Y_, X_ + 6, Y_ + 1], piezas=[["fast-inserter", X_ + 1.5, Y_ + .5], ["medium-electric-pole", X_ + 1.5, Y_ + 1.5]] + [["transport-belt", X_ + i + .5, Y_ + .5] for i in range(2, 7)])
    W.guarda(); J.C.refresca(); J.corre(.3); centro_ = W.centro
    silos_ = lambda: W.J(S + 'local o={} for _,e in pairs(s.find_entities_filtered{name="rocket-silo",force=f}) do o[#o+1]=e.rocket_parts end rcon.print(helpers.table_to_json{n=#o,p=o[1] or -1,l=f.rockets_launched})')
    partes_ = lambda k: W.L(S + 's.find_entities_filtered{name="rocket-silo",force=f}[1].rocket_parts=%d rcon.print(1)' % k)
    try:
        W.centro = lambda: (six + 30, siy)
        rs_ = J.ejecuta({"action": "silo"}); ns_ = next((n for n, q in W.F.items() if n not in Fs_ and q["item"] == "rocket-part"), None)
        mira("silo: se pone uno, con tres entradas", rs_.startswith("PLACED") and bool(ns_) and silos_()["n"] == 1 and len(W.F[ns_]["entra"]) == 3, rs_)
        if ns_:
            q0_ = J.ejecuta({"action": "requirements", "item": "rocket-part", "per_min": 2}); mira("silo: requirements manda a la acción silo", "The user has to make" not in q0_ and "silo action" in q0_, q0_[-900:])
            rn_ = J.ejecuta({"action": "launch", "factory": ns_}); mira("silo: sin cohete no lanza y dice cuántas partes lleva", rn_.startswith("NOT DONE") and "0/100" in rn_, rn_)
            J.ejecuta({"action": "power", "factory": ns_}); W.L(S + 'for _,p in pairs(s.find_entities_filtered{type="electric-pole",area={{%d,%d},{%d,%d}}}) do if s.count_entities_filtered{name="electric-energy-interface",position=p.position,radius=6}==0 then local q=s.find_non_colliding_position("electric-energy-interface",p.position,4,.5) if q then local e=s.create_entity{name="electric-energy-interface",position=q,force=f} e.electric_buffer_size=1e9 e.power_production=1e7 e.energy=1e9 end end end rcon.print(1)' % caja_s)
            Rs_ = {i: J.ejecuta({"action": "connect", "item": i, "to": ns_}) for i in Is_}; mira("silo: las tres cintas se conectan", all(r.startswith("CONNECTED") for r in Rs_.values()), {k: r[:200] for k, r in Rs_.items()})
            J.corre(3); ps_ = silos_()["p"]; rf_ = J.ejecuta({"action": "inspect", "item": ns_}); mira("silo: fabrica partes y el informe las cuenta", ps_ >= 3 and "rocket parts" in rf_ and "/100" in rf_ and "nothing uses its output" not in rf_, (ps_, rf_))
            rd_ = J.ejecuta({"action": "dismantle", "factory": ns_}); mira("silo: con partes hechas no se desmonta", not rd_.startswith("DISMANTLED") and silos_()["n"] == 1 and silos_()["p"] >= ps_, rd_)
            partes_(99); J.corre(2); ri_ = J.ejecuta({"action": "inspect", "item": ns_}); mira("silo: avisa de que el cohete está listo", "use launch" in ri_ and "PROBLEM" not in ri_, ri_)
            l0_ = silos_()["l"]; rl_ = J.ejecuta({"action": "launch", "factory": ns_}); mira("silo: lanza el cohete y lo cuenta", rl_.startswith("LAUNCHED") and silos_()["l"] == l0_ + 1, (rl_, silos_()))
            otra_ = next(n for n, q in W.F.items() if q["item"] == "rocket-fuel" and n not in Fs_); ro_ = J.ejecuta({"action": "launch", "factory": otra_}); mira("silo: lo que no es un silo no se lanza", ro_.startswith("NOT DONE") and "silo" in ro_, ro_)
    finally:
        W.centro = centro_; W.F.clear(); W.F.update(Fs_); W.guarda()
        W.L(S + 'for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end rcon.print(1)' % caja_s)
        W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k in ("rocket-silo", "inserter", "fast-inserter", "transport-belt", "underground-belt", "splitter", "small-electric-pole", "medium-electric-pole", "processing-unit", "low-density-structure", "rocket-fuel")}); J.C.refresca(); W.caidos()
    # DOS ENTRADAS: si no cabe antes de la bifurcación, se une a la entrada que pasa hambre y lo avisa; repetir connect lleva lo que sobra a la que no recibe
    bx_, by_ = int(x) - 200, int(y) + 1500; Fb_ = dict(W.F); caja_b = (bx_ - 40, by_ - 40, bx_ + 80, by_ + 40); oc_ = W._ociosa
    W.L(S + 'for i=-2,3 do for j=-2,2 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() f.chart(s,{{%d,%d},{%d,%d}}) for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) end rcon.print(1)' % (bx_, by_, *caja_b, *caja_b, caja_b[0], caja_b[2], caja_b[1], caja_b[3]))
    try:
        # tronco de 10 casillas entre cofres, divisor en X+10, una rama recta hasta la entrada A (llena) y otra que baja 12 hasta la entrada B (vacía)
        W.L(S + 'local X,Y=%d,%d local function b(n,x,y,d) return s.create_entity{name=n,position={x,y},direction=d,force=f} end for i=0,9 do b("transport-belt",X+i+.5,Y+.5,4) end for i=-1,9 do b("steel-chest",X+i+.5,Y-.5,0) b("steel-chest",X+i+.5,Y+1.5,0) end b("steel-chest",X-.5,Y+.5,0) b("splitter",X+10.5,Y+1,4) for i=11,30 do b("transport-belt",X+i+.5,Y+.5,4) end for j=1,11 do b("transport-belt",X+11.5,Y+j+.5,8) end for i=11,30 do b("transport-belt",X+i+.5,Y+12.5,4) end for i=0,3 do b("transport-belt",X+16+i+.5,Y-9.5,4) end for i=11,30 do local e=s.find_entities_filtered{name="transport-belt",position={X+i+.5,Y+.5}}[1] for l=1,2 do for k=0,3 do e.get_transport_line(l).insert_at(k*.25+.1,{name="copper-ore",count=1}) end end end for i=12,15 do for j=-12,-8 do s.create_entity{name="copper-ore",position={X+i+.5,Y+j+.5},amount=5000} end end local m=b("burner-mining-drill",X+15,Y-9,4) m.get_fuel_inventory().insert{name="coal",count=5} local c=b("steel-chest",X-20.5,Y+.5,0) c.insert{name="transport-belt",count=300} c.insert{name="underground-belt",count=40} c.insert{name="splitter",count=5} rcon.print(1)' % (bx_, by_))
        ct_ = lambda P: [["transport-belt", a + .5, b + .5] for a, b in P]; bA_, bB_ = [bx_ + 30, by_], [bx_ + 30, by_ + 12]
        lin_ = [[bx_ + i, by_, 4] for i in range(10)] + [[bx_ + i, by_, 4] for i in range(11, 31)] + [[bx_ + 11, by_ + j, 8] for j in range(1, 12)] + [[bx_ + i, by_ + 12, 4] for i in range(11, 31)]
        fb_a = W.nueva(clase="factory", item="copper-plate", por_min=60, conectado=["power", "copper-ore"], entra=[{"c": c, "tipo": "transport-belt", "lados": {"1": "copper-ore"}, "mezcla": None} for c in (bA_, bB_)], lineas={"copper-ore": lin_}, caja=[bx_ + 32, by_, bx_ + 40, by_ + 12], piezas=[])
        pb_ = ct_([(bx_ + 16 + i, by_ - 10) for i in range(4)]); fb_n = W.nueva(clase="mine", item="copper-ore", por_min=60, conectado=["power"], sale={"c": [bx_ + 19, by_ - 10], "tipo": "transport-belt"}, caja=[bx_ + 16, by_ - 10, bx_ + 19, by_ - 10], piezas=list(pb_)); W.guarda()
        rb_ = J.ejecuta({"action": "connect", "item": "copper-ore", "to": fb_a}); en_ = [fb_n in W._duenos(c, "copper-ore") for c in (bA_, bB_)]
        mira("dos entradas: sin hueco antes de la bifurcación, se une a la que está vacía y lo avisa", rb_.startswith("CONNECTED") and en_ == [False, True] and "only 1 of the 2 inputs" in rb_, (rb_, en_))
        W.L(S + 'for _,p in pairs(helpers.json_to_table(%s)) do local e=s.find_entities_filtered{name="transport-belt",position=p,radius=.3}[1] if e then for l=1,2 do for k=0,3 do e.get_transport_line(l).insert_at(k*.25+.1,{name="copper-ore",count=1}) end end end end rcon.print(1)' % __import__("factorio_ia.mundo", fromlist=["x"]).texto_lua([p[1:3] for p in W.F[fb_n]["piezas"] if p[0] == "transport-belt"]))      # su cinta, llena
        J.corre(.3); W._ociosa = lambda k: k == fb_n; rb_ = J.ejecuta({"action": "connect", "item": "copper-ore", "to": fb_a}); en_ = [fb_n in W._duenos(c, "copper-ore") for c in (bA_, bB_)]
        mira("dos entradas: repetir connect lleva lo que sobra a la otra entrada", rb_.startswith("CONNECTED") and en_ == [True, True] and "not all of its copper-ore inputs" in rb_, (rb_, en_))
        rb_ = J.ejecuta({"action": "connect", "item": "copper-ore", "to": fb_a}); mira("dos entradas: con las dos servidas ya no pone más cintas", rb_.startswith("NOT DONE") and "already connected" in rb_, rb_)
    finally:
        W._ociosa = oc_; W.F.clear(); W.F.update(Fb_); W.guarda(); W.L(S + 'for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end rcon.print(1)' % caja_b)
        W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k in ("transport-belt", "underground-belt", "splitter", "copper-ore")}); J.C.refresca(); W.caidos()
    # POSTES QUE RODEAN: un lago en medio no deja sin luz a una construcción lejana; si está en una isla, dice dónde se corta y qué hacer
    qx_, qy_ = int(x) - 200, int(y) + 1500; Fq_ = dict(W.F); caja_q = (qx_ - 60, qy_ - 60, qx_ + 120, qy_ + 60)
    W.L(S + 'for i=-3,5 do for j=-3,3 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() f.chart(s,{{%d,%d},{%d,%d}}) for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) end local X,Y=%d,%d local t={} for i=20,50 do for j=-25,25 do t[#t+1]={name="water",position={X+i,Y+j}} end end s.set_tiles(t) rcon.print(1)' % (qx_, qy_, *caja_q, *caja_q, caja_q[0], caja_q[2], caja_q[1], caja_q[3], qx_, qy_))
    try:
        W.L(S + 'local X,Y=%d,%d s.create_entity{name="solar-panel",position={X+.5,Y+.5},force=f} s.create_entity{name="medium-electric-pole",position={X+2.5,Y+.5},force=f} s.create_entity{name="electric-mining-drill",position={X+70.5,Y+.5},force=f} s.create_entity{name="medium-electric-pole",position={X+68.5,Y+.5},force=f} local c=s.create_entity{name="steel-chest",position={X-20.5,Y+.5},force=f} c.insert{name="medium-electric-pole",count=100} rcon.print(1)' % (qx_, qy_))
        fq_ = W.nueva(clase="mine", item="iron-ore", por_min=30, conectado=[], sale={"c": [qx_ + 72, qy_], "tipo": "transport-belt"}, caja=[qx_ + 68, qy_ - 1, qx_ + 72, qy_ + 2], piezas=[["electric-mining-drill", qx_ + 70.5, qy_ + .5], ["medium-electric-pole", qx_ + 68.5, qy_ + .5]]); W.guarda()
        rq_ = J.ejecuta({"action": "power", "factory": fq_}); J.corre(.05); mira("postes: rodean un lago y la luz llega", rq_.startswith("CONNECTED") and not W.sin_poste(fq_) and len({p[2] for p in W.postes(caja_q)}) == 1, rq_)
        # ahora una isla: agua por los cuatro lados, más ancha que el cable
        W.L(S + 'local X,Y=%d,%d for _,e in pairs(s.find_entities_filtered{name="medium-electric-pole",area={{X-60,Y-60},{X+120,Y+60}}}) do if e.position.x<X+68 and e.position.x>X+3 or math.abs(e.position.y-Y)>5 or e.position.x>X+80 then e.destroy() end end local t={} for i=50,95 do for j=-25,25 do if i<62 or i>80 or j<-10 or j>10 then t[#t+1]={name="water",position={X+i,Y+j}} end end end s.set_tiles(t) rcon.print(1)' % (qx_, qy_))
        W.F[fq_]["conectado"] = []; W.F[fq_]["piezas"] = [["electric-mining-drill", qx_ + 70.5, qy_ + .5], ["medium-electric-pole", qx_ + 68.5, qy_ + .5]]; W.guarda(); n0_ = W.mod("materiales").get("medium-electric-pole", 0)
        rq_ = J.ejecuta({"action": "power", "factory": fq_}); mira("postes: en una isla dice dónde se corta y qué hacer, sin gastar", rq_.startswith("NOT DONE") and "stop around" in rq_ and "power_plant nearby" in rq_ and W.mod("materiales").get("medium-electric-pole", 0) == n0_, rq_)
    finally:
        W.F.clear(); W.F.update(Fq_); W.guarda(); W.L(S + 'for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) end rcon.print(1)' % (*caja_q, caja_q[0], caja_q[2], caja_q[1], caja_q[3]))
        W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k == "medium-electric-pole"}); J.C.refresca(); W.caidos()
    # VETA LEJANA: si cerca no cabe ni la mitad de la mina pedida, usa una veta conocida más lejos y lo dice; si se pide poco, se queda cerca
    zcx_, zcy_ = (int(v) for v in W.centro()); zn_ = (zcx_, zcy_ + 330); zl_ = (zcx_, zcy_ + 700); Fz_ = dict(W.F)
    piedra_ = W.J(S + 'local o={} for _,e in pairs(s.find_entities_filtered{name="stone"}) do o[#o+1]={e.position.x,e.position.y,e.amount} e.destroy() end rcon.print(helpers.table_to_json(o))') or []
    def limpia_z():
        for a, b in (zn_, zl_): W.L(S + 'for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end rcon.print(1)' % (a - 50, b - 40, a + 50, b + 40))
    try:
        for a, b in (zn_, zl_): W.L(S + 'for i=-2,2 do for j=-2,2 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() f.chart(s,{{%d,%d},{%d,%d}}) local t={} for i=-50,50 do for j=-40,40 do t[#t+1]={name="grass-1",position={%d+i,%d+j}} end end s.set_tiles(t) rcon.print(1)' % (a, b, a - 50, b - 40, a + 50, b + 40, a, b))
        limpia_z()
        W.L(S + 'for _,e in pairs(s.find_entities_filtered{name="stone"}) do e.destroy() end for i=0,2 do for j=0,2 do s.create_entity{name="stone",position={%d+i,%d+j},amount=9000} end end for i=-20,20 do for j=-6,6 do s.create_entity{name="stone",position={%d+i,%d+j},amount=9000} end end local c=s.find_entities_filtered{name="steel-chest",force=f}[1] local q=s.create_entity{name="steel-chest",position=s.find_non_colliding_position("steel-chest",c.position,40,1),force=f} for n,k in pairs{["electric-mining-drill"]=40,["transport-belt"]=300,["underground-belt"]=40,["small-electric-pole"]=40} do q.insert{name=n,count=k} end rcon.print(1)' % (*zn_, *zl_))
        rz_ = J.ejecuta({"action": "mine", "item": "stone", "per_min": 300}); nz_ = next((k for k in W.F if k not in Fz_), None)
        mira("mina: si cerca no cabe ni la mitad, va a la veta lejana y lo dice", rz_.startswith("PLACED") and nz_ and abs(W.F[nz_]["caja"][1] - zl_[1]) < 40 and W.F[nz_]["por_min"] >= 250 and "no room for a mine of that size nearer" in rz_, rz_)
        rz_ = J.ejecuta({"action": "mine", "item": "stone", "per_min": 30}); nz_ = list(W.F)[-1]; mira("mina: si se pide poco, se queda en la veta cercana", rz_.startswith("PLACED") and abs(W.F[nz_]["caja"][1] - zn_[1]) < 40, rz_)
    finally:
        limpia_z(); W.F.clear(); W.F.update(Fz_); W.guarda(); W.L(S + 'for _,q in pairs(%s) do s.create_entity{name="stone",position={q[1],q[2]},amount=q[3]} end rcon.print(1)' % ("{" + ",".join("{%s,%s,%s}" % tuple(q) for q in piedra_) + "}"))
        W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k in ("electric-mining-drill", "transport-belt", "underground-belt", "small-electric-pole")}); J.C.refresca(); W.caidos()
    # LASER: defend pone torretas láser con luz; las de balas llevan la mejor munición que haya; repair y feed las tratan bien
    vx_, vy_ = int(x) - 200, int(y) + 1500; Fv_ = dict(W.F); caja_v = (vx_ - 70, vy_ - 60, vx_ + 70, vy_ + 60)
    W.L(S + 'for i=-3,3 do for j=-3,3 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() f.chart(s,{{%d,%d},{%d,%d}}) for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) end rcon.print(1)' % (vx_, vy_, *caja_v, *caja_v, caja_v[0], caja_v[2], caja_v[1], caja_v[3]))
    W.L(S + 'local X,Y=%d,%d local e=s.create_entity{name="electric-energy-interface",position={X-40,Y},force=f} e.electric_buffer_size=1e9 e.power_production=1e7 e.energy=1e9 s.create_entity{name="solar-panel",position={X-40.5,Y+4.5},force=f} s.create_entity{name="medium-electric-pole",position={X-37.5,Y+2.5},force=f} s.create_entity{name="iron-chest",position={X+.5,Y+.5},force=f} for v=0,1 do s.create_entity{name="iron-chest",position={X+.5,Y+30.5+v*200*0},force=f} end local c=s.create_entity{name="steel-chest",position={X-50.5,Y+20.5},force=f} for n,k in pairs{["laser-turret"]=12,["gun-turret"]=12,["firearm-magazine"]=400,["piercing-rounds-magazine"]=65,["medium-electric-pole"]=60} do c.insert{name=n,count=k} end rcon.print(1)' % (vx_, vy_))
    luz_ = W.luz; hv_ = lambda: {k: W.mod("materiales").get(k, 0) for k in ("laser-turret", "gun-turret", "firearm-magazine", "piercing-rounds-magazine", "medium-electric-pole")}
    tv_ = lambda n: W.J(S + 'local o={} for _,p in pairs{%s} do local e=s.find_entities_filtered{type={"ammo-turret","electric-turret"},force=f,position=p,radius=.4}[1] if e then local i=e.type=="ammo-turret" and e.get_inventory(defines.inventory.turret_ammo).get_contents()[1] o[#o+1]={e.name,i and i.name or "-",i and i.count or 0,e.energy or 0} end end rcon.print(helpers.table_to_json(o))' % ",".join("{%s,%s}" % tuple(p[1:3]) for p in W.F[n]["piezas"] if "turret" in p[0])) or []
    try:
        fa_ = W.nueva(clase="factory", item="iron-gear-wheel", por_min=1, conectado=["power"], caja=[vx_, vy_, vx_ + 1, vy_ + 1], piezas=[["iron-chest", vx_ + .5, vy_ + .5]]); fb_ = W.nueva(clase="factory", item="iron-gear-wheel", por_min=1, conectado=["power"], caja=[vx_, vy_ + 30, vx_ + 1, vy_ + 31], piezas=[["iron-chest", vx_ + .5, vy_ + 30.5]]); W.guarda()
        from factorio_ia.mundo import NoSePuede as NoP_
        def falla_(n): raise NoP_("the poles cannot reach it")
        h0_ = hv_(); F0_ = set(W.F); W.luz = falla_; rv_ = J.ejecuta({"action": "defend", "factory": fa_, "turrets": 4, "kind": "laser-turret"}); W.luz = luz_
        mira("laser: si la luz no llega no deja nada a medias ni gasta", rv_.startswith("NOT DONE") and "poles cannot reach" in rv_ and hv_() == h0_ and set(W.F) == F0_ and W.L(S + 'rcon.print(s.count_entities_filtered{type="electric-turret",force=f,area={{%d,%d},{%d,%d}}})' % caja_v) == "0", (rv_, h0_, hv_()))
        rv_ = J.ejecuta({"action": "defend", "factory": fa_, "turrets": 4, "kind": "laser-turret"}); la_ = next((k for k in W.F if k not in F0_), None); J.corre(.2); h1_ = hv_(); q_ = tv_(la_) if la_ else []
        mira("laser: cuatro torretas láser con electricidad y sin gastar munición", rv_.startswith("PLACED") and len(q_) == 4 and all(v[0] == "laser-turret" and v[3] > 0 for v in q_) and h1_["laser-turret"] == 8 and h1_["firearm-magazine"] == 400 and h1_["piercing-rounds-magazine"] == 65 and "magazine" not in rv_ and "kW" in rv_, (rv_, q_, h1_))
        iv_ = J.ejecuta({"action": "inspect", "item": la_}); mira("laser: el estado las cuenta, sin hablar de munición ni de averías", "4 laser turrets" in iv_ and "4 standing" in iv_ and "magazine" not in iv_ and "PROBLEM" not in iv_ and la_ not in J.fallos(), iv_)
        rv_ = J.ejecuta({"action": "feed", "item": "firearm-magazine", "count": 10, "to": la_}); mira("laser: feed no les mete munición", rv_.startswith("NOT DONE") and "electric" in rv_ and hv_() == h1_, rv_)
        W.L(S + 'local n=0 for _,t in pairs{"electric-turret","electric-pole"} do for _,e in pairs(s.find_entities_filtered{type=t,force=f,area={{%d,%d},{%d,%d}}}) do if e.position.x>%d and (t=="electric-pole" or n<2) then n=n+1 e.die("enemy") end end end rcon.print(1)' % (*caja_v, vx_ - 34)); J.corre(.05)
        rv_ = J.ejecuta({"action": "repair"}); J.corre(.2); q_ = tv_(la_); mira("laser: repair las repone con su luz y sin munición", rv_.startswith("REPAIRED") and "laser-turret" in rv_ and "magazine" not in rv_ and len(q_) == 4 and all(v[3] > 0 for v in q_) and not W.sin_luz(la_), (rv_, q_))
        W.L(S + 'for _,e in pairs(s.find_entities_filtered{type={"electric-energy-interface","solar-panel"},area={{%d,%d},{%d,%d}}}) do e.destroy() end for _,e in pairs(s.find_entities_filtered{type="electric-turret",area={{%d,%d},{%d,%d}}}) do e.energy=0 end rcon.print(1)' % (*caja_v, *caja_v)); J.corre(.1)
        ma_ = J.fallos().get(la_, ""); mira("laser: sin electricidad es una avería y lo dice", "electricity" in ma_ or "power" in ma_, ma_)
        # la mejor munición que haya en la bolsa
        F1_ = set(W.F); rv_ = J.ejecuta({"action": "defend", "factory": fb_, "turrets": 4}); ga_ = next((k for k in W.F if k not in F1_), None); q_ = tv_(ga_) if ga_ else []; h2_ = hv_()
        mira("munición: defend carga la perforante que hay en la bolsa", rv_.startswith("PLACED") and "piercing-rounds-magazine" in rv_ and [v[:3] for v in q_] == [["gun-turret", "piercing-rounds-magazine", 10]] * 4 and h2_["piercing-rounds-magazine"] == 25 and h2_["firearm-magazine"] == 400, (rv_, q_, h2_))
        F1_ = set(W.F); rv_ = J.ejecuta({"action": "defend", "factory": fb_, "turrets": 4}); gb_ = next((k for k in W.F if k not in F1_), None); q_ = tv_(gb_) if gb_ else []; h3_ = hv_()
        mira("munición: si no hay perforante para todas, la normal, y no la fabrica", rv_.startswith("PLACED") and [v[:3] for v in q_] == [["gun-turret", "firearm-magazine", 10]] * 4 and h3_["piercing-rounds-magazine"] == 25 and h3_["firearm-magazine"] == 360, (rv_, q_, h3_))
        rv_ = J.ejecuta({"action": "feed", "item": "piercing-rounds-magazine", "count": 20, "to": gb_}); q_ = tv_(gb_); h4_ = hv_()
        mira("munición: feed cambia la normal por la perforante y la vieja vuelve a la bolsa", rv_.startswith("FED") and [v[1:3] for v in q_] == [["piercing-rounds-magazine", 5]] * 4 and h4_["piercing-rounds-magazine"] == 5 and h4_["firearm-magazine"] == 400, (rv_, q_, h4_))
        rv_ = J.ejecuta({"action": "feed", "item": "firearm-magazine", "count": 20, "to": ga_}); mira("munición: feed no cambia la buena por la mala", rv_.startswith("NOT DONE") and hv_() == h4_ and all(v[1] == "piercing-rounds-magazine" for v in tv_(ga_)), rv_)
    finally:
        W.luz = luz_; W.F.clear(); W.F.update(Fv_); W.guarda(); W.L(S + 'for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end rcon.print(1)' % caja_v)
        W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k in ("laser-turret", "gun-turret", "firearm-magazine", "piercing-rounds-magazine", "medium-electric-pole")}); J.C.refresca(); W.caidos()
    # POBRES: una fábrica nueva de ciencia va a los laboratorios que no la reciben, aunque su cinta ya la lleve, y no a los que van sobrados
    px_, py_ = int(x) - 900, int(y) + 1500; Fp_ = dict(W.F); caja_p = (px_ - 60, py_ - 40, px_ + 60, py_ + 40); cie_ = "automation-science-pack"; cl_ = W._cintas_labs
    W.L(S + 'for i=-3,3 do for j=-3,3 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() f.chart(s,{{%d,%d},{%d,%d}}) for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) rcon.print(1)' % (px_, py_, *caja_p, *caja_p, caja_p[0], caja_p[2], caja_p[1], caja_p[3]))
    # dos filas de 4 laboratorios sin luz: la del oeste (px-40) tiene cinta con esa ciencia y ninguno la tiene dentro; la del este (px+20), cinta vacía y laboratorios llenos
    W.L(S + 'local X,Y=%d,%d for v,x0 in pairs{X-40,X+20} do for i=0,3 do local l=s.create_entity{name="lab",position={x0+i*4+1.5,Y-10.5},force=f} if v==2 then l.insert{name="%s",count=5} end s.create_entity{name="inserter",position={x0+i*4+1.5,Y-8.5},direction=8,force=f} end for i=0,16 do s.create_entity{name="transport-belt",position={x0+i+.5,Y-7.5},direction=12,force=f} end end for j=-6,14 do s.create_entity{name="transport-belt",position={X-24.5,Y+j-.5},direction=0,force=f} end for _,b in pairs(s.find_entities_filtered{name="transport-belt",area={{X-26,Y-9},{X-23,Y+15}}}) do for l=1,2 do for k=0,3 do b.get_transport_line(l).insert_at(k*.25+.1,{name="%s",count=1}) end end end s.create_entity{name="transport-belt",position={X-22.5,Y-7.5},direction=12,force=f} for i=0,14 do local b=s.find_entity("transport-belt",{X-40+i+.5,Y-7.5}) for k=0,3 do b.get_transport_line(2).insert_at(k*.25+.1,{name="logistic-science-pack",count=1}) end end for i=0,5 do s.create_entity{name="transport-belt",position={X+i+.5,Y+20.5},direction=4,force=f} end local c=s.create_entity{name="steel-chest",position={X+40.5,Y+30.5},force=f} c.insert{name="transport-belt",count=600} c.insert{name="underground-belt",count=40} c.insert{name="splitter",count=5} rcon.print(1)' % (px_, py_, cie_, cie_))
    try:
        W._cintas_labs = lambda it: (lambda t_: {**t_, "g": [g for g in t_["g"] or [] if caja_p[0] <= g["cinta"][0][0] <= caja_p[2] and caja_p[1] <= g["cinta"][0][1] <= caja_p[3]]})(cl_(it))
        lp_ = W.nueva(clase="labs", item="research", por_min=4, conectado=["power", cie_], caja=[px_ - 40, py_ - 12, px_ - 22, py_ - 7], piezas=[["transport-belt", px_ - 24.5, py_ + j - .5] for j in range(-6, 15)], bocas_labs=[[px_ - 25, py_ - 8]], lineas={"research": [[px_ - 40 + i, py_ - 8, 12] for i in range(16)]})
        np_ = W.nueva(clase="factory", item=cie_, por_min=60, conectado=["power"], sale={"c": [px_ + 5, py_ + 20], "d": 4, "tipo": "transport-belt"}, caja=[px_, py_ + 20, px_ + 5, py_ + 21], piezas=[["transport-belt", px_ + i + .5, py_ + 20.5] for i in range(6)]); W.guarda(); J.corre(.05)
        gp_ = W._cintas_labs(cie_)["g"]; mira("pobres: el escenario tiene una fila sin ciencia en su cinta y otra sobrada", sorted((g["sin"], g["labs"], bool(g["tiene"])) for g in gp_) == [(0, 4, False), (4, 4, True)], gp_)
        rp_ = J.ejecuta({"action": "connect", "item": cie_, "to": "labs"})
        llega_ = W.J(S + 'local b=s.find_entity("transport-belt",{%d+.5,%d+.5}) local vis,cola,i={[b.unit_number]=true},{b},1 local si=false while cola[i] and i<3000 do local e=cola[i] i=i+1 if math.floor(e.position.x)==%d and math.floor(e.position.y)==%d then si=true end local I=e.belt_neighbours.inputs if e.type=="underground-belt" and e.belt_to_ground_type=="output" then I[#I+1]=e.underground_belt_neighbour end for _,q in pairs(I) do if not vis[q.unit_number] then vis[q.unit_number]=true cola[#cola+1]=q end end end rcon.print(helpers.table_to_json{si})' % (px_ - 40, py_ - 8, px_ + 5, py_ + 20))
        mira("pobres: la fábrica nueva se une a la línea de los que no la reciben", rp_.startswith("CONNECTED") and "4 of which had none" in rp_ and llega_ == [True] and "labs" in W.F[np_]["conectado"], (rp_, llega_))
        W.L(S + 'for i=0,16 do local b=s.find_entity("transport-belt",{%d+20+i+.5,%d-7.5}) for l=1,2 do for k=0,3 do b.get_transport_line(l).insert_at(k*.25+.1,{name="logistic-science-pack",count=1}) end end end rcon.print(1)' % (px_, py_))
        rp_ = J.ejecuta({"action": "connect", "item": cie_, "to": "labs"}); mira("pobres: si lo que falta es ciencia, no aconseja más laboratorios", rp_.startswith("NOT DONE") and "more labs would not help" in rp_ and "Use labs" not in rp_ and "60/min" in rp_, rp_)
    finally:
        W._cintas_labs = cl_; W.F.clear(); W.F.update(Fp_); W.guarda(); W.L(S + 'for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end rcon.print(1)' % caja_p)
        W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k in (cie_, "logistic-science-pack")}); J.C.refresca(); W.caidos()
    # CABALLO: una línea encajonada y vacía junto a otra llena de lo mismo: un divisor a caballo las junta; from elige la mina
    bx_, by_ = int(x) - 900, int(y) + 1700; Fb_ = dict(W.F); caja_b = (bx_ - 50, by_ - 30, bx_ + 50, by_ + 30)
    W.L(S + 'for i=-3,3 do for j=-3,3 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() f.chart(s,{{%d,%d},{%d,%d}}) for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) rcon.print(1)' % (bx_, by_, *caja_b, *caja_b, caja_b[0], caja_b[2], caja_b[1], caja_b[3]))
    # la de 'a' (y) va vacía entre la llena de carbón de 'b' (y-1) y una de hierro (y+1); las minas de carbón nuevas quedan al sur
    W.L(S + 'local X,Y=%d,%d local function cinta(x0,x1,y,it) for i=x0,x1 do s.create_entity{name="transport-belt",position={X+i+.5,Y+y+.5},direction=4,force=f} end if it then for _,b in pairs(s.find_entities_filtered{name="transport-belt",area={{X+x0,Y+y},{X+x1+1,Y+y+1}}}) do for l=1,2 do for k=0,3 do b.get_transport_line(l).insert_at(k*.25+.1,{name=it,count=1}) end end end end end cinta(-8,20,-1,"coal") cinta(0,20,0) cinta(0,20,1,"iron-ore") cinta(-10,-6,15) cinta(-10,-6,20) local c=s.create_entity{name="steel-chest",position={X+40.5,Y+25.5},force=f} c.insert{name="splitter",count=5} c.insert{name="transport-belt",count=300} c.insert{name="underground-belt",count=20} rcon.print(1)' % (bx_, by_))
    try:
        cb_ = lambda dy: [["transport-belt", bx_ + i + .5, by_ + dy + .5] for i in range(21)]; lb_ = lambda dy: [[bx_ + i, by_ + dy, 4] for i in range(21)]; mb_ = lambda dy, **k: W.nueva(clase="mine", item="coal", por_min=60, conectado=["power"], sale={"c": [bx_ + (-8 if dy < 5 else -6), by_ + dy], "d": 4, "tipo": "transport-belt"}, caja=[bx_ - 12, by_ + dy, bx_ - 11, by_ + dy + 1], piezas=[["transport-belt", bx_ + i + .5, by_ + dy + .5] for i in range(-10, -5)] if dy > 5 else [], **k)
        ab_ = W.nueva(clase="factory", item="iron-plate", por_min=60, conectado=["power", "coal"], entra=[{"c": [bx_ + 20, by_], "d": 4, "tipo": "transport-belt", "lados": {"1": "coal"}}], sale={"c": [bx_ + 30, by_], "d": 4, "tipo": "transport-belt"}, caja=[bx_ + 21, by_ - 1, bx_ + 30, by_ + 2], piezas=cb_(0), lineas={"coal": lb_(0)})
        bb_ = W.nueva(clase="factory", item="copper-plate", por_min=60, conectado=["power", "coal"], entra=[{"c": [bx_ + 20, by_ - 1], "d": 4, "tipo": "transport-belt", "lados": {"1": "coal"}}], sale={"c": [bx_ + 30, by_ - 5], "d": 4, "tipo": "transport-belt"}, caja=[bx_ + 21, by_ - 8, bx_ + 30, by_ - 1], piezas=cb_(-1), lineas={"coal": lb_(-1)})
        m1_ = mb_(-1, destino=bb_); m2_ = mb_(15); m3_ = mb_(20); W.guarda(); J.corre(.02)
        rb_ = J.ejecuta({"action": "connect", "item": "coal", "to": ab_, "from": m1_}); mira("from: una salida que ya va a otro sitio se rechaza", rb_.startswith("NOT DONE") and f"already goes to {bb_}" in rb_, rb_)
        rb_ = J.ejecuta({"action": "connect", "item": "coal", "to": ab_, "from": bb_}); mira("from: una fábrica que no hace eso se rechaza", rb_.startswith("NOT DONE") and "does not deliver coal" in rb_, rb_)
        rb_ = J.ejecuta({"action": "connect", "item": "coal", "to": ab_, "from": m2_}); J.corre(.3)
        q_ = W.J(S + 'local n=0 for _,b in pairs(s.find_entities_filtered{name="transport-belt",area={{%d,%d},{%d,%d}}}) do n=n+b.get_item_count("coal") end rcon.print(helpers.table_to_json{n=n,d=s.count_entities_filtered{name="splitter",area={{%d,%d},{%d,%d}}}})' % (bx_ + 10, by_, bx_ + 21, by_ + 1, *caja_b))
        mira("caballo: sin sitio al lado, un divisor la junta con la cinta llena vecina", rb_.startswith("CONNECTED") and "splitter" in rb_ and f"output of {m2_} is still free" in rb_ and q_["d"] == 1 and q_["n"] > 0 and ab_ in W.F[m1_].get("ramas", []) and not W.F[m2_].get("destino"), (rb_, q_))
        rb_ = J.ejecuta({"action": "connect", "item": "coal", "to": "stock", "from": m3_}); mira("from: con dos minas libres sale de la que se pide", rb_.startswith("CONNECTED") and W.F[m3_].get("destino") == "stock" and not W.F[m2_].get("destino"), rb_)
    finally:
        W.F.clear(); W.F.update(Fb_); W.guarda(); W.L(S + 'for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end rcon.print(1)' % caja_b)
        J.C.refresca(); W.caidos()
    # REPARA_YA: las torretas repuestas se cargan al ponerlas, antes de seguir con lo demás, y si siguen rompiendo cosas se para y se avisa
    ex_, ey_ = int(x) - 900, int(y) + 1900; Fe_ = dict(W.F); caja_e = (ex_ - 40, ey_ - 30, ex_ + 40, ey_ + 30); cons_ = W.construye
    W.L(S + 'for i=-3,3 do for j=-3,3 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() f.chart(s,{{%d,%d},{%d,%d}}) for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) rcon.print(1)' % (ex_, ey_, *caja_e, *caja_e, caja_e[0], caja_e[2], caja_e[1], caja_e[3]))
    W.L(S + 'local X,Y=%d,%d for i=0,9 do for _,j in pairs{0,5,10} do s.create_entity{name="transport-belt",position={X+i+.5,Y+j+.5},direction=4,force=f} end end for i=0,11 do s.create_entity{name="gun-turret",position={X-20+i*2,Y-10},force=f} end local c=s.create_entity{name="steel-chest",position={X+30.5,Y+25.5},force=f} for n,k in pairs{["gun-turret"]=12,["firearm-magazine"]=300,["transport-belt"]=100} do c.insert{name=n,count=k} end rcon.print(1)' % (ex_, ey_))
    W.L(S + 'for _,e in pairs(s.find_entities_filtered{force="enemy",area={{%d,%d},{%d,%d}}}) do e.destroy() end rcon.print(1)' % (ex_ - 130, ey_ - 130, ex_ + 130, ey_ + 130))      # sin nidos ni gusanos cerca: aquí se mira otra cosa
    mata_ = lambda j, tipo="transport-belt": W.L(S + 'for _,e in pairs(s.find_entities_filtered{name="%s",area={{%d,%d},{%d,%d}}}) do e.die("enemy") end rcon.print(1)' % (tipo, ex_ - 30, ey_ + j, ex_ + 25, ey_ + j + 1))
    tor_ = lambda: W.J(S + 'local n,v=0,0 for _,e in pairs(s.find_entities_filtered{name="gun-turret",force=f,area={{%d,%d},{%d,%d}}}) do n=n+1 if e.get_inventory(defines.inventory.turret_ammo).is_empty() then v=v+1 end end rcon.print(helpers.table_to_json{n,v})' % caja_e)
    try:
        W.repara() if W.caidos() else None
    except Exception: pass
    try:
        ga_ = W.nueva(clase="defence", item="firearm-magazine", por_min=12, conectado=["power"], caja=[ex_ - 21, ey_ - 11, ex_ + 3, ey_ - 9], piezas=[["gun-turret", ex_ - 20 + i * 2, ey_ - 10] for i in range(12)])
        cs_ = [W.nueva(clase="factory", item="iron-gear-wheel", por_min=1, conectado=["power"], caja=[ex_, ey_ + j, ex_ + 9, ey_ + j + 1], piezas=[["transport-belt", ex_ + i + .5, ey_ + j + .5] for i in range(10)]) for j in (0, 5, 10)]; W.guarda()
        mata_(-11, "gun-turret"); mata_(0); mata_(5); J.corre(.02); visto_ = []
        def mira_(E, *a, **k):
            r_ = cons_(E, *a, **k)
            if any("belt" in e["name"] and abs(e["y"] - ey_) < 12 and abs(e["x"] - ex_) < 12 for e in E):
                visto_.append(tor_())
                if len(visto_) == 1: W.mano_seg += 400; mata_(10); J.corre(.02)
            return r_
        W.construye = mira_; re_ = J.ejecuta({"action": "repair"}); W.construye = cons_
        mira("reparar: las doce torretas ya están cargadas antes de reponer lo demás", visto_ and visto_[0] == [12, 0], (visto_, re_[:600]))
        mira("reparar: si tras 5 minutos a mano siguen rompiendo, se para y dice qué queda", len(visto_) == 1 and "CUT SHORT after 7 minutes" in re_ and cs_[2] in re_.split("CUT SHORT")[1].split("meanwhile")[0] and cs_[1] in re_.split("not started:")[1], re_[:900])
        re_ = J.ejecuta({"action": "repair"}); mira("reparar: otra vez sigue donde se quedó", "CUT SHORT" not in re_ and not set(cs_) & set(W.caidos()), re_[:600])
    finally:
        W.construye = cons_; W.F.clear(); W.F.update(Fe_); W.guarda(); W.L(S + 'for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end rcon.print(1)' % caja_e)
        W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k in ("gun-turret", "firearm-magazine")}); J.C.refresca(); W.caidos()
    # COFRE_AL_LADO: con la salida ya ocupada, connect a stock pone un brazo y un cofre junto a la cinta, y la fábrica sigue sirviendo a los demás
    kx_, ky_ = int(x) - 900, int(y) + 2100; Fk_ = dict(W.F); caja_k = (kx_ - 40, ky_ - 30, kx_ + 50, ky_ + 30); gra_ = "engine-unit"
    W.L(S + 'for i=-3,3 do for j=-3,3 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() f.chart(s,{{%d,%d},{%d,%d}}) for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) for _,e in pairs(s.find_entities_filtered{force="enemy",area={{%d-130,%d-130},{%d+130,%d+130}}}) do e.destroy() end rcon.print(1)' % (kx_, ky_, *caja_k, *caja_k, caja_k[0], caja_k[2], caja_k[1], caja_k[3], kx_, ky_, kx_, ky_))
    # el arranque de la cinta va encajonado con piedra: el sitio está más adelante
    W.L(S + 'local X,Y=%d,%d for i=0,25 do s.create_entity{name="transport-belt",position={X+i+.5,Y+.5},direction=4,force=f} end for _,b in pairs(s.find_entities_filtered{name="transport-belt",area={{X,Y},{X+26,Y+1}}}) do for l=1,2 do for k=0,3 do b.get_transport_line(l).insert_at(k*.25+.1,{name="%s",count=1}) end end end for i=-1,12 do for _,j in pairs{-1,1} do s.create_entity{name="stone-wall",position={X+i+.5,Y+j+.5},force=f} end end local e=s.create_entity{name="electric-energy-interface",position={X+16,Y-8},force=f} e.electric_buffer_size=1e9 e.power_production=1e7 e.energy=1e9 s.create_entity{name="solar-panel",position={X+20.5,Y-8.5},force=f} s.create_entity{name="medium-electric-pole",position={X+18.5,Y-4.5},force=f} local c=s.create_entity{name="steel-chest",position={X+40.5,Y+25.5},force=f} for n,k in pairs{inserter=5,["iron-chest"]=5,["medium-electric-pole"]=20} do c.insert{name=n,count=k} end rcon.print(1)' % (kx_, ky_, gra_))
    try:
        kb_ = W.nueva(clase="factory", item="iron-gear-wheel", por_min=1, conectado=["power", gra_], entra=[{"c": [kx_ + 25, ky_], "d": 4, "tipo": "transport-belt", "lados": {"1": gra_}}], caja=[kx_ + 26, ky_ - 2, kx_ + 30, ky_ + 2], piezas=[])
        ka_ = W.nueva(clase="factory", item=gra_, por_min=60, conectado=["power"], sale={"c": [kx_, ky_], "d": 4, "tipo": "transport-belt"}, caja=[kx_ - 8, ky_ - 2, kx_ - 1, ky_ + 2], destino=kb_, piezas=[["transport-belt", kx_ + i + .5, ky_ + .5] for i in range(26)]); W.guarda(); J.corre(.02)
        hk_ = lambda: W.mod("materiales").get(gra_, 0); k0_ = hk_(); rk_ = J.ejecuta({"action": "connect", "item": gra_, "to": "stock"}); J.corre(.5); k1_ = hk_()
        mira("almacén: con la salida ocupada, un brazo y un cofre junto a la cinta", rk_.startswith("CONNECTED") and "beside the belt" in rk_ and k1_ - k0_ >= 15 and W.F[ka_].get("destino") == kb_ and any("chest" in p[0] for p in W.F[ka_]["piezas"]), (rk_, k0_, k1_))
        rk_ = J.ejecuta({"action": "connect", "item": gra_, "to": "stock", "from": ka_}); mira("almacén: un solo cofre por cinta", rk_.startswith("NOT DONE") and "already fill" in rk_, rk_)
        W.L(S + 'for _,e in pairs(s.find_entities_filtered{name="inserter",area={{%d,%d},{%d,%d}}}) do e.die("enemy") end rcon.print(1)' % caja_k); J.corre(.02); J.ejecuta({"action": "repair"}); k2_ = hk_(); W.L(S + 'local b=s.find_entities_filtered{name="transport-belt",area={{%d,%d},{%d,%d}}} for _,e in pairs(b) do for l=1,2 do for k=0,3 do e.get_transport_line(l).insert_at(k*.25+.1,{name="%s",count=1}) end end end rcon.print(1)' % (kx_, ky_, kx_ + 26, ky_ + 1, gra_)); J.corre(.3)
        mira("almacén: si rompen el brazo, repair lo repone y sigue guardando", hk_() - k2_ >= 8, (k2_, hk_()))
        rk_ = J.ejecuta({"action": "dismantle", "factory": ka_}); mira("almacén: al desmontar se va también el cofre", rk_.startswith("DISMANTLED") and W.L(S + 'rcon.print(s.count_entities_filtered{name={"iron-chest","inserter"},area={{%d,%d},{%d,%d}}})' % caja_k) == "0", rk_)
    finally:
        W.F.clear(); W.F.update(Fk_); W.guarda(); W.L(S + 'for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end rcon.print(1)' % caja_k)
        W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k in (gra_, "stone-wall")}); J.C.refresca(); W.caidos()
    # RESERVA DE OLEADAS: clear_nests lo fabrica todo antes de la primera, y si pierde dice cuántos bichos había y qué munición usó; wait puede seguir aunque ataquen
    Fn_ = dict(W.F); corn_ = J.corre; consn_ = W.construye; nx_, ny_ = int(x) + 1500, int(y) - 1500; caja_n = (nx_ - 100, ny_ - 80, nx_ + 80, ny_ + 80); olas_n = []
    tira_n = lambda: W.mod("cobra", q={i: n for i, n in W.mod("materiales").items() if i in ("gun-turret", "firearm-magazine", "piercing-rounds-magazine")})
    dan_ = W.J(S + 'local o={f.get_ammo_damage_modifier("bullet"),f.get_turret_attack_modifier("gun-turret"),f.get_gun_speed_modifier("bullet")} f.set_ammo_damage_modifier("bullet",0) f.set_turret_attack_modifier("gun-turret",0) f.set_gun_speed_modifier("bullet",0) rcon.print(helpers.table_to_json(o))')
    try:
        tira_n(); W.L(S + 'local X,Y=%d,%d s.request_to_generate_chunks({X,Y},7) s.force_generate_chunk_requests() for _,e in pairs(s.find_entities_filtered{force="enemy",position={X,Y},radius=330}) do e.destroy() end for v=1,2 do for _,e in pairs(s.find_entities{{X-100,Y-80},{X+80,Y+80}}) do if e.valid and e.type~="character" then e.destroy() end end end local t={} for i=-100,80 do for j=-80,80 do t[#t+1]={name="grass-1",position={X+i,Y+j}} end end s.set_tiles(t) for i=0,7 do s.create_entity{name="biter-spawner",position={X+(i%%4)*8,Y+math.floor(i/4)*8},force="enemy"} end for i=1,60 do local p=s.find_non_colliding_position("big-biter",{X-6,Y},20,1) if p then s.create_entity{name="big-biter",position=p,force="enemy"} end end s.create_entity{name="iron-chest",position={X-70.5,Y+.5},force=f} f.chart(s,{{X-100,Y-80},{X+80,Y+80}}) local c=s.create_entity{name="steel-chest",position={X-90.5,Y+60.5},force=f} c.insert{name="iron-plate",count=4000} c.insert{name="copper-plate",count=800} rcon.print(1)' % (nx_, ny_))
        W.F["F993"] = {**base, "clase": "factory", "item": "iron-gear-wheel", "conectado": ["power"], "caja": [nx_ - 71, ny_, nx_ - 70, ny_ + 1], "piezas": [["iron-chest", nx_ - 70.5, ny_ + .5]]}; W.guarda()
        def espia_o(E, *a, **q):
            r_ = consn_(E, *a, **q)
            if q.get("ataque"): olas_n.append(round(W.mano_seg))
            return r_
        W.construye = espia_o; rn_ = J.ejecuta({"action": "clear_nests", "near": "F993", "turrets": 4}); W.construye = consn_
        mira("nidos: lo de varias oleadas se fabrica antes de la primera, sin parar entre una y otra", len(olas_n) >= 2 and olas_n[0] > 60 and olas_n[1] == olas_n[0], (olas_n, rn_[:500]))
        mira("nidos: si pierde, dice cuántos bichos había, la munición y que caben más torretas", rn_.startswith("STOPPED") and "biters and spitters around the last wave of 4 turrets" in rn_ and "when stock has 40 for a wave (there are 0)" in rn_ and "up to 20" in rn_, rn_[:900])
        W.L(S + 'for _,e in pairs(s.find_entities_filtered{force="enemy",position={%d,%d},radius=330}) do e.destroy() end for i=1,6 do s.create_entity{name="iron-chest",position={%d+i,%d+.5},force=f} end rcon.print(1)' % (nx_, ny_, nx_ - 60, ny_)); W.F["F993"]["piezas"] += [["iron-chest", nx_ - 60 + i + .5, ny_ + .5] for i in range(1, 7)]; W.guarda(); J.corre(.02); W.caidos(); quien_ = [1]
        def rompe_(m, *a):
            t_ = corn_(.05); W.L(S + 'local e=s.find_entity("iron-chest",{%d+.5,%d+.5}) if e then e.die("enemy") end rcon.print(1)' % (nx_ - 60 + quien_[0], ny_)); quien_[0] += 1; return t_ + corn_(m - .05, *a)
        J.corre = rompe_; w1_ = J.ejecuta({"action": "wait", "minutes": 1}); w2_ = J.ejecuta({"action": "wait", "minutes": 1, "keep_waiting": True}); J.corre = corn_
        mira("wait: se corta si atacan, y con keep_waiting pasa todos los minutos y cuenta lo perdido", w1_.startswith("THE WAIT WAS CUT SHORT") and "F993" in w1_[:200] and w2_.startswith("1 minutes passed. Meanwhile something destroyed pieces of") and "F993" in w2_[:200], (w1_[:200], w2_[:200]))
    finally:
        J.corre = corn_; W.construye = consn_; W.F.clear(); W.F.update(Fn_); W.guarda(); tira_n(); W.L(S + 'f.set_ammo_damage_modifier("bullet",%s) f.set_turret_attack_modifier("gun-turret",%s) f.set_gun_speed_modifier("bullet",%s) rcon.print(1)' % tuple(dan_))
        W.L(S + 'for _,e in pairs(s.find_entities_filtered{force="enemy",position={%d,%d},radius=330}) do e.destroy() end for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end rcon.print(1)' % (nx_, ny_, *caja_n)); W.caidos(); J._rotas = set(W.caidos()); J.C.refresca()
    # CARGAR TODAS: feed a "turrets" carga de una vez las de todas las construcciones, primero las más vacías; y el estado dice que falta luz aunque la fábrica no haya hecho nada todavía
    cx9_, cy9_ = int(x) - 900, int(y) + 2300; Fc_ = dict(W.F); caja_9 = (cx9_ - 40, cy9_ - 30, cx9_ + 40, cy9_ + 30)
    W.L(S + 'for i=-3,3 do for j=-3,3 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() f.chart(s,{{%d,%d},{%d,%d}}) for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) for _,e in pairs(s.find_entities_filtered{force="enemy",area={{%d-130,%d-130},{%d+130,%d+130}}}) do e.destroy() end rcon.print(1)' % (cx9_, cy9_, *caja_9, *caja_9, caja_9[0], caja_9[2], caja_9[1], caja_9[3], cx9_, cy9_, cx9_, cy9_))
    W.L(S + 'local X,Y=%d,%d for i=0,3 do for _,j in pairs{0,10} do local e=s.create_entity{name="gun-turret",position={X+i*3,Y+j},force=f} if j==10 then e.insert{name="firearm-magazine",count=8} end end end s.create_entity{name="assembling-machine-1",position={X-20.5,Y+.5},force=f,recipe="iron-gear-wheel"} s.create_entity{name="small-electric-pole",position={X-18.5,Y+.5},force=f} local c=s.create_entity{name="steel-chest",position={X+30.5,Y+25.5},force=f} c.insert{name="firearm-magazine",count=200} rcon.print(1)' % (cx9_, cy9_))
    try:
        W.F.clear(); pz_ = lambda j: [["gun-turret", cx9_ + i * 3, cy9_ + j] for i in range(4)]
        d1_ = W.nueva(clase="defence", item="firearm-magazine", por_min=4, conectado=["power"], caja=[cx9_ - 1, cy9_ - 1, cx9_ + 10, cy9_ + 1], piezas=pz_(0)); d2_ = W.nueva(clase="defence", item="firearm-magazine", por_min=4, conectado=["power"], caja=[cx9_ - 1, cy9_ + 9, cx9_ + 10, cy9_ + 11], piezas=pz_(10))
        fp_ = W.nueva(clase="factory", item="iron-gear-wheel", por_min=10, conectado=["power", "iron-plate"], caja=[cx9_ - 22, cy9_ - 1, cx9_ - 18, cy9_ + 2], piezas=[["assembling-machine-1", cx9_ - 20.5, cy9_ + .5], ["small-electric-pole", cx9_ - 18.5, cy9_ + .5]]); W.guarda(); J.corre(.05)
        fl_ = J.fallos(); mira("estado: a una fábrica nueva sin luz se le dice que no tiene luz, no solo que no ha hecho nada", "no electricity" in fl_.get(fp_, ""), fl_)
        mira("estado: las torretas sin balas dicen cómo cargarlas todas de una vez", '"turrets"' in fl_.get(d1_, "") and d2_ not in fl_, fl_)
        rf_ = J.ejecuta({"action": "feed", "item": "firearm-magazine", "count": 48, "to": "turrets"}); v1_, v2_ = W.torretas(d1_), W.torretas(d2_)
        mira("feed: a turrets carga las de todas las construcciones, primero las vacías", rf_.startswith("FED 48 firearm-magazine") and "into 8 machines" in rf_ and v1_["balas"] == 40 and v2_["balas"] == 40, (rf_, v1_, v2_))
    finally:
        W.F.clear(); W.F.update(Fc_); W.guarda(); W.L(S + 'for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end rcon.print(1)' % caja_9); W.mod("cobra", q={k: n for k, n in W.mod("materiales").items() if k == "firearm-magazine"}); J.C.refresca(); W.caidos()
    # CASILLA GUARDADA: la entrada guarda libre su paso, y la cinta que va a ella tiene que poder usarlo; si de verdad no hay paso, se dice sin recorrer el mapa cien veces
    import math
    vx_, vy_ = int(x) - 200, int(y) + 2300; Fv_ = dict(W.F); caja_v = (vx_ - 60, vy_ - 40, vx_ + 60, vy_ + 40); from factorio_ia import mundo as mun_; larga_ = mun_.Mapa.larga; veces_ = []
    W.L(S + 'for i=-3,3 do for j=-3,3 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() f.chart(s,{{%d,%d},{%d,%d}}) for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) rcon.print(1)' % (vx_, vy_, *caja_v, *caja_v, caja_v[0], caja_v[2], caja_v[1], caja_v[3]))
    try:
        W.L(S + 'for i=0,8 do s.create_entity{name="transport-belt",position={%d+i+.5,%d+.5},direction=4,force=f} end for _,d in pairs{{-1,1},{1,1}} do s.create_entity{name="iron-chest",position={%d+.5+d[1],%d+.5+d[2]},force=f} end rcon.print(1)' % (vx_, vy_, vx_, vy_))
        W.nueva(clase="factory", item="iron-gear-wheel", por_min=1, conectado=["power"], entra=[{"c": [vx_ + 9, vy_], "tipo": "transport-belt", "lados": {"1": "copper-plate", "2": "copper-plate"}, "mezcla": [vx_, vy_]}], caja=[vx_ + 9, vy_ - 2, vx_ + 13, vy_ + 2], piezas=[])
        mt_ = [((vx_, vy_ - 1), 8), ((vx_, vy_ + 1), 0)]; og_ = ((vx_ - 50, vy_ - 10), 4)
        def cuenta_(self, *a, **k): veces_.append(1); return larga_(self, *a, **k)
        mun_.Mapa.larga = cuenta_
        try: r_ = {(math.floor(e["x"]), math.floor(e["y"])) for e in W.lleva("copper-plate", mt_, og_)[0]}
        except Exception as e: r_ = str(e)
        mira("connect: la casilla guardada delante de una entrada la usa su propia cinta", isinstance(r_, set) and (vx_, vy_ + 2) in r_, r_)
        W.L(S + 's.create_entity{name="iron-chest",position={%d+.5,%d+.5},force=f} rcon.print(1)' % (vx_, vy_ + 2)); veces_.clear()
        try: W.lleva("copper-plate", mt_, og_); r_ = "ok"
        except Exception as e: r_ = str(e)
        mira("connect: a una entrada tapada dice que no a la primera, sin probar desde cada casilla", "no free path" in r_ and len(veces_) <= 8, (r_, len(veces_)))
    finally:
        mun_.Mapa.larga = larga_; W.F.clear(); W.F.update(Fv_); W.guarda(); W.L(S + 'for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end rcon.print(1)' % caja_v)
    # TUBO PISADO: en este mapa el buscador abarataba un tramo y el camino pasaba dos veces por la misma casilla, con el tubo cortado ahí
    import random as rnd_
    from factorio_ia.unir import Plano as Pl_
    pis_ = []
    for k_ in range(80, 100):
        r_ = rnd_.Random(k_); P_ = Pl_(); P_.limites = (0, 0, 44, 30); a_, b_ = (1, r_.randint(1, 29)), (43, r_.randint(1, 29))
        for _ in range(r_.randint(10, 60)): p_ = r_.randint(3, 41), r_.randint(0, 30); q_ = r_.choice(((1, 0), (0, 1))); P_.lleno |= {(p_[0] + q_[0] * i, p_[1] + q_[1] * i) for i in range(r_.randint(1, 14))}
        P_.lleno -= {a_, b_}
        try: P_.tubo("water", {a_}, {b_}, "water")
        except Exception: continue
        if max(Counter((e["x"], e["y"]) for e in P_.ents).values()) > 1: pis_.append(k_)
    mira("tubos: ninguna tubería pone dos piezas en la misma casilla", not pis_, pis_)
    # MUROS: torretas lanzallamas con petróleo por tubo, y muros que cierran de verdad y dejan pasar lo que ya había
    import math
    vx_, vy_ = int(x) - 200, int(y) + 1900; Fv_ = dict(W.F); caja_v = (vx_ - 70, vy_ - 70, vx_ + 70, vy_ + 70)
    W.L(S + 'for i=-3,3 do for j=-3,3 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() f.chart(s,{{%d,%d},{%d,%d}}) for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end for _,e in pairs(s.find_entities_filtered{position={%d,%d},radius=220,force="enemy"}) do e.destroy() end local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) rcon.print(1)' % (vx_, vy_, *caja_v, *caja_v, vx_, vy_, caja_v[0], caja_v[2], caja_v[1], caja_v[3]))
    W.L(S + 'local X,Y=%d,%d for _,d in pairs{{.5,.5},{.5,40.5},{.5,-39.5}} do s.create_entity{name="iron-chest",position={X+d[1],Y+d[2]},force=f} end local e=s.create_entity{name="infinity-pipe",position={X-50.5,Y+.5},force=f} e.set_infinity_pipe_filter{name="crude-oil",percentage=1} for i=1,6 do s.create_entity{name="pipe",position={X-50.5+i,Y+.5},force=f} end for i=-20,20 do s.create_entity{name="transport-belt",position={X+i+.5,Y-36.5},direction=4,force=f} end for i=-10,9 do s.create_entity{name="straight-rail",position={X-3,Y-39+i*2},direction=0,force=f} end local n=s.create_entity{name="biter-spawner",position={X+62,Y+.5},force="enemy"} n.disabled_by_script=true local c=s.create_entity{name="steel-chest",position={X-60.5,Y+20.5},force=f} for n,k in pairs{["flamethrower-turret"]=6,["gun-turret"]=4,["firearm-magazine"]=100,["stone-wall"]=900,["gate"]=20,["pipe"]=200,["pipe-to-ground"]=40} do c.insert{name=n,count=k} end rcon.print(1)' % (vx_, vy_)); J.corre(.05)
    cosas_ = ("flamethrower-turret", "gun-turret", "firearm-magazine", "stone-wall", "gate", "pipe", "pipe-to-ground"); hm_ = lambda: {k: (W.mod("materiales") or {}).get(k, 0) for k in cosas_}
    fuego_ = lambda: W.J(S + 'local o={} for _,e in pairs(s.find_entities_filtered{type="fluid-turret",force=f,area={{%d,%d},{%d,%d}}}) do local q=e.get_fluid(1) o[#o+1]={e.position.x,e.position.y,e.direction,q and q.name or "-",q and q.amount or 0} end rcon.print(helpers.table_to_json(o))' % caja_v) or []
    def cierra_(n, fuera=()):
        """¿Está encerrada esa construcción? Desde sus piezas, andando en las ocho direcciones sin pisar muros ni puertas, no se llega lejos."""
        M_ = {tuple(q) for q in W.J(S + 'local o={} for _,e in pairs(s.find_entities_filtered{type={"wall","gate"},force=f,area={{%d,%d},{%d,%d}}}) do o[#o+1]={math.floor(e.position.x),math.floor(e.position.y)} end rcon.print(helpers.table_to_json(o))' % caja_v) or []} | set(fuera)
        p_ = [(math.floor(q[1]), math.floor(q[2])) for q in W.F[n]["piezas"] if "turret" in q[0] or "chest" in q[0]]; v_ = set(p_); pila_ = list(p_)
        while pila_:
            a_, b_ = pila_.pop()
            if max(abs(a_ - p_[0][0]), abs(b_ - p_[0][1])) > 34: return False
            for i_ in (-1, 0, 1):
                for j_ in (-1, 0, 1):
                    if (q_ := (a_ + i_, b_ + j_)) not in v_ and q_ not in M_: v_.add(q_); pila_.append(q_)
        return bool(M_)
    nuevo_ = lambda a: (lambda antes, r: (r, next((k for k in W.F if k not in antes), None)))(set(W.F), J.ejecuta(a))
    try:
        fa_, fb_, fc_ = (W.nueva(clase="factory", item="iron-gear-wheel", por_min=1, conectado=["power"], caja=[vx_, vy_ + d, vx_ + 1, vy_ + 1 + d], piezas=[["iron-chest", vx_ + .5, vy_ + .5 + d]]) for d in (0, 40, -40)); W.guarda(); h0_ = hm_()
        rv_, la_ = nuevo_({"action": "defend", "factory": fa_, "turrets": 3, "kind": "flamethrower-turret"}); J.corre(.05); q_ = fuego_(); h1_ = hm_()
        mira("lanzallamas: tres, mirando hacia el nido y sin gastar cargadores", rv_.startswith("PLACED") and len(q_) == 3 and all(v[2] == 4 for v in q_) and h1_["flamethrower-turret"] == 3 and h1_["firearm-magazine"] == h0_["firearm-magazine"] and "crude-oil" in rv_ and "magazine" not in rv_, (rv_, q_, h1_))
        if la_:
            iv_ = J.ejecuta({"action": "inspect", "item": la_}); mira("lanzallamas: dice que le falta el fluido y cuáles sirven", all(k in iv_ for k in ("crude-oil", "heavy-oil", "light-oil", "not connected")) and "magazine" not in iv_ and "electric" not in iv_ and la_ in J.fallos(), iv_)
            h1_ = hm_(); rv_ = J.ejecuta({"action": "feed", "item": "firearm-magazine", "count": 10, "to": la_}); rw_ = J.ejecuta({"action": "power", "factory": la_}); mira("lanzallamas: ni cargadores ni luz", rv_.startswith("NOT DONE") and rw_.startswith("NOT DONE") and hm_() == h1_, (rv_, rw_))
            rv_, ma_ = nuevo_({"action": "wall", "factory": la_, "layers": 2}); cer_ = cierra_(la_); n_ = h1_["stone-wall"] - hm_()["stone-wall"]
            mira("muro: dos capas que cierran del todo y se pagan", rv_.startswith("PLACED") and ma_ and cer_ and W.F[ma_]["clase"] == "wall" and n_ == sum(p[0] == "stone-wall" for p in W.F[ma_]["piezas"]) > 40, (rv_, cer_, n_))
            mira("muro: deja dos casillas libres hasta lo que rodea", bool(ma_) and min((max(abs(p[1] - t[1]), abs(p[2] - t[2])) for p in W.F[ma_]["piezas"] for t in W.F[la_]["piezas"] if "turret" in t[0]), default=0) >= 3.4, rv_)
            rv_ = J.ejecuta({"action": "connect", "item": "crude-oil", "to": la_}); J.corre(.5); q_ = fuego_()
            mira("lanzallamas: connect les lleva petróleo por debajo del muro, que sigue cerrado", rv_.startswith("CONNECTED") and len(q_) == 3 and all(v[3] == "crude-oil" and v[4] > 0 for v in q_) and cierra_(la_) and la_ not in J.fallos(), (rv_, q_, J.fallos().get(la_)))
            rv_ = J.ejecuta({"action": "connect", "item": "light-oil", "to": la_}); mira("lanzallamas: no mezcla dos fluidos", rv_.startswith("NOT DONE"), rv_)
            W.L(S + 'for i=-2,2 do s.create_entity{name="medium-biter",position={%d,%d+i*2},force="enemy"} end rcon.print(1)' % (vx_ + 38, vy_)); J.corre(.5)
            viv_ = W.L(S + 'rcon.print(s.count_entities_filtered{name="medium-biter",area={{%d,%d},{%d,%d}}})' % caja_v); mira("lanzallamas: queman de verdad a los que vienen", viv_ == "0", viv_)
            W.L(S + 'local e=s.find_entities_filtered{type="fluid-turret",force=f,area={{%d,%d},{%d,%d}}}[1] e.die("enemy") for i,e in pairs(s.find_entities_filtered{name="stone-wall",force=f,area={{%d,%d},{%d,%d}},limit=5}) do e.die("enemy") end rcon.print(1)' % (*caja_v, *caja_v)); J.corre(.05); iv_ = J.ejecuta({"action": "inspect", "item": ma_}) if ma_ else ""
            rv_ = J.ejecuta({"action": "repair"}); J.corre(.5); q_ = fuego_()
            mira("repair: repone la lanzallamas mirando al mismo lado, con su petróleo, y el muro", rv_.startswith("REPAIRED") and "magazine" not in rv_ and len(q_) == 3 and all(v[2] == 4 and v[4] > 0 for v in q_) and cierra_(la_), (rv_, q_)); mira("muro: el estado dice que le faltan piezas", "wall around" in iv_ and "missing" in iv_, iv_)
            rv_ = J.ejecuta({"action": "wall", "factory": la_}); mira("muro: no pone otro encima del que ya hay", rv_.startswith("NOT DONE") and str(ma_) in rv_, rv_)
        rv_, ga_ = nuevo_({"action": "defend", "factory": fb_, "turrets": 2}); rv_, mb_ = nuevo_({"action": "wall", "factory": ga_ or fb_}); e_ = J.estado()
        mira("muro: alrededor de unas torretas de balas, de una capa", rv_.startswith("PLACED") and bool(ga_) and cierra_(ga_) and mb_ not in J.fallos() and str(mb_) in e_, (rv_, J.fallos().get(mb_)))
        cinta_ = {(vx_ + i, vy_ - 37) for i in range(-20, 21)}; rv_, mc_ = nuevo_({"action": "wall", "factory": fc_}); q_ = W.J(S + 'local A={{%d,%d},{%d,%d}} rcon.print(helpers.table_to_json{s.count_entities_filtered{name="transport-belt",area=A},s.count_entities_filtered{name="straight-rail",area=A},s.count_entities_filtered{name="gate",area=A}})' % (vx_ - 21, vy_ - 70, vx_ + 21, vy_ - 15))
        mira("muro: respeta la cinta y la vía que lo cruzan, con puertas en la vía", rv_.startswith("PLACED") and q_[0] == 41 and q_[1] == 20 and q_[2] >= 2 and cierra_(fc_, cinta_) and "walk in through the openings" in rv_ and "gate" in rv_, (rv_, q_))
        if mb_ and ga_:
            h2_ = hm_(); k_ = sum(p[0] == "stone-wall" for p in W.F[mb_]["piezas"]); rv_ = J.ejecuta({"action": "dismantle", "factory": ga_}); mira("muro: quitar lo que rodea lo deja en pie y lo dice", rv_.startswith("DISMANTLED") and mb_ in W.F and mb_ in rv_, rv_)
            rv_ = J.ejecuta({"action": "dismantle", "factory": mb_}); mira("muro: dismantle lo devuelve entero", rv_.startswith("DISMANTLED") and hm_()["stone-wall"] == h2_["stone-wall"] + k_ and mb_ not in W.F, (rv_, h2_, hm_()))
    finally:
        W.F.clear(); W.F.update(Fv_); W.guarda(); W.L(S + 'for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end rcon.print(1)' % caja_v)
        W.mod("cobra", q={k: n for k, n in (W.mod("materiales") or {}).items() if k in cosas_}); J.C.refresca(); W.caidos()
    # Las conexiones nuevas atraviesan cada grosor sin abrir el muro.
    mat_mu_ = ("stone-wall", "transport-belt", "underground-belt", "pipe", "pipe-to-ground"); antes_mu_ = W.mod("materiales") or {}; cruces_mu_ = []
    try:
        W.L(S + 'local c=s.create_entity{name="steel-chest",position={%d+.5,%d+.5},force=f} for n,k in pairs{["stone-wall"]=300,["transport-belt"]=150,["underground-belt"]=30,pipe=120,["pipe-to-ground"]=30} do c.insert{name=n,count=k} end rcon.print(1)' % (vx_ - 45, vy_))
        for capas_mu_, y_mu_ in enumerate((vy_ - 28, vy_, vy_ + 28), 1):
            W.L(S + 'local X,Y=%d,%d local function p(n,x,y) return s.create_entity{name=n,position={X+x+.5,Y+y+.5},force=f,direction=4} end p("iron-chest",0,0) p("pipe",0,2) p("transport-belt",0,-2) local b=p("transport-belt",-24,-2) b.get_transport_line(1).insert_at_back{name="iron-ore",count=1} local e=p("infinity-pipe",-24,2) e.set_infinity_pipe_filter{name="crude-oil",percentage=1,mode="at-least"} p("pipe",-23,2) rcon.print(1)' % (vx_, y_mu_))
            sal_mu_ = W.nueva(clase="mine", item="iron-ore", por_min=1, sale={"c": [vx_ - 24, y_mu_ - 2], "tipo": "transport-belt", "d": 4}, caja=[vx_ - 25, y_mu_ - 3, vx_ - 23, y_mu_], piezas=[["transport-belt", vx_ - 23.5, y_mu_ - 1.5]])
            des_mu_ = W.nueva(item="iron-plate", entra=[{"c": [vx_, y_mu_ - 2], "tipo": "transport-belt", "lados": {"1": "iron-ore"}, "d": 4}], fluidos=[{"c": [vx_, y_mu_ + 2], "fluido": "crude-oil"}], caja=[vx_ - 1, y_mu_ - 2, vx_ + 1, y_mu_ + 3], piezas=[["iron-chest", vx_ + .5, y_mu_ + .5], ["transport-belt", vx_ + .5, y_mu_ - 1.5], ["pipe", vx_ + .5, y_mu_ + 2.5]])
            r_mu_, m_mu_ = nuevo_({"action": "wall", "factory": des_mu_, "layers": capas_mu_}); J.corre(.05)
            b_mu_ = J.ejecuta({"action": "connect", "item": "iron-ore", "from": sal_mu_, "to": des_mu_}); t_mu_ = J.ejecuta({"action": "connect", "item": "crude-oil", "to": des_mu_}); J.corre(.5)
            q_mu_ = W.J(S + 'local X,Y=%d,%d local b=s.find_entity("transport-belt",{X+.5,Y-1.5}) local p=s.find_entity("pipe",{X+.5,Y+2.5}) local z=p and p.get_fluid(1) rcon.print(helpers.table_to_json{b and b.get_item_count("iron-ore") or 0,z and z.name or "-",z and z.amount or 0})' % (vx_, y_mu_))
            cruces_mu_.append((bool(r_mu_.startswith("PLACED") and m_mu_ and b_mu_.startswith("CONNECTED") and t_mu_.startswith("CONNECTED") and q_mu_[0] > 0 and q_mu_[1] == "crude-oil" and q_mu_[2] > 0 and cierra_(des_mu_) and m_mu_ not in W.caidos()), r_mu_, b_mu_, t_mu_, q_mu_))
        mira("muro: cintas y tubos posteriores cruzan una, dos y tres capas sin abrir el anillo", all(q[0] for q in cruces_mu_), cruces_mu_)
    finally:
        W.F.clear(); W.F.update(Fv_); W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end rcon.print(1)' % caja_v)
        despues_mu_ = W.mod("materiales") or {}; dif_mu_ = {n: antes_mu_.get(n, 0) - despues_mu_.get(n, 0) for n in mat_mu_}; W.mod("cobra", q={n: -k for n, k in dif_mu_.items() if k < 0}, sale={n: k for n, k in dif_mu_.items() if k > 0}); J.C.refresca(); W.caidos()
    # CINTA EXPRÉS: lleva lubricante y no se hace a mano; sin ella en el almacén, ni el reparto ni el diseño cuentan con ella
    exp_ = (W.mod("materiales") or {}).get("express-transport-belt", 0)
    if exp_: W.mod("cobra", q={"express-transport-belt": exp_})
    pide_ = {"action": "requirements", "item": "electronic-circuit", "per_min": 300, "available": ["iron-plate", "copper-plate"]}; sin_ = J.ejecuta(pide_); ct_ = getattr(J.H, "cintas", J.C.cintas)(); W.mod("cobra", q={}, sale={"express-transport-belt": 200}); con_ = J.ejecuta(pide_); cu_ = getattr(J.H, "cintas", J.C.cintas)(); W.mod("cobra", q={"express-transport-belt": 200 - exp_} if exp_ < 200 else {})
    mira("cinta exprés: sin ella en el almacén no se cuenta con ella, y se dice", "express-transport-belt" not in ct_ and "all of it fits in one factory" not in sin_ and "does without express-transport-belt" in sin_, (ct_, sin_[-700:])); mira("cinta exprés: si la hay, se usa", "express-transport-belt" in cu_ and "all of it fits in one factory" in con_, (cu_, con_[-500:]))
    # LO OLVIDADO: piezas rotas que ya no constan en la lista, pero con su fantasma en el suelo, se reponen; y lo que no cabe no deja sin reponer lo demás
    vx_, vy_ = int(x) - 200, int(y) + 3300; Fv_ = dict(W.F); caja_v = (vx_ - 30, vy_ - 20, vx_ + 30, vy_ + 20); cosas_ = ("transport-belt", "inserter", "medium-electric-pole", "assembling-machine-2"); hv0_ = W.mod("materiales") or {}
    W.L(S + 'for i=-2,2 do for j=-2,2 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end for _,e in pairs(s.find_entities_filtered{position={%d,%d},radius=150,force="enemy"}) do e.destroy() end local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) rcon.print(1)' % (vx_, vy_, *caja_v, vx_, vy_, caja_v[0], caja_v[2], caja_v[1], caja_v[3]))
    pz_ = [["transport-belt", vx_ + q + .5, vy_ + .5] for q in range(12)] + [["medium-electric-pole", vx_ + .5, vy_ + 2.5], ["inserter", vx_ + 5.5, vy_ + 1.5], ["assembling-machine-2", vx_ + 5.5, vy_ + 3.5]]
    try:
        W.L(S + 'local X,Y=%d,%d for x=0,11 do s.create_entity{name="transport-belt",position={X+x+.5,Y+.5},direction=4,force=f} end s.create_entity{name="medium-electric-pole",position={X+.5,Y+2.5},force=f} s.create_entity{name="inserter",position={X+5.5,Y+1.5},direction=8,force=f} s.create_entity{name="assembling-machine-2",position={X+5.5,Y+3.5},force=f}.set_recipe("iron-gear-wheel") local c=s.create_entity{name="steel-chest",position={X-20.5,Y+.5},force=f} for n,k in pairs{["transport-belt"]=100,inserter=10,["medium-electric-pole"]=10,["assembling-machine-2"]=5} do c.insert{name=n,count=k} end rcon.print(1)' % (vx_, vy_))
        W.F.clear(); W.F["F970"] = {**base, "clase": "factory", "item": "iron-gear-wheel", "conectado": ["power"], "caja": [vx_, vy_, vx_ + 12, vy_ + 5], "piezas": pz_, "lineas": {}}; W.guarda()
        rompe_ = lambda: W.L(S + 'local X,Y=%d,%d for _,e in pairs(s.find_entities_filtered{area={{X,Y},{X+12,Y+6}},force=f}) do if e.valid then e.destroy() end end local function g(n,x,y,d) return s.create_entity{name="entity-ghost",inner_name=n,position={X+x+.5,Y+y+.5},direction=d or 0,force=f} end for x=0,11 do g("transport-belt",x,0,4) end g("medium-electric-pole",0,2) g("inserter",5,1,8) g("assembling-machine-2",5,3).set_recipe("iron-gear-wheel") g("transport-belt",3,4,4) rcon.print(1)' % (vx_, vy_)); rompe_()
        ve_ = lambda: W.J(S + 'local X,Y=%d,%d local n,d=0,0 for _,b in pairs(s.find_entities_filtered{name="transport-belt",area={{X,Y},{X+12,Y+1}},force=f}) do n=n+1 if b.direction==4 then d=d+1 end end local m=s.find_entity("assembling-machine-2",{X+5.5,Y+3.5}) local i=s.find_entity("inserter",{X+5.5,Y+1.5}) rcon.print(helpers.table_to_json{n,d,m and m.get_recipe() and m.get_recipe().name or "-",i and i.direction or -1})' % (vx_, vy_))
        W.F.pop('F970'); W.guarda(); an_ = len(W.caidos().get(None, [])); W.F['F970'] = {**base, 'clase': 'factory', 'item': 'iron-gear-wheel', 'conectado': ['power'], 'caja': [vx_, vy_, vx_ + 12, vy_ + 5], 'piezas': pz_, 'lineas': {}}; W.guarda()
        ca_ = {k: len(v) for k, v in W.caidos().items()}; r1_ = J.ejecuta({"action": "repair"}); v1_ = ve_(); mira("olvido: lo roto que ya no consta se repone por su fantasma, con su dirección y su receta", ca_.get("F970") == 15 and "F970 (12 transport-belt" in r1_ and "cannot be placed" not in r1_ and v1_ == [12, 12, "iron-gear-wheel", 8], (ca_, r1_[:600], v1_))
        mira("olvido: un fantasma que no es de ninguna construcción se deja en paz", ca_.get(None, 0) == an_ and W.L(S + 'rcon.print(s.count_entities_filtered{type="entity-ghost",area={{%d,%d},{%d,%d}}})' % (vx_, vy_, vx_ + 12, vy_ + 6)).strip() == "1", ca_)
        rompe_(); W.L(S + 'for _,g in pairs(s.find_entities_filtered{type="entity-ghost",position={%d+.5,%d+.5},radius=.3}) do g.destroy() end s.create_entity{name="iron-chest",position={%d+.5,%d+.5},force="neutral"} s.create_entity{name="entity-ghost",inner_name="transport-belt",position={%d+.5,%d+.5},direction=4,force=f} rcon.print(1)' % ((vx_ + 8, vy_) * 3))
        W.F["F970"]["lineas"] = {"iron-plate": [[vx_ + q, vy_, 4] for q in range(12)]}; W.guarda(); r2_ = J.ejecuta({"action": "repair"}); v2_ = ve_(); mira("olvido: una pieza que no cabe se dice y las demás se reponen", r2_.startswith("REPAIRED: ") and "blocked by iron-chest" in r2_ and v2_ == [11, 11, "iron-gear-wheel", 8], (r2_[:700], v2_))
    finally:
        W.L(S + 'for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end rcon.print(1)' % caja_v)
        W.F.clear(); W.F.update(Fv_); W.guarda(); J.C.refresca(); W.caidos()
    # AMPLIA: una fábrica de cargadores se amplía a la perforante con una sola orden, sin dejar de guardar los normales
    vx_, vy_ = int(x) - 200, int(y) + 2700; Fv_ = dict(W.F); caja_v = (vx_ - 80, vy_ - 70, vx_ + 100, vy_ + 70); cosas_ = ("firearm-magazine", "piercing-rounds-magazine", "steel-plate", "copper-plate", "iron-plate", "assembling-machine-2", "inserter", "fast-inserter", "transport-belt", "underground-belt", "splitter", "medium-electric-pole", "iron-chest", "steel-chest", "wooden-chest"); hv0_ = W.mod("materiales") or {}
    W.L(S + 'for i=-3,4 do for j=-3,3 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() f.chart(s,{{%d,%d},{%d,%d}}) for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end for _,e in pairs(s.find_entities_filtered{position={%d,%d},radius=200,force="enemy"}) do e.destroy() end local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) rcon.print(1)' % (vx_, vy_, *caja_v, *caja_v, vx_, vy_, caja_v[0], caja_v[2], caja_v[1], caja_v[3]))
    W.L(S + '''local X,Y=%d,%d local function p(n,x,y,d) return s.create_entity{name=n,position={X+x+.5,Y+y+.5},force=f,direction=d or 0} end
     local e=s.create_entity{name="electric-energy-interface",position={X-60,Y},force=f} e.electric_buffer_size=1e9 e.power_production=1e7 e.energy=1e9 s.create_entity{name="solar-panel",position={X-60.5,Y+4.5},force=f} for x=-57,3,6 do p("medium-electric-pole",x,2) end for y=-18,22,8 do p("medium-electric-pole",-52,y) end
     for i,y in pairs{-20,20} do local c=p("infinity-chest",-50,y) c.set_infinity_container_filter(1,{name=i==1 and "steel-plate" or "copper-plate",count=200,mode="at-least"}) p("fast-inserter",-49,y,12) for x=-48,-40 do p("transport-belt",x,y,4) end p("medium-electric-pole",-49,y+2) end
     local c=p("infinity-chest",-3,0) c.set_infinity_container_filter(1,{name="iron-plate",count=200,mode="at-least"}) p("fast-inserter",-2,0,12) local m=p("assembling-machine-2",0,0) m.set_recipe("firearm-magazine") p("fast-inserter",2,0,12) for x=3,14 do p("transport-belt",x,0,4) end
     local b=p("steel-chest",-65,10) for n,k in pairs{["assembling-machine-2"]=6,["inserter"]=30,["fast-inserter"]=10,["transport-belt"]=600,["underground-belt"]=40,["splitter"]=6,["medium-electric-pole"]=40,["iron-chest"]=6} do b.insert{name=n,count=k} end rcon.print(1)''' % (vx_, vy_)); J.corre(.1)
    hay_ = lambda k: (W.mod("materiales") or {}).get(k, 0); nuevas_ = lambda a: (lambda antes, r: (r, [k for k in W.F if k not in antes]))(set(W.F), J.ejecuta(a)); infinito_ = {"infinity-chest"}
    try:
        for k in list(W.F): W.F.pop(k)
        ac_, co_ = (W.nueva(clase="factory", item=i, por_min=140, conectado=["power"], sale={"c": [vx_ - 40, vy_ + d], "tipo": "transport-belt", "d": 4}, caja=[vx_ - 50, vy_ + d - 1, vx_ - 40, vy_ + d + 2], piezas=[["transport-belt", vx_ + q + .5, vy_ + d + .5] for q in range(-48, -39)]) for i, d in (("steel-plate", -20), ("copper-plate", 20)))
        ba_ = W.nueva(clase="factory", item="firearm-magazine", por_min=45, conectado=["power"], sale={"c": [vx_ + 14, vy_], "tipo": "transport-belt", "d": 4}, caja=[vx_ - 3, vy_ - 1, vx_ + 14, vy_ + 2], piezas=[["assembling-machine-2", vx_ + .5, vy_ + .5], ["fast-inserter", vx_ + 2.5, vy_ + .5]] + [["transport-belt", vx_ + q + .5, vy_ + .5] for q in range(3, 15)]); W.guarda()
        rv_ = J.ejecuta({"action": "connect", "item": "firearm-magazine", "to": "stock"}); mira("ampliar: el escenario guarda cargadores normales", rv_.startswith("CONNECTED") and W.F[ba_].get("destino") == "stock", rv_)
        antes_ = {k: hay_(k) for k in cosas_[5:]}; rv_, n_ = nuevas_({"action": "expand", "factory": ba_, "make": "electronic-circuit"}); mira("ampliar: si el producto no usa lo que hace la fábrica, no toca nada", rv_.startswith("NOT DONE") and not n_ and "firearm-magazine" in rv_ and {k: hay_(k) for k in cosas_[5:]} == antes_, (rv_, n_))
        rv_, n_ = nuevas_({"action": "expand", "factory": ba_, "make": "piercing-rounds-magazine", "per_min": 20}); fn_ = W.F[n_[0]] if n_ else {}
        mira("ampliar: una sola orden monta la siguiente fábrica con su luz y todas sus entradas", rv_.startswith("EXPANDED") and len(n_) == 1 and fn_["item"] == "piercing-rounds-magazine" and {"power", "firearm-magazine", "steel-plate", "copper-plate"} <= set(fn_["conectado"]) and fn_.get("destino") == "stock", (rv_, n_, fn_.get("conectado")))
        mira("ampliar: la nueva queda cerca de la que amplía", bool(n_) and max(fn_["caja"][0] - vx_ - 14, vx_ - 3 - fn_["caja"][2], fn_["caja"][1] - vy_, vy_ - fn_["caja"][3]) <= 45, fn_.get("caja"))
        J.corre(4); a_, b_ = hay_("firearm-magazine"), hay_("piercing-rounds-magazine"); J.corre(3); mira("ampliar: la perforante llega al almacén y la normal sigue llegando", hay_("piercing-rounds-magazine") > b_ and hay_("firearm-magazine") > a_ and "stock" in rv_, (a_, b_, hay_("firearm-magazine"), hay_("piercing-rounds-magazine"), J.fallos()))
        W.F.pop(ac_, None); W.L(S + 'for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do e.destroy() end rcon.print(1)' % (vx_ - 52, vy_ - 22, vx_ - 38, vy_ - 18)); J.corre(.05)
        if n_: J.ejecuta({"action": "dismantle", "factory": n_[0]})
        W.mod("cobra", q={k: v for k, v in (W.mod("materiales") or {}).items() if k == "steel-plate"}); rv_, m_ = nuevas_({"action": "expand", "factory": ba_, "make": "piercing-rounds-magazine", "per_min": 20})
        mira("ampliar: si falta quien haga un ingrediente, lo dice y lo demás queda puesto", rv_.startswith("PLACED") and len(m_) == 1 and "steel-plate" in rv_ and "steel-plate" not in W.F[m_[0]]["conectado"] and {"power", "firearm-magazine", "copper-plate"} <= set(W.F[m_[0]]["conectado"]), (rv_, m_))
        W.L(S + 's.find_entities_filtered{name="steel-chest",position={%d+.5,%d+.5},radius=1}[1].insert{name="iron-plate",count=1500} rcon.print(1)' % (vx_ - 65, vy_ + 10)); mano0_ = (W.mod("mano")["hechas"] or {}).get("firearm-magazine", 0); rm_ = J.ejecuta({"action": "craft", "item": "firearm-magazine", "count": 200}); e_ = J.estado()
        mano_ = re.search(r"Hand crafting in the last hour: \d+ min \(.*firearm-magazine (\d+)", e_)
        mira("estado: dice cuánto se ha ido en fabricar a mano y en qué", rm_.startswith("CRAFTED 200 firearm-magazine") and mano_ and 200 <= int(mano_[1]) <= round(mano0_ + 200), (rm_, mano0_, [l[:300] for l in e_.split("\n") if "and craft" in l]))
        vel_ = J.vel; J.vel = max(vel_, 240)
        try: J.corre(61)
        finally: J.vel = vel_
        mira("estado: pasada una hora ya no lo cuenta", "Hand crafting in the last hour" not in J.estado(), "")
    finally:
        W.L(S + 'for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end rcon.print(1)' % caja_v)
        for k in [k for k in W.F if k not in Fv_]: W.mod("desmonta", piezas=[p for p in W.F[k]["piezas"] if not (caja_v[0] < p[1] < caja_v[2] and caja_v[1] < p[2] < caja_v[3])])
        W.F.clear(); W.F.update(Fv_); W.guarda(); hv1_ = W.mod("materiales") or {}; W.mod("cobra", q={k: hv1_[k] - hv0_.get(k, 0) for k in cosas_ if hv1_.get(k, 0) > hv0_.get(k, 0)}); J.C.refresca(); W.caidos()
    # PARADA ROTA A MITAD: si mientras se repara vuelven a romper la parada, repair manda repetir repair y no algo que no se puede hacer
    Fv_ = dict(W.F); mo_, ca_ = W.mod, W.caidos
    try:
        W.F.clear(); W.F["F981"] = {**base, "clase": "train", "item": "iron-ore", "parada": [1, 1], "piezas": [["train-stop", 1, 1], ["train-stop", 9, 9]]}; W.mod = lambda f, **d: {"F981": {"mal": "its train cannot be put back: a station is missing or disconnected; restore both stops and their track, then use repair again"}} if f == "repara_trenes" else mo_(f, **d)
        W.caidos = lambda: {"F981": [{"name": "train-stop", "x": 1, "y": 1}]}; m1_ = W._repone_trenes()[1]; W.caidos = lambda: {}; m2_ = W._repone_trenes()[1]
        mira("parada: rota otra vez durante la reparación, dice qué falta y que se repita", len(m1_) == 1 and "train-stop" in m1_[0] and "Send repair again" in m1_[0] and "restore both stops" not in m1_[0] and "restore both stops" in m2_[0], (m1_, m2_))
    finally: W.mod, W.caidos = mo_, ca_; W.F.clear(); W.F.update(Fv_); W.guarda()
    # REFINERÍA CON VARIAS SALIDAS: que el pesado ya vaya a una fábrica no impide pedirle el gas para otra
    vx_, vy_ = int(x) - 200, int(y) + 4500; Fv_ = dict(W.F); caja_v = (vx_ - 40, vy_ - 25, vx_ + 45, vy_ + 25); cosas_ = ("pipe", "pipe-to-ground"); hv0_ = W.mod("materiales") or {}
    W.L(S + 'for i=-2,2 do for j=-2,2 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end for _,e in pairs(s.find_entities_filtered{position={%d,%d},radius=150,force="enemy"}) do e.destroy() end local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) rcon.print(1)' % (vx_, vy_, *caja_v, vx_, vy_, caja_v[0], caja_v[2], caja_v[1], caja_v[3]))
    W.L(S + 'local X,Y=%d,%d local function t(n,x,y) return s.create_entity{name=n,position={X+x+.5,Y+y+.5},force=f} end for y,q in pairs{[-10]="heavy-oil",[10]="petroleum-gas"} do t("infinity-pipe",-20,y).set_infinity_pipe_filter{name=q,percentage=1,mode="at-least"} t("pipe",-19,y) end t("infinity-pipe",10,-18).set_infinity_pipe_filter{name="petroleum-gas",percentage=1,mode="at-least"} t("pipe",11,-18) t("pipe",20,0) t("iron-chest",21,0) local c=t("steel-chest",-35,0) c.insert{name="pipe",count=150} c.insert{name="pipe-to-ground",count=40} rcon.print(1)' % (vx_, vy_)); J.corre(.05)
    try:
        W.F.clear(); W.F["F995"] = {**base, "clase": "factory", "item": "petroleum-gas", "conectado": ["power"], "destino": "F996", "sale": {"c": [vx_ - 19, vy_ + 10], "tipo": "pipe"}, "salidas": {"heavy-oil": {"c": [vx_ - 19, vy_ - 10], "tipo": "pipe"}, "petroleum-gas": {"c": [vx_ - 19, vy_ + 10], "tipo": "pipe"}}, "caja": [vx_ - 21, vy_ - 11, vx_ - 19, vy_ + 11], "piezas": [["pipe", vx_ - 18.5, vy_ - 9.5], ["pipe", vx_ - 18.5, vy_ + 10.5]]}
        W.F["F996"] = {**base, "clase": "factory", "item": "lubricant", "conectado": ["power", "heavy-oil"], "caja": [vx_ - 30, vy_ - 20, vx_ - 29, vy_ - 19], "piezas": []}; W.F["F997"] = {**base, "clase": "factory", "item": "petroleum-gas", "conectado": ["power"], "sale": {"c": [vx_ + 11, vy_ - 18], "tipo": "pipe"}, "caja": [vx_ + 10, vy_ - 18, vx_ + 12, vy_ - 17], "piezas": [["pipe", vx_ + 11.5, vy_ - 17.5]]}
        W.F["F998"] = {**base, "clase": "factory", "item": "sulfur", "conectado": ["power"], "fluidos": [{"c": [vx_ + 20, vy_], "fluido": "petroleum-gas"}], "caja": [vx_ + 20, vy_, vx_ + 22, vy_ + 1], "piezas": [["pipe", vx_ + 20.5, vy_ + .5], ["iron-chest", vx_ + 21.5, vy_ + .5]]}; W.guarda()
        r_ = J.ejecuta({"action": "connect", "item": "petroleum-gas", "from": "F995", "to": "F998"}); J.corre(.3); q_ = W.J(S + 'local e=s.find_entity("pipe",{%d+.5,%d+.5}) local z=e.get_fluid(1) local b=s.find_entity("pipe",{%d+.5,%d+.5}) local c=s.find_entity("pipe",{%d+.5,%d+.5}) rcon.print(helpers.table_to_json{z and z.name or "-",e.get_fluid_segment_id(1)==b.get_fluid_segment_id(1),e.get_fluid_segment_id(1)==c.get_fluid_segment_id(1)})' % (vx_ + 20, vy_, vx_ - 19, vy_ + 10, vx_ + 11, vy_ - 18))
        mira("refinería: con el pesado ya colocado, su gas va a quien se pide y desde ella", r_.startswith("CONNECTED") and "from F995" in r_ and q_ == ["petroleum-gas", True, False] and W.F["F995"]["destino"] == "F996" and "F998" in W.F["F995"].get("ramas", ()), (r_[:400], q_, W.F["F995"].get("ramas")))
    finally:
        W.L(S + 'for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end rcon.print(1)' % caja_v)
        W.F.clear(); W.F.update(Fv_); W.guarda(); hv1_ = W.mod("materiales") or {}; W.mod("cobra", q={k: hv1_[k] - hv0_.get(k, 0) for k in cosas_ if hv1_.get(k, 0) > hv0_.get(k, 0)}); J.C.refresca(); W.caidos()
    # RED DEMASIADO LARGA: connect le pone la bomba en el acto, lo dice y lo cobra; con lo que va por cinta no mira nada
    cn_, ac_ = W.conecta, W.acorta_tubos; vis_ = []
    try:
        W.conecta = lambda it, a, *r, **k: ("CONNECTED: x.", {"pipe": 3}); W.acorta_tubos = lambda: vis_.append(1) or (["the petroleum-gas pipe network of F1, longer than 320 tiles (1 pump at 1,1, so it flows again)."], [], {"pump": 1})
        l1_ = J._linea("petroleum-gas", "F1"); n1_ = len(vis_); l2_ = J._linea("iron-plate", "F1"); mira("tubos: connect no deja una red más larga de lo que admite el juego", n1_ == 1 and len(vis_) == 1 and "1 pump at 1,1" in l1_ and "1 pump" in l1_.split("Paid:")[1] and "3 pipe" in l1_.split("Paid:")[1] and "pump" not in l2_, (l1_, l2_, n1_))
    finally: W.conecta, W.acorta_tubos = cn_, ac_
    # TRES QUEJAS: repair dice lo que rompen mientras trabaja; cuántas piezas quedan a tiro; y from saca un ramal de una cinta ya usada
    vx_, vy_ = int(x) - 200, int(y) + 5100; Fv_ = dict(W.F); caja_v = (vx_ - 40, vy_ - 25, vx_ + 45, vy_ + 25); cosas_ = ("transport-belt", "underground-belt", "splitter"); hv0_ = W.mod("materiales") or {}; re_, ca_, cd_ = W.repara, W.caidos, W.caudal
    try:
        tk_ = int(W.L("rcon.print(game.tick)")); W.repara = lambda: ("REPAIRED: x.", {}); W.caidos = lambda: {"F1": [{"name": "pipe", "x": 1, "y": 1, "tick": tk_ + 50, "enemigo": True}, {"name": "pipe", "x": 2, "y": 1, "tick": tk_ - 50, "enemigo": True}]}
        t1_ = J._hace({"action": "repair"}); W.caidos = lambda: {}; t2_ = J._hace({"action": "repair"}); mira("repair: dice lo que han roto mientras tanto, y solo eso", "during this repair, 1 more piece was destroyed: F1 1" in t1_ and "WARNING" not in t2_, (t1_, t2_))
    finally: W.repara, W.caidos = re_, ca_
    en_ = W._enemigos; W._enemigos = lambda: [(0, 0, 0, 30, "medium-worm-turret")]
    try: p_ = W.peligro_caidos({"F1": [{"name": "pipe", "x": 32, "y": 0}, {"name": "pipe", "x": 60, "y": 0}, {"name": "pipe", "x": 70, "y": 0}]}); mira("peligro: cuenta cuántas piezas quedan a tiro", p_["F1"][3:] == (1,) and J._en_fuego(p_["F1"], [1, 2, 3]) == "1 of them " and J._en_fuego(p_["F1"], [1]) == "", p_)
    finally: W._enemigos = en_
    W.L(S + 'for i=-2,2 do for j=-2,2 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end for _,e in pairs(s.find_entities_filtered{position={%d,%d},radius=150,force="enemy"}) do e.destroy() end local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) rcon.print(1)' % (vx_, vy_, *caja_v, vx_, vy_, caja_v[0], caja_v[2], caja_v[1], caja_v[3]))
    W.L(S + 'local X,Y=%d,%d local function cinta(y) for i=-20,10 do local b=s.create_entity{name="transport-belt",position={X+i+.5,Y+y+.5},direction=4,force=f} for l=1,2 do for k=0,3 do b.get_transport_line(l).insert_at(k*.25+.1,{name="iron-plate",count=1}) end end end end cinta(-15) cinta(10) s.create_entity{name="transport-belt",position={X+30.5,Y+.5},direction=4,force=f} local c=s.create_entity{name="steel-chest",position={X-35.5,Y+.5},force=f} c.insert{name="splitter",count=5} c.insert{name="transport-belt",count=200} c.insert{name="underground-belt",count=20} rcon.print(1)' % (vx_, vy_))
    try:
        W.F.clear(); lin_ = lambda dy: [["transport-belt", vx_ + i + .5, vy_ + dy + .5] for i in range(-20, 11)]; mk_ = lambda dy, q: {**base, "clase": "factory", "item": "iron-plate", "por_min": 300, "conectado": ["power"], "destino": q, "sale": {"c": [vx_ - 20, vy_ + dy], "d": 4, "tipo": "transport-belt"}, "caja": [vx_ - 22, vy_ + dy, vx_ - 21, vy_ + dy + 1], "piezas": lin_(dy)}
        W.F["F985"] = mk_(-15, "F987"); W.F["F986"] = mk_(10, "F987"); W.F["F987"] = {**base, "clase": "factory", "item": "pipe", "conectado": ["power", "iron-plate"], "caja": [vx_ + 11, vy_ - 16, vx_ + 13, vy_ - 14], "piezas": []}
        W.F["F988"] = {**base, "clase": "factory", "item": "iron-gear-wheel", "por_min": 30, "conectado": ["power"], "entra": [{"c": [vx_ + 30, vy_], "d": 4, "tipo": "transport-belt", "lados": {"1": "iron-plate"}}], "caja": [vx_ + 31, vy_ - 1, vx_ + 34, vy_ + 2], "piezas": [["transport-belt", vx_ + 30.5, vy_ + .5]]}; W.guarda(); cd_ = W.caudal; W.caudal = lambda *a, **k: (300, 0)      # en el escenario nadie llena las cintas
        r_ = J.ejecuta({"action": "connect", "item": "iron-plate", "from": "F985", "to": "F988"}); cu_ = W.J(S + 'rcon.print(helpers.table_to_json{s.count_entities_filtered{type="splitter",area={{%d,%d},{%d,%d}}},s.count_entities_filtered{type="splitter",area={{%d,%d},{%d,%d}}}})' % (vx_ - 21, vy_ - 18, vx_ + 12, vy_ - 12, vx_ - 21, vy_ + 7, vx_ + 12, vy_ + 13))
        mira("from: si su cinta ya va a otra parte, saca un ramal de ella y no de otra", r_.startswith("CONNECTED") and cu_ == [1, 0] and "F988" in W.F["F985"].get("ramas", ()) and W.F["F985"]["destino"] == "F987", (r_[:500], cu_, W.F["F985"].get("ramas")))
    finally:
        W.caudal = cd_; W.L(S + 'for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end rcon.print(1)' % caja_v)
        W.F.clear(); W.F.update(Fv_); W.guarda(); hv1_ = W.mod("materiales") or {}; W.mod("cobra", q={k: hv1_[k] - hv0_.get(k, 0) for k in cosas_ if hv1_.get(k, 0) > hv0_.get(k, 0)}); J.C.refresca(); W.caidos()
    # MINAS: un campo de minas delante de lo que se protege, que se gasta sin contar como un destrozo y se repone con repair
    import math
    vx_, vy_ = int(x) - 200, int(y) + 3900; Fv_ = dict(W.F); caja_v = (vx_ - 60, vy_ - 50, vx_ + 75, vy_ + 50); hv0_ = W.mod("materiales") or {}; cosas_ = ("land-mine", "stone-wall", "transport-belt", "underground-belt")
    W.L(S + 'for i=-3,3 do for j=-3,3 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() f.chart(s,{{%d,%d},{%d,%d}}) for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end for _,e in pairs(s.find_entities_filtered{position={%d,%d},radius=200,force="enemy"}) do e.destroy() end local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) rcon.print(1)' % (vx_, vy_, *caja_v, *caja_v, vx_, vy_, caja_v[0], caja_v[2], caja_v[1], caja_v[3]))
    W.L(S + 'local X,Y=%d,%d s.create_entity{name="iron-chest",position={X+.5,Y+.5},force=f} for i=-20,20 do s.create_entity{name="transport-belt",position={X+8.5,Y+i+.5},direction=8,force=f} end local n=s.create_entity{name="biter-spawner",position={X+68,Y+.5},force="enemy"} n.disabled_by_script=true local c=s.create_entity{name="steel-chest",position={X-50.5,Y+20.5},force=f} for n,k in pairs{["land-mine"]=30,["stone-wall"]=100,["transport-belt"]=100,["underground-belt"]=20} do c.insert{name=n,count=k} end rcon.print(1)' % (vx_, vy_))
    hay_ = lambda k: (W.mod("materiales") or {}).get(k, 0); nuevo_ = lambda a: (lambda antes, r: (r, next((k for k in W.F if k not in antes), None)))(set(W.F), J.ejecuta(a)); minas_ = lambda: W.J(S + 'local o={} for _,e in pairs(s.find_entities_filtered{name="land-mine",force=f,area={{%d,%d},{%d,%d}}}) do o[#o+1]={e.position.x,e.position.y} end rcon.print(helpers.table_to_json(o))' % caja_v) or []
    try:
        ex_ = hay_("land-mine") - 30
        if ex_ > 0: W.mod("cobra", q={"land-mine": ex_})
        W.F.clear(); W.F["F990"] = {**base, "clase": "factory", "item": "iron-plate", "conectado": ["power"], "caja": [vx_, vy_, vx_ + 1, vy_ + 1], "piezas": [["iron-chest", vx_ + .5, vy_ + .5]]}; W.F["F991"] = {**base, "clase": "factory", "item": "copper-plate", "conectado": ["power"], "caja": [vx_ + 8, vy_ - 20, vx_ + 9, vy_ + 21], "piezas": [["transport-belt", vx_ + 8.5, vy_ + i + .5] for i in range(-20, 21)]}; W.guarda()
        rv_, mi_ = nuevo_({"action": "defend", "factory": "F990", "turrets": 12, "kind": "land-mine"}); P_ = [tuple(p) for p in minas_()]
        mira("minas: doce, pagadas, en un grupo propio", rv_.startswith("PLACED") and mi_ and W.F[mi_]["clase"] == "defence" and W.F[mi_]["item"] == "land-mine" and len(P_) == 12 and hay_("land-mine") == 18, (rv_, mi_, len(P_), hay_("land-mine")))
        mi_ = mi_ or "F0"
        mira("minas: hacia el nido, sueltas entre sí y sin pisar lo que hay", P_ and all(a > vx_ + 1 for a, _ in P_) and all(math.dist(a, b) >= 3 for i, a in enumerate(P_) for b in P_[:i]) and all(abs(a - vx_ - 8.5) > 2 for a, _ in P_) and all(4 <= max(a - vx_ - 1, abs(b - vy_ - .5) - .5) <= 16 for a, b in P_), [(round(a - vx_, 1), round(b - vy_, 1)) for a, b in P_])
        rn_, no_ = nuevo_({"action": "defend", "factory": "F990", "turrets": 51, "kind": "land-mine"}); rg_, ng_ = nuevo_({"action": "defend", "factory": "F990", "turrets": 13}); mira("minas: hasta 50, y las torretas siguen en 12", rn_.startswith("NOT DONE") and "50" in rn_ and not no_ and rg_.startswith("NOT DONE") and "12" in rg_ and not ng_, (rn_, rg_))
        W.L(S + 'for i=1,8 do s.create_entity{name="small-biter",position={%d+i*.4,%d+.5},force="enemy"}.commandable.set_command{type=defines.command.go_to_location,destination={%d+.5,%d+.5},distraction=defines.distraction.none} end rcon.print(1)' % (vx_ + 40, vy_, vx_ + 2, vy_)); vel_ = J.vel; J.corre(.8); q_ = len(minas_()); rw_ = J.ejecuta({"action": "wait", "minutes": 1})
        W.L(S + 'for _,e in pairs(s.find_entities_filtered{force="enemy",type="unit",position={%d,%d},radius=150}) do e.destroy() end rcon.print(1)' % (vx_, vy_)); mira("minas: estallan al paso de los bichos", 0 < q_ < 12, q_); e_ = J.estado()
        mira("minas: gastarse no es un destrozo ni corta la espera", "CUT SHORT" not in rw_ and not any(mi_ in l and "destroyed" in l for l in (rw_ + "\n" + e_).split("\n")), (rw_[:400], [l[:300] for l in e_.split("\n") if mi_ in l]))
        i_ = J.ejecuta({"action": "inspect", "item": mi_}); mira("minas: dice cuántas quedan", f"{len(minas_())} of 12" in i_, i_[:500])
        a_ = hay_("land-mine"); f_ = 12 - len(minas_()); rr_ = J.ejecuta({"action": "repair"}); mira("minas: repair vuelve a poner las gastadas y las cobra", len(minas_()) == 12 and hay_("land-mine") == a_ - f_ and "REPAIRED" in rr_, (rr_[:500], len(minas_()), a_, f_, hay_("land-mine")))
        rw_, nw_ = nuevo_({"action": "wall", "factory": mi_}); mira("minas: no se amurallan", rw_.startswith("NOT DONE") and not nw_ and "mine" in rw_, rw_)
        a_ = hay_("land-mine"); J.ejecuta({"action": "dismantle", "factory": mi_}); mira("minas: dismantle las devuelve", hay_("land-mine") == a_ + 12 and not minas_() and mi_ not in W.F, (a_, hay_("land-mine")))
    finally:
        W.L(S + 'for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end rcon.print(1)' % caja_v)
        W.F.clear(); W.F.update(Fv_); W.guarda(); hv1_ = W.mod("materiales") or {}; W.mod("cobra", q={k: hv1_[k] - hv0_.get(k, 0) for k in cosas_ if hv1_.get(k, 0) > hv0_.get(k, 0)}); J.C.refresca(); W.caidos()
    # CINTA NORMAL SI LA RÁPIDA NO SE PUEDE PAGAR: connect repite con la normal, y solo entonces
    from factorio_ia.mundo import NoSePuede; co_, cp_, vi_ = W.conecta, W.cintas_pagables, []
    def falso_(it, a, *r, **k):
        vi_.append(getattr(W, "solo_normal", False))
        if a == "F1" and not vi_[-1]: raise NoSePuede("making the missing pieces by hand would take 23 minutes (limit is 15 minutes per action)")
        if a == "F2": raise NoSePuede("making the missing pieces by hand would take 23 minutes (limit)" if not vi_[-1] else "otra cosa")
        if a == "F3": raise NoSePuede("no free path")
        return "CONNECTED: x.", {"transport-belt": 3}
    try:
        W.conecta = falso_; W.cintas_pagables = lambda: ("transport-belt", "fast-transport-belt"); r1_ = J.ejecuta({"action": "connect", "item": "iron-plate", "to": "labs"}) if False else J._linea("iron-plate", "F1"); a1_ = vi_[:]; vi_.clear(); rr_ = []
        for q_ in ("F2", "F3"):
            try: J._linea("iron-plate", q_)
            except NoSePuede as e: rr_.append(str(e))
        mira("cintas: si la rápida no se puede pagar, connect usa la normal y lo dice", a1_ == [False, True] and "transport-belt" in r1_.split("Paid")[0] and "23 minutes" in rr_[0] and rr_[1] == "no free path" and vi_ == [False, True, False] and not getattr(W, "solo_normal", False), (r1_, a1_, rr_, vi_))
    finally: W.conecta, W.cintas_pagables = co_, cp_
    # DESHAZ: un connect que no se hace no deja cintas puestas ni cobradas, y después se puede repetir; y la mina usa la cinta más lenta que basta
    zx_, zy_ = int(x) - 250, int(y) - 2300; Fz_ = dict(W.F); caja_z = (zx_ - 60, zy_ - 45, zx_ + 60, zy_ + 45); hz0_ = W.mod("materiales") or {}; cb_z = ("transport-belt", "underground-belt", "splitter", "electric-mining-drill", "small-electric-pole")
    W.L(S + 'for i=-3,3 do for j=-3,3 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end for _,e in pairs(s.find_entities_filtered{position={%d,%d},radius=150,force="enemy"}) do e.destroy() end local c=s.create_entity{name="steel-chest",position={%d+.5,%d+.5},force=f} c.insert{name="transport-belt",count=400} c.insert{name="underground-belt",count=60} c.insert{name="splitter",count=10} c.insert{name="electric-mining-drill",count=60} c.insert{name="small-electric-pole",count=60} s.create_entity{name="transport-belt",position={%d+.5,%d+.5},direction=4,force=f} rcon.print(1)' % (zx_, zy_, caja_z[0], caja_z[2], caja_z[1], caja_z[3], *caja_z, zx_, zy_, zx_ - 50, zy_ - 40, zx_ + 30, zy_))
    try:
        W.F.clear(); W.F["F977"] = {**base, "clase": "factory", "item": "iron-gear-wheel", "por_min": 30, "conectado": ["power"], "entra": [{"c": [zx_ + 30, zy_], "tipo": "transport-belt", "lados": {"1": "copper-ore", "2": "iron-ore"}, "mezcla": None}], "caja": [zx_ + 31, zy_ - 1, zx_ + 34, zy_ + 2], "piezas": [["transport-belt", zx_ + 30.5, zy_ + .5]]}; W.guarda()
        n_z = lambda: int(W.L(S + 'rcon.print(s.count_entities_filtered{type={"transport-belt","underground-belt","splitter"},area={{%d,%d},{%d,%d}}})' % caja_z)); m0_, c0_ = W.mod("materiales"), n_z(); tz_ = W.lleva
        def no_(*a, **k): raise NoSePuede_z("no free path")
        from factorio_ia.mundo import NoSePuede as NoSePuede_z
        W.lleva = no_
        try: r1_ = J.ejecuta({"action": "connect", "item": "iron-ore", "to": "F977"})
        finally: W.lleva = tz_
        m1_, c1_ = W.mod("materiales"), n_z(); mira("deshaz: connect que no se hace no deja cintas puestas ni cobradas", r1_.startswith("NOT DONE") and c1_ == c0_ and all(m1_.get(k, 0) == m0_.get(k, 0) for k in cb_z) and len(W.F["F977"]["piezas"]) == 1 and not W.F["F977"]["entra"][0]["mezcla"], (r1_, c0_, c1_, {k: (m0_.get(k), m1_.get(k)) for k in cb_z}, W.F["F977"]))
        g_ = W.mezclas("F977"); mira("deshaz: después se puede volver a poner", bool(W.F["F977"]["entra"][0]["mezcla"]) and n_z() > c0_, (g_, W.F["F977"]["entra"]))
        W.L(S + 'for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" and e.type~="container" then e.destroy() end end end for i=-40,10 do for j=-10,10 do s.create_entity{name="copper-ore",position={%d+i,%d+j},amount=9000} end end rcon.print(1)' % (*caja_z, zx_, zy_)); W.F.clear(); W.guarda(); ce_z = W.centro; W.centro = lambda: (zx_, zy_); cp_z = W.cintas_pagables
        try: t1_, _ = W.mina("copper-ore", 900); k1_ = W.F[list(W.F)[-1]]["sale"]["tipo"]; W.desmonta(list(W.F)[-1]); W.cintas_pagables = lambda: ("transport-belt",); t2_, _ = W.mina("copper-ore", 1500); k2_ = W.F[list(W.F)[-1]]["sale"]["tipo"]
        finally: W.centro = ce_z; W.cintas_pagables = cp_z
        mira("mina: 900/min caben en cinta normal, y sin cinta rápida pagable se hace con la normal", k1_ == k2_ == "transport-belt", (k1_, k2_, t1_[:200], t2_[:200]))
    finally:
        W.L(S + 'for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end rcon.print(1)' % caja_z)
        W.F.clear(); W.F.update(Fz_); W.guarda(); hz1_ = W.mod("materiales") or {}; W.mod("cobra", q={k: hz1_[k] - hz0_.get(k, 0) for k in cb_z if hz1_.get(k, 0) > hz0_.get(k, 0)}); J.C.refresca(); W.caidos()
    # LABS QUE TRABAJAN: el que gasta su último frasco cuenta como que lo tiene; y un fluido a los laboratorios se rechaza sin romperse
    r_ = J.ejecuta({"action": "connect", "item": "crude-oil", "to": "labs"}); mira("labs: un fluido se rechaza con una razón", r_.startswith("NOT DONE") and "fluid" in r_, r_)
    ux_, uy_ = int(x) - 700, int(y) - 900; Fu_ = dict(W.F); caja_u = (ux_ - 20, uy_ - 20, ux_ + 20, uy_ + 20); W.F.clear(); vl_ = W.L("rcon.print(game.forces.player.laboratory_speed_modifier)"); W.L("game.forces.player.laboratory_speed_modifier=0 rcon.print(1)")
    try:
        W.L(S + 'for i=-1,1 do for j=-1,1 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() local t={} for i=-20,20 do for j=-20,20 do t[#t+1]={name="grass-1",position={%d+i,%d+j}} end end s.set_tiles(t) for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end s.create_entity{name="electric-energy-interface",position={%d,%d},force=f} s.create_entity{name="medium-electric-pole",position={%d+3.5,%d+.5},force=f} local l=s.create_entity{name="lab",position={%d+6.5,%d+.5},force=f} l.insert{name="automation-science-pack",count=1} storage=storage or {} f.technologies["automation"].researched=false f.research_queue={"automation"} rcon.print(1)' % (ux_, uy_, ux_, uy_, *caja_u, ux_, uy_, ux_, uy_, ux_, uy_))
        W.F["F955"] = {**base, "clase": "labs", "item": "labs", "conectado": ["power"], "caja": [ux_ + 5, uy_ - 1, ux_ + 8, uy_ + 2], "piezas": [["lab", ux_ + 6.5, uy_ + .5]]}; W.guarda(); J.corre(.02)
        q_ = W.J(S + 'local l=s.find_entities_filtered{name="lab",position={%d+6.5,%d+.5},radius=1}[1] rcon.print(helpers.table_to_json{l.status==defines.entity_status.working,l.get_inventory(defines.inventory.lab_input).get_item_count("automation-science-pack")})' % (ux_, uy_)); from factorio_ia.jugador import ESTADO as ES_; d_u = W.J(ES_)
        mira("labs: el que trabaja con su último frasco cuenta como que lo tiene", q_ == [True, 0] and [g[1] for g in d_u["grupos"] if g[2] == "working"] == [["automation"]] and "all its 1 labs have it" in W._llegan("automation-science-pack", "F955"), (q_, d_u["grupos"][:4], d_u["packs"]))
    finally:
        W.L(S + 'f.laboratory_speed_modifier=' + vl_ + ' f.technologies["automation"].researched=true for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end rcon.print(1)' % caja_u); W.F.clear(); W.F.update(Fu_); W.guarda(); J.C.refresca(); W.caidos()
    # PUNTO: clear_nests también acepta un punto del mapa, y el tren que un nido tapa dice cuál
    dn_ = W.J(S + 'local o={f.get_ammo_damage_modifier("bullet"),f.get_turret_attack_modifier("gun-turret"),f.get_gun_speed_modifier("bullet")} f.set_ammo_damage_modifier("bullet",.6) f.set_turret_attack_modifier("gun-turret",.6) f.set_gun_speed_modifier("bullet",.8) rcon.print(helpers.table_to_json(o))')
    c0x_, c0y_ = (int(v) for v in W.centro()); nx_, ny_ = c0x_ - 620, c0y_ + 620; Fn_ = dict(W.F); mn0_ = W.mod("materiales") or {}; en_o = W._enemigos
    vv_ = lambda: int(W.L(S + 'rcon.print(s.count_entities_filtered{type={"unit-spawner","turret"},force="enemy",area={{%d,%d},{%d,%d}}})' % (nx_ - 40, ny_ - 40, nx_ + 40, ny_ + 40)))
    W.L(S + 'local X,Y=%d,%d s.request_to_generate_chunks({X,Y},5) s.force_generate_chunk_requests() for _,e in pairs(s.find_entities_filtered{force="enemy",position={X,Y},radius=250}) do e.destroy() end for v=1,2 do for _,e in pairs(s.find_entities{{X-80,Y-80},{X+80,Y+80}}) do if e.valid and e.type~="character" then e.destroy() end end end local t={} for i=-80,80 do for j=-80,80 do t[#t+1]={name="grass-1",position={X+i,Y+j}} end end s.set_tiles(t) s.create_entity{name="biter-spawner",position={X,Y},force="enemy"} s.create_entity{name="small-worm-turret",position={X+6,Y+3},force="enemy"} local c0=s.find_entities_filtered{name="steel-chest"}[1] local c=s.create_entity{name="steel-chest",position=s.find_non_colliding_position("steel-chest",c0.position,30,1),force=f} c.insert{name="gun-turret",count=40} c.insert{name="firearm-magazine",count=1000} f.chart(s,{{X-80,Y-80},{X+80,Y+80}}) rcon.print(1)' % (nx_, ny_)); J.corre(.05)
    try:
        W._enemigos = lambda *a, **k: [e for e in en_o(*a, **k) if abs(e[0] - nx_) < 40 and abs(e[1] - ny_) < 40]; tx_ = W._nido_en_medio(nx_ - 40, ny_); W._enemigos = en_o
        mira("punto: el tren tapado por un nido lejano dice qué orden lo quita", re.search(r'"near":"(-?\d+),(-?\d+)"', tx_) and "too far" not in tx_, tx_)
        rl_ = J.ejecuta({"action": "clear_nests", "near": f"{nx_ + 130},{ny_}", "turrets": 8}); rm_ = J.ejecuta({"action": "clear_nests", "near": "al sur", "turrets": 8}); mira("punto: donde no hay nidos, o no es un punto, lo dice y no gasta", rl_.startswith("NOT DONE") and "60 tiles" in rl_ and rm_.startswith("NOT DONE") and vv_() == 2, (rl_, rm_, vv_()))
        q_ = re.search(r'"near":"([^"]+)"', tx_); rc_ = J.ejecuta({"action": "clear_nests", "near": q_[1] if q_ else f"{nx_},{ny_}", "turrets": 8}); mira("punto: ataca el nido de ese punto, lejos de la base", rc_.startswith("CLEARED") and vv_() == 0, (rc_, vv_()))
        mira("punto: no deja torretas allí ni apunta construcciones nuevas", int(W.L(S + 'rcon.print(s.count_entities_filtered{force=f,position={%d,%d},radius=70})' % (nx_, ny_))) == 0 and set(W.F) == set(Fn_), set(W.F) - set(Fn_))
    finally:
        W._enemigos = en_o; W.L(S + 'f.set_ammo_damage_modifier("bullet",%f) f.set_turret_attack_modifier("gun-turret",%f) f.set_gun_speed_modifier("bullet",%f) for _,e in pairs(s.find_entities_filtered{force="enemy",position={%d,%d},radius=250}) do e.destroy() end rcon.print(1)' % (*dn_, nx_, ny_))
        mn1_ = W.mod("materiales") or {}; W.mod("cobra", q={k: mn1_[k] - mn0_.get(k, 0) for k in ("gun-turret", "firearm-magazine") if mn1_.get(k, 0) > mn0_.get(k, 0)}); J.C.refresca(); W.caidos()
    # TANQUES: clear_nests también ataca con tanques, que van, disparan, vuelven y se recogen
    tx_, ty_ = int(x) - 300, int(y) + 2600; Ft_ = dict(W.F); caja_t = (tx_ - 120, ty_ - 70, tx_ + 120, ty_ + 70); ht0_ = W.mod("materiales") or {}; cosas_ = ("tank", "cannon-shell", "solid-fuel", "stone-wall")
    W.L(S + 'for i=-5,5 do for j=-4,4 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end for _,e in pairs(s.find_entities_filtered{position={%d,%d},radius=260,force="enemy"}) do e.destroy() end f.chart(s,{{%d,%d},{%d,%d}}) rcon.print(1)' % (tx_, ty_, caja_t[0], caja_t[2], caja_t[1], caja_t[3], *caja_t, tx_, ty_, *caja_t))
    ene_ = lambda: int(W.L(S + 'rcon.print(s.count_entities_filtered{force="enemy",type={"unit-spawner","turret"},area={{%d,%d},{%d,%d}}})' % caja_t)); hay_t = lambda k: (W.mod("materiales") or {}).get(k, 0)
    nidos_ = lambda n: W.L(S + 'local X,Y=%d,%d for i=0,%d do s.create_entity{name="biter-spawner",position={X+30+(i%%3)*8,Y+(i%%2)*9-4},force="enemy"} end s.create_entity{name="medium-worm-turret",position={X+25,Y+3},force="enemy"} f.chart(s,{{%d,%d},{%d,%d}}) rcon.print(1)' % (tx_, ty_, n - 1, *caja_t))
    fuera_ = lambda: json.loads(W.L(S + 'rcon.print(helpers.table_to_json{s.count_entities_filtered{name="tank"},s.count_entities_filtered{type="character",area={{%d,%d},{%d,%d}}},s.count_entities_filtered{type="character-corpse",area={{%d,%d},{%d,%d}}}})' % (*caja_t, *caja_t)))
    mur_ = lambda: json.loads(W.L(S + 'local n,v=0,0 for _,e in pairs(s.find_entities_filtered{name="stone-wall",force=f,area={{%d,%d},{%d,%d}}}) do n=n+1 v=v+e.health end rcon.print(helpers.table_to_json{n,v})' % caja_t))
    try:
        # la fábrica al oeste, una muralla mía en medio con un hueco al norte y otro al sur, y los nidos al este
        W.L(S + 'local X,Y=%d,%d s.create_entity{name="steel-chest",position={X-60.5,Y+.5},force=f} for j=-25,25 do s.create_entity{name="stone-wall",position={X-30.5,Y+j+.5},force=f} end rcon.print(1)' % (tx_, ty_))
        W.F.clear(); W.F["F980"] = {**base, "clase": "factory", "item": "iron-plate", "conectado": ["power"], "caja": [tx_ - 62, ty_ - 2, tx_ - 58, ty_ + 2], "piezas": [["steel-chest", tx_ - 60.5, ty_ + .5]]}; W.guarda(); nidos_(3); J.corre(.01); m0_ = mur_()
        W.L(S + 'local c=s.find_entities_filtered{name="steel-chest",position={%d+.5,%d+.5},radius=1}[1] c.insert{name="tank",count=2} c.insert{name="cannon-shell",count=400} c.insert{name="solid-fuel",count=200} rcon.print(1)' % (tx_ - 61, ty_)); t0_, b0_, c0_ = hay_t("tank"), hay_t("cannon-shell"), hay_t("solid-fuel")
        r_ = J.ejecuta({"action": "clear_nests", "near": "F980"}); r2_ = J.ejecuta({"action": "clear_nests", "near": "F980", "turrets": 4, "tanks": 1}); r3_ = J.ejecuta({"action": "clear_nests", "near": "F980", "tanks": 5}); r4_ = J.ejecuta({"action": "clear_nests", "near": "F980", "tanks": 0})
        mira("tanques: o torretas o tanques, y de 1 a 4", all(q.startswith("NOT DONE") for q in (r_, r2_, r3_, r4_)) and hay_t("tank") == t0_ and ene_() == 4, (r_, r2_, r3_, r4_))
        r_ = J.ejecuta({"action": "clear_nests", "near": "F980", "tanks": 1}); mira("tanques: uno solo acaba con tres nidos y un gusano", r_.startswith("CLEARED") and ene_() == 0 and "shell" in r_, (r_[:700], ene_()))
        mira("tanques: vuelve al almacén con lo que no ha gastado", hay_t("tank") == t0_ and b0_ - 60 <= hay_t("cannon-shell") < b0_ and hay_t("solid-fuel") >= c0_ - 50, (hay_t("tank"), t0_, hay_t("cannon-shell"), b0_, hay_t("solid-fuel"), c0_))
        mira("tanques: no deja conductor, ni cadáver, ni tanque suelto", fuera_() == [0, 0, 0], fuera_()); mira("tanques: rodea lo mío sin tocarlo", mur_() == m0_, (m0_, mur_()))
        # encerrado por completo: no hay camino y no gasta nada
        nidos_(3); W.L(S + 'local X,Y=%d,%d local t={} for i=8,60 do for j=-40,40 do if math.max(math.abs(i-34)-22,math.abs(j)-34)>=0 then t[#t+1]={name="water",position={X+i,Y+j}} end end end s.set_tiles(t) rcon.print(1)' % (tx_, ty_)); J.corre(.01); t1_, b1_ = hay_t("tank"), hay_t("cannon-shell")
        r_ = J.ejecuta({"action": "clear_nests", "near": "F980", "tanks": 1}); mira("tanques: sin camino no sale y no gasta", r_.startswith("NOT DONE") and hay_t("tank") == t1_ and hay_t("cannon-shell") == b1_ and fuera_() == [0, 0, 0], (r_[:500], fuera_()))
        W.L(S + 'local X,Y=%d,%d local t={} for i=8,60 do for j=-40,40 do t[#t+1]={name="grass-1",position={X+i,Y+j}} end end s.set_tiles(t) for _,e in pairs(s.find_entities_filtered{force="enemy",position={X,Y},radius=200}) do e.destroy() end rcon.print(1)' % (tx_, ty_))
        # una defensa que no puede: se retira o lo pierde, y lo cuenta tal como ha sido
        W.L(S + 'local X,Y=%d,%d for i=0,11 do s.create_entity{name="behemoth-worm-turret",position={X+34+(i%%4)*5,Y+math.floor(i/4)*5-5},force="enemy"} end f.chart(s,{{%d,%d},{%d,%d}}) rcon.print(1)' % (tx_, ty_, *caja_t)); J.corre(.01); t2_ = hay_t("tank")
        r_ = J.ejecuta({"action": "clear_nests", "near": "F980", "tanks": 1}); d_t = t2_ - hay_t("tank"); mira("tanques: si no puede, para y dice la verdad de lo que ha perdido", r_.startswith("STOPPED") and d_t in (0, 1) and (("ost 1 tank" in r_) == (d_t == 1)) and fuera_() == [0, 0, 0] and ene_() > 0, (r_[:700], d_t, fuera_(), ene_()))
        W.L(S + 'for _,e in pairs(s.find_entities_filtered{force="enemy",position={%d,%d},radius=200}) do e.destroy() end rcon.print(1)' % (tx_, ty_))
        # dos tanques, un grupo mayor
        W.L(S + 'local c=s.find_entities_filtered{name="steel-chest",position={%d+.5,%d+.5},radius=1}[1] c.insert{name="tank",count=%d} rcon.print(1)' % (tx_ - 61, ty_, d_t + 0)); nidos_(6); J.corre(.01); t3_ = hay_t("tank")
        r_ = J.ejecuta({"action": "clear_nests", "near": "F980", "tanks": 2}); mira("tanques: dos juntos acaban con un grupo mayor y vuelven", r_.startswith("CLEARED") and ene_() == 0 and hay_t("tank") == t3_ and fuera_() == [0, 0, 0] and mur_() == m0_, (r_[:700], ene_(), hay_t("tank"), t3_, fuera_(), m0_, mur_()))
        # las oleadas de torretas siguen igual, y sin la tecnología no hay tanques
        W.L(S + 'f.recipes["tank"].enabled=false for _,c in pairs(s.find_entities_filtered{type="container",force=f}) do c.remove_item{name="tank",count=1000} end rcon.print(1)'); J.C.refresca(); nidos_(1); J.corre(.01); b4_ = hay_t("cannon-shell")
        r_ = J.ejecuta({"action": "clear_nests", "near": "F980", "tanks": 1}); W.L(S + 'f.recipes["tank"].enabled=true rcon.print(1)'); J.C.refresca(); mira("tanques: sin la tecnología lo dice y no gasta", r_.startswith("NOT DONE") and "tank" in r_ and hay_t("cannon-shell") == b4_, r_[:500])
    finally:
        W.L(S + 'for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end rcon.print(1)' % caja_t)
        W.F.clear(); W.F.update(Ft_); W.guarda(); ht1_ = W.mod("materiales") or {}; W.mod("cobra", q={k: ht1_[k] - ht0_.get(k, 0) for k in cosas_ if ht1_.get(k, 0) > ht0_.get(k, 0)}); J.C.refresca(); W.caidos()
    # LO QUE COGEN MIENTRAS: si una máquina se lleva piezas del almacén mientras se fabrica, se hacen las que faltan
    mr0_ = W.mod("materiales") or {}; av_o = W._avanza; W.L(S + 'local c0=s.find_entities_filtered{name="steel-chest"}[1] local c=s.create_entity{name="steel-chest",position=s.find_non_colliding_position("steel-chest",c0.position,30,1),force=f} for n,q in pairs{["iron-plate"]=900,["steel-plate"]=200,stone=300,["iron-stick"]=100,["iron-gear-wheel"]=100} do c.insert{name=n,count=q} end rcon.print(1)')
    roba_ = {"n": 0, "q": {}, "veces": 1}
    def avr_(s_):
        r_ = av_o(s_)
        if roba_["n"] < roba_["veces"]: roba_["n"] += 1; W.mod("cobra", q=dict(roba_["q"]))
        return r_
    W._avanza = avr_
    try:
        W.mano_seg = 0; n0_ = (W.mod("materiales") or {}).get("rail", 0)
        if n0_ < 20: W.L('storage=storage or {} local s,f=game.surfaces.nauvis,game.forces.player local c=s.find_entities_filtered{name="steel-chest",force=f} for _,q in pairs(c) do if q.insert{name="rail",count=20}==20 then break end end rcon.print(1)')
        n0_ = (W.mod("materiales") or {}).get("rail", 0); pide_ = {"rail": n0_ + 30}
        for modo_, q_ in ((False, {"rail": 8}), (True, {"iron-stick": 100, "rail": 8})):
            roba_.update(n=0, q=q_, veces=1); W.mano_seg = 0; W.segundos = 0; ap_ = W.mod("materiales"); er_ = None; pide_ = {"rail": ap_.get("rail", 0) + 30}
            try: g_, prep_, cob_ = W._paga(dict(pide_), al_colocar=modo_); prep_(); cob_()
            except Exception as e: er_ = str(e)
            dp_ = W.mod("materiales"); mira(f"mientras: {'al colocar' if modo_ else 'antes'}, repone lo que se llevan y lo paga todo", er_ is None and not W.debe and dp_.get("rail", 0) == 0 or er_ is None and not W.debe and dp_.get("rail", 0) <= 1, (er_, W.debe, ap_.get("rail"), dp_.get("rail")))
        roba_.update(n=0, q={"stone": 100000}, veces=99); W.L('local s,f=game.surfaces.nauvis,game.forces.player for _,q in pairs(s.find_entities_filtered{name="steel-chest",force=f}) do if q.insert{name="rail",count=10}==10 then break end end rcon.print(1)'); W.mano_seg = 0; W.segundos = 0; roba_["q"]["rail"] = 3; er_ = None
        try: W._paga({"rail": 20})[1]()
        except Exception as e: er_ = str(e)
        mira("mientras: si no queda con qué hacerlo, lo dice y no se queda dando vueltas", er_ and "stock lost" in er_ and roba_["n"] <= 6, (er_, roba_["n"]))
    finally:
        W._avanza = av_o; W.mano_seg = 0; W.segundos = 0; mr1_ = W.mod("materiales") or {}; W.mod("cobra", q={k: mr1_[k] - mr0_.get(k, 0) for k in mr1_ if mr1_[k] > mr0_.get(k, 0)}); J.C.refresca(); W.caidos()
    # COMBATE: los números salen del juego y cambian con las mejoras; el estado cuenta quién ataca, qué hay puesto y adónde vuelven
    from factorio_ia import combate as CO_
    mods_ = W.J('local f=game.forces.player rcon.print(helpers.table_to_json{f.get_ammo_damage_modifier("bullet"),f.get_turret_attack_modifier("gun-turret"),f.get_gun_speed_modifier("bullet"),f.get_ammo_damage_modifier("landmine"),f.get_ammo_damage_modifier("flamethrower"),f.get_turret_attack_modifier("flamethrower-turret")})')
    pon_m = lambda *m: W.L('local f=game.forces.player f.set_ammo_damage_modifier("bullet",%f) f.set_turret_attack_modifier("gun-turret",%f) f.set_gun_speed_modifier("bullet",%f) f.set_ammo_damage_modifier("landmine",%f) f.set_ammo_damage_modifier("flamethrower",%f) f.set_turret_attack_modifier("flamethrower-turret",%f) rcon.print(1)' % m)
    def dps_(bala, malo, arma="gun-turret"):
        d = W.J(CO_.DATOS); a = next(a for a in d["armas"] if a["arma"] == arma and (not bala or a.get("bala") == bala)); m = next(m for m in d["malos"] if m["n"] == malo); return CO_.contra(a, m)
    px_, py_ = int(x) - 900, int(y) + 900; Fp_ = dict(W.F)
    try:
        pon_m(0, 0, 0, 0, 0, 0); b0_ = dps_("firearm-magazine", "behemoth-biter"); g0_ = dps_("firearm-magazine", "big-biter"); m0_ = dps_(None, "behemoth-biter", "land-mine"); f0_ = dps_(None, "behemoth-biter", "flamethrower-turret")
        pon_m(.8, .8, .8, 0, .6, .6); b1_ = dps_("piercing-rounds-magazine", "behemoth-biter"); f1_ = dps_(None, "behemoth-biter", "flamethrower-turret"); q0_ = J.ejecuta({"action": "combat_stats"})
        mira("combate: lo que se midió en el juego sale en la cuenta", b0_[1] is None and 1.5 < g0_[0] < 2.1 and abs(b1_[0] - 225.5) < 2 and abs(m0_[0] - 214) < 1 and abs(f0_[0] - 260) < 10 and abs(f1_[0] - 675) < 25, (b0_, g0_, b1_, m0_, f0_, f1_))
        pon_m(2, 2, 2, 0, .6, .6); q1_ = J.ejecuta({"action": "combat_stats"}); mira("combate: cambia al investigar mejoras", q0_ != q1_ and "firearm-magazine: 45 physical damage per shot" in q1_ and len(q1_) < 8500 and all(k in q1_ for k in ("behemoth-biter: 3000 health", "big-worm-turret", "biter-spawner", "Killed by")), (q1_[:900], len(q1_)))
        W.F.clear(); W.L(S + 's.request_to_generate_chunks({%d,%d},1) s.force_generate_chunk_requests() local t={} for i=-20,20 do for j=-20,20 do t[#t+1]={name="grass-1",position={%d+i,%d+j}} end end s.set_tiles(t) rcon.print(1)' % (px_, py_, px_, py_))
        W.F["F954"] = {**base, "clase": "factory", "item": "x", "conectado": ["power"], "caja": [px_ - 9, py_, px_ + 9, py_], "piezas": [["iron-chest", px_ + i + .5, py_ + .5] for i in range(9)]}; W.guarda()
        for v_ in range(3):
            W.L(S + 'local b=s.create_entity{name="medium-biter",position={%d,%d},force="enemy"} for i=0,2 do local c=s.create_entity{name="iron-chest",position={%d+%d+i+.5,%d+.5},force=f} c.die("enemy",b) end b.destroy() rcon.print(1)' % (px_, py_ + 8, px_, 3 * v_, py_)); J.corre(6 if v_ < 2 else .02)
        e_ = J.estado(); li_ = next((q for q in e_.split("\n") if q.startswith("Enemies: ")), ""); mira("combate: el estado dice quién ataca, qué defensas hay y adónde vuelven", "evolution" in li_ and re.search(r"medium-biter", li_) and re.search(r"gun-turret \d", li_) and re.search(r"F954 3 times, 9 pieces", li_) and "combat_stats" in li_, li_ or e_[:600])
    finally:
        pon_m(*mods_); W.F.clear(); W.F.update(Fp_); W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities_filtered{area={{%d,%d},{%d,%d}},type={"entity-ghost","container"}}) do e.destroy() end rcon.print(1)' % (px_ - 20, py_ - 20, px_ + 20, py_ + 20)); J.C.refresca(); W.caidos()
    # ZONA: near dice por dónde, y el programa encaja las piezas
    qx_, qy_ = int(x) - 1500, int(y) + 1500; Fq_ = dict(W.F); caja_q = (qx_ - 260, qy_ - 200, qx_ + 260, qy_ + 200); hq0_ = W.mod("materiales") or {}; rico_ = {"assembling-machine-3": 20, "transport-belt": 800, "underground-belt": 100, "splitter": 20, "inserter": 100, "fast-inserter": 60, "long-handed-inserter": 40, "medium-electric-pole": 60, "small-electric-pole": 100, "lab": 6, "electric-mining-drill": 40, "solar-panel": 60, "accumulator": 60, "iron-plate": 800, "pipe": 100, "pipe-to-ground": 40}
    W.L(S + 'for i=-9,9 do for j=-7,7 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end for _,e in pairs(s.find_entities_filtered{position={%d,%d},radius=420,force="enemy"}) do e.destroy() end local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) f.chart(s,{{%d,%d},{%d,%d}}) rcon.print(1)' % (qx_, qy_, *caja_q, qx_, qy_, caja_q[0], caja_q[2], caja_q[1], caja_q[3], *caja_q))
    W.L(S + 'local X,Y=%d,%d for k=0,2 do local c=s.create_entity{name="steel-chest",position={X+.5+k,Y+.5},force=f} if k==0 then for n,q in pairs(helpers.json_to_table([==[%s]==])) do local h=q while h>0 do local z=c.insert{name=n,count=h} if z==0 then c=s.create_entity{name="steel-chest",position={X+.5+(k+3),Y+.5},force=f} k=k+1 end h=h-z end end end end for i=-12,12 do for j=-5,5 do s.create_entity{name="iron-ore",position={X-60+i,Y+j},amount=9000} s.create_entity{name="iron-ore",position={X+170+i,Y+j},amount=9000} end end rcon.print(1)' % (qx_, qy_, json.dumps(rico_)))
    ce_q = W.centro; dist_q = lambda n, p: math.hypot(max(W.F[n]["caja"][0] - p[0], 0, p[0] - W.F[n]["caja"][2]), max(W.F[n]["caja"][1] - p[1], 0, p[1] - W.F[n]["caja"][3])); W.F.clear()
    W.F["F960"] = {**base, "clase": "factory", "item": "x", "conectado": ["power"], "caja": [qx_ - 4, qy_ - 4, qx_ + 8, qy_ + 4], "piezas": [["steel-chest", qx_ + .5, qy_ + .5]]}; W.guarda(); W.centro = lambda: (qx_, qy_)
    def pon_(a):
        antes = set(W.F); r = J.ejecuta(a); n = [k for k in W.F if k not in antes]; return r, (n[0] if n else None)
    def fabrica_(**k):
        J.ejecuta({"action": "requirements", "item": "iron-gear-wheel", "per_min": 60, "available": ["iron-plate"]}); return pon_({"action": "build", "steps": [{"make": "iron-gear-wheel", "machine": "assembling-machine-3", "count": 1, "inputs": ["iron-plate"]}], **k})
    try:
        import math; p1_, p2_ = (qx_ + 120, qy_ - 120), (qx_ - 130, qy_ + 110); ra_, a_ = fabrica_(near=f"{p1_[0]},{p1_[1]}"); rb_, b_ = fabrica_(near=f"{p2_[0]}, {p2_[1]}")
        mira("zona: una fábrica va al punto que se pide", a_ and b_ and dist_q(a_, p1_) <= 40 and dist_q(b_, p2_) <= 40, (ra_[:400], rb_[:400], a_ and dist_q(a_, p1_), b_ and dist_q(b_, p2_)))
        rc_, c_ = fabrica_(near=b_ or "F960"); mira("zona: junto a una construcción mía", c_ and b_ and dist_q(c_, p2_) <= 90 and c_ != b_, (rc_[:400], c_ and dist_q(c_, p2_)))
        rd_, d_z = fabrica_(near="mi casa"); n0_ = W.mod("materiales"); re_, e_ = fabrica_(near="F777"); mira("zona: lo que no entiende lo dice y no gasta", d_z is None and e_ is None and rd_.startswith("NOT") and "north" in rd_ and "F777" in re_ and W.mod("materiales") == n0_, (rd_[:300], re_[:300]))
        rl_, l_z = pon_({"action": "labs", "count": 2, "near": f"{p1_[0]},{p1_[1] + 60}"}); mira("zona: laboratorios donde se pide", l_z and dist_q(l_z, (p1_[0], p1_[1] + 60)) <= 60, (rl_[:400], l_z and dist_q(l_z, (p1_[0], p1_[1] + 60))))
        rm_, m_ = pon_({"action": "mine", "item": "iron-ore", "per_min": 120, "near": f"{qx_ + 165},{qy_}"}); rn_, n_ = pon_({"action": "mine", "item": "iron-ore", "per_min": 120}); mira("zona: la mina va a la veta que se pide, y sin near a la de siempre", m_ and n_ and dist_q(m_, (qx_ + 170, qy_)) <= 20 and dist_q(n_, (qx_ - 60, qy_)) <= 20, (rm_[:300], rn_[:300]))
        rs_, s_ = pon_({"action": "power_plant", "mw": .5, "kind": "solar", "near": "north"}); mira("zona: al norte es más allá de lo último que hay al norte", s_ and W.F[s_]["caja"][3] < min(W.F[k]["caja"][1] for k in W.F if k != s_) + 1, (rs_[:400], s_ and W.F[s_]["caja"]))
        W.L(S + 'for i=-1,1 do for j=-1,1 do s.create_entity{name="biter-spawner",position={%d+i*30,%d+j*30},force="enemy"} end end f.chart(s,{{%d,%d},{%d,%d}}) rcon.print(1)' % (qx_ - 180, qy_ - 120, *caja_q)); rf_, f_ = fabrica_(near=f"{qx_ - 180},{qy_ - 120}"); mira("zona: aunque se lo pidan, no se pega a un nido", (f_ is None and rf_.startswith("NOT")) or f_ and all(dist_q(f_, (qx_ - 180 + i * 30, qy_ - 120 + j * 30)) >= 36 for i in (-1, 0, 1) for j in (-1, 0, 1)), (rf_[:400], f_ and W.F[f_]["caja"]))
        rg_, g_ = fabrica_(); mira("zona: no se queda para el pedido siguiente", g_ and dist_q(g_, (qx_, qy_)) <= 90, (rg_[:300], g_ and W.F[g_]["caja"]))
        r7_, l7_ = fabrica_(near=f"{qx_ + 900},{qy_}"); r8_, l8_ = pon_({"action": "build", "steps": [{"make": "iron-gear-wheel", "machine": "assembling-machine-3", "count": 1, "inputs": ["iron-plate"]}]})
        mira("zona: si ahí no cabe dice dónde sí, y sin near ya no insiste en ese sitio", l7_ is None and re.search(r"the closest is \d+ tiles away, around \(-?\d+,-?\d+\)", r7_) and l8_ and dist_q(l8_, (qx_, qy_)) <= 90, (r7_[:300], r8_[:300]))
    finally:
        W.centro = ce_q; W.L(S + 'for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end rcon.print(1)' % caja_q)
        W.F.clear(); W.F.update(Fq_); W.guarda(); hq1_ = W.mod("materiales") or {}; W.mod("cobra", q={k: hq1_[k] - hq0_.get(k, 0) for k in hq1_ if hq1_[k] > hq0_.get(k, 0)}); J.C.refresca(); W.caidos()
    # ECHAR: si no había más, no dice a la vez que queda en el almacén; lo que llega mientras tanto se cuenta aparte
    ex_, ey_ = int(x) - 700, int(y) + 700; Fe_ = dict(W.F); cob_ = J._cobra_tiempo
    try:
        W.F.clear(); W.L(S + 's.request_to_generate_chunks({%d,%d},1) s.force_generate_chunk_requests() local t={} for i=-12,12 do for j=-12,12 do t[#t+1]={name="grass-1",position={%d+i,%d+j}} end end s.set_tiles(t) for _,e in pairs(s.find_entities_filtered{area={{%d-12,%d-12},{%d+12,%d+12}}}) do if e.type~="character" then e.destroy() end end s.create_entity{name="stone-furnace",position={%d,%d},force=f} rcon.print(1)' % (ex_, ey_, ex_, ey_, ex_, ey_, ex_, ey_, ex_, ey_))
        W.F["F955"] = {**base, "clase": "factory", "item": "iron-plate", "conectado": ["power"], "caja": [ex_ - 1, ey_ - 1, ex_ + 1, ey_ + 1], "piezas": [["stone-furnace", ex_, ey_]]}; W.guarda()
        hay_ = (W.mod("materiales") or {}).get("wood", 0); cofre_ = lambda n: W.L(S + 'local c=s.create_entity{name="steel-chest",position={%d.5,%d.5},force=f} c.insert{name="wood",count=%d} rcon.print(1)' % (ex_ + 6, ey_ + 6, n))
        def llega_(): cofre_(11); return cob_()
        J._cobra_tiempo = llega_
        if not hay_: W.L(S + 'local c=s.create_entity{name="steel-chest",position={%d.5,%d.5},force=f} c.insert{name="wood",count=3} rcon.print(1)' % (ex_ + 8, ey_ + 6))
        r_ = J.ejecuta({"action": "feed", "item": "wood", "count": 2000, "to": "F955"})
        mira("feed: lo que llega después no se confunde con lo que había", f"FED {hay_ or 3} wood" in r_ and "there was no more in stock; 11 wood have reached it since then" in r_, (hay_, r_))
    finally:
        J._cobra_tiempo = cob_; W.F.clear(); W.F.update(Fe_); W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities_filtered{area={{%d-12,%d-12},{%d+12,%d+12}},force="player"}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % (ex_, ey_, ex_, ey_)); J.C.refresca()
    # SABER: una tecnología que se desbloquea haciendo algo dice qué hay que hacer, y cuánto
    d_t = W.J('local r={} for _,t in pairs(game.forces.player.technologies) do local g=t.prototype.research_trigger if g and t.enabled then r[#r+1]={n=t.name,h=t.researched,t=g.type,c=g.count or 1} end end rcon.print(helpers.table_to_json(r))')
    e_t = next(q for q in d_t if q["n"] == "electronics"); s_t = next(q for q in d_t if q["n"] == "steam-power"); W.L('local f=game.forces.player f.technologies["electronics"].researched=false f.technologies["steam-power"].researched=false rcon.print(1)')
    try: r_t = J.ejecuta({"action": "research", "names": ["electronics", "steam-power"]})
    finally: W.L('local f=game.forces.player for _,n in ipairs{"steam-power","electronics"} do f.technologies[n].researched=true end rcon.print(1)') if e_t["h"] and s_t["h"] else None
    mira("research: dice qué desbloquea lo que no va con ciencia", f"craft item {e_t['c']} copper-plate" in r_t and re.search(r"steam-power: [^;]*craft item \d+ iron-plate", r_t) and "doing something" not in r_t, r_t)
    # CLARAS: la previsión no promete minutos con todo parado, el plan de cinta normal cuenta por qué tampoco, y defend pone las que caben
    from factorio_ia.jugador import Partida as Pa_; from factorio_ia.mundo import NoSePuede as NS_
    pv_ = lambda G_, w_: Pa_.prevision({"vel": 105, "flujo": [], "hay": {"A": 999, "B": 999}, "labs": {"working": w_, "missing_science_packs": 105 - w_}, "packs": {"A": 90, "B": 36}, "grupos": G_, "plan": [["t", 1000, 1, {"A": 1, "B": 1}]]})
    a_, m_, _ = pv_([[1, ["A"], "missing_science_packs"]] * 69 + [[1, ["B"], "missing_science_packs"]] * 36, 0); b_, n_, _ = pv_([[1, ["A", "B"], "working"]] * 105, 105)
    mira("previsión: parada no es un minuto", "research is stopped" in a_ and "then research stops unless" not in a_ and not any("queue more technologies" in q for q in m_) and "then research stops unless" in b_ and any("queue more technologies" in q for q in n_), (a_[:900], m_, b_[:300]))
    cw_ = W.conecta; cp_ = W.cintas_pagables; Fk_ = dict(W.F); W.F["F958"] = {**base, "clase": "factory", "item": "x", "conectado": [], "caja": [int(x), int(y), int(x) + 1, int(y) + 1], "piezas": []}; k_ = "F958"
    def falla_(*q, **z): raise NS_("not enough materials: missing " + ("99 iron-plate" if W.solo_normal else "3137 iron-gear-wheel") + " (not in the chests and it cannot be made by hand from what there is)")
    try: W.conecta = falla_; W.cintas_pagables = lambda: ("transport-belt", "fast-transport-belt"); rt_ = J.ejecuta({"action": "connect", "item": "iron-plate", "to": k_})
    finally: W.__dict__.pop("conecta", None); W.__dict__.pop("cintas_pagables", None); W.F.clear(); W.F.update(Fk_); W.guarda()
    mira("connect: dice que con cinta normal tampoco, y qué falta", rt_.startswith("NOT DONE") and "3137 iron-gear-wheel" in rt_ and "With plain transport-belt it cannot be done either" in rt_ and "99 iron-plate" in rt_, rt_[:700])
    wx_, wy_ = int(x) + 900, int(y) + 900; Fw_ = dict(W.F)
    try:
        W.F.clear(); W.L(S + 's.request_to_generate_chunks({%d,%d},2) s.force_generate_chunk_requests() for v=1,2 do for _,e in pairs(s.find_entities{{%d-40,%d-40},{%d+40,%d+40}}) do if e.valid and e.type~="character" then e.destroy() end end end local t={} for i=-40,40 do for j=-40,40 do t[#t+1]={name=(math.abs(i)<=9 and math.abs(j)<=4) and "grass-1" or "deepwater",position={%d+i,%d+j}} end end s.set_tiles(t) local c=s.create_entity{name="steel-chest",position={%d.5,%d.5},force=f} c.insert{name="gun-turret",count=20} c.insert{name="firearm-magazine",count=400} f.chart(s,{{%d-40,%d-40},{%d+40,%d+40}}) rcon.print(1)' % (wx_, wy_, *([wx_, wy_] * 6)))
        W.F["F957"] = {**base, "clase": "factory", "item": "x", "conectado": ["power"], "caja": [wx_ - 1, wy_ - 1, wx_ + 2, wy_ + 2], "piezas": [["steel-chest", wx_ + .5, wy_ + .5]]}; W.guarda()
        rd_ = J.ejecuta({"action": "defend", "factory": "F957", "turrets": 12, "kind": "gun-turret"}); dn_ = next((q for k, q in W.F.items() if k != "F957"), None); hay_ = len(dn_["piezas"]) if dn_ else 0
        mira("defend: pone las que caben y lo dice", 0 < hay_ < 12 and dn_["por_min"] == hay_ and f"You asked for 12: there is room for only {hay_} there" in rd_, (hay_, rd_[:500]))
    finally:
        W.F.clear(); W.F.update(Fw_); W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities_filtered{area={{%d-40,%d-40},{%d+40,%d+40}},force="player"}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % ((wx_, wy_) * 2)); J.C.refresca()
    # NOMBRES: en un estado largo, cada avería dice qué fábrica es, sin pasarse del tope
    from factorio_ia import jugador as JG_
    Fn_ = dict(W.F); fa_ = J.fallos; I_ = ("iron-gear-wheel", "utility-science-pack", "battery", "copper-cable")
    try:
        W.F.clear()
        for i_ in range(80): W.F[f"F{600 + i_}"] = {**base, "clase": "factory" if i_ % 5 else "mine", "item": I_[i_ % 4] if i_ % 5 else "iron-ore", "conectado": ["power"], "caja": [int(x) + 9 * i_, int(y) + 700, int(x) + 9 * i_ + 3, int(y) + 703], "piezas": []}
        J.fallos = lambda *q, **z: {f"F{600 + i_}": f"it is stopped now: item_ingredient_shortage (missing thing-{i_ % 9})" for i_ in range(80)}
        en_ = J.estado(); ln_ = [q for q in en_.split("\n") if ": PROBLEM: " in q]
        mira("estado: las averías dicen qué hace cada fábrica", len(en_) <= JG_.TOPE_MAX and "F601 utility-science-pack" in "\n".join(ln_) and "F602 battery" in "\n".join(ln_) and "F605 " not in "\n".join(ln_), (len(en_), ln_[:4]))
    finally: J.__dict__.pop("fallos", None); W.F.clear(); W.F.update(Fn_); W.guarda()
    # MURO: con edificios en medio por todos lados, pone el que cabe y dice qué queda sin cerrar
    import math; mx_, my_ = int(x) - 900, int(y) + 900; Fm_ = dict(W.F)
    W.L(S + 's.request_to_generate_chunks({%d,%d},3) s.force_generate_chunk_requests() for v=1,2 do for _,e in pairs(s.find_entities{{%d-45,%d-45},{%d+45,%d+45}}) do if e.valid and e.type~="character" then e.destroy() end end end local t={} for i=-45,45 do for j=-45,45 do t[#t+1]={name="grass-1",position={%d+i,%d+j}} end end s.set_tiles(t) local c=s.create_entity{name="steel-chest",position={%d+40.5,%d+.5},force=f} c.insert{name="stone-wall",count=500} s.create_entity{name="iron-chest",position={%d+.5,%d+.5},force=f} for i=3,30 do s.create_entity{name="iron-chest",position={%d+i+.5,%d+.5},force=f} end f.chart(s,{{%d-45,%d-45},{%d+45,%d+45}}) rcon.print(1)' % ((mx_, my_) * 9))
    try:
        W.F["F955"] = {**base, "clase": "factory", "item": "x", "conectado": ["power"], "caja": [mx_, my_, mx_ + 1, my_ + 1], "piezas": [["iron-chest", mx_ + .5, my_ + .5]]}; W.guarda(); a0_ = set(W.F)
        rm_ = J.ejecuta({"action": "wall", "factory": "F955", "layers": 1}); nm_ = next((q for q in W.F if q not in a0_), None); pz_ = {(math.floor(p[1]), math.floor(p[2])) for p in W.F[nm_]["piezas"]} if nm_ else set()
        ani_ = {(mx_ + i, my_ + j) for i in range(-3, 4) for j in range(-3, 4) if max(abs(i), abs(j)) == 3}
        mira("muro: con vecinos en medio pone el que cabe y lo dice", rm_.startswith("PLACED") and pz_ == ani_ - {(mx_ + 3, my_)} and "not a closed ring" in rm_ and "walk in" not in rm_, (rm_[:600], sorted(ani_ ^ pz_)[:8]))
    finally:
        W.F.clear(); W.F.update(Fm_); W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities_filtered{area={{%d-45,%d-45},{%d+45,%d+45}},force="player"}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % ((mx_, my_) * 2)); J.C.refresca()
    # GASTO: una orden que fabrica, pone y luego se deshace dice qué se fabricó y se queda en el almacén
    from factorio_ia.mundo import NoSePuede as NS_
    qx_, qy_ = int(x) + 900, int(y) - 900; cw_ = W.conecta; Fg_ = dict(W.F)
    W.L(S + 's.request_to_generate_chunks({%d,%d},1) s.force_generate_chunk_requests() for _,e in pairs(s.find_entities{{%d-20,%d-20},{%d+20,%d+20}}) do if e.type~="character" then e.destroy() end end local t={} for i=-20,20 do for j=-20,20 do t[#t+1]={name="grass-1",position={%d+i,%d+j}} end end s.set_tiles(t) local c=s.create_entity{name="steel-chest",position={%d.5,%d.5},force=f} c.insert{name="iron-plate",count=100} f.chart(s,{{%d-20,%d-20},{%d+20,%d+20}}) rcon.print(1)' % ((qx_, qy_) * 7))
    try:
        W.F["F959"] = {**base, "clase": "factory", "item": "x", "conectado": [], "caja": [qx_, qy_, qx_ + 1, qy_ + 1], "piezas": []}
        def falla_(*q, **z):
            hay_ = (W.mod("materiales") or {}).get("iron-chest", 0); E_ = [{"name": "iron-chest", "x": qx_ + 3.5 + i_ % 14, "y": qy_ + 3.5 + i_ // 14, "dir": 0} for i_ in range(hay_ + 2)]
            W.construye(E_); W.mod("desmonta", piezas=W._lista(E_), deshacer=True); raise NS_("no room beside the belt")
        W.conecta = falla_; rg_ = J.ejecuta({"action": "connect", "item": "coal", "to": "F959"})
        W.F["F956"] = {**base, "clase": "defence", "item": "firearm-magazine", "por_min": 3, "conectado": ["power"], "caja": [qx_, qy_, qx_ + 1, qy_ + 1], "piezas": []}; W.F["F956"].pop("destino", None); es_ = J.estado(); W.F.pop("F956")
        mira("torretas sin nada que proteger: no dice None", "None" not in es_ and "3 gun turrets" in es_, [q for q in es_.split("\n") if "F956" in q])
        mira("rechazo tras deshacer: dice lo que se fabricó", rg_.startswith("NOT DONE: no room") and "stays in stock: 2 iron-chest" in rg_, rg_[:500])
    finally:
        W.__dict__.pop("conecta", None); W.F.clear(); W.F.update(Fg_); W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities_filtered{area={{%d-20,%d-20},{%d+20,%d+20}},force="player"}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % ((qx_, qy_) * 2)); J.C.refresca()
    # LABS: si no caben todos juntos, pone el bloque más grande que quepa y dice cuántos faltan; si no cabe ninguno, da el paso siguiente
    from factorio_ia.mundo import NoSePuede as NS_
    bl_ = W._bloque_labs; ju_ = W._junto; lz_ = W.luz; Fl_ = dict(W.F); pr_ = []
    def bloque_(n, nom, *q):
        pr_.append(n)
        if n > tope_: raise NS_("no free ground for a lab block with at least three belts")
        k = W.nueva(clase="labs", item="research", por_min=n, caja=[int(x), int(y), int(x) + 1, int(y) + 1], piezas=[]); return "PLACED", {"lab": n}
    try:
        W._bloque_labs = bloque_; W._junto = lambda *q, **z: ([], 0); W.luz = lambda *q, **z: ("", {}); tope_ = 10
        try: t_, g_ = W.laboratorios(20)
        except NS_ as e: t_, g_ = str(e), {}
        mira("labs: pone los que caben juntos y dice cuántos faltan", g_.get("lab") == 10 and pr_ == [20, 15, 10] and "Only 10 of the 20" in t_ and "other 10" in t_, (t_[:400], pr_))
        tope_ = 0; r_ = J.ejecuta({"action": "labs", "count": 20}); mira("labs: sin sitio para ninguno, dice qué hacer", r_.startswith("NOT DONE: ") and "not even for 5 labs" in r_ and "near" in r_ and ".." not in r_ and "The other" not in r_, r_[:400])
    finally:
        for k_ in ("_bloque_labs", "_junto", "luz"): W.__dict__.pop(k_, None)
        W.F.clear(); W.F.update(Fl_); W.guarda()
    # DUDAS: lo que se paga dice cuánto queda, y la lista de tecnologías no confunde la ciencia con la tecnología del mismo nombre
    g_ = {"iron-plate": 3, "wood": 1}; T_ = W.mod("materiales") or {}; rp_ = J._g(("PLACED: x.", g_)); mira("pago: dice lo que queda de cada cosa", rp_ == f"PLACED: x. Paid: 3 iron-plate, 1 wood. Left in stock of those: {T_.get('iron-plate', 0)} iron-plate, {T_.get('wood', 0)} wood." and J._g(("x", {})) == "x", rp_)
    W.L('local f=game.forces.player f.research_queue={} f.technologies["automation"].researched=false rcon.print(1)')
    try: et_ = J.estado()
    finally: W.L('game.forces.player.technologies["automation"].researched=true rcon.print(1)')
    mira("estado: las tecnologías van por los paquetes que gastan", "- use automation packs: " in et_ and "automation x10" in et_, [q for q in et_.split("\n") if " packs: " in q or "Technologies" in q][:5])
    import tempfile as tf_, pathlib as pl_; from factorio_ia import herramientas as he_
    va_, he_.AVISOS = he_.AVISOS, pl_.Path(tf_.mkdtemp()) / "avisos.jsonl"
    try: he_.guarda_sospecha("p", 1, ["cambia de opinión 15 veces"], [{"accion": {"action": "wait"}, "resultado": "r", "pensado": "INICIO" + "a" * 20000}], "corte"); av_ = json.loads(he_.AVISOS.read_text(encoding="utf-8"))
    finally: he_.AVISOS = va_
    mira("corte: se guarda el pensamiento entero", len(av_["pensado"]) == 20006 and av_["pensado"].startswith("INICIO"), len(av_["pensado"]))
    # INVESTIGA: research dice cuánto tarda y qué paquetes faltan, y el estado dice lo que ha terminado y lo que abre
    n_ = ("automation", "assembling-machine-1"); W.L('local f=game.forces.player f.research_queue={} f.technologies["automation"].researched=false rcon.print(1)'); J.estado()
    lb_ = W.L(S + 'rcon.print(s.count_entities_filtered{force=f,type="lab"})'); ri_ = J.ejecuta({"action": "research", "names": [n_[0]]})
    mira("research: dice cuánto tarda o que no hay laboratorios", (" min (" in ri_ and ("must reach them" in ri_ or "just wait" in ri_)) if lb_ != "0" else "no labs yet" in ri_, (lb_, ri_[:600]))
    W.L('local t=game.forces.player.technologies["%s"] t.researched=true rcon.print(1)' % n_[0]); e1_ = J.estado(); e2_ = J.estado()
    mira("estado: dice lo que ha terminado y lo que abre, una sola vez", "FINISHED since your last status: " in e1_ and n_[0] in e1_ and n_[1] in e1_ and "FINISHED since" not in e2_, [q for q in e1_.split("\n") if "Research" in q or "FINISHED" in q])
    # con un laboratorio de verdad: el tiempo que anuncia es el que tarda
    lx_, ly_ = int(x) + 900, int(y) + 100
    W.L(S + 's.request_to_generate_chunks({%d,%d},1) s.force_generate_chunk_requests() for _,e in pairs(s.find_entities{{%d-15,%d-15},{%d+15,%d+15}}) do if e.type~="character" then e.destroy() end end local t={} for i=-15,15 do for j=-15,15 do t[#t+1]={name="grass-1",position={%d+i,%d+j}} end end s.set_tiles(t) local q=f.technologies["automation"] q.researched=false f.research_queue={} local l=s.create_entity{name="lab",position={%d+.5,%d+.5},force=f} l.insert{name="automation-science-pack",count=4} s.create_entity{name="electric-energy-interface",position={%d+5,%d+5},force=f} s.create_entity{name="medium-electric-pole",position={%d+2.5,%d+2.5},force=f} rcon.print(1)' % ((lx_, ly_) * 7))
    try:
        J.estado(); r1_ = J.ejecuta({"action": "research", "names": ["automation"]})
        mira("research: con pocos paquetes dice cuántos faltan", "6 automation-science-pack more must reach them" in r1_ and "1 lab," in r1_, r1_)
        W.L(S + 'local l=s.find_entity("lab",{%d+.5,%d+.5}) l.insert{name="automation-science-pack",count=6} rcon.print(1)' % (lx_, ly_)); r2_ = J.ejecuta({"action": "research", "names": ["automation"]}); m_ = float(re.search(r"automation (\d+\.\d) min", r2_)[1])
        J.corre(max(.1, m_ - .3)); a_ = W.L('rcon.print(tostring(game.forces.player.technologies["automation"].researched))'); J.corre(.5); b_ = W.L('rcon.print(tostring(game.forces.player.technologies["automation"].researched))'); e3_ = J.estado()
        mira("research: el tiempo que anuncia es el que tarda, y el estado lo dice al acabar", "just wait" in r2_ and (a_, b_) == ("false", "true") and "FINISHED since your last status: automation (unlocks" in e3_, (r2_, m_, a_, b_, [q for q in e3_.split("\n") if "FINISHED" in q]))
    finally:
        W.L(S + 'for _,e in pairs(s.find_entities_filtered{area={{%d-15,%d-15},{%d+15,%d+15}},force=f}) do if e.type~="character" then e.destroy() end end f.research_queue={} f.technologies["automation"].researched=true rcon.print(1)' % ((lx_, ly_) * 2)); J.C.refresca(); W.caidos()
    # ESPERA: una orden larga no se pierde ni se repite, y research no manda esperar sin luz o con las ciencias repartidas
    import time as ti_, threading as th_; from factorio_ia import mcp as mc_; from factorio_ia.jugador import Partida as Pa_
    s_ = mc_.Servidor(); s_.espera = .3; vi_ = []; pu_ = th_.Event()
    class Jf_:
        def ejecuta(self, d):
            vi_.append(d["action"]); d["action"] == "connect" and pu_.wait(20); return "CONNECTED: ok" if d["action"] == "connect" else "ESTADO bien"
    s_.J = Jf_(); us_ = lambda n, **a: s_.atiende({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": n, "arguments": a}})["result"]
    a_ = us_("connect", item="coal", to="F1"); b_ = us_("mine", item="coal", per_min=60); pu_.set(); ti_.sleep(.1); c_ = us_("status"); e_ = us_("status"); tx_ = [q["content"][0]["text"] for q in (a_, b_, c_, e_)]
    mira("mcp: la orden larga avisa, no se repite y su resultado llega después", "STILL WORKING" in tx_[0] and "was NOT run" in tx_[1] and "RESULT OF YOUR EARLIER ORDER" in tx_[2] and "CONNECTED: ok" in tx_[2] and "ESTADO bien" in tx_[2] and "EARLIER" not in tx_[3] and vi_ == ["connect", "status", "status"], (tx_, vi_))
    s_.atiende({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"clientInfo": {"name": "codex-mcp-client"}}}); mira("mcp: con Codex avisa antes de sus 60 segundos", s_.espera < 60, s_.espera)
    pv_ = lambda n_: Pa_.prevision({"vel": 2, "flujo": [], "hay": {"A": 999}, "labs": {"working": 2 - n_, "no_power": n_}, "packs": {"A": 2}, "grupos": [[1, ["A"], "no_power" if i_ < n_ else "working"] for i_ in range(2)], "plan": [["t", 100, 1, {"A": 1}]]})[0]
    mira("previsión: sin luz dice que está parada", "no lab has electricity" in pv_(2) and "research is stopped" in pv_(2) and "until they get power" in pv_(2) and "Total 50 min" in pv_(0), (pv_(2), pv_(0)))
    hx_, hy_ = int(x) + 900, int(y) + 300
    W.L(S + 's.request_to_generate_chunks({%d,%d},1) s.force_generate_chunk_requests() for _,e in pairs(s.find_entities{{%d-15,%d-15},{%d+15,%d+15}}) do if e.type~="character" then e.destroy() end end local t={} for i=-15,15 do for j=-15,15 do t[#t+1]={name="grass-1",position={%d+i,%d+j}} end end s.set_tiles(t) f.technologies["logistic-science-pack"].researched=true f.technologies["steel-processing"].researched=true local q=f.technologies["advanced-material-processing"] q.researched=false f.research_queue={} for i=0,1 do s.create_entity{name="lab",position={%d+.5+i*4,%d+.5},force=f}.insert{name=i==0 and "automation-science-pack" or "logistic-science-pack",count=200} end rcon.print(1)' % ((hx_, hy_) * 5))
    inv_ = lambda: J.ejecuta({"action": "research", "names": ["advanced-material-processing"]})
    try:
        J.corre(.05); r1_ = inv_(); mira("research: sin luz no manda esperar", "NONE of your labs has electricity" in r1_ and "just wait" not in r1_, r1_)
        W.L(S + 's.create_entity{name="electric-energy-interface",position={%d+2,%d+6},force=f} s.create_entity{name="medium-electric-pole",position={%d+2.5,%d+3.5},force=f} rcon.print(1)' % ((hx_, hy_) * 2)); J.corre(.1); r2_ = inv_(); mira("research: ciencias repartidas entre laboratorios, no manda esperar", "NO lab holds all the sciences" in r2_ and "just wait" not in r2_, r2_)
        W.L(S + 's.find_entity("lab",{%d+.5,%d+.5}).insert{name="logistic-science-pack",count=200} rcon.print(1)' % (hx_, hy_)); r3_ = inv_(); mira("research: solo puede uno, lo dice con su tiempo", "Only 1 of the 2 labs" in r3_ and "at least" in r3_, r3_)
    finally:
        W.L(S + 'for _,e in pairs(s.find_entities_filtered{area={{%d-15,%d-15},{%d+15,%d+15}},force=f}) do if e.type~="character" then e.destroy() end end f.research_queue={} f.technologies["advanced-material-processing"].researched=true rcon.print(1)' % ((hx_, hy_) * 2)); J.C.refresca(); W.caidos()
    # AZAR: lo que tapa la vía de un tren no cuenta como perdido; lo que falta de verdad, sí
    from pruebas import azar as az_
    Fz_ = dict(W.F); R_ = az_.Ronda.__new__(az_.Ronda); R_.J = J; zx_, zy_ = int(x) + 1200, int(y); ca_ = W.caidos
    try:
        W.F.clear(); W.F["F970"] = {**base, "clase": "factory", "item": "x", "conectado": [], "caja": [zx_, zy_, zx_ + 1, zy_ + 1], "piezas": [["transport-belt", zx_ + .5, zy_ + .5], ["transport-belt", zx_ + 9.5, zy_ + .5]]}
        W.F["F971"] = {**base, "clase": "train", "item": "x", "conectado": [], "caja": [zx_, zy_, zx_ + 1, zy_ + 1], "piezas": [], "muro": [["transport-belt", zx_ + .5, zy_ + .5, 0]]}; W.caidos = lambda *q, **z: {}
        q_ = R_.faltan(); mira("azar: distingue lo tapado por la vía de lo perdido", [z[2] for z in q_] == [zx_ + 9.5], q_)
    finally: W.__dict__.pop("caidos", None); W.F.clear(); W.F.update(Fz_)
    # VETAS: cuánto queda bajo cada mina, y que las horas que anuncia sean las que tarda
    W.L(S + '''local X,Y=%d,%d s.request_to_generate_chunks({X+15,Y},3) s.force_generate_chunk_requests() for _,e in pairs(s.find_entities_filtered{area={{X-30,Y-30},{X+60,Y+30}}}) do if e.type~="character" then e.destroy() end end local t={} for i=-30,60 do for j=-30,30 do t[#t+1]={name="grass-1",position={X+i,Y+j}} end end s.set_tiles(t) f.chart(s,{{X-30,Y-30},{X+60,Y+30}})
     for k,a in pairs{[0]=4,[6]=12} do for i=-1,3 do for j=-1,3 do s.create_entity{name="iron-ore",position={X+k+i+.5,Y+j+.5},amount=a} end end s.create_entity{name="electric-mining-drill",position={X+k+1.5,Y+1.5},direction=8,force=f} s.create_entity{name="steel-chest",position={X+k+1.5,Y+3.5},force=f} end
     for i=12,23 do for j=-1,3 do s.create_entity{name="iron-ore",position={X+i+.5,Y+j+.5},amount=5000} end end
     s.create_entity{name="medium-electric-pole",position={X+4.5,Y+1.5},force=f} local e=s.create_entity{name="electric-energy-interface",position={X+5,Y-1},force=f} e.electric_buffer_size=1e9 e.power_production=1e7 e.energy=1e9 rcon.print(1)''' % (lx, ly))
    Fv_ = dict(W.F); W.F["F960"] = {**base, "clase": "mine", "item": "iron-ore", "por_min": 60, "conectado": ["power"], "sale": {"c": [lx, ly + 9], "tipo": "transport-belt"}, "caja": [lx, ly, lx + 9, ly + 4], "piezas": [["electric-mining-drill", lx + 1.5, ly + 1.5], ["electric-mining-drill", lx + 7.5, ly + 1.5]]}
    try:
        J.corre(.1); L_ = W.reservas()["F960"]["iron-ore"]; m_, f_ = W.dura(L_); t_ = W.texto_reserva(L_); seco_ = lambda: int(W.L(S + 'local n=0 for _,e in pairs(s.find_entities_filtered{name="electric-mining-drill",area={{%d,%d},{%d,%d}}}) do if e.status==defines.entity_status.no_minable_resources then n=n+1 end end rcon.print(n)' % (lx, ly, lx + 9, ly + 4)))
        mira("vetas: dice lo que queda y cuánto dura", len(L_) == 2 and .02 < m_ < f_ < .4 and "half" in t_, (L_, t_)); a_ = []
        J.corre(m_ * 60 * .85); a_.append(seco_()); J.corre(m_ * 60 * .3); a_.append(seco_()); J.corre((f_ - m_ * 1.15) * 60 * .85); a_.append(seco_())
        mira("vetas: el taladro se seca a la hora que decía", a_ == [0, 1, 1], (a_, m_ * 60, f_ * 60))
        from factorio_ia import yacimientos as ya_
        W.r.lua('remote.call("companero_ia","yacimientos","{}")'); W.yac_visto = None; w1_ = ya_.aviso(W); w2_ = ya_.aviso(W, True); mira("yacimientos: avisa solo con uno de dos taladros seco, y una sola vez", "ORE WARNING" in w1_ and "1 of its 2 drills are dry" in w1_ and "F960" in w1_ and "F960" not in w2_, (w1_, w2_))
        o_ = J.ejecuta({"action": "ore_left", "site": "F960"}); nm_ = o_.split(",")[0][2:]; mira("yacimientos: la consulta da nombre, % y taladros secos, y si caben más", nm_.startswith("iron-ore-") and "300k" in o_ and "2 drills, 1 dry" in o_ and "more drills at most" in o_, o_)
        W.L(S + 'for _,e in pairs(s.find_entities_filtered{type="resource",name="iron-ore",area={{%d+11,%d-2},{%d+25,%d+5}}}) do e.amount=400 end rcon.print(1)' % (lx, ly, lx, ly)); o_ = J.ejecuta({"action": "ore_left"}); li_ = next(q for q in o_.split("\n") if nm_ + "," in q); mira("yacimientos: al bajar el mineral conserva el nombre y baja el %", ", 8% of what it had" in li_ and nm_ in J.ejecuta({"action": "status"}), li_)
        mira("yacimientos: un nombre que no existe lista los que hay", (r_ := J.ejecuta({"action": "ore_left", "site": "zzz"})).startswith("NOT DONE") and nm_ in r_, r_)
        i_ = J.ejecuta({"action": "inspect", "item": "F960"}); mira("vetas: dice cuántos taladros están secos y si caben más en la veta", "1 of its 2 drills already have none" in i_ and re.search(r"ground for [1-9]\d* more drills", i_), i_)
        J.corre((f_ - m_ * 1.15) * 60 * .3 + .2); s_ = J.ejecuta({"action": "status"}); i_ = J.ejecuta({"action": "inspect", "item": "F960"})
        mira("vetas: la mina agotada sale como agotada, no como avería", seco_() == 2 and re.search(r"Worked out[^\n]*F960", s_) and not re.search(r"F960[^\n]*PROBLEM", s_) and "nothing is left under its drills" in i_ and "Works." not in i_, (seco_(), i_, [q for q in s_.split("\n") if "F960" in q]))
        W.L(S + 'for i=12,23 do for j=-1,3 do s.create_entity{name="stone-wall",position={%d+i+.5,%d+j+.5},force=f} end end rcon.print(1)' % (lx, ly)); v_ = W.veta("F960"); mira("vetas: si no cabe ninguno más, lo dice", "No more drills fit" in v_, v_)
        mira("vetas: la caída por material se ve antes de que llegue", J.menas({"F1": {"coal": [[600, 30, 30], [60000, 30, 30]]}}, {}).startswith("Ore your drills can give") and "coal 60/30/30" in J.menas({"F1": {"coal": [[600, 30, 30], [60000, 30, 30]]}}, {}) and "F1 coal (0.3 h)" in J.menas({"F1": {"coal": [[600, 30, 30], [60000, 30, 30]]}}, {}), J.menas({"F1": {"coal": [[600, 30, 30], [60000, 30, 30]]}}, {}))
    finally: W.F.clear(); W.F.update(Fv_); W.guarda()
    # TANQUE Y VÍAS: pasa por encima de las vías y las cintas de la base, sin romperlas
    vx_, vy_ = int(x) + 300, int(y) + 2600; Fr_ = dict(W.F); cv_ = (vx_ - 100, vy_ - 60, vx_ + 80, vy_ + 60)
    W.L(S + 'for i=-4,3 do for j=-3,3 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() local t={} for i=%d,%d do for j=%d,%d do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) for v=1,2 do for _,e in pairs(s.find_entities{{%d,%d},{%d,%d}}) do if e.valid and e.type~="character" then e.destroy() end end end for _,e in pairs(s.find_entities_filtered{position={%d,%d},radius=260,force="enemy"}) do e.destroy() end f.chart(s,{{%d,%d},{%d,%d}}) rcon.print(1)' % (vx_, vy_, cv_[0], cv_[2], cv_[1], cv_[3], *cv_, vx_, vy_, *cv_))
    W.L(S + 'local X,Y=%d,%d local c=s.create_entity{name="steel-chest",position={X-60.5,Y+.5},force=f} c.insert{name="tank",count=1} c.insert{name="cannon-shell",count=100} c.insert{name="solid-fuel",count=100} for j=-28,28 do s.create_entity{name="straight-rail",position={X-30,Y+j*2},direction=0,force=f} end for j=-58,58 do s.create_entity{name="transport-belt",position={X-20.5,Y+j+.5},direction=0,force=f} end s.create_entity{name="biter-spawner",position={X+30,Y},force="enemy"} rcon.print(1)' % (vx_, vy_))
    piez_ = lambda: json.loads(W.L(S + 'rcon.print(helpers.table_to_json{s.count_entities_filtered{name="straight-rail",area={{%d,%d},{%d,%d}}},s.count_entities_filtered{name="transport-belt",area={{%d,%d},{%d,%d}}},s.count_entities_filtered{name="biter-spawner",area={{%d,%d},{%d,%d}}}})' % (*cv_, *cv_, *cv_)))
    try:
        W.F.clear(); W.F["F981"] = {**base, "clase": "factory", "item": "iron-plate", "conectado": ["power"], "caja": [vx_ - 62, vy_ - 2, vx_ - 58, vy_ + 2], "piezas": [["steel-chest", vx_ - 60.5, vy_ + .5]]}; W.guarda(); J.C.refresca(); J.corre(.01); a_ = piez_()
        r_ = J.ejecuta({"action": "clear_nests", "near": "F981", "tanks": 1}); b_ = piez_(); mira("tanques: cruza las vías y las cintas de la base sin romperlas", a_ == [57, 117, 1] and r_.startswith("CLEARED") and b_ == [57, 117, 0], (r_[:500], a_, b_))
    finally: W.F.clear(); W.F.update(Fr_); W.guarda()
    # INICIO: lo que hizo dudar a un modelo pequeño en sus primeros minutos
    r_ = J.ejecuta({"action": "research", "names": ["electronic-circuit"]}); mira("inicio: un objeto no es una tecnología, y dice cuál lo abre", "does not exist" in r_ and "is an item, not a technology" in r_ and "electronics" in r_, r_)
    r_ = J.ejecuta({"action": "research", "names": ["no-such-thing-zz"]}); mira("inicio: un nombre sin parecido no inventa nada", "does not exist" in r_ and "nearest" not in r_, r_)
    Fi_ = dict(W.F)
    try:
        p_ = W.J(S + 'local q=s.find_non_colliding_position("boiler",{%d,%d},100,1) local b=s.create_entity{name="boiler",position=q,direction=0,force=f} b.insert{name="coal",count=27} rcon.print(helpers.table_to_json{b.position.x,b.position.y})' % (lx, ly))
        W.F["F970"] = {**base, "clase": "power", "item": "electricity", "por_min": 1.8, "conectado": ["power"], "sale": None, "caja": [lx - 3, ly - 3, lx + 3, ly + 3], "piezas": [["boiler", *p_]]}
        c_ = J._carbon()["F970"]; mira("inicio: dice cuánto dura el carbón puesto a mano", "27 fuel left" in c_ and " 1 min at full power" in c_, c_); W.F["F970"]["conectado"].append("coal"); mira("inicio: con el carbón conectado no lo dice", "F970" not in J._carbon())
    finally: W.L(S + 'local b=s.find_entity("boiler",{%s,%s}) if b then b.destroy() end rcon.print(1)' % tuple(p_)); W.F.clear(); W.F.update(Fi_); W.guarda()
    W.mano_min = 2.0; t_ = J._cobra_tiempo(); mira("inicio: el trabajo a mano dice qué hora es", re.search(r"took 2\.0 minutes\. Game time now: [\d.]+ (min|h)\.$", t_), t_)
    # RAIZ: una fábrica parada nombra la entrada suya que no llega, no la pieza que hace por dentro
    Fr_ = dict(W.F); m_ = lambda falta=(), llena=0, **o: {"n": 1, "w": 0, "llena": llena, "hecho": 5, "falta": {i: 1 for i in falta}, "otros": o}
    try:
        W.F["F980"] = {**base, "clase": "factory", "item": "military-science-pack", "por_min": 10, "bocas": [], "fluidos": [{"fluido": "light-oil"}], "entra": [{"lados": {"a": "coal", "b": "iron-plate"}}, {"lados": {"a": "piercing-rounds-magazine", "b": "stone-brick"}}], "conectado": ["power", "coal", "iron-plate", "piercing-rounds-magazine", "stone-brick"], "sale": None}
        W.F["F981"] = {**base, "clase": "factory", "item": "iron-plate", "por_min": 60, "destino": "F980", "ramas": ["F982"], "conectado": ["power"], "sale": None}; W.F["F982"] = {**W.F["F981"], "item": "pipe", "destino": None, "ramas": []}
        D_ = {"military-science-pack": m_(["grenade"], item_ingredient_shortage=1), "grenade": m_(["iron-plate"], item_ingredient_shortage=1), "stone-wall": m_([], 1)}
        q_ = J._raiz_falta(W.F["F980"], D_, {"grenade": 1}); mira("raíz: sigue la pieza de dentro hasta la entrada que falta", q_ == ["iron-plate"], q_)
        q_ = J._raiz_falta(W.F["F980"], {**D_, "grenade": m_([], no_fuel=1)}, {"grenade": 1}); mira("raíz: si la pieza de dentro no tiene combustible, lo que falta es carbón", q_ == ["coal"], q_)
        q_ = J._raiz_falta(W.F["F980"], {**D_, "grenade": m_([])}, {"grenade": 1}); mira("raíz: si no se sabe, no se inventa la entrada", q_ == [], q_)
        q_ = J._raiz_falta(W.F["F980"], {"rocket-fuel": m_(["solid-fuel"]), "solid-fuel-from-light-oil": m_(["light-oil"], fluid_ingredient_shortage=1)}, {"solid-fuel": 1}); mira("raíz: reconoce la receta que no se llama como lo que hace", q_ == ["light-oil"], q_)
        t_ = J._de_donde("F980", "iron-plate", {}); mira("raíz: dice quién la manda y cuántas más la comparten", "F981 (it works, planned for 60/min, and 1 more construction takes from it)" in t_, t_)
        t_ = J._de_donde("F980", "iron-plate", {"F981": "x"}); mira("raíz: dice si quien la manda tiene su propio problema", "F981 (it has a problem of its own)" in t_, t_)
    finally: W.F.clear(); W.F.update(Fr_); W.guarda()
    # LAGO: si cerca no hay camino, se busca más lejos antes de rendirse
    from factorio_ia.mundo import NoSePuede
    X_, Y_ = 1600, 1600
    sr_ = W.C.d["recetas"]["landfill"]; so_ = sr_["ok"]; sr_["ok"] = False      # sin relleno de tierra solo queda rodear
    W.L(S + 'for i=-3,3 do for j=-3,3 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() local t={} for x=%d,%d do for y=%d,%d do t[#t+1]={name="grass-1",position={x,y}} end end s.set_tiles(t) for _,e in pairs(s.find_entities_filtered{area={{%d,%d},{%d,%d}}}) do if e.type~="character" and e.valid then e.destroy() end end t={} for x=%d,%d do for y=%d,%d do t[#t+1]={name="deepwater",position={x,y}} end end s.set_tiles(t) rcon.print(1)' % (X_, Y_, X_ - 40, X_ + 70, Y_ - 95, Y_ + 95, X_ - 40, Y_ - 95, X_ + 70, Y_ + 95, X_ + 10, X_ + 25, Y_ - 60, Y_ + 60))
    va_ = lambda: W.lleva("iron-plate", [((X_ + 35, Y_), 4)], ((X_, Y_), 4))
    try: va_(); e_ = "encuentra camino"
    except NoSePuede as e: e_ = str(e)
    mira("lago: la búsqueda normal no llega", "no free path" in e_, e_)
    try: r_ = W.con_rodeo(va_)[0]
    except Exception as e: r_ = repr(e)
    mira("lago: lo rodea al mirar más lejos", isinstance(r_, list) and max(abs(e["y"] - Y_) for e in r_) > 60 and W.margen == 45, r_ if isinstance(r_, str) else len(r_))
    n_ = []
    def mal_(): n_.append(W.margen); raise NoSePuede("cannot bring x: no free path from the belts at 1,1")
    try: W.con_rodeo(mal_)
    except NoSePuede: pass
    def otro_(): n_.append(W.margen); raise NoSePuede("not enough materials")
    try: W.con_rodeo(otro_)
    except NoSePuede: pass
    mira("lago: solo se repite cuando lo que falta es camino", n_ == [45, 160, 45] and W.margen == 45, n_); sr_["ok"] = so_
    # BALAS: cuánta munición queda, a qué ritmo se dispara y cuánto dura
    from factorio_ia import combate as CB_
    v_ = W.J(CB_.DATOS); X_, Y_ = lx, ly
    q_ = W.J(S + 'local q=s.find_non_colliding_position("gun-turret",{%d,%d},100,1) local t=s.create_entity{name="gun-turret",position=q,force=f} t.insert{name="uranium-rounds-magazine",count=10} t.destructible=false for i=1,6 do s.create_entity{name="behemoth-biter",position=s.find_non_colliding_position("behemoth-biter",{q.x+9,q.y},12,1),force="enemy"} end rcon.print(helpers.table_to_json{q.x,q.y})' % (X_, Y_))
    try: J.corre(.1); n_ = W.J(CB_.DATOS); k_ = W.L(S + 'local t=s.find_entity("gun-turret",{%s,%s}) rcon.print(t.get_inventory(defines.inventory.turret_ammo).get_item_count())' % tuple(q_))
    finally: W.L(S + 'local t=s.find_entity("gun-turret",{%s,%s}) if t then t.destroy() end for _,e in pairs(s.find_entities_filtered{name="behemoth-biter",position={%s,%s},radius=60}) do e.destroy() end rcon.print(1)' % (*q_, *q_))
    g_ = n_["gasto"].get("uranium-rounds-magazine", 0) if isinstance(n_["gasto"], dict) else 0; min_ = min(60, max(1, int(W.L("rcon.print(game.tick)")) / 3600)); gas_ = 10 - int(k_)
    mira("balas: el gasto es lo que dispararon las torretas", gas_ > 0 and abs(g_ * min_ - gas_) <= .35 * gas_ + .5, (gas_, g_, min_, n_["gasto"])); mira("balas: cuenta lo que hay dentro", n_["dentro"] - v_.get("dentro", 0) <= int(k_) and n_["puestas"]["gun-turret"] - v_["puestas"]["gun-turret"] == 1, (n_.get("dentro"), v_.get("dentro"), k_))
    D_ = {"puestas": {"gun-turret": 10}, "armas": [{"arma": "gun-turret", "bala": "firearm-magazine"}], "dentro": 60, "pocas": 2, "gasto": {"firearm-magazine": 2}, "hechas": []}
    t_ = CB_.municion(D_, {"firearm-magazine": 300}); mira("balas: dice cuánto dura dentro y con el almacén", "hold 60 magazines, and 2 of them have fewer than 3" in t_ and "lasts 30 min, and with the stock 3.0 h" in t_ and "you made none a minute" in t_, t_)
    t_ = CB_.municion({**D_, "gasto": []}, {}); mira("balas: sin gasto no inventa una duración", "almost nothing" in t_ and "lasts" not in t_, t_); mira("balas: sin torretas no dice nada", CB_.municion({**D_, "puestas": {}}, {}) == "")
    # TIERRA: cruzar un lago con parches de dos casillas y cinta subterránea entre ellos
    from factorio_ia.mundo import NoSePuede as NT_
    X_, Y_ = 2100, 2100; pre_ = W.L('rcon.print(tostring(game.forces.player.recipes["landfill"].enabled))'); ok_ = W.C.d["recetas"]["landfill"]["ok"]
    W.L(S + 'for i=-3,4 do for j=-4,4 do s.request_to_generate_chunks({%d+i*32,%d+j*32},0) end end s.force_generate_chunk_requests() local t={} for x=%d,%d do for y=%d,%d do t[#t+1]={name="grass-1",position={x,y}} end end s.set_tiles(t) for _,e in pairs(s.find_entities_filtered{area={{%d,%d},{%d,%d}}}) do if e.valid and e.type~="character" then e.destroy() end end t={} for x=%d,%d do for y=%d,%d do t[#t+1]={name="deepwater",position={x,y}} end end s.set_tiles(t) rcon.print(1)' % (X_, Y_, X_ - 40, X_ + 80, Y_ - 110, Y_ + 110, X_ - 40, Y_ - 110, X_ + 80, Y_ + 110, X_ + 10, X_ + 33, Y_ - 90, Y_ + 90))
    va_ = lambda: (lambda L: ("ok", L))(W.lleva("iron-plate", [((X_ + 45, Y_), 4)], ((X_, Y_), 4))[0])
    def pone_(): L = W.lleva("iron-plate", [((X_ + 45, Y_), 4)], ((X_, Y_), 4))[0]; g = W.construye(L); return "ok", (L, g)
    try:
        W.C.d["recetas"]["landfill"]["ok"] = False; r_ = W.con_rodeo(va_)[1]; mira("tierra: sin investigarla, rodea", not any(e.get("tierra") for e in r_) and max(abs(e["y"] - Y_) for e in r_) > 85, len(r_))
        W.C.d["recetas"]["landfill"]["ok"] = True; W.L('game.forces.player.recipes["landfill"].enabled=true rcon.print(1)')
        r_ = W.con_rodeo(va_)[1]; n_ = sum(len(e.get("tierra", ())) for e in r_); mira("tierra: cruza recto en vez de rodear", max(abs(e["y"] - Y_) for e in r_) < 5 and 4 <= n_ <= 10, (len(r_), n_))
        mira("tierra: después de cruzar, la búsqueda vuelve a la normal", W.margen == 45 and not W.tierra, (W.margen, W.tierra))
        F_ = sorted(q[0] for e in r_ for q in e.get("tierra", ())); mira("tierra: los parches son de dos en dos", len(F_) % 2 == 0 and all(b == a + 1 for a, b in zip(F_[::2], F_[1::2])) and all(b - a > 2 for a, b in zip(F_[1::2], F_[2::2])), F_)
        ag_ = lambda: int(W.L(S + 'rcon.print(s.count_tiles_filtered{area={{%d,%d},{%d,%d}},collision_mask="water_tile"})' % (X_ + 5, Y_ - 5, X_ + 40, Y_ + 5))); a0_ = ag_()
        W.L(S + 'local p={%d.5,%d.5} s.set_tiles{{name="landfill",position={%d,%d}}} s.create_entity{name="steel-chest",position=p,force=f} rcon.print(1)' % (X_ + 20, Y_ + 3, X_ + 20, Y_ + 3)); a0_ = ag_()
        mal_ = W.mod("piezas", ents=[{"name": "transport-belt", "x": X_ + 15.5, "y": Y_ + 3.5, "dir": 4, "tierra": [[X_ + 15, Y_ + 3]]}, {"name": "transport-belt", "x": X_ + 20.5, "y": Y_ + 3.5, "dir": 4}], quita=[], tierra=[[X_ + 15, Y_ + 3]]); mira("tierra: si algo no cabe, el agua vuelve a su sitio", not mal_["ok"] and ag_() == a0_, (mal_, a0_, ag_()))
        c_ = W.L(S + 'local c=s.create_entity{name="steel-chest",position={%d.5,%d.5},force=f} c.insert{name="landfill",count=40} c.insert{name="transport-belt",count=100} c.insert{name="underground-belt",count=50} rcon.print(1)' % (X_ - 5, Y_ - 5))
        t_, (L_, g_) = W.con_rodeo(pone_); mira("tierra: se coloca, se cobra y se dice", g_.get("landfill") == n_ and ag_() == a0_ - n_ and f"on {n_} tiles of landfill" in t_, (t_, dict(g_), a0_, ag_()))
        W.L(S + 'local b=s.find_entities_filtered{position={%d.5,%d.5},radius=.3,type="transport-belt"}[1] for i=1,8 do b.get_transport_line(1).insert_at_back{name="iron-plate",count=1} game.tick_paused=false end rcon.print(1)' % (X_ + 1, Y_)); J.corre(.7)
        k_ = int(W.L(S + 'local n=0 for _,b in pairs(s.find_entities_filtered{area={{%d,%d},{%d,%d}},type="transport-belt"}) do n=n+b.get_item_count("iron-plate") end rcon.print(n)' % (X_ + 36, Y_ - 6, X_ + 47, Y_ + 6))); mira("tierra: la placa llega a la otra orilla", k_ > 0, k_)
    finally:
        W.C.d["recetas"]["landfill"]["ok"] = ok_; W.L(S + 'f.recipes["landfill"].enabled=%s for _,e in pairs(s.find_entities_filtered{area={{%d,%d},{%d,%d}},force=f}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % (pre_, X_ - 40, Y_ - 110, X_ + 80, Y_ + 110)); W.margen, W.tierra = 45, False
    # ABRE: lo que se desbloquea haciendo algo dice qué hay que hacer y cuánto falta
    es_ = W.L('local t=game.forces.player.technologies["steam-power"] rcon.print(tostring(t.researched))')
    try:
        W.L('local t=game.forces.player.technologies["steam-power"] t.researched=false rcon.print(1)'); h0_ = int(dict(W.J('rcon.print(helpers.table_to_json(remote.call("companero_ia","hecho")))') or {}).get("craft-item:iron-plate", 0)); q_ = W.abre_haciendo("steam-power")
        mira("abre: dice qué hacer en vez de investigar", "takes no science, it unlocks by itself when you craft 50 iron-plate" in q_ and ("more" in q_) == (0 < h0_ < 50), (h0_, q_))
        t_ = W._sin_abrir("offshore-pump"); mira("abre: la central rechazada explica cómo se abre", t_.startswith("offshore-pump is not unlocked yet: steam-power takes no science") and "craft 50 iron-plate" in t_, t_)
    finally: W.L('local t=game.forces.player.technologies["steam-power"] t.researched=%s rcon.print(1)' % es_)
    mira("abre: lo que pide ciencia sigue igual", W.abre_haciendo("rocket-silo") == "" and W._sin_abrir("rocket-silo") == "rocket-silo is not unlocked yet (technology rocket-silo)", W._sin_abrir("rocket-silo"))
    # POSTES: sin madera, los postes pequeños se reponen con medianos
    Fp_ = dict(W.F); X_, Y_ = 1300, 1300
    W.L(S + 's.request_to_generate_chunks({%d,%d},2) s.force_generate_chunk_requests() local t={} for x=%d,%d do for y=%d,%d do t[#t+1]={name="grass-1",position={x,y}} end end s.set_tiles(t) for _,e in pairs(s.find_entities_filtered{area={{%d,%d},{%d,%d}}}) do if e.valid and e.type~="character" then e.destroy() end end rcon.print(1)' % (X_, Y_, X_ - 20, X_ + 20, Y_ - 20, Y_ + 20, X_ - 20, Y_ - 20, X_ + 20, Y_ + 20))
    ac_ = W.cuentas; falta_ = {"q": True}
    def cu_(c, *a, **k):      # como si no hubiera madera ni postes pequeños, haya lo que haya en la partida de prueba
        r = ac_(c, *a, **k); n = c.get("small-electric-pole", 0)
        return (*r[:3], {**r[3], "wood": n}, *r[4:]) if n and falta_["q"] else r
    try:
        W.L(S + 'local c=s.create_entity{name="steel-chest",position={%d.5,%d.5},force=f} c.insert{name="medium-electric-pole",count=20} c.insert{name="small-electric-pole",count=20} c.insert{name="transport-belt",count=20} rcon.print(1)' % (X_ - 10, Y_ - 10)); W.cuentas = cu_
        E_ = [{"name": "small-electric-pole", "x": X_ + .5, "y": Y_ + .5, "dir": 0}, {"name": "transport-belt", "x": X_ + 2.5, "y": Y_ + .5, "dir": 4}]
        g_ = W.construye([dict(e) for e in E_]); q_ = W.L(S + 'local e=s.find_entities_filtered{position={%d.5,%d.5},radius=.3,force=f}[1] rcon.print(e and e.name or "nada")' % (X_, Y_)); mira("postes: sin madera van medianos en el mismo sitio", q_ == "medium-electric-pole" and g_.get("medium-electric-pole") == 1, (q_, dict(g_)))
        falta_["q"] = False; E2_ = [{**E_[0], "x": X_ + 5.5}]; W.construye(E2_); mira("postes: con madera van los de siempre", E2_[0]["name"] == "small-electric-pole", E2_)
        falta_["q"] = True; W.F["F985"] = {**base, "clase": "factory", "item": "pipe", "por_min": 1, "sale": None, "conectado": ["power"], "caja": [X_ - 3, Y_ - 3, X_ + 9, Y_ + 3], "piezas": [["small-electric-pole", X_ + 5.5, Y_ + .5]]}
        W.L(S + 'local e=s.find_entity("small-electric-pole",{%s,%s}) e.die("enemy") rcon.print(1)' % (X_ + 5.5, Y_ + .5)); L_ = W.caidos().get("F985"); t_, g_ = W._repone(); q_ = W.L(S + 'local e=s.find_entities_filtered{position={%s,%s},radius=.3,force=f,type="electric-pole"}[1] rcon.print(e and e.name or "nada")' % (X_ + 5.5, Y_ + .5))
        mira("postes: repair repone con medianos, lo dice y lo apunta", bool(L_) and q_ == "medium-electric-pole" and "medium-electric-pole took their places" in t_ and W.F["F985"]["piezas"][0][0] == "medium-electric-pole", (L_, q_, t_[:300], W.F["F985"]["piezas"])); mira("postes: ya no falta nada ahí", "F985" not in W.caidos(), W.caidos().get("F985"))
    finally:
        W.cuentas = ac_; W.F.clear(); W.F.update(Fp_); W.guarda(); W.L(S + 'for _,e in pairs(s.find_entities_filtered{area={{%d,%d},{%d,%d}},force=f}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % (X_ - 20, Y_ - 20, X_ + 20, Y_ + 20))
    # QUEMA: lo que gasta un tren por hora y lo que le dura
    Fq_ = dict(W.F); dt_ = W._datos_tren; fal_ = {"tick": 0, "unidades": 300, "cabe": 1600, "estado": "on_the_path", "lleva": 0, "otros": 0, "descargado": 0, "fuel": 100, "cap": 300, "reserva": 200, "bajo": False, "poco": False, "res_min": 50, "min": 10, "roto": None, "trenes": 1, "ajenas": False, "seca": False}
    try:
        W.F["F990"] = {**base, "clase": "train", "item": "iron-ore", "por_min": 100, "fuel": "coal", "origen": None, "conectado": ["power"]}; W._datos_tren = lambda n: dict(fal_)
        t_ = W.revisa_tren("F990")[0]; mira("quema: sin medir todavía no da un ritmo", "burns" not in t_, t_)
        fal_.update(tick=108000, unidades=250); t_ = W.revisa_tren("F990")[0]; mira("quema: mide el gasto por hora y lo que dura", "burns about 100 coal an hour, so that lasts 2.5 h, and the chests have room for 1600 more" in t_, t_)
        fal_.update(tick=108060, unidades=20, bajo=True, reserva=0); t_ = W.revisa_tren("F990")[1]; mira("quema: el aviso dice cuánto echar para no volver en un buen rato", "low on fuel" in t_ and "feed coal to F990. It burns about 100 an hour and its chests have room for 1600: 1000 would last 10 h" in t_, t_)
        fal_.update(tick=200000, unidades=900); W.revisa_tren("F990"); mira("quema: echarle más no cuenta como gasto", W.F["F990"]["quema"][0] == 200000 and abs(W.F["F990"]["quema"][2] - 100) < 1, W.F["F990"]["quema"])
    finally: W._datos_tren = dt_; W.F.clear(); W.F.update(Fq_); W.guarda()
    # ATASCO: cosas ajenas que taponan la cinta de una fábrica: se dicen, se limpian y se corta la cola que las mete
    xy_ = (x, y); x, y = 1500, 1500; Fa_ = dict(W.F)
    W.L(S + 's.request_to_generate_chunks({%d,%d},2) s.force_generate_chunk_requests() local t={} for i=%d-6,%d+36 do for j=%d-12,%d+8 do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) for _,e in pairs(s.find_entities_filtered{area={{%d-6,%d-12},{%d+36,%d+8}}}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % (x, y, x, x, y, y, x, y, x, y))
    pone_ = lambda: W.L(S + 'for i=0,29 do s.create_entity{name="transport-belt",position={%d+i+.5,%d+.5},direction=4,force="player"} end for j=1,4 do s.create_entity{name="transport-belt",position={%d+5.5,%d-j+.5},direction=8,force="player"} end rcon.print(1)' % (x, y, x, y))
    echa_ = lambda i, j, it, n=2: W.L(S + 'local b=s.find_entities_filtered{position={%d+%d+.5,%d+%d+.5},radius=.3,type="transport-belt"}[1] local L=b.get_transport_line(1) local k=0 for q=1,%d do if L.insert_at(q*.25,{name="%s",count=1}) then k=k+1 end end rcon.print(k)' % (x, i, y, j, n, it))
    try:
        pone_(); fab_ = {**base, "clase": "factory", "item": "battery", "por_min": 10, "conectado": ["power"], "piezas": [], "entra": [{"c": [x + 29, y], "tipo": "transport-belt", "lados": {"1": "copper-plate"}}], "caja": [x + 30, y - 2, x + 34, y + 2]}
        W.F["F991"] = fab_; W.F["F992"] = {**fab_, "entra": [], "caja": [x + 3, y - 5, x + 8, y - 1], "piezas": [["transport-belt", x + 5.5, y - .5]]}; W.guarda()
        for i_ in (1, 27, 28): echa_(i_, 0, "copper-plate")
        mira("atasco: una cinta con lo suyo no es un atasco", not W.atascos("F991"), W.atascos("F991"))
        echa_(24, 0, "coal", 1); echa_(5, -1, "coal"); a_ = W.atascos("F991"); mira("atasco: ve lo ajeno y por dónde entra", len(a_) == 1 and a_[0][2].get("coal") == 1 and [(z["x"], z["y"]) for z in a_[0][3]] == [(x + 5.5, y - .5)], a_)
        k0_ = (W.mod("materiales") or {}).get("coal", 0); b_, m_ = W._desatasca(); k1_ = (W.mod("materiales") or {}).get("coal", 0)
        mira("atasco: lo quita, lo guarda y corta la cola", any("F991: took 1 coal off its copper-plate belt" in q and "cut the belt end at" in q for q in b_) and k1_ > k0_ and not W.atascos("F991") and not W.F["F992"]["piezas"], (b_, m_, k0_, k1_))
        q_ = W.L(S + 'local n=0 for _,e in pairs(s.find_entities_filtered{type="transport-belt",area={{%d-1,%d-.1},{%d+31,%d+1}}}) do n=n+e.get_transport_line(1).get_item_count("copper-plate") end rcon.print(n)' % (x, y, x, y)); mira("atasco: la placa se queda en la cinta", int(q_) == 6, q_)
        W.L(S + 'for i=30,33 do s.create_entity{name="transport-belt",position={%d+i+.5,%d+.5},direction=4,force="player"} end rcon.print(1)' % (x, y)); echa_(32, 0, "coal", 1); a_ = W.atascos("F991"); W._desatasca(); mira("atasco: también limpia el tramo de dentro de la fábrica", len(a_) == 1 and a_[0][2] == {"coal": 1} and not W.atascos("F991"), (a_, W.atascos("F991")))
        W.L(S + 's.create_entity{name="assembling-machine-2",position={%d+32.5,%d+2.5},force="player",recipe="electronic-circuit"} rcon.print(1)' % (x, y)); echa_(32, 0, "copper-cable", 1); mira("atasco: lo que hace o gasta por dentro es suyo", not W.atascos("F991"), W.atascos("F991"))
        pone_(); echa_(24, 0, "coal", 1); echa_(5, -1, "coal"); W.F["F992"]["caja"] = [x + 900, y, x + 901, y + 1]; b_, m_ = W._desatasca(); mira("atasco: fuera de una fábrica no corta nada, y lo dice", not any("F991" in q for q in b_) and any("F991" in q and "does not cut it" in q for q in m_), (b_, m_))
    finally:
        W.L(S + 'for _,e in pairs(s.find_entities_filtered{type={"transport-belt","assembling-machine"},area={{%d-6,%d-12},{%d+36,%d+8}}}) do e.destroy() end rcon.print(1)' % (x, y, x, y)); W.F.clear(); W.F.update(Fa_); W.guarda(); x, y = xy_
    # PURGA: restos de otro fluido en el tubo de entrada de una fábrica
    xy_ = (x, y); x, y = 1560, 1500; Fg_ = dict(W.F)
    W.L(S + 's.request_to_generate_chunks({%d,%d},1) s.force_generate_chunk_requests() local t={} for i=%d-3,%d+16 do for j=%d-3,%d+5 do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) for _,e in pairs(s.find_entities_filtered{area={{%d-3,%d-3},{%d+16,%d+5}}}) do if e.type~="character" then e.destroy() end end for i=0,3 do s.create_entity{name="pipe",position={%d+i+.5,%d+.5},force="player"}.insert_fluid{name="sulfuric-acid",amount=5} end s.create_entity{name="storage-tank",position={%d+10.5,%d+1.5},force="player"}.insert_fluid{name="sulfuric-acid",amount=5000} rcon.print(1)' % (x, y, x, x, y, y, x, y, x, y, x, y, x, y))
    try:
        W.F["F993"] = {**base, "clase": "factory", "item": "battery", "por_min": 10, "conectado": ["power", "water"], "piezas": [], "entra": [], "fluidos": [{"c": [x, y], "fluido": "water", "puesto": True}], "caja": [x, y, x + 3, y]}; W.guarda()
        r_ = W.restos("F993"); mira("purga: ve el ácido en el tubo del agua", len(r_) == 1 and r_[0]["hay"] == "sulfuric-acid" and r_[0]["poco"] and not r_[0]["limpio"], r_)
        b_, m_ = W._desatasca(); mira("purga: lo vacía y lo dice", any("F993: flushed 20 sulfuric-acid left in its water pipe" in q for q in b_) and not W.restos("F993"), (b_, m_))
        W.L(S + 's.find_entities_filtered{position={%d+.5,%d+.5},radius=.3,type="pipe"}[1].insert_fluid{name="water",amount=50} rcon.print(1)' % (x, y)); mira("purga: con agua no hay nada que vaciar", not W.restos("F993"), W.restos("F993"))
        W.L(S + 's.find_entities_filtered{position={%d+.5,%d+.5},radius=.3,type="pipe"}[1].clear_fluid_inside() for i=4,8 do s.create_entity{name="pipe",position={%d+i+.5,%d+.5},force="player"} end rcon.print(1)' % (x, y, x, y)); J.corre(.1)
        r_ = W.restos("F993"); mira("purga: un depósito entero de ácido conectado no se vacía", r_ and not r_[0]["poco"] and not any("F993" in q for q in W._desatasca()[0]) and W.restos("F993"), r_)
    finally:
        W.L(S + 'for _,e in pairs(s.find_entities_filtered{area={{%d-3,%d-3},{%d+16,%d+5}}}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % (x, y, x, y)); W.F.clear(); W.F.update(Fg_); W.guarda(); x, y = xy_
    # LUZ: el pico de la última hora, el margen de noche y el aviso antes de quedarse corta
    m_ = lambda cap, sol, mw, pico, todo, flojas=0: J.margen_luz({"cap": cap, "sol": sol, "mw": mw}, {"pico": pico, "todo": todo, "flojas": flojas})
    t_ = m_(46.8, 21.5, 34.3, 39.0, 172.7); mira("luz: dice el pico y lo que queda de noche", "Peak of the last hour: 39.0 MW, so 7.8 MW are free at night, without the solar panels" in t_ and "would ask for 173 MW" in t_ and "WARNING" not in t_, t_)
    t_ = m_(46.8, 0, 34.3, 42.0, 50); mira("luz: avisa antes de quedarse corta", "WARNING: that is 90 % of what the plants give: build another power plant" in t_ and "night" not in t_, t_)
    t_ = m_(40, 0, 40, 40, 90, 120); mira("luz: si ya falta, lo dice como problema", "PROBLEM: there is not enough electricity now and 120 machines" in t_ and "WARNING" not in t_, t_)
    mira("luz: con poco gasto no asusta", "WARNING" not in m_(5, 0, 1, 1.2, 3) and "ask for" not in m_(5, 0, 1, 1.2, 3) and not m_(5, 0, 0, 0, 3), m_(5, 0, 1, 1.2, 3))
    mira("luz: los acumuladores cubren la noche", "WARNING" not in J.margen_luz({"cap": 40, "sol": 30, "acccap": 2100, "mw": 30}, {"pico": 39, "todo": 50, "flojas": 0}) and "WARNING" in m_(40, 30, 30, 39, 50), J.margen_luz({"cap": 40, "sol": 30, "acccap": 2100, "mw": 30}, {"pico": 39, "todo": 50, "flojas": 0}))
    xy_ = (x, y); x, y = 1620, 1500; q0_ = W.mod("luz")
    W.L(S + 's.request_to_generate_chunks({%d,%d},1) s.force_generate_chunk_requests() local t={} for i=%d-4,%d+12 do for j=%d-4,%d+8 do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) for _,e in pairs(s.find_entities_filtered{area={{%d-4,%d-4},{%d+12,%d+8}}}) do if e.type~="character" then e.destroy() end end s.create_entity{name="medium-electric-pole",position={%d+.5,%d+.5},force="player"} local g=s.create_entity{name="electric-energy-interface",position={%d-1,%d+3},force="player"} g.power_production=500 g.electric_buffer_size=1000 g.energy=0 for i=0,1 do local m=s.create_entity{name="assembling-machine-2",position={%d+2.5,%d+2.5-i*4},force="player",recipe="iron-gear-wheel"} m.insert{name="iron-plate",count=60} end rcon.print(1)' % (x, y, x, x, y, y, x, y, x, y, x, y, x, y, x, y)); J.corre(.3)
    q_ = W.mod("luz"); mira("luz: el juego da el pico, lo que pediría todo y lo que va despacio", q_["todo"] > q0_["todo"] + .25 and q_["flojas"] >= q0_["flojas"] + 2 and q_["pico"] > 0, (q0_, q_))
    W.L(S + 'for _,e in pairs(s.find_entities_filtered{area={{%d-4,%d-4},{%d+12,%d+8}}}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % (x, y, x, y)); x, y = xy_
    # QUIEN: de quién viene un líquido, y lo que le falta al cohete
    xy_ = (x, y); x, y = 1680, 1500; Fw_ = dict(W.F)
    W.L(S + 's.request_to_generate_chunks({%d,%d},1) s.force_generate_chunk_requests() local t={} for i=%d-4,%d+20 do for j=%d-8,%d+8 do t[#t+1]={name="grass-1",position={i,j}} end end s.set_tiles(t) for _,e in pairs(s.find_entities_filtered{area={{%d-4,%d-8},{%d+20,%d+8}}}) do if e.type~="character" then e.destroy() end end local m=s.create_entity{name="chemical-plant",position={%d+1.5,%d+1.5},force="player",recipe="sulfuric-acid"} local o for _,c in pairs(m.get_fluid_box_pipe_connections(2)) do o=c.target_position end for i=0,6 do s.create_entity{name="pipe",position={o.x+i,o.y},force="player"} end s.create_entity{name="pipe",position={%d+15.5,%d+.5},force="player"} rcon.print(math.floor(o.x+6).." "..math.floor(o.y))' % (x, y, x, x, y, y, x, y, x, y, x, y, x, y))
    try:
        t_ = W.J('local s=game.surfaces.nauvis local m,p=nil,0 for _,e in pairs(s.find_entities_filtered{type="pipe",area={{%d-4,%d-8},{%d+12,%d+8}}}) do if e.position.x>p then p=e.position.x m=e end end rcon.print(helpers.table_to_json({math.floor(m.position.x),math.floor(m.position.y)}))' % (x, y, x, y))
        fab_ = {**base, "clase": "factory", "por_min": 10, "conectado": ["power", "sulfuric-acid"], "piezas": [], "entra": []}
        W.F["F994"] = {**fab_, "item": "battery", "fluidos": [{"c": [x + 900, y], "fluido": "water", "puesto": True}], "caja": [x, y, x + 2, y + 2]}; W.F["F995"] = {**fab_, "item": "processing-unit", "fluidos": [{"c": list(t_), "fluido": "sulfuric-acid", "puesto": True}], "caja": [t_[0], t_[1], t_[0] + 1, t_[1]]}; W.guarda()
        mira("quien: encuentra la fábrica que manda el ácido", W.manda_fluido("F995", "sulfuric-acid") == ["F994"], (t_, W.manda_fluido("F995", "sulfuric-acid")))
        mira("quien: y el aviso la nombra con su problema", "Its sulfuric-acid comes from F994 (it has a problem of its own)" in J._de_donde("F995", "sulfuric-acid", {"F994": "x"}), J._de_donde("F995", "sulfuric-acid", {"F994": "x"}))
        W.F["F995"]["fluidos"][0]["c"] = [x + 15, y]; mira("quien: un tubo suelto no viene de nadie", W.manda_fluido("F995", "sulfuric-acid") == [] and J._de_donde("F995", "sulfuric-acid", {}) == "", W.manda_fluido("F995", "sulfuric-acid"))
        q_ = {"partes": 54, "total": 100, "cohete": False, "listo": False, "faltan": ["processing-unit"], "parado": True, "sin_luz": False, "pide": {"processing-unit": 455, "rocket-fuel": 440}, "ritmo": 1.3}; t_ = W.texto_silo(q_)
        mira("quien: el silo dice lo que falta y cuándo estará", "the 46 left still need 455 processing-unit, 440 rocket-fuel; 1.3 parts a minute in the last 10 min, so about 35 min more; missing processing-unit" in t_, t_)
        t_ = W.texto_silo({**q_, "ritmo": 0}); mira("quien: parado no inventa un plazo", "none made in the last 10 min" in t_ and "min more" not in t_, t_)
    finally:
        W.L(S + 'for _,e in pairs(s.find_entities_filtered{area={{%d-4,%d-8},{%d+20,%d+8}}}) do if e.type~="character" then e.destroy() end end rcon.print(1)' % (x, y, x, y)); W.F.clear(); W.F.update(Fw_); W.guarda(); x, y = xy_
    # TRES: el silo dice quién lo abastece, un material dice quién lo hace y lo gasta, y el cohete listo se anuncia
    Ft_ = dict(W.F); fa_, es_ = J.fallos, W.estado_silo
    try:
        fb_ = {**base, "clase": "factory", "por_min": 20, "conectado": ["power"], "piezas": [], "entra": [], "fluidos": [], "caja": [0, 0, 1, 1]}
        W.F.clear(); W.F["F81"] = {**fb_, "item": "processing-unit", "destino": "F83"}; W.F["F82"] = {**fb_, "item": "rocket-fuel", "destino": "F83"}
        W.F["F83"] = {**fb_, "item": "rocket-part", "silo": {"c": [0, 0], "piezas": []}, "conectado": ["power", "processing-unit", "rocket-fuel"], "entra": [{"c": [0, k], "tipo": "transport-belt", "lados": {"1": i}} for k, i in enumerate(("low-density-structure", "processing-unit", "rocket-fuel"))]}
        J.fallos = lambda *a, **k: {"F82": "it is stopped now", "F83": "missing rocket-fuel"}; W.estado_silo = lambda n, lanza=False: {"partes": 100, "total": 100, "cohete": True, "listo": True, "parado": True, "sin_luz": False}
        t_ = J._abastece_silo("F83"); mira("tres: el silo dice quién le manda cada cosa", "Its processing-unit comes from F81 (it works" in t_ and "Its rocket-fuel comes from F82 (it has a problem of its own)" in t_ and "Nothing sends it low-density-structure yet: use connect" in t_, t_)
        t_ = J._en_tu_base("rocket-fuel"); mira("tres: un material dice quién lo hace, quién lo gasta y a quién le falta", "made by F82 STOPPED; taken by F83 (rocket-part) STOPPED" in t_ and "Short of it now: F83" in t_, t_)
        t_ = J._en_tu_base("battery"); mira("tres: y si nadie lo toca también", "None of your constructions makes it or takes it" in t_ and J._en_tu_base("esto no existe") == "", t_)
        W.F.pop("F81"); W.F.pop("F82"); J.fallos = fa_; t_ = J.estado(); mira("tres: el estado anuncia el cohete listo", "ROCKET READY: the rocket of F83 is built and waiting. Use launch with factory F83." in t_, t_[:300])
    finally: J.fallos, W.estado_silo = fa_, es_; W.F.clear(); W.F.update(Ft_); W.guarda()
    # mensajes que hicieron perder turnos a los modelos locales
    from types import SimpleNamespace as SN_; H_, cu_, bl_, lb_g = J.H, W.cuentas, W._bloqueado, J._labs_guardados
    try:
        J.H = SN_(pide=("automation-science-pack", 10, [])); r_ = {"steps": [{"make": "lab", "machine": "assembling-machine-1", "count": 1}]}
        t_ = J._de_que_plan(r_, "PLAN REJECTED: no step makes automation-science-pack, which is what was ordered"); mira("claro: build dice de qué plan habla y cómo se pone un laboratorio", "10/min of automation-science-pack" in t_ and "requirements for lab first" in t_ and "use the labs action" in t_, t_)
        t_ = J._de_que_plan(r_, "PLAN REJECTED: iron-plate is needed. Only these come from outside: coal"); mira("claro: build dice cómo traer algo de fuera", '"available"' in t_ and "add a step" in t_, t_)
        J.H = H_
        def no_(f, *q):
            try: f(*q); return ""
            except Exception as e: return str(e)
        W.cuentas = lambda *q, **z: ({}, {}, 0, {}); W._bloqueado = lambda i: " [LOCKED]"; t_ = no_(J._fabrica, "boiler", 1); mira("claro: craft dice que está sin abrir", "not unlocked yet" in t_ and "furnace" not in t_, t_)
        W._bloqueado = lambda i: ""; t_ = no_(J._fabrica, "iron-plate", 5); mira("claro: craft dice que falta el horno", "needs a stone-furnace" in t_, t_)
        t_ = no_(J._fabrica, "sulfur", 5); mira("claro: craft dice que va en máquina", "only in a machine" in t_, t_)
        W.cuentas = lambda *q, **z: ({}, {}, 0, {"stone": 5}); t_ = no_(J._fabrica, "stone-furnace", 1); mira("claro: craft dice que se recoja", "missing 5 stone: gather it first" in t_, t_)
        W.cuentas = cu_
        t_ = J.ejecuta({"action": "connect", "item": "coal", "to": "F1", "from": "stock"}); mira("claro: connect no sale del almacén", "cannot start from the stock" in t_ and "feed" in t_, t_)
        t_ = J.ejecuta({"action": "connect", "item": "coal", "to": "F9999", "from": "base"}); mira("claro: from base se entiende", "unknown construction BASE" not in t_, t_)
        mira("claro: near con paréntesis", vars(J._zona_obra("(30,-9)")) == vars(J._zona_obra("30,-9")), vars(J._zona_obra("(30,-9)")))
    finally: J.H, W.cuentas, W._bloqueado = H_, cu_, bl_
    # inspect: lo que cuesta una cosa contando sus piezas
    c_ = J._desde_placas("lab"); mira("coste: un laboratorio son 36 de hierro y 15 de cobre", c_ == (1, {"iron-plate": 36, "copper-plate": 15}), c_)
    c_ = J._desde_placas("transport-belt"); mira("coste: una tanda de cinta son 3 de hierro", c_ == (2, {"iron-plate": 3}), c_)
    mira("coste: con fluidos o fundido no se cuenta", J._desde_placas("sulfur") is None and J._desde_placas("processing-unit") is None and J._coste_total("no existe esto") == "")
    cu_ = W.cuentas
    try:
        W.cuentas = lambda *q, **z: ({}, {}, 0, {"iron-ore": 7}); t_ = J.ejecuta({"action": "inspect", "item": "lab"}); mira("coste: inspect da el total, lo que falta y quién lo pone", "takes 36 iron-plate, 15 copper-plate" in t_ and "missing 7 iron-ore" in t_ and "The labs action puts it on the map" in t_, t_)
        W.cuentas = lambda *q, **z: ({}, {}, 0, {}); t_ = J._coste_total("iron-gear-wheel"); mira("coste: si llega lo dice y no repite la receta", "is enough for 1" in t_ and "parts included" not in t_, t_)
    finally: W.cuentas = cu_
    # la ciencia verde se hace con una fábrica menos, y esa fábrica funciona en el simulador
    H_ = J.H
    try:
        r_ = J.ejecuta({"action": "requirements", "item": "logistic-science-pack", "per_min": 10, "available": ["iron-plate", "iron-gear-wheel"]}); mira("reparto: la ciencia verde cabe entera si le traen placas y engranajes", "all of it fits in one factory" in r_, r_)
        ps_ = [{"make": i, "machine": m, "count": 1} for i, m in re.findall(r"^- ([\w-]+): [\d.]+/min = \d+ x ([\w-]+)", r_, re.M)]
        for k_ in range(3):
            r2_ = J.H.ejecuta({"action": "build", "steps": ps_})[0]
            for i_, n_ in re.findall(r"([\w-]+): \d+ machines are not enough, (\d+) needed", r2_):
                for p_ in ps_: p_["count"] = int(n_) if p_["make"] == i_ else p_["count"]
            if "NOT BUILT" not in r2_: break
        mira("reparto: y en el simulador entrega lo pedido", "FACTORY DONE" in r2_ or "ORDER COMPLETE" in r2_, r2_[:900]); J.H.hecho = False
        r_ = J.ejecuta({"action": "requirements", "item": "lab", "per_min": 1, "available": []}); mira("reparto: explica que no es por la cantidad", "the rate is not the problem" in r_, r_)
    finally: J.ejecuta({"action": "dismantle", "factory": "plan"})
    # lo que costará terminar una obra: se anuncia sin tocar nada, y es lo que luego se cobra
    FO_ = 'local s=game.surfaces.nauvis local n,c=0,0 for _,e in pairs(s.find_entities_filtered{force="player"}) do n=n+1 c=(c+math.floor(e.position.x*2)*31+math.floor(e.position.y*2)*17+#e.name*7)%1000003 end rcon.print(n.." "..c)'
    r_ = J.ejecuta({"action": "mine", "item": "coal", "per_min": 30}); n_ = [*W.F][-1]; mira("precio: la mina se pone", r_.startswith("PLACED"), r_)
    r2_ = J.ejecuta({"action": "mine", "item": "coal", "per_min": 30}); n2_ = [*W.F][-1]
    q_ = W.F[n_]["caja"]; pp0_ = W.L('local s=game.surfaces.nauvis local p=s.find_non_colliding_position("solar-panel",{%d,%d},40,1) local a=s.create_entity{name="solar-panel",position=p,force="player"} local b=s.create_entity{name="small-electric-pole",position=s.find_non_colliding_position("small-electric-pole",{p.x+2,p.y},4,.5),force="player"} rcon.print(p.x..","..p.y)' % (q_[0] - 45, q_[1] - 10)); J.corre(.02)
    a_ = (W.L(FO_), json.dumps(W.mod("materiales"), sort_keys=True), json.dumps(W.F, sort_keys=True, default=str), W.F); t0_ = time.time(); P_ = W.por_pagar(n_); t0_ = time.time() - t0_
    mira("precio: mirar no toca nada", a_[:3] == (W.L(FO_), json.dumps(W.mod("materiales"), sort_keys=True), json.dumps(W.F, sort_keys=True, default=str)) and a_[3] is W.F and W.presu is None)
    mira("precio: es rápido", t0_ < 4, t0_)
    d_ = dict(P_).get("power") or Counter(); r_, g_ = W.luz(n_); mira("precio: la luz cuesta lo anunciado", sum(d_.values()) > 2 and f"with {sum(d_.values())} new poles" in r_, (P_, r_))
    mira("precio: lo ya hecho no se anuncia", not W.por_pagar(n_), W.por_pagar(n_))
    cu_, pp_, am_ = W.cuentas, W.por_pagar, W.a_mano
    try:
        mira("precio: si el almacén llega no se dice nada", J._lo_que_falta_pagar({"action": "mine"}, "PLACED", set(W.F) - {n2_}) == "")
        W.por_pagar = lambda n: [("power", Counter({"small-electric-pole": 11})), ("connect coal", Counter({"transport-belt": 24}))]; W.cuentas = lambda *q, **z: ({}, {}, 0, {"iron-ore": 40}); W.a_mano = lambda c, p: f". Everything still to gather by hand for {p}: 40 iron-ore"
        t_ = J._lo_que_falta_pagar({"action": "mine"}, "PLACED", set(W.F) - {n2_}); mira("precio: se anuncia todo junto al colocar", f"To get {n2_} working you still have to pay for: power: 11 small-electric-pole; connect coal: 24 transport-belt" in t_ and "for all of it: 40 iron-ore" in t_, t_)
        t_ = J._lo_que_falta_pagar({"action": "power", "factory": n2_}, "NOT DONE: not enough materials: missing 5 copper-plate", set(W.F)); mira("precio: y también cuando falta material", "24 transport-belt" in t_, t_)
        mira("precio: otros fallos no lo repiten", J._lo_que_falta_pagar({"action": "power", "factory": n2_}, "NOT DONE: no electric network", set(W.F)) == "")
        W.por_pagar = lambda n: [("power", Counter({"small-electric-pole": 11}))]; mira("precio: si solo falta eso, el rechazo ya lo dijo", J._lo_que_falta_pagar({"action": "power", "factory": n2_}, "NOT DONE: not enough materials", set(W.F)) == "")
    finally: W.cuentas, W.por_pagar, W.a_mano = cu_, pp_, am_
    t_ = J._cunde_carbon({"iron-plate": 80, "pipe": 3}); mira("precio: dice cuánto cunde el carbón", t_ == "; 1 coal smelts about 14 iron-plate" and J._cunde_carbon({"pipe": 3}) == "", t_)
    for k_ in (n_, n2_): J.ejecuta({"action": "dismantle", "factory": k_})
    W.L('for _,e in pairs(game.surfaces.nauvis.find_entities_filtered{position={%s},radius=5,name={"solar-panel","small-electric-pole"}}) do e.destroy() end' % pp0_)
    # torretas sin balas y sin balas en la bolsa: las hace a mano y las mete
    W.L(S + 's.create_entity{name="gun-turret",position={%d,%d},force=f} s.find_entities_filtered{name="steel-chest"}[1].insert{name="iron-plate",count=100} rcon.print(1)' % (lx, ly)); W.F["F963"] = {**base, "clase": "defence", "item": "defence", "conectado": ["power"], "caja": [lx - 3, ly - 3, lx + 3, ly + 3]}
    if (k := W.mod("materiales").get("firearm-magazine", 0)): W.mod("cobra", q={"firearm-magazine": k})
    h0 = W.mod("materiales").get("iron-plate", 0); r = J.ejecuta({"action": "feed", "item": "firearm-magazine", "count": 5, "to": "F963"}); mira("torretas: si no hay balas, feed las hace y las mete", "CRAFTED 5" in r and "FED 5" in r and h0 - W.mod("materiales").get("iron-plate", 0) == 20 and not W.torretas("F963")["vacias"], (r, h0))
    r = J.ejecuta({"action": "feed", "item": "automation-science-pack", "count": 5, "to": "F963"}); mira("torretas: solo aceptan munición", r.startswith("NOT DONE") and "magazines" in r, r); W.F.pop("F963"); W.L(S + 'for _,e in pairs(s.find_entities_filtered{name="gun-turret",position={%d,%d},radius=3}) do e.destroy() end rcon.print(1)' % (lx, ly))
    # el radar: se pone con luz en el lado pedido, descubre terreno y el estado dice las vetas libres
    W.L(S + 'f.technologies["radar"].researched=true local c=s.find_entities_filtered{name="steel-chest"}[1] c.insert{name="radar",count=1} rcon.print(1)'); J.C.refresca(); W.L(S + 's.create_entity{name="electric-energy-interface",position={%s,%s},force=f} s.create_entity{name="medium-electric-pole",position={%s,%s},force=f} s.create_entity{name="solar-panel",position={%s,%s},force=f} rcon.print(1)' % (x + 40, y - 64, x + 43, y - 64, x + 46, y - 64)); J.corre(.05)
    r = J.ejecuta({"action": "radar", "toward": "north"}); n = next((k for k, f in W.F.items() if f["clase"] == "radar"), None); mira("radar: se coloca con luz", r.startswith("PLACED") and "It has power" in r and n, r)
    if n:
        a = re.search(r"(\d+) of the 841", W.explora(n)); J.corre(3); e = W.explora(n); b = re.search(r"(\d+) of the 841", e); mira("radar: descubre terreno", "is exploring" in e and int(b[1]) > int(a[1]), (a[0], e)); r = J.estado(); mira("radar: el estado dice las vetas libres", f"- {n}: radar" in r and "Free ore patches known" in r, r[-900:]); mira("radar: no figura como averiado", n not in J.fallos(), J.fallos().get(n))
        p = W.F[n]["piezas"][0]; W.L(S + 'for _,e in pairs(s.find_entities_filtered{type="electric-pole",position={%s,%s},radius=12}) do e.destroy() end rcon.print(1)' % (p[1], p[2])); J.corre(.3); mira("radar: sin luz se avisa", "no electricity" in J.fallos().get(n, "") or "NOT exploring" in W.explora(n), (J.fallos().get(n), W.explora(n)))
        W.L(S + 'local e=s.find_entity("radar",{%s,%s}) e.die() rcon.print(1)' % (p[1], p[2])); e = W.explora(n); mira("radar: destruido, no se culpa a la luz", "itself is gone" in e and "electricity" not in e, e); r = J.ejecuta({"action": "dismantle", "factory": n}); mira("radar: se desmonta", r.startswith("DISMANTLED") and n not in W.F, r)
    # con la bolsa llena no se gasta nada
    W.L(S + 'for _,e in pairs(s.find_entities_filtered{name="steel-chest"}) do e.insert{name="iron-plate",count=50} end rcon.print(1)'); llena = 0
    for i in ("stone", "coal", "iron-ore", "copper-ore"): llena += W.mod("cobra", q={}, sale={i: 5000})["nuevas"] is None
    a = hay().get("iron-plate", 0); r = J.ejecuta({"action": "craft", "item": "pipe", "count": 5}); mira("auditoría: con la bolsa llena, fabricar no gasta", r.startswith("NOT DONE") and "no room" in r and hay().get("iron-plate", 0) == a, (r, a, hay().get("iron-plate")))
    # preparar una partida desde su propio inicio.zip no la borra
    from factorio_ia import juego
    juego.para(); z = juego.CARPETA["partida"] / "saves" / "inicio.zip"; a = z.read_bytes()
    try: juego.prepara(str(z), True); r = ""
    except Exception as e: r = repr(e)
    mira("auditoría: preparar desde inicio.zip lo conserva", z.exists() and z.read_bytes() == a, r)

if __name__ == "__main__":
    import sys
    from factorio_ia import juego
    from factorio_ia.jugador import Partida
    F, n, t0 = [], [0], time.time()
    def mira(q, b, det=""): n[0] += 1; b or (F.append(q), print("   MAL ", q, str(det)[:700], flush=True))
    for f, a in ((sin_juego, ()),):
        try: f(mira)
        except Exception as e: mira(f"interrumpida {e!r}", False)
    juego.prepara(None, True, "4242"); juego.enciende()
    try: con_juego(Partida(), mira)
    except Exception as e: import traceback; traceback.print_exc(); mira(f"interrumpida {e!r}", False)
    juego.para(); print(f"{n[0] - len(F)} de {n[0]} bien en {time.time() - t0:.0f} s"); sys.exit(bool(F))
