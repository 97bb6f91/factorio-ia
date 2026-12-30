-- Derived from factorio-calculator (Kirk McDonald, anthfgreco). Apache 2.0. Modified file: see NOTICE and CHANGES.md.
-- Prototype catalog built lazily per Lua session (never stored in `storage`).
local catalog = {}

local cached = nil

local function mat_key(kind, name)
  return kind .. ":" .. name
end

function catalog.mat_key(kind, name)
  return kind .. ":" .. name
end

function catalog.split_mat_key(key)
  local sep = string.find(key, ":", 1, true)
  if not sep then
    return "item", key
  end
  return string.sub(key, 1, sep - 1), string.sub(key, sep + 1)
end

-- Qualified material key helper ("item:iron-plate@rare", or "item:iron-plate" for normal/fluid)
function catalog.qmat_key(mk, quality)
  if not quality or quality == "normal" then
    return mk
  end
  local kind = catalog.split_mat_key(mk)
  if kind == "fluid" then
    return mk
  end
  return mk .. "@" .. quality
end

function catalog.split_qmat_key(qmk)
  local at = string.find(qmk, "@", 1, true)
  if not at then
    return qmk, "normal"
  end
  return string.sub(qmk, 1, at - 1), string.sub(qmk, at + 1)
end

function catalog.reset()
  cached = nil
end

local function is_parameter_or_unknown(proto)
  if proto.parameter then
    return true
  end
  local n = proto.name
  if string.sub(n, 1, 10) == "parameter-" or string.sub(n, -8) == "-unknown" then
    return true
  end
  return false
end

local function expected_product_amount(p)
  local amount
  if p.amount ~= nil then
    amount = p.amount
  elseif p.amount_min ~= nil or p.amount_max ~= nil then
    local mn = p.amount_min or p.amount_max or 0
    local mx = p.amount_max or p.amount_min or 0
    amount = (mn + mx) * 0.5
  else
    amount = 1
  end
  if p.extra_count_fraction then
    amount = amount + p.extra_count_fraction
  end
  local tried_pairs = p.probability or 1
  return amount * tried_pairs
end

function catalog.expected_product_amount(p)
  return expected_product_amount(p)
end

local function extract_energy_info(ent)
  local burner = ent.burner_prototype
  if burner then
    local cats = {}
    for k, v in pairs(burner.fuel_categories or {}) do
      if v then
        cats[#cats + 1] = k
      end
    end
    table.sort(cats)
    return {
      kind = "burner",
      fuel_categories = cats,
      effectivity = burner.effectivity or 1,
      drain_watts = 0,
      emissions_per_joule = burner.emissions_per_joule or {},
    }
  end
  local elec = ent.electric_energy_source_prototype
  if elec then
    return {
      kind = "electric",
      fuel_categories = nil,
      effectivity = 1,
      drain_watts = (elec.drain or 0) * 60,
      emissions_per_joule = elec.emissions_per_joule or {},
    }
  end
  if ent.heat_energy_source_prototype then
    return {
      kind = "heat",
      fuel_categories = nil,
      effectivity = 1,
      drain_watts = 0,
      emissions_per_joule = {},
    }
  end
  local fluid_e = ent.fluid_energy_source_prototype
  if fluid_e then
    return {
      kind = "fluid",
      fuel_categories = nil,
      effectivity = 1,
      drain_watts = 0,
      emissions_per_joule = fluid_e.emissions_per_joule or {},
    }
  end
  return {
    kind = "void",
    fuel_categories = nil,
    effectivity = 1,
    drain_watts = 0,
    emissions_per_joule = {},
  }
end

function catalog.get()
  if cached then
    return cached
  end

  local c = {
    crafting_machines = {},
    machine_by_name = {},
    mining_drills = {},
    drill_by_name = {},
    offshore_pumps = {},
    boilers = {},
    belts = {},
    belt_by_name = {},
    beacons = {},
    beacon_by_name = {},
    inserters = {},
    resources = {},
    infinite_resources = {},
    raw_resources_list = {},
    resource_producers = {},
    offshore_fluids = {},
    building_groups = {},
    availability_entity_names = {},
    availability_item_names = {},
    modules = {},
    module_by_name = {},
    quality_modules_desc = {},
    fuels_by_cat = {},
    fuel_by_name = {},
    qualities = {},
    quality_by_name = {},
    quality_index = {},
    place_items = {},
    producers_by_mat = {},
    recycling_by_item = {},
    recipes = {},
    recipe_names_sorted = {},
    planets = {},
    planet_by_name = {},
    default_surface_props = {},
  }

  -- 1. Map entity_name -> placing item prototypes & extract fuels
  for item_name, item_proto in pairs(prototypes.item) do
    if not is_parameter_or_unknown(item_proto) then
      local pr = item_proto.place_result
      if pr then
        local list = c.place_items[pr.name]
        if not list then
          list = {}
          c.place_items[pr.name] = list
        end
        list[#list + 1] = item_name
      end
      if item_proto.fuel_value and item_proto.fuel_value > 0 then
        for _, cat in ipairs(item_proto.fuel_categories or {}) do
          local entry = {
            name = item_name,
            proto = item_proto,
            category = cat,
            value = item_proto.fuel_value,
            emissions_multiplier = item_proto.fuel_emissions_multiplier or 1,
          }
          local list = c.fuels_by_cat[cat]
          if not list then
            list = {}
            c.fuels_by_cat[cat] = list
          end
          list[#list + 1] = entry
          if not c.fuel_by_name[item_name] then
            c.fuel_by_name[item_name] = entry
          end
        end
      end
    end
  end
  for _, list in pairs(c.fuels_by_cat) do
    table.sort(list, function(a, b)
      if a.value ~= b.value then
        return a.value < b.value
      end
      return a.name < b.name
    end)
  end

  -- 2. Qualities (sorted low -> high level)
  for q_name, q_proto in pairs(prototypes.quality) do
    if not q_proto.hidden then
      local q = {
        name = q_name,
        proto = q_proto,
        level = q_proto.level or 0,
        order = q_proto.order or q_name,
        next = q_proto.next and q_proto.next.name or nil,
        next_probability = q_proto.next_probability or 0,
        chain_probability = q_proto.chain_probability or 0,
        mining_drain_mult = q_proto.mining_drill_resource_drain_multiplier or 1,
        module_slots_bonus_crafter = q_proto.crafting_machine_module_slots_bonus or 0,
        module_slots_bonus_drill = q_proto.mining_drill_module_slots_bonus or 0,
        module_slots_bonus_beacon = q_proto.beacon_module_slots_bonus or 0,
      }
      c.qualities[#c.qualities + 1] = q
      c.quality_by_name[q_name] = q
    end
  end
  table.sort(c.qualities, function(a, b)
    if a.level ~= b.level then
      return a.level < b.level
    end
    return a.order < b.order
  end)
  for idx, q in ipairs(c.qualities) do
    c.quality_index[q.name] = idx
  end

  -- 3. Modules
  for m_name, m_proto in pairs(prototypes.get_item_filtered({ { filter = "type", type = "module" } })) do
    if not is_parameter_or_unknown(m_proto) and not m_proto.hidden then
      local normal_eff = m_proto.get_module_effects("normal") or {}
      local m = {
        name = m_name,
        proto = m_proto,
        category = m_proto.category,
        tier = m_proto.tier or 1,
        order = m_proto.order or m_name,
        base_quality = normal_eff.quality or 0,
        base_productivity = normal_eff.productivity or 0,
      }
      c.modules[#c.modules + 1] = m
      c.module_by_name[m_name] = m
      if m.base_quality > 0 then
        c.quality_modules_desc[#c.quality_modules_desc + 1] = m
      end
    end
  end
  table.sort(c.modules, function(a, b)
    if a.order ~= b.order then
      return a.order < b.order
    end
    return a.name < b.name
  end)
  table.sort(c.quality_modules_desc, function(a, b)
    if math.abs(a.base_quality - b.base_quality) > 1e-6 then
      return a.base_quality > b.base_quality
    end
    if a.tier ~= b.tier then
      return a.tier > b.tier
    end
    return a.name < b.name
  end)

  -- 4. Belts
  for b_name, b_proto in pairs(prototypes.get_entity_filtered({ { filter = "type", type = "transport-belt" } })) do
    if not b_proto.hidden and b_proto.belt_speed and b_proto.belt_speed > 0 then
      local b = {
        name = b_name,
        proto = b_proto,
        speed_ips = b_proto.belt_speed * 480,
        place_items = c.place_items[b_name] or { b_name },
      }
      c.belts[#c.belts + 1] = b
      c.belt_by_name[b_name] = b
    end
  end
  table.sort(c.belts, function(a, b)
    if a.speed_ips ~= b.speed_ips then
      return a.speed_ips < b.speed_ips
    end
    return a.name < b.name
  end)

  -- 5. Crafting machines (assembling-machine, furnace, rocket-silo)
  local crafter_protos = prototypes.get_entity_filtered({
    { filter = "type", type = "assembling-machine" },
    { filter = "type", type = "furnace" },
    { filter = "type", type = "rocket-silo" },
  })
  for e_name, e_proto in pairs(crafter_protos) do
    local base_speed = e_proto.get_crafting_speed("normal")
    if not e_proto.hidden and base_speed and base_speed > 0 and e_proto.crafting_categories then
      local er = e_proto.effect_receiver
      local base_prod = 0
      if er and er.base_effect and er.base_effect.productivity then
        base_prod = er.base_effect.productivity
      end
      local machine = {
        name = e_name,
        proto = e_proto,
        type = e_proto.type,
        crafting_categories = e_proto.crafting_categories,
        base_speed = base_speed,
        base_prod = base_prod,
        uses_beacon = (not er) or (er.uses_beacon_effects ~= false),
        uses_module = (not er) or (er.uses_module_effects ~= false),
        module_slots = e_proto.module_inventory_size or 0,
        allowed_effects = e_proto.allowed_effects,
        allowed_module_categories = e_proto.allowed_module_categories,
        energy_watts = (e_proto.energy_usage or 0) * 60,
        energy = extract_energy_info(e_proto),
        emissions_per_second = e_proto.emissions_per_second or {},
        heating_energy = e_proto.heating_energy or 0,
        drops_full_belt_stacks = e_proto.drops_full_belt_stacks == true,
        rocket_parts_required = (e_proto.type == "rocket-silo") and (e_proto.rocket_parts_required or 50) or nil,
        surface_conditions = e_proto.surface_conditions,
        place_items = c.place_items[e_name] or { e_name },
      }
      c.crafting_machines[#c.crafting_machines + 1] = machine
      c.machine_by_name[e_name] = machine
    end
  end
  table.sort(c.crafting_machines, function(a, b)
    return a.name < b.name
  end)

  -- 6. Mining drills
  for d_name, d_proto in pairs(prototypes.get_entity_filtered({ { filter = "type", type = "mining-drill" } })) do
    if not d_proto.hidden and d_proto.mining_speed and d_proto.mining_speed > 0 and d_proto.resource_categories then
      local takes_fluid = false
      for _, fb in ipairs(d_proto.fluidbox_prototypes or {}) do
        if fb.production_type == "input" or fb.production_type == "input-output" then
          takes_fluid = true
          break
        end
      end
      local er = d_proto.effect_receiver
      local base_prod = (er and er.base_effect and er.base_effect.productivity) or 0
      local drill = {
        name = d_name,
        proto = d_proto,
        type = "mining-drill",
        mining_speed = d_proto.mining_speed,
        resource_categories = d_proto.resource_categories,
        takes_fluid = takes_fluid,
        base_prod = base_prod,
        uses_beacon = (not er) or (er.uses_beacon_effects ~= false),
        uses_module = (not er) or (er.uses_module_effects ~= false),
        module_slots = d_proto.module_inventory_size or 0,
        allowed_effects = d_proto.allowed_effects,
        allowed_module_categories = d_proto.allowed_module_categories,
        energy_watts = (d_proto.energy_usage or 0) * 60,
        energy = extract_energy_info(d_proto),
        emissions_per_second = d_proto.emissions_per_second or {},
        heating_energy = d_proto.heating_energy or 0,
        drops_full_belt_stacks = d_proto.drops_full_belt_stacks == true,
        drain_percent = d_proto.resource_drain_rate_percent or 100,
        surface_conditions = d_proto.surface_conditions,
        place_items = c.place_items[d_name] or { d_name },
      }
      c.mining_drills[#c.mining_drills + 1] = drill
      c.drill_by_name[d_name] = drill
    end
  end
  table.sort(c.mining_drills, function(a, b)
    return a.name < b.name
  end)

  -- 7. Offshore pumps
  for p_name, p_proto in pairs(prototypes.get_entity_filtered({ { filter = "type", type = "offshore-pump" } })) do
    if not p_proto.hidden then
      local pump = {
        name = p_name,
        proto = p_proto,
        type = "offshore-pump",
        pumping_speed = p_proto.get_pumping_speed("normal") * 60,
        energy_watts = (p_proto.energy_usage or 0) * 60,
        energy = extract_energy_info(p_proto),
        emissions_per_second = p_proto.emissions_per_second or {},
        heating_energy = p_proto.heating_energy or 0,
        surface_conditions = p_proto.surface_conditions,
        place_items = c.place_items[p_name] or { p_name },
      }
      c.offshore_pumps[#c.offshore_pumps + 1] = pump
    end
  end
  table.sort(c.offshore_pumps, function(a, b)
    return a.pumping_speed < b.pumping_speed
  end)

  -- 8. Beacons
  for b_name, b_proto in pairs(prototypes.get_entity_filtered({ { filter = "type", type = "beacon" } })) do
    if not b_proto.hidden then
      local b = {
        name = b_name,
        proto = b_proto,
        distribution_effectivity = b_proto.distribution_effectivity or 1.5,
        bonus_per_quality = b_proto.distribution_effectivity_bonus_per_quality_level or 0,
        profile = b_proto.profile,
        module_slots = b_proto.module_inventory_size or 2,
        allowed_effects = b_proto.allowed_effects,
        energy_watts = (b_proto.energy_usage or 0) * 60,
        heating_energy = b_proto.heating_energy or 0,
        place_items = c.place_items[b_name] or { b_name },
      }
      c.beacons[#c.beacons + 1] = b
      c.beacon_by_name[b_name] = b
    end
  end
  table.sort(c.beacons, function(a, b)
    return a.name < b.name
  end)

  -- 8b. Inserters (for orientative throughput estimation)
  for i_name, i_proto in pairs(prototypes.get_entity_filtered({ { filter = "type", type = "inserter" } })) do
    if not is_parameter_or_unknown(i_proto) and not i_proto.hidden then
      local rot_speed = (i_proto.get_inserter_rotation_speed and i_proto.get_inserter_rotation_speed("normal"))
        or i_proto.rotation_speed
        or 0
      if rot_speed > 0 then
        c.inserters[#c.inserters + 1] = {
          name = i_name,
          proto = i_proto,
          rotation_speed = rot_speed,
          cycles_per_sec = rot_speed * 60,
          is_bulk = i_proto.bulk == true,
          stack_bonus = i_proto.inserter_stack_size_bonus or 0,
          uses_force_bonus = i_proto.uses_inserter_stack_size_bonus ~= false,
          place_items = c.place_items[i_name] or { i_name },
        }
      end
    end
  end
  table.sort(c.inserters, function(a, b)
    if math.abs(a.cycles_per_sec - b.cycles_per_sec) > 1e-6 then
      return a.cycles_per_sec > b.cycles_per_sec
    end
    return a.name < b.name
  end)

  -- 9. Resources
  for r_name, r_proto in pairs(prototypes.get_entity_filtered({ { filter = "type", type = "resource" } })) do
    local mp = r_proto.mineable_properties
    if mp and mp.mining_time and mp.mining_time > 0 and mp.products and #mp.products > 0 then
      local res = {
        name = r_name,
        proto = r_proto,
        category = r_proto.resource_category or "basic-solid",
        mining_time = mp.mining_time,
        required_fluid = mp.required_fluid,
        fluid_amount = mp.fluid_amount or 0,
        products = mp.products,
        infinite = r_proto.infinite_resource == true,
        normal_amount = r_proto.normal_resource_amount or 1,
        minimum_amount = r_proto.minimum_resource_amount or 1,
      }
      c.resources[r_name] = res
      c.raw_resources_list[#c.raw_resources_list + 1] = res
      if res.infinite then
        c.infinite_resources[#c.infinite_resources + 1] = res
      end
      for _, prod in ipairs(mp.products) do
        local mk = mat_key(prod.type, prod.name)
        local list = c.resource_producers[mk]
        if not list then
          list = {}
          c.resource_producers[mk] = list
        end
        list[#list + 1] = r_name
      end
    end
  end
  table.sort(c.raw_resources_list, function(a, b) return a.name < b.name end)
  table.sort(c.infinite_resources, function(a, b) return a.name < b.name end)
  for _, list in pairs(c.resource_producers) do
    table.sort(list)
  end

  -- 10. Offshore tile fluids
  for _, t_proto in pairs(prototypes.tile) do
    if t_proto.fluid then
      c.offshore_fluids[t_proto.fluid.name] = true
    end
  end
  c.offshore_fluids["water"] = true

  -- 11. Surface properties & Space locations / Planets
  for sp_name, sp_proto in pairs(prototypes.surface_property) do
    c.default_surface_props[sp_name] = sp_proto.default_value or 0
  end
  for loc_name, loc_proto in pairs(prototypes.space_location) do
    if not loc_proto.hidden then
      local ok_heat, heat_req = pcall(function() return loc_proto.entities_require_heating end)
      local ok_poll, poll_proto = pcall(function() return loc_proto.pollutant_type end)
      local needs_heat = (ok_heat and heat_req == true) or (loc_name == "aquilo")
      local poll_name = (ok_poll and poll_proto and poll_proto.name) or nil
      if not poll_name then
        if loc_name == "nauvis" then
          poll_name = "pollution"
        elseif loc_name == "gleba" then
          poll_name = "spores"
        end
      end
      local p = {
        name = loc_name,
        proto = loc_proto,
        localised_name = loc_proto.localised_name,
        surface_properties = loc_proto.surface_properties or {},
        needs_heating = needs_heat,
        pollutant_type = poll_name,
        order = loc_proto.order or loc_name,
      }
      c.planets[#c.planets + 1] = p
      c.planet_by_name[loc_name] = p
    end
  end
  table.sort(c.planets, function(a, b)
    if a.order ~= b.order then
      return a.order < b.order
    end
    return a.name < b.name
  end)

  -- 12. Recipes
  for rec_name, rec_proto in pairs(prototypes.recipe) do
    if not is_parameter_or_unknown(rec_proto) then
      local sg = rec_proto.subgroup and rec_proto.subgroup.name or ""
      if sg ~= "fill-barrel" and sg ~= "empty-barrel" then
        local products = rec_proto.products or {}
        local has_positive_product = false
        for _, prod in ipairs(products) do
          if expected_product_amount(prod) > 0 then
            has_positive_product = true
            break
          end
        end
        if has_positive_product then
          local is_recycling = (sg == "recycling") or (string.sub(rec_name, -10) == "-recycling")
          local ings = rec_proto.ingredients or {}
          local rec_entry = {
            name = rec_name,
            proto = rec_proto,
            categories = rec_proto.categories or { "crafting" },
            energy = math.max(0.001, rec_proto.energy or 0.5),
            ingredients = ings,
            products = products,
            main_product = rec_proto.main_product,
            allowed_effects = rec_proto.allowed_effects,
            allowed_module_categories = rec_proto.allowed_module_categories,
            max_prod = rec_proto.maximum_productivity or 3.0,
            surface_conditions = rec_proto.surface_conditions,
            can_set_quality = rec_proto.can_set_quality ~= false,
            is_recycling = is_recycling,
            order = rec_proto.order or rec_name,
          }
          c.recipes[rec_name] = rec_entry
          c.recipe_names_sorted[#c.recipe_names_sorted + 1] = rec_name

          if is_recycling and #ings == 1 and ings[1].type == "item" then
            if not c.recycling_by_item[ings[1].name] then
              c.recycling_by_item[ings[1].name] = rec_name
            end
          end

          for _, prod in ipairs(products) do
            if expected_product_amount(prod) > 0 then
              local mk = mat_key(prod.type, prod.name)
              local list = c.producers_by_mat[mk]
              if not list then
                list = {}
                c.producers_by_mat[mk] = list
              end
              list[#list + 1] = rec_name
            end
          end
        end
      end
    end
  end

  table.sort(c.recipe_names_sorted)
  for _, list in pairs(c.producers_by_mat) do
    table.sort(list, function(a, b)
      local ra = c.recipes[a]
      local rb = c.recipes[b]
      if ra.is_recycling ~= rb.is_recycling then
        return not ra.is_recycling
      end
      if ra.order ~= rb.order then
        return ra.order < rb.order
      end
      return a < b
    end)
  end

  -- 13. Availability entity/item lists & manual building groups (only groups with > 1 entity)
  local ent_set = {}
  local item_set = {}
  local function reg_ent(name, place_items)
    if not ent_set[name] then
      ent_set[name] = true
      c.availability_entity_names[#c.availability_entity_names + 1] = name
    end
    for _, iname in ipairs(place_items or {}) do
      if not item_set[iname] then
        item_set[iname] = true
        c.availability_item_names[#c.availability_item_names + 1] = iname
      end
    end
  end

  local grp_asm = {}
  local grp_furnace = {}
  local grp_chem = {}
  for _, m in ipairs(c.crafting_machines) do
    reg_ent(m.name, m.place_items)
    if m.type == "furnace" then
      grp_furnace[#grp_furnace + 1] = m
    elseif m.crafting_categories["chemistry"] or m.crafting_categories["oil-processing"] then
      grp_chem[#grp_chem + 1] = m
    else
      grp_asm[#grp_asm + 1] = m
    end
  end
  for _, d in ipairs(c.mining_drills) do reg_ent(d.name, d.place_items) end
  for _, b in ipairs(c.belts) do reg_ent(b.name, b.place_items) end
  for _, p in ipairs(c.offshore_pumps) do reg_ent(p.name, p.place_items) end
  for _, bc in ipairs(c.beacons) do reg_ent(bc.name, bc.place_items) end
  for _, ins in ipairs(c.inserters) do reg_ent(ins.name, ins.place_items) end
  for _, m in ipairs(c.modules) do
    if not item_set[m.name] then
      item_set[m.name] = true
      c.availability_item_names[#c.availability_item_names + 1] = m.name
    end
  end
  for fname, _ in pairs(c.fuel_by_name) do
    if not item_set[fname] then
      item_set[fname] = true
      c.availability_item_names[#c.availability_item_names + 1] = fname
    end
  end
  table.sort(c.availability_entity_names)
  table.sort(c.availability_item_names)

  local raw_groups = {
    { key = "assemblers", title = "Assembling machines / Crafting", items = grp_asm },
    { key = "furnaces", title = "Furnaces / Smelting", items = grp_furnace },
    { key = "chemistry", title = "Chemistry / Refining", items = grp_chem },
    { key = "drills", title = "Drills / Pumping", items = c.mining_drills },
    { key = "belts", title = "Transport belts", items = c.belts },
    { key = "pumps", title = "Offshore pumps", items = c.offshore_pumps },
  }
  for _, g in ipairs(raw_groups) do
    if #g.items > 1 then
      c.building_groups[#c.building_groups + 1] = g
    end
  end

  cached = c
  return c
end

return catalog
