-- Eyes for the AI: summarize an area of the map and check whether something fits. Only report explored areas.
local M = {}
-- Terrain that blocks construction. Lava and space are exclusive to Space Age.
local LIQUID = {}
for _, n in pairs { "water_tile", "lava_tile", "empty_space", "out_of_map" } do if prototypes.collision_layer[n] then LIQUID[#LIQUID + 1] = n end end
local HARD, ORE_TILES, SOFT = 2, 1, 0   -- 2: cannot build; 1: building would cover ore

-- Factorio only reveals the map when a player joins. On a new map ('storage.explored_terrain'), treat the generated starting area as explored.
local function knows_tile(s, f, c, all_contents) if all_contents or storage.explored_terrain then return s.is_chunk_generated(c) end return f.is_chunk_charted(s, c) end

local function lee(s, f, cx, cy, r, all_contents, move_mines_aside)
  local x0, y0, n = math.floor(cx) - r, math.floor(cy) - r, 2 * r
  local g, mine_sites = {}, {}; for _, p in ipairs(move_mines_aside or {}) do mine_sites[p[1] .. "," .. p[2]] = true end
  for i = 0, n * n - 1 do g[i] = 0 end
  local function add_piece(x, y, v) local a, b = x - x0, y - y0 if a >= 0 and b >= 0 and a < n and b < n and g[b * n + a] < v then g[b * n + a] = v end end
  local function area_box(b, v) for y = math.floor(b.left_top.y + .01), math.ceil(b.right_bottom.y - .01) - 1 do for x = math.floor(b.left_top.x + .01), math.ceil(b.right_bottom.x - .01) - 1 do add_piece(x, y, v) end end end
  -- A cliff's bounding box comes unrotated with a separate rotation. Mark the tiles touched by the rotated box using separating axes.
  local function rotated(b, v)
    local w = (b.orientation or 0) * 2 * math.pi
    if w == 0 then return area_box(b, v) end
    local mx, my, hx, hy = (b.left_top.x + b.right_bottom.x) / 2, (b.left_top.y + b.right_bottom.y) / 2, (b.right_bottom.x - b.left_top.x) / 2, (b.right_bottom.y - b.left_top.y) / 2
    local c, z, m = math.cos(w), math.sin(w), .4     -- m: half the width of a belt, the largest single-tile piece
    local ac, az = math.abs(c), math.abs(z)
    local ex, ey = hx * ac + hy * az, hx * az + hy * ac
    for y = math.floor(my - ey) - 1, math.ceil(my + ey) do for x = math.floor(mx - ex) - 1, math.ceil(mx + ex) do
      local dx, dy = x + .5 - mx, y + .5 - my
      if math.abs(dx) < ex + m and math.abs(dy) < ey + m and math.abs(dx * c + dy * z) < hx + m * (ac + az) and math.abs(dy * c - dx * z) < hy + m * (ac + az) then add_piece(x, y, v) end
    end end
  end
  local area = { { x0, y0 }, { x0 + n, y0 + n } }
  local o = { x0 = x0, y0 = y0, n = n, g = g, unexplored_area = 0, water_tiles = 0, tree_entities = {}, rock_entities = {}, cliff_entities = 0, ore_types = {}, enemy_entities = {}, own_items = {}, entity_names = {}, enemy_nests = {} }
  for y = math.floor(y0 / 32), math.floor((y0 + n - 1) / 32) do for x = math.floor(x0 / 32), math.floor((x0 + n - 1) / 32) do
    if not knows_tile(s, f, { x, y }, all_contents) then o.unexplored_area = o.unexplored_area + 1
      for b = 0, 31 do for a = 0, 31 do add_piece(x * 32 + a, y * 32 + b, 2) end end end end end
  local seen_one = function(p) return knows_tile(s, f, { math.floor(p.x / 32), math.floor(p.y / 32) }, all_contents) end
  for _, t in pairs(s.find_tiles_filtered { area = area, collision_mask = LIQUID }) do
    if seen_one(t.position) then o.water_tiles = o.water_tiles + 1; add_piece(t.position.x, t.position.y, 2)
      local d = (t.position.x - cx) ^ 2 + (t.position.y - cy) ^ 2
      if not o.deep_water or d < o.deep_water then o.deep_water = d; o.nearby_water = { x = t.position.x, y = t.position.y } end end end
  for _, e in pairs(s.find_entities(area)) do
    if e.valid and seen_one(e.position) then
      local t, p = e.type, e.position
      if t == "tree" then o.tree_entities[#o.tree_entities + 1] = p
      elseif t == "simple-entity" then o.rock_entities[#o.rock_entities + 1] = p
      elseif t == "entity-ghost" or t == "tile-ghost" then
        if t == "entity-ghost" and e.force == f then     -- planned builds also take up space
          local q = "ghost of " .. e.ghost_name
          if not mine_sites[p.x .. "," .. p.y] or e.ghost_type ~= "land-mine" then area_box(e.bounding_box, 2) end
          o.entity_names[#o.entity_names + 1] = { n = q, b = e.bounding_box }; o.own_items[q] = (o.own_items[q] or 0) + 1
        end
      elseif t == "cliff" then o.cliff_entities = o.cliff_entities + 1; rotated(e.bounding_box, 2)
      elseif t == "resource" then
        local m = o.ore_types[e.name] or { amount_needed = 0, map_tiles = 0, x1 = p.x, x2 = p.x, y1 = p.y, y2 = p.y }
        m.amount_needed = m.amount_needed + e.amount; if e.prototype.infinite_resource then m.yield_percent = (m.yield_percent or 0) + 100 * e.amount / e.prototype.normal_resource_amount end; m.map_tiles = m.map_tiles + 1
        m.x1, m.x2, m.y1, m.y2 = math.min(m.x1, p.x), math.max(m.x2, p.x), math.min(m.y1, p.y), math.max(m.y2, p.y)
        o.ore_types[e.name] = m; area_box(e.bounding_box, 1)     -- an oil well takes up 3x3 tiles
      elseif t ~= "character" and t ~= "item-entity" and t ~= "corpse" and t ~= "fish" and t ~= "unit" and e.prototype.collision_mask and next(e.prototype.collision_mask.layers or {}) then
        if t ~= "land-mine" or not mine_sites[p.x .. "," .. p.y] or e.force ~= f then area_box(e.bounding_box, 2) end
        local d = (e.force == f) and o.own_items or ((t == "unit-spawner" or t == "turret") and o.enemy_entities) or nil
        if d then d[e.name] = (d[e.name] or 0) + 1 end
        if d == o.enemy_entities then o.enemy_nests[#o.enemy_nests + 1] = p end
        if e.force == f or d then o.entity_names[#o.entity_names + 1] = { n = e.name, b = e.bounding_box } end

      end
    end
  end
  return o
end

-- Largest non-overlapping free rectangles (histogram algorithm).
local function open_gaps(o, how_many, min)
  local n, g, used_items, out = o.n, {}, {}, {}
  for i = 0, n * n - 1 do g[i] = o.g[i] end
  for _ = 1, how_many do
    local h, best = {}, { a = 0 }
    for x = 0, n do h[x] = 0 end
    for y = 0, n - 1 do
      local pile = {}
      for x = 0, n do
        h[x] = x < n and (g[y * n + x] == 0 and h[x] + 1 or 0) or 0
        local ini = x
        while #pile > 0 and pile[#pile][2] >= h[x] do
          local p = table.remove(pile); ini = p[1]
          local w = x - p[1]
          if w >= min and p[2] >= min and w * p[2] > best.a then best = { a = w * p[2], x = p[1], y = y - p[2] + 1, w = w, h = p[2] } end
        end
        pile[#pile + 1] = { ini, h[x] }
      end
    end
    if best.a == 0 then break end
    for y = best.y, best.y + best.h - 1 do for x = best.x, best.x + best.w - 1 do g[y * n + x] = 3 end end
    out[#out + 1] = { x = best.x + o.x0, y = best.y + o.y0, span_width = best.w, span_height = best.h }
  end
  return out
end

local function is_inside(l, x, y, w, h) local k = 0 for _, p in pairs(l) do if p.x >= x and p.y >= y and p.x < x + w and p.y < y + h then k = k + 1 end end return k end

-- Distance in tiles from a rectangle to the closest nest or worm.
local function danger(o, x, y, w, h) local m for _, p in pairs(o.enemy_nests) do
  local a, b = math.max(x - p.x, 0, p.x - x - w), math.max(y - p.y, 0, p.y - y - h); local q = math.floor(math.sqrt(a * a + b * b)) if not m or q < m then m = q end end return m end

function M.target_area(s, f, d)
  local o = lee(s, f, d.x, d.y, math.min(d.search_radius or 48, 96), d.test_case, d.move_mines_aside)
  local hs = open_gaps(o, 5, d.min_value or 8)
  for _, q in pairs(hs) do q.tree_entities = is_inside(o.tree_entities, q.x, q.y, q.span_width, q.span_height); q.rock_entities = is_inside(o.rock_entities, q.x, q.y, q.span_width, q.span_height); q.enemy_unit = danger(o, q.x, q.y, q.span_width, q.span_height) end
  return { x0 = o.x0, y0 = o.y0, facing_side = o.n, unexplored_area = o.unexplored_area, water_tiles = o.water_tiles, nearby_water = o.nearby_water, cliff_entities = o.cliff_entities,
    tree_entities = #o.tree_entities, rock_entities = #o.rock_entities, ore_types = o.ore_types, enemy_entities = o.enemy_entities, own_items = o.own_items, open_gaps = hs }
end

-- Does a width x height rectangle with its northwest corner at x,y fit? If blocked, report the obstacle and the nearest valid spot.
function M.fits_here(s, f, d)
  local w, h, x, y = d.span_width, d.span_height, math.floor(d.x), math.floor(d.y)
  local o = lee(s, f, x + w / 2, y + h / 2, math.min(96, math.max(w, h) + 32), d.test_case)
  local n, sum = o.n, {}
  for b = 0, n do sum[b * (n + 1)] = 0; sum[b] = 0 end
  for a = 0, n do sum[a] = 0 end
  for b = 1, n do sum[b * (n + 1)] = 0 for a = 1, n do sum[b * (n + 1) + a] = sum[(b - 1) * (n + 1) + a] + sum[b * (n + 1) + a - 1] - sum[(b - 1) * (n + 1) + a - 1] + (o.g[(b - 1) * n + a - 1] > 0 and 1 or 0) end end
  local function bad_options(a, b) a, b = a - o.x0, b - o.y0
    if a < 0 or b < 0 or a + w > n or b + h > n then return nil end
    return sum[(b + h) * (n + 1) + a + w] - sum[b * (n + 1) + a + w] - sum[(b + h) * (n + 1) + a] + sum[b * (n + 1) + a] end
  local r = { fits_here = bad_options(x, y) == 0, tree_entities = is_inside(o.tree_entities, x, y, w, h), rock_entities = is_inside(o.rock_entities, x, y, w, h), enemy_unit = danger(o, x, y, w, h), obstructs = {} }
  if not r.fits_here then
    local c = { ore_resource = 0, is_blocked = 0 }
    for b = y, y + h - 1 do for a = x, x + w - 1 do local v = o.g[(b - o.y0) * n + a - o.x0] if v == 1 then c.ore_resource = c.ore_resource + 1 elseif v == 2 then c.is_blocked = c.is_blocked + 1 end end end
    r.obstructs.ore_tiles = c.ore_resource; r.obstructs.blocked_tiles = c.is_blocked
    r.obstructs.water_tiles = s.count_tiles_filtered { area = { { x, y }, { x + w, y + h } }, collision_mask = LIQUID }
    r.obstructs.cliff_entities = s.count_entities_filtered { area = { { x, y }, { x + w, y + h } }, type = "cliff" }
    r.obstructs.built_sites = {}
    for _, e in pairs(o.entity_names) do if e.b.left_top.x < x + w and e.b.right_bottom.x > x and e.b.left_top.y < y + h and e.b.right_bottom.y > y then r.obstructs.built_sites[e.n] = (r.obstructs.built_sites[e.n] or 0) + 1 end end
    if r.obstructs.water_tiles == 0 and r.obstructs.cliff_entities == 0 and not next(r.obstructs.built_sites) then r.obstructs.other_items = c.is_blocked end
    local best
    for b = o.y0, o.y0 + n - h do for a = o.x0, o.x0 + n - w do if bad_options(a, b) == 0 then local q = (a - x) ^ 2 + (b - y) ^ 2 if not best or q < best.q then best = { q = q, x = a, y = b } end end end end
    if best then r.nearest_one = { x = best.x, y = best.y, distance = math.floor(math.sqrt(best.q) + .5), tree_entities = is_inside(o.tree_entities, best.x, best.y, w, h), enemy_unit = danger(o, best.x, best.y, w, h) } end
  end
  return r
end
return M
