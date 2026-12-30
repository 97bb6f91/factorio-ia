-- Derived from factorio-calculator (Kirk McDonald, anthfgreco). Apache 2.0. Modified file: see NOTICE and CHANGES.md.
data:extend({
  {
    type = "sprite",
    name = "fci-calc-icon",
    filename = "__factorio-calc-ingame__/graphics/calc-icon.png",
    priority = "extra-high-no-scale",
    width = 64,
    height = 64,
    flags = { "gui-icon" }
  },
  {
    type = "custom-input",
    name = "fci-toggle-gui",
    key_sequence = "SHIFT + C",
    consuming = "none"
  },
  -- Linked camera controls for the visualizer (wheel zoom + WASD pan while hovered)
  {
    type = "custom-input",
    name = "fci-viz-zoom-in",
    key_sequence = "",
    linked_game_control = "zoom-in",
    consuming = "none"
  },
  {
    type = "custom-input",
    name = "fci-viz-zoom-out",
    key_sequence = "",
    linked_game_control = "zoom-out",
    consuming = "none"
  },
  {
    type = "custom-input",
    name = "fci-viz-pan-up",
    key_sequence = "UP",
    consuming = "none"
  },
  {
    type = "custom-input",
    name = "fci-viz-pan-down",
    key_sequence = "DOWN",
    consuming = "none"
  },
  {
    type = "custom-input",
    name = "fci-viz-pan-left",
    key_sequence = "LEFT",
    consuming = "none"
  },
  {
    type = "custom-input",
    name = "fci-viz-pan-right",
    key_sequence = "RIGHT",
    consuming = "none"
  }
})

local styles = data.raw["gui-style"]["default"]

styles["fci_main_frame"] = {
  type = "frame_style",
  parent = "frame",
  maximal_height = 880
}

styles["fci_content_frame"] = {
  type = "frame_style",
  parent = "inside_shallow_frame_with_padding",
  top_padding = 8,
  bottom_padding = 8,
  left_padding = 8,
  right_padding = 8
}

styles["fci_subheader_frame"] = {
  type = "frame_style",
  parent = "subheader_frame",
  horizontally_stretchable = "on",
  left_padding = 8,
  right_padding = 8,
  top_padding = 4,
  bottom_padding = 4
}

styles["fci_card_frame"] = {
  type = "frame_style",
  parent = "inside_shallow_frame_with_padding",
  horizontally_stretchable = "on",
  top_padding = 6,
  bottom_padding = 6,
  left_padding = 8,
  right_padding = 8
}

styles["fci_viz_camera_frame"] = {
  type = "frame_style",
  parent = "inside_deep_frame",
  padding = 2
}

styles["fci_num_textfield"] = {
  type = "textbox_style",
  parent = "textbox",
  width = 76,
  horizontal_align = "right"
}

styles["fci_small_slot_button"] = {
  type = "button_style",
  parent = "slot_button",
  width = 28,
  height = 28
}

styles["fci_small_sprite_button"] = {
  type = "button_style",
  parent = "frame_button",
  width = 28,
  height = 28,
  padding = 2
}

styles["fci_tiny_button"] = {
  type = "button_style",
  parent = "button",
  height = 24,
  minimal_width = 28,
  top_padding = 0,
  bottom_padding = 0,
  left_padding = 6,
  right_padding = 6
}

styles["fci_plan_button"] = {
  type = "button_style",
  parent = "button",
  height = 26,
  top_padding = 0,
  bottom_padding = 0,
  left_padding = 8,
  right_padding = 8
}

styles["fci_plan_button_active"] = {
  type = "button_style",
  parent = "confirm_button_without_tooltip",
  height = 26,
  top_padding = 0,
  bottom_padding = 0,
  left_padding = 8,
  right_padding = 8
}

styles["fci_table"] = {
  type = "table_style",
  parent = "table",
  cell_padding = 3,
  horizontal_spacing = 8,
  vertical_spacing = 3,
  odd_row_graphical_set = {
    base = { position = { 34, 8 }, corner_size = 1, tint = { r = 0.08, g = 0.09, b = 0.1, a = 0.35 } }
  },
  even_row_graphical_set = {
    base = { position = { 34, 8 }, corner_size = 1, tint = { r = 0.13, g = 0.14, b = 0.16, a = 0.35 } }
  }
}

styles["fci_kpi_label"] = {
  type = "label_style",
  parent = "bold_label",
  font_color = { r = 1.0, g = 0.72, b = 0.28 }
}

styles["fci_badge_label"] = {
  type = "label_style",
  parent = "bold_label",
  font_color = { r = 0.45, g = 0.85, b = 1.0 }
}

styles["fci_warn_label"] = {
  type = "label_style",
  parent = "label",
  font_color = { r = 1.0, g = 0.58, b = 0.32 }
}

styles["fci_hint_label"] = {
  type = "label_style",
  parent = "label",
  font_color = { r = 0.56, g = 0.88, b = 0.62 }
}

styles["fci_muted_label"] = {
  type = "label_style",
  parent = "label",
  font_color = { r = 0.68, g = 0.72, b = 0.76 }
}
