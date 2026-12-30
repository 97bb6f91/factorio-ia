-- Derived from factorio-calculator (Kirk McDonald, anthfgreco). Apache 2.0. Modified file: see NOTICE and CHANGES.md.
local catalog = require("scripts.catalog")
local context = require("scripts.context")

local solver = {}

local EPS = 1e-9
local MAX_PIVOTS = 900

local function sorted_keys(tbl)
  local keys = {}
  for k, _ in pairs(tbl) do
    keys[#keys + 1] = k
  end
  table.sort(keys)
  return keys
end

local function is_module_compatible(rec, machine, mod_entry, quality_name, is_drill)
  if rec and rec.allowed_module_categories and not rec.allowed_module_categories[mod_entry.category] then
    return false
  end
  if machine.allowed_module_categories and not machine.allowed_module_categories[mod_entry.category] then
    return false
  end
  local eff = mod_entry.proto.get_module_effects(quality_name) or {}
  for eff_name, val in pairs(eff) do
    if val and val ~= 0 then
      if (eff_name == "productivity" and val > 0) or (eff_name == "quality" and val > 0) then
        local rec_allow = (not rec) or (not rec.allowed_effects) or (rec.allowed_effects[eff_name] == true)
        local mach_allow = (not machine.allowed_effects) or (machine.allowed_effects[eff_name] == true)
        if not (rec_allow and mach_allow) then
          return false
        end
      end
    end
  end
  if is_drill and rec == nil and mod_entry.base_quality > 0 then
    if machine.allowed_effects and machine.allowed_effects["quality"] == false then
      return false
    end
  end
  return true
end

local function get_recipe_module_list(rec, machine, ctx, plan, override, q, is_drill, force_quality_mod)
  local slots = context.get_effective_module_slots(ctx, machine, q, is_drill)
  if slots <= 0 or not machine.uses_module then
    return {}
  end
  local chosen = {}
  local ov_mods = override and override.modules
  for i = 1, slots do
    local mod_name = (ov_mods and ov_mods[i])
      or (force_quality_mod and ctx.best_quality_module)
      or (plan and plan.default_module)
    if mod_name and ctx.catalog.module_by_name[mod_name] then
      local mod_entry = ctx.catalog.module_by_name[mod_name]
      if is_module_compatible(rec, machine, mod_entry, q, is_drill) then
        chosen[i] = mod_name
      end
    end
  end
  return chosen
end

local function compute_effects(rec, machine, ctx, plan, override, is_drill, force_quality_mod)
  local q = (override and override.quality) or ctx.default_quality
  if not ctx.unlocked_quality_set[q] then
    q = "normal"
  end
  local mq = (override and override.quality) or ctx.default_module_quality or q
  if not ctx.unlocked_quality_set[mq] then
    mq = "normal"
  end
  local bq = (override and override.quality) or ctx.default_beacon_quality or q
  if not ctx.unlocked_quality_set[bq] then
    bq = "normal"
  end

  local speed_mod = 0
  local prod_mod = 0
  local cons_mod = 0
  local poll_mod = 0
  local qual_mod = 0

  local mod_list = get_recipe_module_list(rec, machine, ctx, plan, override, q, is_drill, force_quality_mod)
  for _, mod_name in pairs(mod_list) do
    local m = ctx.catalog.module_by_name[mod_name]
    if m then
      local eff = m.proto.get_module_effects(mq) or {}
      speed_mod = speed_mod + (eff.speed or 0)
      prod_mod = prod_mod + (eff.productivity or 0)
      cons_mod = cons_mod + (eff.consumption or 0)
      poll_mod = poll_mod + (eff.pollution or 0)
      qual_mod = qual_mod + (eff.quality or 0)
    end
  end

  -- Beacon effects (Factorio 2.0/2.1 diminishing curve + quality scaling)
  local beacon_count = (override and override.beacon_count) or (plan and plan.default_beacon_count) or 0
  local beacon_mod_name = (override and override.beacon_module) or (plan and plan.default_beacon_module)
  local beacon = ctx.beacon
  local beacon_power_per_machine = 0

  if beacon and machine.uses_beacon and beacon_count > 0 and beacon_mod_name and ctx.catalog.module_by_name[beacon_mod_name] then
    local bm = ctx.catalog.module_by_name[beacon_mod_name]
    local eff = bm.proto.get_module_effects(mq) or {}
    local ok = true
    if beacon.allowed_effects then
      for eff_name, val in pairs(eff) do
        if val and val > 0 and (eff_name == "productivity" or eff_name == "quality") and not beacon.allowed_effects[eff_name] then
          ok = false
        end
      end
    end
    if rec and rec.allowed_effects and eff.productivity and eff.productivity > 0 and not rec.allowed_effects["productivity"] then
      ok = false
    end
    if ok then
      local profile = beacon.profile
      local profile_mult
      if profile and #profile > 0 then
        local idx = math.min(math.max(1, math.floor(beacon_count)), #profile)
        profile_mult = profile[idx]
      else
        profile_mult = 1 / math.sqrt(beacon_count)
      end
      local q_proto = ctx.catalog.quality_by_name[bq] and ctx.catalog.quality_by_name[bq].proto
      local q_level = q_proto and (q_proto.level or 0) or 0
      local dist_eff = beacon.distribution_effectivity + q_level * beacon.bonus_per_quality
      local beacon_slots = (beacon.module_slots or 2)
      if q_proto and ctx.catalog.quality_by_name[bq].module_slots_bonus_beacon then
        beacon_slots = beacon_slots + ctx.catalog.quality_by_name[bq].module_slots_bonus_beacon
      end
      local scale = beacon_count * profile_mult * dist_eff * beacon_slots
      speed_mod = speed_mod + (eff.speed or 0) * scale
      prod_mod = prod_mod + (eff.productivity or 0) * scale
      cons_mod = cons_mod + (eff.consumption or 0) * scale
      poll_mod = poll_mod + (eff.pollution or 0) * scale

      local b_drain_mult = q_proto and (q_proto.beacon_power_usage_multiplier or 1) or 1
      beacon_power_per_machine = beacon.energy_watts * b_drain_mult * beacon_count
    end
  end

  local speed_mult = math.max(0.2, 1 + speed_mod)
  local cons_mult = math.max(0.2, 1 + cons_mod)
  local base_prod = machine.base_prod or 0
  local tech_prod = rec and context.get_recipe_prod_bonus(ctx, rec.name) or 0
  local total_prod = base_prod + tech_prod + prod_mod
  if rec then
    total_prod = math.min(total_prod, rec.max_prod or 3.0)
  end
  total_prod = math.max(0, total_prod)

  local machine_speed = (rec and (machine.proto.get_crafting_speed(q) or machine.base_speed))
    or machine.mining_speed
    or machine.base_speed
    or 1
  local craft_rate = machine_speed * speed_mult / (rec and rec.energy or 1)

  -- In Factorio 2.0+, positive productivity disables quality module chance? No, they coexist,
  -- only speed modules reduce quality slightly (captured in speed modules' negative quality if any).
  local qual_chance = math.max(0, math.min(1, qual_mod))

  return {
    quality = q,
    modules = mod_list,
    beacon_count = beacon_count,
    beacon_module = beacon_mod_name,
    speed_mult = speed_mult,
    craft_rate_per_machine = craft_rate,
    prod_bonus = total_prod,
    cons_mult = cons_mult,
    poll_mult = math.max(0.2, 1 + poll_mod),
    qual_chance = qual_chance,
    beacon_power_watts = beacon_power_per_machine,
  }
end

-- Exact Factorio 2.0/2.1 stochastic quality transition distribution from start_q_name.
-- Highest unlocked quality absorbs all remaining probability tail.
local function compute_quality_distribution(start_q_name, qual_chance, ctx, max_cap_q_name)
  local cat = ctx.catalog
  local cap_idx = max_cap_q_name and cat.quality_index[max_cap_q_name] or #cat.qualities
  local start_idx = cat.quality_index[start_q_name] or 1

  local start_q = cat.qualities[start_idx]
  local p_first = math.min(1, math.max(0, (qual_chance or 0) * ((start_q and start_q.next_probability) or 1)))
  if not start_q or p_first <= 1e-9 or not start_q.next or not ctx.unlocked_quality_set[start_q.next] or start_idx >= cap_idx then
    return { { quality = start_q_name, tried_pairs = 1.0 } }
  end

  local dist = { { quality = start_q_name, tried_pairs = 1.0 - p_first } }
  local rem = p_first
  local cur = cat.quality_by_name[start_q.next]
  while cur do
    local next_name = cur.next
    local p_chain = cur.chain_probability or 0
    local can_advance = next_name
      and ctx.unlocked_quality_set[next_name]
      and (cat.quality_index[next_name] or 999) <= cap_idx
      and p_chain > 0
    if not can_advance then
      dist[#dist + 1] = { quality = cur.name, tried_pairs = rem }
      rem = 0
      break
    else
      local stay = rem * (1.0 - p_chain)
      if stay > 1e-9 then
        dist[#dist + 1] = { quality = cur.name, tried_pairs = stay }
      end
      rem = rem * p_chain
      cur = cat.quality_by_name[next_name]
    end
  end
  if rem > 1e-9 then
    dist[#dist].tried_pairs = dist[#dist].tried_pairs + rem
  end
  return dist
end

local function recipe_priority_cost(plan, rec_name, default_cost)
  local w = plan and plan.recipe_priorities and plan.recipe_priorities[rec_name]
  if w == "high" then
    return default_cost * 0.4
  elseif w == "low" then
    return default_cost * 8.0
  end
  return default_cost
end

local function choose_recipe_for_material(mk, ctx, plan)
  local cat = ctx.catalog
  local candidates = cat.producers_by_mat[mk]
  if not candidates or #candidates == 0 then
    return nil
  end

  local preferred = plan.material_recipe_choice and plan.material_recipe_choice[mk]
  if preferred and cat.recipes[preferred] and not plan.disabled_recipes[preferred] then
    local rec = cat.recipes[preferred]
    if context.is_recipe_unlocked(ctx, preferred) and context.is_recipe_allowed_on_surface(ctx, rec) then
      if #context.get_compatible_machines(ctx, rec) > 0 then
        return rec
      end
    end
  end

  local best = nil
  local best_score = -1e18
  for _, rec_name in ipairs(candidates) do
    if not plan.disabled_recipes[rec_name] then
      local rec = cat.recipes[rec_name]
      -- Never auto-select recycling or trivial zero-net self-loop recipes as primary producers
      if rec and not rec.is_recycling and context.is_recipe_unlocked(ctx, rec_name) and context.is_recipe_allowed_on_surface(ctx, rec) then
        local mach = context.choose_machine(ctx, rec, nil, nil)
        if mach then
          local score = 1000
          local pw = plan.recipe_priorities and plan.recipe_priorities[rec_name]
          if pw == "high" then score = score + 500 end
          if pw == "low" then score = score - 500 end
          if rec.main_product and catalog.mat_key(rec.main_product.type, rec.main_product.name) == mk then
            score = score + 200
          end
          if #rec.products == 1 then
            score = score + 50
          end
          -- Default choices like the web calculator: the recipe named after the
          -- product, and oil processing for the three oil products.
          local _, mat_name = catalog.split_mat_key(mk)
          if rec_name == mat_name then
            score = score + 300
          end
          if mat_name == "heavy-oil" or mat_name == "light-oil" or mat_name == "petroleum-gas" then
            if rec_name == "advanced-oil-processing" then
              score = score + 400
            elseif rec_name == "basic-oil-processing" and mat_name == "petroleum-gas" then
              score = score + 300
            end
          end
          if mat_name == "solid-fuel" and rec_name == "solid-fuel-from-light-oil" then
            score = score + 300
          end
          if mach.base_prod > 0 then
            score = score + 30
          end
          if score > best_score then
            best_score = score
            best = rec
          end
        end
      end
    end
  end
  return best
end

-- Phase-II Simplex solver (every row has an initial slack/raw variable >= 0).
local function run_simplex(num_rows, num_vars, A, b, c, basis)
  local tab = {}
  for r = 1, num_rows do
    local row = {}
    for j = 1, num_vars do
      row[j] = A[r][j] or 0
    end
    row[num_vars + 1] = b[r]
    tab[r] = row
  end

  local obj = {}
  for j = 1, num_vars do
    obj[j] = c[j] or 0
  end
  obj[num_vars + 1] = 0
  for r = 1, num_rows do
    local bj = basis[r]
    local cb = c[bj] or 0
    if math.abs(cb) > EPS then
      local row = tab[r]
      for j = 1, num_vars + 1 do
        obj[j] = obj[j] - cb * row[j]
      end
    end
  end
  tab[num_rows + 1] = obj

  for _ = 1, MAX_PIVOTS do
    local enter_col = nil
    local min_rc = -1e-8
    for j = 1, num_vars do
      local rc = obj[j]
      if rc < min_rc then
        min_rc = rc
        enter_col = j
      end
    end
    if not enter_col then
      break
    end

    local leave_row = nil
    local min_ratio = 1e30
    for r = 1, num_rows do
      local a_re = tab[r][enter_col]
      if a_re > EPS then
        local ratio = tab[r][num_vars + 1] / a_re
        if ratio < min_ratio - EPS or (math.abs(ratio - min_ratio) <= EPS and (not leave_row or basis[r] < basis[leave_row])) then
          min_ratio = ratio
          leave_row = r
        end
      end
    end
    if not leave_row then
      return nil, "Unbounded system (infinite positive recipe loop)."
    end

    local piv_row = tab[leave_row]
    local piv = piv_row[enter_col]
    for j = 1, num_vars + 1 do
      piv_row[j] = piv_row[j] / piv
    end
    for r = 1, num_rows + 1 do
      if r ~= leave_row then
        local row = tab[r]
        local factor = row[enter_col]
        if math.abs(factor) > 1e-12 then
          for j = 1, num_vars + 1 do
            row[j] = row[j] - factor * piv_row[j]
          end
          row[enter_col] = 0
        end
      end
    end
    basis[leave_row] = enter_col
  end

  local sol = {}
  for j = 1, num_vars do
    sol[j] = 0
  end
  for r = 1, num_rows do
    local bj = basis[r]
    sol[bj] = math.max(0, tab[r][num_vars + 1])
  end
  return sol, nil
end

local function empty_result(ctx, rate_factor, err_msg)
  return {
    ctx = ctx,
    rate_factor = rate_factor,
    empty = (err_msg == nil),
    error = err_msg,
    steps = {},
    raw_inputs = {},
    byproducts = {},
    buildings_summary = {},
    priority_candidates = {},
    layers = {},
    tree = {},
    locked_materials = {},
    totals = {
      machines = 0,
      electric_watts = 0,
      heating_watts = 0,
      belts = 0,
      fuels = {},
      emissions = {},
      active_pollutant_name = nil,
      active_pollutant_rate = 0,
    },
  }
end

function solver.solve(player, plan)
  local ctx = context.build(player, plan)
  local cat = ctx.catalog
  local rate_factor = (plan.rate_unit == "s" and 1) or (plan.rate_unit == "h" and 3600) or 60

  local targets = plan.targets or {}
  if #targets == 0 then
    return empty_result(ctx, rate_factor, nil)
  end

  local demand = {} -- qmk -> rate/s
  local nodes = {}  -- key -> node descriptor
  local node_order = {}
  local visited_mats = {}
  local queue = {}
  local q_depth = {} -- qmk -> depth for bounded quality intermediate expansion

  local function enqueue_mat(qmk, depth)
    if not visited_mats[qmk] then
      visited_mats[qmk] = true
      q_depth[qmk] = depth or 0
      queue[#queue + 1] = qmk
    end
  end

  local function add_crafting_node(rec, craft_quality, custom_key, force_qual_mod, base_cost)
    local q_tier = craft_quality or "normal"
    local nkey = custom_key or ("recipe:" .. rec.name)
    if nodes[nkey] then
      return nodes[nkey]
    end
    local ov = plan.recipe_overrides and (plan.recipe_overrides[nkey] or plan.recipe_overrides["recipe:" .. rec.name])
    local mach, is_fallback, best_researched = context.choose_machine(ctx, rec, ov and ov.machine, ov and ov.quality)
    if not mach then
      return nil
    end
    local eff = compute_effects(rec, mach, ctx, plan, ov, false, force_qual_mod)
    local inputs = {}
    local outputs = {}

    for _, ing in ipairs(rec.ingredients) do
      local base_imk = catalog.mat_key(ing.type, ing.name)
      local qimk = (ing.type == "item") and catalog.qmat_key(base_imk, q_tier) or base_imk
      inputs[qimk] = (inputs[qimk] or 0) + ing.amount
    end

    local can_upgrade = (eff.qual_chance > 1e-9) and rec.can_set_quality and (#ctx.unlocked_qualities > 1)
    local dist = can_upgrade and compute_quality_distribution(q_tier, eff.qual_chance, ctx, ctx.max_quality)
      or { { quality = q_tier, tried_pairs = 1.0 } }

    for _, prod in ipairs(rec.products) do
      local base_pmk = catalog.mat_key(prod.type, prod.name)
      local base_amt = catalog.expected_product_amount(prod)
      local ignored = prod.ignored_by_productivity or 0
      local tried_pairs = prod.probability or 1
      local productive_amt = math.max(0, base_amt - ignored * tried_pairs)
      local total_amt = base_amt + productive_amt * eff.prod_bonus

      if prod.type == "fluid" then
        outputs[base_pmk] = (outputs[base_pmk] or 0) + total_amt
      else
        for _, d in ipairs(dist) do
          local qpmk = catalog.qmat_key(base_pmk, d.quality)
          outputs[qpmk] = (outputs[qpmk] or 0) + total_amt * d.tried_pairs
        end
      end
    end

    local net = {}
    for qmk, amt in pairs(outputs) do
      net[qmk] = amt - (inputs[qmk] or 0)
    end
    for qmk, amt in pairs(inputs) do
      if net[qmk] == nil then
        net[qmk] = -amt
      end
    end

    local cost = recipe_priority_cost(plan, rec.name, base_cost or 1.0)
    local node = {
      key = nkey,
      kind = "recipe",
      recipe = rec,
      machine = mach,
      best_researched = best_researched,
      missing_owned_fallback = is_fallback == true,
      effects = eff,
      override = ov,
      craft_quality = q_tier,
      inputs = inputs,
      outputs = outputs,
      net = net,
      rate_per_machine = eff.craft_rate_per_machine,
      cost = cost,
    }
    nodes[nkey] = node
    node_order[#node_order + 1] = node
    return node
  end

  local function add_mining_node(mk, res_name)
    local res = cat.resources[res_name]
    if not res then
      return nil
    end
    local nkey = "mine:" .. res_name
    if nodes[nkey] then
      return nodes[nkey]
    end
    local ov = plan.recipe_overrides and plan.recipe_overrides[nkey]
    local drill, is_fallback, best_researched = context.choose_miner(ctx, res, ov and ov.machine)
    if not drill then
      return nil
    end
    local eff = compute_effects(nil, drill, ctx, plan, ov, true, false)
    local prod_bonus = ctx.mining_prod + eff.prod_bonus
    local res_yield_pct = (plan.resource_yields and plan.resource_yields[res.name]) or plan.infinite_yield_percent or 100
    local yield_scale = res.infinite and math.max(0.01, res_yield_pct / 100) or 1.0
    local rate_per_drill = (drill.mining_speed * eff.speed_mult / res.mining_time) * yield_scale

    local inputs = {}
    if res.required_fluid and res.fluid_amount > 0 then
      local fmk = catalog.mat_key("fluid", res.required_fluid)
      inputs[fmk] = res.fluid_amount / 10.0
    end
    local outputs = {}
    for _, prod in ipairs(res.products) do
      local pmk = catalog.mat_key(prod.type, prod.name)
      outputs[pmk] = (outputs[pmk] or 0) + catalog.expected_product_amount(prod) * (1 + prod_bonus)
    end

    local net = {}
    for pmk, amt in pairs(outputs) do
      net[pmk] = amt - (inputs[pmk] or 0)
    end
    for imk, amt in pairs(inputs) do
      if net[imk] == nil then
        net[imk] = -amt
      end
    end

    local rp = plan.resource_priorities and plan.resource_priorities[res.name]
    local mine_cost = (rp == "high" and 1.2) or (rp == "low" and 12.0) or 3.0
    local node = {
      key = nkey,
      kind = "mining",
      resource = res,
      machine = drill,
      best_researched = best_researched,
      missing_owned_fallback = is_fallback == true,
      effects = eff,
      override = ov,
      craft_quality = "normal",
      inputs = inputs,
      outputs = outputs,
      net = net,
      rate_per_machine = rate_per_drill,
      cost = mine_cost,
    }
    nodes[nkey] = node
    node_order[#node_order + 1] = node
    return node
  end

  local function add_offshore_node(fluid_name)
    local nkey = "offshore:" .. fluid_name
    if nodes[nkey] then
      return nodes[nkey]
    end
    local ov = plan.recipe_overrides and plan.recipe_overrides[nkey]
    local pump, is_fallback, best_researched = context.choose_offshore_pump(ctx, ov and ov.machine)
    if not pump then
      return nil
    end
    local mk = catalog.mat_key("fluid", fluid_name)
    local node = {
      key = nkey,
      kind = "offshore",
      fluid_name = fluid_name,
      machine = pump,
      best_researched = best_researched,
      missing_owned_fallback = is_fallback == true,
      craft_quality = "normal",
      effects = {
        quality = "normal",
        modules = {},
        beacon_count = 0,
        speed_mult = 1,
        cons_mult = 1,
        poll_mult = 1,
        qual_chance = 0,
        beacon_power_watts = 0,
      },
      inputs = {},
      outputs = { [mk] = 1 },
      net = { [mk] = 1 },
      rate_per_machine = pump.pumping_speed,
      cost = 2.0,
    }
    nodes[nkey] = node
    node_order[#node_order + 1] = node
    return node
  end

  -- 1. Convert user targets into qualified material demands (items/s)
  local target_summaries = {}
  local has_quality_target = false
  local max_target_q_idx = 1
  for _, t in ipairs(targets) do
    if t.name and t.name ~= "" then
      local base_mk = catalog.mat_key(t.type, t.name)
      local tq = (t.type == "item" and t.quality and ctx.unlocked_quality_set[t.quality]) and t.quality or "normal"
      if tq ~= "normal" then
        has_quality_target = true
        max_target_q_idx = math.max(max_target_q_idx, cat.quality_index[tq] or 1)
      end
      local qmk = catalog.qmat_key(base_mk, tq)
      enqueue_mat(qmk, 0)
      local val = tonumber(t.value) or 0
      local rate_s = 0
      if t.basis == "machines" then
        local mined = cat.resource_producers[base_mk] and not plan.material_recipe_choice[base_mk]
        local rec = (not mined) and choose_recipe_for_material(base_mk, ctx, plan) or nil
        if rec then
          local force_q = (tq ~= "normal")
          local node = add_crafting_node(rec, tq, (tq == "normal") and ("recipe:" .. rec.name) or ("qcraft:" .. rec.name .. "@" .. tq), force_q, 1.0)
          if node and (node.net[qmk] or 0) > 0 then
            rate_s = val * node.rate_per_machine * node.net[qmk]
          elseif node and (node.outputs[qmk] or 0) > 0 then
            rate_s = val * node.rate_per_machine * node.outputs[qmk]
          end
        elseif cat.resource_producers[base_mk] then
          local node = add_mining_node(base_mk, cat.resource_producers[base_mk][1])
          if node and (node.net[base_mk] or 0) > 0 then
            rate_s = val * node.rate_per_machine * node.net[base_mk]
          end
        end
      elseif t.basis == "belts" then
        rate_s = val * ctx.belt_rate
      else
        rate_s = val / rate_factor
      end

      if rate_s > 0 then
        demand[qmk] = (demand[qmk] or 0) + rate_s
        target_summaries[#target_summaries + 1] = { mk = qmk, base_mk = base_mk, rate = rate_s }
      end
    end
  end

  if #target_summaries == 0 then
    return empty_result(ctx, rate_factor, nil)
  end

  -- 2. BFS expansion of materials (supporting both normal crafting and quality upcycling)
  local raw_material_set = {}
  local locked_materials_map = {}
  local quality_expanded_base = {}
  local q_idx = 1

  while q_idx <= #queue do
    local qmk = queue[q_idx]
    local cur_depth = q_depth[qmk] or 0
    local base_mk, tier = catalog.split_qmat_key(qmk)
    q_idx = q_idx + 1

    if plan.ignored_materials[qmk] or plan.ignored_materials[base_mk] then
      raw_material_set[qmk] = true
    elseif tier ~= "normal" then
      -- Qualified material expansion up to depth 2
      enqueue_mat(base_mk, cur_depth + 1)
      if not quality_expanded_base[base_mk] and cur_depth <= 2 then
        quality_expanded_base[base_mk] = true
        local kind, item_name = catalog.split_mat_key(base_mk)
        local rec = choose_recipe_for_material(base_mk, ctx, plan)
        local tier_idx = cat.quality_index[tier] or 1

        if rec and rec.can_set_quality then
          local top_idx = math.max(tier_idx, max_target_q_idx)
          for ui, uq in ipairs(ctx.unlocked_qualities) do
            if ui <= top_idx then
              local force_q = (ui < top_idx) and (ctx.best_quality_module ~= nil)
              local qn = add_crafting_node(rec, uq.name, "qcraft:" .. rec.name .. "@" .. uq.name, force_q, (ui == 1) and 1.2 or 1.4)
              if qn then
                for imk, _ in pairs(qn.inputs) do
                  local ibase = catalog.split_qmat_key(imk)
                  enqueue_mat(imk, cur_depth + 1)
                  enqueue_mat(ibase, cur_depth + 1)
                end
                for omk, _ in pairs(qn.outputs) do
                  enqueue_mat(omk, cur_depth + 1)
                end
              end
            end
          end

          -- Add recycling upcycling loop at tiers < top_idx if recycler is available
          if ctx.recycler_unlocked or not ctx.auto_tech then
            local recy_name = cat.recycling_by_item[item_name]
            local recy_rec = recy_name and cat.recipes[recy_name]
            if recy_rec and context.is_recipe_unlocked(ctx, recy_name) and context.is_recipe_allowed_on_surface(ctx, recy_rec) then
              for ui, uq in ipairs(ctx.unlocked_qualities) do
                if ui < top_idx then
                  local rnode = add_crafting_node(recy_rec, uq.name, "qrecycle:" .. item_name .. "@" .. uq.name, ctx.best_quality_module ~= nil, 2.2)
                  if rnode then
                    for imk, _ in pairs(rnode.inputs) do
                      enqueue_mat(imk, cur_depth + 1)
                    end
                    for omk, _ in pairs(rnode.outputs) do
                      enqueue_mat(omk, cur_depth + 1)
                    end
                  end
                end
              end
            end
          end
        end
      end
    else
      -- Normal-tier material expansion
      local kind, name = catalog.split_mat_key(base_mk)
      -- Materials found on the map (ores, crude oil, water...) are mined or pumped
      -- unless the player explicitly picked a recipe for them (e.g. coal synthesis).
      local natural_node = nil
      if not plan.material_recipe_choice[base_mk] then
        if kind == "fluid" and cat.offshore_fluids[name] then
          natural_node = add_offshore_node(name)
        elseif cat.resource_producers[base_mk] then
          natural_node = add_mining_node(base_mk, cat.resource_producers[base_mk][1])
          if natural_node then
            for _, imk in ipairs(sorted_keys(natural_node.inputs)) do
              enqueue_mat(imk, cur_depth + 1)
            end
          end
        end
      end
      local rec = (not natural_node) and choose_recipe_for_material(base_mk, ctx, plan) or nil
      if natural_node then
        -- already handled above
      elseif rec then
        local node = add_crafting_node(rec, "normal", nil, false, 1.0)
        if node then
          for _, imk in ipairs(sorted_keys(node.inputs)) do
            enqueue_mat(imk, cur_depth + 1)
          end
          for _, omk in ipairs(sorted_keys(node.outputs)) do
            enqueue_mat(omk, cur_depth + 1)
          end
        end
      elseif kind == "fluid" and cat.offshore_fluids[name] then
        add_offshore_node(name)
      elseif cat.resource_producers[base_mk] then
        local rname = cat.resource_producers[base_mk][1]
        local node = add_mining_node(base_mk, rname)
        if node then
          for _, imk in ipairs(sorted_keys(node.inputs)) do
            enqueue_mat(imk, cur_depth + 1)
          end
        end
      else
        if ctx.auto_tech and cat.producers_by_mat[base_mk] and #cat.producers_by_mat[base_mk] > 0 then
          locked_materials_map[base_mk] = true
        end
        raw_material_set[base_mk] = true
      end
    end
  end

  -- 2b. Pull in oil cracking / surplus recycling recipes automatically when configured
  local active_mats = {}
  for _, qmk in ipairs(queue) do
    active_mats[qmk] = true
  end

  for _, rec_name in ipairs(cat.recipe_names_sorted) do
    local rec = cat.recipes[rec_name]
    if not rec.is_recycling and not plan.disabled_recipes[rec_name] and not nodes["recipe:" .. rec_name] then
      if context.is_recipe_unlocked(ctx, rec_name) and context.is_recipe_allowed_on_surface(ctx, rec) then
        if #rec.ingredients > 0 and #rec.products == 1 then
          local prod = rec.products[1]
          local pmk = catalog.mat_key(prod.type, prod.name)
          if active_mats[pmk] and not plan.material_recipe_choice[pmk] then
            local all_ings_active = true
            for _, ing in ipairs(rec.ingredients) do
              local imk = catalog.mat_key(ing.type, ing.name)
              if not active_mats[imk] then
                all_ings_active = false
                break
              end
            end
            if all_ings_active and string.find(rec_name, "cracking", 1, true) then
              local node = add_crafting_node(rec, "normal", nil, false, 4.0)
              if node then
                for _, omk in ipairs(sorted_keys(node.outputs)) do
                  enqueue_mat(omk, 1)
                end
              end
            end
          end
        end
      end
    end
  end

  -- Surplus recycling nodes opted-in via Priorities tab / Factory byproducts strip
  local high_surplus_penalty = {}
  for _, mk in ipairs(sorted_keys(plan.surplus_recycle or {})) do
    if plan.surplus_recycle[mk] then
      local kind, name = catalog.split_mat_key(mk)
      if kind == "item" and (ctx.recycler_unlocked or not ctx.auto_tech) then
        local recy_name = cat.recycling_by_item[name]
        local recy_rec = recy_name and cat.recipes[recy_name]
        if recy_rec and context.is_recipe_unlocked(ctx, recy_name) and context.is_recipe_allowed_on_surface(ctx, recy_rec) then
          local rnode = add_crafting_node(recy_rec, "normal", "surplus_recycle:" .. name, false, 6.0)
          if rnode then
            high_surplus_penalty[mk] = true
            for _, omk in ipairs(sorted_keys(rnode.outputs)) do
              enqueue_mat(omk, 2)
            end
          end
        end
      end
    end
  end

  -- 3. Assemble LP matrix deterministically
  local mat_list = {}
  local mat_to_row = {}
  for _, qmk in ipairs(queue) do
    if not mat_to_row[qmk] then
      mat_list[#mat_list + 1] = qmk
      mat_to_row[qmk] = #mat_list
    end
  end

  local num_rows = #mat_list
  local num_nodes = #node_order
  local num_vars = num_nodes + 2 * num_rows
  local A = {}
  local b = {}
  local c = {}
  local basis = {}

  for r = 1, num_rows do
    A[r] = {}
    local qmk = mat_list[r]
    local d = demand[qmk] or 0
    if d >= 0 then
      b[r] = d
      for j, node in ipairs(node_order) do
        local v = node.net[qmk]
        if v and math.abs(v) > 1e-12 then
          A[r][j] = v
        end
      end
      A[r][num_nodes + r] = 1
      A[r][num_nodes + num_rows + r] = -1
      basis[r] = num_nodes + r
    else
      b[r] = -d
      for j, node in ipairs(node_order) do
        local v = node.net[qmk]
        if v and math.abs(v) > 1e-12 then
          A[r][j] = -v
        end
      end
      A[r][num_nodes + r] = -1
      A[r][num_nodes + num_rows + r] = 1
      basis[r] = num_nodes + num_rows + r
    end
  end

  for j, node in ipairs(node_order) do
    c[j] = node.cost
  end
  for r = 1, num_rows do
    local qmk = mat_list[r]
    local base_mk, tier = catalog.split_qmat_key(qmk)
    c[num_nodes + r] = raw_material_set[qmk] and 10.0 or 100000.0
    -- Surplus slack cost: higher if user asked to recycle surplus (and non-normal intermediates during upcycling)
    local surp_cost = 0.05
    if high_surplus_penalty[qmk] or high_surplus_penalty[base_mk] then
      surp_cost = 200.0
    elseif has_quality_target and tier ~= "normal" and ctx.recycler_unlocked then
      surp_cost = 0.5
    end
    c[num_nodes + num_rows + r] = surp_cost
  end

  local sol, err = run_simplex(num_rows, num_vars, A, b, c, basis)
  if not sol then
    return empty_result(ctx, rate_factor, err)
  end

  -- 4. Extract active steps, power, fuel, belts, emissions, heating, buildings, raw inputs, and byproducts
  local steps = {}
  local raw_inputs = {}
  local byproducts = {}
  local total_machines = 0
  local total_electric_watts = 0
  local total_heating_watts = 0
  local total_belts = 0
  local fuel_totals = {}
  local emissions_totals = {}
  local buildings_map = {}

  for j, node in ipairs(node_order) do
    local craft_rate = sol[j]
    if craft_rate > 1e-7 then
      local mach = node.machine
      local count = craft_rate / math.max(1e-9, node.rate_per_machine)
      local eff = node.effects

      -- Primary displayed material & rate
      local primary_mk = nil
      local primary_amt = 0
      if node.kind == "recipe" and node.recipe.main_product then
        local base_mp = catalog.mat_key(node.recipe.main_product.type, node.recipe.main_product.name)
        local cand_qmk = (node.recipe.main_product.type == "item")
          and catalog.qmat_key(base_mp, node.craft_quality)
          or base_mp
        if (node.outputs[cand_qmk] or 0) > 0 then
          primary_mk = cand_qmk
          primary_amt = node.outputs[cand_qmk]
        elseif (node.outputs[base_mp] or 0) > 0 then
          primary_mk = base_mp
          primary_amt = node.outputs[base_mp]
        end
      end
      if not primary_mk or primary_amt <= 0 then
        for _, qmk in ipairs(sorted_keys(node.outputs)) do
          local amt = node.outputs[qmk]
          if amt > primary_amt then
            primary_amt = amt
            primary_mk = qmk
          end
        end
      end

      -- For craft nodes generating multiple outputs at once, total primary output flow is craft_rate * primary_amt
      local out_rate = craft_rate * primary_amt
      local belts_needed = 0
      if primary_mk then
        local base_pmk = catalog.split_qmat_key(primary_mk)
        local pkind = catalog.split_mat_key(base_pmk)
        if pkind == "item" and ctx.belt_rate > 0 then
          belts_needed = out_rate / ctx.belt_rate
          total_belts = total_belts + belts_needed
        end
      end

      -- Power, fuel, emissions (/min), and Aquilo heating
      local active_watts = 0
      local drain_watts = 0
      local fuel_item = nil
      local fuel_rate = 0
      local step_emissions = {}
      local ceil_count = math.ceil(count - 1e-9)

      if mach.energy then
        local raw_eu = mach.proto.get_max_energy_usage(eff.quality)
        local mach_watts = raw_eu and (raw_eu * 60) or mach.energy_watts or 0
        if mach.energy.kind == "electric" then
          local active_only_w = mach_watts * eff.cons_mult * count
          drain_watts = (mach.energy.drain_watts or 0) * ceil_count
          local beacon_watts = (eff.beacon_power_watts or 0) * ceil_count
          total_electric_watts = total_electric_watts + active_only_w + drain_watts + beacon_watts
          active_watts = active_only_w + drain_watts + beacon_watts

          for poll_name, epj in pairs(mach.energy.emissions_per_joule or {}) do
            local epm = active_only_w * epj * eff.poll_mult * 60
            step_emissions[poll_name] = (step_emissions[poll_name] or 0) + epm
          end
        elseif mach.energy.kind == "burner" then
          local thermal_watts = mach_watts * eff.cons_mult * count / math.max(0.01, mach.energy.effectivity or 1)
          fuel_item = context.choose_fuel_for(ctx, mach.energy)
          if fuel_item and fuel_item.value > 0 then
            fuel_rate = thermal_watts / fuel_item.value
            fuel_totals[fuel_item.name] = (fuel_totals[fuel_item.name] or 0) + fuel_rate
          end
          local fmult = fuel_item and fuel_item.emissions_multiplier or 1
          for poll_name, epj in pairs(mach.energy.emissions_per_joule or {}) do
            local epm = (mach_watts * eff.cons_mult * count) * epj * eff.poll_mult * fmult * 60
            step_emissions[poll_name] = (step_emissions[poll_name] or 0) + epm
          end
        end
      end

      for poll_name, eps in pairs(mach.emissions_per_second or {}) do
        local epm = eps * 60 * count * eff.poll_mult
        step_emissions[poll_name] = (step_emissions[poll_name] or 0) + epm
      end
      for poll_name, epm in pairs(step_emissions) do
        emissions_totals[poll_name] = (emissions_totals[poll_name] or 0) + epm
      end

      local step_heating_watts = 0
      if ctx.needs_heating and (mach.heating_energy or 0) > 0 then
        -- Verified in Factorio 2.1.25 runtime API: `heating_energy` is stored in J/tick (* 60 = Watts)
        step_heating_watts = mach.heating_energy * 60 * ceil_count
        total_heating_watts = total_heating_watts + step_heating_watts
      end

      total_machines = total_machines + count

      -- Aggregate buildings summary
      local bkey = mach.name .. "@" .. (eff.quality or "normal")
      local b_entry = buildings_map[bkey]
      if not b_entry then
        b_entry = {
          machine = mach,
          quality = eff.quality or "normal",
          exact_count = 0,
          ceil_count = 0,
        }
        buildings_map[bkey] = b_entry
      end
      b_entry.exact_count = b_entry.exact_count + count
      b_entry.ceil_count = math.ceil(b_entry.exact_count - 1e-9)

      local prod_list = {}
      for _, qmk in ipairs(sorted_keys(node.outputs)) do
        prod_list[#prod_list + 1] = { mk = qmk, rate = craft_rate * node.outputs[qmk] }
      end
      table.sort(prod_list, function(a, b)
        if math.abs(a.rate - b.rate) > 1e-9 then return a.rate > b.rate end
        return a.mk < b.mk
      end)

      local ing_list = {}
      for _, qmk in ipairs(sorted_keys(node.inputs)) do
        ing_list[#ing_list + 1] = { mk = qmk, rate = craft_rate * node.inputs[qmk] }
      end
      table.sort(ing_list, function(a, b)
        if math.abs(a.rate - b.rate) > 1e-9 then return a.rate > b.rate end
        return a.mk < b.mk
      end)

      -- Upgrade suggestion when a strictly better researched machine would reduce building count
      local upgrade_hint = nil
      local br = node.best_researched
      if br and br.name ~= mach.name then
        local alt_rpm
        if node.kind == "recipe" then
          local alt_eff = compute_effects(node.recipe, br, ctx, plan, node.override, false, false)
          alt_rpm = alt_eff.craft_rate_per_machine
        elseif node.kind == "mining" then
          local alt_eff = compute_effects(nil, br, ctx, plan, node.override, true, false)
          local res_yield_pct = (plan.resource_yields and plan.resource_yields[node.resource.name]) or plan.infinite_yield_percent or 100
          local yield_scale = node.resource.infinite and math.max(0.01, res_yield_pct / 100) or 1.0
          alt_rpm = (br.mining_speed * alt_eff.speed_mult / node.resource.mining_time) * yield_scale
        end
        if alt_rpm and alt_rpm > 1e-9 then
          local alt_cnt = craft_rate / alt_rpm
          if alt_cnt < count - 0.05 then
            upgrade_hint = {
              machine = br,
              alt_count = alt_cnt,
              cur_count = count,
            }
          end
        end
      end

      -- Orientative solid item inserters per machine (labeled "approx.")
      local approx_inserters = nil
      if node.kind == "recipe" and (ctx.inserter_ips or 0) > 0 then
        local solid_ips = 0
        for _, p in ipairs(prod_list) do
          local pk = catalog.split_mat_key(catalog.split_qmat_key(p.mk))
          if pk == "item" then solid_ips = solid_ips + p.rate end
        end
        for _, ig in ipairs(ing_list) do
          local ik = catalog.split_mat_key(catalog.split_qmat_key(ig.mk))
          if ik == "item" then solid_ips = solid_ips + ig.rate end
        end
        if solid_ips > 1e-7 and count > 1e-7 then
          approx_inserters = (solid_ips / count) / ctx.inserter_ips
        end
      end

      steps[#steps + 1] = {
        node = node,
        craft_rate = craft_rate,
        machine_count = count,
        primary_mk = primary_mk,
        primary_rate = out_rate,
        belts = belts_needed,
        watts = active_watts,
        heating_watts = step_heating_watts,
        emissions = step_emissions,
        fuel_item = fuel_item,
        fuel_rate = fuel_rate,
        missing_owned_fallback = node.missing_owned_fallback == true,
        upgrade_hint = upgrade_hint,
        approx_inserters = approx_inserters,
        products = prod_list,
        ingredients = ing_list,
      }
    end
  end

  local byproduct_set = {}
  for r = 1, num_rows do
    local qmk = mat_list[r]
    local raw_rate = sol[num_nodes + r]
    if raw_rate > 1e-7 then
      raw_inputs[#raw_inputs + 1] = {
        mk = qmk,
        rate = raw_rate,
        ignored = (plan.ignored_materials[qmk] == true) or (plan.ignored_materials[catalog.split_qmat_key(qmk)] == true),
      }
    end
    local surp_rate = sol[num_nodes + num_rows + r]
    if surp_rate > 1e-7 then
      local base_mk = catalog.split_qmat_key(qmk)
      local kind, name = catalog.split_mat_key(base_mk)
      byproducts[#byproducts + 1] = {
        mk = qmk,
        base_mk = base_mk,
        rate = surp_rate,
        can_recycle = (kind == "item") and (cat.recycling_by_item[name] ~= nil) and (ctx.recycler_unlocked or not ctx.auto_tech),
        recycling_enabled = plan.surplus_recycle and plan.surplus_recycle[base_mk] == true,
      }
      byproduct_set[base_mk] = true
    end
  end

  table.sort(steps, function(a, b)
    if math.abs(a.primary_rate - b.primary_rate) > 1e-9 then
      return a.primary_rate > b.primary_rate
    end
    return a.node.key < b.node.key
  end)
  table.sort(raw_inputs, function(a, b)
    if math.abs(a.rate - b.rate) > 1e-9 then return a.rate > b.rate end
    return a.mk < b.mk
  end)
  table.sort(byproducts, function(a, b)
    if math.abs(a.rate - b.rate) > 1e-9 then return a.rate > b.rate end
    return a.mk < b.mk
  end)

  local buildings_summary = {}
  for _, b_entry in pairs(buildings_map) do
    buildings_summary[#buildings_summary + 1] = b_entry
  end
  table.sort(buildings_summary, function(a, b)
    if a.ceil_count ~= b.ceil_count then
      return a.ceil_count > b.ceil_count
    end
    return a.machine.name < b.machine.name
  end)

  -- Build Priority Candidates for Priorities tab
  local priority_candidates = {}
  local candidate_seen = {}
  local active_mats_for_prio = {}
  for _, st in ipairs(steps) do
    for _, p in ipairs(st.products) do
      active_mats_for_prio[catalog.split_qmat_key(p.mk)] = true
    end
  end
  for mk, _ in pairs(plan.surplus_recycle or {}) do
    active_mats_for_prio[mk] = true
  end
  for _, bp in ipairs(byproducts) do
    active_mats_for_prio[bp.base_mk] = true
  end

  for _, mk in ipairs(sorted_keys(active_mats_for_prio)) do
    local alts = cat.producers_by_mat[mk] or {}
    local valid_alts = {}
    for _, aname in ipairs(alts) do
      local ar = cat.recipes[aname]
      if ar and not ar.is_recycling and not plan.disabled_recipes[aname]
        and context.is_recipe_unlocked(ctx, aname) and context.is_recipe_allowed_on_surface(ctx, ar)
      then
        if #context.get_compatible_machines(ctx, ar) > 0 then
          valid_alts[#valid_alts + 1] = ar
        end
      end
    end
    local kind, name = catalog.split_mat_key(mk)
    local can_recycle = (kind == "item") and (cat.recycling_by_item[name] ~= nil) and (ctx.recycler_unlocked or not ctx.auto_tech)
    local is_byp = byproduct_set[mk] or (plan.surplus_recycle and plan.surplus_recycle[mk])
    if #valid_alts >= 2 or (is_byp and can_recycle) or plan.material_recipe_choice[mk] then
      if not candidate_seen[mk] then
        candidate_seen[mk] = true
        local chosen_rec = choose_recipe_for_material(mk, ctx, plan)
        local rec_name = chosen_rec and chosen_rec.name or (valid_alts[1] and valid_alts[1].name)
        priority_candidates[#priority_candidates + 1] = {
          mk = mk,
          alternatives = valid_alts,
          current_recipe = rec_name,
          weight = (rec_name and plan.recipe_priorities and plan.recipe_priorities[rec_name]) or "normal",
          can_recycle = can_recycle,
          recycling_enabled = plan.surplus_recycle and plan.surplus_recycle[mk] == true,
        }
      end
    end
  end

  -- Choose active surface pollutant for KPI summary
  local active_poll_name = nil
  local active_poll_rate = 0
  if ctx.pollutant_type and ctx.pollutant_type ~= "any" and emissions_totals[ctx.pollutant_type] then
    active_poll_name = ctx.pollutant_type
    active_poll_rate = emissions_totals[ctx.pollutant_type]
  else
    for _, pn in ipairs(sorted_keys(emissions_totals)) do
      if emissions_totals[pn] > active_poll_rate then
        active_poll_rate = emissions_totals[pn]
        active_poll_name = pn
      end
    end
  end

  -- 5. Build Dependency Tree AND Topological Layers for Flow tab
  local producer_step_by_mat = {}
  for _, st in ipairs(steps) do
    for _, p in ipairs(st.products) do
      if not producer_step_by_mat[p.mk] then
        producer_step_by_mat[p.mk] = st
      end
    end
  end

  -- Shortest depth of every step from the targets (BFS), used by the layered view.
  local step_depth = {}
  do
    local frontier = {}
    for _, ts in ipairs(target_summaries) do
      frontier[#frontier + 1] = ts.mk
    end
    local depth = 0
    local seen_mk = {}
    while #frontier > 0 and depth < 50 do
      local next_frontier = {}
      for _, mk in ipairs(frontier) do
        if not seen_mk[mk] then
          seen_mk[mk] = true
          local st = producer_step_by_mat[mk]
          if st and step_depth[st.node.key] == nil then
            step_depth[st.node.key] = depth
            for _, ing in ipairs(st.ingredients) do
              next_frontier[#next_frontier + 1] = ing.mk
            end
          end
        end
      end
      frontier = next_frontier
      depth = depth + 1
    end
  end

  -- The tree view repeats shared sub-chains, so its size can grow exponentially
  -- with depth: cap the number of rows it may produce.
  local tree_budget = 400
  local function build_tree(mk, needed_rate, depth, seen)
    local st = producer_step_by_mat[mk]
    tree_budget = tree_budget - 1
    local entry = {
      mk = mk,
      rate = needed_rate,
      depth = depth,
      step = st,
      children = {},
    }
    if not st or depth >= 10 or seen[st.node.key] or tree_budget <= 0 then
      return entry
    end
    local next_seen = {}
    for k, v in pairs(seen) do next_seen[k] = v end
    next_seen[st.node.key] = true

    local prod_rate = 0
    for _, p in ipairs(st.products) do
      if p.mk == mk then
        prod_rate = p.rate
        break
      end
    end
    local share = (prod_rate > 1e-9) and math.min(1, needed_rate / prod_rate) or 1
    for _, ing in ipairs(st.ingredients) do
      if tree_budget <= 0 then
        break
      end
      entry.children[#entry.children + 1] = build_tree(ing.mk, ing.rate * share, depth + 1, next_seen)
    end
    return entry
  end

  local tree = {}
  for _, ts in ipairs(target_summaries) do
    tree[#tree + 1] = build_tree(ts.mk, ts.rate, 0, {})
  end

  -- Assign every remaining active step a layer depth if not reached from primary tree
  for _, st in ipairs(steps) do
    if step_depth[st.node.key] == nil then
      if st.node.kind == "mining" or st.node.kind == "offshore" then
        step_depth[st.node.key] = 99
      else
        step_depth[st.node.key] = 1
      end
    end
  end

  local layers_map = {}
  local layer_indices = {}
  for _, st in ipairs(steps) do
    local d = (st.node.kind == "mining" or st.node.kind == "offshore") and 99 or (step_depth[st.node.key] or 1)
    if not layers_map[d] then
      layers_map[d] = {}
      layer_indices[#layer_indices + 1] = d
    end
    layers_map[d][#layers_map[d] + 1] = st
  end
  table.sort(layer_indices)

  local layers = {}
  for _, d in ipairs(layer_indices) do
    layers[#layers + 1] = {
      depth = d,
      is_raw = (d == 99),
      steps = layers_map[d],
    }
  end

  local locked_materials = sorted_keys(locked_materials_map)

  return {
    ctx = ctx,
    rate_factor = rate_factor,
    empty = false,
    steps = steps,
    raw_inputs = raw_inputs,
    byproducts = byproducts,
    buildings_summary = buildings_summary,
    priority_candidates = priority_candidates,
    locked_materials = locked_materials,
    layers = layers,
    tree = tree,
    totals = {
      machines = total_machines,
      electric_watts = total_electric_watts,
      heating_watts = total_heating_watts,
      belts = total_belts,
      fuels = fuel_totals,
      emissions = emissions_totals,
      active_pollutant_name = active_poll_name,
      active_pollutant_rate = active_poll_rate,
    },
  }
end

return solver
