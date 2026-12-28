-- Derivado de factorio-calculator (Kirk McDonald, anthfgreco). Apache 2.0. Archivo modificado: ver NOTICE y CAMBIOS.md.
local state = {}

function state.ensure_storage()
  if not storage.players then
    storage.players = {}
  end
end

local function make_default_plan(id, name)
  return {
    id = id or 1,
    name = name or "Fábrica 1",
    rate_unit = "m", -- "s" | "m" | "h"
    auto_tech = true,
    surface_mode = "current", -- "current" | "any" | planet_name
    prefer_electric = true,
    belt_override = nil,
    belt_stack_override = nil,
    fuel_override = nil,
    default_machine_quality = "normal",
    default_module_quality = "normal",
    default_beacon_quality = "normal",
    default_module = nil,
    default_beacon_count = 0,
    default_beacon_module = nil,
    infinite_yield_percent = 100,
    availability_mode = "researched", -- "researched" | "manual"
    manual_buildings = {},        -- entity_name -> true
    mining_prod_override = nil,   -- nil (auto) or percentage number
    recipe_prod_overrides = {},   -- recipe_name -> percentage number
    resource_yields = {},         -- resource_name -> percentage number
    resource_priorities = {},     -- resource_name -> "high" | "normal" | "low"
    next_target_id = 2,
    targets = {
      {
        id = 1,
        type = "item",
        name = "electronic-circuit",
        basis = "rate", -- "rate" | "machines" | "belts"
        value = "60",
        quality = "normal",
      },
    },
    recipe_overrides = {},       -- node_key -> { machine, quality, modules = {}, beacon_count, beacon_module }
    material_recipe_choice = {}, -- mk -> recipe_name
    recipe_priorities = {},      -- recipe_name -> "high" | "normal" | "low"
    surplus_recycle = {},        -- mk -> true
    disabled_recipes = {},       -- recipe_name -> true
    ignored_materials = {},      -- mk -> true
  }
end

local function sanitize_plan_fields(plan, fallback_id, fallback_name)
  plan.id = tonumber(plan.id) or fallback_id or 1
  plan.name = (type(plan.name) == "string" and plan.name ~= "") and plan.name or (fallback_name or ("Fábrica " .. plan.id))
  if plan.rate_unit ~= "s" and plan.rate_unit ~= "m" and plan.rate_unit ~= "h" then
    plan.rate_unit = "m"
  end
  if plan.auto_tech == nil then plan.auto_tech = true end
  if plan.prefer_electric == nil then plan.prefer_electric = true end
  if type(plan.surface_mode) ~= "string" or plan.surface_mode == "" then
    plan.surface_mode = "current"
  end
  if type(plan.default_machine_quality) ~= "string" or plan.default_machine_quality == "" then
    plan.default_machine_quality = "normal"
  end
  if type(plan.default_module_quality) ~= "string" or plan.default_module_quality == "" then
    plan.default_module_quality = "normal"
  end
  if type(plan.default_beacon_quality) ~= "string" or plan.default_beacon_quality == "" then
    plan.default_beacon_quality = "normal"
  end
  plan.default_beacon_count = tonumber(plan.default_beacon_count) or 0
  plan.infinite_yield_percent = math.max(1, tonumber(plan.infinite_yield_percent) or 100)
  -- v0.3.0 tenía un modo "owned" (inventario), retirado: pasa a "researched"
  if plan.availability_mode ~= "researched" and plan.availability_mode ~= "manual" then
    plan.availability_mode = "researched"
  end
  plan.count_built_entities = nil
  if type(plan.manual_buildings) ~= "table" then plan.manual_buildings = {} end
  if plan.mining_prod_override ~= nil then
    plan.mining_prod_override = math.max(0, tonumber(plan.mining_prod_override) or 0)
  end
  if type(plan.recipe_prod_overrides) ~= "table" then plan.recipe_prod_overrides = {} end
  if type(plan.resource_yields) ~= "table" then plan.resource_yields = {} end
  if type(plan.resource_priorities) ~= "table" then plan.resource_priorities = {} end
  if type(plan.targets) ~= "table" then plan.targets = {} end
  if type(plan.recipe_overrides) ~= "table" then plan.recipe_overrides = {} end
  if type(plan.material_recipe_choice) ~= "table" then plan.material_recipe_choice = {} end
  if type(plan.recipe_priorities) ~= "table" then plan.recipe_priorities = {} end
  if type(plan.surplus_recycle) ~= "table" then plan.surplus_recycle = {} end
  if type(plan.disabled_recipes) ~= "table" then plan.disabled_recipes = {} end
  if type(plan.ignored_materials) ~= "table" then plan.ignored_materials = {} end
  if not plan.next_target_id then
    local max_id = 0
    for _, t in ipairs(plan.targets) do
      if type(t.id) == "number" and t.id > max_id then
        max_id = t.id
      end
    end
    plan.next_target_id = max_id + 1
  end
  return plan
end

local function make_default_player_state()
  return {
    visible = false,
    active_tab = 1,
    flow_view_mode = "sankey", -- "sankey" | "graph" | "layers" | "tree"
    viz_direction = "lr",      -- "lr" | "tb"
    viz_zoom = nil,
    viz_pos = nil,
    viz_highlight = nil,
    viz_auto_fit = true,
    viz_hovered = false,
    recipe_filter = "unlocked", -- "unlocked" | "all" | "disabled"
    show_unavailable_recipes = false,
    only_changed_recipes = false,
    show_recycling_in_recipes = false,
    recycling_section_open = false,
    recipe_search = "",
    renaming_plan = false,
    active_plan_id = 1,
    next_plan_id = 2,
    plans = { make_default_plan(1, "Fábrica 1") },
  }
end

local function migrate_player_state(ps)
  -- Migrate v0.1.0 flat player state into v0.2.0 multi-plan format
  if not ps.plans or #ps.plans == 0 then
    local p = make_default_plan(1, "Fábrica 1")
    if ps.targets then
      p.rate_unit = ps.rate_unit or "m"
      p.auto_tech = ps.auto_tech ~= false
      p.surface_mode = ps.surface_mode or "current"
      p.prefer_electric = ps.prefer_electric ~= false
      p.belt_override = ps.belt_override
      p.belt_stack_override = ps.belt_stack_override
      p.fuel_override = ps.fuel_override
      p.default_machine_quality = ps.default_machine_quality or "normal"
      p.default_module = ps.default_module
      p.default_beacon_count = ps.default_beacon_count or 0
      p.default_beacon_module = ps.default_beacon_module
      p.next_target_id = ps.next_target_id or (#ps.targets + 1)
      p.targets = ps.targets
      p.recipe_overrides = ps.recipe_overrides or {}
      p.material_recipe_choice = ps.material_recipe_choice or {}
      p.disabled_recipes = ps.disabled_recipes or {}
      p.ignored_materials = ps.ignored_materials or {}
      -- Clean legacy flat fields
      ps.targets = nil
      ps.recipe_overrides = nil
      ps.material_recipe_choice = nil
      ps.disabled_recipes = nil
      ps.ignored_materials = nil
    end
    ps.plans = { sanitize_plan_fields(p, 1, "Fábrica 1") }
    ps.active_plan_id = 1
    ps.next_plan_id = 2
  else
    local max_pid = 0
    for i, p in ipairs(ps.plans) do
      sanitize_plan_fields(p, i, "Fábrica " .. i)
      if p.id > max_pid then
        max_pid = p.id
      end
    end
    ps.next_plan_id = math.max(ps.next_plan_id or 1, max_pid + 1)
  end

  if not ps.flow_view_mode then ps.flow_view_mode = "sankey" end
  if ps.viz_direction ~= "lr" and ps.viz_direction ~= "tb" then ps.viz_direction = "lr" end
  if ps.viz_auto_fit == nil then ps.viz_auto_fit = true end
  if ps.viz_hovered == nil then ps.viz_hovered = false end
  if not ps.recipe_filter then ps.recipe_filter = "unlocked" end
  if ps.show_unavailable_recipes == nil then ps.show_unavailable_recipes = false end
  if ps.only_changed_recipes == nil then ps.only_changed_recipes = false end
  if ps.show_recycling_in_recipes == nil then ps.show_recycling_in_recipes = false end
  if ps.recycling_section_open == nil then ps.recycling_section_open = false end
  if ps.recipe_search == nil then ps.recipe_search = "" end
  if ps.active_tab == nil then ps.active_tab = 1 end
  if ps.renaming_plan == nil then ps.renaming_plan = false end
end

function state.get_player(player_index)
  state.ensure_storage()
  local ps = storage.players[player_index]
  if not ps then
    ps = make_default_player_state()
    storage.players[player_index] = ps
  end
  migrate_player_state(ps)
  return ps
end

function state.get_active_plan(ps)
  migrate_player_state(ps)
  for _, p in ipairs(ps.plans) do
    if p.id == ps.active_plan_id then
      return p
    end
  end
  ps.active_plan_id = ps.plans[1].id
  return ps.plans[1]
end

function state.set_active_plan(ps, plan_id)
  for _, p in ipairs(ps.plans) do
    if p.id == plan_id then
      ps.active_plan_id = plan_id
      ps.renaming_plan = false
      return p
    end
  end
  return state.get_active_plan(ps)
end

function state.create_plan(ps, name)
  migrate_player_state(ps)
  local id = ps.next_plan_id
  ps.next_plan_id = id + 1
  local p = make_default_plan(id, name or ("Fábrica " .. id))
  ps.plans[#ps.plans + 1] = p
  ps.active_plan_id = p.id
  ps.renaming_plan = false
  return p
end

local function deep_copy_table(tbl)
  if type(tbl) ~= "table" then
    return tbl
  end
  local copy = {}
  for k, v in pairs(tbl) do
    copy[k] = deep_copy_table(v)
  end
  return copy
end

function state.duplicate_plan(ps)
  migrate_player_state(ps)
  local src = state.get_active_plan(ps)
  local id = ps.next_plan_id
  ps.next_plan_id = id + 1
  local dup = deep_copy_table(src)
  dup.id = id
  dup.name = src.name .. " (copia)"
  sanitize_plan_fields(dup, id, dup.name)
  ps.plans[#ps.plans + 1] = dup
  ps.active_plan_id = dup.id
  ps.renaming_plan = false
  return dup
end

function state.delete_plan(ps, plan_id)
  migrate_player_state(ps)
  if #ps.plans <= 1 then
    return false
  end
  for i, p in ipairs(ps.plans) do
    if p.id == plan_id then
      table.remove(ps.plans, i)
      if ps.active_plan_id == plan_id then
        local next_idx = math.min(i, #ps.plans)
        ps.active_plan_id = ps.plans[next_idx].id
      end
      ps.renaming_plan = false
      return true
    end
  end
  return false
end

-- Recorta sin partir una letra de varios bytes.
local function recorta(t, n)
  if #t <= n then return t end
  while n > 0 and (string.byte(t, n + 1) or 0) >= 128 and (string.byte(t, n + 1) or 0) < 192 do n = n - 1 end
  return string.sub(t, 1, n)
end

function state.rename_plan(ps, plan_id, new_name)
  local trimmed = string.gsub(tostring(new_name or ""), "^%s*(.-)%s*$", "%1")
  if trimmed == "" then
    return false
  end
  for _, p in ipairs(ps.plans) do
    if p.id == plan_id then
      p.name = recorta(trimmed, 48)
      return true
    end
  end
  return false
end

function state.add_target(plan, kind, name)
  local id = plan.next_target_id or 1
  plan.next_target_id = id + 1
  local default_val = (plan.rate_unit == "s" and "1") or (plan.rate_unit == "h" and "3600") or "60"
  plan.targets[#plan.targets + 1] = {
    id = id,
    type = kind,
    name = name,
    basis = "rate",
    value = default_val,
    quality = "normal",
  }
end

function state.remove_target(plan, target_id)
  for i, t in ipairs(plan.targets) do
    if t.id == target_id then
      table.remove(plan.targets, i)
      return true
    end
  end
  return false
end

function state.find_target(plan, target_id)
  for _, t in ipairs(plan.targets) do
    if t.id == target_id then
      return t
    end
  end
  return nil
end

function state.clear_targets(plan)
  plan.targets = {}
  plan.next_target_id = 1
end

function state.reset_overrides(plan)
  plan.recipe_overrides = {}
  plan.material_recipe_choice = {}
  plan.recipe_priorities = {}
  plan.surplus_recycle = {}
  plan.disabled_recipes = {}
  plan.ignored_materials = {}
  plan.manual_buildings = {}
  plan.mining_prod_override = nil
  plan.recipe_prod_overrides = {}
  plan.resource_yields = {}
  plan.resource_priorities = {}
  plan.belt_override = nil
  plan.belt_stack_override = nil
  plan.fuel_override = nil
  plan.default_machine_quality = "normal"
  plan.default_module_quality = "normal"
  plan.default_beacon_quality = "normal"
  plan.default_module = nil
  plan.default_beacon_count = 0
  plan.default_beacon_module = nil
  plan.infinite_yield_percent = 100
end

function state.export_plan_string(plan)
  local payload = {
    v = 1,
    name = plan.name,
    rate_unit = plan.rate_unit,
    auto_tech = plan.auto_tech,
    surface_mode = plan.surface_mode,
    prefer_electric = plan.prefer_electric,
    belt_override = plan.belt_override,
    belt_stack_override = plan.belt_stack_override,
    fuel_override = plan.fuel_override,
    default_machine_quality = plan.default_machine_quality,
    default_module_quality = plan.default_module_quality,
    default_beacon_quality = plan.default_beacon_quality,
    default_module = plan.default_module,
    default_beacon_count = plan.default_beacon_count,
    default_beacon_module = plan.default_beacon_module,
    infinite_yield_percent = plan.infinite_yield_percent,
    availability_mode = plan.availability_mode,
    manual_buildings = deep_copy_table(plan.manual_buildings),
    mining_prod_override = plan.mining_prod_override,
    recipe_prod_overrides = deep_copy_table(plan.recipe_prod_overrides),
    resource_yields = deep_copy_table(plan.resource_yields),
    resource_priorities = deep_copy_table(plan.resource_priorities),
    targets = deep_copy_table(plan.targets),
    recipe_overrides = deep_copy_table(plan.recipe_overrides),
    material_recipe_choice = deep_copy_table(plan.material_recipe_choice),
    recipe_priorities = deep_copy_table(plan.recipe_priorities),
    surplus_recycle = deep_copy_table(plan.surplus_recycle),
    disabled_recipes = deep_copy_table(plan.disabled_recipes),
    ignored_materials = deep_copy_table(plan.ignored_materials),
  }
  local json = helpers.table_to_json(payload)
  local encoded = helpers.encode_string(json)
  if not encoded then
    return nil
  end
  return "FCI1:" .. encoded
end

function state.import_plan_string(ps, raw_str)
  migrate_player_state(ps)
  if type(raw_str) ~= "string" then
    return nil, "invalid"
  end
  local trimmed = string.gsub(raw_str, "^%s*(.-)%s*$", "%1")
  if string.sub(trimmed, 1, 5) ~= "FCI1:" then
    return nil, "prefix"
  end
  local body = string.sub(trimmed, 6)
  local ok_dec, decoded = pcall(helpers.decode_string, body)
  if not ok_dec or type(decoded) ~= "string" then
    return nil, "decode"
  end
  local ok_json, tbl = pcall(helpers.json_to_table, decoded)
  if not ok_json or type(tbl) ~= "table" then
    return nil, "json"
  end

  local id = ps.next_plan_id
  ps.next_plan_id = id + 1
  local p = make_default_plan(id, (type(tbl.name) == "string" and tbl.name ~= "") and tbl.name or ("Importado " .. id))
  -- Evitar dos pestañas con el mismo nombre (p. ej. al importar un plan propio)
  for _, other in ipairs(ps.plans or {}) do
    if other.name == p.name then
      p.name = recorta(p.name, 36) .. " (importado)"
      break
    end
  end
  p.rate_unit = tbl.rate_unit or p.rate_unit
  p.auto_tech = tbl.auto_tech ~= false
  p.surface_mode = tbl.surface_mode or "current"
  p.prefer_electric = tbl.prefer_electric ~= false
  p.belt_override = type(tbl.belt_override) == "string" and tbl.belt_override or nil
  p.belt_stack_override = tonumber(tbl.belt_stack_override)
  p.fuel_override = type(tbl.fuel_override) == "string" and tbl.fuel_override or nil
  p.default_machine_quality = type(tbl.default_machine_quality) == "string" and tbl.default_machine_quality or "normal"
  p.default_module_quality = type(tbl.default_module_quality) == "string" and tbl.default_module_quality or "normal"
  p.default_beacon_quality = type(tbl.default_beacon_quality) == "string" and tbl.default_beacon_quality or "normal"
  p.default_module = type(tbl.default_module) == "string" and tbl.default_module or nil
  p.default_beacon_count = tonumber(tbl.default_beacon_count) or 0
  p.default_beacon_module = type(tbl.default_beacon_module) == "string" and tbl.default_beacon_module or nil
  p.infinite_yield_percent = tonumber(tbl.infinite_yield_percent) or 100
  p.availability_mode = (tbl.availability_mode == "manual") and "manual" or "researched"
  if type(tbl.manual_buildings) == "table" then p.manual_buildings = deep_copy_table(tbl.manual_buildings) end
  if tbl.mining_prod_override ~= nil then p.mining_prod_override = tonumber(tbl.mining_prod_override) end
  if type(tbl.recipe_prod_overrides) == "table" then p.recipe_prod_overrides = deep_copy_table(tbl.recipe_prod_overrides) end
  if type(tbl.resource_yields) == "table" then p.resource_yields = deep_copy_table(tbl.resource_yields) end
  if type(tbl.resource_priorities) == "table" then p.resource_priorities = deep_copy_table(tbl.resource_priorities) end

  p.targets = {}
  local next_tid = 1
  if type(tbl.targets) == "table" then
    for _, t in ipairs(tbl.targets) do
      if type(t) == "table" and (t.type == "item" or t.type == "fluid") and type(t.name) == "string" then
        local valid_proto = (t.type == "item" and prototypes.item[t.name]) or (t.type == "fluid" and prototypes.fluid[t.name])
        if valid_proto then
          p.targets[#p.targets + 1] = {
            id = next_tid,
            type = t.type,
            name = t.name,
            basis = (t.basis == "machines" or t.basis == "belts") and t.basis or "rate",
            value = tostring(tonumber(t.value) or 60),
            quality = type(t.quality) == "string" and t.quality or "normal",
          }
          next_tid = next_tid + 1
        end
      end
    end
  end
  p.next_target_id = next_tid

  if type(tbl.recipe_overrides) == "table" then p.recipe_overrides = deep_copy_table(tbl.recipe_overrides) end
  if type(tbl.material_recipe_choice) == "table" then p.material_recipe_choice = deep_copy_table(tbl.material_recipe_choice) end
  if type(tbl.recipe_priorities) == "table" then p.recipe_priorities = deep_copy_table(tbl.recipe_priorities) end
  if type(tbl.surplus_recycle) == "table" then p.surplus_recycle = deep_copy_table(tbl.surplus_recycle) end
  if type(tbl.disabled_recipes) == "table" then p.disabled_recipes = deep_copy_table(tbl.disabled_recipes) end
  if type(tbl.ignored_materials) == "table" then p.ignored_materials = deep_copy_table(tbl.ignored_materials) end

  sanitize_plan_fields(p, id, p.name)
  ps.plans[#ps.plans + 1] = p
  ps.active_plan_id = p.id
  ps.renaming_plan = false
  return p, nil
end

return state
