-- Trains: place, check, and remove a line with a single train on its own track.
local M = {}
local RAILS = { ["straight-rail"] = 1, ["half-diagonal-rail"] = 1, ["curved-rail-a"] = 1, ["curved-rail-b"] = 1 }
local ROLLING_STOCK = { "locomotive", "cargo-wagon", "fluid-wagon", "artillery-wagon" }
local function train_stop(s, xy) return s.find_entities_filtered{ position = xy, radius = 0.5, type = "train-stop" }[1] end

local function line_name(t)
  local h = t and t.valid and t.schedule; local a, b = h and h.records[1], h and h.records[2]
  local p = a and a.station and a.station:match("^(F%d+ .+) load$")
  return p and b and b.station == p .. " unload" and p:match("^F%d+") or nil
end
local function point_rolling_stock(n, trains)
  storage.line_rolling_stock = storage.line_rolling_stock or {}; local l = {}; storage.line_rolling_stock[n] = l
  for _, t in pairs(trains) do for _, e in pairs(t.carriages) do l[#l + 1] = e end end
end
-- An existing train can split into several, leaving some parts without a schedule.
function M.target_train(e)
  local n = line_name(e.train)
  if n and not (storage.line_rolling_stock or {})[n] then
    local l = {}; for _, t in pairs(game.train_manager.get_trains{ surface = e.surface, force = e.force }) do if line_name(t) == n then l[#l + 1] = t end end
    point_rolling_stock(n, l)
  end
end
local function find_rolling_stock(s, f, text_lines)
  local entity_groups, rolling_stock, has_old_ones = {}, {}, false
  for n in pairs(text_lines) do
    local l = (storage.line_rolling_stock or {})[n]; entity_groups[n], rolling_stock[n] = {}, {}
    if not l then has_old_ones = true end
    for _, e in pairs(l or {}) do if e.valid and e.surface == s and e.force == f then
      rolling_stock[n][e.unit_number] = true; local t = e.train; if t then entity_groups[n][t.id] = t end
    end end
  end
  if has_old_ones then for _, t in pairs(game.train_manager.get_trains{ surface = s, force = f }) do
    local n = line_name(t)
    if entity_groups[n] and not (storage.line_rolling_stock or {})[n] then
      entity_groups[n][t.id] = t; for _, e in pairs(t.carriages) do rolling_stock[n][e.unit_number] = true end
    end
  end end
  return entity_groups, rolling_stock
end
local function missing_rolling_stock(d, its_own_items, rolling_stock)
  local good_entries, item_remnants, n, l, w, foreign_entity = {}, {}, 0, 0, 0, false
  for k, t in pairs(its_own_items) do
    local ll, ww, another_item = 0, 0, false
    for _, e in pairs(t.carriages) do
      if rolling_stock and not rolling_stock[e.unit_number] then another_item = true
      elseif e.name == "locomotive" then ll = ll + 1
      elseif e.name == d.train_wagon then ww = ww + 1 end
    end
    if not another_item and ll == 2 and ww == d.train_wagons and #t.carriages == ll + ww then good_entries[k] = t; n = n + 1
    else item_remnants[k] = t; l = l + ll; w = w + ww; foreign_entity = foreign_entity or another_item or #t.carriages ~= ll + ww end
  end
  n = d.amount_needed - n
  local q = {}; if 2 * n > l then q.locomotive = 2 * n - l end; if d.train_wagons * n > w then q[d.train_wagon] = d.train_wagons * n - w end
  return n, q, good_entries, item_remnants, foreign_entity or l > 2 * n or w > d.train_wagons * n
end

-- Trains for these lines, wherever they are: trains that stop or are scheduled to stop at their stations, even if the track or station is gone.
local function from_lines(s, stopped_ones, entity_names)
  local l = {}
  for _, xy in pairs(stopped_ones or {}) do local a = train_stop(s, xy); for _, t in pairs(a and a.get_train_stop_trains() or {}) do l[t.id] = t end end
  if entity_names and #entity_names > 0 then for _, t in pairs(game.train_manager.get_trains{ surface = s }) do for _, r in pairs(t.schedule and t.schedule.records or {}) do for _, p in pairs(entity_names) do
    if r.station and r.station:sub(1, #p + 1) == p .. " " then l[t.id] = t end end end end end
  return l
end
-- Stop a train immediately and record that we stopped it, so it can resume once everything checks out.
local function brake(t) storage.stopped_trains = storage.stopped_trains or {}; if not t.manual_mode then storage.stopped_trains[t.id] = true; t.manual_mode = true; t.speed = 0 end end
-- Stop trains the instant a rail or signal on one of our lines is lost, without waiting for the next check.
local function watch_area(seen_entries, trains)
  storage.rail_segments = storage.rail_segments or {}; storage.our_entities = storage.our_entities or {}
  for k, r in pairs(seen_entries) do storage.rail_segments[k] = true; for _, d in pairs(defines.rail_direction) do for _, e in pairs{ r.get_rail_segment_signal(d, true), r.get_rail_segment_signal(d, false) } do if e then storage.rail_segments[e.unit_number] = true end end end end
  for k in pairs(trains) do storage.our_entities[k] = true end
end
function M.lost_amount(e)
  if not (e.unit_number and (storage.rail_segments or {})[e.unit_number]) then return end
  storage.rail_segments[e.unit_number] = nil
  for _, t in pairs(game.train_manager.get_trains{ surface = e.surface }) do if storage.our_entities[t.id] then brake(t) end end
end

-- Traverse all track connected to a train stop. Return the pieces, their count, how many rails from other tracks cross them, and trains on the track.
local function red(s, p, cutoffs)
  local seen_entries, pending_queue, n, foreign_entities = {}, {}, 0, 0
  if p and p.connected_rail then pending_queue[1] = p.connected_rail end
  while #pending_queue > 0 do
    local r = table.remove(pending_queue)
    if not seen_entries[r.unit_number] then
      seen_entries[r.unit_number] = r; n = n + 1
      for _, d in pairs(defines.rail_direction) do for _, c in pairs(defines.rail_connection_direction) do if c ~= defines.rail_connection_direction.none then
        local k = r.get_connected_rail{ rail_direction = d, rail_connection_direction = c }; if k then pending_queue[#pending_queue + 1] = k end
      end end end
    end
  end
  local pass_through = {}; for _, c in pairs(cutoffs or {}) do for _, q in pairs(s.find_entities_filtered{ name = "straight-rail", position = c, radius = .3 }) do if not seen_entries[q.unit_number] then pass_through[#pass_through + 1] = q end end end      -- tracks that intentionally cross
  local seen_one = {}
  for _, r in pairs(seen_entries) do for _, k in pairs(r.get_rail_segment_overlaps()) do if not seen_entries[k.unit_number] and not seen_one[k.unit_number] then
    seen_one[k.unit_number] = true; local good_entries = false; for _, q in pairs(pass_through) do if k.is_rail_in_same_rail_segment_as(q) then good_entries = true end end
    if not good_entries then foreign_entities = foreign_entities + 1 end
  end end end
  local trains = {}
  for _, t in pairs(game.train_manager.get_trains{ surface = s }) do
    for _, e in pairs{ t.front_end, t.back_end } do if e and e.rail and seen_entries[e.rail.unit_number] then trains[t.id] = t end end
  end
  return seen_entries, n, foreign_entities, trains
end

-- Check whether the game would accept all pieces and return any blocked positions.
function M.whole_layout_fits(s, f, d)
  local wrong_ones = {}
  for _, e in ipairs(d.ents) do if e.name ~= "train-stop" and not s.can_place_entity{ name = e.name, position = { e.x, e.y }, direction = e.dir, force = f, build_check_type = defines.build_check_type.manual_ghost, forced = true } then wrong_ones[#wrong_ones + 1] = { e.x, e.y } end end
  return { wrong_ones = wrong_ones }
end

-- Signals for those tracks and how many do not control a track.
local function rail_signals(s, seen_entries)
  local n, m, seen_one = 0, 0, {}
  for _, r in pairs(seen_entries) do for _, e in pairs(s.find_entities_filtered{ position = r.position, radius = 5, type = { "rail-signal", "rail-chain-signal" } }) do if not seen_one[e.unit_number] then
    seen_one[e.unit_number] = true; local belongs_to_it = false; for _, k in pairs(e.get_connected_rails()) do if seen_entries[k.unit_number] then belongs_to_it = true end end
    if belongs_to_it then n = n + 1 elseif #e.get_connected_rails() == 0 then m = m + 1 end
  end end end
  return n, m
end
-- Check whether the network matches the build. Return "" or a description of the mismatch.
local function matches_up(s, seen_entries, n, foreign_entities, trains, d, planned_entities)
  local t = 0; for _ in pairs(trains) do t = t + 1 end
  local se, loose_entities = rail_signals(s, seen_entries)
  if n ~= d.rail_tracks then return n .. " pieces of track instead of " .. d.rail_tracks end
  if foreign_entities > 0 then return "another track crosses it" end
  if se ~= d.rail_signals or loose_entities > 0 then return se .. " working signals instead of " .. d.rail_signals end
  for _, c in pairs(d.rail_chains or {}) do if s.count_entities_filtered{ name = "rail-chain-signal", position = c, radius = .3, limit = 1 } == 0 then return "the chain signal at " .. c[1] .. "," .. c[2] .. " is gone or is now a normal one" end end
  local nt = planned_entities or d.trains
  if t ~= nt then return t .. " trains instead of " .. nt end
  return ""
end

local function train_schedule(d, a, b, i)
  local train_trip = { type = "fuel_item_count_all", compare_type = "and", condition = { comparator = ">=", first_signal = { type = "item", name = d.fuel }, constant = (d.fuel == "coal" or d.fuel == "wood") and 10 or 2 } }      -- stay put until there is enough fuel for the trip
  local fluid_type = d.fluid_type or d.train_wagon == "fluid-wagon"
  local something_found = { type = fluid_type and "fluid_count" or "item_count", compare_type = "and", condition = { comparator = ">", first_signal = { type = fluid_type and "fluid" or "item", name = d.item }, constant = 0 } }
  return { current = i, records = {
    { station = a.backer_name, wait_conditions = { { type = "full", compare_type = "or" }, train_trip, { type = "time", compare_type = "or", ticks = 3600 }, something_found, train_trip } },
    { station = b.backer_name, wait_conditions = { { type = "empty", compare_type = "or" } } } } }
end

local function place_rolling_stock(s, f, item_list, completed_items)
  local t
  for _, c in ipairs(item_list) do
    local e = s.create_entity{ name = c[1], position = { c[2], c[3] }, direction = c[4], force = f, raise_built = true }
    if not e then return nil, "the train does not fit in the station" end
    completed_items[#completed_items + 1] = e; t = e.train
  end
  if not t or #t.carriages ~= #item_list then return nil, "the wagons did not join" end
  for j = #completed_items - #item_list + 1, #completed_items do if completed_items[j].train ~= t then return nil, "the wagons did not join" end end
  return t
end

function M.place_item(s, f, d, craft_materials, charge_cost, inventory_bag)
  for _, c in pairs(d.clear_area) do for _, a in pairs(s.find_entities_filtered{ area = { { c[1] - .6, c[2] - .6 }, { c[1] + 1.6, c[2] + 1.6 } }, type = { "tree", "simple-entity" } }) do a.destroy() end end
  local a, b, completed_items = train_stop(s, d.load_amount.xy), train_stop(s, d.unload_cargo.xy), {}
  local function fails_check(wrong_ones)      -- refund the cost to the bag
    for _, e in pairs(completed_items) do if e.valid then e.destroy{ raise_destroy = true } end end
    for _, l in pairs{ d.rolling_stock, d.second_one } do for _, c in pairs(l) do inventory_bag.insert{ name = c[1], count = 1 } end end
    return { ok = false, wrong_ones = wrong_ones }
  end
  if not (a and b and a.connected_rail and b.connected_rail) then return fails_check("a station is not joined to the track") end
  a.backer_name = d.load_amount.name_text; b.backer_name = d.unload_cargo.name_text
  local seen_entries, n, foreign_entities, other_items = red(s, a, d.red and d.red.cutoffs)
  if not seen_entries[b.connected_rail.unit_number] then return fails_check("the track is not continuous between the two stations") end
  if d.red then local m = matches_up(s, seen_entries, n, foreign_entities, other_items, d.red); if m ~= "" then return fails_check(m) end
  else
    if n ~= d.rail_tracks then return fails_check("the track is joined to another one") end
    if foreign_entities > 0 then return fails_check("the track crosses another one") end
    if next(other_items) then return fails_check("there is already a train on it") end
  end
  local trains = {}
  for i, l in ipairs{ d.rolling_stock, d.second_one } do
    local t, wrong_ones = place_rolling_stock(s, f, l, completed_items); if not t then return fails_check(wrong_ones) end
    trains[i] = t
  end
  local found_ones, placed_entity = craft_materials(s, f)[d.fuel] or 0, 0
  for _, t in pairs(trains) do for _, e in pairs(t.carriages) do if e.type == "locomotive" then placed_entity = placed_entity + e.insert{ name = d.fuel, count = math.min(150, math.floor(found_ones / 2 / #trains)) } end end end
  charge_cost(s, f, { [d.fuel] = placed_entity })
  storage.coal_item = storage.coal_item or {}
  for _, c in pairs(d.coal_item or {}) do local e = s.find_entities_filtered{ position = c, radius = .3, type = "container" }[1]; if e then storage.coal_item[e.unit_number] = true end end
  found_ones = craft_materials(s, f)[d.fuel] or 0; local put_down = 0
  for _, e in pairs(M.coal_item(s, d.load_amount.xy, d.coal_item)) do local k = math.min(600, math.floor(found_ones / 4), found_ones - put_down); if k > 0 then put_down = put_down + e.insert{ name = d.fuel, count = k } end end
  if put_down > 0 then charge_cost(s, f, { [d.fuel] = put_down }); placed_entity = placed_entity + put_down end
  if d.red then a.trains_limit = 2; b.trains_limit = 2 end
  for _, c in pairs(d.chest_entities) do local e = s.find_entities_filtered{ position = c, radius = .3, type = "container" }[1]; if e then e.get_inventory(defines.inventory.chest).set_bar(5) end end      -- keep few slots so material arrives sooner and does not sit in storage
  for i, t in ipairs(trains) do t.schedule = train_schedule(d, a, b, i); t.manual_mode = false end
  local name_text = line_name(trains[1]); if name_text then point_rolling_stock(name_text, trains) end
  local ids = {}; for _, t in pairs(trains) do ids[t.id] = t end; watch_area(seen_entries, ids)
  if d.fluid_type then return { ok = true, fuel = placed_entity } end
  local open_gap = 0; for _, w in pairs(trains[1].cargo_wagons) do open_gap = #w.get_inventory(defines.inventory.cargo_wagon) end
  return { ok = true, fuel = placed_entity, pile = prototypes.item[d.item].stack_size, open_gaps = open_gap }
end

-- Signals controlling these rails must be chain signals at crossings. Return the rail signals and positions with no signal.
-- The game only reports a block's exit signal. The entrance signal is beside its other end.
function M.previous_rail_signals(s, f, d)
  local l, seen_one, missing_items = {}, {}, {}
  -- the signal on the neighboring track is also close but leaves this track unprotected: use one on this rail or the next
  local function belongs_to_it(e, r)
    for _, k in pairs(e.get_connected_rails()) do
      if k == r then return true end
      for _, a in pairs(defines.rail_direction) do for _, c in pairs(defines.rail_connection_direction) do if c ~= defines.rail_connection_direction.none and k.get_connected_rail{ rail_direction = a, rail_connection_direction = c } == r then return true end end end
    end
    return false
  end
  for _, p in pairs(d.points) do for _, r in pairs(s.find_entities_filtered{ name = "straight-rail", position = p, radius = .3 }) do
    local output_port, found_ones = {}, false
    for _, k in pairs(defines.rail_direction) do local e = r.get_rail_segment_signal(k, false); if e then output_port[e.unit_number] = true end end
    for _, k in pairs(defines.rail_direction) do
      local fin = r.get_rail_segment_end(k)
      for _, e in pairs(s.find_entities_filtered{ type = { "rail-signal", "rail-chain-signal" }, position = fin.position, radius = 3.5 }) do if not output_port[e.unit_number] and belongs_to_it(e, fin) then
        found_ones = true; if e.name == "rail-signal" and not seen_one[e.unit_number] then seen_one[e.unit_number] = true; l[#l + 1] = { e.position.x, e.position.y, e.direction } end
      end end
    end
    if not found_ones then missing_items[#missing_items + 1] = { r.position.x, r.position.y } end
  end end
  return { s = l, missing_items = missing_items }
end
function M.change_rail_signals(s, f, d, b, charge_cost)
  local completed_tasks = {}
  for _, q in pairs(d.s) do
    local e = s.find_entities_filtered{ type = { "rail-signal", "rail-chain-signal" }, position = { q[1], q[2] }, radius = .3 }[1]
    if e and e.name ~= d.name_text then
      local era = e.name; e.mine{ inventory = b, force = true }
      if s.create_entity{ name = d.name_text, position = { q[1], q[2] }, direction = q[3], force = f } then completed_tasks[#completed_tasks + 1] = q
      elseif s.create_entity{ name = era, position = { q[1], q[2] }, direction = q[3], force = f } then b.remove{ name = era, count = 1 } end      -- use the previous signal if it is the only one available
    end
  end
  if d.pay_cost and #completed_tasks > 0 then charge_cost(s, f, { [d.name_text] = #completed_tasks }) end
  return { completed_tasks = completed_tasks }
end

-- Station fuel chests are excluded from storage. Their contents are reserved for the locomotives.
function M.is_coal(e) return (storage.coal_item or {})[e.unit_number] == true end
-- item_list: the two chests for this station. For older lines without a list, use the nearest two from this station and exclude its neighbor.
function M.coal_item(s, xy, item_list)
  local l = {}
  if item_list and #item_list > 0 then for _, c in pairs(item_list) do for _, e in pairs(s.find_entities_filtered{ position = c, radius = .3, type = "container" }) do if M.is_coal(e) then l[#l + 1] = e end end end return l end
  for _, e in pairs(s.find_entities_filtered{ position = xy, radius = 34, type = "container" }) do if M.is_coal(e) then l[#l + 1] = e end end
  local function far_side(e) return (e.position.x - xy[1]) ^ 2 + (e.position.y - xy[2]) ^ 2 end
  table.sort(l, function(a, b) return far_side(a) < far_side(b) end); return { l[1], l[2] }
end
-- Trains wait for the fuel type they are fed. Update their schedule if the fuel type changes.
function M.fuel_material(s, d, item)
  for _, t in pairs(from_lines(s, { d.train_stop }, d.name_text and { d.name_text })) do
    local h, another_item = t.schedule, false
    for _, r in pairs(h and h.records or {}) do for _, w in pairs(r.wait_conditions or {}) do if w.type == "fuel_item_count_all" and w.condition.first_signal.name ~= item then
      another_item = true; w.condition.first_signal = { type = "item", name = item }; w.condition.constant = (item == "coal" or item == "wood") and 10 or 2 end end end
    if another_item then t.schedule = h end
  end
end

local function repair_plan(s, f, d, R, n, entity_groups, rolling_stock)
  local amount_needed, missing_items, good_entries, item_remnants, foreign_entity = missing_rolling_stock(d, entity_groups[n], rolling_stock[n])
  if amount_needed <= 0 then return end
  local function wrong_ones(m) return { wrong_ones = "its train cannot be put back: " .. m } end
  if foreign_entity then return wrong_ones("its remaining carriages are mixed with another train; uncouple those carriages and use repair again") end
  local a, b = train_stop(s, d.train_stop), d.unload_cargo and train_stop(s, d.unload_cargo)
  if not (a and b and a.force == f and b.force == f and a.connected_rail and b.connected_rail) then return wrong_ones("a station is missing or disconnected; restore both stops and their track, then use repair again") end
  local title_text = n .. " " .. d.item
  if a.backer_name ~= title_text .. " load" or b.backer_name ~= title_text .. " unload" then return wrong_ones("a station was renamed; restore the line's load and unload station names, then use repair again") end
  if (a.direction ~= 4 and a.direction ~= 12) or (b.direction ~= 4 and b.direction ~= 12) then return wrong_ones("a station faces the wrong way; restore the original stop orientation, then use repair again") end
  local seen_entries, components, rail_crossings, on_rail = red(s, a, R and R.cutoffs)
  local broken_one, planned_entities, total = "", {}, 0
  for _, name_text in ipairs(R and R.entity_names or { n }) do
    for k, t in pairs(entity_groups[name_text]) do
      if not on_rail[k] then return wrong_ones("one of the line's or network's trains is off its track; return it to the track and use repair again") end
      for _, e in pairs(t.carriages) do if not rolling_stock[name_text][e.unit_number] then
        return wrong_ones("a network train is coupled to another line's or the player's carriage; uncouple it and use repair again")
      end end
      if not planned_entities[k] then planned_entities[k] = true; total = total + 1 end
    end
  end
  for k in pairs(on_rail) do if not planned_entities[k] then return wrong_ones("another train is on the track; move it away and use repair again") end end
  if not seen_entries[b.connected_rail.unit_number] then broken_one = "the track is not continuous between the two stations"
  elseif R then
    -- Only debit missing or split trains from known lines. Check rails and signals as during construction.
    broken_one = matches_up(s, seen_entries, components, rail_crossings, on_rail, R, total)
  elseif components ~= d.rail_tracks then broken_one = components .. " pieces of track instead of " .. d.rail_tracks
  elseif rail_crossings > 0 then broken_one = "the track crosses another one" end
  if broken_one ~= "" then return wrong_ones(broken_one .. "; restore the original track and signals, then use repair again") end
  for _, t in pairs(item_remnants) do if #t.passengers > 0 then return wrong_ones("someone is riding in its remaining carriages; have them get off and use repair again") end end
  -- An intact train can be stopped at either station, so use whichever is free.
  local remove_beforehand, spaces, occupied_one = false, {}, nil
  for i, p in ipairs{ a, b } do if #spaces < amount_needed then
    local available_space, remainder = true, false
    local x, y = p.position.x, p.position.y; local sgn = p.direction == 12 and 1 or -1
    local x2, yy = x + sgn * 32, y + sgn * 2
    for _, e in pairs(s.find_entities_filtered{ type = ROLLING_STOCK, area = { { math.min(x, x2) - 2, yy - 1 }, { math.max(x, x2) + 2, yy + 1 } } }) do
      if e.train and item_remnants[e.train.id] then remainder = true else available_space = false end
    end
    if available_space then spaces[#spaces + 1] = i; remove_beforehand = remove_beforehand or remainder else occupied_one = occupied_one or (i == 1 and "the loading" or "the unloading") end
  end end
  if #spaces < amount_needed then return wrong_ones((occupied_one or "a") .. " station is occupied; clear it and use repair again") end
  return { amount_needed = amount_needed, missing_items = missing_items, spaces = spaces, dirs = { a.direction, b.direction } }, a, b, seen_entries, good_entries, item_remnants, remove_beforehand
end

function M.repair_site(s, f, d, inventory_bag)
  local entity_groups, rolling_stock = find_rolling_stock(s, f, d.text_lines)
  if not d.name_text then
    local r = {}
    for n, l in pairs(d.text_lines) do r[n] = repair_plan(s, f, l, l.red and d.rail_network[l.red], n, entity_groups, rolling_stock) end
    return r
  end
  local n = d.name_text; local l = d.text_lines[n]
  local R = l.red and d.rail_network[l.red]
  local p, a, b, seen_entries, good_entries, item_remnants, remove_beforehand = repair_plan(s, f, l, R, n, entity_groups, rolling_stock)
  if not p then return { wrong_ones = "its train no longer needs those parts; use repair again if needed" } end
  if p.wrong_ones then return p end
  if p.amount_needed ~= d.amount_needed or p.dirs[1] ~= d.dirs[1] or p.dirs[2] ~= d.dirs[2] or p.missing_items.locomotive ~= d.missing_items.locomotive or p.missing_items[l.train_wagon] ~= d.missing_items[l.train_wagon] then
    return { wrong_ones = "its train or stations changed while crafting; use repair again" }
  end
  local old_items, placed_objects, new_items, liquid, recovered_items = {}, {}, {}, false, {}
  for _, t in pairs(item_remnants) do for _, e in pairs(t.carriages) do old_items[#old_items + 1] = e end end
  local copy_value
  if #old_items > 0 then
    copy_value = game.create_inventory(#inventory_bag)
    for i = 1, #inventory_bag do if inventory_bag[i].valid_for_read then copy_value[i].set_stack(inventory_bag[i]) end end
    for _, e in pairs(old_items) do
      local v = e.type == "locomotive" and e.get_fuel_inventory() or e.type == "cargo-wagon" and e.get_inventory(defines.inventory.cargo_wagon)
      if v then for i = 1, #v do local st = v[i]; if st.valid_for_read and copy_value.insert(st) < st.count then
        copy_value.destroy(); return { wrong_ones = "its train's fuel or cargo will not fit in the bag; make room and use repair again" }
      end end end
      local fluid_type = e.type == "fluid-wagon" and e.get_fluid(1); if fluid_type and fluid_type.amount > 0 then liquid = true end
      recovered_items[e.name] = (recovered_items[e.name] or 0) + 1
    end
    for i, k in pairs(recovered_items) do if copy_value.insert{ name = i, count = k } < k then
      copy_value.destroy(); return { wrong_ones = "its train's remaining carriages will not fit in the bag; make room and use repair again" }
    end end
  end
  local function save_load()
    if copy_value then
      for i = 1, #inventory_bag do if copy_value[i].valid_for_read then inventory_bag[i].set_stack(copy_value[i]) else inventory_bag[i].clear() end end
      copy_value.destroy()
    end
  end
  local function fails_check(wrong_ones)
    for _, e in pairs(placed_objects) do if e.valid then e.destroy{ raise_destroy = true } end end
    if remove_beforehand then save_load() elseif copy_value then copy_value.destroy() end
    return { wrong_ones = wrong_ones .. "; clear the station and use repair again" .. (remove_beforehand and liquid and ". Fluid in its remaining wagons was lost" or "") }
  end
  if remove_beforehand then for _, e in pairs(old_items) do e.destroy{ raise_destroy = true } end end
  for i = 1, p.amount_needed do
    local t, wrong_ones = place_rolling_stock(s, f, d.rolling_stock[p.spaces[i]], placed_objects); if not t then return fails_check(wrong_ones) end; new_items[i] = t
  end
  if not remove_beforehand then for _, e in pairs(old_items) do e.destroy{ raise_destroy = true } end end
  if copy_value then for i, k in pairs(recovered_items) do copy_value.remove{ name = i, count = k } end end
  save_load()
  for i, t in ipairs(new_items) do
    for _, e in pairs(t.carriages) do if e.type == "locomotive" then e.insert{ name = l.fuel, count = d.fuel / 2 / p.amount_needed } end end
    t.schedule = train_schedule(l, a, b, p.spaces[i]); t.manual_mode = false; good_entries[t.id] = t
  end
  point_rolling_stock(n, good_entries); watch_area(seen_entries, good_entries)
  if R then M.check_again(s, f, { train_stop = l.train_stop, name_text = n, red = R, item = l.item, fuel = l.fuel, amount_needed = l.amount_needed, train_wagon = l.train_wagon, train_wagons = l.train_wagons, chest_entities = {} }) end
  return { ok = true, fluid_type = liquid }
end

function M.check_again(s, f, d)
  local a, R, seen_entries, components, foreign_entities, on_rail = train_stop(s, d.train_stop), d.red, {}, 0, 0, {}
  local its_own_items = from_lines(s, { d.train_stop }, d.name_text and { d.name_text }); local all_items = R and from_lines(s, R.stopped_ones, R.entity_names) or from_lines(s, { d.train_stop }, d.name_text and { d.name_text })
  local missing_items
  if d.name_text and d.amount_needed then
    local rolling_stock
    -- With no rolling stock records, status still finds trains by stop or schedule.
    if (storage.line_rolling_stock or {})[d.name_text] then
      local entity_groups, components = find_rolling_stock(s, f, { [d.name_text] = d }); its_own_items, rolling_stock = entity_groups[d.name_text], components[d.name_text]
    end
    missing_items = missing_rolling_stock(d, its_own_items, rolling_stock)
    for k, x in pairs(its_own_items) do all_items[k] = x end
  end
  if a then seen_entries, components, foreign_entities, on_rail = red(s, a, R and R.cutoffs) end
  local n, t, broken_one = 0, nil, ""; for k, x in pairs(on_rail) do n = n + 1; all_items[k] = x end; for _, x in pairs(its_own_items) do t = x end
  if not a then broken_one = "a loading station is gone" elseif R then broken_one = matches_up(s, seen_entries, components, foreign_entities, on_rail, R) elseif n > 1 or foreign_entities > 0 then broken_one = "another train or another track was joined to it" end
  -- Stop trains if anything is wrong, even on isolated track fragments, and resume them automatically once it is fixed.
  local q = storage.stopped_trains or {}; storage.stopped_trains = q
  for k, x in pairs(all_items) do if broken_one ~= "" then brake(x) elseif q[k] then q[k] = nil; x.manual_mode = false end end
  if broken_one == "" then watch_area(seen_entries, all_items) end
  if not a then return { wrong_ones = "its loading station is gone" .. (missing_items and missing_items > 0 and "; use repair" or ""), broken_one = broken_one } end
  if not t or missing_items and missing_items > 0 then return { wrong_ones = (t and "its train is incomplete" or "its train is gone") .. (R and broken_one ~= "" and " (" .. broken_one .. "), so the program stopped the other trains of the network" or "") .. "; use repair", broken_one = broken_one } end
  local e; for k, v in pairs(defines.train_state) do if v == t.state then e = k end end
  local function power_draw(v) local u = 0; for _, i in pairs(v.get_contents()) do local p = prototypes.item[i.name]; if p and p.fuel_value then u = u + p.fuel_value * i.count end end return u end
  local fp = prototypes.item[d.fuel or "coal"]; local pile = fp and fp.stack_size or 50; local min_rolling_stock = (not d.fuel or d.fuel == "coal" or d.fuel == "wood") and 10 or 2
  local fuel, ef, cap, locomotive_entities, low_amount, dry_one = 0, 0, 0, 0, false, false
  for _, t in pairs(its_own_items) do for _, l in pairs(t.carriages) do if l.type == "locomotive" then
    local v = l.get_fuel_inventory(); local c = v.get_item_count(); local b = l.burner and l.burner.remaining_burning_fuel or 0; local ct = v.get_contents()
    locomotive_entities = locomotive_entities + 1; fuel = fuel + c; ef = ef + power_draw(v) + b; cap = cap + #v * (ct[1] and prototypes.item[ct[1].name] and prototypes.item[ct[1].name].stack_size or pile)
    if c < min_rolling_stock then low_amount = true end
    if c == 0 and b <= 0 then dry_one = true end
  end end end
  local carries_item, other_items, wait_time = 0, 0, 0
  if d.tanks_used then
    for _, t in pairs(its_own_items) do for _, w in pairs(t.fluid_wagons) do local r = w.get_fluid(1); if r then if r.name == d.item then carries_item = carries_item + r.amount else other_items = other_items + r.amount end end end end
    for _, p in pairs(d.tanks_used) do local c = s.find_entity("storage-tank", p); if c then wait_time = wait_time + c.get_fluid_count(d.item) end end
    carries_item, other_items, wait_time = math.floor(carries_item), math.floor(other_items), math.floor(wait_time)
  elseif d.chest_entities then for _, p in pairs(d.chest_entities) do for _, c in pairs(s.find_entities_filtered{ type = "container", force = f, position = p, radius = .3 }) do wait_time = wait_time + c.get_item_count(d.item) end end
  else
    local p = t.schedule and t.schedule.records[2] and game.train_manager.get_train_stops{ station_name = t.schedule.records[2].station }[1]
    if p then for _, c in pairs(s.find_entities_filtered{ type = "container", force = f, position = p.position, radius = 30 }) do if c.get_inventory(defines.inventory.chest).get_bar() == 5 then wait_time = wait_time + c.get_item_count() end end end
  end
  if not d.tanks_used then for _, t in pairs(its_own_items) do for _, r in pairs(t.get_contents()) do if not d.item or r.name == d.item then carries_item = carries_item + r.count else other_items = other_items + r.count end end end end
  local chest_entities = M.coal_item(s, d.train_stop, d.coal_item); local reserve_stock, er, reserve_minutes = 0, 0, nil
  for _, e in pairs(chest_entities) do local c = e.get_item_count(); reserve_stock = reserve_stock + c; er = er + power_draw(e.get_inventory(defines.inventory.chest)); reserve_minutes = reserve_minutes and math.min(reserve_minutes, c) or c end
  if #chest_entities < 2 then reserve_minutes = 0 end
  local cf = prototypes.item[d.fuel or "coal"]; local fits_here = 0; for _, e in pairs(chest_entities) do fits_here = fits_here + e.get_inventory(defines.inventory.chest).get_insertable_count(cf.name) end
  local ip = not d.tanks_used and d.item and prototypes.item[d.item]
  return { tick = game.tick, item_units = (ef + er) / cf.fuel_value, fits_here = fits_here, current_status = e, trains = n, foreign_entities = foreign_entities, carries_item = carries_item, other_items = other_items, fuel = fuel, cap = cap, low_amount = low_amount, dry_one = dry_one, underground_part = ef + er < 160e6 * locomotive_entities, min = min_rolling_stock, reserve_stock = reserve_stock, reserve_minutes = reserve_minutes or 0, broken_one = broken_one, unloaded = wait_time, pile = ip and ip.stack_size or 50 }
end
function M.locomotive_units(s, xy) local a, l = train_stop(s, xy), {}; for _, t in pairs(a and a.get_train_stop_trains() or {}) do for _, c in pairs(t.carriages) do if c.type == "locomotive" then l[#l + 1] = c end end end return l end
-- Remove only the trains on this line. check_that: leave everything in place if another train is on the track, so it will not be stranded.
function M.remove_entity(s, d, b)
  local a, n, l = train_stop(s, d.train_stop), 0, from_lines(s, { d.train_stop }, d.name_text and { d.name_text })
  if a and d.check_that then local _, _, _, on_rail = red(s, a); for k in pairs(on_rail) do if not l[k] then return { n = 0, foreign_entity = true } end end end
  for _, t in pairs(l) do for _, c in pairs(t.carriages) do n = n + 1; if not c.mine{ inventory = b, force = true, raise_destroyed = true } then c.destroy{ raise_destroy = true } end end end
  if d.name_text and storage.line_rolling_stock then storage.line_rolling_stock[d.name_text] = nil end
  return { n = n }
end
return M
