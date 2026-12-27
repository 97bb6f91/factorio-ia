-- Derivado de factorio-calculator (Kirk McDonald, anthfgreco). Apache 2.0. Archivo modificado: ver NOTICE y CAMBIOS.md.
local translations = {}

local ACCENT_MAP = {
  ["á"] = "a", ["à"] = "a", ["ä"] = "a", ["â"] = "a",
  ["é"] = "e", ["è"] = "e", ["ë"] = "e", ["ê"] = "e",
  ["í"] = "i", ["ì"] = "i", ["ï"] = "i", ["î"] = "i",
  ["ó"] = "o", ["ò"] = "o", ["ö"] = "o", ["ô"] = "o",
  ["ú"] = "u", ["ù"] = "u", ["ü"] = "u", ["û"] = "u",
  ["ñ"] = "n",
  ["Á"] = "a", ["À"] = "a", ["Ä"] = "a", ["Â"] = "a",
  ["É"] = "e", ["È"] = "e", ["Ë"] = "e", ["Ê"] = "e",
  ["Í"] = "i", ["Ì"] = "i", ["Ï"] = "i", ["Î"] = "i",
  ["Ó"] = "o", ["Ò"] = "o", ["Ö"] = "o", ["Ô"] = "o",
  ["Ú"] = "u", ["Ù"] = "u", ["Ü"] = "u", ["Û"] = "u",
  ["Ñ"] = "n",
}

function translations.ensure_storage()
  if not storage.translations then
    storage.translations = {}
  end
  if not storage.translation_pending then
    storage.translation_pending = {}
  end
  if not storage.translation_requested then
    storage.translation_requested = {}
  end
  if not storage.translations_raw then
    storage.translations_raw = {}
  end
  if not storage.translation_disp_req then
    storage.translation_disp_req = {}
  end
  if not storage.translation_dirty then
    storage.translation_dirty = {}
  end
end

function translations.reset_all()
  storage.translations = {}
  storage.translation_pending = {}
  storage.translation_requested = {}
  storage.translations_raw = {}
  storage.translation_disp_req = {}
  storage.translation_dirty = {}
end

function translations.normalize(str)
  if type(str) ~= "string" or str == "" then
    return ""
  end
  local s = str
  if helpers and helpers.multilingual_to_lower then
    s = helpers.multilingual_to_lower(s)
  else
    s = string.lower(s)
  end
  s = string.gsub(s, "[\194-\244][\128-\191]+", function(seq)
    return ACCENT_MAP[seq] or seq
  end)
  return s
end

function translations.request_for_player(player, cat, force)
  if not player or not player.valid then
    return
  end
  translations.ensure_storage()
  local pidx = player.index
  if storage.translation_requested[pidx] and not force then
    return
  end

  storage.translations[pidx] = storage.translations[pidx] or {}
  storage.translation_pending[pidx] = {}

  local recipe_names = {}
  for rname, _ in pairs(cat.recipes) do
    recipe_names[#recipe_names + 1] = rname
  end
  table.sort(recipe_names)

  local req_list = {}
  for i, rname in ipairs(recipe_names) do
    req_list[i] = cat.recipes[rname].proto.localised_name
  end

  if #req_list > 0 then
    local ids = player.request_translations(req_list)
    if ids then
      local pending = storage.translation_pending[pidx]
      for i, id in ipairs(ids) do
        pending[id] = recipe_names[i]
      end
    end
  end
  storage.translation_requested[pidx] = true
end

function translations.on_string_translated(event)
  translations.ensure_storage()
  local pidx = event.player_index
  local pending = storage.translation_pending[pidx]
  if not pending then
    return false
  end
  local rname = pending[event.id]
  if not rname then
    return false
  end
  pending[event.id] = nil
  if type(rname) == "table" then
    -- Nombre visible para recortar desplegables (no afecta a la busqueda)
    if event.translated and event.result and event.result ~= "" then
      storage.translations_raw[pidx] = storage.translations_raw[pidx] or {}
      storage.translations_raw[pidx][rname.key] = event.result
      storage.translation_dirty[pidx] = true
    end
    return false
  end
  if event.translated and event.result and event.result ~= "" then
    storage.translations_raw[pidx] = storage.translations_raw[pidx] or {}
    storage.translations_raw[pidx]["recipe/" .. rname] = event.result
    local map = storage.translations[pidx]
    if not map then
      map = {}
      storage.translations[pidx] = map
    end
    map[rname] = translations.normalize(event.result)
    return true
  end
  return false
end

-- Devuelve el nombre traducido (texto plano) si ya se conoce; si no, lo pide una vez y devuelve nil.
-- key: "recipe/<nombre>" o "entity/<nombre>".
function translations.display_name(player, key, localised)
  if not (player and player.valid) then
    return nil
  end
  translations.ensure_storage()
  local pidx = player.index
  local raw = storage.translations_raw[pidx]
  if raw and raw[key] then
    return raw[key]
  end
  local req = storage.translation_disp_req[pidx]
  if not req then
    req = {}
    storage.translation_disp_req[pidx] = req
  end
  if req[key] or not player.request_translation then
    return nil
  end
  req[key] = true
  local id = player.request_translation(localised)
  if id then
    storage.translation_pending[pidx] = storage.translation_pending[pidx] or {}
    storage.translation_pending[pidx][id] = { key = key }
  end
  return nil
end

-- Numero de caracteres UTF-8
local function utf8_len(str)
  local _, n = string.gsub(str, "[^\128-\191]", "")
  return n
end

-- Recorta a max_chars caracteres (UTF-8) poniendo "…" al final si sobra texto.
function translations.ellipsize(str, max_chars)
  if utf8_len(str) <= max_chars then
    return str, false
  end
  local out, count = {}, 0
  for ch in string.gmatch(str, "[^\128-\191][\128-\191]*") do
    if count >= max_chars - 1 then
      break
    end
    out[#out + 1] = ch
    count = count + 1
  end
  local cut = table.concat(out)
  cut = string.gsub(cut, "[%s%(%-]+$", "")
  cut = string.gsub(cut, "%s*\194\183$", "")
  return cut .. "…", true
end

function translations.take_dirty(player_index)
  if storage.translation_dirty and storage.translation_dirty[player_index] then
    storage.translation_dirty[player_index] = nil
    return true
  end
  return false
end

function translations.matches_recipe(player_index, recipe_name, raw_query)
  local q = translations.normalize(raw_query)
  if q == "" then
    return true
  end
  if string.find(translations.normalize(recipe_name), q, 1, true) then
    return true
  end
  local map = storage.translations and storage.translations[player_index]
  local loc = map and map[recipe_name]
  if loc and string.find(loc, q, 1, true) then
    return true
  end
  return false
end

return translations
