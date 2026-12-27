-- Derivado de factorio-calculator (Kirk McDonald, anthfgreco). Apache 2.0. Archivo modificado: ver NOTICE y CAMBIOS.md.
local mod_gui = require("mod-gui")
local catalog = require("scripts.catalog")
local context = require("scripts.context")
local solver = require("scripts.solver")
local state = require("scripts.state")
local translations = require("scripts.translations")
local visualizer = require("scripts.visualizer")

local gui = {}

-- Tras reconstruir la ventana, volver a mostrar la casilla que se acaba de marcar
-- (si no, el scroll salta arriba). Transitorio: no va a storage.
gui.scroll_focus = {}

local function take_focus(el, prefix)
  local f = gui.scroll_focus[el.player_index]
  if f and string.sub(f, 1, #prefix) == prefix then
    gui.scroll_focus[el.player_index] = nil
    return f
  end
  return nil
end

-- Desplegables: Factorio no pone "…" al cortar texto. Si ya tenemos el nombre traducido lo
-- recortamos nosotros (cálculo aproximado por número de caracteres) y el texto completo va en el tooltip.
-- entries[i] = { key = "recipe/x" | "entity/x", loc = localised_name, prefix = "", suffix = "" }
local function full_label(e)
  return { "", e.prefix or "", e.loc, e.suffix or "" }
end

local function dropdown_items(player, entries, max_chars)
  local items = {}
  for i, e in ipairs(entries) do
    local raw = translations.display_name(player, e.key, e.loc)
    if raw then
      items[i] = (translations.ellipsize((e.prefix or "") .. raw .. (e.suffix or ""), max_chars))
    else
      items[i] = full_label(e)
    end
  end
  return items
end

local function dropdown_tooltip(entry, hint)
  if not entry then
    return hint
  end
  return { "", "[font=default-bold]", full_label(entry), "[/font]\n", hint }
end

local function safe_sprite(path)
  if path and helpers and helpers.is_valid_sprite_path then
    if helpers.is_valid_sprite_path(path) then
      return path
    end
    if helpers.is_valid_sprite_path("utility/questionmark") then
      return "utility/questionmark"
    end
    return "utility/warning_icon"
  end
  return path or "utility/questionmark"
end

local function fmt_num(val, decimals)
  local d = decimals or 2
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

local function fmt_watts(watts)
  if watts < 1 then
    return "0 W"
  elseif watts < 1e3 then
    return fmt_num(watts, 0) .. " W"
  elseif watts < 1e6 then
    return fmt_num(watts / 1e3, 1) .. " kW"
  elseif watts < 1e9 then
    return fmt_num(watts / 1e6, 2) .. " MW"
  else
    return fmt_num(watts / 1e9, 2) .. " GW"
  end
end

local function mat_sprite(qmk)
  local base_mk = catalog.split_qmat_key(qmk)
  local kind, name = catalog.split_mat_key(base_mk)
  return safe_sprite(kind .. "/" .. name)
end

local function mat_localised_name(qmk, cat)
  local base_mk, q = catalog.split_qmat_key(qmk)
  local kind, name = catalog.split_mat_key(base_mk)
  local base_loc
  if kind == "fluid" then
    local p = prototypes.fluid[name]
    base_loc = p and p.localised_name or name
  else
    local p = prototypes.item[name]
    base_loc = p and p.localised_name or name
  end
  if q and q ~= "normal" then
    local qe = cat and cat.quality_by_name[q]
    local q_loc = qe and qe.proto and qe.proto.localised_name or q
    return { "", base_loc, " [", q_loc, "]" }
  end
  return base_loc
end

local function unit_suffix(rate_unit)
  if rate_unit == "s" then
    return "/s"
  elseif rate_unit == "h" then
    return "/h"
  end
  return "/m"
end

-- A LocalisedString accepts at most 20 parameters: pack long lists into nested chunks.
local function pack_localised(pieces)
  while #pieces > 20 do
    local packed = {}
    for i = 1, #pieces, 20 do
      local chunk = { "" }
      for j = i, math.min(i + 19, #pieces) do
        chunk[#chunk + 1] = pieces[j]
      end
      packed[#packed + 1] = chunk
    end
    pieces = packed
  end
  local out = { "" }
  for _, p in ipairs(pieces) do
    out[#out + 1] = p
  end
  return out
end

function gui.ensure_top_button(player)
  local flow = mod_gui.get_button_flow(player)
  local btn = flow.fci_toggle_btn
  if not btn then
    flow.add({
      type = "sprite-button",
      name = "fci_toggle_btn",
      sprite = safe_sprite("fci-calc-icon"),
      style = mod_gui.button_style,
      tooltip = { "fci.button-tooltip" },
      tags = { fci_action = "toggle" },
    })
  end
end

local function build_plans_bar(parent, ps)
  parent.clear()
  local active_plan = state.get_active_plan(ps)

  local row = parent.add({ type = "flow", name = "fci_plans_row", direction = "horizontal" })
  row.style.vertical_align = "center"
  row.style.horizontal_spacing = 6

  local scroll = row.add({
    type = "scroll-pane",
    horizontal_scroll_policy = "auto",
    vertical_scroll_policy = "never",
  })
  scroll.style.maximal_width = 560
  local tabs_flow = scroll.add({ type = "flow", direction = "horizontal" })
  tabs_flow.style.horizontal_spacing = 4
  tabs_flow.style.vertical_align = "center"

  for _, p in ipairs(ps.plans) do
    local is_active = (p.id == active_plan.id)
    tabs_flow.add({
      type = "button",
      caption = p.name,
      style = is_active and "fci_plan_button_active" or "fci_plan_button",
      tags = { fci_action = "select_plan", plan_id = p.id },
    })
  end

  if ps.renaming_plan then
    local tf = row.add({
      type = "textfield",
      name = "fci_rename_plan_tf",
      text = active_plan.name,
      tags = { fci_action = "rename_plan_text" },
    })
    tf.style.width = 140
    row.add({
      type = "button",
      caption = "OK",
      style = "fci_tiny_button",
      tags = { fci_action = "confirm_rename_plan" },
    })
    row.add({
      type = "button",
      caption = "✕",
      style = "fci_tiny_button",
      tags = { fci_action = "cancel_rename_plan" },
    })
  else
    row.add({
      type = "button",
      caption = { "fci.plan-new" },
      style = "fci_tiny_button",
      tags = { fci_action = "new_plan" },
    })
    row.add({
      type = "button",
      caption = { "fci.plan-duplicate" },
      style = "fci_tiny_button",
      tags = { fci_action = "duplicate_plan" },
    })
    row.add({
      type = "button",
      caption = { "fci.plan-rename" },
      style = "fci_tiny_button",
      tags = { fci_action = "start_rename_plan" },
    })
    row.add({
      type = "button",
      caption = { "fci.plan-share" },
      style = "fci_tiny_button",
      tags = { fci_action = "open_share" },
    })
    if #ps.plans > 1 then
      row.add({
        type = "sprite-button",
        sprite = safe_sprite("utility/trash"),
        style = "fci_small_sprite_button",
        tooltip = { "fci.plan-delete" },
        tags = { fci_action = "delete_plan", plan_id = active_plan.id },
      })
    end
  end
end

local function build_targets_bar(parent, plan, ctx)
  parent.clear()

  local row_list = parent.add({
    type = "flow",
    name = "fci_targets_list",
    direction = "vertical",
  })
  row_list.style.vertical_spacing = 4

  local unit_lbl = "Tasa (" .. unit_suffix(plan.rate_unit) .. ")"
  local basis_items = { unit_lbl, "Máquinas", "Cintas" }
  local basis_map = { rate = 1, machines = 2, belts = 3 }

  local quality_names = {}
  local quality_labels = {}
  for _, q in ipairs(ctx.unlocked_qualities) do
    quality_names[#quality_names + 1] = q.name
    quality_labels[#quality_labels + 1] = q.proto and q.proto.localised_name or q.name
  end

  for _, t in ipairs(plan.targets) do
    local row = row_list.add({
      type = "flow",
      direction = "horizontal",
    })
    row.style.vertical_align = "center"
    row.style.horizontal_spacing = 6

    local elem_btn = row.add({
      type = "choose-elem-button",
      elem_type = t.type,
      style = "fci_small_slot_button",
      tags = { fci_action = "target_elem", target_id = t.id },
    })
    if t.name and t.name ~= "" then
      if t.type == "fluid" and prototypes.fluid[t.name] then
        elem_btn.elem_value = t.name
      elseif t.type == "item" and prototypes.item[t.name] then
        elem_btn.elem_value = t.name
      end
    end

    local val_box = row.add({
      type = "textfield",
      text = tostring(t.value or "60"),
      numeric = true,
      allow_decimal = true,
      style = "fci_num_textfield",
      tags = { fci_action = "target_value", target_id = t.id },
    })
    val_box.style.width = 76

    row.add({
      type = "drop-down",
      items = basis_items,
      selected_index = basis_map[t.basis] or 1,
      tags = { fci_action = "target_basis", target_id = t.id },
    })

    if #quality_names > 1 and t.type == "item" then
      local q_idx = 1
      for idx, qn in ipairs(quality_names) do
        if qn == t.quality then
          q_idx = idx
          break
        end
      end
      local q_dd = row.add({
        type = "drop-down",
        items = quality_labels,
        selected_index = q_idx,
        tags = { fci_action = "target_quality", target_id = t.id },
      })
      q_dd.style.width = 110
    end

    row.add({
      type = "sprite-button",
      sprite = safe_sprite("utility/trash"),
      style = "fci_small_sprite_button",
      tooltip = "Eliminar objetivo",
      tags = { fci_action = "remove_target", target_id = t.id },
    })
  end

  local actions = parent.add({
    type = "flow",
    direction = "horizontal",
  })
  actions.style.top_margin = 4
  actions.style.horizontal_spacing = 6
  actions.style.vertical_align = "center"

  actions.add({
    type = "button",
    caption = { "fci.add-item" },
    style = "fci_tiny_button",
    tags = { fci_action = "add_item" },
  })
  actions.add({
    type = "button",
    caption = { "fci.add-fluid" },
    style = "fci_tiny_button",
    tags = { fci_action = "add_fluid" },
  })
  actions.add({
    type = "button",
    caption = { "fci.clear-targets" },
    style = "fci_tiny_button",
    tags = { fci_action = "clear_targets" },
  })
  actions.add({
    type = "button",
    caption = { "fci.refresh" },
    style = "fci_tiny_button",
    tags = { fci_action = "refresh" },
  })
  local spacer = actions.add({ type = "empty-widget" })
  spacer.style.horizontally_stretchable = true

  local avail_text = (ctx.availability_mode == "manual" and "Manual")
    or "Investigado"
  local tech_text = ctx.auto_tech and "" or " (Sandbox)"
  local prod_pct = fmt_num(ctx.mining_prod * 100, 0)
  local ctx_chip = actions.add({
    type = "label",
    caption = { "", ctx.surface_label, "  |  " .. avail_text .. tech_text .. "  |  Minería +" .. prod_pct .. "%  |  Stack x" .. ctx.belt_stack },
    style = "fci_muted_label",
  })
  ctx_chip.style.right_margin = 4
end

local function build_summary_bar(parent, result, plan)
  parent.clear()
  local ctx = result.ctx
  local t = result.totals

  local bar = parent.add({
    type = "flow",
    direction = "horizontal",
  })
  bar.style.horizontal_spacing = 14
  bar.style.vertical_align = "center"

  local function add_kpi(title_loc, val_caption)
    local box = bar.add({ type = "flow", direction = "horizontal" })
    box.style.horizontal_spacing = 4
    box.style.vertical_align = "center"
    box.add({ type = "label", caption = title_loc, style = "fci_muted_label" })
    box.add({ type = "label", caption = val_caption, style = "fci_kpi_label" })
  end

  add_kpi({ "fci.kpi-machines" }, fmt_num(t.machines, 1))
  add_kpi({ "fci.kpi-power" }, fmt_watts(t.electric_watts))
  add_kpi({ "fci.kpi-belts" }, fmt_num(t.belts, 2))
  if ctx.belt then
    bar.add({
      type = "sprite",
      sprite = safe_sprite("entity/" .. ctx.belt.name),
      tooltip = ctx.belt.proto.localised_name,
    })
  end

  for fuel_name, fuel_rate in pairs(t.fuels) do
    local rate_disp = fmt_num(fuel_rate * result.rate_factor, 2) .. unit_suffix(plan.rate_unit)
    local box = bar.add({ type = "flow", direction = "horizontal" })
    box.style.horizontal_spacing = 4
    box.style.vertical_align = "center"
    box.add({ type = "sprite", sprite = safe_sprite("item/" .. fuel_name) })
    box.add({ type = "label", caption = rate_disp, style = "fci_kpi_label" })
  end

  if (t.active_pollutant_rate or 0) > 1e-4 then
    local poll_lbl = (t.active_pollutant_name == "spores") and { "fci.kpi-spores" } or { "fci.kpi-pollution" }
    add_kpi(poll_lbl, fmt_num(t.active_pollutant_rate, 1) .. "/m")
  end

  if (t.heating_watts or 0) > 1 then
    add_kpi({ "fci.kpi-heat" }, fmt_watts(t.heating_watts))
  end

  add_kpi({ "fci.kpi-mods" }, tostring(ctx.active_mod_count))
end

local function build_step_tooltip(st, rf, suf, cat)
  local parts = {}
  parts[#parts + 1] = "Entradas:\n"
  if #st.ingredients == 0 then
    parts[#parts + 1] = "  (Ninguna)\n"
  else
    for _, ing in ipairs(st.ingredients) do
      parts[#parts + 1] = { "", "  • ", mat_localised_name(ing.mk, cat), ": " .. fmt_num(ing.rate * rf, 2) .. suf .. "\n" }
    end
  end
  parts[#parts + 1] = "Salidas:\n"
  for _, prod in ipairs(st.products) do
    parts[#parts + 1] = { "", "  • ", mat_localised_name(prod.mk, cat), ": " .. fmt_num(prod.rate * rf, 2) .. suf .. "\n" }
  end
  local eff = st.node.effects
  if eff and eff.prod_bonus and eff.prod_bonus > 0 then
    parts[#parts + 1] = "Productividad total: +" .. fmt_num(eff.prod_bonus * 100, 0) .. "%"
  end
  if st.node.kind == "mining" and st.node.machine.drain_percent and st.node.machine.drain_percent < 100 then
    parts[#parts + 1] = "\nAgotamiento de recurso: " .. st.node.machine.drain_percent .. "%"
  end
  if st.approx_inserters and st.approx_inserters > 0 then
    parts[#parts + 1] = "\nInsertadores/máquina (aprox.): ~" .. fmt_num(st.approx_inserters, 1)
  end
  if st.primary_mk then
    parts[#parts + 1] = "\n\n(Clic en el icono para tratar como importado)"
  end
  return pack_localised(parts)
end

local function build_factory_tab(tab_pane, player, result, plan)
  local tab = tab_pane.add({ type = "tab", caption = { "fci.tab-factory" } })
  local container = tab_pane.add({ type = "flow", direction = "vertical" })
  container.style.vertical_spacing = 6
  tab_pane.add_tab(tab, container)

  local ctx = result.ctx
  if not ctx.auto_tech then
    container.add({
      type = "label",
      caption = { "fci.sandbox-warning" },
      style = "fci_badge_label",
    })
  end

  if result.error then
    container.add({
      type = "label",
      caption = "Error en cálculo: " .. tostring(result.error),
    })
    return
  end

  if result.locked_materials and #result.locked_materials > 0 then
    local lock_flow = container.add({ type = "flow", direction = "horizontal" })
    lock_flow.style.vertical_align = "center"
    lock_flow.style.horizontal_spacing = 6
    lock_flow.add({
      type = "label",
      caption = "Sin receta o máquina investigada para (" .. #result.locked_materials .. ") — investiga lo necesario o desactiva el filtro de tecnologías en Ajustes:",
      style = "fci_kpi_label",
    })
    for idx, lmk in ipairs(result.locked_materials) do
      if idx > 8 then break end
      lock_flow.add({
        type = "sprite",
        sprite = mat_sprite(lmk),
        tooltip = mat_localised_name(lmk, ctx.catalog),
      })
    end
  end

  if result.empty or #result.steps == 0 then
    if result.locked_materials and #result.locked_materials > 0 then return end
    container.add({
      type = "label",
      caption = { "fci.no-targets" },
      style = "fci_muted_label",
    })
    return
  end

  local cat = ctx.catalog
  local rf = result.rate_factor
  local suf = unit_suffix(plan.rate_unit)

  local scroll = container.add({
    type = "scroll-pane",
    horizontal_scroll_policy = "auto",
    vertical_scroll_policy = "auto",
  })
  scroll.style.maximal_height = 360
  scroll.style.horizontally_stretchable = true

  local tbl = scroll.add({
    type = "table",
    column_count = 8,
    style = "fci_table",
  })
  tbl.style.horizontally_stretchable = true

  local headers = { "Receta / Producto", "Tasa", "Cintas", "Máquina (Contexto)", "Cant.", "Módulos", "Beacons", "Energía / Acción" }
  for _, h in ipairs(headers) do
    tbl.add({ type = "label", caption = h, style = "bold_label" })
  end

  local mod_filter = { { filter = "type", type = "module" } }
  local q_labels = {}
  local q_keys = {}
  for _, uq in ipairs(ctx.unlocked_qualities) do
    q_keys[#q_keys + 1] = uq.name
    q_labels[#q_labels + 1] = uq.proto and uq.proto.localised_name or uq.name
  end

  for _, st in ipairs(result.steps) do
    local node = st.node
    local mach = node.machine
    local eff = node.effects
    local tip = build_step_tooltip(st, rf, suf, cat)

    -- Col 1: Icon (click toggles ignore/import) + Recipe name + optional quality badge + alternative selector
    local c1 = tbl.add({ type = "flow", direction = "horizontal" })
    c1.style.vertical_align = "center"
    c1.style.horizontal_spacing = 5
    if node.kind == "recipe" then
      local rec = node.recipe
      c1.add({
        type = "sprite-button",
        sprite = safe_sprite("recipe/" .. rec.name),
        style = "fci_small_slot_button",
        tooltip = tip,
        tags = st.primary_mk and { fci_action = "toggle_ignore", mk = st.primary_mk } or nil,
      })
      local rec_lbl = c1.add({ type = "label", caption = rec.proto.localised_name, tooltip = tip })
      -- Nombres largos en dos líneas para que la tabla no se salga por la derecha
      rec_lbl.style.single_line = false
      rec_lbl.style.minimal_width = 100
      rec_lbl.style.maximal_width = 125

      if node.craft_quality and node.craft_quality ~= "normal" then
        local qe = cat.quality_by_name[node.craft_quality]
        local ql = qe and qe.proto and qe.proto.localised_name or node.craft_quality
        c1.add({
          type = "label",
          caption = { "", "[", ql, "]" },
          style = "fci_badge_label",
        })
      end

      if st.primary_mk and node.craft_quality == "normal" then
        local base_mk = catalog.split_qmat_key(st.primary_mk)
        local alts = cat.producers_by_mat[base_mk] or {}
        local valid_alts = {}
        for _, aname in ipairs(alts) do
          local ar = cat.recipes[aname]
          if ar and not ar.is_recycling and not plan.disabled_recipes[aname]
            and context.is_recipe_unlocked(ctx, aname) and context.is_recipe_allowed_on_surface(ctx, ar)
          then
            valid_alts[#valid_alts + 1] = ar
          end
        end
        if #valid_alts > 1 then
          local alt_entries = {}
          local sel_idx = 1
          for idx, ar in ipairs(valid_alts) do
            alt_entries[#alt_entries + 1] = { key = "recipe/" .. ar.name, loc = ar.proto.localised_name }
            if ar.name == rec.name then
              sel_idx = idx
            end
          end
          local alt_dd = c1.add({
            type = "drop-down",
            items = dropdown_items(player, alt_entries, 15),
            selected_index = sel_idx,
            tooltip = dropdown_tooltip(alt_entries[sel_idx], "Cambiar receta alternativa"),
            tags = { fci_action = "mat_recipe_choice", mk = base_mk },
          })
          alt_dd.style.maximal_width = 135
        end
      end
    elseif node.kind == "mining" then
      c1.add({
        type = "sprite-button",
        sprite = safe_sprite("entity/" .. node.resource.name),
        style = "fci_small_slot_button",
        tooltip = tip,
        tags = st.primary_mk and { fci_action = "toggle_ignore", mk = st.primary_mk } or nil,
      })
      c1.add({ type = "label", caption = { "", "Minería: ", node.resource.proto.localised_name }, tooltip = tip })
    else
      c1.add({
        type = "sprite-button",
        sprite = safe_sprite("fluid/" .. node.fluid_name),
        style = "fci_small_slot_button",
        tooltip = tip,
        tags = st.primary_mk and { fci_action = "toggle_ignore", mk = st.primary_mk } or nil,
      })
      local fp = prototypes.fluid[node.fluid_name]
      c1.add({ type = "label", caption = { "", "Bombeo: ", fp and fp.localised_name or node.fluid_name }, tooltip = tip })
    end

    -- Col 2: Rate
    tbl.add({
      type = "label",
      caption = fmt_num(st.primary_rate * rf, 2) .. suf,
      tooltip = tip,
    })

    -- Col 3: Belts
    local c3 = tbl.add({ type = "flow", direction = "horizontal" })
    c3.style.vertical_align = "center"
    c3.style.horizontal_spacing = 3
    if st.belts > 0 and ctx.belt then
      c3.add({ type = "sprite", sprite = safe_sprite("entity/" .. ctx.belt.name) })
      c3.add({ type = "label", caption = fmt_num(st.belts, 2) })
    else
      c3.add({ type = "label", caption = "-", style = "fci_muted_label" })
    end

    -- Col 4: Machine (with speed/slots in dropdown, quality selector, fallback warning & upgrade hint)
    local c4_wrap = tbl.add({ type = "flow", direction = "vertical" })
    c4_wrap.style.vertical_spacing = 2
    local c4 = c4_wrap.add({ type = "flow", direction = "horizontal" })
    c4.style.vertical_align = "center"
    c4.style.horizontal_spacing = 4
    c4.add({
      type = "sprite",
      sprite = safe_sprite("entity/" .. mach.name),
      tooltip = mach.proto.localised_name,
    })

    local compat = {}
    if node.kind == "recipe" then
      compat = context.get_compatible_machines(ctx, node.recipe)
    elseif node.kind == "mining" then
      for _, d in ipairs(cat.mining_drills) do
        if d.resource_categories[node.resource.category] and (not node.resource.required_fluid or d.takes_fluid) then
          compat[#compat + 1] = d
        end
      end
    else
      compat = cat.offshore_pumps
    end

    if #compat > 1 then
      local mach_entries = {}
      local mach_names = {}
      local m_idx = 1
      for idx, cm in ipairs(compat) do
        local unlocked = context.is_machine_unlocked(ctx, cm)
        mach_names[#mach_names + 1] = cm.name
        local spd = (cm.proto.get_crafting_speed and cm.proto.get_crafting_speed(eff.quality or "normal"))
          or cm.mining_speed or cm.pumping_speed or cm.base_speed or 1
        local slots_info = (cm.module_slots and cm.module_slots > 0) and (" · " .. cm.module_slots .. "m") or ""
        local info_tag = " (" .. fmt_num(spd, 2) .. "×" .. slots_info .. ")"
        mach_entries[#mach_entries + 1] = {
          key = "entity/" .. cm.name,
          loc = cm.proto.localised_name,
          prefix = unlocked and "" or "[Bloq] ",
          suffix = info_tag,
        }
        if cm.name == mach.name then
          m_idx = idx
        end
      end
      local m_dd = c4.add({
        type = "drop-down",
        items = dropdown_items(player, mach_entries, 19),
        selected_index = m_idx,
        tooltip = dropdown_tooltip(mach_entries[m_idx], "Máquina (velocidad · ranuras de módulo)"),
        tags = { fci_action = "row_machine", node_key = node.key, names = mach_names },
      })
      m_dd.style.maximal_width = 170
    else
      c4.add({ type = "label", caption = mach.proto.localised_name })
    end

    if #q_keys > 1 and node.kind ~= "offshore" then
      local rq_idx = 1
      for qi, qn in ipairs(q_keys) do
        if qn == eff.quality then
          rq_idx = qi
          break
        end
      end
      local rq_dd = c4.add({
        type = "drop-down",
        items = q_labels,
        selected_index = rq_idx,
        tooltip = "Calidad de la máquina",
        tags = { fci_action = "row_quality", node_key = node.key, keys = q_keys },
      })
      rq_dd.style.maximal_width = 88
    end

    if st.missing_owned_fallback then
      c4_wrap.add({
        type = "label",
        caption = { "fci.missing-owned-warn", mach.proto.localised_name },
        style = "fci_warn_label",
      })
    elseif st.upgrade_hint then
      local uh = st.upgrade_hint
      c4_wrap.add({
        type = "label",
        caption = { "fci.upgrade-hint", uh.machine.proto.localised_name, fmt_num(uh.alt_count, 1), fmt_num(uh.cur_count, 1) },
        style = "fci_hint_label",
      })
    end

    -- Col 5: Machine count
    tbl.add({
      type = "label",
      caption = fmt_num(st.machine_count, 2),
      style = "fci_kpi_label",
    })

    -- Col 6: Module slots (up to 4 clickable slots)
    local c6 = tbl.add({ type = "flow", direction = "horizontal" })
    c6.style.horizontal_spacing = 2
    local eff_slots = context.get_effective_module_slots(ctx, mach, eff.quality, node.kind == "mining")
    local slots = math.min(4, eff_slots)
    if slots > 0 and mach.uses_module then
      for s_i = 1, slots do
        local m_btn = c6.add({
          type = "choose-elem-button",
          elem_type = "item",
          elem_filters = mod_filter,
          style = "fci_small_slot_button",
          tags = { fci_action = "row_module", node_key = node.key, slot = s_i },
        })
        local cur_m = eff.modules[s_i]
        if cur_m and prototypes.item[cur_m] then
          m_btn.elem_value = cur_m
        end
      end
    else
      c6.add({ type = "label", caption = "-", style = "fci_muted_label" })
    end

    -- Col 7: Beacons
    local c7 = tbl.add({ type = "flow", direction = "horizontal" })
    c7.style.vertical_align = "center"
    c7.style.horizontal_spacing = 3
    if mach.uses_beacon and ctx.beacon then
      local b_tf = c7.add({
        type = "textfield",
        text = tostring(eff.beacon_count or 0),
        numeric = true,
        allow_decimal = false,
        tags = { fci_action = "row_beacon_count", node_key = node.key },
      })
      b_tf.style.width = 36
      b_tf.style.horizontal_align = "right"
      local bm_btn = c7.add({
        type = "choose-elem-button",
        elem_type = "item",
        elem_filters = mod_filter,
        style = "fci_small_slot_button",
        tags = { fci_action = "row_beacon_module", node_key = node.key },
      })
      if eff.beacon_module and prototypes.item[eff.beacon_module] then
        bm_btn.elem_value = eff.beacon_module
      end
    else
      c7.add({ type = "label", caption = "-", style = "fci_muted_label" })
    end

    -- Col 8: Power / Fuel / Heat + Ignore + Add-as-target
    local c8 = tbl.add({ type = "flow", direction = "horizontal" })
    c8.style.vertical_align = "center"
    c8.style.horizontal_spacing = 4
    if st.fuel_item then
      c8.add({ type = "sprite", sprite = safe_sprite("item/" .. st.fuel_item.name) })
      c8.add({ type = "label", caption = fmt_num(st.fuel_rate * rf, 2) .. suf })
    else
      local p_lbl = fmt_watts(st.watts)
      if (st.heating_watts or 0) > 1 then
        p_lbl = p_lbl .. " (+" .. fmt_watts(st.heating_watts) .. " calor)"
      end
      c8.add({ type = "label", caption = p_lbl })
    end
    if st.primary_mk then
      c8.add({
        type = "button",
        caption = "Ign.",
        style = "fci_tiny_button",
        tooltip = "Tratar este material como entrada externa (importado / materia prima)",
        tags = { fci_action = "toggle_ignore", mk = st.primary_mk },
      })
      c8.add({
        type = "button",
        caption = { "fci.add-as-target" },
        style = "fci_tiny_button",
        tooltip = "Añadir este material como objetivo adicional",
        tags = { fci_action = "add_row_as_target", mk = st.primary_mk, rate = st.primary_rate },
      })
    end
  end

  -- Raw inputs strip
  if #result.raw_inputs > 0 then
    local raw_box = container.add({ type = "flow", direction = "horizontal" })
    raw_box.style.vertical_align = "center"
    raw_box.style.horizontal_spacing = 8
    raw_box.style.top_margin = 4
    raw_box.add({ type = "label", caption = { "fci.raw-inputs" }, style = "bold_label" })
    for _, ri in ipairs(result.raw_inputs) do
      local item_flow = raw_box.add({ type = "flow", direction = "horizontal" })
      item_flow.style.vertical_align = "center"
      item_flow.style.horizontal_spacing = 3
      item_flow.add({
        type = "sprite-button",
        sprite = mat_sprite(ri.mk),
        style = "fci_small_slot_button",
        tooltip = ri.ignored and { "", mat_localised_name(ri.mk, cat), " (Ignorado — clic para reactivar)" } or mat_localised_name(ri.mk, cat),
        tags = ri.ignored and { fci_action = "toggle_ignore", mk = ri.mk } or nil,
      })
      item_flow.add({
        type = "label",
        caption = fmt_num(ri.rate * rf, 2) .. suf,
      })
    end
  end

  -- Byproducts strip
  if #result.byproducts > 0 then
    local byp_box = container.add({ type = "flow", direction = "horizontal" })
    byp_box.style.vertical_align = "center"
    byp_box.style.horizontal_spacing = 8
    byp_box.add({ type = "label", caption = { "fci.byproducts" }, style = "bold_label" })
    for _, bp in ipairs(result.byproducts) do
      local item_flow = byp_box.add({ type = "flow", direction = "horizontal" })
      item_flow.style.vertical_align = "center"
      item_flow.style.horizontal_spacing = 3
      item_flow.add({
        type = "sprite-button",
        sprite = mat_sprite(bp.mk),
        style = "fci_small_slot_button",
        tooltip = mat_localised_name(bp.mk, cat),
      })
      item_flow.add({
        type = "label",
        caption = fmt_num(bp.rate * rf, 2) .. suf,
      })
      if bp.can_recycle then
        item_flow.add({
          type = "button",
          caption = bp.recycling_enabled and "Recicl. ON" or "Reciclar",
          style = bp.recycling_enabled and "fci_plan_button_active" or "fci_tiny_button",
          tooltip = "Reciclar excedente de este material automáticamente",
          tags = { fci_action = "toggle_surplus_recycle", mk = bp.base_mk },
        })
      end
    end
  end

  -- Required Buildings Summary
  if result.buildings_summary and #result.buildings_summary > 0 then
    local b_card = container.add({ type = "frame", style = "fci_card_frame", direction = "vertical" })
    b_card.add({ type = "label", caption = { "fci.buildings-summary" }, style = "bold_label" })
    local b_flow = b_card.add({ type = "table", column_count = 5 })
    b_flow.style.horizontal_spacing = 14
    b_flow.style.vertical_spacing = 4
    for _, b in ipairs(result.buildings_summary) do
      local cell = b_flow.add({ type = "flow", direction = "horizontal" })
      cell.style.vertical_align = "center"
      cell.style.horizontal_spacing = 4
      cell.add({ type = "sprite", sprite = safe_sprite("entity/" .. b.machine.name) })
      if b.quality and b.quality ~= "normal" then
        local qe = cat.quality_by_name[b.quality]
        cell.add({
          type = "label",
          caption = { "", tostring(b.ceil_count) .. " × ", b.machine.proto.localised_name, " [", qe and qe.proto.localised_name or b.quality, "]" },
        })
      else
        cell.add({
          type = "label",
          caption = { "", tostring(b.ceil_count) .. " × ", b.machine.proto.localised_name },
        })
      end
    end
  end
end

local function render_tree_node(parent, tnode, rf, suf, cat)
  local row = parent.add({ type = "flow", direction = "horizontal" })
  row.style.vertical_align = "center"
  row.style.horizontal_spacing = 6
  row.style.left_padding = tnode.depth * 22

  if tnode.depth > 0 then
    row.add({ type = "label", caption = "└─", style = "fci_muted_label" })
  end

  row.add({
    type = "sprite",
    sprite = mat_sprite(tnode.mk),
  })
  row.add({
    type = "label",
    caption = { "", mat_localised_name(tnode.mk, cat), " (" .. fmt_num(tnode.rate * rf, 2) .. suf .. ")" },
    style = tnode.depth == 0 and "bold_label" or "label",
  })

  if tnode.step then
    local st = tnode.step
    row.add({ type = "label", caption = "←", style = "fci_muted_label" })
    row.add({ type = "sprite", sprite = safe_sprite("entity/" .. st.node.machine.name) })
    row.add({
      type = "label",
      caption = fmt_num(st.machine_count, 2) .. " × ",
      style = "fci_kpi_label",
    })
    row.add({ type = "label", caption = st.node.machine.proto.localised_name, style = "fci_muted_label" })
  else
    row.add({ type = "label", caption = "(Materia prima / Entrada)", style = "fci_muted_label" })
  end

  for _, child in ipairs(tnode.children) do
    render_tree_node(parent, child, rf, suf, cat)
  end
end

local function build_visualize_tab(tab_pane, player, result, ps, plan)
  local tab = tab_pane.add({ type = "tab", caption = { "fci.tab-visualize" } })
  local container = tab_pane.add({ type = "flow", direction = "vertical" })
  container.style.vertical_spacing = 6
  tab_pane.add_tab(tab, container)

  if result.empty or #result.steps == 0 then
    visualizer.clear_player(player.index)
    container.add({ type = "label", caption = { "fci.no-targets" }, style = "fci_muted_label" })
    return
  end

  local mode = ps.flow_view_mode or "sankey"
  local dir = ps.viz_direction or "lr"

  local toolbar = container.add({ type = "flow", direction = "horizontal" })
  toolbar.style.horizontal_spacing = 6
  toolbar.style.vertical_align = "center"

  toolbar.add({
    type = "button",
    caption = { "fci.viz-mode-sankey" },
    style = (mode == "sankey") and "fci_plan_button_active" or "fci_plan_button",
    tags = { fci_action = "set_flow_mode", mode = "sankey" },
  })
  toolbar.add({
    type = "button",
    caption = { "fci.viz-mode-graph" },
    style = (mode == "graph") and "fci_plan_button_active" or "fci_plan_button",
    tags = { fci_action = "set_flow_mode", mode = "graph" },
  })
  toolbar.add({
    type = "button",
    caption = { "fci.viz-mode-layers" },
    style = (mode == "layers") and "fci_plan_button_active" or "fci_plan_button",
    tags = { fci_action = "set_flow_mode", mode = "layers" },
  })
  toolbar.add({
    type = "button",
    caption = { "fci.viz-mode-tree" },
    style = (mode == "tree") and "fci_plan_button_active" or "fci_plan_button",
    tags = { fci_action = "set_flow_mode", mode = "tree" },
  })

  if mode == "sankey" or mode == "graph" then
    local info = visualizer.render(player, ps, plan, result)
    -- Si cambia el plan, los objetivos o el modo, volver a encuadrar aunque se hubiera movido a mano
    local sig_parts = { tostring(plan.id), mode }
    for _, t in ipairs(plan.targets or {}) do
      sig_parts[#sig_parts + 1] = tostring(t.type) .. ":" .. tostring(t.name)
    end
    local sig = table.concat(sig_parts, "|")
    if ps.viz_fit_sig ~= sig then
      ps.viz_fit_sig = sig
      ps.viz_auto_fit = true
    end
    if ps.viz_auto_fit ~= false or not ps.viz_pos or not ps.viz_zoom then
      ps.viz_pos = { x = info.fit_pos.x, y = info.fit_pos.y }
      ps.viz_zoom = info.fit_zoom
      ps.viz_auto_fit = false
    end

    toolbar.add({ type = "label", caption = "|", style = "fci_muted_label" })
    toolbar.add({
      type = "button",
      caption = (dir == "lr") and { "fci.viz-dir-lr" } or { "fci.viz-dir-tb" },
      style = "fci_tiny_button",
      tags = { fci_action = "viz_toggle_dir" },
    })
    toolbar.add({ type = "button", caption = { "fci.viz-fit" }, style = "fci_tiny_button", tags = { fci_action = "viz_fit" } })
    toolbar.add({ type = "button", caption = "←", style = "fci_tiny_button", tags = { fci_action = "viz_pan", dx = -8, dy = 0 } })
    toolbar.add({ type = "button", caption = "↑", style = "fci_tiny_button", tags = { fci_action = "viz_pan", dx = 0, dy = -6 } })
    toolbar.add({ type = "button", caption = "↓", style = "fci_tiny_button", tags = { fci_action = "viz_pan", dx = 0, dy = 6 } })
    toolbar.add({ type = "button", caption = "→", style = "fci_tiny_button", tags = { fci_action = "viz_pan", dx = 8, dy = 0 } })
    toolbar.add({ type = "label", caption = { "fci.viz-controls-hint" }, style = "fci_muted_label" })
    if ps.viz_highlight then
      toolbar.add({
        type = "button",
        caption = { "fci.viz-clear-highlight" },
        style = "fci_tiny_button",
        tags = { fci_action = "viz_clear_highlight" },
      })
    end
    local spacer = toolbar.add({ type = "empty-widget" })
    spacer.style.horizontally_stretchable = true
    toolbar.add({
      type = "label",
      caption = { "fci.viz-counter", info.process_count, info.flow_count },
      style = "fci_muted_label",
    })

    if info.simplified then
      container.add({
        type = "label",
        caption = { "fci.viz-simplified", info.object_count },
        style = "fci_warn_label",
      })
    end

    local split = container.add({ type = "flow", direction = "horizontal" })
    split.style.horizontal_spacing = 8

    local cam_frame = split.add({ type = "frame", name = "fci_viz_camera_frame", style = "fci_viz_camera_frame" })
    local cam = cam_frame.add({
      type = "camera",
      name = "fci_viz_camera",
      position = ps.viz_pos,
      zoom = ps.viz_zoom,
      surface_index = info.surface_index,
      tooltip = { "fci.viz-controls-hint" },
      tags = { fci_action = "viz_camera" },
    })
    cam.raise_hover_events = true
    cam.style.width = 890
    cam.style.height = 420

    local side = split.add({ type = "frame", style = "fci_card_frame", direction = "vertical" })
    side.style.width = 270
    side.add({ type = "label", caption = { "fci.viz-processes-title" }, style = "bold_label" })

    local plist = side.add({
      type = "scroll-pane",
      horizontal_scroll_policy = "auto",
      vertical_scroll_policy = "auto",
    })
    plist.style.height = 384
    plist.style.horizontally_stretchable = true

    local cat = result.ctx.catalog
    for _, pn in ipairs(info.process_list) do
      local is_hl = (ps.viz_highlight == pn.key)
      local prow = plist.add({ type = "flow", direction = "horizontal" })
      prow.style.vertical_align = "center"
      prow.style.horizontal_spacing = 4
      if pn.sprite then
        prow.add({
          type = "sprite-button",
          sprite = pn.sprite,
          style = "fci_small_slot_button",
          tags = { fci_action = "viz_toggle_highlight", key = pn.key },
        })
      end
      local lbl_cap
      if pn.kind == "raw" then
        lbl_cap = { "", "[MP] ", mat_localised_name(pn.mk, cat), " " .. pn.rate_text }
      elseif pn.recipe_name and prototypes.recipe[pn.recipe_name] then
        lbl_cap = { "", prototypes.recipe[pn.recipe_name].localised_name, " (" .. (pn.count_text or "") .. ")" }
      elseif pn.mk then
        lbl_cap = { "", mat_localised_name(pn.mk, cat), " (" .. (pn.count_text or pn.rate_text) .. ")" }
      else
        lbl_cap = pn.key
      end
      prow.add({
        type = "button",
        caption = lbl_cap,
        style = is_hl and "fci_plan_button_active" or "fci_tiny_button",
        tags = { fci_action = "viz_toggle_highlight", key = pn.key },
      })
    end
    return
  end

  -- Text fallback views (Layers & Tree): free canvas rendering objects
  visualizer.clear_player(player.index)

  local scroll = container.add({
    type = "scroll-pane",
    horizontal_scroll_policy = "auto",
    vertical_scroll_policy = "auto",
  })
  scroll.style.maximal_height = 440
  scroll.style.horizontally_stretchable = true

  local rf = result.rate_factor
  local suf = unit_suffix(plan.rate_unit)
  local cat = result.ctx.catalog

  if mode == "tree" then
    for _, root_node in ipairs(result.tree) do
      render_tree_node(scroll, root_node, rf, suf, cat)
    end
    return
  end

  -- Layered flow view
  for _, layer in ipairs(result.layers) do
    local card = scroll.add({ type = "frame", style = "fci_card_frame", direction = "vertical" })

    local hdr_caption
    if layer.depth == 0 then
      hdr_caption = { "fci.flow-layer-targets" }
    elseif layer.is_raw then
      hdr_caption = { "fci.flow-layer-raw" }
    else
      hdr_caption = { "fci.flow-layer-step", layer.depth }
    end
    card.add({ type = "label", caption = hdr_caption, style = "bold_label" })

    local tbl = card.add({ type = "table", column_count = 4, style = "fci_table" })
    tbl.style.horizontally_stretchable = true

    for _, st in ipairs(layer.steps) do
      local node = st.node
      local c1 = tbl.add({ type = "flow", direction = "horizontal" })
      c1.style.vertical_align = "center"
      c1.style.horizontal_spacing = 4
      if st.primary_mk then
        c1.add({ type = "sprite", sprite = mat_sprite(st.primary_mk) })
        c1.add({ type = "label", caption = mat_localised_name(st.primary_mk, cat), style = "bold_label" })
      elseif node.kind == "recipe" then
        c1.add({ type = "sprite", sprite = safe_sprite("recipe/" .. node.recipe.name) })
        c1.add({ type = "label", caption = node.recipe.proto.localised_name, style = "bold_label" })
      end

      local rate_txt = fmt_num(st.primary_rate * rf, 2) .. suf
      if st.belts > 0 then
        rate_txt = rate_txt .. "  (" .. fmt_num(st.belts, 2) .. " cintas)"
      end
      tbl.add({ type = "label", caption = rate_txt })

      local c3 = tbl.add({ type = "flow", direction = "horizontal" })
      c3.style.vertical_align = "center"
      c3.style.horizontal_spacing = 4
      c3.add({ type = "sprite", sprite = safe_sprite("entity/" .. node.machine.name) })
      c3.add({ type = "label", caption = fmt_num(st.machine_count, 2) .. " × ", style = "fci_kpi_label" })
      c3.add({ type = "label", caption = node.machine.proto.localised_name })

      local c4 = tbl.add({ type = "flow", direction = "horizontal" })
      c4.style.vertical_align = "center"
      c4.style.horizontal_spacing = 6
      if #st.ingredients > 0 then
        c4.add({ type = "label", caption = "←", style = "fci_muted_label" })
        for idx, ing in ipairs(st.ingredients) do
          if idx > 4 then
            c4.add({ type = "label", caption = "+" .. (#st.ingredients - 4), style = "fci_muted_label" })
            break
          end
          c4.add({
            type = "sprite",
            sprite = mat_sprite(ing.mk),
            tooltip = mat_localised_name(ing.mk, cat),
          })
          c4.add({
            type = "label",
            caption = fmt_num(ing.rate * rf, 1) .. suf,
            style = "fci_muted_label",
          })
        end
      else
        c4.add({ type = "label", caption = "Origen primario", style = "fci_muted_label" })
      end
    end
  end
end

local function build_priorities_tab(tab_pane, player, result, plan)
  local tab = tab_pane.add({ type = "tab", caption = { "fci.tab-priorities" } })
  local container = tab_pane.add({ type = "flow", direction = "vertical" })
  container.style.vertical_spacing = 6
  tab_pane.add_tab(tab, container)

  container.add({ type = "label", caption = { "fci.prio-intro" }, style = "fci_muted_label" })

  local scroll = container.add({
    type = "scroll-pane",
    horizontal_scroll_policy = "auto",
    vertical_scroll_policy = "auto",
  })
  scroll.style.maximal_height = 420
  scroll.style.horizontally_stretchable = true

  local cands = result.priority_candidates or {}
  local cat = result.ctx.catalog
  local w_items = { { "fci.prio-high" }, { "fci.prio-normal" }, { "fci.prio-low" } }
  local w_map = { high = 1, normal = 2, low = 3 }

  if #cands == 0 then
    scroll.add({ type = "label", caption = { "fci.prio-none" } })
  else
    local tbl = scroll.add({ type = "table", column_count = 4, style = "fci_table" })
    tbl.style.horizontally_stretchable = true
    tbl.add({ type = "label", caption = { "fci.prio-material" }, style = "bold_label" })
    tbl.add({ type = "label", caption = { "fci.prio-recipe" }, style = "bold_label" })
    tbl.add({ type = "label", caption = { "fci.prio-weight" }, style = "bold_label" })
    tbl.add({ type = "label", caption = { "fci.prio-surplus" }, style = "bold_label" })

    for _, pc in ipairs(cands) do
      local c1 = tbl.add({ type = "flow", direction = "horizontal" })
      c1.style.vertical_align = "center"
      c1.style.horizontal_spacing = 5
      c1.add({ type = "sprite", sprite = mat_sprite(pc.mk) })
      c1.add({ type = "label", caption = mat_localised_name(pc.mk, cat) })

      if #pc.alternatives >= 1 then
        local alt_entries = {}
        local sel_idx = 1
        for idx, ar in ipairs(pc.alternatives) do
          alt_entries[#alt_entries + 1] = { key = "recipe/" .. ar.name, loc = ar.proto.localised_name }
          if ar.name == pc.current_recipe then
            sel_idx = idx
          end
        end
        local dd = tbl.add({
          type = "drop-down",
          items = dropdown_items(player, alt_entries, 28),
          selected_index = sel_idx,
          tooltip = dropdown_tooltip(alt_entries[sel_idx], "Receta preferida para este material"),
          tags = { fci_action = "mat_recipe_choice", mk = pc.mk },
        })
        dd.style.maximal_width = 230
      else
        tbl.add({ type = "label", caption = "-", style = "fci_muted_label" })
      end

      if pc.current_recipe then
        tbl.add({
          type = "drop-down",
          items = w_items,
          selected_index = w_map[pc.weight] or 2,
          tags = { fci_action = "prio_weight", recipe_name = pc.current_recipe },
        })
      else
        tbl.add({ type = "label", caption = "-", style = "fci_muted_label" })
      end

      if pc.can_recycle then
        tbl.add({
          type = "checkbox",
          caption = { "fci.prio-recycle-surplus" },
          state = pc.recycling_enabled == true,
          tags = { fci_action = "toggle_surplus_recycle", mk = pc.mk },
        })
      else
        tbl.add({ type = "label", caption = { "fci.prio-allow-surplus" }, style = "fci_muted_label" })
      end
    end
  end

  -- Resource conservation priorities (which raw resources to prefer/avoid spending)
  if #cat.raw_resources_list > 0 then
    local rcard = scroll.add({ type = "frame", style = "fci_card_frame", direction = "vertical" })
    rcard.style.top_margin = 6
    rcard.add({ type = "label", caption = { "fci.prio-resources-title" }, style = "bold_label" })
    local rtbl = rcard.add({ type = "table", column_count = 3, style = "fci_table" })
    rtbl.style.horizontal_spacing = 12
    for _, res in ipairs(cat.raw_resources_list) do
      local cell = rtbl.add({ type = "flow", direction = "horizontal" })
      cell.style.vertical_align = "center"
      cell.style.horizontal_spacing = 5
      cell.add({ type = "sprite", sprite = safe_sprite("entity/" .. res.name) })
      local rl = cell.add({ type = "label", caption = res.proto.localised_name })
      rl.style.width = 140
      local cur_w = (plan.resource_priorities and plan.resource_priorities[res.name]) or "normal"
      local rdd = cell.add({
        type = "drop-down",
        items = w_items,
        selected_index = w_map[cur_w] or 2,
        tags = { fci_action = "prio_resource_weight", resource_name = res.name },
      })
      rdd.style.width = 110
    end
  end
end

-- Las categorias de receta casi nunca traen traduccion: nombre legible de respaldo.
local CATEGORY_NAMES = {
  ["crafting"] = "Fabricación",
  ["advanced-crafting"] = "Fabricación avanzada",
  ["basic-crafting"] = "Fabricación básica",
  ["crafting-with-fluid"] = "Fabricación con fluidos",
  ["smelting"] = "Fundición",
  ["chemistry"] = "Química",
  ["oil-processing"] = "Refinería de petróleo",
  ["centrifuging"] = "Centrifugado",
  ["rocket-building"] = "Silo de cohetes",
  ["recycling"] = "Reciclaje",
  ["recycling-or-hand-crafting"] = "Reciclaje / a mano",
  ["electronics"] = "Electrónica",
  ["electronics-with-fluid"] = "Electrónica con fluidos",
  ["electromagnetics"] = "Electromagnetismo",
  ["metallurgy"] = "Metalurgia",
  ["pressing"] = "Prensado",
  ["organic"] = "Orgánico",
  ["cryogenics"] = "Criogenia",
  ["captive-spawner-process"] = "Nido cautivo",
}

local function build_recipes_tab(tab_pane, result, ps, plan)
  local tab = tab_pane.add({ type = "tab", caption = { "fci.tab-recipes" } })
  local container = tab_pane.add({ type = "flow", direction = "vertical" })
  container.style.vertical_spacing = 8
  tab_pane.add_tab(tab, container)

  local ctx = result.ctx

  local info_frame = container.add({ type = "frame", style = "fci_subheader_frame", direction = "horizontal" })
  info_frame.add({
    type = "label",
    caption = { "", "Superficie: ", ctx.surface_label },
    style = "bold_label",
  })
  info_frame.add({
    type = "label",
    caption = "Recetas desbloqueadas: " .. ctx.unlocked_recipe_count .. " / " .. ctx.total_recipe_count,
  })
  info_frame.add({
    type = "label",
    caption = "Productividad minería: +" .. fmt_num(ctx.mining_prod * 100, 0) .. "%",
  })
  info_frame.add({
    type = "label",
    caption = "Calidad máx.: " .. ctx.max_quality,
  })

  local search_row = container.add({ type = "flow", direction = "horizontal" })
  search_row.style.vertical_align = "center"
  search_row.style.horizontal_spacing = 8
  search_row.add({ type = "label", caption = { "fci.search-recipe" } })
  local search_tf = search_row.add({
    type = "textfield",
    name = "fci_recipe_search_box",
    text = ps.recipe_search or "",
    tags = { fci_action = "recipe_search" },
  })
  search_tf.style.width = 210

  search_row.add({
    type = "checkbox",
    caption = { "fci.filter-show-unavail" },
    state = ps.show_unavailable_recipes == true,
    tags = { fci_action = "toggle_show_unavail_recipes" },
  })
  search_row.add({
    type = "checkbox",
    caption = { "fci.filter-only-changed" },
    state = ps.only_changed_recipes == true,
    tags = { fci_action = "toggle_only_changed_recipes" },
  })
  search_row.add({
    type = "button",
    caption = { "fci.recipes-reset-changes" },
    style = "fci_tiny_button",
    tags = { fci_action = "reset_recipe_changes" },
  })

  local scroll = container.add({
    type = "scroll-pane",
    name = "fci_recipes_scroll",
    horizontal_scroll_policy = "auto",
    vertical_scroll_policy = "auto",
  })
  scroll.style.maximal_height = 380
  scroll.style.horizontally_stretchable = true

  gui.populate_recipes_list(scroll, ctx, ps, plan)
end

function gui.populate_recipes_list(scroll, ctx, ps, plan)
  scroll.clear()
  local focus = take_focus(scroll, "rc:")
  local focus_el = nil
  local cat = ctx.catalog
  local raw_q = ps.recipe_search or ""
  local show_unavail = ps.show_unavailable_recipes == true
  local only_changed = ps.only_changed_recipes == true
  local pidx = scroll.player_index

  local grouped = {}
  local cat_names = {}
  local recy_list = {}
  local shown = 0
  local limit = (raw_q ~= "" or only_changed) and 160 or 90

  for _, rname in ipairs(cat.recipe_names_sorted) do
    local rec = cat.recipes[rname]
    local unlocked = context.is_recipe_unlocked(ctx, rname)
    local is_disabled = plan.disabled_recipes[rname] == true
    local has_ov = (plan.recipe_overrides and plan.recipe_overrides["recipe:" .. rname] ~= nil)
      or (plan.recipe_priorities and plan.recipe_priorities[rname] ~= nil)
    local is_changed = is_disabled or has_ov

    local ok_unavail = show_unavail or unlocked
    local ok_changed = (not only_changed) or is_changed
    if ok_unavail and ok_changed and translations.matches_recipe(pidx, rname, raw_q) then
      if rec.is_recycling then
        recy_list[#recy_list + 1] = rec
      elseif shown < limit then
        local mach = context.choose_machine(ctx, rec, nil, nil)
        if mach then
          local ccat = (rec.categories and rec.categories[1]) or "crafting"
          if not grouped[ccat] then
            grouped[ccat] = {}
            cat_names[#cat_names + 1] = ccat
          end
          grouped[ccat][#grouped[ccat] + 1] = { rec = rec, unlocked = unlocked, is_disabled = is_disabled, mach = mach }
          shown = shown + 1
        end
      end
    end
  end
  table.sort(cat_names)

  for _, ccat in ipairs(cat_names) do
    local card = scroll.add({ type = "frame", style = "fci_card_frame", direction = "vertical" })
    local cp = prototypes.recipe_category and prototypes.recipe_category[ccat]
    local cat_fallback = CATEGORY_NAMES[ccat] or (string.gsub(ccat, "-", " "))
    card.add({
      type = "label",
      caption = cp and { "?", cp.localised_name, cat_fallback } or cat_fallback,
      style = "bold_label",
    })

    local tbl = card.add({ type = "table", column_count = 4, style = "fci_table" })
    tbl.add({ type = "label", caption = "Activa", style = "bold_label" })
    tbl.add({ type = "label", caption = "Receta", style = "bold_label" })
    tbl.add({ type = "label", caption = "Estado Tech", style = "bold_label" })
    tbl.add({ type = "label", caption = "Máquina Auto", style = "bold_label" })

    for _, row_info in ipairs(grouped[ccat]) do
      local rec = row_info.rec
      local rcb = tbl.add({
        type = "checkbox",
        state = not row_info.is_disabled,
        tags = { fci_action = "toggle_recipe_disabled", recipe_name = rec.name },
      })
      if focus == "rc:" .. rec.name then focus_el = rcb end
      local rflow = tbl.add({ type = "flow", direction = "horizontal" })
      rflow.style.vertical_align = "center"
      rflow.style.horizontal_spacing = 4
      rflow.add({ type = "sprite", sprite = safe_sprite("recipe/" .. rec.name) })
      rflow.add({ type = "label", caption = rec.proto.localised_name })
      tbl.add({
        type = "label",
        caption = row_info.unlocked and "Desbloqueada" or "Bloqueada",
        style = row_info.unlocked and "label" or "fci_muted_label",
      })
      local mflow = tbl.add({ type = "flow", direction = "horizontal" })
      mflow.style.vertical_align = "center"
      mflow.style.horizontal_spacing = 4
      mflow.add({ type = "sprite", sprite = safe_sprite("entity/" .. row_info.mach.name) })
      mflow.add({ type = "label", caption = row_info.mach.proto.localised_name })
    end
  end

  -- Collapsible recycling section
  if #recy_list > 0 then
    local recy_card = scroll.add({ type = "frame", style = "fci_card_frame", direction = "vertical" })
    local hdr = recy_card.add({ type = "flow", direction = "horizontal" })
    hdr.style.vertical_align = "center"
    hdr.style.horizontal_spacing = 8
    local is_open = ps.recycling_section_open == true
    hdr.add({
      type = "button",
      caption = (is_open and "▾ " or "▸ ") .. "Reciclaje (" .. #recy_list .. ")",
      style = "fci_tiny_button",
      tags = { fci_action = "toggle_recycling_section" },
    })
    hdr.add({
      type = "button",
      caption = { "fci.recipes-disable-all-recycling" },
      style = "fci_tiny_button",
      tags = { fci_action = "disable_all_recycling" },
    })
    if is_open then
      local rtbl = recy_card.add({ type = "table", column_count = 3, style = "fci_table" })
      local max_r = math.min(50, #recy_list)
      for i = 1, max_r do
        local rrec = recy_list[i]
        local rcb2 = rtbl.add({
          type = "checkbox",
          state = not plan.disabled_recipes[rrec.name],
          tags = { fci_action = "toggle_recipe_disabled", recipe_name = rrec.name },
        })
        if focus == "rc:" .. rrec.name then focus_el = rcb2 end
        local rf2 = rtbl.add({ type = "flow", direction = "horizontal" })
        rf2.style.vertical_align = "center"
        rf2.style.horizontal_spacing = 4
        rf2.add({ type = "sprite", sprite = safe_sprite("recipe/" .. rrec.name) })
        rf2.add({ type = "label", caption = rrec.proto.localised_name })
        rtbl.add({
          type = "label",
          caption = context.is_recipe_unlocked(ctx, rrec.name) and "Desbloqueada" or "Bloqueada",
          style = "fci_muted_label",
        })
      end
    end
  end
  if focus_el then scroll.scroll_to_element(focus_el, "top-third") end
end

local function build_settings_tab(tab_pane, result, plan)
  local tab = tab_pane.add({ type = "tab", caption = { "fci.tab-settings" } })
  local scroll = tab_pane.add({
    type = "scroll-pane",
    horizontal_scroll_policy = "auto",
    vertical_scroll_policy = "auto",
  })
  scroll.style.maximal_height = 450
  tab_pane.add_tab(tab, scroll)
  local focus = take_focus(scroll, "mb:")
  local focus_el = nil

  local ctx = result.ctx
  local cat = ctx.catalog

  local flow = scroll.add({ type = "flow", direction = "vertical" })
  flow.style.vertical_spacing = 8

  flow.add({
    type = "checkbox",
    caption = { "fci.auto-tech-label" },
    state = plan.auto_tech ~= false,
    tags = { fci_action = "setting_auto_tech" },
  })
  flow.add({
    type = "checkbox",
    caption = { "fci.prefer-electric-label" },
    state = plan.prefer_electric ~= false,
    tags = { fci_action = "setting_prefer_electric" },
  })

  local grid = flow.add({ type = "table", column_count = 2 })
  grid.style.horizontal_spacing = 16
  grid.style.vertical_spacing = 8

  -- Availability mode ("Investigado" / "Manual")
  grid.add({ type = "label", caption = { "fci.avail-label" } })
  local av_map = { researched = 1, manual = 2 }
  local av_flow = grid.add({ type = "flow", direction = "horizontal" })
  av_flow.style.horizontal_spacing = 8
  av_flow.style.vertical_align = "center"
  av_flow.add({
    type = "drop-down",
    items = { { "fci.avail-researched" }, { "fci.avail-manual" } },
    selected_index = av_map[plan.availability_mode] or 1,
    tags = { fci_action = "setting_availability_mode" },
  })

  -- Rate unit
  grid.add({ type = "label", caption = { "fci.rate-unit-label" } })
  local ru_map = { s = 1, m = 2, h = 3 }
  grid.add({
    type = "drop-down",
    items = { "ítems/segundo", "ítems/minuto", "ítems/hora" },
    selected_index = ru_map[plan.rate_unit] or 2,
    tags = { fci_action = "setting_rate_unit" },
  })

  -- Surface / Planet
  grid.add({ type = "label", caption = { "fci.surface-mode-label" } })
  local surf_items = { { "fci.surface-current" }, { "fci.surface-any" } }
  local surf_keys = { "current", "any" }
  local surf_idx = (plan.surface_mode == "any" and 2) or 1
  for _, p in ipairs(cat.planets) do
    surf_keys[#surf_keys + 1] = p.name
    surf_items[#surf_items + 1] = p.localised_name
    if plan.surface_mode == p.name then
      surf_idx = #surf_keys
    end
  end
  grid.add({
    type = "drop-down",
    items = surf_items,
    selected_index = surf_idx,
    tags = { fci_action = "setting_surface_mode", keys = surf_keys },
  })

  -- Belt override
  grid.add({ type = "label", caption = { "fci.belt-label" } })
  local belt_items = { "Auto (mejor disponible)" }
  local belt_keys = { "" }
  local belt_idx = 1
  for _, b in ipairs(cat.belts) do
    belt_keys[#belt_keys + 1] = b.name
    belt_items[#belt_items + 1] = b.proto.localised_name
    if plan.belt_override == b.name then
      belt_idx = #belt_keys
    end
  end
  grid.add({
    type = "drop-down",
    items = belt_items,
    selected_index = belt_idx,
    tags = { fci_action = "setting_belt", keys = belt_keys },
  })

  -- Belt stack override
  grid.add({ type = "label", caption = { "fci.belt-stack-label" } })
  local stack_items = { "Auto (bonus actual)", "x1", "x2", "x3", "x4" }
  local stack_idx = 1
  if plan.belt_stack_override then
    stack_idx = math.min(5, math.max(2, plan.belt_stack_override + 1))
  end
  grid.add({
    type = "drop-down",
    items = stack_items,
    selected_index = stack_idx,
    tags = { fci_action = "setting_belt_stack" },
  })

  -- Chemical fuel override
  local chem_fuels = cat.fuels_by_cat["chemical"] or {}
  if #chem_fuels > 0 then
    grid.add({ type = "label", caption = { "fci.fuel-label" } })
    local fuel_items = { { "fci.fuel-auto" } }
    local fuel_keys = { "" }
    local fuel_idx = 1
    for _, f in ipairs(chem_fuels) do
      fuel_keys[#fuel_keys + 1] = f.name
      fuel_items[#fuel_items + 1] = f.proto.localised_name
      if plan.fuel_override == f.name then
        fuel_idx = #fuel_keys
      end
    end
    grid.add({
      type = "drop-down",
      items = fuel_items,
      selected_index = fuel_idx,
      tags = { fci_action = "setting_fuel", keys = fuel_keys },
    })
  end

  -- Separate default qualities: machine, module, beacon
  if #ctx.unlocked_qualities > 1 then
    local q_items, q_keys = {}, {}
    for _, q in ipairs(ctx.unlocked_qualities) do
      q_keys[#q_keys + 1] = q.name
      q_items[#q_items + 1] = q.proto and q.proto.localised_name or q.name
    end
    local function add_q_dd(label_loc, cur_val, action_tag)
      local q_idx = 1
      for idx, qn in ipairs(q_keys) do
        if qn == cur_val then q_idx = idx break end
      end
      grid.add({ type = "label", caption = label_loc })
      grid.add({
        type = "drop-down",
        items = q_items,
        selected_index = q_idx,
        tags = { fci_action = action_tag, keys = q_keys },
      })
    end
    add_q_dd({ "fci.qual-machine-label" }, plan.default_machine_quality, "setting_default_quality")
    add_q_dd({ "fci.qual-module-label" }, plan.default_module_quality, "setting_default_module_quality")
    add_q_dd({ "fci.qual-beacon-label" }, plan.default_beacon_quality, "setting_default_beacon_quality")
  end

  -- Default module & beacons
  local mod_filter = { { filter = "type", type = "module" } }
  grid.add({ type = "label", caption = { "fci.default-module-label" } })
  local dm_btn = grid.add({
    type = "choose-elem-button",
    elem_type = "item",
    elem_filters = mod_filter,
    style = "fci_small_slot_button",
    tags = { fci_action = "setting_default_module" },
  })
  if plan.default_module and prototypes.item[plan.default_module] then
    dm_btn.elem_value = plan.default_module
  end

  grid.add({ type = "label", caption = { "fci.default-beacon-label" } })
  local db_flow = grid.add({ type = "flow", direction = "horizontal" })
  db_flow.style.vertical_align = "center"
  db_flow.style.horizontal_spacing = 6
  local db_tf = db_flow.add({
    type = "textfield",
    text = tostring(plan.default_beacon_count or 0),
    numeric = true,
    allow_decimal = false,
    tags = { fci_action = "setting_default_beacon_count" },
  })
  db_tf.style.width = 48
  db_tf.style.horizontal_align = "right"
  local db_btn = db_flow.add({
    type = "choose-elem-button",
    elem_type = "item",
    elem_filters = mod_filter,
    style = "fci_small_slot_button",
    tags = { fci_action = "setting_default_beacon_module" },
  })
  if plan.default_beacon_module and prototypes.item[plan.default_beacon_module] then
    db_btn.elem_value = plan.default_beacon_module
  end

  -- Global infinite resource yield %
  grid.add({ type = "label", caption = { "fci.yield-label" } })
  local y_tf = grid.add({
    type = "textfield",
    text = tostring(plan.infinite_yield_percent or 100),
    numeric = true,
    allow_decimal = false,
    tags = { fci_action = "setting_infinite_yield" },
  })
  y_tf.style.width = 68
  y_tf.style.horizontal_align = "right"

  -- Per-resource infinite yields
  if #cat.infinite_resources > 0 then
    local ycard = flow.add({ type = "frame", style = "fci_card_frame", direction = "vertical" })
    ycard.add({ type = "label", caption = { "fci.yield-per-res-title" }, style = "bold_label" })
    local ytbl = ycard.add({ type = "table", column_count = 3, style = "fci_table" })
    ytbl.style.horizontal_spacing = 14
    for _, res in ipairs(cat.infinite_resources) do
      local ycell = ytbl.add({ type = "flow", direction = "horizontal" })
      ycell.style.vertical_align = "center"
      ycell.style.horizontal_spacing = 4
      ycell.add({ type = "sprite", sprite = safe_sprite("entity/" .. res.name) })
      ycell.add({ type = "label", caption = res.proto.localised_name })
      local cur_y = plan.resource_yields and plan.resource_yields[res.name]
      local rtf = ycell.add({
        type = "textfield",
        text = cur_y and tostring(cur_y) or "",
        numeric = true,
        allow_decimal = false,
        tags = { fci_action = "setting_resource_yield", resource_name = res.name },
      })
      rtf.style.width = 56
      rtf.style.horizontal_align = "right"
    end
  end

  -- Productivity research overrides (Mining + Recipe bonuses, Auto by default)
  local pcard = flow.add({ type = "frame", style = "fci_card_frame", direction = "vertical" })
  pcard.add({ type = "label", caption = { "fci.prod-research-title" }, style = "bold_label" })
  local ptbl = pcard.add({ type = "table", column_count = 3, style = "fci_table" })
  ptbl.style.horizontal_spacing = 12
  ptbl.add({ type = "label", caption = { "fci.prod-mining-label" } })
  ptbl.add({
    type = "label",
    caption = { "fci.prod-auto", fmt_num(ctx.detected_mining_prod * 100, 0) },
    style = "fci_muted_label",
  })
  local mpf = ptbl.add({
    type = "textfield",
    text = plan.mining_prod_override and tostring(plan.mining_prod_override) or "",
    numeric = true,
    allow_decimal = false,
    tags = { fci_action = "setting_mining_prod" },
  })
  mpf.style.width = 64
  mpf.style.horizontal_align = "right"

  for _, rname in ipairs(cat.recipe_names_sorted) do
    local fr = ctx.force.recipes[rname]
    local has_ov = plan.recipe_prod_overrides and plan.recipe_prod_overrides[rname] ~= nil
    if fr and ((fr.productivity_bonus or 0) > 0 or has_ov) then
      local rec = cat.recipes[rname]
      if rec then
        local rflow = ptbl.add({ type = "flow", direction = "horizontal" })
        rflow.style.vertical_align = "center"
        rflow.style.horizontal_spacing = 4
        rflow.add({ type = "sprite", sprite = safe_sprite("recipe/" .. rname) })
        rflow.add({ type = "label", caption = rec.proto.localised_name })
        ptbl.add({
          type = "label",
          caption = { "fci.prod-auto", fmt_num((fr.productivity_bonus or 0) * 100, 0) },
          style = "fci_muted_label",
        })
        local rpf = ptbl.add({
          type = "textfield",
          text = has_ov and tostring(plan.recipe_prod_overrides[rname]) or "",
          numeric = true,
          allow_decimal = false,
          tags = { fci_action = "setting_recipe_prod", recipe_name = rname },
        })
        rpf.style.width = 64
        rpf.style.horizontal_align = "right"
      end
    end
  end

  -- Manual buildings grid (only when Manual mode is selected)
  if plan.availability_mode == "manual" and #cat.building_groups > 0 then
    local mcard = flow.add({ type = "frame", style = "fci_card_frame", direction = "vertical" })
    mcard.add({ type = "label", caption = { "fci.avail-manual-title" }, style = "bold_label" })
    for _, grp in ipairs(cat.building_groups) do
      mcard.add({ type = "label", caption = grp.title, style = "fci_muted_label" })
      local gtbl = mcard.add({ type = "table", column_count = 4, style = "fci_table" })
      gtbl.style.horizontal_spacing = 10
      for _, ent in ipairs(grp.items) do
        local eflow = gtbl.add({ type = "flow", direction = "horizontal" })
        eflow.style.vertical_align = "center"
        eflow.style.horizontal_spacing = 4
        local mcb = eflow.add({
          type = "checkbox",
          state = plan.manual_buildings and plan.manual_buildings[ent.name] == true,
          tags = { fci_action = "toggle_manual_building", entity_name = ent.name },
        })
        if focus == "mb:" .. ent.name then focus_el = mcb end
        eflow.add({ type = "sprite", sprite = safe_sprite("entity/" .. ent.name) })
        eflow.add({ type = "label", caption = ent.proto.localised_name })
      end
    end
  end

  local btn_row = flow.add({ type = "flow", direction = "horizontal" })
  btn_row.style.top_margin = 8
  btn_row.add({
    type = "button",
    caption = { "fci.reset-plan" },
    tags = { fci_action = "reset_overrides" },
  })
  if focus_el then scroll.scroll_to_element(focus_el, "top-third") end
end

function gui.open_share_dialog(player)
  local ps = state.get_player(player.index)
  local plan = state.get_active_plan(ps)
  if player.gui.screen.fci_share_dialog then
    player.gui.screen.fci_share_dialog.destroy()
  end

  local dlg = player.gui.screen.add({
    type = "frame",
    name = "fci_share_dialog",
    direction = "vertical",
  })
  dlg.style.width = 640
  dlg.auto_center = true
  player.opened = dlg

  local titlebar = dlg.add({ type = "flow", direction = "horizontal" })
  titlebar.drag_target = dlg
  titlebar.style.vertical_align = "center"
  titlebar.add({ type = "label", caption = { "fci.plan-share" }, style = "frame_title", ignored_by_interaction = true })
  local drag = titlebar.add({ type = "empty-widget", style = "draggable_space_header" })
  drag.style.horizontally_stretchable = true
  drag.style.height = 24
  drag.drag_target = dlg
  titlebar.add({
    type = "sprite-button",
    sprite = safe_sprite("utility/close"),
    style = "frame_action_button",
    tags = { fci_action = "close_share" },
  })

  local inner = dlg.add({ type = "frame", style = "fci_content_frame", direction = "vertical" })

  inner.add({ type = "label", caption = { "fci.plan-export-title" }, style = "bold_label" })
  local code = state.export_plan_string(plan) or ""
  local exp_box = inner.add({
    type = "text-box",
    name = "fci_export_box",
    text = code,
  })
  exp_box.read_only = true
  exp_box.word_wrap = true
  exp_box.style.width = 600
  exp_box.style.height = 96

  inner.add({ type = "label", caption = { "fci.plan-import-title" }, style = "bold_label" })
  local imp_box = inner.add({
    type = "text-box",
    name = "fci_import_box",
    text = "",
  })
  imp_box.word_wrap = true
  imp_box.style.width = 600
  imp_box.style.height = 96

  local foot = inner.add({ type = "flow", name = "fci_import_foot", direction = "horizontal" })
  foot.style.vertical_align = "center"
  foot.style.horizontal_spacing = 10
  foot.add({
    type = "button",
    caption = { "fci.plan-import" },
    style = "fci_plan_button_active",
    tags = { fci_action = "import_plan_submit" },
  })
  foot.add({
    type = "label",
    name = "fci_import_status",
    caption = { "fci.plan-import-hint" },
    style = "fci_muted_label",
  })
end

function gui.close_share_dialog(player, keep_main)
  local dlg = player.gui.screen.fci_share_dialog
  if not (dlg and dlg.valid) then
    return -- nada que cerrar: no tocar player.opened (reasignarlo lanza on_gui_closed)
  end
  local was_opened = (player.opened == dlg)
  dlg.destroy()
  if keep_main ~= false then
    local win = player.gui.screen.fci_window
    if win and win.valid and (was_opened or player.opened == nil) then
      player.opened = win
    end
  end
end

function gui.update_camera_transform(player)
  local win = player.gui.screen.fci_window
  if not (win and win.valid) then
    return
  end
  local ps = state.get_player(player.index)
  local tp = win.fci_body and win.fci_body.fci_tabs_holder and win.fci_body.fci_tabs_holder.fci_tabbed_pane
  if not (tp and tp.tabs[2] and tp.tabs[2].content) then
    return
  end
  local content = tp.tabs[2].content
  local split = content.children[#content.children]
  local cam_frame = split and split.fci_viz_camera_frame
  local cam = cam_frame and cam_frame.fci_viz_camera
  if cam and cam.valid then
    if ps.viz_pos then cam.position = ps.viz_pos end
    if ps.viz_zoom then cam.zoom = ps.viz_zoom end
  end
end

function gui.refresh_results(player)
  local win = player.gui.screen.fci_window
  if not win or not win.valid then
    return
  end
  local ps = state.get_player(player.index)
  local plan = state.get_active_plan(ps)
  local result = solver.solve(player, plan)

  local summary_holder = win.fci_body.fci_summary_holder
  local tabs_holder = win.fci_body.fci_tabs_holder

  build_summary_bar(summary_holder, result, plan)

  local saved_tab = ps.active_tab or 1
  tabs_holder.clear()
  local tp = tabs_holder.add({
    type = "tabbed-pane",
    name = "fci_tabbed_pane",
    tags = { fci_action = "tab_changed" },
  })
  tp.style.horizontally_stretchable = true

  build_factory_tab(tp, player, result, plan)
  build_visualize_tab(tp, player, result, ps, plan)
  build_priorities_tab(tp, player, result, plan)
  build_recipes_tab(tp, result, ps, plan)
  build_settings_tab(tp, result, plan)

  tp.selected_tab_index = math.min(saved_tab, #tp.tabs)
end

function gui.rebuild_all(player)
  local win = player.gui.screen.fci_window
  if not win or not win.valid then
    return
  end
  local ps = state.get_player(player.index)
  local plan = state.get_active_plan(ps)
  local ctx = context.build(player, plan)
  build_plans_bar(win.fci_body.fci_plans_holder, ps)
  build_targets_bar(win.fci_body.fci_targets_holder, plan, ctx)
  gui.refresh_results(player)
end

function gui.open(player)
  local ps = state.get_player(player.index)
  ps.visible = true

  local cat = catalog.get()
  translations.request_for_player(player, cat, false)

  if player.gui.screen.fci_window then
    player.gui.screen.fci_window.destroy()
  end

  local win = player.gui.screen.add({
    type = "frame",
    name = "fci_window",
    direction = "vertical",
    style = "fci_main_frame",
  })
  win.style.width = 1240
  win.auto_center = true
  player.opened = win

  local titlebar = win.add({ type = "flow", direction = "horizontal" })
  titlebar.drag_target = win
  titlebar.style.horizontal_spacing = 8
  titlebar.style.vertical_align = "center"

  local icon = titlebar.add({ type = "sprite", sprite = safe_sprite("fci-calc-icon") })
  icon.style.width = 24
  icon.style.height = 24
  icon.style.stretch_image_to_widget_size = true
  icon.ignored_by_interaction = true

  local title = titlebar.add({
    type = "label",
    caption = { "fci.window-title" },
    style = "frame_title",
    ignored_by_interaction = true,
  })
  title.style.right_margin = 4

  local drag = titlebar.add({
    type = "empty-widget",
    style = "draggable_space_header",
  })
  drag.style.horizontally_stretchable = true
  drag.style.height = 24
  drag.drag_target = win

  titlebar.add({
    type = "sprite-button",
    sprite = safe_sprite("utility/refresh"),
    style = "frame_action_button",
    tooltip = { "fci.refresh" },
    tags = { fci_action = "refresh" },
  })
  titlebar.add({
    type = "sprite-button",
    sprite = safe_sprite("utility/close"),
    style = "frame_action_button",
    tooltip = { "fci.close" },
    tags = { fci_action = "close" },
  })

  local body = win.add({
    type = "frame",
    name = "fci_body",
    direction = "vertical",
    style = "fci_content_frame",
  })

  body.add({
    type = "frame",
    name = "fci_plans_holder",
    direction = "horizontal",
    style = "fci_subheader_frame",
  })
  body.add({
    type = "frame",
    name = "fci_targets_holder",
    direction = "vertical",
    style = "fci_subheader_frame",
  })
  body.add({
    type = "frame",
    name = "fci_summary_holder",
    direction = "horizontal",
    style = "fci_subheader_frame",
  })
  body.add({
    type = "flow",
    name = "fci_tabs_holder",
    direction = "vertical",
  })

  gui.rebuild_all(player)
end

-- Guardia de reentrada: cambiar player.opened dentro de on_gui_closed vuelve a lanzar
-- on_gui_closed para la misma ventana (stack overflow con Escape en 2.1).
local closing = {}

function gui.close(player)
  local pidx = player.index
  if closing[pidx] then
    return
  end
  closing[pidx] = true
  local ok, err = pcall(function()
    gui.close_share_dialog(player, false)
    visualizer.clear_player(pidx)
    local ps = state.get_player(pidx)
    ps.visible = false
    ps.viz_hovered = false
    local win = player.gui.screen.fci_window
    if win and win.valid then
      -- destruir directamente: el juego limpia player.opened sin relanzar el evento
      win.destroy()
    end
  end)
  closing[pidx] = nil
  if not ok then
    error(err, 0)
  end
end

function gui.toggle(player)
  local win = player.gui.screen.fci_window
  if win and win.valid then
    gui.close(player)
  else
    gui.open(player)
  end
end

return gui
