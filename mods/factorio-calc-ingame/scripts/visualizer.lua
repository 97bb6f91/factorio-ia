-- Derived from factorio-calculator (Kirk McDonald, anthfgreco). Apache 2.0. Modified file: see NOTICE and CHANGES.md.
-- Visual Sankey & Recipe Graph renderer over a hidden empty canvas surface.
local catalog = require("scripts.catalog")

local visualizer = {}

local CANVAS_NAME = "fci-canvas"
local REGION_STRIDE = 2000
local MAX_RENDER_OBJECTS = 3000

local PALETTE = {
  { r = 0.23, g = 0.55, b = 0.85 },
  { r = 0.22, g = 0.68, b = 0.52 },
  { r = 0.85, g = 0.54, b = 0.20 },
  { r = 0.66, g = 0.42, b = 0.80 },
  { r = 0.80, g = 0.36, b = 0.36 },
  { r = 0.26, g = 0.70, b = 0.74 },
  { r = 0.72, g = 0.68, b = 0.25 },
  { r = 0.44, g = 0.64, b = 0.30 },
}

local function ensure_storage()
  if not storage.viz_render_ids then
    storage.viz_render_ids = {}
  end
  if not storage.viz_info then
    storage.viz_info = {}
  end
end

-- Factorio uses premultiplied alpha: multiply rgb by a to keep the color from "glowing".
local function pm(r, g, b, a)
  a = a or 1.0
  return { r = r * a, g = g * a, b = b * a, a = a }
end

-- The camera adds substantial contrast, so tone down the palette to keep colors from looking too vivid.
local function soften(v)
  return 0.55 * v + 0.06
end

local function hash_color(key, alpha)
  local h = 5381
  for i = 1, #key do
    h = (h * 33 + string.byte(key, i)) % 65536
  end
  local c = PALETTE[(h % #PALETTE) + 1]
  return pm(soften(c.r), soften(c.g), soften(c.b), alpha)
end

local function safe_sprite(path)
  if path and helpers and helpers.is_valid_sprite_path then
    if helpers.is_valid_sprite_path(path) then
      return path
    end
  end
  return nil
end

local function fmt_short(val, decimals)
  local d = decimals or 1
  if math.abs(val) < 1e-6 then
    return "0"
  end
  local mult = 10 ^ d
  local rounded = math.floor(val * mult + 0.5) / mult
  if math.abs(rounded - math.floor(rounded + 0.5)) < 1e-6 then
    return tostring(math.floor(rounded + 0.5))
  end
  local s = string.format("%." .. d .. "f", rounded)
  s = string.gsub(s, "(%.%d-)0+$", "%1")
  s = string.gsub(s, "%.$", "")
  return s
end

local function unit_suffix(rate_unit)
  if rate_unit == "s" then
    return "/s"
  elseif rate_unit == "h" then
    return "/h"
  end
  return "/m"
end

function visualizer.hide_for_force(force)
  if not force or not force.valid then
    return
  end
  local surf = game.surfaces[CANVAS_NAME]
  if surf and surf.valid then
    force.set_surface_hidden(surf, true)
  end
end

-- Create empty hidden canvas surface once (always deterministic, inside events).
function visualizer.ensure_surface()
  ensure_storage()
  local surf = game.surfaces[CANVAS_NAME]
  if not (surf and surf.valid) then
    surf = game.create_surface(CANVAS_NAME, {
      width = 1,
      height = 1,
      default_enable_all_autoplace_controls = false,
      autoplace_controls = {},
      autoplace_settings = {
        entity = { treat_missing_as_default = false, settings = {} },
        tile = { treat_missing_as_default = false, settings = {} },
        decorative = { treat_missing_as_default = false, settings = {} },
      },
      cliff_settings = { richness = 0 },
      no_enemies_mode = true,
      peaceful_mode = true,
      starting_area = 0,
    })
  end
  surf.always_day = true
  surf.daytime = 0.0
  surf.freeze_daytime = true
  surf.show_clouds = false
  surf.min_brightness = 1.0
  surf.generate_with_lab_tiles = false
  for _, force in pairs(game.forces) do
    force.set_surface_hidden(surf, true)
  end
  return surf
end

function visualizer.clear_player(player_index)
  ensure_storage()
  local ids = storage.viz_render_ids[player_index]
  if ids then
    for _, id in ipairs(ids) do
      local obj = rendering.get_object_by_id(id)
      if obj and obj.valid then
        obj.destroy()
      end
    end
  end
  storage.viz_render_ids[player_index] = {}
  storage.viz_info[player_index] = nil
end

local function push_id(id_list, obj, state_ref)
  if not obj then
    return false
  end
  id_list[#id_list + 1] = obj.id
  state_ref.count = state_ref.count + 1
  if state_ref.count >= MAX_RENDER_OBJECTS then
    state_ref.simplified = true
  end
  return true
end

local function build_flow_graph(result, plan)
  local rf = result.rate_factor
  local suf = unit_suffix(plan.rate_unit)

  -- Map material -> producing step(s) ordered deterministically
  local producers_by_mat = {}
  local raw_nodes_map = {}
  local step_by_key = {}

  for _, st in ipairs(result.steps) do
    step_by_key[st.node.key] = st
    for _, p in ipairs(st.products) do
      local list = producers_by_mat[p.mk]
      if not list then
        list = {}
        producers_by_mat[p.mk] = list
      end
      list[#list + 1] = { step = st, rate = p.rate }
    end
  end

  local raw_sources = {}
  for _, ri in ipairs(result.raw_inputs or {}) do
    local rkey = "raw:" .. ri.mk
    raw_nodes_map[ri.mk] = {
      key = rkey,
      kind = "raw",
      mk = ri.mk,
      rate = ri.rate,
      ignored = ri.ignored,
      layer_idx = 0, -- left-most / top-most column
    }
    raw_sources[#raw_sources + 1] = raw_nodes_map[ri.mk]
  end

  -- Assign column depth reversed from target depth (0 = targets on right/bottom)
  local max_depth = 0
  for _, layer in ipairs(result.layers or {}) do
    if not layer.is_raw and layer.depth > max_depth then
      max_depth = layer.depth
    end
  end

  local has_raw_col = (#raw_sources > 0)
  for _, layer in ipairs(result.layers or {}) do
    for _, st in ipairs(layer.steps) do
      if layer.is_raw then
        st._viz_col = has_raw_col and 1 or 0
      else
        local base = has_raw_col and 2 or 1
        st._viz_col = base + (max_depth - layer.depth)
      end
    end
  end

  local process_nodes = {}
  if has_raw_col then
    for _, rn in ipairs(raw_sources) do
      process_nodes[#process_nodes + 1] = {
        key = rn.key,
        kind = "raw",
        mk = rn.mk,
        col = 0,
        rate = rn.rate,
        sprite = (function()
          local base_mk = catalog.split_qmat_key(rn.mk)
          local kind, name = catalog.split_mat_key(base_mk)
          return safe_sprite(kind .. "/" .. name)
        end)(),
        machine_sprite = nil,
        count_text = nil,
        rate_text = fmt_short(rn.rate * rf, 1) .. suf,
        raw_entry = rn,
      }
    end
  end

  for _, st in ipairs(result.steps) do
    local spr = nil
    if st.node.kind == "recipe" then
      spr = safe_sprite("recipe/" .. st.node.recipe.name)
    elseif st.node.kind == "mining" then
      spr = safe_sprite("entity/" .. st.node.resource.name)
    elseif st.node.kind == "offshore" then
      spr = safe_sprite("fluid/" .. st.node.fluid_name)
    end
    process_nodes[#process_nodes + 1] = {
      key = st.node.key,
      kind = st.node.kind,
      mk = st.primary_mk,
      col = st._viz_col or 1,
      rate = st.primary_rate,
      machine_count = st.machine_count,
      sprite = spr,
      machine_sprite = safe_sprite("entity/" .. st.node.machine.name),
      count_text = (st.machine_count > 0 and st.machine_count < 0.05) and "× <0.1" or ("× " .. fmt_short(st.machine_count, 1)),
      rate_text = fmt_short(st.primary_rate * rf, 1) .. suf,
      step = st,
    }
  end

  -- Build edges between process_nodes
  local edges = {}
  for _, st in ipairs(result.steps) do
    for _, ing in ipairs(st.ingredients) do
      local prods = producers_by_mat[ing.mk]
      local raw_node = raw_nodes_map[ing.mk]
      if prods and #prods > 0 then
        local total_p = 0
        for _, pr in ipairs(prods) do
          total_p = total_p + pr.rate
        end
        if raw_node then
          total_p = total_p + raw_node.rate
        end
        for _, pr in ipairs(prods) do
          if pr.step.node.key ~= st.node.key then
            local share = (total_p > 1e-9) and (ing.rate * pr.rate / total_p) or ing.rate
            if share > 1e-7 then
              edges[#edges + 1] = {
                from_key = pr.step.node.key,
                to_key = st.node.key,
                mk = ing.mk,
                rate = share,
                rate_text = fmt_short(share * rf, 1) .. suf,
                is_fuel = false,
              }
            end
          end
        end
        if raw_node then
          local share = (total_p > 1e-9) and (ing.rate * raw_node.rate / total_p) or 0
          if share > 1e-7 then
            edges[#edges + 1] = {
              from_key = raw_node.key,
              to_key = st.node.key,
              mk = ing.mk,
              rate = share,
              rate_text = fmt_short(share * rf, 1) .. suf,
              is_fuel = false,
            }
          end
        end
      elseif raw_node then
        edges[#edges + 1] = {
          from_key = raw_node.key,
          to_key = st.node.key,
          mk = ing.mk,
          rate = ing.rate,
          rate_text = fmt_short(ing.rate * rf, 1) .. suf,
          is_fuel = false,
        }
      end
    end

    -- Burner fuel link (dashed)
    if st.fuel_item and (st.fuel_rate or 0) > 1e-7 then
      local fmk = catalog.mat_key("item", st.fuel_item.name)
      local fprods = producers_by_mat[fmk]
      local fraw = raw_nodes_map[fmk]
      local from_k = nil
      if fprods and fprods[1] and fprods[1].step.node.key ~= st.node.key then
        from_k = fprods[1].step.node.key
      elseif fraw then
        from_k = fraw.key
      end
      if from_k then
        edges[#edges + 1] = {
          from_key = from_k,
          to_key = st.node.key,
          mk = fmk,
          rate = st.fuel_rate,
          rate_text = fmt_short(st.fuel_rate * rf, 1) .. suf,
          is_fuel = true,
        }
      end
    end
  end

  table.sort(edges, function(a, b)
    if a.from_key ~= b.from_key then return a.from_key < b.from_key end
    if a.to_key ~= b.to_key then return a.to_key < b.to_key end
    return a.mk < b.mk
  end)

  return process_nodes, edges
end

local function compute_signature(player_index, plan, result, mode, dir, highlight)
  local parts = {
    tostring(player_index),
    mode,
    dir,
    tostring(highlight or ""),
    plan.rate_unit or "m",
    tostring(#result.steps),
  }
  for _, st in ipairs(result.steps) do
    parts[#parts + 1] = st.node.key .. "=" .. string.format("%.4f", st.machine_count)
  end
  return table.concat(parts, "|")
end

-- Draw a cubic Bezier ribbon between (x0, y0) and (x1, y1) with thickness w
local function build_bezier_strip(x0, y0, x1, y1, half_w, vertical, elapsed_seconds)
  local vertices = {}
  local dx = x1 - x0
  local dy = y1 - y0
  local cx1, cy1, cx2, cy2
  if not vertical then
    local ctrl = math.max(2.5, math.abs(dx) * 0.48)
    cx1, cy1 = x0 + ctrl, y0
    cx2, cy2 = x1 - ctrl, y1
  else
    local ctrl = math.max(2.5, math.abs(dy) * 0.48)
    cx1, cy1 = x0, y0 + ctrl
    cx2, cy2 = x1, y1 - ctrl
  end

  for i = 0, elapsed_seconds do
    local t = i / elapsed_seconds
    local u = 1 - t
    local u2 = u * u
    local t2 = t * t
    local px = u2 * u * x0 + 3 * u2 * t * cx1 + 3 * u * t2 * cx2 + t2 * t * x1
    local py = u2 * u * y0 + 3 * u2 * t * cy1 + 3 * u * t2 * cy2 + t2 * t * y1

    -- Tangent vector for perpendicular width offset
    local tx = 3 * u2 * (cx1 - x0) + 6 * u * t * (cx2 - cx1) + 3 * t2 * (x1 - cx2)
    local ty = 3 * u2 * (cy1 - y0) + 6 * u * t * (cy2 - cy1) + 3 * t2 * (y1 - cy2)
    local len = math.sqrt(tx * tx + ty * ty)
    local nx, ny = 0, -1
    if len > 1e-6 then
      nx = -ty / len
      ny = tx / len
    end
    vertices[#vertices + 1] = { px + nx * half_w, py + ny * half_w }
    vertices[#vertices + 1] = { px - nx * half_w, py - ny * half_w }
  end
  return vertices
end

function visualizer.render(player, ps, plan, result)
  ensure_storage()
  local pidx = player.index
  local surf = visualizer.ensure_surface()

  if not result or result.empty or #result.steps == 0 then
    visualizer.clear_player(pidx)
    return {
      surface_index = surf.index,
      empty = true,
      process_count = 0,
      flow_count = 0,
      simplified = false,
      fit_pos = { x = (pidx - 1) * REGION_STRIDE, y = 0 },
      fit_zoom = 0.5,
      process_list = {},
    }
  end

  local mode = (ps.flow_view_mode == "graph") and "graph" or "sankey"
  local dir = (ps.viz_direction == "tb") and "tb" or "lr"
  local highlight = ps.viz_highlight
  local sig = compute_signature(pidx, plan, result, mode, dir, highlight)

  local existing = storage.viz_info[pidx]
  if existing and existing.signature == sig then
    return existing
  end

  visualizer.clear_player(pidx)
  local ids = {}
  storage.viz_render_ids[pidx] = ids
  local state_ref = { count = 0, simplified = false }

  local real_p = game.get_player(pidx)
  local players_opt = real_p and { real_p } or nil

  local nodes, edges = build_flow_graph(result, plan)
  local origin_x = (pidx - 1) * REGION_STRIDE
  local origin_y = 0

  -- Group nodes into deterministic sorted columns
  local col_map = {}
  local col_indices = {}
  for _, n in ipairs(nodes) do
    if not col_map[n.col] then
      col_map[n.col] = {}
      col_indices[#col_indices + 1] = n.col
    end
    col_map[n.col][#col_map[n.col] + 1] = n
  end
  table.sort(col_indices)

  -- Highlighted adjacency set
  local active_edges_set = {}
  local active_nodes_set = {}
  if highlight then
    active_nodes_set[highlight] = true
    for ei, ed in ipairs(edges) do
      if ed.from_key == highlight or ed.to_key == highlight then
        active_edges_set[ei] = true
        active_nodes_set[ed.from_key] = true
        active_nodes_set[ed.to_key] = true
      end
    end
  end

  -- Determine layout coordinates per node
  local max_rate = 1e-6
  for _, n in ipairs(nodes) do
    if (n.rate or 0) > max_rate then
      max_rate = n.rate
    end
  end

  local is_tb = (dir == "tb")
  local is_sankey = (mode == "sankey")
  local col_spacing = is_sankey and (is_tb and 6.5 or 11.0) or (is_tb and 5.5 or 9.0)
  local row_gap = is_sankey and 1.2 or 1.4

  local node_by_key = {}
  local min_x, max_x = 1e9, -1e9
  local min_y, max_y = 1e9, -1e9

  for c_ord, col_idx in ipairs(col_indices) do
    local col_nodes = col_map[col_idx]
    table.sort(col_nodes, function(a, b)
      if math.abs((a.rate or 0) - (b.rate or 0)) > 1e-7 then
        return (a.rate or 0) > (b.rate or 0)
      end
      return a.key < b.key
    end)

    local total_span = 0
    for _, n in ipairs(col_nodes) do
      if is_sankey then
        local norm = math.sqrt((n.rate or 0) / max_rate)
        n.w = is_tb and 5.4 or 6.4
        n.h = is_tb and 3.0 or math.max(2.3, math.min(6.4, 2.3 + norm * 3.8))
      else
        n.w = 5.4
        n.h = 2.6
      end
      total_span = total_span + (is_tb and n.w or n.h) + row_gap
    end
    total_span = total_span - row_gap

    local cursor = -total_span * 0.5
    local col_coord = (c_ord - 1) * col_spacing
    for _, n in ipairs(col_nodes) do
      if is_tb then
        n.cx = origin_x + cursor + n.w * 0.5
        n.cy = origin_y + col_coord
        cursor = cursor + n.w + row_gap
      else
        n.cx = origin_x + col_coord
        n.cy = origin_y + cursor + n.h * 0.5
        cursor = cursor + n.h + row_gap
      end
      n.x1 = n.cx - n.w * 0.5
      n.x2 = n.cx + n.w * 0.5
      n.y1 = n.cy - n.h * 0.5
      n.y2 = n.cy + n.h * 0.5
      min_x = math.min(min_x, n.x1)
      max_x = math.max(max_x, n.x2)
      min_y = math.min(min_y, n.y1)
      max_y = math.max(max_y, n.y2)
      node_by_key[n.key] = n
    end
  end

  if min_x > max_x then
    min_x, max_x, min_y, max_y = origin_x - 5, origin_x + 5, -5, 5
  end

  -- Soft background frame so dark canvas clearly frames diagram
  local pad = 3.0
  if state_ref.count < MAX_RENDER_OBJECTS then
    -- The canvas has no floor, so anything left undrawn each frame leaves trails when panning
    -- the camera. A large background under everything ensures every visible area gets redrawn.
    local far = 900
    local cx_mid, cy_mid = (min_x + max_x) * 0.5, (min_y + max_y) * 0.5
    local backdrop = rendering.draw_rectangle({
      color = { r = 0.035, g = 0.035, b = 0.04, a = 1.0 },
      filled = true,
      left_top = { cx_mid - far, cy_mid - far },
      right_bottom = { cx_mid + far, cy_mid + far },
      surface = surf,
      players = players_opt,
      draw_on_ground = true,
    })
    push_id(ids, backdrop, state_ref)
    local bg = rendering.draw_rectangle({
      color = { r = 0.08, g = 0.09, b = 0.11, a = 1.0 },
      filled = true,
      left_top = { min_x - pad, min_y - pad },
      right_bottom = { max_x + pad, max_y + pad },
      surface = surf,
      players = players_opt,
      draw_on_ground = true,
    })
    push_id(ids, bg, state_ref)
  end

  -- 1. Draw edges first (behind boxes)
  local bezier_segs = (#nodes + #edges > 140) and 4 or 9
  local max_edge_rate = 1e-6
  for _, ed in ipairs(edges) do
    if ed.rate > max_edge_rate then max_edge_rate = ed.rate end
  end

  -- Track outgoing/incoming vertical offsets on boxes so Sankey bands stack neatly
  local out_cursor, in_cursor = {}, {}
  for ei, ed in ipairs(edges) do
    if state_ref.count >= MAX_RENDER_OBJECTS - 20 then
      state_ref.simplified = true
      break
    end
    local src = node_by_key[ed.from_key]
    local dst = node_by_key[ed.to_key]
    if src and dst then
      local is_dim = (highlight ~= nil) and (not active_edges_set[ei])
      local alpha = is_dim and 0.16 or (active_edges_set[ei] and 1.0 or 0.8)
      local col = hash_color(ed.mk, alpha)

      local x0, y0, x1, y1
      if is_tb then
        x0, y0 = src.cx, src.y2
        x1, y1 = dst.cx, dst.y1
      else
        local oi = (out_cursor[src.key] or 0)
        local ii = (in_cursor[dst.key] or 0)
        out_cursor[src.key] = oi + 1
        in_cursor[dst.key] = ii + 1
        local yoff_s = ((oi % 5) - 2) * 0.28
        local yoff_d = ((ii % 5) - 2) * 0.28
        x0, y0 = src.x2, math.max(src.y1 + 0.3, math.min(src.y2 - 0.3, src.cy + yoff_s))
        x1, y1 = dst.x1, math.max(dst.y1 + 0.3, math.min(dst.y2 - 0.3, dst.cy + yoff_d))
      end

      if ed.is_fuel then
        local ln = rendering.draw_line({
          color = pm(0.62, 0.44, 0.20, alpha),
          draw_on_ground = true,
          width = is_dim and 1.5 or 2.5,
          dash_length = 0.45,
          gap_length = 0.35,
          from = { x0, y0 },
          to = { x1, y1 },
          surface = surf,
          players = players_opt,
        })
        push_id(ids, ln, state_ref)
      elseif is_sankey then
        local half_w = math.max(0.11, math.min(0.95, 0.11 + math.sqrt(ed.rate / max_edge_rate) * 0.84))
        if state_ref.simplified then
          local ln = rendering.draw_line({
            color = col,
            draw_on_ground = true,
            width = math.max(2, half_w * 20),
            from = { x0, y0 },
            to = { x1, y1 },
            surface = surf,
            players = players_opt,
          })
          push_id(ids, ln, state_ref)
        else
          local verts = build_bezier_strip(x0, y0, x1, y1, half_w, is_tb, bezier_segs)
          local poly = rendering.draw_polygon({
            color = col,
            draw_on_ground = true,
            vertices = verts,
            surface = surf,
            players = players_opt,
          })
          push_id(ids, poly, state_ref)
        end
      else
        -- Recipe graph straight arrow line + flow rate label
        local ln = rendering.draw_line({
          color = col,
          draw_on_ground = true,
          width = active_edges_set[ei] and 3.5 or 2.0,
          from = { x0, y0 },
          to = { x1, y1 },
          surface = surf,
          players = players_opt,
        })
        push_id(ids, ln, state_ref)
        if not state_ref.simplified then
          local dx, dy = x1 - x0, y1 - y0
          local len = math.sqrt(dx * dx + dy * dy)
          if len > 0.5 then
            local ux, uy = dx / len, dy / len
            local px, py = -uy, ux
            local tip = { x1, y1 }
            local w1 = { x1 - ux * 0.5 + px * 0.25, y1 - uy * 0.5 + py * 0.25 }
            local w2 = { x1 - ux * 0.5 - px * 0.25, y1 - uy * 0.5 - py * 0.25 }
            local head = rendering.draw_polygon({
              color = col,
              draw_on_ground = true,
              vertices = { w1, tip, w2 },
              surface = surf,
              players = players_opt,
            })
            push_id(ids, head, state_ref)
          end
          if #edges <= 90 then
            local txt = rendering.draw_text({
              text = ed.rate_text,
              target = { (x0 + x1) * 0.5, (y0 + y1) * 0.5 - 0.35 },
              color = pm(0.88, 0.90, 0.94, is_dim and 0.25 or 0.9),
              scale = 1.3,
              alignment = "center",
              surface = surf,
              players = players_opt,
            })
            push_id(ids, txt, state_ref)
          end
        end
      end
    end
  end

  -- 2. Draw process boxes, sprites, and labels
  for _, n in ipairs(nodes) do
    if state_ref.count >= MAX_RENDER_OBJECTS then
      state_ref.simplified = true
      break
    end
    local is_sel = (highlight == n.key)
    local is_dim = (highlight ~= nil) and (not active_nodes_set[n.key])
    local fill_a = is_dim and 0.3 or 1.0
    local base_c = hash_color(n.key, fill_a)
    if n.kind == "raw" then
      base_c = pm(0.24, 0.27, 0.32, fill_a)
    end

    -- draw_on_ground: otherwise the fill covers the icons (sprites always appear below shapes)
    local rect = rendering.draw_rectangle({
      color = base_c,
      filled = true,
      draw_on_ground = true,
      left_top = { n.x1, n.y1 },
      right_bottom = { n.x2, n.y2 },
      surface = surf,
      players = players_opt,
    })
    push_id(ids, rect, state_ref)

    if state_ref.count < MAX_RENDER_OBJECTS then
      local border = rendering.draw_rectangle({
        color = is_sel and { r = 1.0, g = 0.82, b = 0.25, a = 1.0 }
          or pm(0.85, 0.90, 0.95, is_dim and 0.25 or 0.75),
        filled = false,
        width = is_sel and 3.5 or 1.5,
        left_top = { n.x1, n.y1 },
        right_bottom = { n.x2, n.y2 },
        surface = surf,
        players = players_opt,
      })
      push_id(ids, border, state_ref)
    end

    if not state_ref.simplified and state_ref.count < MAX_RENDER_OBJECTS then
      if n.sprite then
        local sp = rendering.draw_sprite({
          sprite = n.sprite,
          target = { n.cx - 1.95, n.cy - 0.4 },
          x_scale = 1.15,
          y_scale = 1.15,
          tint = is_dim and pm(0.5, 0.5, 0.5, 0.4) or nil,
          surface = surf,
          players = players_opt,
        })
        push_id(ids, sp, state_ref)
      end

      if n.machine_sprite and state_ref.count < MAX_RENDER_OBJECTS then
        local msp = rendering.draw_sprite({
          sprite = n.machine_sprite,
          target = { n.cx - 0.45, n.cy - 0.4 },
          x_scale = 1.15,
          y_scale = 1.15,
          tint = is_dim and pm(0.5, 0.5, 0.5, 0.4) or nil,
          surface = surf,
          players = players_opt,
        })
        push_id(ids, msp, state_ref)
      end

      local txt_color = pm(0.98, 0.98, 0.99, is_dim and 0.35 or 1.0)
      if n.count_text and state_ref.count < MAX_RENDER_OBJECTS then
        local t1 = rendering.draw_text({
          text = n.count_text,
          target = { n.cx + 0.4, n.cy - 0.95 },
          color = pm(1.0, 0.85, 0.45, is_dim and 0.35 or 1.0),
          scale = 1.7,
          alignment = "left",
          surface = surf,
          players = players_opt,
        })
        push_id(ids, t1, state_ref)
      end

      if n.rate_text and state_ref.count < MAX_RENDER_OBJECTS then
        local t2 = rendering.draw_text({
          text = n.rate_text,
          target = { n.cx, n.cy + 0.3 },
          color = txt_color,
          scale = 1.6,
          alignment = "center",
          surface = surf,
          players = players_opt,
        })
        push_id(ids, t2, state_ref)
      end
    end
  end

  local span_x = math.max(8, (max_x - min_x) + pad * 2)
  local span_y = math.max(6, (max_y - min_y) + pad * 2)
  local fit_x = (min_x + max_x) * 0.5
  local fit_y = (min_y + max_y) * 0.5
  local fit_zoom = math.min(1.5, math.max(0.08, math.min(820 / (span_x * 32), 410 / (span_y * 32))))

  local process_list = {}
  for _, n in ipairs(nodes) do
    process_list[#process_list + 1] = {
      key = n.key,
      kind = n.kind,
      mk = n.mk,
      sprite = n.sprite,
      machine_sprite = n.machine_sprite,
      count_text = n.count_text,
      rate_text = n.rate_text,
      -- plain data only: viz_info lives in storage (skip solver and catalog tables)
      recipe_name = (n.step and n.step.node and n.step.node.kind == "recipe" and n.step.node.recipe) and n.step.node.recipe.name or nil,
    }
  end

  local info = {
    signature = sig,
    surface_index = surf.index,
    empty = false,
    fit_pos = { x = fit_x, y = fit_y },
    fit_zoom = fit_zoom,
    process_count = #nodes,
    flow_count = #edges,
    object_count = state_ref.count,
    simplified = state_ref.simplified,
    process_list = process_list,
  }
  storage.viz_info[pidx] = info
  return info
end

return visualizer
