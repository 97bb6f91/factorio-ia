-- Trenes: poner, revisar y quitar una línea que tiene un solo tren en una vía propia.
local M = {}
local VIAS = { ["straight-rail"] = 1, ["half-diagonal-rail"] = 1, ["curved-rail-a"] = 1, ["curved-rail-b"] = 1 }
local function parada(s, xy) return s.find_entities_filtered{ position = xy, radius = 0.5, type = "train-stop" }[1] end

-- Recorre toda la vía unida a una parada. Devuelve las piezas, cuántas hay, cuántas de otras vías se cruzan y los trenes que hay encima.
local function red(s, p)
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
  for _, r in pairs(vistas) do for _, k in pairs(r.get_rail_segment_overlaps()) do if not vistas[k.unit_number] then ajenas = ajenas + 1 end end end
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

function M.poner(s, f, d, materiales, cobra)
  for _, c in pairs(d.limpia) do for _, a in pairs(s.find_entities_filtered{ area = { { c[1] - .6, c[2] - .6 }, { c[1] + 1.6, c[2] + 1.6 } }, type = { "tree", "simple-entity" } }) do a.destroy() end end
  local a, b = parada(s, d.carga.xy), parada(s, d.descarga.xy)
  if not (a and b and a.connected_rail and b.connected_rail) then return { ok = false, mal = "a station is not joined to the track" } end
  a.backer_name = d.carga.nombre; b.backer_name = d.descarga.nombre
  local vistas, n, ajenas, otros = red(s, a)
  if not vistas[b.connected_rail.unit_number] then return { ok = false, mal = "the track is not continuous between the two stations" } end
  if n ~= d.railes then return { ok = false, mal = "the track is joined to another one" } end
  if ajenas > 0 then return { ok = false, mal = "the track crosses another one" } end
  if next(otros) then return { ok = false, mal = "there is already a train on it" } end
  local t
  for _, c in ipairs(d.coches) do
    local e = s.create_entity{ name = c[1], position = { c[2], c[3] }, direction = c[4], force = f, raise_built = true }
    if not e then return { ok = false, mal = "the train does not fit in the station" } end
    t = e.train
  end
  if #t.carriages ~= #d.coches then return { ok = false, mal = "the wagons did not join" } end
  local hay, puesto = materiales(s, f)[d.fuel] or 0, 0
  for _, e in pairs(t.carriages) do if e.type == "locomotive" then puesto = puesto + e.insert{ name = d.fuel, count = math.min(150, math.floor(hay / 2)) } end end
  cobra(s, f, { [d.fuel] = puesto })
  for _, c in pairs(d.cofres) do local e = s.find_entities_filtered{ position = c, radius = .3, type = "container" }[1]; if e then e.get_inventory(defines.inventory.chest).set_bar(5) end end      -- pocos huecos: el material llega antes y no se queda guardado
  t.schedule = { current = 1, records = {
    { station = a.backer_name, wait_conditions = { { type = "full", compare_type = "or" }, { type = "time", compare_type = "or", ticks = 3600 }, { type = "item_count", compare_type = "and", condition = { comparator = ">", first_signal = { type = "item", name = d.item }, constant = 0 } } } },
    { station = b.backer_name, wait_conditions = { { type = "empty", compare_type = "or" } } } } }
  t.manual_mode = false
  local hueco = 0; for _, w in pairs(t.cargo_wagons) do hueco = #w.get_inventory(defines.inventory.cargo_wagon) end
  return { ok = true, fuel = puesto, pila = prototypes.item[d.item].stack_size, huecos = hueco }
end

function M.revisa(s, f, d)
  local a = parada(s, d.parada); if not a then return { mal = "its loading station is gone" } end
  local _, _, ajenas, trenes = red(s, a); local n, t = 0, nil; for _, x in pairs(trenes) do n = n + 1 end
  for _, x in pairs(a.get_train_stop_trains()) do t = x end
  if not t then return { mal = "its train is gone" } end
  if n > 1 or ajenas > 0 then t.manual_mode = true end
  local e; for k, v in pairs(defines.train_state) do if v == t.state then e = k end end
  local fuel, poco = 0, false
  for _, l in pairs(t.carriages) do if l.type == "locomotive" then local c = l.get_fuel_inventory().get_item_count(); fuel = fuel + c; if c < 8 then poco = true end end end
  local item, espera = nil, 0; local p = t.schedule and t.schedule.records[2] and game.train_manager.get_train_stops{ station_name = t.schedule.records[2].station }[1]
  for _, r in pairs(t.get_contents()) do item = (item or 0) + r.count end
  if p then for _, c in pairs(s.find_entities_filtered{ type = "container", force = f, position = p.position, radius = 30 }) do if c.get_inventory(defines.inventory.chest).get_bar() == 5 then espera = espera + c.get_item_count() end end end
  return { estado = e, trenes = n, ajenas = ajenas, lleva = item or 0, fuel = fuel, poco = poco, descargado = espera }
end
function M.locomotoras(s, xy) local a, l = parada(s, xy), {}; for _, t in pairs(a and a.get_train_stop_trains() or {}) do for _, c in pairs(t.carriages) do if c.type == "locomotive" then l[#l + 1] = c end end end return l end
function M.quitar(s, d, b)
  local a, n = parada(s, d.parada), 0; if not a then return { n = 0 } end
  local _, _, _, trenes = red(s, a)
  for _, t in pairs(trenes) do for _, c in pairs(t.carriages) do n = n + 1; if not c.mine{ inventory = b, force = true, raise_destroyed = true } then c.destroy{ raise_destroy = true } end end end
  return { n = n }
end
return M
