local T = {}
local M, A = defines.riding.direction, defines.riding.acceleration
local STEP_DELTA, WAITING = 4, 600
local function dist(p, q) return ((p.x - q.x)^2 + (p.y - q.y)^2)^.5 end
local function area_box(p, q, m)
  return {{math.min(p.x, q.x) - m, math.min(p.y, q.y) - m}, {math.max(p.x, q.x) + m, math.max(p.y, q.y) + m}}
end
local function tank_radius()
  local b = prototypes.entity.tank.collision_box
  local x = math.max(math.abs(b.left_top.x), math.abs(b.right_bottom.x))
  local y = math.max(math.abs(b.left_top.y), math.abs(b.right_bottom.y))
  return math.sqrt(x*x + y*y)
end
local function nearby_location(p, entity_group, r)
  for _, g in ipairs(entity_group) do if dist(p, {x=g[1], y=g[2]}) <= r then return true end end
  return false
end
local function safe_tile(s, p, enemy_entities)
  for _, e in pairs(enemy_entities or s.find_entities_filtered{position=p, radius=80, force="enemy", type={"unit-spawner", "turret"}}) do
    if e.valid then
      local r = e.type == "turret" and (e.prototype.attack_parameters or {}).range or 0
      if dist(p, e.position) <= math.max(26, (r or 25) + 4) then return false end
    end
  end
  return true
end

local function start_points(s, f, d, target_goal)
  local x0, y0, x1, y1 = table.unpack(d.area_box)
  local dx, dy = target_goal.x - (x0 + x1) / 2, target_goal.y - (y0 + y1) / 2
  local sx, sy = math.abs(dx) >= math.abs(dy) and 0 or 6, math.abs(dx) >= math.abs(dy) and 6 or 0
  -- Only count enemies close enough to an exit. A long-running game has thousands on the map.
  local target_area = {{x0, y0}, {x1, y1}}
  if d.far_side then
    target_area = {{target_goal.x, target_goal.y}, {target_goal.x, target_goal.y}}
    for _, g in ipairs(d.entity_group) do
      target_area[1][1], target_area[1][2] = math.min(target_area[1][1], g[1]), math.min(target_area[1][2], g[2])
      target_area[2][1], target_area[2][2] = math.max(target_area[2][1], g[1]), math.max(target_area[2][2], g[2])
    end
  end
  local spare_margin = d.far_side and 220 or 100
  local enemy_entities = s.find_entities_filtered{force="enemy", type={"unit-spawner", "turret"}, area={{target_area[1][1]-spare_margin, target_area[1][2]-spare_margin}, {target_area[2][1]+spare_margin, target_area[2][2]+spare_margin}}}
  local search_radius = {}
  for i, e in pairs(enemy_entities) do
    local r = e.type == "turret" and (e.prototype.attack_parameters or {}).range or 0
    local q = e.position; search_radius[i] = {q.x, q.y, math.max(26, (r or 25) + 4)^2}
  end
  local function is_outside(q)
    for _, e in ipairs(search_radius) do if (q.x-e[1])^2 + (q.y-e[2])^2 <= e[3] then return false end end
    return true
  end
  local function test_case(p)
    local l = {}
    for i = 1, d.k do
      local q = {x=p.x + sx * (i - 1), y=p.y + sy * (i - 1)}
      if not is_outside(q) or not s.can_place_entity{name="tank", position=q, force=f} then return end
      if d.far_side and not nearby_location(q, d.entity_group, 150) then return end
      l[i] = {origin_point=q, facing_side=(i - (d.k + 1) / 2) * 9, failures=0}
    end
    return l
  end
  if d.far_side then
    local toward_point = math.atan2((y0+y1)/2 - target_goal.y, (x0+x1)/2 - target_goal.x)      -- start on the side closest to the base
    for r = 26, 150, 4 do
      for _, g in ipairs(d.entity_group) do
        local center_point, n = {x=g[1], y=g[2]}, math.ceil(2 * math.pi * r / 4)
        for i = 0, n - 1 do
          local a = toward_point + (i % 2 == 0 and 1 or -1) * math.ceil(i / 2) * 2 * math.pi / n; local p = {x=center_point.x+r*math.cos(a), y=center_point.y+r*math.sin(a)}
          local l = test_case(p); if l then return l end
        end
      end
    end
  else
    local p = {x=math.max(x0, math.min(x1, target_goal.x)), y=math.max(y0, math.min(y1, target_goal.y))}
    for r = 3, 12, 3 do
      local candidate_options = {}
      for x = math.floor(x0) - r, math.ceil(x1) + r, 2 do
        candidate_options[#candidate_options+1] = {x=x, y=y0-r}; candidate_options[#candidate_options+1] = {x=x, y=y1+r}
      end
      for y = math.floor(y0) - r, math.ceil(y1) + r, 2 do
        candidate_options[#candidate_options+1] = {x=x0-r, y=y}; candidate_options[#candidate_options+1] = {x=x1+r, y=y}
      end
      table.sort(candidate_options, function(a,b) return dist(a,p) < dist(b,p) end)
      for _, q in ipairs(candidate_options) do local l = test_case(q); if l then return l end end
    end
  end
end

local function request_action(a, q, startup, goal_point, search_radius, spare_margin)
  local p = prototypes.entity.tank
  -- The prototype has a rectangular bounding box. Leave enough room to turn without clipping a corner.
  local r = a.search_radius + (spare_margin or .85)
  q.request_data = a.s.request_path{bounding_box={{-r,-r},{r,r}}, collision_mask=p.collision_mask, start=startup, goal=goal_point, radius=search_radius,
    force=a.f, entity_to_ignore=q.tank_entity, can_open_gates=false, pathfind_flags={cache=false, low_priority=false, allow_destroy_friendly_entities=false, allow_paths_through_own_entities=false}}
  q.request_entry = {startup=startup, goal_point=goal_point, search_radius=search_radius, spare_margin=spare_margin}
  q.travel_path, q.i, q.previous_point, q.no_route = nil, 1, startup, false
end

function T.plan(s, f, d)
  local ant = storage.tanks_used
  if ant and ant.phase == "enemy_attack" then return {error="a tank attack is already running"} end
  local goals = {}
  for _, g in ipairs(d.entity_group) do
    local e = s.find_entities_filtered{position={g[1],g[2]}, radius=.4, force="enemy", name=g[5], limit=1}[1]
    if e then goals[#goals+1] = e end
  end
  if not goals[1] then return {error="the enemy group is gone"} end
  local goal_point = goals[1].position
  local l = start_points(s, f, d, goal_point)
  if not l then return {error="no safe free ground for the tanks"} end
  local p0 = l[1].origin_point; table.sort(goals, function(m, n) return dist(m.position, p0) < dist(n.position, p0) end)      -- from the outside in
  goal_point = goals[1].position
  local a = {s=s, f=f, l=l, goals=goals, target_goal=goals[1], biter_count=0, phase="plan", wait_time=#l, search_radius=tank_radius()}
  storage.tanks_used = a
  for _, q in ipairs(l) do request_action(a, q, q.origin_point, goal_point, 6) end
  return {}
end

script.on_event(defines.events.on_script_path_request_finished, function(ev)
  local a = storage.tanks_used; if not a then return end
  for _, q in ipairs(a.l) do
    if q.request_data == ev.id then
      q.request_data = nil
      if ev.try_again_later then
        local r = q.request_entry; request_action(a, q, r.startup, r.goal_point, r.search_radius, r.spare_margin); return
      end
      q.travel_path, q.i, q.no_route = ev.path, 1, not ev.path or #ev.path == 0
      if a.phase == "plan" then
        if q.no_route then a.phase = "no_route"; return end
        local segment_length, pos = 0, q.origin_point
        for _, w in ipairs(q.travel_path) do segment_length = segment_length + dist(w.position, pos); pos = w.position end
        q.segment_length = segment_length
        a.wait_time = a.wait_time - 1; if a.wait_time == 0 then a.phase = "ready_now" end
      end
      return
    end
  end
end)

local function supply_items(a, q)
  local v = q.tank_entity.get_fuel_inventory()
  if not v.is_empty() then return end
  for _, i in ipairs(a.fuel_material) do
    local n = q.load_amount[i] or 0
    if n > 0 then
      local m = v.insert{name=i, count=n}; q.load_amount[i] = n - m
      if m > 0 then return end
    end
  end
end
local function count_items(a, q)
  if not (q.tank_entity and q.tank_entity.valid) then return end
  local n = q.tank_entity.get_inventory(defines.inventory.car_ammo).get_item_count(a.round_of_ammo)
  local used_items = math.max(0, q.ammo_rounds - n)
  a.shots_fired = a.shots_fired + used_items; q.ammo_rounds = n
  return used_items
end
local function remove_one(a, q, comes_back, reason_code, dying)
  count_items(a, q)
  local e = q.tank_entity
  if q.vehicle_driver and q.vehicle_driver.valid then
    if e and e.valid and not dying then e.set_driver(nil) end
    q.vehicle_driver.destroy()
  end
  if comes_back then
    local h = e.health / q.max; a.health_value[#a.health_value+1] = h
    T.return_items(a.s, a.f, {name="tank", count=1, health=h})
    for _, i in pairs(e.get_fuel_inventory().get_contents()) do q.load_amount[i.name] = (q.load_amount[i.name] or 0) + i.count end
    for i, n in pairs(q.load_amount) do if n > 0 then T.return_items(a.s, a.f, {name=i, count=n}) end end
    if q.ammo_rounds > 0 then T.return_items(a.s, a.f, {name=a.round_of_ammo, count=q.ammo_rounds}) end
  elseif a.phase == "enemy_attack" then a.lost_items = a.lost_items + 1 end
  if e and e.valid and not dying then storage.enemy_attack[e.unit_number] = nil; e.destroy() end
  q.fin, q.reason_code, q.request_data = true, reason_code, nil
end
function T.dies(e)
  local a = storage.tanks_used
  if not a or a.phase ~= "enemy_attack" or e.name ~= "tank" then return end
  for _, q in ipairs(a.l) do if not q.fin and q.tank_entity == e then remove_one(a, q, false, "tank destroyed", true); return end end
end

function T.place_entity(s, f, d)
  local a = storage.tanks_used
  if not a or a.phase ~= "ready_now" then return {error="no tank route to the enemy group"} end
  a.phase, a.round_of_ammo, a.fuel_material, a.shots_fired = "place_entity", d.round_of_ammo, d.fuel_material, 0
  storage.enemy_attack = storage.enemy_attack or {}
  for i, q in ipairs(a.l) do
    local p = q.origin_point
    if not safe_tile(s, p) or not s.can_place_entity{name="tank", position=p, force=f} then return {error="a tank starting position is blocked"} end
    local e = s.create_entity{name="tank", position=p, force=f}; if not e then return {error="cannot place tank"} end
    q.tank_entity, q.max, q.load_amount, q.ammo_rounds = e, e.health, d.loaded_ammo[i], 0
    storage.enemy_attack[e.unit_number] = e
    local pos = s.find_non_colliding_position("character", p, 5, .5)
    local c = pos and s.create_entity{name="character", position=pos, force=f}
    if not c then return {error="cannot seat tank driver"} end
    q.vehicle_driver = c; c.destructible = false; e.set_driver(c)
    if e.get_driver() ~= c then return {error="cannot seat tank driver"} end
    q.ammo_rounds = e.get_inventory(defines.inventory.car_ammo).insert{name=d.round_of_ammo, count=d.ammo_items[i]}
    if q.ammo_rounds ~= d.ammo_items[i] then return {error="cannot load tank shells"} end
    supply_items(a, q)
  end
  return {}
end

local function steer(e, turn_piece, acceleration_rate)
  e.riding_state = {direction=turn_piece, acceleration=acceleration_rate}
end
local function firing_shot(c, e)
  c.shooting_state = {state=e and defines.shooting.shooting_enemies or defines.shooting.not_shooting, position=e and e.position or c.position}
end
local function crosses_track(p, q, b, m)
  local t0, t1 = 0, 1
  for _, k in ipairs{"x", "y"} do
    local d, lo, hi = q[k] - p[k], b.left_top[k] - m, b.right_bottom[k] + m
    if math.abs(d) < 1e-6 then
      if p[k] < lo or p[k] > hi then return false end
    else
      local a, z = (lo - p[k]) / d, (hi - p[k]) / d
      t0, t1 = math.max(t0, math.min(a,z)), math.min(t1, math.max(a,z))
      if t0 > t1 then return false end
    end
  end
  return true
end
-- A tank can drive over rails and belts. Only objects it collides with block it.
local collides = {}
local function obstructs(e)
  local r = collides[e.name]
  if r == nil then
    r = false; local its_own_entities = prototypes.entity.tank.collision_mask.layers
    for k in pairs(e.prototype.collision_mask.layers) do if its_own_entities[k] then r = true end end
    collides[e.name] = r
  end
  return r
end
local function available_space(a, q, p, fin, spare_margin, all_contents)
  for _, e in pairs(a.s.find_entities_filtered{area=area_box(p, fin, spare_margin), force=a.f}) do
    if e ~= q.tank_entity and e ~= q.vehicle_driver and e.type ~= "entity-ghost" and e.type ~= "tile-ghost"
      and (all_contents or obstructs(e)) and crosses_track(p, fin, e.bounding_box, spare_margin) then return false, e.name end
  end
  return true
end
local function can_shoot(a, q, p, e, r)
  local target_goal = e.position; local d = dist(p, target_goal)
  if d < .1 or d > r then return false end
  local fin = {x=p.x + 42*(target_goal.x-p.x)/d, y=p.y + 42*(target_goal.y-p.y)/d}
  local explodes = a.round_of_ammo == "explosive-cannon-shell"      -- the explosive one does break rails and belts
  return available_space(a, q, p, fin, explodes and 6 or .8, explodes)
end
local function stop_services(e)
  steer(e, M.straight, math.abs(e.speed) > .005 and A.braking or A.nothing)
end
local function pass_through(p, goal_point, preceding)
  local d = dist(p, goal_point)
  if d < .55 then return true end
  if d > .9 then return false end
  return (p.x-goal_point.x)*(goal_point.x-preceding.x) + (p.y-goal_point.y)*(goal_point.y-preceding.y) > 0
end
local function drive_tank(a, q, p)
  if not q.travel_path then stop_services(q.tank_entity); return end
  local e, w = q.tank_entity, q.travel_path[q.i]
  while w and pass_through(p, w.position, q.previous_point or p) do
    q.previous_point, q.i = w.position, q.i + 1; w = q.travel_path[q.i]
  end
  if not w then stop_services(e); return end
  local goal_point = w.position
  local d = dist(p, goal_point)
  local error = (math.atan2(goal_point.x-p.x, p.y-goal_point.y) / (2*math.pi) - e.orientation + .5) % 1 - .5
  local turn_piece = math.abs(error) < .016 and M.straight or error < 0 and M.left or M.right
  local inserter_reach = .16 + math.abs(e.speed) * STEP_DELTA + e.speed^2 * 18
  local x, y = math.sin(e.orientation * 2 * math.pi), -math.cos(e.orientation * 2 * math.pi)
  local fin = {x=p.x + x*inserter_reach, y=p.y+y*inserter_reach}
  local speed_now = math.abs(error) < .03 and math.min(.23, math.max(.06, (d-.25)*.18)) or math.abs(error) < .07 and .07 or 0
  local clear_passage, obstacle = available_space(a, q, p, fin, a.search_radius + .08)
  q.obstacle = obstacle
  if not clear_passage then speed_now = 0 end
  steer(e, turn_piece, e.speed > speed_now + .008 and A.braking or speed_now > 0 and e.speed < speed_now and A.accelerating or A.nothing)
end

local function train_route(a, q, p, e)
  q.pos, q.task_progress = p, game.tick
  local spare_margin = q.failures == 1 and 1.1 or q.failures == 2 and .55 or nil
  if not e then request_action(a, q, p, q.origin_point, 2, spare_margin); return end
  local t = e.position; local dx, dy = t.x-q.origin_point.x, t.y-q.origin_point.y; local d = math.max(1, math.sqrt(dx*dx+dy*dy))
  local facing_side = q.facing_side + (q.failures == 1 and 9 or q.failures == 2 and -9 or 0)
  local goal_point = {x=t.x-dy/d*facing_side, y=t.y+dx/d*facing_side}
  request_action(a, q, p, goal_point, 5, spare_margin)
end
local function retreat(a, q, p, reason_code)
  q.withdrawal, q.reason_text, q.failures = game.tick, reason_code, 0
  train_route(a, q, p)
end
local function move_entity(a, q, target_goal)
  local e = q.tank_entity
  if not (e and e.valid) then remove_one(a, q, false, "tank destroyed"); return end
  local p, current_value = e.position, game.tick
  if count_items(a, q) > 0 then q.task_progress = current_value end
  supply_items(a, q)
  if not q.withdrawal then
    local reason_code = not target_goal and "enemy group destroyed" or a.canceled and "attack interrupted"
      or current_value >= a.limit_value and "reached the 6-minute limit" or e.health < .35*q.max and "tank health fell below 35%"
      or q.ammo_rounds == 0 and "ran out of shells"
    if reason_code then retreat(a, q, p, reason_code) end
  end
  if q.withdrawal then
    local is_outside = safe_tile(a.s, p)
    if is_outside and (dist(p, q.origin_point) < 3 or q.failures >= 3 or current_value - q.withdrawal >= WAITING*6) then remove_one(a, q, true, q.reason_text); return end
    if q.failures >= 3 or current_value - q.withdrawal >= WAITING*6 then remove_one(a, q, false, "tank could not withdraw"); return end
    firing_shot(q.vehicle_driver)
  else
    if q.target_goal ~= target_goal then q.target_goal, q.failures = target_goal, 0; train_route(a, q, p, target_goal) end
    if can_shoot(a, q, p, target_goal, 20) and current_value - q.task_progress < WAITING then
      stop_services(e); firing_shot(q.vehicle_driver, target_goal); return
    end
    local unit_entity
    for _, u in pairs(a.s.find_entities_filtered{position=p, radius=10, force="enemy", type="unit"}) do
      if can_shoot(a, q, p, u, 10) then unit_entity = u; break end
    end
    firing_shot(q.vehicle_driver, unit_entity)
  end
  if dist(p, q.pos) >= 1.3 then q.pos, q.task_progress = p, current_value end
  if q.no_route or current_value - q.task_progress >= WAITING then
    q.failures = q.failures + 1
    if q.failures >= 3 and not q.withdrawal then
      local detail = q.no_route and ": no alternative path" or q.obstacle and (": blocked by " .. q.obstacle) or ""
      retreat(a, q, p, "no progress after 3 route attempts" .. detail)
    elseif q.failures < 3 then train_route(a, q, p, not q.withdrawal and target_goal or nil) end
  end
  drive_tank(a, q, p)
end

local function path_step()
  local a = storage.tanks_used
  a.search_radius = a.search_radius or tank_radius()
  local target_goal
  if a.target_goal and a.target_goal.valid then target_goal = a.target_goal
  else      -- pick the nearest one next to avoid crossing the nest
    local p; for _, q in ipairs(a.l) do if not q.fin and q.tank_entity.valid then p = q.tank_entity.position; break end end
    local best_option
    if p then for _, e in ipairs(a.goals) do if e.valid then local d = dist(p, e.position); if not best_option or d < best_option then target_goal, best_option = e, d end end end end
    a.target_goal = target_goal
  end
  if game.tick % 60 < STEP_DELTA then
    for _, q in ipairs(a.l) do if not q.fin and q.tank_entity.valid then a.biter_count = math.max(a.biter_count or 0, a.s.count_entities_filtered{position=q.tank_entity.position, radius=30, force="enemy", type="unit"}) end end
  end
  local active_entities = false
  for _, q in ipairs(a.l) do
    if not q.fin then move_entity(a, q, target_goal) end
    active_entities = active_entities or not q.fin
  end
  if not active_entities then a.phase, a.ticks = "fin", game.tick - a.startup; script.on_nth_tick(STEP_DELTA, nil) end
end
script.on_load(function()
  if storage.tanks_used and storage.tanks_used.phase == "enemy_attack" then script.on_nth_tick(STEP_DELTA, path_step) end
end)

function T.activate(s, f, d)
  local a = storage.tanks_used
  a.phase, a.startup, a.limit_value, a.lost_items, a.health_value = "enemy_attack", game.tick, game.tick+d.limit_value, 0, {}
  for i, q in ipairs(a.l) do
    q.tank_entity.health = q.max * (d.health_value[i] or 1)
    q.target_goal, q.pos, q.task_progress = a.goals[1], q.tank_entity.position, game.tick
    if #a.l > 1 and q.target_goal.valid then train_route(a, q, q.pos, q.target_goal) end
  end
  script.on_nth_tick(STEP_DELTA, path_step)
  return {}
end
local function combustible_items(a)
  local p = a.l[1].origin_point
  if not a.s.can_place_entity{name="tank", position=p, force=a.f} then return end
  local e = a.s.create_entity{name="tank", position=p, force=a.f}
  if not e then return end
  local v, power_draw = e.get_fuel_inventory(), {}
  for i, prototype_ref in pairs(prototypes.item) do
    if (prototype_ref.fuel_value or 0) > 0 and v.can_insert{name=i, count=1} then power_draw[i] = prototype_ref.fuel_value end
  end
  e.destroy()
  return power_draw
end
function T.current_status()
  local a = storage.tanks_used
  if not a then return {phase="none_found"} end
  local r = {phase=a.phase}
  if a.phase == "ready_now" then
    a.combustible_items = a.combustible_items or combustible_items(a)
    if not a.combustible_items then return {phase="is_blocked", error="a tank starting position is blocked"} end
    local long_ones = {}
    for i, q in ipairs(a.l) do long_ones[i] = q.segment_length end
    r.combustible_items, r.long_ones = a.combustible_items, long_ones
  elseif a.phase == "enemy_attack" or a.phase == "fin" then
    local l, seen_one = {}, {}
    for _, q in ipairs(a.l) do if q.reason_code and not seen_one[q.reason_code] then l[#l+1] = q.reason_code; seen_one[q.reason_code] = true end end
    r.shots_fired, r.lost_items, r.health_value, r.round_of_ammo, r.biter_count = a.shots_fired, a.lost_items, a.health_value, a.round_of_ammo, a.biter_count
    r.reason_code, r.ticks = #l > 0 and table.concat(l, "; ") or "reached the attack time limit", a.ticks or game.tick-a.startup
  end
  return r
end
function T.fin()
  local a = storage.tanks_used
  if a and a.phase == "enemy_attack" then a.canceled = true; return {} end
  if a and a.phase == "place_entity" then for _, q in ipairs(a.l) do remove_one(a, q, false) end end
  storage.tanks_used = nil
  return {}
end

return T
