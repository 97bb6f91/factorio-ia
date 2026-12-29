-- Trenes: poner, revisar y quitar una línea que tiene un solo tren en una vía propia.
local M = {}
local VIAS = { ["straight-rail"] = 1, ["half-diagonal-rail"] = 1, ["curved-rail-a"] = 1, ["curved-rail-b"] = 1 }
local function parada(s, xy) return s.find_entities_filtered{ position = xy, radius = 0.5, type = "train-stop" }[1] end

-- Los trenes de unas líneas, estén donde estén: los que paran en sus estaciones o las llevan en el horario, aunque la vía o la estación ya no existan.
local function de_lineas(s, paradas, nombres)
  local l = {}
  for _, xy in pairs(paradas or {}) do local a = parada(s, xy); for _, t in pairs(a and a.get_train_stop_trains() or {}) do l[t.id] = t end end
  if nombres and #nombres > 0 then for _, t in pairs(game.train_manager.get_trains{ surface = s }) do for _, r in pairs(t.schedule and t.schedule.records or {}) do for _, p in pairs(nombres) do
    if r.station and r.station:sub(1, #p + 1) == p .. " " then l[t.id] = t end end end end end
  return l
end
-- Para un tren en el acto y recuerda que fue cosa nuestra, para que siga cuando todo vuelva a cuadrar.
local function frena(t) storage.parados = storage.parados or {}; if not t.manual_mode then storage.parados[t.id] = true; t.manual_mode = true; t.speed = 0 end end
-- Las vías y semáforos de nuestras líneas: si se pierde uno, se frena en ese mismo instante, sin esperar a la próxima revisión.
local function vigila(vistas, trenes)
  storage.vias = storage.vias or {}; storage.nuestros = storage.nuestros or {}
  for k, r in pairs(vistas) do storage.vias[k] = true; for _, d in pairs(defines.rail_direction) do for _, e in pairs{ r.get_rail_segment_signal(d, true), r.get_rail_segment_signal(d, false) } do if e then storage.vias[e.unit_number] = true end end end end
  for k in pairs(trenes) do storage.nuestros[k] = true end
end
function M.perdida(e)
  if not (e.unit_number and (storage.vias or {})[e.unit_number]) then return end
  storage.vias[e.unit_number] = nil
  for _, t in pairs(game.train_manager.get_trains{ surface = e.surface }) do if storage.nuestros[t.id] then frena(t) end end
end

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
  for _, c in pairs(d.cadenas or {}) do if s.count_entities_filtered{ name = "rail-chain-signal", position = c, radius = .3, limit = 1 } == 0 then return "the chain signal at " .. c[1] .. "," .. c[2] .. " is gone or is now a normal one" end end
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
  for _, e in pairs(M.carbon(s, d.carga.xy, d.carbon)) do local k = math.min(600, math.floor(hay / 4), hay - echa); if k > 0 then echa = echa + e.insert{ name = d.fuel, count = k } end end
  if echa > 0 then cobra(s, f, { [d.fuel] = echa }); puesto = puesto + echa end
  local viaje = { type = "fuel_item_count_all", compare_type = "and", condition = { comparator = ">=", first_signal = { type = "item", name = d.fuel }, constant = (d.fuel == "coal" or d.fuel == "wood") and 10 or 2 } }      -- sin combustible para el viaje no se sale
  if d.red then a.trains_limit = 2; b.trains_limit = 2 end
  for _, c in pairs(d.cofres) do local e = s.find_entities_filtered{ position = c, radius = .3, type = "container" }[1]; if e then e.get_inventory(defines.inventory.chest).set_bar(5) end end      -- pocos huecos: el material llega antes y no se queda guardado
  local algo = { type = d.fluido and "fluid_count" or "item_count", compare_type = "and", condition = { comparator = ">", first_signal = { type = d.fluido and "fluid" or "item", name = d.item }, constant = 0 } }
  for i, t in ipairs(trenes) do t.schedule = { current = i, records = {
    { station = a.backer_name, wait_conditions = { { type = "full", compare_type = "or" }, viaje, { type = "time", compare_type = "or", ticks = 3600 }, algo, viaje } },
    { station = b.backer_name, wait_conditions = { { type = "empty", compare_type = "or" } } } } }
  t.manual_mode = false end
  local ids = {}; for _, t in pairs(trenes) do ids[t.id] = t end; vigila(vistas, ids)
  if d.fluido then return { ok = true, fuel = puesto } end
  local hueco = 0; for _, w in pairs(trenes[1].cargo_wagons) do hueco = #w.get_inventory(defines.inventory.cargo_wagon) end
  return { ok = true, fuel = puesto, pila = prototypes.item[d.item].stack_size, huecos = hueco }
end

-- Los semáforos que dan paso a unos raíles: donde dos vías se atraviesan tienen que ser de cadena. Devuelve los normales y los puntos sin ninguno.
-- El juego solo da el semáforo de salida de un tramo; el de entrada está pegado a su otro extremo.
function M.semaforos_antes(s, f, d)
  local l, visto, faltan = {}, {}, {}
  -- el de la vía vecina también queda cerca, pero no protege esta: tiene que estar en este raíl o en el que lo sigue
  local function suyo(e, r)
    for _, k in pairs(e.get_connected_rails()) do
      if k == r then return true end
      for _, a in pairs(defines.rail_direction) do for _, c in pairs(defines.rail_connection_direction) do if c ~= defines.rail_connection_direction.none and k.get_connected_rail{ rail_direction = a, rail_connection_direction = c } == r then return true end end end
    end
    return false
  end
  for _, p in pairs(d.puntos) do for _, r in pairs(s.find_entities_filtered{ name = "straight-rail", position = p, radius = .3 }) do
    local salida, hay = {}, false
    for _, k in pairs(defines.rail_direction) do local e = r.get_rail_segment_signal(k, false); if e then salida[e.unit_number] = true end end
    for _, k in pairs(defines.rail_direction) do
      local fin = r.get_rail_segment_end(k)
      for _, e in pairs(s.find_entities_filtered{ type = { "rail-signal", "rail-chain-signal" }, position = fin.position, radius = 3.5 }) do if not salida[e.unit_number] and suyo(e, fin) then
        hay = true; if e.name == "rail-signal" and not visto[e.unit_number] then visto[e.unit_number] = true; l[#l + 1] = { e.position.x, e.position.y, e.direction } end
      end end
    end
    if not hay then faltan[#faltan + 1] = { r.position.x, r.position.y } end
  end end
  return { s = l, faltan = faltan }
end
function M.cambia_semaforos(s, f, d, b, cobra)
  local hechas = {}
  for _, q in pairs(d.s) do
    local e = s.find_entities_filtered{ type = { "rail-signal", "rail-chain-signal" }, position = { q[1], q[2] }, radius = .3 }[1]
    if e and e.name ~= d.nombre then
      local era = e.name; e.mine{ inventory = b, force = true }
      if s.create_entity{ name = d.nombre, position = { q[1], q[2] }, direction = q[3], force = f } then hechas[#hechas + 1] = q
      elseif s.create_entity{ name = era, position = { q[1], q[2] }, direction = q[3], force = f } then b.remove{ name = era, count = 1 } end      -- mejor el de antes que ninguno
    end
  end
  if d.paga and #hechas > 0 then cobra(s, f, { [d.nombre] = #hechas }) end
  return { hechas = hechas }
end

-- Los cofres de combustible de una estación. No cuentan como almacén: lo que hay dentro es de las locomotoras.
function M.es_carbon(e) return (storage.carbon or {})[e.unit_number] == true end
-- lista: los dos de esa estación. Las líneas antiguas no la tienen apuntada: valen los dos más cercanos, nunca los de la vecina.
function M.carbon(s, xy, lista)
  local l = {}
  if lista and #lista > 0 then for _, c in pairs(lista) do for _, e in pairs(s.find_entities_filtered{ position = c, radius = .3, type = "container" }) do if M.es_carbon(e) then l[#l + 1] = e end end end return l end
  for _, e in pairs(s.find_entities_filtered{ position = xy, radius = 34, type = "container" }) do if M.es_carbon(e) then l[#l + 1] = e end end
  local function lejos(e) return (e.position.x - xy[1]) ^ 2 + (e.position.y - xy[2]) ^ 2 end
  table.sort(l, function(a, b) return lejos(a) < lejos(b) end); return { l[1], l[2] }
end
-- Los trenes esperan a tener combustible del que se les echa: si se cambia de uno a otro, su horario también.
function M.combustible(s, d, item)
  for _, t in pairs(de_lineas(s, { d.parada }, d.nombre and { d.nombre })) do
    local h, otro = t.schedule, false
    for _, r in pairs(h and h.records or {}) do for _, w in pairs(r.wait_conditions or {}) do if w.type == "fuel_item_count_all" and w.condition.first_signal.name ~= item then
      otro = true; w.condition.first_signal = { type = "item", name = item }; w.condition.constant = (item == "coal" or item == "wood") and 10 or 2 end end end
    if otro then t.schedule = h end
  end
end
function M.revisa(s, f, d)
  local a, R, vistas, piezas, ajenas, en_via = parada(s, d.parada), d.red, {}, 0, 0, {}
  local suyos = de_lineas(s, { d.parada }, d.nombre and { d.nombre }); local todos = R and de_lineas(s, R.paradas, R.nombres) or de_lineas(s, { d.parada }, d.nombre and { d.nombre })
  if a then vistas, piezas, ajenas, en_via = red(s, a, R and R.cortes) end
  local n, t, roto = 0, nil, ""; for k, x in pairs(en_via) do n = n + 1; todos[k] = x end; for _, x in pairs(suyos) do t = x end
  if not a then roto = "a loading station is gone" elseif R then roto = cuadra(s, vistas, piezas, ajenas, en_via, R) elseif n > 1 or ajenas > 0 then roto = "another train or another track was joined to it" end
  -- se paran si algo no cuadra, también los que hayan quedado en un trozo de vía suelto, y siguen solos cuando vuelve a cuadrar
  local q = storage.parados or {}; storage.parados = q
  for k, x in pairs(todos) do if roto ~= "" then frena(x) elseif q[k] then q[k] = nil; x.manual_mode = false end end
  if roto == "" then vigila(vistas, todos) end
  if not a then return { mal = "its loading station is gone" } end
  if not t then return { mal = "its train is gone" .. (R and roto ~= "" and " (" .. roto .. "), so the program stopped the other trains of the network" or "") } end
  local e; for k, v in pairs(defines.train_state) do if v == t.state then e = k end end
  local function energia(v) local u = 0; for _, i in pairs(v.get_contents()) do local p = prototypes.item[i.name]; if p and p.fuel_value then u = u + p.fuel_value * i.count end end return u end
  local fp = prototypes.item[d.fuel or "coal"]; local pila = fp and fp.stack_size or 50; local min_c = (not d.fuel or d.fuel == "coal" or d.fuel == "wood") and 10 or 2
  local fuel, ef, cap, locos, poco, seca = 0, 0, 0, 0, false, false
  for _, t in pairs(suyos) do for _, l in pairs(t.carriages) do if l.type == "locomotive" then
    local v = l.get_fuel_inventory(); local c = v.get_item_count(); local b = l.burner and l.burner.remaining_burning_fuel or 0; local ct = v.get_contents()
    locos = locos + 1; fuel = fuel + c; ef = ef + energia(v) + b; cap = cap + #v * (ct[1] and prototypes.item[ct[1].name] and prototypes.item[ct[1].name].stack_size or pila)
    if c < min_c then poco = true end
    if c == 0 and b <= 0 then seca = true end
  end end end
  local lleva, otros, espera = 0, 0, 0
  if d.tanques then
    for _, t in pairs(suyos) do for _, w in pairs(t.fluid_wagons) do local r = w.get_fluid(1); if r then if r.name == d.item then lleva = lleva + r.amount else otros = otros + r.amount end end end end
    for _, p in pairs(d.tanques) do local c = s.find_entity("storage-tank", p); if c then espera = espera + c.get_fluid_count(d.item) end end
    lleva, otros, espera = math.floor(lleva), math.floor(otros), math.floor(espera)
  elseif d.cofres then for _, p in pairs(d.cofres) do for _, c in pairs(s.find_entities_filtered{ type = "container", force = f, position = p, radius = .3 }) do espera = espera + c.get_item_count(d.item) end end
  else
    local p = t.schedule and t.schedule.records[2] and game.train_manager.get_train_stops{ station_name = t.schedule.records[2].station }[1]
    if p then for _, c in pairs(s.find_entities_filtered{ type = "container", force = f, position = p.position, radius = 30 }) do if c.get_inventory(defines.inventory.chest).get_bar() == 5 then espera = espera + c.get_item_count() end end end
  end
  if not d.tanques then for _, t in pairs(suyos) do for _, r in pairs(t.get_contents()) do if not d.item or r.name == d.item then lleva = lleva + r.count else otros = otros + r.count end end end end
  local cofres = M.carbon(s, d.parada, d.carbon); local reserva, er, res_min = 0, 0, nil
  for _, e in pairs(cofres) do local c = e.get_item_count(); reserva = reserva + c; er = er + energia(e.get_inventory(defines.inventory.chest)); res_min = res_min and math.min(res_min, c) or c end
  if #cofres < 2 then res_min = 0 end
  local ip = not d.tanques and d.item and prototypes.item[d.item]
  return { estado = e, trenes = n, ajenas = ajenas, lleva = lleva, otros = otros, fuel = fuel, cap = cap, poco = poco, seca = seca, bajo = ef + er < 160e6 * locos, min = min_c, reserva = reserva, res_min = res_min or 0, roto = roto, descargado = espera, pila = ip and ip.stack_size or 50 }
end
function M.locomotoras(s, xy) local a, l = parada(s, xy), {}; for _, t in pairs(a and a.get_train_stop_trains() or {}) do for _, c in pairs(t.carriages) do if c.type == "locomotive" then l[#l + 1] = c end end end return l end
-- Quita solo los trenes de esa línea. mira: si hay otro en su vía no se toca nada, porque se quedaría sin ella.
function M.quitar(s, d, b)
  local a, n, l = parada(s, d.parada), 0, de_lineas(s, { d.parada }, d.nombre and { d.nombre })
  if a and d.mira then local _, _, _, en_via = red(s, a); for k in pairs(en_via) do if not l[k] then return { n = 0, ajeno = true } end end end
  for _, t in pairs(l) do for _, c in pairs(t.carriages) do n = n + 1; if not c.mine{ inventory = b, force = true, raise_destroyed = true } then c.destroy{ raise_destroy = true } end end end
  return { n = n }
end
return M
