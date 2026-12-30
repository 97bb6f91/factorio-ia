-- Sandbox: build a design already mapped to tiles, let it run, and measure its output.
local status_name = {}
for k, v in pairs(defines.entity_status) do status_name[v] = k end

local function surface(span_width, span_height)
  local s = game.surfaces["sandbox"]
  if not s then
    s = game.create_surface("sandbox", { width = 2400, height = 1600 })
    s.generate_with_lab_tiles = true
    s.always_day = true
  end
  -- Prepare ground wide enough for the largest factory seen so far.
  storage.ground_tiles = storage.ground_tiles or {}
  local missing_now = false
  for x = -64, math.max(160, span_width or 0) + 64, 64 do
    for y = -64, math.max(64, span_height or 0) + 64, 64 do
      if not storage.ground_tiles[x .. "," .. y] then
        s.request_to_generate_chunks({ x, y }, 1); storage.ground_tiles[x .. "," .. y] = true; missing_now = true
      end
    end
  end
  if missing_now then s.force_generate_chunk_requests() end
  return s
end

local function contents(list)
  local out = {}
  for _, c in pairs(list) do out[c.name] = (out[c.name] or 0) + c.count end
  return out
end

-- Run one test at a time: ask another program to wait if a test is running or its result has yet to be read.
local function occupied_slot()
  local t = storage.t
  return t and (not t.done or (not t.read_value and game.tick - (t.fin or 0) < 600))
end

local function start(d)
  -- A belt carrying anything other than an item would crash the server, so validate before making changes.
  for _, e in ipairs(d.entities) do
    if not prototypes.entity[e.name] then return "unknown entity " .. tostring(e.name) end
    if e.recipe and not prototypes.recipe[e.recipe] then return "unknown recipe " .. tostring(e.recipe) end
    for _, item in pairs(e.source or {}) do
      if not prototypes.item[item] then return tostring(item) .. " cannot travel on a belt" end
    end
  end
  if occupied_slot() then return "busy" end
  local span_width, span_height = 0, 0
  for _, e in ipairs(d.entities) do span_width, span_height = math.max(span_width, e.x), math.max(span_height, e.y) end
  local s, force = surface(span_width, span_height), game.forces.player
  for _, e in pairs(s.find_entities()) do if e.valid then e.destroy() end end
  for _, r in pairs(force.recipes) do r.enabled = true end
  local t = { sources = {}, sinks = {}, drains = {}, machines = {}, inserters = {}, belts = {}, errors = {}, delivered = {},
    warm = d.warm, stop = d.warm + d.measure, tick = 0, samples = 0, done = false, id = d.id }
  for _, e in ipairs(d.entities) do
    local spec = { name = e.name, position = { e.x, e.y }, direction = e.dir, force = force, type = e.connection_opening }     -- connection_opening: underground belt entrance or exit
    if not s.can_place_entity(spec) then
      t.errors[#t.errors + 1] = "no cabe " .. e.name .. " (" .. (e.id or "?") .. ")"
    else
      local ent = s.create_entity(spec)
      if e.pickup then   -- adjustable inserter (bobinserters mod): positions relative to the inserter
        ent.pickup_position = { e.x + e.pickup[1], e.y + e.pickup[2] }
        ent.drop_position = { e.x + e.drop[1], e.y + e.drop[2] }
        -- Without the mod, the game silently ignores the adjustment and the factory would produce 0/min without explanation.
        local a, b = ent.pickup_position, ent.drop_position
        if math.abs(a.x - e.x - e.pickup[1]) + math.abs(a.y - e.y - e.pickup[2]) > 0.6 or math.abs(b.x - e.x - e.drop[1]) + math.abs(b.y - e.y - e.drop[2]) > 0.6 then
          return "this game has no mod that lets " .. e.name .. " reach other tiles"
        end
      end
      if e.recipe then
        local ok, err = pcall(function() ent.set_recipe(e.recipe) end)
        if not ok then t.errors[#t.errors + 1] = tostring(err) end
        if e.dir ~= 0 then ent.direction = e.dir end       -- an assembling machine only rotates once it has a recipe that uses fluid
      end
      if e.source_point then ent.set_infinity_pipe_filter({ name = e.source_point, percentage = 1, mode = "at-least" }) end
      if e.drain_point then t.drains[#t.drains + 1] = ent end
      if e.kind == "machine" then t.machines[#t.machines + 1] = { id = e.id, e = ent, st = {} } end
      if e.kind == "inserter" then t.inserters[#t.inserters + 1] = { id = e.id, e = ent, st = {} } end
      if e.kind == "belt" then t.belts[#t.belts + 1] = { id = e.id, e = ent } end
      if e.source then t.sources[#t.sources + 1] = { e = ent, lanes = e.source } end
      if e.sink then t.sinks[#t.sinks + 1] = { e = ent } end
    end
  end
  storage.t = t
  game.speed = 1000
  return "ok"
end

script.on_event(defines.events.on_tick, function()
  local t = storage.t
  if not t or t.done then return end
  t.tick = t.tick + 1
  for _, src in pairs(t.sources) do
    for lane, item in pairs(src.lanes) do
      local l = src.e.get_transport_line(tonumber(lane))
      if l.can_insert_at_back() then l.insert_at_back({ name = item, count = 1 }) end
    end
  end
  for _, k in pairs(t.sinks) do
    for lane = 1, 2 do
      local l = k.e.get_transport_line(lane)
      if #l > 0 then
        if t.tick > t.warm then
          for n, c in pairs(contents(l.get_contents())) do t.delivered[n] = (t.delivered[n] or 0) + c end
        end
        l.clear()
      end
    end
  end
  for _, p in pairs(t.drains) do
    local f = p.remove_fluid_segment_fluid(1, 1e9)
    if f and t.tick > t.warm then t.delivered[f.name] = (t.delivered[f.name] or 0) + f.amount end
  end
  if t.tick > t.warm and t.tick % 30 == 0 then
    t.samples = t.samples + 1
    for _, g in pairs({ t.machines, t.inserters }) do
      for _, m in pairs(g) do
        local n = status_name[m.e.status] or "?"
        m.st[n] = (m.st[n] or 0) + 1
      end
    end
  end
  if t.tick >= t.stop then t.done = true; t.fin = game.tick; game.speed = 1 end
end)

local function report(id)
  local t = storage.t
  if not t or (id and t.id ~= id) then return { done = false, lost_one = true } end
  if not t.done then return { done = false, tick = t.tick, stop = t.stop } end
  t.read_value = true
  local r = { done = true, errors = t.errors, delivered = t.delivered, samples = t.samples, machines = {}, inserters = {}, belts = {} }
  for _, m in pairs(t.machines) do
    local inv = {}
    for i = 1, m.e.get_max_inventory_index() do
      local v = m.e.get_inventory(i)
      if v then for n, c in pairs(contents(v.get_contents())) do inv[n] = (inv[n] or 0) + c end end
    end
    r.machines[#r.machines + 1] = { id = m.id, st = m.st, inv = inv, made = m.e.products_finished }
  end
  for _, m in pairs(t.inserters) do
    r.inserters[#r.inserters + 1] = { id = m.id, st = m.st, held = m.e.held_stack.valid_for_read and m.e.held_stack.name or nil }
  end
  for _, b in pairs(t.belts) do
    local x = r.belts[b.id] or { {}, {} }
    for lane = 1, 2 do
      for n, c in pairs(contents(b.e.get_transport_line(lane).get_contents())) do x[lane][n] = (x[lane][n] or 0) + c end
    end
    r.belts[b.id] = x
  end
  return r
end

local function docs(names)
  local out = {}
  for _, n in ipairs(names) do
    local r = prototypes.recipe[n]
    if r then
      local cat, machine_box, goes_out = {}, {}, {}
      local ok, c = pcall(function() return r.categories end)
      if ok and c then for k, v in pairs(c) do cat[type(k) == "number" and v or k] = true end else cat[r.category] = true end
      for m, e in pairs(prototypes.get_entity_filtered { { filter = "crafting-machine" } }) do
        if not e.hidden then for k in pairs(e.crafting_categories or {}) do if cat[k] then machine_box[#machine_box + 1] = m; break end end end
      end
      for i, p in pairs(r.products) do
        goes_out[i] = { type = p.type, name = p.name, amount = (p.amount or ((p.amount_min + p.amount_max) / 2)) * (p.probability or 1) }
      end
      out[n] = { elapsed_secs = r.energy, goes_in = r.ingredients, goes_out = goes_out, machine_entities = machine_box, smelt_items = cat["smelting"] or false }
    end
  end
  return out
end

-- Connection points for each fluid in a recipe, with the machine facing north (0) and south (8). Count columns from the left of the machine.
local function entity_connections(d)
  local s, out = surface(), {}
  for _, dir in pairs({ 0, 8 }) do
    local e = s.create_entity({ name = d.crafting_machine, position = { 100.5, 150.5 }, direction = dir, force = "player" })
    if not e then return { error = "cannot place " .. d.crafting_machine } end
    pcall(function() e.set_recipe(d.craft_recipe) end); e.direction = dir
    local l, w = {}, prototypes.entity[d.crafting_machine].tile_width
    for i = 1, e.fluids_count do
      local f, c = e.get_fluid_filter(i), {}
      for _, p in pairs(e.get_fluid_box_pipe_connections(i) or {}) do
        local dx, dy = p.target_position.x - e.position.x, p.target_position.y - e.position.y
        if math.abs(dy) > math.abs(dx) then c[#c + 1] = { x = math.floor(dx + w / 2), facing_side = dy < 0 and "north_side" or "south_side", material_flow = p.flow_direction } end
      end
      if f then l[#l + 1] = { fluid_type = f.name, build_locations = c } end
    end
    out[tostring(dir)] = l
    e.destroy()
  end
  return out
end

remote.add_interface("sandbox", {
  entity_connections = function(j) return helpers.table_to_json(entity_connections(helpers.json_to_table(j))) end,
  start = function(j) return start(helpers.json_to_table(j)) end,
  report = function(j) return helpers.table_to_json(report(j and helpers.json_to_table(j).id)) end,
  docs = function(j) return helpers.table_to_json(docs(helpers.json_to_table(j))) end,
})
