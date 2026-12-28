-- Usa el solucionador del mod factorio-calc-ingame tal cual, sin copiarlo.
local solver = require("__factorio-calc-ingame__.scripts.solver")
local function plan(d)
  local p = { id = 1, name = "ia", rate_unit = "m", auto_tech = true, surface_mode = "current", prefer_electric = d.electrico ~= false,
    default_machine_quality = "normal", default_module_quality = "normal", default_beacon_quality = "normal", default_beacon_count = 0,
    infinite_yield_percent = 100, availability_mode = "researched", manual_buildings = {}, recipe_prod_overrides = {}, resource_yields = {},
    resource_priorities = {}, targets = {}, recipe_overrides = {}, material_recipe_choice = {}, recipe_priorities = {}, surplus_recycle = {},
    disabled_recipes = {}, ignored_materials = {} }
  for i, t in ipairs(d.objetivos) do
    p.targets[i] = { id = i, type = t.tipo or "item", name = t.nombre, basis = "rate", value = tostring(t.por_min), quality = "normal" }
  end
  for _, n in ipairs(d.ya_tengo or {}) do p.ignored_materials[(prototypes.fluid[n] and "fluid:" or "item:") .. n] = true end
  return p
end

-- Copia solo datos simples, para poder pasarlo a JSON.
local function simple(v, prof)
  local t = type(v)
  if t == "number" or t == "string" or t == "boolean" then return v end
  if t ~= "table" or prof <= 0 then return nil end
  local o = {}
  for k, x in pairs(v) do if type(k) == "number" or type(k) == "string" then o[k] = simple(x, prof - 1) end end
  return o
end

return function(s, f, d)
  local r = solver.solve({ valid = true, index = 1, force = f, surface = s }, plan(d))
  return simple({ error = r.error, steps = r.steps, raw_inputs = r.raw_inputs, locked = r.locked_materials }, 5)
end
