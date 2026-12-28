-- Ojos y manos del compañero IA. Todo se paga con lo que hay en la partida: cofres, inventarios y la bolsa de la IA.
local terreno = require("terreno")
local calculadora = script.active_mods["factorio-calc-ingame"] and require("calculadora")
local tren = require("tren")
local FL = math.floor

-- La bolsa hace de mochila de la IA. En un mapa sin jugadores recibe lo mismo que le daría el juego a uno al empezar.
local function bolsa()
  if not (storage.bolsa and storage.bolsa.valid) then
    storage.bolsa = game.create_inventory(400)
    if #game.players == 0 and remote.interfaces.freeplay then
      for _, f in pairs{ "get_created_items", "get_ship_items" } do
        if remote.interfaces.freeplay[f] then for n, c in pairs(remote.call("freeplay", f) or {}) do if prototypes.item[n] then storage.bolsa.insert{ name = n, count = c } end end end
      end
    end
  end
  return storage.bolsa
end

local function cofres(s, f)
  local l = {}; for _, e in pairs(s.find_entities_filtered{ force = f, type = { "container", "logistic-container" } }) do if not tren.es_carbon(e) then l[#l + 1] = e end end
  return l
end
local function lugares(s, f)
  local l = { bolsa() }
  for _, e in pairs(cofres(s, f)) do l[#l + 1] = e.get_inventory(defines.inventory.chest) end
  for _, p in pairs(f.players) do local v = p.get_main_inventory(); if v then l[#l + 1] = v end end
  -- Lo ya hecho que se acumula en una máquina se coge a mano, como haría un jugador; la máquina arranca de nuevo.
  for _, e in pairs(s.find_entities_filtered{ force = f, type = { "furnace", "assembling-machine" } }) do
    local v = e.get_output_inventory(); local i = v and not v.is_empty() and v.get_contents()[1]
    if i and (e.status == defines.entity_status.full_output or i.count >= prototypes.item[i.name].stack_size / 5) then l[#l + 1] = v end      -- acumulado: nadie lo recoge
  end
  return l
end
local function materiales(s, f)
  local o = {}
  for _, v in pairs(lugares(s, f)) do for _, i in pairs(v.get_contents()) do if i.quality == "normal" then o[i.name] = (o[i.name] or 0) + i.count end end end
  return o
end
local function cobra(s, f, q)
  local l = lugares(s, f)
  for i, n in pairs(q) do for _, v in pairs(l) do if n <= 0 then break end n = n - v.remove{ name = i, count = n } end end
  return { ok = true }
end

-- Tecnologías que se desbloquean haciendo algo: el juego no cuenta lo que hace un programa, así que se cuenta aquí.
local function cuenta(f, clase, nombre, n)
  local h = storage.hecho or {}; storage.hecho = h; local k = clase .. ":" .. nombre; h[k] = (h[k] or 0) + n
  local nuevas, otra = {}, true
  while otra do otra = false
    for _, t in pairs(f.technologies) do local d = t.prototype.research_trigger
      if d and t.enabled and not t.researched then
        local q = d.item or d.entity; if type(q) == "table" then q = q.name end
        local listo = q and (h[d.type .. ":" .. tostring(q)] or 0) >= (d.count or 1)
        for _, p in pairs(t.prerequisites) do if not p.researched then listo = false end end
        if listo then t.researched = true; nuevas[#nuevas + 1] = t.name; otra = true end
      end end
  end
  return nuevas
end

local function limpia(s, x1, y1, x2, y2) local n = 0 for _, a in pairs(s.find_entities_filtered{ area = { { x1, y1 }, { x2, y2 } }, type = { "tree", "simple-entity" } }) do a.destroy() n = n + 1 end return n end

-- Fantasmas de lo destruido. Al poner algo encima, o al quitar esa construcción, sobran.
local function sin_fantasma(s, f, n, x, y, w, h)
  for _, g in pairs(s.find_entities_filtered{ type = "entity-ghost", force = f, area = { { x - (w or .3), y - (h or .3) }, { x + (w or .3), y + (h or .3) } } }) do if w or g.ghost_name == n then g.destroy() end end
end

local function pon_fantasma(s, q)
  local g = s.create_entity{ name = "entity-ghost", inner_name = q.name, position = { q.x, q.y }, direction = q.dir, force = "player", type = q.boca }
  if not g then return end
  if q.recipe then pcall(function() g.set_recipe(q.recipe) end) end
  if q.pickup then pcall(function() g.pickup_position = { q.x + q.pickup[1], q.y + q.pickup[2] }; g.drop_position = { q.x + q.drop[1], q.y + q.drop[2] } end) end
end
-- Un fantasma nuestro estorba para volver a poner esa misma pieza: se quita antes y, si al final no se pone, vuelve.
local function repon_fantasmas(s, L) for _, q in pairs(L) do pon_fantasma(s, q) end return nil end

-- Pone piezas, o ninguna. 'quita': casillas propias que se sustituyen. 'cambia' en una pieza: divisor que ocupa el sitio de una cinta.
local function piezas(s, f, d)
  local mal, q, tapados = {}, {}, {}; local van = {}; for _, e in ipairs(d.ents) do van[e.name .. e.x .. "," .. e.y] = true end
  for _, c in pairs(storage.caidos or {}) do if van[c.name .. c.x .. "," .. c.y] and c.tipo ~= "straight-rail" then for _, g in pairs(s.find_entities_filtered{ type = "entity-ghost", force = f, position = { c.x, c.y }, radius = .3 }) do if g.ghost_name == c.name then g.destroy(); tapados[#tapados + 1] = c end end end end
  for _, c in pairs(d.quita or {}) do q[FL(c[1]) .. "," .. FL(c[2])] = true end
  for _, e in ipairs(d.ents) do
    if not prototypes.entity[e.name] then return { ok = false, mal = { "unknown entity " .. e.name } } end
    if e.recipe and not (f.recipes[e.recipe] and f.recipes[e.recipe].enabled) then return { ok = false, mal = { "recipe not researched: " .. e.recipe } } end
    if e.name ~= "train-stop" and e.name ~= "gate" and not e.name:find("signal$") and not e.cambia and not q[FL(e.x) .. "," .. FL(e.y)] and not s.can_place_entity{ name = e.name, position = { e.x, e.y }, direction = e.dir, force = f, type = e.boca, build_check_type = defines.build_check_type.manual_ghost, forced = true } then
      mal[#mal + 1] = e.name .. " " .. e.x .. "," .. e.y end
  end
  if #mal > 0 then repon_fantasmas(s, tapados) return { ok = false, mal = mal } end
  local hechas, antes = {}, {}
  local function recuerda(e) antes[#antes + 1] = { name = e.name, position = e.position, direction = e.direction, force = f, type = e.type == "underground-belt" and e.belt_to_ground_type or nil } end
  for _, c in pairs(d.quita or {}) do for _, e in pairs(s.find_entities_filtered{ position = { c[1], c[2] }, radius = 0.4, force = f }) do if e.type ~= "character" then recuerda(e); e.destroy{ raise_destroy = true } end end end
  table.sort(d.ents, function(a, b) local function o(e) return e.cambia and 2 or (e.name == "train-stop" or e.name == "gate" or e.name:find("signal$")) and 1 or 0 end return o(a) < o(b) end)
  for _, e in ipairs(d.ents) do
    local p = prototypes.entity[e.name]; local w, h = p.tile_width / 2 - .01, p.tile_height / 2 - .01
    if (e.dir or 0) % 8 == 4 then w, h = h, w end
    limpia(s, e.x - w, e.y - h, e.x + w, e.y + h)
    if p.type:find("rail") then sin_fantasma(s, f, e.name, e.x, e.y) else sin_fantasma(s, f, e.name, e.x, e.y, w, h) end
    if e.cambia then for _, b in pairs(s.find_entities_filtered{ area = { { e.x - w, e.y - h }, { e.x + w, e.y + h } }, type = "transport-belt", force = f }) do recuerda(b) end end
    local ok, x = pcall(function() return s.create_entity{ name = e.name, position = { e.x, e.y }, direction = e.dir, force = f, type = e.boca, fast_replace = e.cambia, spill = false, raise_built = true } end)
    if not ok or not x then mal[#mal + 1] = e.name .. " " .. e.x .. "," .. e.y .. " " .. tostring(x) break end
    hechas[#hechas + 1] = x
    if e.recipe then x.set_recipe(e.recipe); if (e.dir or 0) ~= 0 then x.direction = e.dir end end
    if e.tope then x.get_inventory(defines.inventory.chest).set_bar(e.tope) end
    if e.carbon then storage.carbon = storage.carbon or {}; storage.carbon[x.unit_number] = true end
    if e.pickup then x.pickup_position = { x.position.x + e.pickup[1], x.position.y + e.pickup[2] }; x.drop_position = { x.position.x + e.drop[1], x.position.y + e.drop[2] } end
  end
  if #mal > 0 then     -- se deja todo como estaba
    for _, x in pairs(hechas) do if x.valid then x.destroy{ raise_destroy = true } end end
    for _, a in pairs(antes) do s.create_entity(a) end
    repon_fantasmas(s, tapados)
    return { ok = false, mal = mal }
  end
  local n = {}; for _, x in pairs(hechas) do n[x.name] = (n[x.name] or 0) + 1 end
  local nuevas = {}; for k, c in pairs(n) do for _, t in pairs(cuenta(f, "build-entity", k, c)) do nuevas[#nuevas + 1] = t end end
  return { ok = true, puestas = #hechas, nuevas = nuevas }
end

-- Quita piezas nuestras y devuelve a la bolsa lo que valen y lo que llevaban dentro.
local function desmonta(s, f, d)
  local n, b, fuera = 0, bolsa(), {}
  for _, p in pairs(d.piezas) do
    fuera[p[1] .. p[2] .. "," .. p[3]] = true; sin_fantasma(s, f, p[1], p[2], p[3])
    local e = p[4] and s.find_entities_filtered{ name = p[1], position = { p[2], p[3] }, radius = .1, direction = p[4] }[1] or not p[4] and s.find_entity(p[1], { p[2], p[3] })      -- donde dos vías se cruzan hay dos raíles en el mismo sitio
    if e and e.force == f and e.can_be_destroyed() then
      if not e.mine{ inventory = b, force = true, raise_destroyed = true } then e.destroy{ raise_destroy = true } end
      n = n + 1
    end
  end
  for _, k in pairs{ "caidos", "inutiles" } do local l = {}; for _, q in pairs(storage[k] or {}) do if not fuera[q.name .. q.x .. "," .. q.y] then l[#l + 1] = q end end storage[k] = l end
  return { quitadas = n }
end

-- Recoger a mano: gasta el mineral o tala los árboles más cercanos a un punto.
local function recoge(s, f, d)
  local falta, seg, sitio = d.cantidad, 0, nil
  local vel = 0.5 * (1 + f.manual_mining_speed_modifier)
  local filtro = d.objeto == "wood" and { type = "tree", position = { d.x, d.y }, radius = 250 } or { type = "resource", position = { d.x, d.y }, radius = 400 }
  local l = {}
  for _, e in pairs(s.find_entities_filtered(filtro)) do
    local m = e.prototype.mineable_properties
    if (storage.explorado or f.is_chunk_charted(s, { FL(e.position.x / 32), FL(e.position.y / 32) })) and not m.required_fluid and e.prototype.resource_category ~= "basic-fluid" then
      for _, p in pairs(m.products or {}) do if p.name == d.objeto then l[#l + 1] = { e = e, n = p.amount or p.amount_max or 1, t = m.mining_time, d = (e.position.x - d.x) ^ 2 + (e.position.y - d.y) ^ 2 } end end
    end
  end
  table.sort(l, function(a, b) return a.d < b.d end)
  for _, q in ipairs(l) do
    if falta <= 0 then break end
    sitio = sitio or { x = FL(q.e.position.x), y = FL(q.e.position.y) }
    if q.e.type == "resource" then local k = math.min(falta, q.e.amount); falta = falta - k; seg = seg + k * q.t / vel; cuenta(f, "mine-entity", q.e.name, k)
      if k >= q.e.amount then q.e.deplete() else q.e.amount = q.e.amount - k end
    else falta = falta - q.n; seg = seg + q.t / vel; q.e.destroy() end
  end
  local n = d.cantidad - math.max(0, falta)
  if n > 0 then bolsa().insert{ name = d.objeto, count = n }; f.get_item_production_statistics(s).on_flow(d.objeto, n) end
  return { n = n, segundos = seg, sitio = sitio }
end

-- Lo fabricado a mano cuenta en las estadísticas y para las tecnologías.
local function apunta(s, f, q)
  local nuevas = {}
  for i, n in pairs(q) do f.get_item_production_statistics(s).on_flow(i, n); for _, t in pairs(cuenta(f, "craft-item", i, n)) do nuevas[#nuevas + 1] = t end end
  return nuevas
end

-- Fabricar a mano. El programa ya ha comprobado la receta y los materiales.
local function fabrica(s, f, d)
  cobra(s, f, d.gasta); for i, n in pairs(d.sale) do bolsa().insert{ name = i, count = n } end
  return { nuevas = apunta(s, f, d.cuenta) }
end

-- ¿Sirve de algo volver a ponerlo? Un minero o un extractor sin nada debajo que sacar, no.
local function sirve(s, q)
  if q.tipo ~= "mining-drill" then return true end
  local p = prototypes.entity[q.name]; local r = p.get_mining_drill_radius(q.calidad) or 1
  for _, m in pairs(s.find_entities_filtered{ type = "resource", area = { { q.x - r, q.y - r }, { q.x + r, q.y + r } } }) do
    if m.amount > 0 and (p.resource_categories or {})[m.prototype.resource_category] then return true end end
  return false
end
local function inutil(q) local l = storage.inutiles or {}; storage.inutiles = l; l[#l + 1] = { name = q.name, x = q.x, y = q.y }; if #l > 1000 then table.remove(l, 1) end end

-- Lo que destruyen los enemigos se apunta con todo lo que hace falta para volver a ponerlo.
script.on_event(defines.events.on_entity_died, function(ev)
  local e = ev.entity; if e.force.name ~= "player" or not e.unit_number or e.type == "character" then return end
  local ok, r = pcall(function() return e.type == "assembling-machine" and e.get_recipe() or nil end); local l = storage.caidos or {}; storage.caidos = l
  local q = { name = e.name, tipo = e.type, x = e.position.x, y = e.position.y, dir = e.direction, recipe = ok and r and r.name or nil, boca = e.type == "underground-belt" and e.belt_to_ground_type or nil, tick = game.tick, enemigo = ev.force and ev.force.name == "enemy" or false }
  if e.type == "inserter" then q.pickup = { e.pickup_position.x - q.x, e.pickup_position.y - q.y }; q.drop = { e.drop_position.x - q.x, e.drop_position.y - q.y } end
  if e.type == "container" then local i = e.get_inventory(defines.inventory.chest); if i.supports_bar() and i.get_bar() <= #i then q.tope = i.get_bar() end; q.carbon = tren.es_carbon(e) or nil end
  if e.type == "mining-drill" then q.calidad = e.quality.name end
  q.id = e.unit_number; if sirve(e.surface, q) then l[#l + 1] = q; if #l > 3000 then table.remove(l, 1) end else inutil(q) end
  local a = storage.ataques or {}; storage.ataques = a; a[#a + 1] = { q.x, q.y, game.tick }; if #a > 300 then table.remove(a, 1) end
end)
-- Y se deja su fantasma, para que nada ocupe el sitio y lo puedan reponer los robots. Si el juego ya pone el suyo, vale ese.
script.on_event(defines.events.on_post_entity_died, function(ev)
  local g, q = ev.ghost, nil; if ev.force and not ev.unit_number then return end
  for i = #(storage.caidos or {}), 1, -1 do if storage.caidos[i].id == ev.unit_number then q = storage.caidos[i] break end end
  if not q then
    local l = storage.inutiles or {}; for i = #l, math.max(1, #l - 50), -1 do if g and g.valid and l[i].x == ev.position.x and l[i].y == ev.position.y then g.destroy() return end end
    return end
  if q.tipo == "locomotive" or q.tipo == "cargo-wagon" then return end
  if not (g and g.valid) then
    pon_fantasma(game.surfaces[ev.surface_index], q)
  end
end)
-- Lo que sigue faltando: si alguien ya ha puesto algo en ese sitio, se olvida.
local function caidos(s, f, d)
  local l = {}
  for _, q in pairs(storage.caidos or {}) do
    local libre = q.tipo ~= "locomotive" and q.tipo ~= "cargo-wagon"
    if libre and not sirve(s, q) then libre = false; sin_fantasma(s, f, q.name, q.x, q.y); inutil(q) end      -- se agotó después
    if libre then for _, e in pairs(s.find_entities_filtered{ position = { q.x, q.y }, radius = .3, force = f }) do if e.name == q.name and (e.type ~= "straight-rail" or e.direction == q.dir) or e.type ~= "straight-rail" and e.type ~= "entity-ghost" and e.type ~= "character" and q.tipo ~= "straight-rail" then libre = false end end end
    if libre and not (d.olvida and d.olvida[q.name .. q.x .. "," .. q.y]) then l[#l + 1] = q end
  end
  storage.caidos = l; local a = {}; for _, q in pairs(storage.ataques or {}) do if game.tick - q[3] < 72000 then a[#a + 1] = q end end; return { l = l, ataques = a, inutiles = storage.inutiles or {} }
end

local function torretas(s, f, d)
  local n, m, v, k = 0, 0, 0, 0
  for _, e in pairs(s.find_entities_filtered{ force = f, type = "ammo-turret", area = d.area }) do local c = e.get_inventory(defines.inventory.turret_ammo).get_item_count(); n = n + 1; m = m + c; k = k + (e.kills or 0); if c < 3 then v = v + 1 end end
  return { n = n, balas = m, vacias = v, muertos = k }
end

-- Meter objetos a mano en laboratorios, calderas u hornos.
local function mete(s, f, d)
  local l, n = {}, 0
  if d.parada then l = tren.carbon(s, d.parada); if #l == 0 then l = tren.locomotoras(s, d.parada) end else for _, e in pairs(s.find_entities_filtered{ force = f, type = d.tipos, area = d.area }) do l[#l + 1] = e end end
  local hay = d.pagado and d.cantidad or math.min(d.cantidad, materiales(s, f)[d.objeto] or 0); local cada = #l > 0 and math.ceil(hay / #l) or 0
  for _, e in pairs(l) do local k = math.min(cada, hay - n); if k > 0 then n = n + e.insert{ name = d.objeto, count = k } end end
  if n > 0 and not d.pagado then cobra(s, f, { [d.objeto] = n }) end
  return { n = n, sitios = #l }
end

local function con(fn) return function(j)
  local d = helpers.json_to_table(j or "{}")
  return helpers.table_to_json(fn(game.surfaces[d.superficie or "nauvis"], game.forces[d.fuerza or "player"], d))
end end

remote.add_interface("companero_ia", {
  zona = con(terreno.zona), cabe = con(terreno.cabe), piezas = con(piezas), desmonta = con(desmonta), recoge = con(recoge), caidos = con(caidos), torretas = con(torretas), fabrica = con(fabrica), mete = con(mete),
  tren = con(function(s, f, d) return tren.poner(s, f, d, materiales, cobra, bolsa()) end), revisa_tren = con(tren.revisa), cabe_todo = con(tren.cabe_todo), semaforos_antes = con(tren.semaforos_antes), cambia_semaforos = con(function(s, f, d) return tren.cambia_semaforos(s, f, d, bolsa(), cobra) end), quita_tren = con(function(s, f, d) return tren.quitar(s, d, bolsa()) end),
  materiales = con(function(s, f) return materiales(s, f) end),
  cobra = con(function(s, f, d) cobra(s, f, d.q); return { nuevas = apunta(s, f, d.cuenta or {}) } end),
  -- En un mapa recién creado, sin jugadores, se explora el principio como haría uno al llegar.
  empieza = con(function(s, f)
    bolsa(); if #game.players > 0 or storage.explorado then return { ok = true } end
    storage.explorado = true; s.request_to_generate_chunks({ 0, 0 }, 9); s.force_generate_chunk_requests(); f.chart(s, { { -280, -280 }, { 280, 280 } }); return { ok = true, nuevo = true }
  end),
  -- Para comparar partidas: trabajo de laboratorio hecho (minutos de un laboratorio normal) y frascos gastados en total.
  medida = con(function(s, f)
    local t = 0
    for _, x in pairs(f.technologies) do if not x.prototype.research_trigger then
      local p = x.researched and 1 or (f.current_research and f.current_research.name == x.name and f.research_progress or x.saved_progress or 0)
      t = t + p * x.research_unit_count * x.research_unit_energy / 3600
    end end
    local q = {}; for n, c in pairs(f.get_item_production_statistics(s).output_counts) do if n:find("science%-pack$") then q[n] = c end end
    return { tick = game.tick, trabajo = t, frascos = q }
  end),
  explorado = function() return storage.explorado or false end,
  -- El registro de fábricas viaja dentro de la propia partida guardada.
  registro = function(j) if j then storage.registro = j end return storage.registro or "{}" end,
  -- Segunda opinión sobre las cuentas, si está instalado el mod de la calculadora.
  calcular = con(function(s, f, d)
    return calculadora and calculadora(s, f, d) or { error = "no calculator" }
  end),
})
