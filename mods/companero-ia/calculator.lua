-- Use the solver from the factorio-calc-ingame mod directly without copying it.
local solver = require("__factorio-calc-ingame__.scripts.solver")
local function plan(d)
  local p = { id = 1, name = "ia", rate_unit = "m", auto_tech = true, surface_mode = "current", prefer_electric = d.electric_power ~= false,
    default_machine_quality = "normal", default_module_quality = "normal", default_beacon_quality = "normal", default_beacon_count = 0,
    infinite_yield_percent = 100, availability_mode = "researched", manual_buildings = {}, recipe_prod_overrides = {}, resource_yields = {},
    resource_priorities = {}, targets = {}, recipe_overrides = {}, material_recipe_choice = {}, recipe_priorities = {}, surplus_recycle = {},
    disabled_recipes = {}, ignored_materials = {} }
  for i, t in ipairs(d.goals) do
    p.targets[i] = { id = i, type = t.entity_kind or "item", name = t.name_text, basis = "rate", value = tostring(t.per_minute), quality = "normal" }
  end
  for _, n in ipairs(d.already_owned or {}) do p.ignored_materials[(prototypes.fluid[n] and "fluid:" or "item:") .. n] = true end
  return p
end

-- Copy only simple data so it can be converted to JSON.
local function simple(v, nesting_depth)
  local t = type(v)
  if t == "number" or t == "string" or t == "boolean" then return v end
  if t ~= "table" or nesting_depth <= 0 then return nil end
  local o = {}
  for k, x in pairs(v) do if type(k) == "number" or type(k) == "string" then o[k] = simple(x, nesting_depth - 1) end end
  return o
end

return function(s, f, d)
  local r = solver.solve({ valid = true, index = 1, force = f, surface = s }, plan(d))
  return simple({ error = r.error, steps = r.steps, raw_inputs = r.raw_inputs, locked = r.locked_materials }, 5)
end
