-- Los planos del jugador: los del estante compartido de la partida ("planos de la partida") y los que lleguen como texto. La IA los reutiliza tal cual, también con piezas de mods.
local M = {}
local FL = math.floor
local V = { [0] = { 0, -1 }, [4] = { 1, 0 }, [8] = { 0, 1 }, [12] = { -1, 0 } }
local CINTA = { ["transport-belt"] = true, ["underground-belt"] = true, splitter = true, loader = true, ["loader-1x1"] = true, ["lane-splitter"] = true }

-- Llama a fn(plano, nombre) con cada plano; los libros se abren. Si fn devuelve algo, se para.
local function cada(textos, fn)
  local inv = game.create_inventory(1); local r, malos, vistos = nil, {}, {}
  local function mira(st, nombre)
    if st.is_blueprint_book then
      local d = st.get_inventory(defines.inventory.item_main); local base = (st.label and st.label ~= "") and st.label or nombre
      for i = 1, d and #d or 0 do if not r and d[i].valid_for_read then mira(d[i], base .. " / " .. i) end end
    elseif st.is_blueprint and st.is_blueprint_setup() and st.get_blueprint_entity_count() > 0 then
      local n = (st.label and st.label ~= "") and st.label or nombre; local n0, k = n, 1
      while vistos[n] do k = k + 1; n = n0 .. " (" .. k .. ")" end
      vistos[n] = true; r = fn(st, n)
    end
  end
  for i, q in pairs(game.blueprints) do
    if not r and q.valid and (q.type == "blueprint" or q.type == "blueprint-book") then
      local ok, t = pcall(function() return q.export_record() end); inv[1].clear()
      if ok and t and inv[1].import_stack(t) <= 0 and inv[1].valid_for_read then mira(inv[1], "plano " .. i) else malos[#malos + 1] = (q.valid and q.label ~= "" and q.label) or ("plano " .. i) end
    end
  end
  for _, q in pairs(textos or {}) do if not r then inv[1].clear(); if inv[1].import_stack(q.t) <= 0 and inv[1].valid_for_read then mira(inv[1], q.n) else malos[#malos + 1] = q.n end end end
  inv.destroy(); return r, malos
end

local function mide(E, dir)      -- casillas que ocupa, ya girado
  local x0, y0, x1, y1 = 1e9, 1e9, -1e9, -1e9
  for _, e in pairs(E) do local p = prototypes.entity[e.name]; if p then
    local w, h = p.tile_width / 2, p.tile_height / 2; if (e.direction or 0) % 8 == 4 then w, h = h, w end
    x0, y0, x1, y1 = math.min(x0, e.position.x - w), math.min(y0, e.position.y - h), math.max(x1, e.position.x + w), math.max(y1, e.position.y + h) end end
  local w, h = math.ceil(x1 - x0 - .01), math.ceil(y1 - y0 - .01); if dir % 8 == 4 then return h, w end return w, h
end

function M.lista(d)
  local o = {}
  local _, malos = cada(d.textos, function(st, n)
    local E = st.get_blueprint_entities(); local w, h = mide(E, 0); local c, rec, piezas, cal = {}, {}, {}, false
    for _, q in pairs(st.cost_to_build) do if prototypes.item[q.name].type ~= "module" then c[q.name] = (c[q.name] or 0) + q.count; if q.quality and q.quality ~= "normal" then cal = true end end end
    for _, e in pairs(E) do local p = prototypes.entity[e.name]; piezas[e.name] = (piezas[e.name] or 0) + 1; if e.recipe then local k = e.name .. "|" .. e.recipe; rec[k] = (rec[k] or 0) + 1 elseif p and p.type == "furnace" then rec[e.name .. "|"] = (rec[e.name .. "|"] or 0) + 1 end end
    o[#o + 1] = { n = n, w = w, h = h, k = #E, coste = c, rec = rec, piezas = piezas, calidad = cal }
  end)
  return { l = o, malos = malos }
end

-- Lo que entra y sale de lo recién puesto: extremos de cinta sin nada detrás o delante, y bocas de fluido sin tubo.
local function bocas(s, L)
  local mio, ocupa = {}, {}
  for _, e in pairs(L) do mio[e.unit_number] = true; local b = e.bounding_box
    for x = FL(b.left_top.x + .1), math.ceil(b.right_bottom.x - .1) - 1 do for y = FL(b.left_top.y + .1), math.ceil(b.right_bottom.y - .1) - 1 do if not ocupa[x .. " " .. y] or e.type ~= "electric-pole" then ocupa[x .. " " .. y] = e end end end end
  local function hay(p) return p and ocupa[FL(p.x) .. " " .. FL(p.y)] or nil end      -- los brazos no saben a qué apuntan hasta el instante siguiente: se mira por la posición
  local function rec(m) local ok, r = pcall(function() return m.get_recipe() end); return ok and r or nil end
  local hace, coge, suelta = {}, {}, {}      -- objetos que se hacen aquí; brazos que cogen o sueltan en cada cinta
  for _, e in pairs(L) do local r = rec(e); if r then for _, p in pairs(r.products) do hace[p.name] = true end end
    if e.type == "inserter" then local a, b = hay(e.pickup_position), hay(e.drop_position)
      if a and CINTA[a.type] then local t = coge[a.unit_number] or {}; coge[a.unit_number] = t; t[#t + 1] = e end
      if b and CINTA[b.type] then local t = suelta[b.unit_number] or {}; suelta[b.unit_number] = t; t[#t + 1] = e end end
    if e.type == "mining-drill" then local q = hay(e.drop_position); if q and CINTA[q.type] then local t = suelta[q.unit_number] or {}; suelta[q.unit_number] = t; t[#t + 1] = e end end end
  local function sigue(e, lado, fn) local cola, vis, i = { e }, { [e.unit_number] = true }, 1
    while cola[i] do local b = cola[i]; i = i + 1; fn(b); local function mete(q) if q and mio[q.unit_number] and not vis[q.unit_number] then vis[q.unit_number] = true; cola[#cola + 1] = q end end
      for _, q in pairs(b.belt_neighbours[lado]) do mete(q) end
      if b.type == "underground-belt" and (b.belt_to_ground_type == "input") == (lado == "outputs") then mete(b.underground_belt_neighbour) end end end
  local o = { entra = {}, sale = {}, fluidos = {} }
  for _, e in pairs(L) do if (e.type == "transport-belt" or e.type == "underground-belt") then
    local v = V[e.direction]; local x, y = FL(e.position.x), FL(e.position.y); local ug = e.type == "underground-belt" and e.belt_to_ground_type
    if #e.belt_neighbours.inputs == 0 and ug ~= "output" and not ocupa[(x - v[1]) .. " " .. (y - v[2])] and not suelta[e.unit_number] then
      local it, duda = {}, false
      sigue(e, "outputs", function(b) for _, i in pairs(coge[b.unit_number] or {}) do local m = hay(i.drop_position)
        if m then local r = rec(m); if r then for _, g in pairs(r.ingredients) do if g.type == "item" and not hace[g.name] then it[g.name] = true end end elseif m.type == "furnace" then duda = true end
          if m.burner then it["coal"] = true end end end end)
      local t = {}; for n in pairs(it) do t[#t + 1] = n end; if duda then t[#t + 1] = "?" end
      o.entra[#o.entra + 1] = { c = { x - v[1], y - v[2] }, d = e.direction, items = t }
    end
    if #e.belt_neighbours.outputs == 0 and ug ~= "input" and not ocupa[(x + v[1]) .. " " .. (y + v[2])] then
      local it = {}; sigue(e, "inputs", function(b) for _, i in pairs(suelta[b.unit_number] or {}) do local m = i.type == "inserter" and hay(i.pickup_position); local r = m and rec(m); if r then for _, p in pairs(r.products) do if p.type == "item" then it[p.name] = true end end end end end)
      local t = {}; for n in pairs(it) do t[#t + 1] = n end
      if #t > 0 then o.sale[#o.sale + 1] = { c = { x, y }, d = e.direction, tipo = e.name, items = t } end
    end end end
  -- fluidos: de cada boca de máquina con receta se sigue el tubo hasta un extremo libre
  local vistos = {}
  for _, e in pairs(L) do local r = rec(e); if r then
    local pide, da = {}, {}
    for _, g in pairs(r.ingredients) do if g.type == "fluid" then pide[#pide + 1] = g.name end end
    for _, g in pairs(r.products) do if g.type == "fluid" then da[#da + 1] = g.name end end
    local a, b = 0, 0
    for i = 1, e.fluids_count do local ok, K = pcall(function() return e.get_fluid_box_pipe_connections(i) end); local va = ok and K[1] and K[1].flow_direction; local f      -- el juego solo cuenta las bocas que usa la receta puesta
      if va == "input" then a = a + 1; f = pide[a] elseif va == "output" then b = b + 1; f = da[b] end
      if f then local libre, ya, cola = nil, false, {}
        local function mira(C) for _, k in pairs(C) do if k.target then local t = k.target; t = t.object_name == "LuaEntity" and t or t.owner; if t and mio[t.unit_number] then if vistos[t.unit_number] then ya = true elseif not rec(t) then vistos[t.unit_number] = true; cola[#cola + 1] = t end end
          elseif k.connection_type ~= "underground" and k.target_position and not libre and not ocupa[FL(k.target_position.x) .. " " .. FL(k.target_position.y)] then libre = { FL(k.target_position.x), FL(k.target_position.y) } end end end
        mira(K); local j = 1
        while cola[j] do for q = 1, cola[j].fluids_count do local ok2, K2 = pcall(function() return cola[j].get_fluid_box_pipe_connections(q) end); mira(ok2 and K2 or {}) end j = j + 1 end
        if libre and not ya then o.fluidos[#o.fluidos + 1] = { c = libre, fluido = f, entra = va == "input" and not hace[f] } end end end end end
  return o
end

-- Pone un plano entero o nada. No cobra: eso lo hace quien llama, cuando ya sabe que cabe.
function M.pon(s, f, d, limpia)
  local o = cada(d.textos, function(st, n)
    if n ~= d.nombre then return nil end
    local E = st.get_blueprint_entities(); local w, h = mide(E, d.dir); local cx, cy = d.x + w / 2, d.y + h / 2
    limpia(s, d.x - 1, d.y - 1, d.x + w + 1, d.y + h + 1)
    local G = st.build_blueprint{ surface = s, force = f, position = { cx, cy }, direction = d.dir, build_mode = defines.build_mode.forced, skip_fog_of_war = false }
    local L, mal, mods = {}, {}, {}
    if #G < #E then mal[1] = (#E - #G) .. " of its " .. #E .. " pieces do not fit there" end
    for vuelta = 1, 2 do for i, g in pairs(G) do if g.valid and g.type == "entity-ghost" and #mal == 0 then      -- primero lo grande, luego los brazos: así cada uno encuentra lo que tiene al lado
      if (g.ghost_type == "inserter") == (vuelta == 2) then local nombre = g.ghost_name; local _, e, px = g.silent_revive{ return_item_request_proxy = true }
        if e then L[#L + 1] = e; if px and px.valid then for _, q in pairs(px.item_requests) do mods[q.name] = (mods[q.name] or 0) + q.count end px.destroy() end else mal[#mal + 1] = nombre .. " cannot be placed" end end end end end
    for _, t in pairs(s.find_entities_filtered{ area = { { d.x - 2, d.y - 2 }, { d.x + w + 2, d.y + h + 2 } }, type = "tile-ghost", force = f }) do t.destroy() end
    if #mal > 0 then for _, g in pairs(G) do if g.valid then g.destroy() end end for _, e in pairs(L) do if e.valid then e.destroy() end end return { mal = mal } end
    storage.plano = L; local z = {}
    for i, e in pairs(L) do z[i] = { name = e.name, x = e.position.x, y = e.position.y, dir = e.direction } end
    return { l = z, bocas = bocas(s, L), modulos = mods }
  end)
  return o or { mal = { "there is no blueprint with that name" } }
end
function M.quita() for _, e in pairs(storage.plano or {}) do if e.valid then e.destroy() end end storage.plano = nil; return { ok = true } end
function M.vale(script) for _, e in pairs(storage.plano or {}) do if e.valid then script.raise_script_built{ entity = e } end end storage.plano = nil; return { ok = true } end      -- los mods que vigilan lo que se construye se enteran

-- La ficha física de una máquina: lo que no dicen las recetas.
function M.ficha(d)
  local e = prototypes.entity[d.n]; local it = prototypes.item[d.n]; if not e and it and it.place_result then e = it.place_result end
  local o = { objeto = it and { pila = it.stack_size, tipo = it.type, energia = it.fuel_value > 0 and it.fuel_value or nil } or nil }
  if it then pcall(function() local a = it.module_effects; if a then o.modulo = a end end) end
  if not e then return o end
  local function p(f) local ok, v = pcall(f); if ok then return v end end
  o.e = { n = e.name, tipo = e.type, w = e.tile_width, h = e.tile_height, modulos = p(function() return e.module_inventory_size end), vel = p(function() return e.get_crafting_speed() end), gasto = p(function() return e.get_max_energy_usage() * 60 end),
    electrica = e.electric_energy_source_prototype ~= nil, quema = e.burner_prototype and p(function() local t = {} for k in pairs(e.burner_prototype.fuel_categories) do t[#t + 1] = k end return t end) or nil, da = p(function() local q = e.get_max_energy_production() * 60 return q > 0 and q or nil end),
    cofre = p(function() return e.get_inventory_size(defines.inventory.chest) end), cinta = p(function() return e.belt_speed and e.belt_speed * 480 * 60 end), salto = p(function() return e.max_underground_distance end), vida = p(function() return e.get_max_health() end),
    mina = p(function() return e.mining_speed end), radio = p(function() return e.get_mining_drill_radius() end), alcance = p(function() return e.attack_parameters.range end), cat = p(function() local t = {} for k in pairs(e.crafting_categories) do t[#t + 1] = k end return t end), mod = p(function() return prototypes.get_history(e.type, e.name).created end) }
  local z = {}; for _, b in pairs(p(function() return e.fluidbox_prototypes end) or {}) do local c = {}
    for _, k in pairs(b.pipe_connections) do local q = k.positions and k.positions[1] or k.position; c[#c + 1] = { q.x or q[1], q.y or q[2], k.direction, k.connection_type } end
    z[#z + 1] = { tipo = b.production_type, vol = p(function() return b.volume end), filtro = p(function() return b.filter and b.filter.name end), c = c } end
  o.e.fluidos = z; return o
end
return M
