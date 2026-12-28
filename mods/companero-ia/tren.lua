-- Trenes: poner, revisar y quitar una línea que tiene un solo tren en una vía propia.
local M = {}
local VIAS = { ["straight-rail"] = 1, ["half-diagonal-rail"] = 1, ["curved-rail-a"] = 1, ["curved-rail-b"] = 1 }
local function parada(s, xy) return s.find_entities_filtered{ position = xy, radius = 0.5, type = "train-stop" }[1] end

-- Recorre toda la vía unida a una parada. Devuelve las piezas, cuántas hay, cuántas de otras vías se cruzan y los trenes que hay encima.
local function red(s, p, cortes)
  local vistas, cola, n, ajenas = {}, {}, 0, 0
  if p and p.connected_rail then cola[1] = p.connected_rail end
  while #cola > 0 do
    local r = table.remove(cola)
    if not vistas[r.unit_number] then
      vistas[r.unit_number] = r; n = n + 1
      for _, d in pairs(defines.rail_direction) do for _, c in pairs(defines.rail_connection_direction) do if c ~= defines.rail_connection_direction.none then
        local k = r.get_connected_rail{ rail_direction = d, rail_connection_direction = c }; if k then cola[#cola + 1] = k end
      end end end
    end
  end
  local pasa = {}; for _, c in pairs(cortes or {}) do for _, q in pairs(s.find_entities_filtered{ name = "straight-rail", position = c, radius = .3 }) do if not vistas[q.unit_number] then pasa[#pasa + 1] = q end end end      -- las que se atraviesan a propósito
  local visto = {}
  for _, r in pairs(vistas) do for _, k in pairs(r.get_rail_segment_overlaps()) do if not vistas[k.unit_number] and not visto[k.unit_number] then
    visto[k.unit_number] = true; local bien = false; for _, q in pairs(pasa) do if k.is_rail_in_same_rail_segment_as(q) then bien = true end end
    if not bien then ajenas = ajenas + 1 end
  end end end
  local trenes = {}
  for _, t in pairs(game.train_manager.get_trains{ surface = s }) do
    for _, e in pairs{ t.front_end, t.back_end } do if e and e.rail and vistas[e.rail.unit_number] then trenes[t.id] = t end end
  end
  return vistas, n, ajenas, trenes
end

-- ¿Aceptaría el juego todas las piezas? Devuelve dónde no.
function M.cabe_todo(s, f, d)
  local mal = {}
  for _, e in ipairs(d.ents) do if e.name ~= "train-stop" and not s.can_place_entity{ name = e.name, position = { e.x, e.y }, direction = e.dir, force = f, build_check_type = defines.build_check_type.manual_ghost, forced = true } then mal[#mal + 1] = { e.x, e.y } end end
  return { mal = mal }
end

-- Semáforos de esas vías, y cuántos no gobiernan ninguna.
local function semaforos(s, vistas)
  local n, m, visto = 0, 0, {}
  for _, r in pairs(vistas) do for _, e in pairs(s.find_entities_filtered{ position = r.position, radius = 5, type = { "rail-signal", "rail-chain-signal" } }) do if not visto[e.unit_number] then
    visto[e.unit_number] = true; local suyo = false; for _, k in pairs(e.get_connected_rails()) do if vistas[k.unit_number] then suyo = true end end
    if suyo then n = n + 1 elseif #e.get_connected_rails() == 0 then m = m + 1 end
  end end end
  return n, m
end
-- ¿Está la red como se construyó? Devuelve "" o qué no cuadra.
local function cuadra(s, vistas, n, ajenas, trenes, d)
  local t = 0; for _ in pairs(trenes) do t = t + 1 end
  local se, sueltos = semaforos(s, vistas)
  if n ~= d.railes then return n .. " pieces of track instead of " .. d.railes end
  if ajenas > 0 then return "another track crosses it" end
  if se ~= d.semaforos or sueltos > 0 then return se .. " working signals instead of " .. d.semaforos end
  if t ~= d.trenes then return t .. " trains instead of " .. d.trenes end
  return ""
end

function M.poner(s, f, d, materiales, cobra, bolsa)
  for _, c in pairs(d.limpia) do for _, a in pairs(s.find_entities_filtered{ area = { { c[1] - .6, c[2] - .6 }, { c[1] + 1.6, c[2] + 1.6 } }, type = { "tree", "simple-entity" } }) do a.destroy() end end
  local a, b, hechos = parada(s, d.carga.xy), parada(s, d.descarga.xy), {}
  local function falla(mal)      -- lo pagado vuelve a la bolsa
    for _, e in pairs(hechos) do if e.valid then e.destroy{ raise_destroy = true } end end
    for _, l in pairs{ d.coches, d.segundo } do for _, c in pairs(l) do bolsa.insert{ name = c[1], count = 1 } end end
    return { ok = false, mal = mal }
  end
  if not (a and b and a.connected_rail and b.connected_rail) then return falla("a station is not joined to the track") end
  a.backer_name = d.carga.nombre; b.backer_name = d.descarga.nombre
  local vistas, n, ajenas, otros = red(s, a, d.red and d.red.cortes)
  if not vistas[b.connected_rail.unit_number] then return falla("the track is not continuous between the two stations") end
  if d.red then local m = cuadra(s, vistas, n, ajenas, otros, d.red); if m ~= "" then return falla(m) end
  else
    if n ~= d.railes then return falla("the track is joined to another one") end
    if ajenas > 0 then return falla("the track crosses another one") end
    if next(otros) then return falla("there is already a train on it") end
  end
  local trenes = {}
  for i, l in ipairs{ d.coches, d.segundo } do
    local t
    for _, c in ipairs(l) do
      local e = s.create_entity{ name = c[1], position = { c[2], c[3] }, direction = c[4], force = f, raise_built = true }
      if not e then return falla("the train does not fit in the station") end
      hechos[#hechos + 1] = e; t = e.train
    end
    if #t.carriages ~= #l then return falla("the wagons did not join") end
    trenes[i] = t
  end
  local hay, puesto = materiales(s, f)[d.fuel] or 0, 0
  for _, t in pairs(trenes) do for _, e in pairs(t.carriages) do if e.type == "locomotive" then puesto = puesto + e.insert{ name = d.fuel, count = math.min(150, math.floor(hay / 2 / #trenes)) } end end end
  cobra(s, f, { [d.fuel] = puesto })
  storage.carbon = storage.carbon or {}
  for _, c in pairs(d.carbon or {}) do local e = s.find_entities_filtered{ position = c, radius = .3, type = "container" }[1]; if e then storage.carbon[e.unit_number] = true end end
  hay = materiales(s, f)[d.fuel] or 0; local echa = 0
  for _, e in pairs(M.carbon(s, d.carga.xy)) do local k = math.min(600, math.floor(hay / 4)); if k > 0 then echa = echa + e.insert{ name = d.fuel, count = k } end end
  if echa > 0 then cobra(s, f, { [d.fuel] = echa }); puesto = puesto + echa end
  local viaje = { type = "fuel_item_count_all", compare_type = "and", condition = { comparator = ">=", first_signal = { type = "item", name = d.fuel }, constant = (d.fuel == "coal" or d.fuel == "wood") and 10 or 2 } }      -- sin combustible para el viaje no se sale
  if d.red then a.trains_limit = 2; b.trains_limit = 2 end
  for _, c in pairs(d.cofres) do local e = s.find_entities_filtered{ position = c, radius = .3, type = "container" }[1]; if e then e.get_inventory(defines.inventory.chest).set_bar(5) end end      -- pocos huecos: el material llega antes y no se queda guardado
  for i, t in ipairs(trenes) do t.schedule = { current = i, records = {
    { station = a.backer_name, wait_conditions = { { type = "full", compare_type = "or" }, viaje, { type = "time", compare_type = "or", ticks = 3600 }, { type = "item_count", compare_type = "and", condition = { comparator = ">", first_signal = { type = "item", name = d.item }, constant = 0 } }, viaje } },
    { station = b.backer_name, wait_conditions = { { type = "empty", compare_type = "or" } } } } }
  t.manual_mode = false end
  local hueco = 0; for _, w in pairs(trenes[1].cargo_wagons) do hueco = #w.get_inventory(defines.inventory.cargo_wagon) end
  return { ok = true, fuel = puesto, pila = prototypes.item[d.item].stack_size, huecos = hueco }
end

-- Los semáforos que dan paso a unos raíles: donde dos vías se atraviesan tienen que ser de cadena. Devuelve los normales y los puntos sin ninguno.
-- El juego solo da el semáforo de salida de un tramo; el de entrada está pegado a su otro extremo.
function M.semaforos_antes(s, f, d)
  local l, visto, faltan = {}, {}, {}
  for _, p in pairs(d.puntos) do for _, r in pairs(s.find_entities_filtered{ name = "straight-rail", position = p, radius = .3 }) do
    local salida, hay = {}, false
    for _, k in pairs(defines.rail_direction) do local e = r.get_rail_segment_signal(k, false); if e then salida[e.unit_number] = true end end
    for _, k in pairs(defines.rail_direction) do
      local fin = r.get_rail_segment_end(k)
      for _, e in pairs(s.find_entities_filtered{ type = { "rail-signal", "rail-chain-signal" }, position = fin.position, radius = 3.5 }) do if not salida[e.unit_number] then
        hay = true; if e.name == "rail-signal" and not visto[e.unit_number] then visto[e.unit_number] = true; l[#l + 1] = { e.position.x, e.position.y, e.direction } end
      end end
    end
    if not hay then faltan[#faltan + 1] = { r.position.x, r.position.y } end
  end end
  return { s = l, faltan = faltan }
end
function M.cambia_semaforos(s, f, d, b, cobra)
  local n = 0
  for _, q in pairs(d.s) do
    local e = s.find_entities_filtered{ type = { "rail-signal", "rail-chain-signal" }, position = { q[1], q[2] }, radius = .3 }[1]
    if e and e.name ~= d.nombre then e.mine{ inventory = b, force = true }; if s.create_entity{ name = d.nombre, position = { q[1], q[2] }, direction = q[3], force = f } then n = n + 1 end end
  end
  if d.paga and n > 0 then cobra(s, f, { [d.nombre] = n }) end
  return { n = n }
end

-- Los cofres de combustible de una estación. No cuentan como almacén: lo que hay dentro es de las locomotoras.
function M.es_carbon(e) return (storage.carbon or {})[e.unit_number] == true end
function M.carbon(s, xy) local l = {}; for _, e in pairs(s.find_entities_filtered{ position = xy, radius = 34, type = "container" }) do if M.es_carbon(e) then l[#l + 1] = e end end return l end
function M.revisa(s, f, d)
  local a = parada(s, d.parada); if not a then return { mal = "its loading station is gone" } end
  local vistas, piezas, ajenas, trenes = red(s, a, d.red and d.red.cortes); local n, t, suyos, roto = 0, nil, {}, ""; for _, x in pairs(trenes) do n = n + 1 end
  for _, x in pairs(a.get_train_stop_trains()) do t = x; suyos[#suyos + 1] = x end
  if not t then return { mal = "its train is gone" } end
  if d.red then roto = cuadra(s, vistas, piezas, ajenas, trenes, d.red); local q = storage.parados or {}; storage.parados = q
    for _, x in pairs(trenes) do      -- se paran si algo no cuadra, y siguen solos cuando vuelve a cuadrar
      if roto ~= "" then if not x.manual_mode then q[x.id] = true; x.manual_mode = true end
      elseif q[x.id] then q[x.id] = nil; x.manual_mode = false end
    end
  elseif n > 1 or ajenas > 0 then t.manual_mode = true end
  local e; for k, v in pairs(defines.train_state) do if v == t.state then e = k end end
  local fuel, poco = 0, false
  for _, t in pairs(suyos) do for _, l in pairs(t.carriages) do if l.type == "locomotive" then local c = l.get_fuel_inventory().get_item_count(); fuel = fuel + c; if c < 8 then poco = true end end end end
  local item, espera = nil, 0; local p = t.schedule and t.schedule.records[2] and game.train_manager.get_train_stops{ station_name = t.schedule.records[2].station }[1]
  for _, t in pairs(suyos) do for _, r in pairs(t.get_contents()) do item = (item or 0) + r.count end end
  if p then for _, c in pairs(s.find_entities_filtered{ type = "container", force = f, position = p.position, radius = 30 }) do if c.get_inventory(defines.inventory.chest).get_bar() == 5 then espera = espera + c.get_item_count() end end end
  return { estado = e, trenes = n, ajenas = ajenas, lleva = item or 0, fuel = fuel, poco = poco, reserva = (function() local n = 0 for _, e in pairs(M.carbon(s, d.parada)) do n = n + e.get_item_count() end return n end)(), roto = roto, descargado = espera }
end
function M.locomotoras(s, xy) local a, l = parada(s, xy), {}; for _, t in pairs(a and a.get_train_stop_trains() or {}) do for _, c in pairs(t.carriages) do if c.type == "locomotive" then l[#l + 1] = c end end end return l end
function M.quitar(s, d, b)
  local a, n = parada(s, d.parada), 0; if not a then return { n = 0 } end
  local trenes = {}; if d.solo then trenes = a.get_train_stop_trains() else _, _, _, trenes = red(s, a) end
  for _, t in pairs(trenes) do for _, c in pairs(t.carriages) do n = n + 1; if not c.mine{ inventory = b, force = true, raise_destroyed = true } then c.destroy{ raise_destroy = true } end end end
  return { n = n }
end
return M
