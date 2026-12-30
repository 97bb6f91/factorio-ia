-- Trenes: poner, revisar y quitar una línea que tiene un solo tren en una vía propia.
local M = {}
local VIAS = { ["straight-rail"] = 1, ["half-diagonal-rail"] = 1, ["curved-rail-a"] = 1, ["curved-rail-b"] = 1 }
local COCHES = { "locomotive", "cargo-wagon", "fluid-wagon", "artillery-wagon" }
local function parada(s, xy) return s.find_entities_filtered{ position = xy, radius = 0.5, type = "train-stop" }[1] end

local function nombre_linea(t)
  local h = t and t.valid and t.schedule; local a, b = h and h.records[1], h and h.records[2]
  local p = a and a.station and a.station:match("^(F%d+ .+) load$")
  return p and b and b.station == p .. " unload" and p:match("^F%d+") or nil
end
local function apunta_coches(n, trenes)
  storage.coches_linea = storage.coches_linea or {}; local l = {}; storage.coches_linea[n] = l
  for _, t in pairs(trenes) do for _, e in pairs(t.carriages) do l[#l + 1] = e end end
end
-- Un tren antiguo puede partirse en varios, incluso dejando un trozo sin horario.
function M.apunta_tren(e)
  local n = nombre_linea(e.train)
  if n and not (storage.coches_linea or {})[n] then
    local l = {}; for _, t in pairs(game.train_manager.get_trains{ surface = e.surface, force = e.force }) do if nombre_linea(t) == n then l[#l + 1] = t end end
    apunta_coches(n, l)
  end
end
local function busca_coches(s, f, lineas)
  local grupos, coches, hay_antiguas = {}, {}, false
  for n in pairs(lineas) do
    local l = (storage.coches_linea or {})[n]; grupos[n], coches[n] = {}, {}
    if not l then hay_antiguas = true end
    for _, e in pairs(l or {}) do if e.valid and e.surface == s and e.force == f then
      coches[n][e.unit_number] = true; local t = e.train; if t then grupos[n][t.id] = t end
    end end
  end
  if hay_antiguas then for _, t in pairs(game.train_manager.get_trains{ surface = s, force = f }) do
    local n = nombre_linea(t)
    if grupos[n] and not (storage.coches_linea or {})[n] then
      grupos[n][t.id] = t; for _, e in pairs(t.carriages) do coches[n][e.unit_number] = true end
    end
  end end
  return grupos, coches
end
local function faltan_coches(d, suyos, coches)
  local bien, restos, n, l, w, ajeno = {}, {}, 0, 0, 0, false
  for k, t in pairs(suyos) do
    local ll, ww, otro = 0, 0, false
    for _, e in pairs(t.carriages) do
      if coches and not coches[e.unit_number] then otro = true
      elseif e.name == "locomotive" then ll = ll + 1
      elseif e.name == d.vagon then ww = ww + 1 end
    end
    if not otro and ll == 2 and ww == d.vagones and #t.carriages == ll + ww then bien[k] = t; n = n + 1
    else restos[k] = t; l = l + ll; w = w + ww; ajeno = ajeno or otro or #t.carriages ~= ll + ww end
  end
  n = d.cantidad - n
  local q = {}; if 2 * n > l then q.locomotive = 2 * n - l end; if d.vagones * n > w then q[d.vagon] = d.vagones * n - w end
  return n, q, bien, restos, ajeno or l > 2 * n or w > d.vagones * n
end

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
local function cuadra(s, vistas, n, ajenas, trenes, d, previstos)
  local t = 0; for _ in pairs(trenes) do t = t + 1 end
  local se, sueltos = semaforos(s, vistas)
  if n ~= d.railes then return n .. " pieces of track instead of " .. d.railes end
  if ajenas > 0 then return "another track crosses it" end
  if se ~= d.semaforos or sueltos > 0 then return se .. " working signals instead of " .. d.semaforos end
  for _, c in pairs(d.cadenas or {}) do if s.count_entities_filtered{ name = "rail-chain-signal", position = c, radius = .3, limit = 1 } == 0 then return "the chain signal at " .. c[1] .. "," .. c[2] .. " is gone or is now a normal one" end end
  local nt = previstos or d.trenes
  if t ~= nt then return t .. " trains instead of " .. nt end
  return ""
end

local function horario(d, a, b, i)
  local viaje = { type = "fuel_item_count_all", compare_type = "and", condition = { comparator = ">=", first_signal = { type = "item", name = d.fuel }, constant = (d.fuel == "coal" or d.fuel == "wood") and 10 or 2 } }      -- sin combustible para el viaje no se sale
  local fluido = d.fluido or d.vagon == "fluid-wagon"
  local algo = { type = fluido and "fluid_count" or "item_count", compare_type = "and", condition = { comparator = ">", first_signal = { type = fluido and "fluid" or "item", name = d.item }, constant = 0 } }
  return { current = i, records = {
    { station = a.backer_name, wait_conditions = { { type = "full", compare_type = "or" }, viaje, { type = "time", compare_type = "or", ticks = 3600 }, algo, viaje } },
    { station = b.backer_name, wait_conditions = { { type = "empty", compare_type = "or" } } } } }
end

local function coloca_coches(s, f, lista, hechos)
  local t
  for _, c in ipairs(lista) do
    local e = s.create_entity{ name = c[1], position = { c[2], c[3] }, direction = c[4], force = f, raise_built = true }
    if not e then return nil, "the train does not fit in the station" end
    hechos[#hechos + 1] = e; t = e.train
  end
  if not t or #t.carriages ~= #lista then return nil, "the wagons did not join" end
  for j = #hechos - #lista + 1, #hechos do if hechos[j].train ~= t then return nil, "the wagons did not join" end end
  return t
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
    local t, mal = coloca_coches(s, f, l, hechos); if not t then return falla(mal) end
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
  if d.red then a.trains_limit = 2; b.trains_limit = 2 end
  for _, c in pairs(d.cofres) do local e = s.find_entities_filtered{ position = c, radius = .3, type = "container" }[1]; if e then e.get_inventory(defines.inventory.chest).set_bar(5) end end      -- pocos huecos: el material llega antes y no se queda guardado
  for i, t in ipairs(trenes) do t.schedule = horario(d, a, b, i); t.manual_mode = false end
  local nombre = nombre_linea(trenes[1]); if nombre then apunta_coches(nombre, trenes) end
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

local function plan_reparar(s, f, d, R, n, grupos, coches)
  local cantidad, faltan, bien, restos, ajeno = faltan_coches(d, grupos[n], coches[n])
  if cantidad <= 0 then return end
  local function mal(m) return { mal = "its train cannot be put back: " .. m } end
  if ajeno then return mal("its remaining carriages are mixed with another train; uncouple those carriages and use repair again") end
  local a, b = parada(s, d.parada), d.descarga and parada(s, d.descarga)
  if not (a and b and a.force == f and b.force == f and a.connected_rail and b.connected_rail) then return mal("a station is missing or disconnected; restore both stops and their track, then use repair again") end
  local titulo = n .. " " .. d.item
  if a.backer_name ~= titulo .. " load" or b.backer_name ~= titulo .. " unload" then return mal("a station was renamed; restore the line's load and unload station names, then use repair again") end
  if (a.direction ~= 4 and a.direction ~= 12) or (b.direction ~= 4 and b.direction ~= 12) then return mal("a station faces the wrong way; restore the original stop orientation, then use repair again") end
  local vistas, piezas, cruces, en_via = red(s, a, R and R.cortes)
  local roto, previstos, total = "", {}, 0
  for _, nombre in ipairs(R and R.nombres or { n }) do
    for k, t in pairs(grupos[nombre]) do
      if not en_via[k] then return mal("one of the line's or network's trains is off its track; return it to the track and use repair again") end
      for _, e in pairs(t.carriages) do if not coches[nombre][e.unit_number] then
        return mal("a network train is coupled to another line's or the player's carriage; uncouple it and use repair again")
      end end
      if not previstos[k] then previstos[k] = true; total = total + 1 end
    end
  end
  for k in pairs(en_via) do if not previstos[k] then return mal("another train is on the track; move it away and use repair again") end end
  if not vistas[b.connected_rail.unit_number] then roto = "the track is not continuous between the two stations"
  elseif R then
    -- Solo se descuentan trenes ausentes o partidos de líneas conocidas. Las vías y señales se comprueban igual que al construir.
    roto = cuadra(s, vistas, piezas, cruces, en_via, R, total)
  elseif piezas ~= d.railes then roto = piezas .. " pieces of track instead of " .. d.railes
  elseif cruces > 0 then roto = "the track crosses another one" end
  if roto ~= "" then return mal(roto .. "; restore the original track and signals, then use repair again") end
  for _, t in pairs(restos) do if #t.passengers > 0 then return mal("someone is riding in its remaining carriages; have them get off and use repair again") end end
  -- Un tren que sigue entero puede estar parado en una de las dos: vale la que quede libre.
  local quita_antes, plazas, ocupada = false, {}, nil
  for i, p in ipairs{ a, b } do if #plazas < cantidad then
    local libre, resto = true, false
    local x, y = p.position.x, p.position.y; local sgn = p.direction == 12 and 1 or -1
    local x2, yy = x + sgn * 32, y + sgn * 2
    for _, e in pairs(s.find_entities_filtered{ type = COCHES, area = { { math.min(x, x2) - 2, yy - 1 }, { math.max(x, x2) + 2, yy + 1 } } }) do
      if e.train and restos[e.train.id] then resto = true else libre = false end
    end
    if libre then plazas[#plazas + 1] = i; quita_antes = quita_antes or resto else ocupada = ocupada or (i == 1 and "the loading" or "the unloading") end
  end end
  if #plazas < cantidad then return mal((ocupada or "a") .. " station is occupied; clear it and use repair again") end
  return { cantidad = cantidad, faltan = faltan, plazas = plazas, dirs = { a.direction, b.direction } }, a, b, vistas, bien, restos, quita_antes
end

function M.repara(s, f, d, bolsa)
  local grupos, coches = busca_coches(s, f, d.lineas)
  if not d.nombre then
    local r = {}
    for n, l in pairs(d.lineas) do r[n] = plan_reparar(s, f, l, l.red and d.redes[l.red], n, grupos, coches) end
    return r
  end
  local n = d.nombre; local l = d.lineas[n]
  local R = l.red and d.redes[l.red]
  local p, a, b, vistas, bien, restos, quita_antes = plan_reparar(s, f, l, R, n, grupos, coches)
  if not p then return { mal = "its train no longer needs those parts; use repair again if needed" } end
  if p.mal then return p end
  if p.cantidad ~= d.cantidad or p.dirs[1] ~= d.dirs[1] or p.dirs[2] ~= d.dirs[2] or p.faltan.locomotive ~= d.faltan.locomotive or p.faltan[l.vagon] ~= d.faltan[l.vagon] then
    return { mal = "its train or stations changed while crafting; use repair again" }
  end
  local viejos, puestos, nuevos, liquido, recuperados = {}, {}, {}, false, {}
  for _, t in pairs(restos) do for _, e in pairs(t.carriages) do viejos[#viejos + 1] = e end end
  local copia
  if #viejos > 0 then
    copia = game.create_inventory(#bolsa)
    for i = 1, #bolsa do if bolsa[i].valid_for_read then copia[i].set_stack(bolsa[i]) end end
    for _, e in pairs(viejos) do
      local v = e.type == "locomotive" and e.get_fuel_inventory() or e.type == "cargo-wagon" and e.get_inventory(defines.inventory.cargo_wagon)
      if v then for i = 1, #v do local st = v[i]; if st.valid_for_read and copia.insert(st) < st.count then
        copia.destroy(); return { mal = "its train's fuel or cargo will not fit in the bag; make room and use repair again" }
      end end end
      local fluido = e.type == "fluid-wagon" and e.get_fluid(1); if fluido and fluido.amount > 0 then liquido = true end
      recuperados[e.name] = (recuperados[e.name] or 0) + 1
    end
    for i, k in pairs(recuperados) do if copia.insert{ name = i, count = k } < k then
      copia.destroy(); return { mal = "its train's remaining carriages will not fit in the bag; make room and use repair again" }
    end end
  end
  local function guarda_carga()
    if copia then
      for i = 1, #bolsa do if copia[i].valid_for_read then bolsa[i].set_stack(copia[i]) else bolsa[i].clear() end end
      copia.destroy()
    end
  end
  local function falla(mal)
    for _, e in pairs(puestos) do if e.valid then e.destroy{ raise_destroy = true } end end
    if quita_antes then guarda_carga() elseif copia then copia.destroy() end
    return { mal = mal .. "; clear the station and use repair again" .. (quita_antes and liquido and ". Fluid in its remaining wagons was lost" or "") }
  end
  if quita_antes then for _, e in pairs(viejos) do e.destroy{ raise_destroy = true } end end
  for i = 1, p.cantidad do
    local t, mal = coloca_coches(s, f, d.coches[p.plazas[i]], puestos); if not t then return falla(mal) end; nuevos[i] = t
  end
  if not quita_antes then for _, e in pairs(viejos) do e.destroy{ raise_destroy = true } end end
  if copia then for i, k in pairs(recuperados) do copia.remove{ name = i, count = k } end end
  guarda_carga()
  for i, t in ipairs(nuevos) do
    for _, e in pairs(t.carriages) do if e.type == "locomotive" then e.insert{ name = l.fuel, count = d.fuel / 2 / p.cantidad } end end
    t.schedule = horario(l, a, b, p.plazas[i]); t.manual_mode = false; bien[t.id] = t
  end
  apunta_coches(n, bien); vigila(vistas, bien)
  if R then M.revisa(s, f, { parada = l.parada, nombre = n, red = R, item = l.item, fuel = l.fuel, cantidad = l.cantidad, vagon = l.vagon, vagones = l.vagones, cofres = {} }) end
  return { ok = true, fluido = liquido }
end

function M.revisa(s, f, d)
  local a, R, vistas, piezas, ajenas, en_via = parada(s, d.parada), d.red, {}, 0, 0, {}
  local suyos = de_lineas(s, { d.parada }, d.nombre and { d.nombre }); local todos = R and de_lineas(s, R.paradas, R.nombres) or de_lineas(s, { d.parada }, d.nombre and { d.nombre })
  local faltan
  if d.nombre and d.cantidad then
    local coches
    -- Sin registro de coches, el estado conserva la búsqueda de trenes por parada u horario.
    if (storage.coches_linea or {})[d.nombre] then
      local grupos, piezas = busca_coches(s, f, { [d.nombre] = d }); suyos, coches = grupos[d.nombre], piezas[d.nombre]
    end
    faltan = faltan_coches(d, suyos, coches)
    for k, x in pairs(suyos) do todos[k] = x end
  end
  if a then vistas, piezas, ajenas, en_via = red(s, a, R and R.cortes) end
  local n, t, roto = 0, nil, ""; for k, x in pairs(en_via) do n = n + 1; todos[k] = x end; for _, x in pairs(suyos) do t = x end
  if not a then roto = "a loading station is gone" elseif R then roto = cuadra(s, vistas, piezas, ajenas, en_via, R) elseif n > 1 or ajenas > 0 then roto = "another train or another track was joined to it" end
  -- se paran si algo no cuadra, también los que hayan quedado en un trozo de vía suelto, y siguen solos cuando vuelve a cuadrar
  local q = storage.parados or {}; storage.parados = q
  for k, x in pairs(todos) do if roto ~= "" then frena(x) elseif q[k] then q[k] = nil; x.manual_mode = false end end
  if roto == "" then vigila(vistas, todos) end
  if not a then return { mal = "its loading station is gone" .. (faltan and faltan > 0 and "; use repair" or ""), roto = roto } end
  if not t or faltan and faltan > 0 then return { mal = (t and "its train is incomplete" or "its train is gone") .. (R and roto ~= "" and " (" .. roto .. "), so the program stopped the other trains of the network" or "") .. "; use repair", roto = roto } end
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
  local cf = prototypes.item[d.fuel or "coal"]; local cabe = 0; for _, e in pairs(cofres) do cabe = cabe + e.get_inventory(defines.inventory.chest).get_insertable_count(cf.name) end
  local ip = not d.tanques and d.item and prototypes.item[d.item]
  return { tick = game.tick, unidades = (ef + er) / cf.fuel_value, cabe = cabe, estado = e, trenes = n, ajenas = ajenas, lleva = lleva, otros = otros, fuel = fuel, cap = cap, poco = poco, seca = seca, bajo = ef + er < 160e6 * locos, min = min_c, reserva = reserva, res_min = res_min or 0, roto = roto, descargado = espera, pila = ip and ip.stack_size or 50 }
end
function M.locomotoras(s, xy) local a, l = parada(s, xy), {}; for _, t in pairs(a and a.get_train_stop_trains() or {}) do for _, c in pairs(t.carriages) do if c.type == "locomotive" then l[#l + 1] = c end end end return l end
-- Quita solo los trenes de esa línea. mira: si hay otro en su vía no se toca nada, porque se quedaría sin ella.
function M.quitar(s, d, b)
  local a, n, l = parada(s, d.parada), 0, de_lineas(s, { d.parada }, d.nombre and { d.nombre })
  if a and d.mira then local _, _, _, en_via = red(s, a); for k in pairs(en_via) do if not l[k] then return { n = 0, ajeno = true } end end end
  for _, t in pairs(l) do for _, c in pairs(t.carriages) do n = n + 1; if not c.mine{ inventory = b, force = true, raise_destroyed = true } then c.destroy{ raise_destroy = true } end end end
  if d.nombre and storage.coches_linea then storage.coches_linea[d.nombre] = nil end
  return { n = n }
end
return M
