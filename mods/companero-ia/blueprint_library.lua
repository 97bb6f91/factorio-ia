-- Player blueprints: those in the shared library ("Game blueprints") and those received as text. The AI reuses them as-is, including modded pieces.
local M = {}
local FL = math.floor
local V = { [0] = { 0, -1 }, [4] = { 1, 0 }, [8] = { 0, 1 }, [12] = { -1, 0 } }
local CONVEYOR_BELT = { ["transport-belt"] = true, ["underground-belt"] = true, splitter = true, loader = true, ["loader-1x1"] = true, ["lane-splitter"] = true }

-- Call fn(layout_blueprint, name_text) for each blueprint, opening books as needed. Stop once fn returns a value.
local function each_of(text_bodies, fn)
  local inv = game.create_inventory(1); local r, bad_ones, seen_items = nil, {}, {}
  local function check_that(st, name_text)
    if st.is_blueprint_book then
      local d = st.get_inventory(defines.inventory.item_main); local base = (st.label and st.label ~= "") and st.label or name_text
      for i = 1, d and #d or 0 do if not r and d[i].valid_for_read then check_that(d[i], base .. " / " .. i) end end
    elseif st.is_blueprint and st.is_blueprint_setup() and st.get_blueprint_entity_count() > 0 then
      local n = (st.label and st.label ~= "") and st.label or name_text; local n0, k = n, 1
      while seen_items[n] do k = k + 1; n = n0 .. " (" .. k .. ")" end
      seen_items[n] = true; r = fn(st, n)
    end
  end
  for i, q in pairs(game.blueprints) do
    if not r and q.valid and (q.type == "blueprint" or q.type == "blueprint-book") then
      local ok, t = pcall(function() return q.export_record() end); inv[1].clear()
      if ok and t and inv[1].import_stack(t) <= 0 and inv[1].valid_for_read then check_that(inv[1], "blueprint " .. i) else bad_ones[#bad_ones + 1] = (q.valid and q.label ~= "" and q.label) or ("blueprint " .. i) end
    end
  end
  for _, q in pairs(text_bodies or {}) do if not r then inv[1].clear(); if inv[1].import_stack(q.t) <= 0 and inv[1].valid_for_read then check_that(inv[1], q.n) else bad_ones[#bad_ones + 1] = q.n end end end
  inv.destroy(); return r, bad_ones
end

local function measure_now(E, dir)      -- tiles occupied after rotation
  local x0, y0, x1, y1 = 1e9, 1e9, -1e9, -1e9
  for _, e in pairs(E) do local p = prototypes.entity[e.name]; if p then
    local w, h = p.tile_width / 2, p.tile_height / 2; if (e.direction or 0) % 8 == 4 then w, h = h, w end
    x0, y0, x1, y1 = math.min(x0, e.position.x - w), math.min(y0, e.position.y - h), math.max(x1, e.position.x + w), math.max(y1, e.position.y + h) end end
  local w, h = math.ceil(x1 - x0 - .01), math.ceil(y1 - y0 - .01); if dir % 8 == 4 then return h, w end return w, h
end

function M.item_list(d)
  local o = {}
  local _, bad_ones = each_of(d.text_bodies, function(st, n)
    local E = st.get_blueprint_entities(); local w, h = measure_now(E, 0); local c, rec, components, cal = {}, {}, {}, false
    for _, q in pairs(st.cost_to_build) do if prototypes.item[q.name].type ~= "module" then c[q.name] = (c[q.name] or 0) + q.count; if q.quality and q.quality ~= "normal" then cal = true end end end
    for _, e in pairs(E) do local p = prototypes.entity[e.name]; components[e.name] = (components[e.name] or 0) + 1; if e.recipe then local k = e.name .. "|" .. e.recipe; rec[k] = (rec[k] or 0) + 1 elseif p and p.type == "furnace" then rec[e.name .. "|"] = (rec[e.name .. "|"] or 0) + 1 end end
    o[#o + 1] = { n = n, w = w, h = h, k = #E, cost_amount = c, rec = rec, components = components, item_quality = cal }
  end)
  return { l = o, bad_ones = bad_ones }
end

-- Inputs and outputs of the new build: belt ends with nothing before or after them, and unconnected fluid ports.
local function connection_openings(s, L)
  local own_values, occupies = {}, {}
  for _, e in pairs(L) do own_values[e.unit_number] = true; local b = e.bounding_box
    for x = FL(b.left_top.x + .1), math.ceil(b.right_bottom.x - .1) - 1 do for y = FL(b.left_top.y + .1), math.ceil(b.right_bottom.y - .1) - 1 do if not occupies[x .. " " .. y] or e.type ~= "electric-pole" then occupies[x .. " " .. y] = e end end end end
  local function found_ones(p) return p and occupies[FL(p.x) .. " " .. FL(p.y)] or nil end      -- inserters only know their targets on the next tick, so look them up by position
  local function rec(m) local ok, r = pcall(function() return m.get_recipe() end); return ok and r or nil end
  local makes_items, take_item, unconnected_output = {}, {}, {}      -- items made here and inserters that pick up from or drop onto each belt
  for _, e in pairs(L) do local r = rec(e); if r then for _, p in pairs(r.products) do makes_items[p.name] = true end end
    if e.type == "inserter" then local a, b = found_ones(e.pickup_position), found_ones(e.drop_position)
      if a and CONVEYOR_BELT[a.type] then local t = take_item[a.unit_number] or {}; take_item[a.unit_number] = t; t[#t + 1] = e end
      if b and CONVEYOR_BELT[b.type] then local t = unconnected_output[b.unit_number] or {}; unconnected_output[b.unit_number] = t; t[#t + 1] = e end end
    if e.type == "mining-drill" then local q = found_ones(e.drop_position); if q and CONVEYOR_BELT[q.type] then local t = unconnected_output[q.unit_number] or {}; unconnected_output[q.unit_number] = t; t[#t + 1] = e end end end
  local function continues(e, facing_side, fn) local pending_queue, vis, i = { e }, { [e.unit_number] = true }, 1
    while pending_queue[i] do local b = pending_queue[i]; i = i + 1; fn(b); local function put_in(q) if q and own_values[q.unit_number] and not vis[q.unit_number] then vis[q.unit_number] = true; pending_queue[#pending_queue + 1] = q end end
      for _, q in pairs(b.belt_neighbours[facing_side]) do put_in(q) end
      if b.type == "underground-belt" and (b.belt_to_ground_type == "input") == (facing_side == "outputs") then put_in(b.underground_belt_neighbour) end end end
  local o = { goes_in = {}, goes_out = {}, fluid_items = {} }
  for _, e in pairs(L) do if (e.type == "transport-belt" or e.type == "underground-belt") then
    local v = V[e.direction]; local x, y = FL(e.position.x), FL(e.position.y); local ug = e.type == "underground-belt" and e.belt_to_ground_type
    if #e.belt_neighbours.inputs == 0 and ug ~= "output" and not occupies[(x - v[1]) .. " " .. (y - v[2])] and not unconnected_output[e.unit_number] then
      local it, doubt = {}, false
      continues(e, "outputs", function(b) for _, i in pairs(take_item[b.unit_number] or {}) do local m = found_ones(i.drop_position)
        if m then local r = rec(m); if r then for _, g in pairs(r.ingredients) do if g.type == "item" and not makes_items[g.name] then it[g.name] = true end end elseif m.type == "furnace" then doubt = true end
          if m.burner then it["coal"] = true end end end end)
      local t = {}; for n in pairs(it) do t[#t + 1] = n end; if doubt then t[#t + 1] = "?" end
      o.goes_in[#o.goes_in + 1] = { c = { x - v[1], y - v[2] }, d = e.direction, items = t }
    end
    if #e.belt_neighbours.outputs == 0 and ug ~= "input" and not occupies[(x + v[1]) .. " " .. (y + v[2])] then
      local it = {}; continues(e, "inputs", function(b) for _, i in pairs(unconnected_output[b.unit_number] or {}) do local m = i.type == "inserter" and found_ones(i.pickup_position); local r = m and rec(m); if r then for _, p in pairs(r.products) do if p.type == "item" then it[p.name] = true end end end end end)
      local t = {}; for n in pairs(it) do t[#t + 1] = n end
      if #t > 0 then o.goes_out[#o.goes_out + 1] = { c = { x, y }, d = e.direction, entity_kind = e.name, items = t } end
    end end end
  -- fluids: trace the pipe from each port on a machine with a recipe to an open end
  local seen_items = {}
  for _, e in pairs(L) do local r = rec(e); if r then
    local request_action, da = {}, {}
    for _, g in pairs(r.ingredients) do if g.type == "fluid" then request_action[#request_action + 1] = g.name end end
    for _, g in pairs(r.products) do if g.type == "fluid" then da[#da + 1] = g.name end end
    local a, b = 0, 0
    for i = 1, e.fluids_count do local ok, K = pcall(function() return e.get_fluid_box_pipe_connections(i) end); local va = ok and K[1] and K[1].flow_direction; local f      -- the game only counts ports used by the active recipe
      if va == "input" then a = a + 1; f = request_action[a] elseif va == "output" then b = b + 1; f = da[b] end
      if f then local available_space, already_now, pending_queue = nil, false, {}
        local function check_that(C) for _, k in pairs(C) do if k.target then local t = k.target; t = t.object_name == "LuaEntity" and t or t.owner; if t and own_values[t.unit_number] then if seen_items[t.unit_number] then already_now = true elseif not rec(t) then seen_items[t.unit_number] = true; pending_queue[#pending_queue + 1] = t end end
          elseif k.connection_type ~= "underground" and k.target_position and not available_space and not occupies[FL(k.target_position.x) .. " " .. FL(k.target_position.y)] then available_space = { FL(k.target_position.x), FL(k.target_position.y) } end end end
        check_that(K); local j = 1
        while pending_queue[j] do for q = 1, pending_queue[j].fluids_count do local ok2, K2 = pcall(function() return pending_queue[j].get_fluid_box_pipe_connections(q) end); check_that(ok2 and K2 or {}) end j = j + 1 end
        if available_space and not already_now then o.fluid_items[#o.fluid_items + 1] = { c = available_space, fluid_type = f, goes_in = va == "input" and not makes_items[f] } end end end end end
  return o
end

-- Place the whole blueprint or nothing. The caller charges for it after confirming it fits.
function M.add_piece(s, f, d, clear_area)
  local o = each_of(d.text_bodies, function(st, n)
    if n ~= d.name_text then return nil end
    local E = st.get_blueprint_entities(); local w, h = measure_now(E, d.dir); local cx, cy = d.x + w / 2, d.y + h / 2
    clear_area(s, d.x - 1, d.y - 1, d.x + w + 1, d.y + h + 1)
    local G = st.build_blueprint{ surface = s, force = f, position = { cx, cy }, direction = d.dir, build_mode = defines.build_mode.forced, skip_fog_of_war = false }
    local L, wrong_ones, mods = {}, {}, {}
    if #G < #E then wrong_ones[1] = (#E - #G) .. " of its " .. #E .. " pieces do not fit there" end
    for iteration = 1, 2 do for i, g in pairs(G) do if g.valid and g.type == "entity-ghost" and #wrong_ones == 0 then      -- place the large entities first, then inserters so they can find their neighbors
      if (g.ghost_type == "inserter") == (iteration == 2) then local name_text = g.ghost_name; local _, e, px = g.silent_revive{ return_item_request_proxy = true }
        if e then L[#L + 1] = e; if px and px.valid then for _, q in pairs(px.item_requests) do mods[q.name] = (mods[q.name] or 0) + q.count end px.destroy() end else wrong_ones[#wrong_ones + 1] = name_text .. " cannot be placed" end end end end end
    for _, t in pairs(s.find_entities_filtered{ area = { { d.x - 2, d.y - 2 }, { d.x + w + 2, d.y + h + 2 } }, type = "tile-ghost", force = f }) do t.destroy() end
    if #wrong_ones > 0 then for _, g in pairs(G) do if g.valid then g.destroy() end end for _, e in pairs(L) do if e.valid then e.destroy() end end return { wrong_ones = wrong_ones } end
    storage.layout_blueprint = L; local z = {}
    for i, e in pairs(L) do z[i] = { name = e.name, x = e.position.x, y = e.position.y, dir = e.direction } end
    return { l = z, connection_openings = connection_openings(s, L), upgrade_modules = mods }
  end)
  return o or { wrong_ones = { "there is no blueprint with that name" } }
end
function M.remove_one() for _, e in pairs(storage.layout_blueprint or {}) do if e.valid then e.destroy() end end storage.layout_blueprint = nil; return { ok = true } end
function M.acceptable(script) for _, e in pairs(storage.layout_blueprint or {}) do if e.valid then script.raise_script_built{ entity = e } end end storage.layout_blueprint = nil; return { ok = true } end      -- notify mods that watch for construction

-- Physical details of a machine that recipes leave out.
function M.record(d)
  local e = prototypes.entity[d.n]; local it = prototypes.item[d.n]; if not e and it and it.place_result then e = it.place_result end
  local o = { object_item = it and { pile = it.stack_size, entity_kind = it.type, power_draw = it.fuel_value > 0 and it.fuel_value or nil } or nil }
  if it then pcall(function() local a = it.module_effects; if a then o.upgrade_module = a end end) end
  if not e then return o end
  local function p(f) local ok, v = pcall(f); if ok then return v end end
  o.e = { n = e.name, entity_kind = e.type, w = e.tile_width, h = e.tile_height, upgrade_modules = p(function() return e.module_inventory_size end), speed_now = p(function() return e.get_crafting_speed() end), items_consumed = p(function() return e.get_max_energy_usage() * 60 end),
    electric_machine = e.electric_energy_source_prototype ~= nil, fuel_burn = e.burner_prototype and p(function() local t = {} for k in pairs(e.burner_prototype.fuel_categories) do t[#t + 1] = k end return t end) or nil, da = p(function() local q = e.get_max_energy_production() * 60 return q > 0 and q or nil end),
    storage_chest = p(function() return e.get_inventory_size(defines.inventory.chest) end), conveyor_belt = p(function() return e.belt_speed and e.belt_speed * 480 * 60 end), crossing_step = p(function() return e.max_underground_distance end), hit_points = p(function() return e.get_max_health() end),
    mine_site = p(function() return e.mining_speed end), search_radius = p(function() return e.get_mining_drill_radius() end), inserter_reach = p(function() return e.attack_parameters.range end), cat = p(function() local t = {} for k in pairs(e.crafting_categories) do t[#t + 1] = k end return t end), mod = p(function() return prototypes.get_history(e.type, e.name).created end) }
  local z = {}; for _, b in pairs(p(function() return e.fluidbox_prototypes end) or {}) do local c = {}
    for _, k in pairs(b.pipe_connections) do local q = k.positions and k.positions[1] or k.position; c[#c + 1] = { q.x or q[1], q.y or q[2], k.direction, k.connection_type } end
    z[#z + 1] = { entity_kind = b.production_type, vol = p(function() return b.volume end), filter_spec = p(function() return b.filter and b.filter.name end), c = c } end
  o.e.fluid_items = z; return o
end
return M
