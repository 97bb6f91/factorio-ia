-- Derivado de factorio-calculator (Kirk McDonald, anthfgreco). Apache 2.0. Archivo modificado: ver NOTICE y CAMBIOS.md.
local catalog = require("scripts.catalog")

local context = {}

local function check_surface_conditions(conditions, surf_props, default_props)
  if not conditions or not surf_props then
    return true
  end
  for _, cond in ipairs(conditions) do
    local prop = cond.property
    local val = surf_props[prop]
    if val == nil then
      val = default_props[prop] or 0
    end
    if cond.min ~= nil and val < cond.min then
      return false
    end
    if cond.max ~= nil and val > cond.max then
      return false
    end
  end
  return true
end

local function compute_unlocked_items(force, cat)
  local unlocked = {}
  -- Starter basic items always available early-game
  unlocked["stone"] = true
  unlocked["coal"] = true
  unlocked["iron-ore"] = true
  unlocked["copper-ore"] = true
  unlocked["wood"] = true
  unlocked["iron-plate"] = true
  unlocked["burner-mining-drill"] = true
  unlocked["stone-furnace"] = true

  for _, force_recipe in pairs(force.recipes) do
    if force_recipe.enabled then
      local rec = cat.recipes[force_recipe.name]
      if rec then
        for _, prod in ipairs(rec.products) do
          if prod.type == "item" then
            unlocked[prod.name] = true
          end
        end
      end
    end
  end
  return unlocked
end

local function is_entity_unlocked(place_items, unlocked_items, auto_tech)
  if not auto_tech then
    return true
  end
  for _, item_name in ipairs(place_items) do
    if unlocked_items[item_name] then
      return true
    end
  end
  return false
end

local function resolve_surface_info(player, plan, cat)
  local mode = (plan and plan.surface_mode) or "current"
  if mode == "any" then
    return nil, { "fci.surface-any" }, "any", false
  end

  if mode == "current" then
    local surf = player.surface
    local props = {}
    for prop_name, def_val in pairs(cat.default_surface_props) do
      local ok, val = pcall(function()
        return surf.get_property(prop_name)
      end)
      props[prop_name] = (ok and val ~= nil) and val or def_val
    end
    local label = surf.planet and surf.planet.prototype.localised_name or surf.localised_name or surf.name
    local poll_type = surf.pollutant_type and surf.pollutant_type.name or nil
    local needs_heat = false
    if surf.planet then
      local ok_h, h = pcall(function() return surf.planet.prototype.entities_require_heating end)
      needs_heat = (ok_h and h == true) or (surf.planet.name == "aquilo")
      if not poll_type and cat.planet_by_name[surf.planet.name] then
        poll_type = cat.planet_by_name[surf.planet.name].pollutant_type
      end
    end
    return props, label, poll_type, needs_heat
  end

  local planet = cat.planet_by_name[mode]
  if planet then
    return planet.surface_properties, planet.localised_name, planet.pollutant_type, planet.needs_heating
  end
  return nil, mode, nil, (mode == "aquilo")
end

function context.is_entity_available(ctx, entity_name, place_items)
  local mode = ctx.availability_mode or "researched"
  if mode == "manual" then
    return ctx.manual_buildings and ctx.manual_buildings[entity_name] == true
  end
  return is_entity_unlocked(place_items or { entity_name }, ctx.unlocked_items, ctx.auto_tech)
end

function context.is_module_available(ctx, mod_name)
  return context.is_module_unlocked(ctx, mod_name)
end

function context.build(player, plan)
  local cat = catalog.get()
  local force = player.force
  local auto_tech = (not plan) or (plan.auto_tech ~= false)
  local prefer_electric = (not plan) or (plan.prefer_electric ~= false)
  local avail_mode = (plan and plan.availability_mode == "manual") and "manual" or "researched"

  local unlocked_items = auto_tech and compute_unlocked_items(force, cat) or nil
  local surf_props, surf_label, pollutant_type, needs_heating = resolve_surface_info(player, plan, cat)

  -- Unlocked qualities
  local unlocked_qualities = {}
  local unlocked_quality_set = {}
  local max_quality = "normal"
  for _, q in ipairs(cat.qualities) do
    local ok = (q.name == "normal") or (not auto_tech) or force.is_quality_unlocked(q.name)
    if ok then
      unlocked_qualities[#unlocked_qualities + 1] = q
      unlocked_quality_set[q.name] = true
      max_quality = q.name
    end
  end
  if #unlocked_qualities == 0 then
    unlocked_qualities[1] = { name = "normal", level = 0, order = "a", module_slots_bonus_crafter = 0, module_slots_bonus_drill = 0 }
    unlocked_quality_set["normal"] = true
  end

  local unlocked_recipe_count = 0
  local total_recipe_count = #cat.recipe_names_sorted
  for _, rec_name in ipairs(cat.recipe_names_sorted) do
    local fr = force.recipes[rec_name]
    if (not auto_tech) or (fr and fr.enabled) then
      unlocked_recipe_count = unlocked_recipe_count + 1
    end
  end

  local pre_ctx = {
    catalog = cat,
    force = force,
    auto_tech = auto_tech,
    availability_mode = avail_mode,
    manual_buildings = (plan and plan.manual_buildings) or {},
    unlocked_items = unlocked_items,
  }

  -- Belt selection: manual override -> available (mode) -> researched fallback -> first belt
  local chosen_belt = nil
  if plan and plan.belt_override and cat.belt_by_name[plan.belt_override] then
    chosen_belt = cat.belt_by_name[plan.belt_override]
  else
    for _, b in ipairs(cat.belts) do
      if context.is_entity_available(pre_ctx, b.name, b.place_items) then
        chosen_belt = b
      end
    end
    if not chosen_belt then
      for _, b in ipairs(cat.belts) do
        if is_entity_unlocked(b.place_items, unlocked_items, auto_tech) then
          chosen_belt = b
        end
      end
    end
    if not chosen_belt then
      chosen_belt = cat.belts[1]
    end
  end

  local belt_stack = (plan and plan.belt_stack_override) or (1 + (force.belt_stack_size_bonus or 0))
  belt_stack = math.max(1, belt_stack)

  -- Default chemical fuel selection: override -> unlocked -> fallback
  local chosen_fuel = nil
  if plan and plan.fuel_override and cat.fuel_by_name[plan.fuel_override] then
    chosen_fuel = cat.fuel_by_name[plan.fuel_override]
  else
    local chem_fuels = cat.fuels_by_cat["chemical"] or {}
    if unlocked_items and unlocked_items["coal"] and cat.fuel_by_name["coal"] then
      chosen_fuel = cat.fuel_by_name["coal"]
    else
      for _, f in ipairs(chem_fuels) do
        if (not auto_tech) or unlocked_items[f.name] then
          chosen_fuel = f
          break
        end
      end
    end
    if not chosen_fuel then
      chosen_fuel = chem_fuels[1]
    end
  end

  -- Beacon selection
  local chosen_beacon = nil
  for _, b in ipairs(cat.beacons) do
    if is_entity_unlocked(b.place_items, unlocked_items, auto_tech) then
      chosen_beacon = b
      break
    end
  end
  if not chosen_beacon then
    chosen_beacon = cat.beacons[1]
  end

  -- Default qualities (clamped to unlocked)
  local default_quality = (plan and plan.default_machine_quality) or "normal"
  if not unlocked_quality_set[default_quality] then
    default_quality = "normal"
  end
  local default_module_quality = (plan and plan.default_module_quality) or default_quality
  if not unlocked_quality_set[default_module_quality] then
    default_module_quality = "normal"
  end
  local default_beacon_quality = (plan and plan.default_beacon_quality) or default_quality
  if not unlocked_quality_set[default_beacon_quality] then
    default_beacon_quality = "normal"
  end

  -- Recycler availability
  local recycler_machine = cat.machine_by_name["recycler"]
  local recycler_unlocked = (recycler_machine ~= nil) and is_entity_unlocked(recycler_machine.place_items, unlocked_items, auto_tech)

  -- Best researched quality module
  local best_quality_module = nil
  for _, qm in ipairs(cat.quality_modules_desc) do
    if (not auto_tech) or (unlocked_items and unlocked_items[qm.name]) then
      best_quality_module = qm.name
      break
    end
  end

  -- Orientative best available inserter throughput (items/s, strict label "aprox.")
  local best_inserter = nil
  for _, ins in ipairs(cat.inserters) do
    if context.is_entity_available(pre_ctx, ins.name, ins.place_items) then
      best_inserter = ins
      break
    end
  end
  if not best_inserter then
    for _, ins in ipairs(cat.inserters) do
      if is_entity_unlocked(ins.place_items, unlocked_items, auto_tech) then
        best_inserter = ins
        break
      end
    end
  end
  if not best_inserter then
    best_inserter = cat.inserters[1]
  end
  local inserter_ips = 0
  if best_inserter then
    local force_b = 0
    if best_inserter.uses_force_bonus then
      force_b = best_inserter.is_bulk and (force.bulk_inserter_capacity_bonus or 0) or (force.inserter_stack_size_bonus or 0)
    end
    local stack_cap = 1 + (best_inserter.stack_bonus or 0) + force_b
    inserter_ips = best_inserter.cycles_per_sec * stack_cap
  end

  local detected_mining_prod = force.mining_drill_productivity_bonus or 0
  local eff_mining_prod = (plan and plan.mining_prod_override ~= nil)
    and (math.max(0, plan.mining_prod_override) / 100)
    or detected_mining_prod

  return {
    catalog = cat,
    force = force,
    auto_tech = auto_tech,
    prefer_electric = prefer_electric,
    availability_mode = avail_mode,
    manual_buildings = (plan and plan.manual_buildings) or {},
    unlocked_items = unlocked_items,
    surface_props = surf_props,
    surface_label = surf_label,
    pollutant_type = pollutant_type,
    needs_heating = needs_heating,
    unlocked_qualities = unlocked_qualities,
    unlocked_quality_set = unlocked_quality_set,
    max_quality = max_quality,
    default_quality = default_quality,
    default_module_quality = default_module_quality,
    default_beacon_quality = default_beacon_quality,
    belt = chosen_belt,
    belt_stack = belt_stack,
    belt_rate = chosen_belt and (chosen_belt.speed_ips * belt_stack) or 15,
    fuel = chosen_fuel,
    beacon = chosen_beacon,
    recycler_machine = recycler_machine,
    recycler_unlocked = recycler_unlocked,
    best_quality_module = best_quality_module,
    inserter = best_inserter,
    inserter_ips = inserter_ips,
    detected_mining_prod = detected_mining_prod,
    mining_prod = eff_mining_prod,
    recipe_prod_overrides = (plan and plan.recipe_prod_overrides) or {},
    unlocked_recipe_count = unlocked_recipe_count,
    total_recipe_count = total_recipe_count,
    active_mod_count = table_size(script.active_mods),
  }
end

function context.is_recipe_unlocked(ctx, rec_name)
  if not ctx.auto_tech then
    return true
  end
  local fr = ctx.force.recipes[rec_name]
  return fr ~= nil and fr.enabled
end

function context.is_recipe_allowed_on_surface(ctx, rec)
  return check_surface_conditions(rec.surface_conditions, ctx.surface_props, ctx.catalog.default_surface_props)
end

function context.get_recipe_prod_bonus(ctx, rec_name)
  if ctx.recipe_prod_overrides and ctx.recipe_prod_overrides[rec_name] ~= nil then
    return math.max(0, ctx.recipe_prod_overrides[rec_name]) / 100
  end
  local fr = ctx.force.recipes[rec_name]
  if fr then
    return fr.productivity_bonus or 0
  end
  return 0
end

function context.is_machine_unlocked(ctx, machine)
  return is_entity_unlocked(machine.place_items, ctx.unlocked_items, ctx.auto_tech)
end

function context.is_module_unlocked(ctx, mod_name)
  if not ctx.auto_tech then
    return true
  end
  return ctx.unlocked_items and ctx.unlocked_items[mod_name] == true
end

function context.get_effective_module_slots(ctx, machine, quality_name, is_drill)
  local base = machine.module_slots or 0
  if base <= 0 then
    return 0
  end
  local q_entry = ctx.catalog.quality_by_name[quality_name or "normal"]
  if not q_entry then
    return base
  end
  local bonus = is_drill and (q_entry.module_slots_bonus_drill or 0) or (q_entry.module_slots_bonus_crafter or 0)
  return math.max(0, base + bonus)
end

function context.get_compatible_machines(ctx, rec)
  local list = {}
  for _, m in ipairs(ctx.catalog.crafting_machines) do
    local matches_cat = false
    for _, cat_name in ipairs(rec.categories) do
      if m.crafting_categories[cat_name] then
        matches_cat = true
        break
      end
    end
    if matches_cat and check_surface_conditions(m.surface_conditions, ctx.surface_props, ctx.catalog.default_surface_props) then
      list[#list + 1] = m
    end
  end
  return list
end

local function sort_machines_pool(pool, ctx, q)
  table.sort(pool, function(a, b)
    local ap = a.base_prod > 0
    local bp = b.base_prod > 0
    if ap ~= bp then
      return ap
    end
    if a.base_prod ~= b.base_prod then
      return a.base_prod > b.base_prod
    end
    if ctx.prefer_electric then
      local ae = a.energy.kind == "electric"
      local be = b.energy.kind == "electric"
      if ae ~= be then
        return ae
      end
    end
    local sa = a.proto.get_crafting_speed(q) or a.base_speed
    local sb = b.proto.get_crafting_speed(q) or b.base_speed
    if math.abs(sa - sb) > 1e-6 then
      return sa > sb
    end
    if a.module_slots ~= b.module_slots then
      return a.module_slots > b.module_slots
    end
    return a.name < b.name
  end)
end

-- Returns (chosen_machine, is_missing_owned_fallback, best_researched_machine)
function context.choose_machine(ctx, rec, override_name, quality_name)
  local q = ctx.unlocked_quality_set[quality_name] and quality_name or ctx.default_quality
  local candidates = context.get_compatible_machines(ctx, rec)
  if #candidates == 0 then
    return nil, false, nil
  end

  local researched_pool = {}
  for _, m in ipairs(candidates) do
    if context.is_machine_unlocked(ctx, m) then
      researched_pool[#researched_pool + 1] = m
    end
  end
  if #researched_pool == 0 then
    for _, m in ipairs(candidates) do researched_pool[#researched_pool + 1] = m end
  end
  sort_machines_pool(researched_pool, ctx, q)
  local best_researched = researched_pool[1]

  if override_name then
    for _, m in ipairs(candidates) do
      if m.name == override_name then
        return m, false, best_researched
      end
    end
  end

  if ctx.availability_mode == "manual" then
    local avail_pool = {}
    for _, m in ipairs(candidates) do
      if context.is_entity_available(ctx, m.name, m.place_items) then
        avail_pool[#avail_pool + 1] = m
      end
    end
    if #avail_pool > 0 then
      sort_machines_pool(avail_pool, ctx, q)
      return avail_pool[1], false, best_researched
    end
    return best_researched, true, best_researched
  end

  return best_researched, false, best_researched
end

-- Returns (chosen_drill, is_missing_owned_fallback, best_researched_drill)
function context.choose_miner(ctx, res, override_name)
  local candidates = {}
  for _, d in ipairs(ctx.catalog.mining_drills) do
    if d.resource_categories[res.category]
      and (not res.required_fluid or d.takes_fluid)
      and check_surface_conditions(d.surface_conditions, ctx.surface_props, ctx.catalog.default_surface_props)
    then
      candidates[#candidates + 1] = d
    end
  end
  if #candidates == 0 then
    return nil, false, nil
  end

  local function sort_drills(pool)
    table.sort(pool, function(a, b)
      if ctx.prefer_electric then
        local ae = a.energy.kind == "electric"
        local be = b.energy.kind == "electric"
        if ae ~= be then
          return ae
        end
      end
      if math.abs(a.mining_speed - b.mining_speed) > 1e-6 then
        return a.mining_speed > b.mining_speed
      end
      if a.drain_percent ~= b.drain_percent then
        return a.drain_percent < b.drain_percent
      end
      return a.name < b.name
    end)
  end

  local researched_pool = {}
  for _, d in ipairs(candidates) do
    if context.is_machine_unlocked(ctx, d) then
      researched_pool[#researched_pool + 1] = d
    end
  end
  if #researched_pool == 0 then
    for _, d in ipairs(candidates) do researched_pool[#researched_pool + 1] = d end
  end
  sort_drills(researched_pool)
  local best_researched = researched_pool[1]

  if override_name then
    for _, d in ipairs(candidates) do
      if d.name == override_name then
        return d, false, best_researched
      end
    end
  end

  if ctx.availability_mode == "manual" then
    local avail_pool = {}
    for _, d in ipairs(candidates) do
      if context.is_entity_available(ctx, d.name, d.place_items) then
        avail_pool[#avail_pool + 1] = d
      end
    end
    if #avail_pool > 0 then
      sort_drills(avail_pool)
      return avail_pool[1], false, best_researched
    end
    return best_researched, true, best_researched
  end

  return best_researched, false, best_researched
end

-- Returns (chosen_pump, is_missing_owned_fallback, best_researched_pump)
function context.choose_offshore_pump(ctx, override_name)
  local candidates = {}
  for _, p in ipairs(ctx.catalog.offshore_pumps) do
    if check_surface_conditions(p.surface_conditions, ctx.surface_props, ctx.catalog.default_surface_props) then
      candidates[#candidates + 1] = p
    end
  end
  if #candidates == 0 then
    candidates = ctx.catalog.offshore_pumps
  end

  local best_researched = nil
  for _, p in ipairs(candidates) do
    if is_entity_unlocked(p.place_items, ctx.unlocked_items, ctx.auto_tech) then
      best_researched = p
    end
  end
  best_researched = best_researched or candidates[1]

  if override_name then
    for _, p in ipairs(candidates) do
      if p.name == override_name then
        return p, false, best_researched
      end
    end
  end

  if ctx.availability_mode == "manual" then
    local best_avail = nil
    for _, p in ipairs(candidates) do
      if context.is_entity_available(ctx, p.name, p.place_items) then
        best_avail = p
      end
    end
    if best_avail then
      return best_avail, false, best_researched
    end
    return best_researched, true, best_researched
  end

  return best_researched, false, best_researched
end

function context.choose_fuel_for(ctx, energy_info)
  if not energy_info or energy_info.kind ~= "burner" then
    return nil
  end
  for _, cat_name in ipairs(energy_info.fuel_categories or {}) do
    if cat_name == "chemical" and ctx.fuel then
      return ctx.fuel
    end
    local list = ctx.catalog.fuels_by_cat[cat_name]
    if list and #list > 0 then
      if ctx.unlocked_items then
        for _, f in ipairs(list) do
          if ctx.unlocked_items[f.name] then
            return f
          end
        end
      end
      return list[1]
    end
  end
  return nil
end

return context
