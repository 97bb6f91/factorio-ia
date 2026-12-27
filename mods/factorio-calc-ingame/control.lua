-- Derivado de factorio-calculator (Kirk McDonald, anthfgreco). Apache 2.0. Archivo modificado: ver NOTICE y CAMBIOS.md.
local catalog = require("scripts.catalog")
local context = require("scripts.context")
local solver = require("scripts.solver")
local state = require("scripts.state")
local translations = require("scripts.translations")
local visualizer = require("scripts.visualizer")
local gui = require("scripts.gui")

local function init_all_players()
  state.ensure_storage()
  translations.ensure_storage()
  storage.owned_cache = nil -- restos de v0.3.0 (modo inventario retirado)
  visualizer.ensure_surface()
  for _, player in pairs(game.players) do
    gui.ensure_top_button(player)
  end
end

script.on_init(function()
  catalog.reset()
  init_all_players()
end)

script.on_configuration_changed(function()
  catalog.reset()
  translations.reset_all()
  init_all_players()
  for _, player in pairs(game.players) do
    local win = player.gui.screen.fci_window
    if win and win.valid then
      translations.request_for_player(player, catalog.get(), true)
      gui.rebuild_all(player)
    end
  end
end)

script.on_event(defines.events.on_force_created, function(event)
  visualizer.hide_for_force(event.force)
end)

script.on_event(defines.events.on_player_created, function(event)
  local player = game.get_player(event.player_index)
  if player then
    gui.ensure_top_button(player)
  end
end)

script.on_event(defines.events.on_player_joined_game, function(event)
  local player = game.get_player(event.player_index)
  if player then
    gui.ensure_top_button(player)
  end
end)

script.on_event(defines.events.on_player_left_game, function(event)
  visualizer.clear_player(event.player_index)
  if storage.players and storage.players[event.player_index] then
    storage.players[event.player_index].viz_hovered = false
  end
end)

script.on_event(defines.events.on_player_removed, function(event)
  visualizer.clear_player(event.player_index)
  if storage.players then
    storage.players[event.player_index] = nil
  end
end)

script.on_event(defines.events.on_research_finished, function(event)
  local force = event.research.force
  for _, player in pairs(force.players) do
    local win = player.gui.screen.fci_window
    if win and win.valid then
      gui.rebuild_all(player)
    end
  end
end)

script.on_event(defines.events.on_player_changed_surface, function(event)
  local player = game.get_player(event.player_index)
  if player then
    local win = player.gui.screen.fci_window
    if win and win.valid then
      gui.rebuild_all(player)
    end
  end
end)

script.on_event(defines.events.on_string_translated, function(event)
  local updated = translations.on_string_translated(event)
  if not updated then
    return
  end
  local player = game.get_player(event.player_index)
  if not player then
    return
  end
  local ps = state.get_player(event.player_index)
  if (ps.recipe_search or "") == "" or ps.active_tab ~= 4 then
    return
  end
  local win = player.gui.screen.fci_window
  if win and win.valid then
    local tp = win.fci_body.fci_tabs_holder.fci_tabbed_pane
    if tp and tp.tabs[4] and tp.tabs[4].content and tp.tabs[4].content.fci_recipes_scroll then
      local plan = state.get_active_plan(ps)
      local ctx = context.build(player, plan)
      gui.populate_recipes_list(tp.tabs[4].content.fci_recipes_scroll, ctx, ps, plan)
    end
  end
end)

local function is_viz_hovered(player, ps)
  if not (player and player.valid and ps and ps.viz_hovered) then
    return false
  end
  local win = player.gui.screen.fci_window
  if not (win and win.valid) then
    return false
  end
  local dlg = player.gui.screen.fci_share_dialog
  if dlg and dlg.valid then
    return false
  end
  if ps.active_tab ~= 2 then
    return false
  end
  return ps.flow_view_mode == "sankey" or ps.flow_view_mode == "graph"
end

local function pan_camera(player, ps, dx, dy)
  local cur = ps.viz_pos or { x = 0, y = 0 }
  local step_scale = 1 / math.max(0.15, ps.viz_zoom or 0.5)
  ps.viz_pos = {
    x = cur.x + dx * step_scale * 0.6,
    y = cur.y + dy * step_scale * 0.6,
  }
  ps.viz_auto_fit = false
  gui.update_camera_transform(player)
end

local function zoom_camera(player, ps, factor)
  ps.viz_zoom = math.min(2.5, math.max(0.06, (ps.viz_zoom or 0.5) * factor))
  ps.viz_auto_fit = false
  gui.update_camera_transform(player)
end

script.on_event(defines.events.on_gui_hover, function(event)
  local el = event.element
  if el and el.valid and el.name == "fci_viz_camera" then
    local ps = state.get_player(event.player_index)
    ps.viz_hovered = true
  end
end)

script.on_event(defines.events.on_gui_leave, function(event)
  local el = event.element
  if el and el.valid and el.name == "fci_viz_camera" then
    local ps = state.get_player(event.player_index)
    ps.viz_hovered = false
  end
end)

script.on_event("fci-viz-zoom-in", function(event)
  local player = game.get_player(event.player_index)
  if not player then return end
  local ps = state.get_player(event.player_index)
  if is_viz_hovered(player, ps) then
    zoom_camera(player, ps, 1.2)
  end
end)

script.on_event("fci-viz-zoom-out", function(event)
  local player = game.get_player(event.player_index)
  if not player then return end
  local ps = state.get_player(event.player_index)
  if is_viz_hovered(player, ps) then
    zoom_camera(player, ps, 1 / 1.2)
  end
end)

script.on_event("fci-viz-pan-up", function(event)
  local player = game.get_player(event.player_index)
  if not player then return end
  local ps = state.get_player(event.player_index)
  if is_viz_hovered(player, ps) then
    pan_camera(player, ps, 0, -6)
  end
end)

script.on_event("fci-viz-pan-down", function(event)
  local player = game.get_player(event.player_index)
  if not player then return end
  local ps = state.get_player(event.player_index)
  if is_viz_hovered(player, ps) then
    pan_camera(player, ps, 0, 6)
  end
end)

script.on_event("fci-viz-pan-left", function(event)
  local player = game.get_player(event.player_index)
  if not player then return end
  local ps = state.get_player(event.player_index)
  if is_viz_hovered(player, ps) then
    pan_camera(player, ps, -8, 0)
  end
end)

script.on_event("fci-viz-pan-right", function(event)
  local player = game.get_player(event.player_index)
  if not player then return end
  local ps = state.get_player(event.player_index)
  if is_viz_hovered(player, ps) then
    pan_camera(player, ps, 8, 0)
  end
end)

script.on_event("fci-toggle-gui", function(event)
  local player = game.get_player(event.player_index)
  if player then
    gui.toggle(player)
  end
end)

script.on_event(defines.events.on_gui_closed, function(event)
  local el = event.element
  if not (el and el.valid) then
    return
  end
  local player = game.get_player(event.player_index)
  if not player then
    return
  end
  if el.name == "fci_share_dialog" then
    gui.close_share_dialog(player)
  elseif el.name == "fci_window" then
    -- Opening the share dialog replaces player.opened, which raises this event
    -- for the main window: keep the window open in that case.
    local dlg = player.gui.screen.fci_share_dialog
    if dlg and dlg.valid then
      return
    end
    gui.close(player)
  end
end)

script.on_event(defines.events.on_gui_selected_tab_changed, function(event)
  local el = event.element
  if not (el and el.valid and el.tags and el.tags.fci_action == "tab_changed") then
    return
  end
  local ps = state.get_player(event.player_index)
  ps.active_tab = el.selected_tab_index or 1
  if (ps.active_tab == 1 or ps.active_tab == 3) and translations.take_dirty(event.player_index) then
    local player = game.get_player(event.player_index)
    if player then
      gui.refresh_results(player)
    end
  end
end)

if defines.events.on_player_locale_changed then
  script.on_event(defines.events.on_player_locale_changed, function(event)
    translations.ensure_storage()
    local pidx = event.player_index
    storage.translations_raw[pidx] = nil
    storage.translation_disp_req[pidx] = nil
    local player = game.get_player(pidx)
    if player then
      translations.request_for_player(player, catalog.get(), true)
      storage.translation_dirty[pidx] = true
    end
  end)
end

-- Cuando llegan nombres traducidos nuevos, rehacer la pestaña visible (Fábrica / Prioridades)
-- para que los desplegables muestren el texto recortado con "…". Se agrupa cada 15 ticks.
script.on_nth_tick(15, function()
  local dirty = storage.translation_dirty
  if not (dirty and next(dirty)) then
    return
  end
  for pidx, _ in pairs(dirty) do
    local player = game.get_player(pidx)
    if not (player and player.valid) then
      dirty[pidx] = nil
    else
      local win = player.gui.screen.fci_window
      local ps = state.get_player(pidx)
      if not (win and win.valid) then
        dirty[pidx] = nil
      elseif ps.active_tab == 1 or ps.active_tab == 3 then
        dirty[pidx] = nil
        gui.refresh_results(player)
      end
    end
  end
end)

script.on_event(defines.events.on_gui_click, function(event)
  local el = event.element
  if not (el and el.valid and el.tags and el.tags.fci_action) then
    return
  end
  local player = game.get_player(event.player_index)
  if not player then
    return
  end
  local ps = state.get_player(event.player_index)
  local plan = state.get_active_plan(ps)
  local action = el.tags.fci_action

  if action == "toggle" then
    gui.toggle(player)
  elseif action == "close" then
    gui.close(player)
  elseif action == "refresh" then
    gui.rebuild_all(player)
  elseif action == "select_plan" then
    state.set_active_plan(ps, el.tags.plan_id)
    ps.viz_auto_fit = true
    gui.rebuild_all(player)
  elseif action == "new_plan" then
    state.create_plan(ps)
    ps.viz_auto_fit = true
    gui.rebuild_all(player)
  elseif action == "duplicate_plan" then
    state.duplicate_plan(ps)
    ps.viz_auto_fit = true
    gui.rebuild_all(player)
  elseif action == "delete_plan" then
    state.delete_plan(ps, el.tags.plan_id)
    ps.viz_auto_fit = true
    gui.rebuild_all(player)
  elseif action == "start_rename_plan" then
    ps.renaming_plan = true
    gui.rebuild_all(player)
  elseif action == "cancel_rename_plan" then
    ps.renaming_plan = false
    gui.rebuild_all(player)
  elseif action == "confirm_rename_plan" then
    local win = player.gui.screen.fci_window
    if win and win.valid then
      local tf = win.fci_body.fci_plans_holder.children[1] and win.fci_body.fci_plans_holder.children[1].fci_rename_plan_tf
      if tf and tf.valid then
        state.rename_plan(ps, plan.id, tf.text)
      end
    end
    ps.renaming_plan = false
    gui.rebuild_all(player)
  elseif action == "open_share" then
    gui.open_share_dialog(player)
  elseif action == "close_share" then
    gui.close_share_dialog(player)
  elseif action == "import_plan_submit" then
    local dlg = player.gui.screen.fci_share_dialog
    if dlg and dlg.valid then
      local inner = dlg.children[2]
      local imp_box = inner and inner.fci_import_box
      local status_lbl = inner and inner.fci_import_foot and inner.fci_import_foot.fci_import_status
      if imp_box and imp_box.valid then
        local imported, err = state.import_plan_string(ps, imp_box.text)
        if imported then
          ps.viz_auto_fit = true
          gui.close_share_dialog(player)
          gui.rebuild_all(player)
        else
          local _ = err
          if status_lbl and status_lbl.valid then
            status_lbl.caption = { "fci.plan-import-err" }
          end
        end
      end
    end
  elseif action == "add_item" then
    state.add_target(plan, "item", "electronic-circuit")
    ps.viz_auto_fit = true
    gui.rebuild_all(player)
  elseif action == "add_fluid" then
    state.add_target(plan, "fluid", "petroleum-gas")
    ps.viz_auto_fit = true
    gui.rebuild_all(player)
  elseif action == "add_row_as_target" then
    local base_mk, q = catalog.split_qmat_key(el.tags.mk or "")
    local kind, name = catalog.split_mat_key(base_mk)
    local rf = (plan.rate_unit == "s" and 1) or (plan.rate_unit == "h" and 3600) or 60
    local rate_disp = (tonumber(el.tags.rate) or 1) * rf
    local rounded = math.max(1, math.floor(rate_disp + 0.5))
    state.add_target(plan, kind, name)
    local added = plan.targets[#plan.targets]
    if added then
      added.value = tostring(rounded)
      added.quality = q or "normal"
    end
    ps.viz_auto_fit = true
    gui.rebuild_all(player)
  elseif action == "clear_targets" then
    state.clear_targets(plan)
    visualizer.clear_player(player.index)
    gui.rebuild_all(player)
  elseif action == "remove_target" then
    state.remove_target(plan, el.tags.target_id)
    ps.viz_auto_fit = true
    gui.rebuild_all(player)
  elseif action == "toggle_ignore" then
    local mk = el.tags.mk
    if plan.ignored_materials[mk] then
      plan.ignored_materials[mk] = nil
    else
      plan.ignored_materials[mk] = true
    end
    gui.refresh_results(player)
  elseif action == "toggle_surplus_recycle" and el.type ~= "checkbox" then
    local mk = el.tags.mk
    if plan.surplus_recycle[mk] then
      plan.surplus_recycle[mk] = nil
    else
      plan.surplus_recycle[mk] = true
    end
    gui.refresh_results(player)
  elseif action == "set_flow_mode" then
    ps.flow_view_mode = el.tags.mode or "sankey"
    ps.viz_auto_fit = true
    gui.refresh_results(player)
  elseif action == "viz_toggle_dir" then
    ps.viz_direction = (ps.viz_direction == "tb") and "lr" or "tb"
    ps.viz_auto_fit = true
    gui.refresh_results(player)
  elseif action == "viz_fit" then
    ps.viz_auto_fit = true
    local info = storage.viz_info and storage.viz_info[player.index]
    if info and info.fit_pos and info.fit_zoom then
      ps.viz_pos = { x = info.fit_pos.x, y = info.fit_pos.y }
      ps.viz_zoom = info.fit_zoom
      ps.viz_auto_fit = false
      gui.update_camera_transform(player)
    else
      gui.refresh_results(player)
    end
  elseif action == "viz_pan" then
    pan_camera(player, ps, el.tags.dx or 0, el.tags.dy or 0)
  elseif action == "viz_toggle_highlight" then
    local k = el.tags.key
    if ps.viz_highlight == k then
      ps.viz_highlight = nil
    else
      ps.viz_highlight = k
    end
    gui.refresh_results(player)
  elseif action == "viz_clear_highlight" then
    ps.viz_highlight = nil
    gui.refresh_results(player)
  elseif action == "toggle_recycling_section" then
    ps.recycling_section_open = not (ps.recycling_section_open == true)
    local win = player.gui.screen.fci_window
    if win and win.valid then
      local tp = win.fci_body.fci_tabs_holder.fci_tabbed_pane
      if tp and tp.tabs[4] and tp.tabs[4].content and tp.tabs[4].content.fci_recipes_scroll then
        gui.populate_recipes_list(tp.tabs[4].content.fci_recipes_scroll, context.build(player, plan), ps, plan)
      end
    end
  elseif action == "disable_all_recycling" then
    local cat = catalog.get()
    for _, rname in ipairs(cat.recipe_names_sorted) do
      if cat.recipes[rname].is_recycling then
        plan.disabled_recipes[rname] = true
      end
    end
    gui.refresh_results(player)
  elseif action == "reset_recipe_changes" then
    plan.disabled_recipes = {}
    plan.recipe_overrides = {}
    plan.recipe_priorities = {}
    gui.refresh_results(player)
  elseif action == "reset_overrides" then
    state.reset_overrides(plan)
    ps.viz_auto_fit = true
    gui.rebuild_all(player)
  end
end)

script.on_event(defines.events.on_gui_elem_changed, function(event)
  local el = event.element
  if not (el and el.valid and el.tags and el.tags.fci_action) then
    return
  end
  local player = game.get_player(event.player_index)
  if not player then
    return
  end
  local ps = state.get_player(event.player_index)
  local plan = state.get_active_plan(ps)
  local action = el.tags.fci_action

  if action == "target_elem" then
    local t = state.find_target(plan, el.tags.target_id)
    if t then
      t.name = el.elem_value or ""
      ps.viz_auto_fit = true
      gui.refresh_results(player)
    end
  elseif action == "row_module" then
    local nk = el.tags.node_key
    local slot = el.tags.slot
    local ov = plan.recipe_overrides[nk]
    if not ov then
      ov = { modules = {} }
      plan.recipe_overrides[nk] = ov
    end
    if not ov.modules then
      ov.modules = {}
    end
    ov.modules[slot] = el.elem_value
    gui.refresh_results(player)
  elseif action == "row_beacon_module" then
    local nk = el.tags.node_key
    local ov = plan.recipe_overrides[nk]
    if not ov then
      ov = {}
      plan.recipe_overrides[nk] = ov
    end
    ov.beacon_module = el.elem_value
    gui.refresh_results(player)
  elseif action == "setting_default_module" then
    plan.default_module = el.elem_value
    gui.refresh_results(player)
  elseif action == "setting_default_beacon_module" then
    plan.default_beacon_module = el.elem_value
    gui.refresh_results(player)
  end
end)

script.on_event(defines.events.on_gui_text_changed, function(event)
  local el = event.element
  if not (el and el.valid and el.tags and el.tags.fci_action) then
    return
  end
  local player = game.get_player(event.player_index)
  if not player then
    return
  end
  local ps = state.get_player(event.player_index)
  local plan = state.get_active_plan(ps)
  local action = el.tags.fci_action

  if action == "target_value" then
    local t = state.find_target(plan, el.tags.target_id)
    if t then
      t.value = el.text
      gui.refresh_results(player)
    end
  elseif action == "row_beacon_count" then
    local nk = el.tags.node_key
    local ov = plan.recipe_overrides[nk]
    if not ov then
      ov = {}
      plan.recipe_overrides[nk] = ov
    end
    ov.beacon_count = tonumber(el.text) or 0
  elseif action == "setting_default_beacon_count" then
    plan.default_beacon_count = tonumber(el.text) or 0
  elseif action == "setting_infinite_yield" then
    plan.infinite_yield_percent = math.max(1, tonumber(el.text) or 100)
  elseif action == "setting_resource_yield" then
    local rname = el.tags.resource_name
    if el.text == "" then
      plan.resource_yields[rname] = nil
    else
      plan.resource_yields[rname] = math.max(1, tonumber(el.text) or 100)
    end
  elseif action == "setting_mining_prod" then
    if el.text == "" then
      plan.mining_prod_override = nil
    else
      plan.mining_prod_override = math.max(0, tonumber(el.text) or 0)
    end
  elseif action == "setting_recipe_prod" then
    local rname = el.tags.recipe_name
    if el.text == "" then
      plan.recipe_prod_overrides[rname] = nil
    else
      plan.recipe_prod_overrides[rname] = math.max(0, tonumber(el.text) or 0)
    end
  elseif action == "recipe_search" then
    ps.recipe_search = el.text or ""
    local win = player.gui.screen.fci_window
    if win and win.valid then
      local tp = win.fci_body.fci_tabs_holder.fci_tabbed_pane
      if tp and tp.tabs[4] and tp.tabs[4].content and tp.tabs[4].content.fci_recipes_scroll then
        local ctx = context.build(player, plan)
        gui.populate_recipes_list(tp.tabs[4].content.fci_recipes_scroll, ctx, ps, plan)
      end
    end
  end
end)

script.on_event(defines.events.on_gui_confirmed, function(event)
  local el = event.element
  if not (el and el.valid and el.tags and el.tags.fci_action) then
    return
  end
  local player = game.get_player(event.player_index)
  if not player then
    return
  end
  local ps = state.get_player(event.player_index)
  local plan = state.get_active_plan(ps)
  local action = el.tags.fci_action

  if action == "rename_plan_text" then
    state.rename_plan(ps, plan.id, el.text)
    ps.renaming_plan = false
    gui.rebuild_all(player)
  elseif action == "row_beacon_count" or action == "setting_default_beacon_count"
    or action == "setting_infinite_yield" or action == "setting_resource_yield"
    or action == "setting_mining_prod" or action == "setting_recipe_prod"
    or action == "target_value"
  then
    gui.rebuild_all(player)
  end
end)

script.on_event(defines.events.on_gui_selection_state_changed, function(event)
  local el = event.element
  if not (el and el.valid and el.tags and el.tags.fci_action) then
    return
  end
  local player = game.get_player(event.player_index)
  if not player then
    return
  end
  local ps = state.get_player(event.player_index)
  local plan = state.get_active_plan(ps)
  local action = el.tags.fci_action
  local idx = el.selected_index

  if action == "target_basis" then
    local t = state.find_target(plan, el.tags.target_id)
    if t then
      local map = { "rate", "machines", "belts" }
      t.basis = map[idx] or "rate"
      gui.refresh_results(player)
    end
  elseif action == "target_quality" then
    local t = state.find_target(plan, el.tags.target_id)
    if t then
      local ctx = context.build(player, plan)
      local q = ctx.unlocked_qualities[idx]
      if q then
        t.quality = q.name
        gui.refresh_results(player)
      end
    end
  elseif action == "row_machine" then
    local nk = el.tags.node_key
    local names = el.tags.names
    if names and names[idx] then
      local ov = plan.recipe_overrides[nk]
      if not ov then
        ov = {}
        plan.recipe_overrides[nk] = ov
      end
      ov.machine = names[idx]
      gui.refresh_results(player)
    end
  elseif action == "row_quality" then
    local nk = el.tags.node_key
    local keys = el.tags.keys
    if keys and keys[idx] then
      local ov = plan.recipe_overrides[nk]
      if not ov then
        ov = {}
        plan.recipe_overrides[nk] = ov
      end
      ov.quality = keys[idx]
      gui.refresh_results(player)
    end
  elseif action == "mat_recipe_choice" then
    local mk = el.tags.mk
    local cat = catalog.get()
    local ctx = context.build(player, plan)
    local alts = cat.producers_by_mat[mk] or {}
    local valid_alts = {}
    for _, aname in ipairs(alts) do
      local ar = cat.recipes[aname]
      if ar and not ar.is_recycling and not plan.disabled_recipes[aname]
        and context.is_recipe_unlocked(ctx, aname) and context.is_recipe_allowed_on_surface(ctx, ar)
      then
        valid_alts[#valid_alts + 1] = ar.name
      end
    end
    if valid_alts[idx] then
      plan.material_recipe_choice[mk] = valid_alts[idx]
      gui.refresh_results(player)
    end
  elseif action == "prio_weight" then
    local rname = el.tags.recipe_name
    local w_map = { "high", "normal", "low" }
    if rname then
      plan.recipe_priorities[rname] = w_map[idx] or "normal"
      gui.refresh_results(player)
    end
  elseif action == "prio_resource_weight" then
    local rname = el.tags.resource_name
    local w_map = { "high", "normal", "low" }
    if rname then
      plan.resource_priorities[rname] = w_map[idx] or "normal"
      gui.refresh_results(player)
    end
  elseif action == "setting_availability_mode" then
    local map = { "researched", "manual" }
    plan.availability_mode = map[idx] or "researched"
    gui.rebuild_all(player)
  elseif action == "setting_rate_unit" then
    local map = { "s", "m", "h" }
    plan.rate_unit = map[idx] or "m"
    gui.rebuild_all(player)
  elseif action == "setting_surface_mode" then
    local keys = el.tags.keys
    if keys and keys[idx] then
      plan.surface_mode = keys[idx]
      gui.rebuild_all(player)
    end
  elseif action == "setting_belt" then
    local keys = el.tags.keys
    if keys and keys[idx] ~= nil then
      plan.belt_override = (keys[idx] ~= "") and keys[idx] or nil
      gui.rebuild_all(player)
    end
  elseif action == "setting_belt_stack" then
    if idx == 1 then
      plan.belt_stack_override = nil
    else
      plan.belt_stack_override = idx - 1
    end
    gui.rebuild_all(player)
  elseif action == "setting_fuel" then
    local keys = el.tags.keys
    if keys and keys[idx] ~= nil then
      plan.fuel_override = (keys[idx] ~= "") and keys[idx] or nil
      gui.rebuild_all(player)
    end
  elseif action == "setting_default_quality" then
    local keys = el.tags.keys
    if keys and keys[idx] then
      plan.default_machine_quality = keys[idx]
      gui.refresh_results(player)
    end
  elseif action == "setting_default_module_quality" then
    local keys = el.tags.keys
    if keys and keys[idx] then
      plan.default_module_quality = keys[idx]
      gui.refresh_results(player)
    end
  elseif action == "setting_default_beacon_quality" then
    local keys = el.tags.keys
    if keys and keys[idx] then
      plan.default_beacon_quality = keys[idx]
      gui.refresh_results(player)
    end
  end
end)

script.on_event(defines.events.on_gui_checked_state_changed, function(event)
  local el = event.element
  if not (el and el.valid and el.tags and el.tags.fci_action) then
    return
  end
  local player = game.get_player(event.player_index)
  if not player then
    return
  end
  local ps = state.get_player(event.player_index)
  local plan = state.get_active_plan(ps)
  local action = el.tags.fci_action

  if action == "setting_auto_tech" then
    plan.auto_tech = el.state
    gui.rebuild_all(player)
  elseif action == "setting_prefer_electric" then
    plan.prefer_electric = el.state
    gui.rebuild_all(player)
  elseif action == "toggle_manual_building" then
    local ename = el.tags.entity_name
    gui.scroll_focus[player.index] = "mb:" .. ename
    if el.state then
      plan.manual_buildings[ename] = true
    else
      plan.manual_buildings[ename] = nil
    end
    gui.refresh_results(player)
  elseif action == "toggle_recipe_disabled" then
    local rname = el.tags.recipe_name
    gui.scroll_focus[player.index] = "rc:" .. rname
    if el.state then
      plan.disabled_recipes[rname] = nil
    else
      plan.disabled_recipes[rname] = true
    end
    gui.refresh_results(player)
  elseif action == "toggle_show_unavail_recipes" then
    ps.show_unavailable_recipes = el.state
    local win = player.gui.screen.fci_window
    if win and win.valid then
      local tp = win.fci_body.fci_tabs_holder.fci_tabbed_pane
      if tp and tp.tabs[4] and tp.tabs[4].content and tp.tabs[4].content.fci_recipes_scroll then
        local ctx = context.build(player, plan)
        gui.populate_recipes_list(tp.tabs[4].content.fci_recipes_scroll, ctx, ps, plan)
      end
    end
  elseif action == "toggle_only_changed_recipes" then
    ps.only_changed_recipes = el.state
    local win = player.gui.screen.fci_window
    if win and win.valid then
      local tp = win.fci_body.fci_tabs_holder.fci_tabbed_pane
      if tp and tp.tabs[4] and tp.tabs[4].content and tp.tabs[4].content.fci_recipes_scroll then
        local ctx = context.build(player, plan)
        gui.populate_recipes_list(tp.tabs[4].content.fci_recipes_scroll, ctx, ps, plan)
      end
    end
  elseif action == "toggle_surplus_recycle" then
    local mk = el.tags.mk
    if el.state then
      plan.surplus_recycle[mk] = true
    else
      plan.surplus_recycle[mk] = nil
    end
    gui.refresh_results(player)
  end
end)
