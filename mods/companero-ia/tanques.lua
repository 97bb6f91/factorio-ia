local T = {}
local M, A = defines.riding.direction, defines.riding.acceleration
local PASO, ESPERA = 4, 600
local function dist(p, q) return ((p.x - q.x)^2 + (p.y - q.y)^2)^.5 end
local function caja(p, q, m)
  return {{math.min(p.x, q.x) - m, math.min(p.y, q.y) - m}, {math.max(p.x, q.x) + m, math.max(p.y, q.y) + m}}
end
local function radio_tanque()
  local b = prototypes.entity.tank.collision_box
  local x = math.max(math.abs(b.left_top.x), math.abs(b.right_bottom.x))
  local y = math.max(math.abs(b.left_top.y), math.abs(b.right_bottom.y))
  return math.sqrt(x*x + y*y)
end
local function cerca(p, grupo, r)
  for _, g in ipairs(grupo) do if dist(p, {x=g[1], y=g[2]}) <= r then return true end end
  return false
end
local function seguro(s, p, enemigos)
  for _, e in pairs(enemigos or s.find_entities_filtered{position=p, radius=80, force="enemy", type={"unit-spawner", "turret"}}) do
    if e.valid then
      local r = e.type == "turret" and (e.prototype.attack_parameters or {}).range or 0
      if dist(p, e.position) <= math.max(26, (r or 25) + 4) then return false end
    end
  end
  return true
end

local function inicios(s, f, d, objetivo)
  local x0, y0, x1, y1 = table.unpack(d.caja)
  local dx, dy = objetivo.x - (x0 + x1) / 2, objetivo.y - (y0 + y1) / 2
  local sx, sy = math.abs(dx) >= math.abs(dy) and 0 or 6, math.abs(dx) >= math.abs(dy) and 6 or 0
  -- Solo cuentan los enemigos que pueden estar cerca de una salida: en una partida larga hay miles en el mapa.
  local zona = {{x0, y0}, {x1, y1}}
  if d.lejos then
    zona = {{objetivo.x, objetivo.y}, {objetivo.x, objetivo.y}}
    for _, g in ipairs(d.grupo) do
      zona[1][1], zona[1][2] = math.min(zona[1][1], g[1]), math.min(zona[1][2], g[2])
      zona[2][1], zona[2][2] = math.max(zona[2][1], g[1]), math.max(zona[2][2], g[2])
    end
  end
  local margen = d.lejos and 220 or 100
  local enemigos = s.find_entities_filtered{force="enemy", type={"unit-spawner", "turret"}, area={{zona[1][1]-margen, zona[1][2]-margen}, {zona[2][1]+margen, zona[2][2]+margen}}}
  local radio = {}
  for i, e in pairs(enemigos) do
    local r = e.type == "turret" and (e.prototype.attack_parameters or {}).range or 0
    local q = e.position; radio[i] = {q.x, q.y, math.max(26, (r or 25) + 4)^2}
  end
  local function fuera(q)
    for _, e in ipairs(radio) do if (q.x-e[1])^2 + (q.y-e[2])^2 <= e[3] then return false end end
    return true
  end
  local function prueba(p)
    local l = {}
    for i = 1, d.k do
      local q = {x=p.x + sx * (i - 1), y=p.y + sy * (i - 1)}
      if not fuera(q) or not s.can_place_entity{name="tank", position=q, force=f} then return end
      if d.lejos and not cerca(q, d.grupo, 150) then return end
      l[i] = {origen=q, lado=(i - (d.k + 1) / 2) * 9, fallos=0}
    end
    return l
  end
  if d.lejos then
    local hacia = math.atan2((y0+y1)/2 - objetivo.y, (x0+x1)/2 - objetivo.x)      -- por el lado de la base primero
    for r = 26, 150, 4 do
      for _, g in ipairs(d.grupo) do
        local centro, n = {x=g[1], y=g[2]}, math.ceil(2 * math.pi * r / 4)
        for i = 0, n - 1 do
          local a = hacia + (i % 2 == 0 and 1 or -1) * math.ceil(i / 2) * 2 * math.pi / n; local p = {x=centro.x+r*math.cos(a), y=centro.y+r*math.sin(a)}
          local l = prueba(p); if l then return l end
        end
      end
    end
  else
    local p = {x=math.max(x0, math.min(x1, objetivo.x)), y=math.max(y0, math.min(y1, objetivo.y))}
    for r = 3, 12, 3 do
      local candidatos = {}
      for x = math.floor(x0) - r, math.ceil(x1) + r, 2 do
        candidatos[#candidatos+1] = {x=x, y=y0-r}; candidatos[#candidatos+1] = {x=x, y=y1+r}
      end
      for y = math.floor(y0) - r, math.ceil(y1) + r, 2 do
        candidatos[#candidatos+1] = {x=x0-r, y=y}; candidatos[#candidatos+1] = {x=x1+r, y=y}
      end
      table.sort(candidatos, function(a,b) return dist(a,p) < dist(b,p) end)
      for _, q in ipairs(candidatos) do local l = prueba(q); if l then return l end end
    end
  end
end

local function pide(a, q, inicio, meta, radio, margen)
  local p = prototypes.entity.tank
  -- La caja del prototipo es recta. La ruta debe dejar sitio para girar sin tocar una esquina.
  local r = a.radio + (margen or .85)
  q.peticion = a.s.request_path{bounding_box={{-r,-r},{r,r}}, collision_mask=p.collision_mask, start=inicio, goal=meta, radius=radio,
    force=a.f, entity_to_ignore=q.tanque, can_open_gates=false, pathfind_flags={cache=false, low_priority=false, allow_destroy_friendly_entities=false, allow_paths_through_own_entities=false}}
  q.solicitud = {inicio=inicio, meta=meta, radio=radio, margen=margen}
  q.camino, q.i, q.punto_anterior, q.sin_ruta = nil, 1, inicio, false
end

function T.plan(s, f, d)
  local ant = storage.tanques
  if ant and ant.fase == "ataque" then return {error="a tank attack is already running"} end
  local objetivos = {}
  for _, g in ipairs(d.grupo) do
    local e = s.find_entities_filtered{position={g[1],g[2]}, radius=.4, force="enemy", name=g[5], limit=1}[1]
    if e then objetivos[#objetivos+1] = e end
  end
  if not objetivos[1] then return {error="the enemy group is gone"} end
  local meta = objetivos[1].position
  local l = inicios(s, f, d, meta)
  if not l then return {error="no safe free ground for the tanks"} end
  local p0 = l[1].origen; table.sort(objetivos, function(m, n) return dist(m.position, p0) < dist(n.position, p0) end)      -- de fuera adentro
  meta = objetivos[1].position
  local a = {s=s, f=f, l=l, objetivos=objetivos, objetivo=objetivos[1], bichos=0, fase="plan", espera=#l, radio=radio_tanque()}
  storage.tanques = a
  for _, q in ipairs(l) do pide(a, q, q.origen, meta, 6) end
  return {}
end

script.on_event(defines.events.on_script_path_request_finished, function(ev)
  local a = storage.tanques; if not a then return end
  for _, q in ipairs(a.l) do
    if q.peticion == ev.id then
      q.peticion = nil
      if ev.try_again_later then
        local r = q.solicitud; pide(a, q, r.inicio, r.meta, r.radio, r.margen); return
      end
      q.camino, q.i, q.sin_ruta = ev.path, 1, not ev.path or #ev.path == 0
      if a.fase == "plan" then
        if q.sin_ruta then a.fase = "sin_ruta"; return end
        local largo, pos = 0, q.origen
        for _, w in ipairs(q.camino) do largo = largo + dist(w.position, pos); pos = w.position end
        q.largo = largo
        a.espera = a.espera - 1; if a.espera == 0 then a.fase = "listo" end
      end
      return
    end
  end
end)

local function abastece(a, q)
  local v = q.tanque.get_fuel_inventory()
  if not v.is_empty() then return end
  for _, i in ipairs(a.combustible) do
    local n = q.carga[i] or 0
    if n > 0 then
      local m = v.insert{name=i, count=n}; q.carga[i] = n - m
      if m > 0 then return end
    end
  end
end
local function cuenta(a, q)
  if not (q.tanque and q.tanque.valid) then return end
  local n = q.tanque.get_inventory(defines.inventory.car_ammo).get_item_count(a.bala)
  local usados = math.max(0, q.balas - n)
  a.tiros = a.tiros + usados; q.balas = n
  return usados
end
local function quita(a, q, vuelve, motivo, muriendo)
  cuenta(a, q)
  local e = q.tanque
  if q.chofer and q.chofer.valid then
    if e and e.valid and not muriendo then e.set_driver(nil) end
    q.chofer.destroy()
  end
  if vuelve then
    local h = e.health / q.max; a.salud[#a.salud+1] = h
    T.devuelve(a.s, a.f, {name="tank", count=1, health=h})
    for _, i in pairs(e.get_fuel_inventory().get_contents()) do q.carga[i.name] = (q.carga[i.name] or 0) + i.count end
    for i, n in pairs(q.carga) do if n > 0 then T.devuelve(a.s, a.f, {name=i, count=n}) end end
    if q.balas > 0 then T.devuelve(a.s, a.f, {name=a.bala, count=q.balas}) end
  elseif a.fase == "ataque" then a.perdidos = a.perdidos + 1 end
  if e and e.valid and not muriendo then storage.ataque[e.unit_number] = nil; e.destroy() end
  q.fin, q.motivo, q.peticion = true, motivo, nil
end
function T.muere(e)
  local a = storage.tanques
  if not a or a.fase ~= "ataque" or e.name ~= "tank" then return end
  for _, q in ipairs(a.l) do if not q.fin and q.tanque == e then quita(a, q, false, "tank destroyed", true); return end end
end

function T.coloca(s, f, d)
  local a = storage.tanques
  if not a or a.fase ~= "listo" then return {error="no tank route to the enemy group"} end
  a.fase, a.bala, a.combustible, a.tiros = "coloca", d.bala, d.combustible, 0
  storage.ataque = storage.ataque or {}
  for i, q in ipairs(a.l) do
    local p = q.origen
    if not seguro(s, p) or not s.can_place_entity{name="tank", position=p, force=f} then return {error="a tank starting position is blocked"} end
    local e = s.create_entity{name="tank", position=p, force=f}; if not e then return {error="cannot place tank"} end
    q.tanque, q.max, q.carga, q.balas = e, e.health, d.cargas[i], 0
    storage.ataque[e.unit_number] = e
    local pos = s.find_non_colliding_position("character", p, 5, .5)
    local c = pos and s.create_entity{name="character", position=pos, force=f}
    if not c then return {error="cannot seat tank driver"} end
    q.chofer = c; c.destructible = false; e.set_driver(c)
    if e.get_driver() ~= c then return {error="cannot seat tank driver"} end
    q.balas = e.get_inventory(defines.inventory.car_ammo).insert{name=d.bala, count=d.municion[i]}
    if q.balas ~= d.municion[i] then return {error="cannot load tank shells"} end
    abastece(a, q)
  end
  return {}
end

local function maneja(e, giro, acel)
  e.riding_state = {direction=giro, acceleration=acel}
end
local function tiro(c, e)
  c.shooting_state = {state=e and defines.shooting.shooting_enemies or defines.shooting.not_shooting, position=e and e.position or c.position}
end
local function cruza(p, q, b, m)
  local t0, t1 = 0, 1
  for _, k in ipairs{"x", "y"} do
    local d, lo, hi = q[k] - p[k], b.left_top[k] - m, b.right_bottom[k] + m
    if math.abs(d) < 1e-6 then
      if p[k] < lo or p[k] > hi then return false end
    else
      local a, z = (lo - p[k]) / d, (hi - p[k]) / d
      t0, t1 = math.max(t0, math.min(a,z)), math.min(t1, math.max(a,z))
      if t0 > t1 then return false end
    end
  end
  return true
end
-- Un tanque pasa por encima de vías y cintas: solo estorba lo que choca con él.
local choca = {}
local function estorba(e)
  local r = choca[e.name]
  if r == nil then
    r = false; local suyas = prototypes.entity.tank.collision_mask.layers
    for k in pairs(e.prototype.collision_mask.layers) do if suyas[k] then r = true end end
    choca[e.name] = r
  end
  return r
end
local function libre(a, q, p, fin, margen, todo)
  for _, e in pairs(a.s.find_entities_filtered{area=caja(p, fin, margen), force=a.f}) do
    if e ~= q.tanque and e ~= q.chofer and e.type ~= "entity-ghost" and e.type ~= "tile-ghost"
      and (todo or estorba(e)) and cruza(p, fin, e.bounding_box, margen) then return false, e.name end
  end
  return true
end
local function puede_disparar(a, q, p, e, r)
  local objetivo = e.position; local d = dist(p, objetivo)
  if d < .1 or d > r then return false end
  local fin = {x=p.x + 42*(objetivo.x-p.x)/d, y=p.y + 42*(objetivo.y-p.y)/d}
  local explota = a.bala == "explosive-cannon-shell"      -- la que explota sí rompe vías y cintas
  return libre(a, q, p, fin, explota and 6 or .8, explota)
end
local function parar(e)
  maneja(e, M.straight, math.abs(e.speed) > .005 and A.braking or A.nothing)
end
local function pasa(p, meta, anterior)
  local d = dist(p, meta)
  if d < .55 then return true end
  if d > .9 then return false end
  return (p.x-meta.x)*(meta.x-anterior.x) + (p.y-meta.y)*(meta.y-anterior.y) > 0
end
local function conduce(a, q, p)
  if not q.camino then parar(q.tanque); return end
  local e, w = q.tanque, q.camino[q.i]
  while w and pasa(p, w.position, q.punto_anterior or p) do
    q.punto_anterior, q.i = w.position, q.i + 1; w = q.camino[q.i]
  end
  if not w then parar(e); return end
  local meta = w.position
  local d = dist(p, meta)
  local error = (math.atan2(meta.x-p.x, p.y-meta.y) / (2*math.pi) - e.orientation + .5) % 1 - .5
  local giro = math.abs(error) < .016 and M.straight or error < 0 and M.left or M.right
  local alcance = .16 + math.abs(e.speed) * PASO + e.speed^2 * 18
  local x, y = math.sin(e.orientation * 2 * math.pi), -math.cos(e.orientation * 2 * math.pi)
  local fin = {x=p.x + x*alcance, y=p.y+y*alcance}
  local vel = math.abs(error) < .03 and math.min(.23, math.max(.06, (d-.25)*.18)) or math.abs(error) < .07 and .07 or 0
  local libre_paso, obstaculo = libre(a, q, p, fin, a.radio + .08)
  q.obstaculo = obstaculo
  if not libre_paso then vel = 0 end
  maneja(e, giro, e.speed > vel + .008 and A.braking or vel > 0 and e.speed < vel and A.accelerating or A.nothing)
end

local function ruta(a, q, p, e)
  q.pos, q.progreso = p, game.tick
  local margen = q.fallos == 1 and 1.1 or q.fallos == 2 and .55 or nil
  if not e then pide(a, q, p, q.origen, 2, margen); return end
  local t = e.position; local dx, dy = t.x-q.origen.x, t.y-q.origen.y; local d = math.max(1, math.sqrt(dx*dx+dy*dy))
  local lado = q.lado + (q.fallos == 1 and 9 or q.fallos == 2 and -9 or 0)
  local meta = {x=t.x-dy/d*lado, y=t.y+dx/d*lado}
  pide(a, q, p, meta, 5, margen)
end
local function retira(a, q, p, motivo)
  q.retirada, q.razon, q.fallos = game.tick, motivo, 0
  ruta(a, q, p)
end
local function mueve(a, q, objetivo)
  local e = q.tanque
  if not (e and e.valid) then quita(a, q, false, "tank destroyed"); return end
  local p, ahora = e.position, game.tick
  if cuenta(a, q) > 0 then q.progreso = ahora end
  abastece(a, q)
  if not q.retirada then
    local motivo = not objetivo and "enemy group destroyed" or a.cancelado and "attack interrupted"
      or ahora >= a.limite and "reached the 6-minute limit" or e.health < .35*q.max and "tank health fell below 35%"
      or q.balas == 0 and "ran out of shells"
    if motivo then retira(a, q, p, motivo) end
  end
  if q.retirada then
    local fuera = seguro(a.s, p)
    if fuera and (dist(p, q.origen) < 3 or q.fallos >= 3 or ahora - q.retirada >= ESPERA*6) then quita(a, q, true, q.razon); return end
    if q.fallos >= 3 or ahora - q.retirada >= ESPERA*6 then quita(a, q, false, "tank could not withdraw"); return end
    tiro(q.chofer)
  else
    if q.objetivo ~= objetivo then q.objetivo, q.fallos = objetivo, 0; ruta(a, q, p, objetivo) end
    if puede_disparar(a, q, p, objetivo, 20) and ahora - q.progreso < ESPERA then
      parar(e); tiro(q.chofer, objetivo); return
    end
    local unidad
    for _, u in pairs(a.s.find_entities_filtered{position=p, radius=10, force="enemy", type="unit"}) do
      if puede_disparar(a, q, p, u, 10) then unidad = u; break end
    end
    tiro(q.chofer, unidad)
  end
  if dist(p, q.pos) >= 1.3 then q.pos, q.progreso = p, ahora end
  if q.sin_ruta or ahora - q.progreso >= ESPERA then
    q.fallos = q.fallos + 1
    if q.fallos >= 3 and not q.retirada then
      local detalle = q.sin_ruta and ": no alternative path" or q.obstaculo and (": blocked by " .. q.obstaculo) or ""
      retira(a, q, p, "no progress after 3 route attempts" .. detalle)
    elseif q.fallos < 3 then ruta(a, q, p, not q.retirada and objetivo or nil) end
  end
  conduce(a, q, p)
end

local function paso()
  local a = storage.tanques
  a.radio = a.radio or radio_tanque()
  local objetivo
  if a.objetivo and a.objetivo.valid then objetivo = a.objetivo
  else      -- el siguiente es el que queda más cerca, para no cruzar el campamento
    local p; for _, q in ipairs(a.l) do if not q.fin and q.tanque.valid then p = q.tanque.position; break end end
    local mejor
    if p then for _, e in ipairs(a.objetivos) do if e.valid then local d = dist(p, e.position); if not mejor or d < mejor then objetivo, mejor = e, d end end end end
    a.objetivo = objetivo
  end
  if game.tick % 60 < PASO then
    for _, q in ipairs(a.l) do if not q.fin and q.tanque.valid then a.bichos = math.max(a.bichos or 0, a.s.count_entities_filtered{position=q.tanque.position, radius=30, force="enemy", type="unit"}) end end
  end
  local vivos = false
  for _, q in ipairs(a.l) do
    if not q.fin then mueve(a, q, objetivo) end
    vivos = vivos or not q.fin
  end
  if not vivos then a.fase, a.ticks = "fin", game.tick - a.inicio; script.on_nth_tick(PASO, nil) end
end
script.on_load(function()
  if storage.tanques and storage.tanques.fase == "ataque" then script.on_nth_tick(PASO, paso) end
end)

function T.activa(s, f, d)
  local a = storage.tanques
  a.fase, a.inicio, a.limite, a.perdidos, a.salud = "ataque", game.tick, game.tick+d.limite, 0, {}
  for i, q in ipairs(a.l) do
    q.tanque.health = q.max * (d.salud[i] or 1)
    q.objetivo, q.pos, q.progreso = a.objetivos[1], q.tanque.position, game.tick
    if #a.l > 1 and q.objetivo.valid then ruta(a, q, q.pos, q.objetivo) end
  end
  script.on_nth_tick(PASO, paso)
  return {}
end
local function combustibles(a)
  local p = a.l[1].origen
  if not a.s.can_place_entity{name="tank", position=p, force=a.f} then return end
  local e = a.s.create_entity{name="tank", position=p, force=a.f}
  if not e then return end
  local v, energia = e.get_fuel_inventory(), {}
  for i, prot in pairs(prototypes.item) do
    if (prot.fuel_value or 0) > 0 and v.can_insert{name=i, count=1} then energia[i] = prot.fuel_value end
  end
  e.destroy()
  return energia
end
function T.estado()
  local a = storage.tanques
  if not a then return {fase="ninguna"} end
  local r = {fase=a.fase}
  if a.fase == "listo" then
    a.combustibles = a.combustibles or combustibles(a)
    if not a.combustibles then return {fase="bloqueado", error="a tank starting position is blocked"} end
    local largos = {}
    for i, q in ipairs(a.l) do largos[i] = q.largo end
    r.combustibles, r.largos = a.combustibles, largos
  elseif a.fase == "ataque" or a.fase == "fin" then
    local l, visto = {}, {}
    for _, q in ipairs(a.l) do if q.motivo and not visto[q.motivo] then l[#l+1] = q.motivo; visto[q.motivo] = true end end
    r.tiros, r.perdidos, r.salud, r.bala, r.bichos = a.tiros, a.perdidos, a.salud, a.bala, a.bichos
    r.motivo, r.ticks = #l > 0 and table.concat(l, "; ") or "reached the attack time limit", a.ticks or game.tick-a.inicio
  end
  return r
end
function T.fin()
  local a = storage.tanques
  if a and a.fase == "ataque" then a.cancelado = true; return {} end
  if a and a.fase == "coloca" then for _, q in ipairs(a.l) do quita(a, q, false) end end
  storage.tanques = nil
  return {}
end

return T
