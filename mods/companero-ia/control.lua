-- Eyes and hands for the AI companion. Everything is paid for from the save: chests, inventories, and the AI bag.
local terrain = require("terrain")
local calculator = script.active_mods["factorio-calc-ingame"] and require("calculator")
local train_service = require("train_service")
local blueprint_library = require("blueprint_library")
local tanks_used = require("tanks_used")
local FL = math.floor

-- The bag acts as the AI inventory. On a map with no players, it receives the starting items a player would get.
local function inventory_bag()
  if not (storage.inventory_bag and storage.inventory_bag.valid) then
    storage.inventory_bag = game.create_inventory(400)
    if #game.players == 0 and remote.interfaces.freeplay then
      for _, f in pairs{ "get_created_items", "get_ship_items" } do
        if remote.interfaces.freeplay[f] then for n, c in pairs(remote.call("freeplay", f) or {}) do if prototypes.item[n] then storage.inventory_bag.insert{ name = n, count = c } end end end
      end
    end
  end
  return storage.inventory_bag
end

local function chest_entities(s, f)
  local l = {}; for _, e in pairs(s.find_entities_filtered{ force = f, type = { "container", "logistic-container" } }) do if not train_service.is_coal(e) then l[#l + 1] = e end end
  return l
end
local function candidate_locations(s, f)
  local l = { inventory_bag() }
  if storage.returned_tanks and storage.returned_tanks.valid then l[#l + 1] = storage.returned_tanks end
  for _, e in pairs(chest_entities(s, f)) do l[#l + 1] = e.get_inventory(defines.inventory.chest) end
  for _, p in pairs(f.players) do local v = p.get_main_inventory(); if v then l[#l + 1] = v end end
  -- Pick up finished items that pile up in a machine by hand, like a player would, so the machine starts again.
  for _, e in pairs(s.find_entities_filtered{ force = f, type = { "furnace", "assembling-machine" } }) do
    local v = e.get_output_inventory(); local i = v and not v.is_empty() and v.get_contents()[1]
    if i and (e.status == defines.entity_status.full_output or i.count >= prototypes.item[i.name].stack_size / 5) then l[#l + 1] = v end      -- backed up: no one is collecting the output
  end
  return l
end
local log_text, log_cache
local function run_log()
  if storage.run_log ~= log_text then log_text = storage.run_log; log_cache = log_text and helpers.json_to_table(log_text) or {} end
  return log_cache or {}
end
local function loose_items(s, f)
  run_log()
  local l, vis = {}, {}
  for _, g in pairs(log_cache or {}) do
    local labs = false
    for _, c in pairs(g.connected_items or {}) do if c == "labs" then labs = true end end
    if g.item and g.goes_out and g.goes_out.c and g.goes_out.entity_kind ~= "pipe" and (not g.destination_site or g.destination_site == "stock") and not labs then
      local b = s.find_entities_filtered{ position = { g.goes_out.c[1] + .5, g.goes_out.c[2] + .5 }, radius = .3, force = f, type = { "transport-belt", "underground-belt", "splitter" } }[1]
      if b and not vis[b.unit_number] then
        vis[b.unit_number] = true
        local pending_queue, i = { b }, 1
        while pending_queue[i] and i < 400 do
          local e = pending_queue[i]; i = i + 1
          for k = 1, e.get_max_transport_line_index() do l[#l + 1] = { e.get_transport_line(k), g.item } end
          local function put_in(q) if q and q.type ~= "entity-ghost" and not vis[q.unit_number] then vis[q.unit_number] = true; pending_queue[#pending_queue + 1] = q end end      -- destroyed entities leave ghosts that also show up as neighbors
          for _, q in pairs(e.belt_neighbours.inputs) do put_in(q) end
          if e.type == "underground-belt" and e.belt_to_ground_type == "output" then put_in(e.underground_belt_neighbour) end
        end
      end
    end
  end
  return l
end
local function craft_materials(s, f)
  local o = {}
  for _, v in pairs(candidate_locations(s, f)) do for _, i in pairs(v.get_contents()) do if i.quality == "normal" then o[i.name] = (o[i.name] or 0) + i.count end end end
  for _, t in pairs(loose_items(s, f)) do for _, i in pairs(t[1].get_contents()) do if i.name == t[2] and i.quality == "normal" then o[i.name] = (o[i.name] or 0) + i.count end end end
  return o
end
local function charge_cost(s, f, q, tan)
  local l = candidate_locations(s, f)
  local health_value = tan and {} or nil
  if health_value and (q.tank or 0) > 0 then
    for _, v in ipairs(l) do
      for j = 1, #v do
        if q.tank == 0 then break end
        local p = v[j]
        if p.valid_for_read and p.name == "tank" and p.quality.name == "normal" then
          local n = math.min(p.count, q.tank); for _ = 1, n do health_value[#health_value + 1] = p.health or 1 end
          q.tank = q.tank - n; if p.count == n then p.clear() else p.count = p.count - n end
        end
      end
      if q.tank == 0 then break end
    end
  end
  for i in pairs(q) do for _, v in pairs(l) do if q[i] <= 0 then break end q[i] = q[i] - v.remove{ name = i, count = q[i] } end end
  local found_ones = false; for _, n in pairs(q) do if n > 0 then found_ones = true break end end
  if found_ones then
    for _, t in pairs(loose_items(s, f)) do local i = t[2]; if q[i] and q[i] > 0 then q[i] = q[i] - t[1].remove_item{ name = i, count = q[i], quality = "normal" } end end
  end
  local missing_now; for i, n in pairs(q) do if n > 0 then missing_now = missing_now or {}; missing_now[i] = n end end
  return { ok = not missing_now, missing_now = missing_now, health_value = health_value }
end

tanks_used.return_items = function(s, f, i)
  local n = i.count - inventory_bag().insert(i)
  if n > 0 then
    for _, e in ipairs(chest_entities(s, f)) do i.count = n; n = n - e.insert(i); if n == 0 then break end end
  end
  if n > 0 then
    local v = storage.returned_tanks or game.create_inventory(100); storage.returned_tanks = v
    i.count = n; n = n - v.insert(i)
    if n > 0 then v.resize(#v + math.ceil(n / prototypes.item[i.name].stack_size)); i.count = n; v.insert(i) end
  end
end

-- Technologies unlocked by performing an action: the game does not count scripted actions, so count them here.
local function count_items(f, site_kind, name_text, n)
  local h = storage.completed_work or {}; storage.completed_work = h; local k = site_kind .. ":" .. name_text; h[k] = (h[k] or 0) + n
  local new_ones, another_one = {}, true
  while another_one do another_one = false
    for _, t in pairs(f.technologies) do local d = t.prototype.research_trigger
      if d and t.enabled and not t.researched then
        local qs, ready_now = d.entities or { d.item or d.entity }, false
        for _, q in pairs(qs) do
          if type(q) == "table" then q = q.name end
          if q and (h[d.type .. ":" .. tostring(q)] or 0) >= (d.count or 1) then ready_now = true end
        end
        for _, p in pairs(t.prerequisites) do if not p.researched then ready_now = false end end
        if ready_now then t.researched = true; new_ones[#new_ones + 1] = t.name; another_one = true end
      end end
  end
  return new_ones
end

local function clear_area(s, x1, y1, x2, y2) local n = 0 for _, a in pairs(s.find_entities_filtered{ area = { { x1, y1 }, { x2, y2 } }, type = { "tree", "simple-entity" } }) do a.destroy() n = n + 1 end return n end

-- Ghosts of destroyed entities. Clear them when placing something over them or removing that build.
local function without_ghost(s, f, n, x, y, w, h, dir)      -- dir: where two tracks cross, two rails share a position and only one should be removed
  for _, g in pairs(s.find_entities_filtered{ type = "entity-ghost", force = f, area = { { x - (w or .3), y - (h or .3) }, { x + (w or .3), y + (h or .3) } } }) do if w or g.ghost_name == n and (not dir or g.direction % 8 == dir % 8) then g.destroy() end end
end

local function place_ghost(s, q)
  local g = s.create_entity{ name = "entity-ghost", inner_name = q.name, position = { q.x, q.y }, direction = q.dir, force = "player", type = q.connection_opening }
  if not g then return end
  if q.recipe then pcall(function() g.set_recipe(q.recipe) end) end
  if q.pickup then pcall(function() g.pickup_position = { q.x + q.pickup[1], q.y + q.pickup[2] }; g.drop_position = { q.x + q.drop[1], q.y + q.drop[2] } end) end
end
-- Our ghost blocks replacement of the same piece. Remove it first and restore it if placement fails.
local function restore_ghosts(s, L) for _, q in pairs(L) do place_ghost(s, q) end return nil end
local function return_mines(b, n, item_quality)
  if n == 0 then return end
  local k = b.insert{ name = "land-mine", count = n, quality = item_quality }; if k < n then b.resize(#b + math.ceil((n - k) / prototypes.item["land-mine"].stack_size)); b.insert{ name = "land-mine", count = n - k, quality = item_quality } end
end

-- Place all pieces or none. 'remove_one': tiles of ours to replace. 'change_setting' on a piece: splitter that replaces a belt.
local function components(s, f, d)
  local wrong_ones, q, capped_items = {}, {}, {}; local van = {}; for _, e in ipairs(d.ents) do van[e.name .. e.x .. "," .. e.y .. (e.name == "straight-rail" and "d" .. (e.dir or 0) % 8 or "")] = true end
  for _, c in pairs(storage.fallen_pieces or {}) do local straight_run = c.entity_kind == "straight-rail"; if van[c.name .. c.x .. "," .. c.y .. (straight_run and "d" .. c.dir % 8 or "")] then for _, g in pairs(s.find_entities_filtered{ type = "entity-ghost", force = f, position = { c.x, c.y }, radius = .3 }) do if g.ghost_name == c.name and (not straight_run or g.direction % 8 == c.dir % 8) then g.destroy(); capped_items[#capped_items + 1] = c end end end end
  for _, c in pairs(d.remove_one or {}) do q[FL(c[1]) .. "," .. FL(c[2])] = true end
  local function obstacle_entity(e)
    local p = prototypes.entity[e.name]; local w, h = p.tile_width / 2 - .01, p.tile_height / 2 - .01
    if (e.dir or 0) % 8 == 4 then w, h = h, w end
    local u, l, a = {}, {}, { { e.x - w, e.y - h }, { e.x + w, e.y + h } }
    for _, z in pairs(s.find_entities_filtered{ area = a }) do if z.type ~= "corpse" and z.type ~= "item-entity" and z.type ~= "resource" and z.type ~= "entity-ghost" and z.type ~= "tile-ghost" and z.type ~= "smoke" and z.type ~= "particle-source" then u[z.name] = true end end
    for k in pairs(u) do l[#l + 1] = k end
    return #l > 0 and ("blocked by " .. table.concat(l, ", ")) or s.count_tiles_filtered{ area = a, collision_mask = "water_tile", limit = 1 } > 0 and "water" or "cannot be placed there"
  end
  local mine_sites, active_ones, ground_tile = {}, {}, {}
  for _, e in ipairs(d.ents) do
    if not prototypes.entity[e.name] then restore_ghosts(s, capped_items) return { ok = false, wrong_ones = { "unknown entity " .. e.name } } end
    if e.recipe and not (f.recipes[e.recipe] and f.recipes[e.recipe].enabled) then restore_ghosts(s, capped_items) return { ok = false, wrong_ones = { "recipe not researched: " .. e.recipe } } end
  end
  if d.move_mines_aside then
    local P = {}; local function map_tile(x, y) return FL(x) .. "," .. FL(y) end
    for _, p in ipairs(d.move_mines_aside) do P[map_tile(p[1], p[2])] = p end
    for _, e in ipairs(d.ents) do if e.name ~= "land-mine" then
      local p = prototypes.entity[e.name]; local w, h = p.tile_width / 2 - .01, p.tile_height / 2 - .01
      if (e.dir or 0) % 8 == 4 then w, h = h, w end
      for x = FL(e.x - w), FL(e.x + w) do for y = FL(e.y - h), FL(e.y + h) do
        local k = map_tile(x, y); local q = P[k]
        if q then
          mine_sites[#mine_sites + 1] = q; P[k] = nil
          local m = s.find_entity("land-mine", q)
          if m and m.force == f then
            local a = { name = m.name, position = m.position, direction = m.direction, force = f, quality = m.quality.name }
            if m.destroy{ raise_destroy = true } then active_ones[#active_ones + 1] = a else wrong_ones[#wrong_ones + 1] = e.name .. " " .. e.x .. "," .. e.y .. " (cannot pick up a land mine)" end
          end
          for _, g in pairs(s.find_entities_filtered{ type = "entity-ghost", force = f, position = q, radius = .3 }) do if g.ghost_name == "land-mine" then capped_items[#capped_items + 1] = { name = g.ghost_name, x = q[1], y = q[2], dir = g.direction }; g.destroy() end end
        end
      end end
    end end
  end
  if d.landfill_tiles then      -- place landfill only under the pieces; restore the water if anything fails
    local t = {}; for _, c in ipairs(d.landfill_tiles) do ground_tile[#ground_tile + 1] = { name = s.get_tile(c[1], c[2]).name, position = { c[1], c[2] } }; t[#t + 1] = { name = "landfill", position = { c[1], c[2] } } end
    s.set_tiles(t, false)
  end
  local function undo_mines() if #ground_tile > 0 then s.set_tiles(ground_tile, false) end for _, m in ipairs(active_ones) do s.create_entity(m) end; restore_ghosts(s, capped_items) end
  for _, e in ipairs(d.ents) do
    if e.name ~= "train-stop" and e.name ~= "gate" and not e.name:find("signal$") and not q[FL(e.x) .. "," .. FL(e.y)] and not s.can_place_entity{ name = e.name, position = { e.x, e.y }, direction = e.dir, force = f, type = e.connection_opening, build_check_type = defines.build_check_type.manual_ghost, forced = true } then
      wrong_ones[#wrong_ones + 1] = e.name .. " " .. e.x .. "," .. e.y .. " (" .. obstacle_entity(e) .. ")" end
  end
  if #wrong_ones > 0 then undo_mines() return { ok = false, wrong_ones = wrong_ones } end
  local completed_tasks, before_state = {}, {}
  local function load_amount(e) local o = {}; if e.type:find("belt") or e.type == "splitter" then for l = 1, e.get_max_transport_line_index() do for _, i in pairs(e.get_transport_line(l).get_detailed_contents()) do o[#o + 1] = { l, i.position, i.stack.name, i.stack.count } end end end return o end
  local loaded_ammo = {}; local function recall_state(e) loaded_ammo[#loaded_ammo + 1] = load_amount(e); before_state[#before_state + 1] = { name = e.name, position = e.position, direction = e.direction, force = f, type = e.type == "underground-belt" and e.belt_to_ground_type or nil } end
  local old_belts = {}      -- they go back to stock
  for _, c in pairs(d.remove_one or {}) do for _, e in pairs(s.find_entities_filtered{ position = { c[1], c[2] }, radius = 0.4, force = f }) do if e.type ~= "character" then recall_state(e); if e.type:find("belt") then old_belts[#old_belts + 1] = { name = e.name, items = loaded_ammo[#loaded_ammo] } end; e.destroy{ raise_destroy = true } end end end
  table.sort(d.ents, function(a, b) local function o(e) return e.change_setting and 2 or (e.name == "train-stop" or e.name == "gate" or e.name:find("signal$")) and 1 or 0 end return o(a) < o(b) end)
  for _, e in ipairs(d.ents) do
    local p = prototypes.entity[e.name]; local w, h = p.tile_width / 2 - .01, p.tile_height / 2 - .01
    if (e.dir or 0) % 8 == 4 then w, h = h, w end
    clear_area(s, e.x - w, e.y - h, e.x + w, e.y + h)
    if p.type:find("rail") then without_ghost(s, f, e.name, e.x, e.y, nil, nil, p.type == "straight-rail" and e.dir or nil) else without_ghost(s, f, e.name, e.x, e.y, w, h) end
    if e.change_setting then for _, b in pairs(s.find_entities_filtered{ area = { { e.x - w, e.y - h }, { e.x + w, e.y + h } }, type = "transport-belt", force = f }) do recall_state(b) end end
    local ok, x = pcall(function() return s.create_entity{ name = e.name, position = { e.x, e.y }, direction = e.dir, force = f, type = e.connection_opening, fast_replace = e.change_setting, spill = false, raise_built = true } end)
    if not ok or not x then wrong_ones[#wrong_ones + 1] = e.name .. " " .. e.x .. "," .. e.y .. " (" .. (not ok and tostring(x) or obstacle_entity(e)) .. ")" break end
    completed_tasks[#completed_tasks + 1] = x
    if e.recipe then x.set_recipe(e.recipe); if (e.dir or 0) ~= 0 then x.direction = e.dir end end
    if e.name_text then x.backer_name = e.name_text end
    if e.limit_value then x.trains_limit = e.limit_value end
    if e.upper_cap then x.get_inventory(defines.inventory.chest).set_bar(e.upper_cap) end
    if e.coal_item then storage.coal_item = storage.coal_item or {}; storage.coal_item[x.unit_number] = true end
    if e.pickup then x.pickup_position = { x.position.x + e.pickup[1], x.position.y + e.pickup[2] }; x.drop_position = { x.position.x + e.drop[1], x.position.y + e.drop[2] } end
  end
  if #wrong_ones > 0 then     -- restore everything to its previous state
    for _, x in pairs(completed_tasks) do if x.valid then x.destroy{ raise_destroy = true } end end
    for k, a in pairs(before_state) do
      local x = s.create_entity(a)      -- include what it held, sending any overflow to the bag
      for _, i in pairs(loaded_ammo[k]) do if not (x and x.get_transport_line(i[1]).insert_at(i[2], { name = i[3], count = i[4] })) then inventory_bag().insert{ name = i[3], count = i[4] } end end
    end
    undo_mines()
    return { ok = false, wrong_ones = wrong_ones }
  end
  for _, b in pairs(old_belts) do tanks_used.return_items(s, f, { name = b.name, count = 1 }); for _, i in pairs(b.items) do tanks_used.return_items(s, f, { name = i[3], count = i[4] }) end end
  if d.enemy_attack then storage.enemy_attack = storage.enemy_attack or {}; for _, x in pairs(completed_tasks) do storage.enemy_attack[x.unit_number] = x end end
  if #mine_sites > 0 then
    local is_outside, l = {}, {}; for _, p in ipairs(mine_sites) do is_outside[p[1] .. "," .. p[2]] = true end
    for _, q in ipairs(storage.fallen_pieces or {}) do if q.name ~= "land-mine" or not is_outside[q.x .. "," .. q.y] then l[#l + 1] = q end end
    storage.fallen_pieces = l
    local stock = {}; for _, m in ipairs(active_ones) do stock[m.quality] = (stock[m.quality] or 0) + 1 end
    for item_quality, n in pairs(stock) do return_mines(inventory_bag(), n, item_quality) end
  end
  local n = {}; for _, x in pairs(completed_tasks) do n[x.name] = (n[x.name] or 0) + 1 end
  local new_ones = {}; for k, c in pairs(n) do for _, t in pairs(count_items(f, "build-entity", k, c)) do new_ones[#new_ones + 1] = t end end
  return { ok = true, placed_entities = #completed_tasks, new_ones = new_ones, mine_sites = #mine_sites > 0 and mine_sites or nil, collected_items = #mine_sites > 0 and #active_ones or nil }
end

-- Unexpected items on a factory input belt can clog it because nothing consumes them. Trace the belt back from the input. leak: a belt that adds only unrelated items.
-- clear_area: pick them up by hand into the bag, as a player would.
local function flow_jam(s, f, d)
  local acceptable = {}; for _, i in pairs(d.acceptable) do acceptable[i] = true end
  -- anything its machines consume or produce internally also belongs to it
  if d.area_box then for _, m in pairs(s.find_entities_filtered{ area = { { d.area_box[1], d.area_box[2] }, { d.area_box[3] + 1, d.area_box[4] + 1 } }, type = { "assembling-machine", "furnace", "rocket-silo" }, force = f }) do
    local q = m.get_recipe() or m.type == "furnace" and m.previous_recipe and m.previous_recipe.name; q = type(q) == "table" and q.name and prototypes.recipe[q.name] or type(q) == "string" and prototypes.recipe[q] or q
    if q then for _, L in pairs{ q.ingredients, q.products } do for _, i in pairs(L) do acceptable[i.name] = true end end end
  end end
  local function carries_item(e) local wrong_ones, good_entries = {}, false; for l = 1, e.get_max_transport_line_index() do for _, i in pairs(e.get_transport_line(l).get_contents()) do if acceptable[i.name] then good_entries = true else wrong_ones[i.name] = (wrong_ones[i.name] or 0) + i.count end end end return wrong_ones, good_entries end
  local T = { "transport-belt", "underground-belt", "splitter" }; local b0 = s.find_entities_filtered{ position = { d.x + .5, d.y + .5 }, radius = .4, type = T, force = f }[1]
  if not b0 then return { found_ones = {}, leaks = {} } end
  local pending_queue, vis, i, found_ones, leaks, dirty_ones = { b0 }, { [b0.unit_number] = true }, 1, {}, {}, {}
  -- the part that runs inside the factory, up to its end
  local a = b0; for _ = 1, 300 do
    local n = a.belt_neighbours.outputs[1]; if a.type == "underground-belt" and a.belt_to_ground_type == "input" then n = a.underground_belt_neighbour end
    if not n or vis[n.unit_number] or n.force ~= f or d.area_box and (n.position.x < d.area_box[1] or n.position.x > d.area_box[3] + 1 or n.position.y < d.area_box[2] or n.position.y > d.area_box[4] + 1) then break end
    vis[n.unit_number] = true; a = n; local wrong_ones = carries_item(n); if next(wrong_ones) then dirty_ones[#dirty_ones + 1] = n; for k, c in pairs(wrong_ones) do found_ones[k] = (found_ones[k] or 0) + c end end
  end
  while pending_queue[i] and i < 8000 do
    if i == 13 and not next(found_ones) then return { found_ones = {}, leaks = {} } end
    local e = pending_queue[i]; i = i + 1; local wrong_ones = carries_item(e); if next(wrong_ones) then dirty_ones[#dirty_ones + 1] = e end
    for n, c in pairs(wrong_ones) do found_ones[n] = (found_ones[n] or 0) + c end
    local L = {}; for _, q in pairs(e.belt_neighbours.inputs) do L[#L + 1] = q end
    if e.type == "underground-belt" and e.belt_to_ground_type == "output" and e.underground_belt_neighbour then L[#L + 1] = e.underground_belt_neighbour end
    for _, q in pairs(L) do if q.force == f and not vis[q.unit_number] then
      local m, good_entries = carries_item(q); vis[q.unit_number] = true
      if next(m) and not good_entries and #L > 1 and q.type == "transport-belt" then
        local c = {}; for n in pairs(m) do c[#c + 1] = n end; local inserter_arm = false
        for _, z in pairs(s.find_entities_filtered{ area = { { q.position.x - 3, q.position.y - 3 }, { q.position.x + 3, q.position.y + 3 } }, type = "inserter" }) do local p = z.pickup_position; if FL(p.x) == FL(q.position.x) and FL(p.y) == FL(q.position.y) then inserter_arm = true end end
        leaks[#leaks + 1] = { x = q.position.x, y = q.position.y, name = q.name, what_kind = c, inserter_arm = inserter_arm }
      else pending_queue[#pending_queue + 1] = q end
    end end
  end
  local removed_items = 0
  if d.clear_area then for _, e in pairs(dirty_ones) do for l = 1, e.get_max_transport_line_index() do local t = e.get_transport_line(l); for _, k in pairs(t.get_contents()) do if not acceptable[k.name] then
    local fits_here = math.min(k.count, inventory_bag().get_insertable_count(k.name)); if fits_here > 0 then local n = t.remove_item{ name = k.name, count = fits_here }; if n > 0 then inventory_bag().insert{ name = k.name, count = n }; removed_items = removed_items + n end end
  end end end end end
  return { found_ones = found_ones, leaks = leaks, removed_items = removed_items }
end

-- Factory input pipes with traces of another fluid block the intended fluid. clear_area: flush them like the player purge button. If there are over 1000 units, an active source is feeding it, so leave it alone.
local function item_remnants(s, f, d)
  local r = {}
  for _, q in pairs(d.connection_openings) do for _, e in pairs(s.find_entities_filtered{ position = { q[1] + .5, q[2] + .5 }, radius = .4, type = { "pipe", "pipe-to-ground" }, force = f }) do
    for n in pairs(e.get_fluid_contents()) do if n ~= q[3] then
      local z = e.has_fluid_segment(1) and e.get_fluid_segment_fluid(1); local k = z and z.amount or e.get_fluid_count(n); local remove_one = d.clear_area and k <= 1000
      if remove_one then e.clear_fluid_inside() end
      r[#r + 1] = { wants_item = q[3], found_ones = n, how_much = FL(k), low_amount = k <= 1000, clean_area = remove_one or false }
    end end
  end end
  return { l = r }
end

-- Power beyond this instant: peak in the last hour, demand with everything running, and how many machines are slowed by low power.
local function lit_lamp(s, f)
  local seen_entries, peak = {}, 0
  for _, p in pairs(s.find_entities_filtered{ type = "electric-pole", force = f }) do
    local id = p.electric_network_id
    if id and not seen_entries[id] then
      seen_entries[id] = true; local st = p.electric_network_statistics; local m = 0
      for k = 1, 300 do local v = 0
        for n in pairs(st.input_counts) do local q = prototypes.entity[n]; if not q or q.type ~= "accumulator" then v = v + st.get_flow_count{ name = n, category = "input", precision_index = defines.flow_precision_index.one_hour, sample_index = k, count = false } end end
        if v > m then m = v end
      end
      peak = peak + m * 60 / 1e6
    end
  end
  local all_contents, underfed = 0, 0
  for _, e in pairs(s.find_entities_filtered{ force = f }) do
    local p = e.prototype; local z = p.electric_energy_source_prototype
    if z and z.usage_priority ~= "tertiary" and e.type ~= "electric-energy-interface" and e.type ~= "generator" and e.type ~= "solar-panel" then
      local ok, u = pcall(function() return p.get_max_energy_usage(e.quality) end); if ok and u then all_contents = all_contents + u * 60 / 1e6 end
      if e.status == defines.entity_status.low_power then underfed = underfed + 1 end
    end
  end
  return { peak = peak, all_contents = all_contents, underfed = underfed }
end

-- Machines that produce a fluid and feed it into the same pipes as a factory input. Follow the network through pumps.
local function fluid_owner(s, f, d)
  local elapsed_seconds, n = {}, 0
  local function ids(e) local r = {}; for i = 1, e.fluids_count do if e.has_fluid_segment(i) then r[#r + 1] = e.get_fluid_segment_id(i) end end; return r end
  local function neighbors(e) local r = {}; for _, L in pairs(e.fluidbox_neighbours) do for _, q in pairs(L) do for _, id in pairs(ids(q)) do r[#r + 1] = id end end end; return r end
  for _, e in pairs(s.find_entities_filtered{ position = { d.x + .5, d.y + .5 }, radius = .4, type = { "pipe", "pipe-to-ground" }, force = f }) do for _, id in pairs(ids(e)) do elapsed_seconds[id] = true end end
  if not next(elapsed_seconds) then return { l = {} } end
  local B = {}; for _, b in pairs(s.find_entities_filtered{ type = "pump", force = f }) do B[#B + 1] = neighbors(b) end
  repeat local extra_ones = false
    for _, V in pairs(B) do local si, no = false, false; for _, id in pairs(V) do if elapsed_seconds[id] then si = true else no = true end end
      if si and no then for _, id in pairs(V) do elapsed_seconds[id] = true end; extra_ones = true end end
    n = n + 1
  until not extra_ones or n > 200
  local r = {}
  for _, e in pairs(s.find_entities_filtered{ type = "assembling-machine", force = f }) do
    local q = e.get_recipe(); local makes_items = false; if q then for _, p in pairs(q.products) do if p.name == d.fluid_type then makes_items = true end end end
    if makes_items then for _, id in pairs(neighbors(e)) do if elapsed_seconds[id] then r[#r + 1] = { FL(e.position.x), FL(e.position.y) }; break end end end
  end
  return { l = r }
end

-- Remove our pieces and return their cost and contents to the bag.
local function tear_down(s, f, d)
  local n, broken_entities, b, is_outside = 0, 0, inventory_bag(), {}
  for _, p in pairs(d.components) do
    local dir = p[1] == "straight-rail" and p[4]
    is_outside[p[1] .. p[2] .. "," .. p[3] .. (dir and "d" .. dir % 8 or "")] = true; without_ghost(s, f, p[1], p[2], p[3], nil, nil, dir)
    local e = dir and s.find_entities_filtered{ name = p[1], position = { p[2], p[3] }, radius = .1, direction = dir }[1] or not dir and s.find_entity(p[1], { p[2], p[3] })      -- two rails share a position where tracks cross
    if d.undo then      -- refund pieces paid for at the start of a build that failed
      if e and e.force == f then e.destroy{ raise_destroy = true } end
      local q = { name = p[1], count = 1 }
      if b.insert(q) == 0 then b.resize(#b + 1); b.insert(q) end
      n = n + 1
    elseif e and e.force == f and e.type == "land-mine" then
      local item_quality = e.quality.name; if e.destroy{ raise_destroy = true } then return_mines(b, 1, item_quality); n = n + 1 end
    elseif e and e.force == f and e.can_be_destroyed() then
      -- A nearly full bag would lose what does not fit, and a chest alone can hold 48 stacks: then it goes through a spare inventory to the bag, the chests or the overflow
      local spare = b.count_empty_stacks() < 60 and game.create_inventory(200)
      if e.mine{ inventory = spare or b, force = true, raise_destroyed = true } then n = n + 1 else broken_entities = broken_entities + 1; e.destroy{ raise_destroy = true } end
      if spare then for k = 1, #spare do if spare[k].valid_for_read then tanks_used.return_items(s, f, spare[k]) end end spare.destroy() end
    end
  end
  for _, k in pairs{ "fallen_pieces", "useless_items" } do local l = {}; for _, q in pairs(storage[k] or {}) do local c = q.name .. q.x .. "," .. q.y; if not is_outside[c] and not (q.dir and is_outside[c .. "d" .. q.dir % 8]) then l[#l + 1] = q end end storage[k] = l end
  return { removed_items = n, broken_entities = broken_entities }
end

-- Gather by hand: mine ore or chop the trees nearest a point.
local function collect(s, f, d)
  d.amount_needed = math.min(d.amount_needed, inventory_bag().get_insertable_count(d.object_item)); if d.amount_needed <= 0 then return { n = 0, elapsed_secs = 0, fill_up = true } end      -- leave anything that cannot fit
  local missing_now, seg, location = d.amount_needed, 0, nil
  local speed_now = 0.5 * (1 + f.manual_mining_speed_modifier)
  local filter_spec = d.object_item == "wood" and { type = "tree", position = { d.x, d.y }, radius = 250 } or { type = "resource", position = { d.x, d.y }, radius = 400 }
  local l = {}
  for _, e in pairs(s.find_entities_filtered(filter_spec)) do
    local m = e.prototype.mineable_properties
    if (storage.explored_terrain or f.is_chunk_charted(s, { FL(e.position.x / 32), FL(e.position.y / 32) })) and not m.required_fluid and e.prototype.resource_category ~= "basic-fluid" then
      for _, p in pairs(m.products or {}) do if p.name == d.object_item then l[#l + 1] = { e = e, n = p.amount or p.amount_max or 1, t = m.mining_time, d = (e.position.x - d.x) ^ 2 + (e.position.y - d.y) ^ 2 } end end
    end
  end
  table.sort(l, function(a, b) return a.d < b.d end)
  for _, q in ipairs(l) do
    if missing_now <= 0 then break end
    location = location or { x = FL(q.e.position.x), y = FL(q.e.position.y) }
    if q.e.type == "resource" then local k = math.min(missing_now, q.e.amount); missing_now = missing_now - k; seg = seg + k * q.t / speed_now; count_items(f, "mine-entity", q.e.name, k)
      if k >= q.e.amount then q.e.deplete() else q.e.amount = q.e.amount - k end
    else missing_now = missing_now - q.n; seg = seg + q.t / speed_now; q.e.destroy() end
  end
  local n = d.amount_needed - missing_now      -- a tree yields all its wood even if less was requested
  if n > 0 then n = inventory_bag().insert{ name = d.object_item, count = n }; f.get_item_production_statistics(s).on_flow(d.object_item, n) end
  return { n = n, elapsed_secs = seg, location = location }
end

-- Handcrafted items count toward statistics and technologies.
local function point_toward(s, f, q)
  local new_ones = {}
  for i, n in pairs(q) do f.get_item_production_statistics(s).on_flow(i, n); for _, t in pairs(count_items(f, "craft-item", i, n)) do new_ones[#new_ones + 1] = t end end
  return new_ones
end

-- Handcraft items. The program has already checked the recipe and materials.
local function craft_item(s, f, d)
  local b, is_inside = inventory_bag(), {}
  for i, n in pairs(d.goes_out) do local k = b.insert{ name = i, count = n }; is_inside[i] = k; if k < n then for j, m in pairs(is_inside) do if m > 0 then b.remove{ name = j, count = m } end end return { fill_up = true } end end      -- check that the output fits before spending anything
  if d.check_that then for j, m in pairs(is_inside) do if m > 0 then b.remove{ name = j, count = m } end end return { ok = true } end
  charge_cost(s, f, d.spend)
  return { new_ones = point_toward(s, f, d.count_items) }
end

-- Is it worth replacing? Skip mining drills or pumpjacks with nothing left to extract beneath them.
local function serve(s, q)
  if q.entity_kind ~= "mining-drill" then return true end
  local p = prototypes.entity[q.name]; local r = p.get_mining_drill_radius(q.item_quality) or 1
  for _, m in pairs(s.find_entities_filtered{ type = "resource", area = { { q.x - r, q.y - r }, { q.x + r, q.y + r } } }) do
    if m.amount > 0 and (p.resource_categories or {})[m.prototype.resource_category] then return true end end
  return false
end
local function unusable(q) local l = storage.useless_items or {}; storage.useless_items = l; l[#l + 1] = { name = q.name, x = q.x, y = q.y }; if #l > 1000 then table.remove(l, 1) end end

-- Record everything needed to replace what enemies destroy.
script.on_event(defines.events.on_entity_died, function(ev)
  local e = ev.entity; tanks_used.dies(e); train_service.lost_amount(e); if e.force.name ~= "player" or not e.unit_number or e.type == "character" or e.surface.name ~= "nauvis" then return end      -- play only on Nauvis
  if e.type == "locomotive" or e.type == "cargo-wagon" or e.type == "fluid-wagon" then train_service.target_train(e) end
  if storage.enemy_attack and storage.enemy_attack[e.unit_number] then storage.enemy_attack[e.unit_number] = nil; storage.without_ghost = storage.without_ghost or {}; storage.without_ghost[e.unit_number] = true; return end
  local ok, r = pcall(function() return e.type == "assembling-machine" and e.get_recipe() or nil end); local l = storage.fallen_pieces or {}; storage.fallen_pieces = l
  local q = { name = e.name, entity_kind = e.type, x = e.position.x, y = e.position.y, dir = e.direction, recipe = ok and r and r.name or nil, connection_opening = e.type == "underground-belt" and e.belt_to_ground_type or nil, tick = game.tick, enemy_unit = ev.force and ev.force.name == "enemy" or e.type ~= "land-mine" and not ev.force and e.surface.count_entities_filtered{ force = "enemy", type = { "unit", "turret", "unit-spawner" }, position = e.position, radius = 40, limit = 1 } > 0 }
  if e.type == "train-stop" then q.name_text = e.backer_name; if e.trains_limit < 1000 then q.limit_value = e.trains_limit end end
  if e.type == "inserter" then q.pickup = { e.pickup_position.x - q.x, e.pickup_position.y - q.y }; q.drop = { e.drop_position.x - q.x, e.drop_position.y - q.y } end
  if e.type == "container" then local i = e.get_inventory(defines.inventory.chest); if i.supports_bar() and i.get_bar() <= #i then q.upper_cap = i.get_bar() end; q.coal_item = train_service.is_coal(e) or nil end
  if e.type == "mining-drill" then q.item_quality = e.quality.name end
  q.id = e.unit_number; if serve(e.surface, q) then l[#l + 1] = q; if #l > 10000 then table.remove(l, 1) end else unusable(q) end
  if not q.enemy_unit then return end
  local a = storage.enemy_attacks or {}; storage.enemy_attacks = a; a[#a + 1] = { q.x, q.y, game.tick, ev.cause and ev.cause.valid and ev.cause.force.name == "enemy" and ev.cause.name or nil }; if #a > 300 then table.remove(a, 1) end
  -- Count repeat attacks at each spot. Over 5 minutes without losses there marks a new attack.
  local z = storage.build_locations or {}; storage.build_locations = z; local k = FL(q.x / 32) .. "," .. FL(q.y / 32); local v = z[k] or {}; z[k] = v; local u = v[#v]
  if u and game.tick - u[2] < 18000 then u[2] = game.tick; u[3] = u[3] + 1 else v[#v + 1] = { game.tick, game.tick, 1 } end; if #v > 40 then table.remove(v, 1) end
end)
for _, n in pairs{ "on_player_mined_entity", "on_robot_mined_entity" } do script.on_event(defines.events[n], function(ev) train_service.lost_amount(ev.entity) end, { { filter = "type", type = "straight-rail" }, { filter = "type", type = "half-diagonal-rail" }, { filter = "type", type = "curved-rail-a" }, { filter = "type", type = "curved-rail-b" }, { filter = "type", type = "rail-signal" }, { filter = "type", type = "rail-chain-signal" } }) end
-- Leave a ghost to reserve the spot and let robots rebuild it. Reuse any ghost the game already placed.
script.on_event(defines.events.on_post_entity_died, function(ev)
  local g, q = ev.ghost, nil; if ev.force and not ev.unit_number then return end
  if storage.without_ghost and ev.unit_number and storage.without_ghost[ev.unit_number] then storage.without_ghost[ev.unit_number] = nil; if g and g.valid then g.destroy() end return end
  for i = #(storage.fallen_pieces or {}), 1, -1 do if storage.fallen_pieces[i].id == ev.unit_number then q = storage.fallen_pieces[i] break end end
  if not q then
    local l = storage.useless_items or {}; for i = #l, math.max(1, #l - 50), -1 do if g and g.valid and l[i].x == ev.position.x and l[i].y == ev.position.y then g.destroy() return end end
    return end
  if q.entity_kind == "locomotive" or q.entity_kind == "cargo-wagon" or q.entity_kind == "fluid-wagon" then if g and g.valid then g.destroy() end; return end
  if not (g and g.valid) then
    place_ghost(game.surfaces[ev.surface_index], q)
  end
end)
-- A missing piece of ours with a ghost still counts as missing if its record dropped off the list during a huge attack. Rebuild the record from the ghost.
local function remember_ghosts(s, f)
  local G = s.find_entities_filtered{ type = "entity-ghost", force = f }; if #G == 0 then return end
  local key_name = function(n, x, y, dir) return n .. x .. "," .. y .. (n == "straight-rail" and "d" .. (dir or 0) % 8 or "") end
  local l, already_now, loose_entities = storage.fallen_pieces or {}, {}, {}; for _, q in pairs(l) do already_now[key_name(q.name, q.x, q.y, q.dir)] = true end
  for _, g in pairs(G) do if not already_now[key_name(g.ghost_name, g.position.x, g.position.y, g.direction)] then loose_entities[#loose_entities + 1] = g end end
  if #loose_entities == 0 then return end
  local mine_set = {}; for _, F in pairs(run_log()) do for _, p in pairs(F.components or {}) do mine_set[p[1] .. p[2] .. "," .. p[3]] = true end end
  local v = {}
  for _, g in pairs(loose_entities) do local x, y = g.position.x, g.position.y
    if mine_set[g.ghost_name .. x .. "," .. y] then
      local q = { name = g.ghost_name, entity_kind = g.ghost_type, x = x, y = y, dir = g.direction, tick = 0, id = 0, enemy_unit = g.ghost_type ~= "land-mine" }
      if q.entity_kind == "assembling-machine" then pcall(function() local r = g.get_recipe(); q.recipe = r and r.name end) end
      if q.entity_kind == "underground-belt" then pcall(function() q.connection_opening = g.belt_to_ground_type end) end
      if q.entity_kind == "inserter" then pcall(function() local a, b = g.pickup_position, g.drop_position; q.pickup = { a.x - x, a.y - y }; q.drop = { b.x - x, b.y - y } end) end
      if q.entity_kind == "mining-drill" then pcall(function() q.item_quality = g.quality.name end) end
      v[#v + 1] = q
    end end
  if #v > 0 then for _, q in ipairs(l) do v[#v + 1] = q end storage.fallen_pieces = v end
end
-- What is still missing: drop the record if someone has already placed something there.
local function fallen_pieces(s, f, d)
  remember_ghosts(s, f)
  local l, found_ones = {}, {}; local pass_through = { ["straight-rail"] = 1, ["entity-ghost"] = 1, ["tile-ghost"] = 1, ["land-mine"] = 1, character = 1, ["construction-robot"] = 1, ["logistic-robot"] = 1, ["item-request-proxy"] = 1 }
  for _, q in pairs(storage.fallen_pieces or {}) do
    local available_space = q.entity_kind ~= "locomotive" and q.entity_kind ~= "cargo-wagon" and q.entity_kind ~= "fluid-wagon"
    if available_space and not serve(s, q) then available_space = false; without_ghost(s, f, q.name, q.x, q.y); unusable(q) end      -- it ran out afterward
    if available_space then
      local p = prototypes.entity[q.name]; local rail = q.entity_kind and q.entity_kind:find("rail")
      local w, h = p and math.max(.2, p.tile_width / 2 - .15) or .3, p and math.max(.2, p.tile_height / 2 - .15) or .3
      if not rail and (q.dir or 0) % 8 == 4 then w, h = h, w end
      for _, e in pairs(s.find_entities_filtered(rail and { position = { q.x, q.y }, radius = .3, force = f } or { area = { { q.x - w, q.y - h }, { q.x + w, q.y + h } }, force = f })) do
        if e.name == q.name and (e.type ~= "straight-rail" or e.direction == q.dir) or not pass_through[e.type] and q.entity_kind ~= "straight-rail" and not (q.entity_kind == "splitter" and e.type == "transport-belt" and e.direction == q.dir) then available_space = false end
      end
    end
    local k = q.name .. q.x .. "," .. q.y .. (q.entity_kind == "straight-rail" and "d" .. (q.dir or 0) % 8 or "")
    if available_space and not (d.forget and d.forget[q.name .. q.x .. "," .. q.y]) then
      if found_ones[k] then l[found_ones[k]] = q else l[#l + 1] = q; found_ones[k] = #l end
    end
  end
  storage.fallen_pieces = l; local a = {}; for _, q in pairs(storage.enemy_attacks or {}) do if game.tick - q[3] < 72000 then a[#a + 1] = q end end; local si = {}; for k, v in pairs(storage.build_locations or {}) do while v[1] and game.tick - v[1][2] > 648000 do table.remove(v, 1) end; if not v[1] then storage.build_locations[k] = nil else si[#si + 1] = { k, v } end end
  return { l = l, enemy_attacks = a, build_locations = si, useless_items = storage.useless_items or {} }
end

local function turret_entities(s, f, d)
  local l, vis, n, m, v, k, without_power, fluid_items = {}, {}, 0, 0, 0, 0, 0, {}
  local entity_kind = d.entity_kind or "ammo-turret"
  if d.en then for _, p in pairs(d.en) do for _, e in pairs(s.find_entities_filtered{ force = f, type = entity_kind, position = p, radius = .3 }) do if not vis[e.unit_number or e] then vis[e.unit_number or e] = true; l[#l + 1] = e end end end
  else l = s.find_entities_filtered{ force = f, type = entity_kind, area = d.area } end
  if entity_kind == "land-mine" then return { n = #l } end
  for _, e in pairs(l) do
    n = n + 1; k = k + (e.kills or 0)
    if entity_kind == "ammo-turret" then local c = e.get_inventory(defines.inventory.turret_ammo).get_item_count(); m = m + c; if c < 3 then v = v + 1 end
    elseif entity_kind == "fluid-turret" then local c = e.get_fluid(1); if c and c.amount > 0 then fluid_items[c.name] = (fluid_items[c.name] or 0) + 1 else v = v + 1 end
    elseif not e.is_connected_to_electric_network() or e.status == defines.entity_status.no_power or e.energy <= 0 then without_power = without_power + 1 end
  end
  return { n = n, ammo_rounds = m, empty_entries = v, dead = k, without_power = without_power, fluid_items = fluid_items }
end

-- Insert items by hand into labs, boilers, furnaces, or silos.
local ammo_range = { ["firearm-magazine"] = 1, ["piercing-rounds-magazine"] = 2, ["uranium-rounds-magazine"] = 3 }
local function put_in(s, f, d)
  local l, n = {}, 0
  if d.en then for _, p in pairs(d.en) do for _, e in pairs(s.find_entities_filtered{ force = f, type = d.entity_kinds, position = p, radius = .3 }) do l[#l + 1] = e end end
  elseif d.train_stop then l = train_service.coal_item(s, d.train_stop, d.coal_item); if #l == 0 then l = train_service.locomotive_units(s, d.train_stop) else for _, e in pairs(train_service.locomotive_units(s, d.train_stop)) do if e.get_fuel_inventory().is_empty() then l[#l + 1] = e end end end else for _, e in pairs(s.find_entities_filtered{ force = f, type = d.entity_kinds, area = d.area }) do l[#l + 1] = e end end
  local g, open_gap, fill_up, best_option, no_room, change_setting = {}, 0, false, false, false, {}
  local comb = (prototypes.item[d.object_item] and prototypes.item[d.object_item].fuel_value or 0) > 0
  local function input_port(e) return e.type == "rocket-silo" and e.get_inventory(defines.inventory.crafter_input) or e.type == "ammo-turret" and e.get_inventory(defines.inventory.turret_ammo) or e end
  local function count_items(e) return change_setting[e] and 0 or input_port(e).get_item_count(d.object_item) end
  for _, e in pairs(l) do
    local inv = input_port(e)
    if inv.can_insert{ name = d.object_item, count = 1 } then
      g[#g + 1] = e
      if e.type == "ammo-turret" then open_gap = open_gap + inv.get_insertable_count(d.object_item) end
    elseif d.change_setting and e.name == "gun-turret" and ammo_range[d.object_item] and inv[1].valid_for_read and ammo_range[inv[1].name] and inv[1].name ~= d.object_item then
      local p = inv[1]
      if ammo_range[d.object_item] < ammo_range[p.name] and p.count >= 5 then best_option = true
      elseif inventory_bag().get_insertable_count{ name = p.name, quality = p.quality.name } < p.count then no_room = true
      else change_setting[e] = true; g[#g + 1] = e; open_gap = open_gap + prototypes.item[d.object_item].stack_size end
    elseif inv.get_item_count(d.object_item) > 0 or (e.type == "ammo-turret" and not inv.is_empty()) or (e.type == "container" and not e.get_inventory(defines.inventory.chest).is_empty()) or (comb and e.get_fuel_inventory() and not e.get_fuel_inventory().is_empty()) then
      fill_up = true
    end
  end
  if d.check_that then return { build_locations = #l, fit_inside = #g, open_gap = open_gap, fill_up = fill_up, best_option = best_option, no_room = no_room } end
  local found_ones = d.paid_amount and d.amount_needed or math.min(d.amount_needed, craft_materials(s, f)[d.object_item] or 0)
  if d.per_turret then found_ones = math.min(found_ones, #g * d.per_turret) end
  local u, toc, dev = {}, {}, {}; for _, e in pairs(g) do u[#u + 1] = e end
  while n < found_ones and #u > 0 do      -- fill the emptiest first and send overflow to any that still have room
    table.sort(u, function(a, b) return count_items(a) < count_items(b) end)
    local m, j = count_items(u[1]), 1
    while j < #u and count_items(u[j + 1]) == m do j = j + 1 end
    local goal_point = j < #u and math.min(found_ones - n, j * (count_items(u[j + 1]) - m)) or (found_ones - n)
    local sig, supplied_items = {}, 0
    for i = 1, j do
      local e = u[i]; local inv = input_port(e); local k = math.min(math.ceil((goal_point - supplied_items) / (j - i + 1)), goal_point - supplied_items)
      if k > 0 and change_setting[e] then
        local p = inv[1]; local name_text, total = p.name, p.count
        local returned_item = inventory_bag().get_insertable_count{ name = name_text, quality = p.quality.name } >= total and inventory_bag().insert(p) or 0
        if returned_item == total then p.clear(); change_setting[e] = nil
        else if returned_item > 0 then p.count = total - returned_item end; no_room = true; k = 0 end
        if returned_item > 0 then dev[name_text] = (dev[name_text] or 0) + returned_item end
      end
      local c = k > 0 and inv.insert{ name = d.object_item, count = k } or 0
      n = n + c; supplied_items = supplied_items + c; if c > 0 then toc[e.unit_number or e] = true end
      if c == k and inv.can_insert{ name = d.object_item, count = 1 } then sig[#sig + 1] = e end
    end
    for i = j + 1, #u do sig[#sig + 1] = u[i] end
    u = sig
  end
  local sit, run_all = 0, true; for _ in pairs(toc) do sit = sit + 1 end
  for _, e in pairs(g) do if input_port(e).can_insert{ name = d.object_item, count = 1 } then run_all = false break end end
  if n > 0 and not d.paid_amount then charge_cost(s, f, { [d.object_item] = n }) end
  if n > 0 and d.train_stop then train_service.fuel_material(s, d, d.object_item) end
  if d.paid_amount and n < d.amount_needed then inventory_bag().insert{ name = d.object_item, count = d.amount_needed - n } end      -- refund anything paid for that did not fit
  return { n = n, build_locations = sit, present_items = #l, fill_up = run_all and not no_room, returned_amount = dev, no_room = no_room }
end

local function attack_status(s, f, d)
  if d.tanks_used then return tanks_used.current_status() end
  local v, cb, r, u = 0, 0, 0, 0
  for id, e in pairs(storage.enemy_attack or {}) do
    if e and e.valid and e.name ~= "tank" then
      v = v + 1
      if e.get_inventory(defines.inventory.turret_ammo).get_item_count() > 0 then cb = cb + 1 end
      if r == 0 and s.count_entities_filtered{ force = "enemy", type = { "unit", "turret", "unit-spawner" }, position = e.position, radius = 18, limit = 1 } > 0 then r = 1 end
      if u == 0 and s.count_entities_filtered{ force = "enemy", type = "unit", position = e.position, radius = 18, limit = 1 } > 0 then u = 1 end
    elseif not (e and e.valid) then storage.enemy_attack[id] = nil end
  end
  return { v = v, cb = cb, r = r, u = u }
end

local function collect_attack(s, f, d)
  if d.tanks_used then return tanks_used.fin() end
  local b, n, before_state, after_state, dev = inventory_bag(), 0, {}, {}, {}
  for _, i in pairs(b.get_contents()) do if i.quality == "normal" then before_state[i.name] = (before_state[i.name] or 0) + i.count end end
  local a = storage.enemy_attack or {}; storage.enemy_attack = {}
  for id, e in pairs(a) do
    if e and e.valid and e.force == f then
      if e.name == "tank" then storage.enemy_attack[id] = e
      elseif e.mine{ inventory = b, force = true, raise_destroyed = true } then n = n + 1 else e.destroy{ raise_destroy = true } end
    end
  end
  if d.fin and not next(storage.enemy_attack) then storage.enemy_attack = nil; storage.without_ghost = nil end
  for _, i in pairs(b.get_contents()) do if i.quality == "normal" then after_state[i.name] = (after_state[i.name] or 0) + i.count end end
  for k, v in pairs(after_state) do local dif = v - (before_state[k] or 0); if dif > 0 then dev[k] = dif end end
  return { n = n, returned_amount = dev }
end

local function handcraft(completed_tasks, timings_list)
  local current_value, l, n, s = game.tick, {}, {}, {}; local from_site = current_value - 216000
  for _, q in ipairs(storage.handcraft or {}) do
    if q.fin > from_site then
      l[#l + 1] = q; local build_section = math.min(1, (q.fin - from_site) / math.max(1, q.fin - q.ini))
      for i, t in pairs(q.timings_list) do s[i] = (s[i] or 0) + t * build_section; n[i] = (n[i] or 0) + q.completed_tasks[i] * build_section end
    end
  end
  if timings_list and next(timings_list) then
    local total = 0; for _, t in pairs(timings_list) do total = total + t end
    l[#l + 1] = { ini = current_value - total * 60, fin = current_value, completed_tasks = completed_tasks, timings_list = timings_list }
  end
  storage.handcraft = l; local total = 0; for _, t in pairs(s) do total = total + t end
  return { elapsed_secs = total, completed_tasks = n, timings_list = s }
end

local function con(fn) return function(j)
  local d = helpers.json_to_table(j or "{}")
  return helpers.table_to_json(fn(game.surfaces[d.map_surface or "nauvis"], game.forces[d.force_name or "player"], d))
end end

remote.add_interface("companero_ia", {
  station_blueprints = con(function(s, f, d) return blueprint_library.item_list(d) end), place_blueprint_plan = con(function(s, f, d) return blueprint_library.add_piece(s, f, d, clear_area) end), remove_blueprint = con(blueprint_library.remove_one), validate_blueprint = con(function() return blueprint_library.acceptable(script) end), record = con(function(s, f, d) return blueprint_library.record(d) end),
  target_area = con(terrain.target_area), fits_here = con(terrain.fits_here), components = con(components), tear_down = con(tear_down), collect = con(collect), fallen_pieces = con(fallen_pieces), turret_entities = con(turret_entities), fluid_owner = con(fluid_owner), lit_lamp = con(lit_lamp), flow_jam = con(flow_jam), item_remnants = con(item_remnants), attack_status = con(attack_status), collect_attack = con(collect_attack), craft_item = con(craft_item), put_in = con(put_in),
  tank_plan = con(tanks_used.plan), place_tanks = con(tanks_used.place_entity), activate_tanks = con(tanks_used.activate),
  train_service = con(function(s, f, d) return train_service.place_item(s, f, d, craft_materials, charge_cost, inventory_bag()) end), check_train = con(train_service.check_again), whole_layout_fits = con(train_service.whole_layout_fits), previous_rail_signals = con(train_service.previous_rail_signals), change_rail_signals = con(function(s, f, d) return train_service.change_rail_signals(s, f, d, inventory_bag(), charge_cost) end), remove_train = con(function(s, f, d) return train_service.remove_entity(s, d, inventory_bag()) end),
  repair_trains = con(function(s, f, d) return train_service.repair_site(s, f, d, inventory_bag()) end),
  craft_materials = con(function(s, f) return craft_materials(s, f) end),
  charge_cost = con(function(s, f, d) local r = charge_cost(s, f, d.q, d.tanks_used); local b = inventory_bag() for i, n in pairs(d.goes_out or {}) do local k = b.insert{ name = i, count = n } if k < n then for _, e in pairs(chest_entities(s, f)) do if k >= n then break end k = k + e.insert{ name = i, count = n - k } end end end if d.timings_list then handcraft(d.count_items, d.timings_list) end return { missing_now = r.missing_now, health_value = r.health_value, new_ones = point_toward(s, f, d.count_items or {}) } end),
  handcraft = con(function() return handcraft() end),
  -- On a fresh map without players, explore the starting area as a new player would.
  begin = con(function(s, f)
    inventory_bag(); if #game.players > 0 or storage.explored_terrain then return { ok = true } end
    storage.explored_terrain = true; s.request_to_generate_chunks({ 0, 0 }, 9); s.force_generate_chunk_requests(); f.chart(s, { { -280, -280 }, { 280, 280 } }); return { ok = true, new_entry = true }
  end),
  -- For comparing saves: research completed (in standard lab minutes) and total science packs consumed.
  measurement = con(function(s, f)
    local t = 0
    for _, x in pairs(f.technologies) do if not x.prototype.research_trigger then
      local p = x.researched and 1 or (f.current_research and f.current_research.name == x.name and f.research_progress or x.saved_progress or 0)
      t = t + p * x.research_unit_count * x.research_unit_energy / 3600
    end end
    local q = {}; for n, c in pairs(f.get_item_production_statistics(s).output_counts) do if n:find("science%-pack$") then q[n] = c end end
    return { tick = game.tick, work_done = t, science_packs = q }
  end),
  explored_terrain = function() return storage.explored_terrain or false end,
  completed_work = function() return storage.completed_work or {} end,
  scans = function() return storage.scans or 0 end,
  -- The factory registry is stored in the save itself.
  run_log = function(j) if j then storage.run_log = j end return storage.run_log or "{}" end,
  -- Resource patch names and how much ore they held when first seen.
  ore_deposits = function(j) if j then storage.ore_deposits = j end return storage.ore_deposits or "{}" end,
  -- Cross-check the numbers if the calculator mod is installed.
  calculate_rates = con(function(s, f, d)
    return calculator and calculator(s, f, d) or { error = "no calculator" }
  end),
})

-- Radars work without players, but the game does not reveal the map. A new map treats generated chunks as explored, so generate the chunks they scan.
script.on_event(defines.events.on_sector_scanned, function(e)
  storage.scans = (storage.scans or 0) + 1
  if storage.explored_terrain and #game.connected_players == 0 and e.radar.valid and e.radar.surface.name == "nauvis" then e.radar.surface.request_to_generate_chunks({ e.chunk_position.x * 32 + 16, e.chunk_position.y * 32 + 16 }, 0) end
end)
