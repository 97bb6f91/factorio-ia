-- Ojos y manos del compañero IA. Todo se paga con lo que hay en la partida: cofres, inventarios y la bolsa de la IA.
local terreno = require("terreno")
local calculadora = script.active_mods["factorio-calc-ingame"] and require("calculadora")
local tren = require("tren")
local planoteca = require("planoteca")
local tanques = require("tanques")
local FL = math.floor

-- La bolsa hace de mochila de la IA. En un mapa sin jugadores recibe lo mismo que le daría el juego a uno al empezar.
local function bolsa()
  if not (storage.bolsa and storage.bolsa.valid) then
    storage.bolsa = game.create_inventory(400)
    if #game.players == 0 and remote.interfaces.freeplay then
      for _, f in pairs{ "get_created_items", "get_ship_items" } do
        if remote.interfaces.freeplay[f] then for n, c in pairs(remote.call("freeplay", f) or {}) do if prototypes.item[n] then storage.bolsa.insert{ name = n, count = c } end end end
      end
    end
  end
  return storage.bolsa
end

local function cofres(s, f)
  local l = {}; for _, e in pairs(s.find_entities_filtered{ force = f, type = { "container", "logistic-container" } }) do if not tren.es_carbon(e) then l[#l + 1] = e end end
  return l
end
local function lugares(s, f)
  local l = { bolsa() }
  if storage.tanques_dev and storage.tanques_dev.valid then l[#l + 1] = storage.tanques_dev end
  for _, e in pairs(cofres(s, f)) do l[#l + 1] = e.get_inventory(defines.inventory.chest) end
  for _, p in pairs(f.players) do local v = p.get_main_inventory(); if v then l[#l + 1] = v end end
  -- Lo ya hecho que se acumula en una máquina se coge a mano, como haría un jugador; la máquina arranca de nuevo.
  for _, e in pairs(s.find_entities_filtered{ force = f, type = { "furnace", "assembling-machine" } }) do
    local v = e.get_output_inventory(); local i = v and not v.is_empty() and v.get_contents()[1]
    if i and (e.status == defines.entity_status.full_output or i.count >= prototypes.item[i.name].stack_size / 5) then l[#l + 1] = v end      -- acumulado: nadie lo recoge
  end
  return l
end
local reg_txt, reg_cache
local function registro()
  if storage.registro ~= reg_txt then reg_txt = storage.registro; reg_cache = reg_txt and helpers.json_to_table(reg_txt) or {} end
  return reg_cache or {}
end
local function sueltas(s, f)
  registro()
  local l, vis = {}, {}
  for _, g in pairs(reg_cache or {}) do
    local labs = false
    for _, c in pairs(g.conectado or {}) do if c == "labs" then labs = true end end
    if g.item and g.sale and g.sale.c and g.sale.tipo ~= "pipe" and (not g.destino or g.destino == "stock") and not labs then
      local b = s.find_entities_filtered{ position = { g.sale.c[1] + .5, g.sale.c[2] + .5 }, radius = .3, force = f, type = { "transport-belt", "underground-belt", "splitter" } }[1]
      if b and not vis[b.unit_number] then
        vis[b.unit_number] = true
        local cola, i = { b }, 1
        while cola[i] and i < 400 do
          local e = cola[i]; i = i + 1
          for k = 1, e.get_max_transport_line_index() do l[#l + 1] = { e.get_transport_line(k), g.item } end
          local function mete(q) if q and q.type ~= "entity-ghost" and not vis[q.unit_number] then vis[q.unit_number] = true; cola[#cola + 1] = q end end      -- lo destruido deja un fantasma que también sale como vecino
          for _, q in pairs(e.belt_neighbours.inputs) do mete(q) end
          if e.type == "underground-belt" and e.belt_to_ground_type == "output" then mete(e.underground_belt_neighbour) end
        end
      end
    end
  end
  return l
end
local function materiales(s, f)
  local o = {}
  for _, v in pairs(lugares(s, f)) do for _, i in pairs(v.get_contents()) do if i.quality == "normal" then o[i.name] = (o[i.name] or 0) + i.count end end end
  for _, t in pairs(sueltas(s, f)) do for _, i in pairs(t[1].get_contents()) do if i.name == t[2] and i.quality == "normal" then o[i.name] = (o[i.name] or 0) + i.count end end end
  return o
end
local function cobra(s, f, q, tan)
  local l = lugares(s, f)
  local salud = tan and {} or nil
  if salud and (q.tank or 0) > 0 then
    for _, v in ipairs(l) do
      for j = 1, #v do
        if q.tank == 0 then break end
        local p = v[j]
        if p.valid_for_read and p.name == "tank" and p.quality.name == "normal" then
          local n = math.min(p.count, q.tank); for _ = 1, n do salud[#salud + 1] = p.health or 1 end
          q.tank = q.tank - n; if p.count == n then p.clear() else p.count = p.count - n end
        end
      end
      if q.tank == 0 then break end
    end
  end
  for i in pairs(q) do for _, v in pairs(l) do if q[i] <= 0 then break end q[i] = q[i] - v.remove{ name = i, count = q[i] } end end
  local hay = false; for _, n in pairs(q) do if n > 0 then hay = true break end end
  if hay then
    for _, t in pairs(sueltas(s, f)) do local i = t[2]; if q[i] and q[i] > 0 then q[i] = q[i] - t[1].remove_item{ name = i, count = q[i], quality = "normal" } end end
  end
  local falta; for i, n in pairs(q) do if n > 0 then falta = falta or {}; falta[i] = n end end
  return { ok = not falta, falta = falta, salud = salud }
end

tanques.devuelve = function(s, f, i)
  local n = i.count - bolsa().insert(i)
  if n > 0 then
    for _, e in ipairs(cofres(s, f)) do i.count = n; n = n - e.insert(i); if n == 0 then break end end
  end
  if n > 0 then
    local v = storage.tanques_dev or game.create_inventory(100); storage.tanques_dev = v
    i.count = n; n = n - v.insert(i)
    if n > 0 then v.resize(#v + math.ceil(n / prototypes.item[i.name].stack_size)); i.count = n; v.insert(i) end
  end
end

-- Tecnologías que se desbloquean haciendo algo: el juego no cuenta lo que hace un programa, así que se cuenta aquí.
local function cuenta(f, clase, nombre, n)
  local h = storage.hecho or {}; storage.hecho = h; local k = clase .. ":" .. nombre; h[k] = (h[k] or 0) + n
  local nuevas, otra = {}, true
  while otra do otra = false
    for _, t in pairs(f.technologies) do local d = t.prototype.research_trigger
      if d and t.enabled and not t.researched then
        local qs, listo = d.entities or { d.item or d.entity }, false
        for _, q in pairs(qs) do
          if type(q) == "table" then q = q.name end
          if q and (h[d.type .. ":" .. tostring(q)] or 0) >= (d.count or 1) then listo = true end
        end
        for _, p in pairs(t.prerequisites) do if not p.researched then listo = false end end
        if listo then t.researched = true; nuevas[#nuevas + 1] = t.name; otra = true end
      end end
  end
  return nuevas
end

local function limpia(s, x1, y1, x2, y2) local n = 0 for _, a in pairs(s.find_entities_filtered{ area = { { x1, y1 }, { x2, y2 } }, type = { "tree", "simple-entity" } }) do a.destroy() n = n + 1 end return n end

-- Fantasmas de lo destruido. Al poner algo encima, o al quitar esa construcción, sobran.
local function sin_fantasma(s, f, n, x, y, w, h, dir)      -- dir: donde dos vías se cruzan hay dos raíles en el mismo sitio, y solo sobra uno
  for _, g in pairs(s.find_entities_filtered{ type = "entity-ghost", force = f, area = { { x - (w or .3), y - (h or .3) }, { x + (w or .3), y + (h or .3) } } }) do if w or g.ghost_name == n and (not dir or g.direction % 8 == dir % 8) then g.destroy() end end
end

local function pon_fantasma(s, q)
  local g = s.create_entity{ name = "entity-ghost", inner_name = q.name, position = { q.x, q.y }, direction = q.dir, force = "player", type = q.boca }
  if not g then return end
  if q.recipe then pcall(function() g.set_recipe(q.recipe) end) end
  if q.pickup then pcall(function() g.pickup_position = { q.x + q.pickup[1], q.y + q.pickup[2] }; g.drop_position = { q.x + q.drop[1], q.y + q.drop[2] } end) end
end
-- Un fantasma nuestro estorba para volver a poner esa misma pieza: se quita antes y, si al final no se pone, vuelve.
local function repon_fantasmas(s, L) for _, q in pairs(L) do pon_fantasma(s, q) end return nil end
local function devuelve_minas(b, n, calidad)
  if n == 0 then return end
  local k = b.insert{ name = "land-mine", count = n, quality = calidad }; if k < n then b.resize(#b + math.ceil((n - k) / prototypes.item["land-mine"].stack_size)); b.insert{ name = "land-mine", count = n - k, quality = calidad } end
end

-- Pone piezas, o ninguna. 'quita': casillas propias que se sustituyen. 'cambia' en una pieza: divisor que ocupa el sitio de una cinta.
local function piezas(s, f, d)
  local mal, q, tapados = {}, {}, {}; local van = {}; for _, e in ipairs(d.ents) do van[e.name .. e.x .. "," .. e.y .. (e.name == "straight-rail" and "d" .. (e.dir or 0) % 8 or "")] = true end
  for _, c in pairs(storage.caidos or {}) do local recto = c.tipo == "straight-rail"; if van[c.name .. c.x .. "," .. c.y .. (recto and "d" .. c.dir % 8 or "")] then for _, g in pairs(s.find_entities_filtered{ type = "entity-ghost", force = f, position = { c.x, c.y }, radius = .3 }) do if g.ghost_name == c.name and (not recto or g.direction % 8 == c.dir % 8) then g.destroy(); tapados[#tapados + 1] = c end end end end
  for _, c in pairs(d.quita or {}) do q[FL(c[1]) .. "," .. FL(c[2])] = true end
  local function estorbo(e)
    local p = prototypes.entity[e.name]; local w, h = p.tile_width / 2 - .01, p.tile_height / 2 - .01
    if (e.dir or 0) % 8 == 4 then w, h = h, w end
    local u, l, a = {}, {}, { { e.x - w, e.y - h }, { e.x + w, e.y + h } }
    for _, z in pairs(s.find_entities_filtered{ area = a }) do if z.type ~= "corpse" and z.type ~= "item-entity" and z.type ~= "resource" and z.type ~= "entity-ghost" and z.type ~= "tile-ghost" and z.type ~= "smoke" and z.type ~= "particle-source" then u[z.name] = true end end
    for k in pairs(u) do l[#l + 1] = k end
    return #l > 0 and ("blocked by " .. table.concat(l, ", ")) or s.count_tiles_filtered{ area = a, collision_mask = "water_tile", limit = 1 } > 0 and "water" or "cannot be placed there"
  end
  local minas, vivas, suelo = {}, {}, {}
  for _, e in ipairs(d.ents) do
    if not prototypes.entity[e.name] then repon_fantasmas(s, tapados) return { ok = false, mal = { "unknown entity " .. e.name } } end
    if e.recipe and not (f.recipes[e.recipe] and f.recipes[e.recipe].enabled) then repon_fantasmas(s, tapados) return { ok = false, mal = { "recipe not researched: " .. e.recipe } } end
  end
  if d.aparta_minas then
    local P = {}; local function casilla(x, y) return FL(x) .. "," .. FL(y) end
    for _, p in ipairs(d.aparta_minas) do P[casilla(p[1], p[2])] = p end
    for _, e in ipairs(d.ents) do if e.name ~= "land-mine" then
      local p = prototypes.entity[e.name]; local w, h = p.tile_width / 2 - .01, p.tile_height / 2 - .01
      if (e.dir or 0) % 8 == 4 then w, h = h, w end
      for x = FL(e.x - w), FL(e.x + w) do for y = FL(e.y - h), FL(e.y + h) do
        local k = casilla(x, y); local q = P[k]
        if q then
          minas[#minas + 1] = q; P[k] = nil
          local m = s.find_entity("land-mine", q)
          if m and m.force == f then
            local a = { name = m.name, position = m.position, direction = m.direction, force = f, quality = m.quality.name }
            if m.destroy{ raise_destroy = true } then vivas[#vivas + 1] = a else mal[#mal + 1] = e.name .. " " .. e.x .. "," .. e.y .. " (cannot pick up a land mine)" end
          end
          for _, g in pairs(s.find_entities_filtered{ type = "entity-ghost", force = f, position = q, radius = .3 }) do if g.ghost_name == "land-mine" then tapados[#tapados + 1] = { name = g.ghost_name, x = q[1], y = q[2], dir = g.direction }; g.destroy() end end
        end
      end end
    end end
  end
  if d.tierra then      -- tierra sobre el agua, solo debajo de las piezas; si algo falla vuelve el agua
    local t = {}; for _, c in ipairs(d.tierra) do suelo[#suelo + 1] = { name = s.get_tile(c[1], c[2]).name, position = { c[1], c[2] } }; t[#t + 1] = { name = "landfill", position = { c[1], c[2] } } end
    s.set_tiles(t, false)
  end
  local function deshace_minas() if #suelo > 0 then s.set_tiles(suelo, false) end for _, m in ipairs(vivas) do s.create_entity(m) end; repon_fantasmas(s, tapados) end
  for _, e in ipairs(d.ents) do
    if e.name ~= "train-stop" and e.name ~= "gate" and not e.name:find("signal$") and not q[FL(e.x) .. "," .. FL(e.y)] and not s.can_place_entity{ name = e.name, position = { e.x, e.y }, direction = e.dir, force = f, type = e.boca, build_check_type = defines.build_check_type.manual_ghost, forced = true } then
      mal[#mal + 1] = e.name .. " " .. e.x .. "," .. e.y .. " (" .. estorbo(e) .. ")" end
  end
  if #mal > 0 then deshace_minas() return { ok = false, mal = mal } end
  local hechas, antes = {}, {}
  local function carga(e) local o = {}; if e.type:find("belt") or e.type == "splitter" then for l = 1, e.get_max_transport_line_index() do for _, i in pairs(e.get_transport_line(l).get_detailed_contents()) do o[#o + 1] = { l, i.position, i.stack.name, i.stack.count } end end end return o end
  local cargas = {}; local function recuerda(e) cargas[#cargas + 1] = carga(e); antes[#antes + 1] = { name = e.name, position = e.position, direction = e.direction, force = f, type = e.type == "underground-belt" and e.belt_to_ground_type or nil } end
  for _, c in pairs(d.quita or {}) do for _, e in pairs(s.find_entities_filtered{ position = { c[1], c[2] }, radius = 0.4, force = f }) do if e.type ~= "character" then recuerda(e); e.destroy{ raise_destroy = true } end end end
  table.sort(d.ents, function(a, b) local function o(e) return e.cambia and 2 or (e.name == "train-stop" or e.name == "gate" or e.name:find("signal$")) and 1 or 0 end return o(a) < o(b) end)
  for _, e in ipairs(d.ents) do
    local p = prototypes.entity[e.name]; local w, h = p.tile_width / 2 - .01, p.tile_height / 2 - .01
    if (e.dir or 0) % 8 == 4 then w, h = h, w end
    limpia(s, e.x - w, e.y - h, e.x + w, e.y + h)
    if p.type:find("rail") then sin_fantasma(s, f, e.name, e.x, e.y, nil, nil, p.type == "straight-rail" and e.dir or nil) else sin_fantasma(s, f, e.name, e.x, e.y, w, h) end
    if e.cambia then for _, b in pairs(s.find_entities_filtered{ area = { { e.x - w, e.y - h }, { e.x + w, e.y + h } }, type = "transport-belt", force = f }) do recuerda(b) end end
    local ok, x = pcall(function() return s.create_entity{ name = e.name, position = { e.x, e.y }, direction = e.dir, force = f, type = e.boca, fast_replace = e.cambia, spill = false, raise_built = true } end)
    if not ok or not x then mal[#mal + 1] = e.name .. " " .. e.x .. "," .. e.y .. " (" .. (not ok and tostring(x) or estorbo(e)) .. ")" break end
    hechas[#hechas + 1] = x
    if e.recipe then x.set_recipe(e.recipe); if (e.dir or 0) ~= 0 then x.direction = e.dir end end
    if e.nombre then x.backer_name = e.nombre end
    if e.limite then x.trains_limit = e.limite end
    if e.tope then x.get_inventory(defines.inventory.chest).set_bar(e.tope) end
    if e.carbon then storage.carbon = storage.carbon or {}; storage.carbon[x.unit_number] = true end
    if e.pickup then x.pickup_position = { x.position.x + e.pickup[1], x.position.y + e.pickup[2] }; x.drop_position = { x.position.x + e.drop[1], x.position.y + e.drop[2] } end
  end
  if #mal > 0 then     -- se deja todo como estaba
    for _, x in pairs(hechas) do if x.valid then x.destroy{ raise_destroy = true } end end
    for k, a in pairs(antes) do
      local x = s.create_entity(a)      -- con lo que llevaba encima; lo que no quepa, a la bolsa
      for _, i in pairs(cargas[k]) do if not (x and x.get_transport_line(i[1]).insert_at(i[2], { name = i[3], count = i[4] })) then bolsa().insert{ name = i[3], count = i[4] } end end
    end
    deshace_minas()
    return { ok = false, mal = mal }
  end
  if d.ataque then storage.ataque = storage.ataque or {}; for _, x in pairs(hechas) do storage.ataque[x.unit_number] = x end end
  if #minas > 0 then
    local fuera, l = {}, {}; for _, p in ipairs(minas) do fuera[p[1] .. "," .. p[2]] = true end
    for _, q in ipairs(storage.caidos or {}) do if q.name ~= "land-mine" or not fuera[q.x .. "," .. q.y] then l[#l + 1] = q end end
    storage.caidos = l
    local stock = {}; for _, m in ipairs(vivas) do stock[m.quality] = (stock[m.quality] or 0) + 1 end
    for calidad, n in pairs(stock) do devuelve_minas(bolsa(), n, calidad) end
  end
  local n = {}; for _, x in pairs(hechas) do n[x.name] = (n[x.name] or 0) + 1 end
  local nuevas = {}; for k, c in pairs(n) do for _, t in pairs(cuenta(f, "build-entity", k, c)) do nuevas[#nuevas + 1] = t end end
  return { ok = true, puestas = #hechas, nuevas = nuevas, minas = #minas > 0 and minas or nil, recogidas = #minas > 0 and #vivas or nil }
end

-- Cosas que no tocan en la cinta que entra a una fábrica: nadie las gasta y la taponan. Se sigue la cinta hacia atrás desde la entrada. fuga: una cinta que mete en ella solo cosas de otra parte.
-- limpia: las quita a mano, a la bolsa, como haría un jugador.
local function atasco(s, f, d)
  local vale = {}; for _, i in pairs(d.vale) do vale[i] = true end
  -- lo que sus máquinas gastan o hacen por dentro también es suyo
  if d.caja then for _, m in pairs(s.find_entities_filtered{ area = { { d.caja[1], d.caja[2] }, { d.caja[3] + 1, d.caja[4] + 1 } }, type = { "assembling-machine", "furnace", "rocket-silo" }, force = f }) do
    local q = m.get_recipe() or m.type == "furnace" and m.previous_recipe and m.previous_recipe.name; q = type(q) == "table" and q.name and prototypes.recipe[q.name] or type(q) == "string" and prototypes.recipe[q] or q
    if q then for _, L in pairs{ q.ingredients, q.products } do for _, i in pairs(L) do vale[i.name] = true end end end
  end end
  local function lleva(e) local mal, bien = {}, false; for l = 1, e.get_max_transport_line_index() do for _, i in pairs(e.get_transport_line(l).get_contents()) do if vale[i.name] then bien = true else mal[i.name] = (mal[i.name] or 0) + i.count end end end return mal, bien end
  local T = { "transport-belt", "underground-belt", "splitter" }; local b0 = s.find_entities_filtered{ position = { d.x + .5, d.y + .5 }, radius = .4, type = T, force = f }[1]
  if not b0 then return { hay = {}, fugas = {} } end
  local cola, vis, i, hay, fugas, sucias = { b0 }, { [b0.unit_number] = true }, 1, {}, {}, {}
  -- el tramo que sigue por dentro de la fábrica, hasta donde acaba
  local a = b0; for _ = 1, 300 do
    local n = a.belt_neighbours.outputs[1]; if a.type == "underground-belt" and a.belt_to_ground_type == "input" then n = a.underground_belt_neighbour end
    if not n or vis[n.unit_number] or n.force ~= f or d.caja and (n.position.x < d.caja[1] or n.position.x > d.caja[3] + 1 or n.position.y < d.caja[2] or n.position.y > d.caja[4] + 1) then break end
    vis[n.unit_number] = true; a = n; local mal = lleva(n); if next(mal) then sucias[#sucias + 1] = n; for k, c in pairs(mal) do hay[k] = (hay[k] or 0) + c end end
  end
  while cola[i] and i < 8000 do
    if i == 13 and not next(hay) then return { hay = {}, fugas = {} } end
    local e = cola[i]; i = i + 1; local mal = lleva(e); if next(mal) then sucias[#sucias + 1] = e end
    for n, c in pairs(mal) do hay[n] = (hay[n] or 0) + c end
    local L = {}; for _, q in pairs(e.belt_neighbours.inputs) do L[#L + 1] = q end
    if e.type == "underground-belt" and e.belt_to_ground_type == "output" and e.underground_belt_neighbour then L[#L + 1] = e.underground_belt_neighbour end
    for _, q in pairs(L) do if q.force == f and not vis[q.unit_number] then
      local m, bien = lleva(q); vis[q.unit_number] = true
      if next(m) and not bien and #L > 1 and q.type == "transport-belt" then
        local c = {}; for n in pairs(m) do c[#c + 1] = n end; local brazo = false
        for _, z in pairs(s.find_entities_filtered{ area = { { q.position.x - 3, q.position.y - 3 }, { q.position.x + 3, q.position.y + 3 } }, type = "inserter" }) do local p = z.pickup_position; if FL(p.x) == FL(q.position.x) and FL(p.y) == FL(q.position.y) then brazo = true end end
        fugas[#fugas + 1] = { x = q.position.x, y = q.position.y, name = q.name, que = c, brazo = brazo }
      else cola[#cola + 1] = q end
    end end
  end
  local quitadas = 0
  if d.limpia then for _, e in pairs(sucias) do for l = 1, e.get_max_transport_line_index() do local t = e.get_transport_line(l); for _, k in pairs(t.get_contents()) do if not vale[k.name] then
    local cabe = math.min(k.count, bolsa().get_insertable_count(k.name)); if cabe > 0 then local n = t.remove_item{ name = k.name, count = cabe }; if n > 0 then bolsa().insert{ name = k.name, count = n }; quitadas = quitadas + n end end
  end end end end end
  return { hay = hay, fugas = fugas, quitadas = quitadas }
end

-- Tubos de la entrada de una fábrica con restos de otro fluido: el suyo no puede entrar. limpia: los vacía, como el botón de purgar del jugador. Con más de 1000 no son restos: algo lo echa ahí, y no se toca.
local function restos(s, f, d)
  local r = {}
  for _, q in pairs(d.bocas) do for _, e in pairs(s.find_entities_filtered{ position = { q[1] + .5, q[2] + .5 }, radius = .4, type = { "pipe", "pipe-to-ground" }, force = f }) do
    for n in pairs(e.get_fluid_contents()) do if n ~= q[3] then
      local z = e.has_fluid_segment(1) and e.get_fluid_segment_fluid(1); local k = z and z.amount or e.get_fluid_count(n); local quita = d.limpia and k <= 1000
      if quita then e.clear_fluid_inside() end
      r[#r + 1] = { quiere = q[3], hay = n, cuanto = FL(k), poco = k <= 1000, limpio = quita or false }
    end end
  end end
  return { l = r }
end

-- La electricidad más allá de este instante: el pico de la última hora, lo que pediría todo lo construido trabajando a la vez y cuántas máquinas van despacio por falta de ella.
local function luz(s, f)
  local vistas, pico = {}, 0
  for _, p in pairs(s.find_entities_filtered{ type = "electric-pole", force = f }) do
    local id = p.electric_network_id
    if id and not vistas[id] then
      vistas[id] = true; local st = p.electric_network_statistics; local m = 0
      for k = 1, 300 do local v = 0
        for n in pairs(st.input_counts) do local q = prototypes.entity[n]; if not q or q.type ~= "accumulator" then v = v + st.get_flow_count{ name = n, category = "input", precision_index = defines.flow_precision_index.one_hour, sample_index = k, count = false } end end
        if v > m then m = v end
      end
      pico = pico + m * 60 / 1e6
    end
  end
  local todo, flojas = 0, 0
  for _, e in pairs(s.find_entities_filtered{ force = f }) do
    local p = e.prototype; local z = p.electric_energy_source_prototype
    if z and z.usage_priority ~= "tertiary" and e.type ~= "electric-energy-interface" and e.type ~= "generator" and e.type ~= "solar-panel" then
      local ok, u = pcall(function() return p.get_max_energy_usage(e.quality) end); if ok and u then todo = todo + u * 60 / 1e6 end
      if e.status == defines.entity_status.low_power then flojas = flojas + 1 end
    end
  end
  return { pico = pico, todo = todo, flojas = flojas }
end

-- Las máquinas que hacen un fluido y lo echan a los mismos tubos que la entrada de una fábrica. Se atraviesan las bombas.
local function quien_fluido(s, f, d)
  local segs, n = {}, 0
  local function ids(e) local r = {}; for i = 1, e.fluids_count do if e.has_fluid_segment(i) then r[#r + 1] = e.get_fluid_segment_id(i) end end; return r end
  local function vecinos(e) local r = {}; for _, L in pairs(e.fluidbox_neighbours) do for _, q in pairs(L) do for _, id in pairs(ids(q)) do r[#r + 1] = id end end end; return r end
  for _, e in pairs(s.find_entities_filtered{ position = { d.x + .5, d.y + .5 }, radius = .4, type = { "pipe", "pipe-to-ground" }, force = f }) do for _, id in pairs(ids(e)) do segs[id] = true end end
  if not next(segs) then return { l = {} } end
  local B = {}; for _, b in pairs(s.find_entities_filtered{ type = "pump", force = f }) do B[#B + 1] = vecinos(b) end
  repeat local mas = false
    for _, V in pairs(B) do local si, no = false, false; for _, id in pairs(V) do if segs[id] then si = true else no = true end end
      if si and no then for _, id in pairs(V) do segs[id] = true end; mas = true end end
    n = n + 1
  until not mas or n > 200
  local r = {}
  for _, e in pairs(s.find_entities_filtered{ type = "assembling-machine", force = f }) do
    local q = e.get_recipe(); local hace = false; if q then for _, p in pairs(q.products) do if p.name == d.fluido then hace = true end end end
    if hace then for _, id in pairs(vecinos(e)) do if segs[id] then r[#r + 1] = { FL(e.position.x), FL(e.position.y) }; break end end end
  end
  return { l = r }
end

-- Quita piezas nuestras y devuelve a la bolsa lo que valen y lo que llevaban dentro.
local function desmonta(s, f, d)
  local n, rotas, b, fuera = 0, 0, bolsa(), {}
  for _, p in pairs(d.piezas) do
    local dir = p[1] == "straight-rail" and p[4]
    fuera[p[1] .. p[2] .. "," .. p[3] .. (dir and "d" .. dir % 8 or "")] = true; sin_fantasma(s, f, p[1], p[2], p[3], nil, nil, dir)
    local e = dir and s.find_entities_filtered{ name = p[1], position = { p[2], p[3] }, radius = .1, direction = dir }[1] or not dir and s.find_entity(p[1], { p[2], p[3] })      -- donde dos vías se cruzan hay dos raíles en el mismo sitio
    if d.deshacer then      -- reposición de las piezas pagadas al iniciar una obra que no pudo terminar
      if e and e.force == f then e.destroy{ raise_destroy = true } end
      local q = { name = p[1], count = 1 }
      if b.insert(q) == 0 then b.resize(#b + 1); b.insert(q) end
      n = n + 1
    elseif e and e.force == f and e.type == "land-mine" then
      local calidad = e.quality.name; if e.destroy{ raise_destroy = true } then devuelve_minas(b, 1, calidad); n = n + 1 end
    elseif e and e.force == f and e.can_be_destroyed() then
      if e.mine{ inventory = b, force = true, raise_destroyed = true } then n = n + 1 else rotas = rotas + 1; e.destroy{ raise_destroy = true } end
    end
  end
  for _, k in pairs{ "caidos", "inutiles" } do local l = {}; for _, q in pairs(storage[k] or {}) do local c = q.name .. q.x .. "," .. q.y; if not fuera[c] and not (q.dir and fuera[c .. "d" .. q.dir % 8]) then l[#l + 1] = q end end storage[k] = l end
  return { quitadas = n, rotas = rotas }
end

-- Recoger a mano: gasta el mineral o tala los árboles más cercanos a un punto.
local function recoge(s, f, d)
  d.cantidad = math.min(d.cantidad, bolsa().get_insertable_count(d.objeto)); if d.cantidad <= 0 then return { n = 0, segundos = 0, llena = true } end      -- lo que no cabe no se arranca
  local falta, seg, sitio = d.cantidad, 0, nil
  local vel = 0.5 * (1 + f.manual_mining_speed_modifier)
  local filtro = d.objeto == "wood" and { type = "tree", position = { d.x, d.y }, radius = 250 } or { type = "resource", position = { d.x, d.y }, radius = 400 }
  local l = {}
  for _, e in pairs(s.find_entities_filtered(filtro)) do
    local m = e.prototype.mineable_properties
    if (storage.explorado or f.is_chunk_charted(s, { FL(e.position.x / 32), FL(e.position.y / 32) })) and not m.required_fluid and e.prototype.resource_category ~= "basic-fluid" then
      for _, p in pairs(m.products or {}) do if p.name == d.objeto then l[#l + 1] = { e = e, n = p.amount or p.amount_max or 1, t = m.mining_time, d = (e.position.x - d.x) ^ 2 + (e.position.y - d.y) ^ 2 } end end
    end
  end
  table.sort(l, function(a, b) return a.d < b.d end)
  for _, q in ipairs(l) do
    if falta <= 0 then break end
    sitio = sitio or { x = FL(q.e.position.x), y = FL(q.e.position.y) }
    if q.e.type == "resource" then local k = math.min(falta, q.e.amount); falta = falta - k; seg = seg + k * q.t / vel; cuenta(f, "mine-entity", q.e.name, k)
      if k >= q.e.amount then q.e.deplete() else q.e.amount = q.e.amount - k end
    else falta = falta - q.n; seg = seg + q.t / vel; q.e.destroy() end
  end
  local n = d.cantidad - falta      -- un árbol da toda su madera, aunque se pida menos
  if n > 0 then n = bolsa().insert{ name = d.objeto, count = n }; f.get_item_production_statistics(s).on_flow(d.objeto, n) end
  return { n = n, segundos = seg, sitio = sitio }
end

-- Lo fabricado a mano cuenta en las estadísticas y para las tecnologías.
local function apunta(s, f, q)
  local nuevas = {}
  for i, n in pairs(q) do f.get_item_production_statistics(s).on_flow(i, n); for _, t in pairs(cuenta(f, "craft-item", i, n)) do nuevas[#nuevas + 1] = t end end
  return nuevas
end

-- Fabricar a mano. El programa ya ha comprobado la receta y los materiales.
local function fabrica(s, f, d)
  local b, dentro = bolsa(), {}
  for i, n in pairs(d.sale) do local k = b.insert{ name = i, count = n }; dentro[i] = k; if k < n then for j, m in pairs(dentro) do if m > 0 then b.remove{ name = j, count = m } end end return { llena = true } end end      -- antes de gastar nada, que quepa
  if d.mira then for j, m in pairs(dentro) do if m > 0 then b.remove{ name = j, count = m } end end return { ok = true } end
  cobra(s, f, d.gasta)
  return { nuevas = apunta(s, f, d.cuenta) }
end

-- ¿Sirve de algo volver a ponerlo? Un minero o un extractor sin nada debajo que sacar, no.
local function sirve(s, q)
  if q.tipo ~= "mining-drill" then return true end
  local p = prototypes.entity[q.name]; local r = p.get_mining_drill_radius(q.calidad) or 1
  for _, m in pairs(s.find_entities_filtered{ type = "resource", area = { { q.x - r, q.y - r }, { q.x + r, q.y + r } } }) do
    if m.amount > 0 and (p.resource_categories or {})[m.prototype.resource_category] then return true end end
  return false
end
local function inutil(q) local l = storage.inutiles or {}; storage.inutiles = l; l[#l + 1] = { name = q.name, x = q.x, y = q.y }; if #l > 1000 then table.remove(l, 1) end end

-- Lo que destruyen los enemigos se apunta con todo lo que hace falta para volver a ponerlo.
script.on_event(defines.events.on_entity_died, function(ev)
  local e = ev.entity; tanques.muere(e); tren.perdida(e); if e.force.name ~= "player" or not e.unit_number or e.type == "character" or e.surface.name ~= "nauvis" then return end      -- solo se juega en Nauvis
  if e.type == "locomotive" or e.type == "cargo-wagon" or e.type == "fluid-wagon" then tren.apunta_tren(e) end
  if storage.ataque and storage.ataque[e.unit_number] then storage.ataque[e.unit_number] = nil; storage.sin_fantasma = storage.sin_fantasma or {}; storage.sin_fantasma[e.unit_number] = true; return end
  local ok, r = pcall(function() return e.type == "assembling-machine" and e.get_recipe() or nil end); local l = storage.caidos or {}; storage.caidos = l
  local q = { name = e.name, tipo = e.type, x = e.position.x, y = e.position.y, dir = e.direction, recipe = ok and r and r.name or nil, boca = e.type == "underground-belt" and e.belt_to_ground_type or nil, tick = game.tick, enemigo = ev.force and ev.force.name == "enemy" or e.type ~= "land-mine" and not ev.force and e.surface.count_entities_filtered{ force = "enemy", type = { "unit", "turret", "unit-spawner" }, position = e.position, radius = 40, limit = 1 } > 0 }
  if e.type == "train-stop" then q.nombre = e.backer_name; if e.trains_limit < 1000 then q.limite = e.trains_limit end end
  if e.type == "inserter" then q.pickup = { e.pickup_position.x - q.x, e.pickup_position.y - q.y }; q.drop = { e.drop_position.x - q.x, e.drop_position.y - q.y } end
  if e.type == "container" then local i = e.get_inventory(defines.inventory.chest); if i.supports_bar() and i.get_bar() <= #i then q.tope = i.get_bar() end; q.carbon = tren.es_carbon(e) or nil end
  if e.type == "mining-drill" then q.calidad = e.quality.name end
  q.id = e.unit_number; if sirve(e.surface, q) then l[#l + 1] = q; if #l > 10000 then table.remove(l, 1) end else inutil(q) end
  if not q.enemigo then return end
  local a = storage.ataques or {}; storage.ataques = a; a[#a + 1] = { q.x, q.y, game.tick, ev.cause and ev.cause.valid and ev.cause.force.name == "enemy" and ev.cause.name or nil }; if #a > 300 then table.remove(a, 1) end
  -- Cuántas veces vuelven a cada sitio: más de 5 minutos sin perder nada allí separan un ataque del siguiente.
  local z = storage.sitios or {}; storage.sitios = z; local k = FL(q.x / 32) .. "," .. FL(q.y / 32); local v = z[k] or {}; z[k] = v; local u = v[#v]
  if u and game.tick - u[2] < 18000 then u[2] = game.tick; u[3] = u[3] + 1 else v[#v + 1] = { game.tick, game.tick, 1 } end; if #v > 40 then table.remove(v, 1) end
end)
for _, n in pairs{ "on_player_mined_entity", "on_robot_mined_entity" } do script.on_event(defines.events[n], function(ev) tren.perdida(ev.entity) end, { { filter = "type", type = "straight-rail" }, { filter = "type", type = "half-diagonal-rail" }, { filter = "type", type = "curved-rail-a" }, { filter = "type", type = "curved-rail-b" }, { filter = "type", type = "rail-signal" }, { filter = "type", type = "rail-chain-signal" } }) end
-- Y se deja su fantasma, para que nada ocupe el sitio y lo puedan reponer los robots. Si el juego ya pone el suyo, vale ese.
script.on_event(defines.events.on_post_entity_died, function(ev)
  local g, q = ev.ghost, nil; if ev.force and not ev.unit_number then return end
  if storage.sin_fantasma and ev.unit_number and storage.sin_fantasma[ev.unit_number] then storage.sin_fantasma[ev.unit_number] = nil; if g and g.valid then g.destroy() end return end
  for i = #(storage.caidos or {}), 1, -1 do if storage.caidos[i].id == ev.unit_number then q = storage.caidos[i] break end end
  if not q then
    local l = storage.inutiles or {}; for i = #l, math.max(1, #l - 50), -1 do if g and g.valid and l[i].x == ev.position.x and l[i].y == ev.position.y then g.destroy() return end end
    return end
  if q.tipo == "locomotive" or q.tipo == "cargo-wagon" or q.tipo == "fluid-wagon" then if g and g.valid then g.destroy() end; return end
  if not (g and g.valid) then
    pon_fantasma(game.surfaces[ev.surface_index], q)
  end
end)
-- Una pieza nuestra que no está, con su fantasma en el suelo, falta aunque no conste en la lista (en un ataque enorme se caen las más antiguas): se vuelve a apuntar con lo que sabe el fantasma.
local function recuerda_fantasmas(s, f)
  local G = s.find_entities_filtered{ type = "entity-ghost", force = f }; if #G == 0 then return end
  local clave = function(n, x, y, dir) return n .. x .. "," .. y .. (n == "straight-rail" and "d" .. (dir or 0) % 8 or "") end
  local l, ya, sueltos = storage.caidos or {}, {}, {}; for _, q in pairs(l) do ya[clave(q.name, q.x, q.y, q.dir)] = true end
  for _, g in pairs(G) do if not ya[clave(g.ghost_name, g.position.x, g.position.y, g.direction)] then sueltos[#sueltos + 1] = g end end
  if #sueltos == 0 then return end
  local mias = {}; for _, F in pairs(registro()) do for _, p in pairs(F.piezas or {}) do mias[p[1] .. p[2] .. "," .. p[3]] = true end end
  local v = {}
  for _, g in pairs(sueltos) do local x, y = g.position.x, g.position.y
    if mias[g.ghost_name .. x .. "," .. y] then
      local q = { name = g.ghost_name, tipo = g.ghost_type, x = x, y = y, dir = g.direction, tick = 0, id = 0, enemigo = g.ghost_type ~= "land-mine" }
      if q.tipo == "assembling-machine" then pcall(function() local r = g.get_recipe(); q.recipe = r and r.name end) end
      if q.tipo == "underground-belt" then pcall(function() q.boca = g.belt_to_ground_type end) end
      if q.tipo == "inserter" then pcall(function() local a, b = g.pickup_position, g.drop_position; q.pickup = { a.x - x, a.y - y }; q.drop = { b.x - x, b.y - y } end) end
      if q.tipo == "mining-drill" then pcall(function() q.calidad = g.quality.name end) end
      v[#v + 1] = q
    end end
  if #v > 0 then for _, q in ipairs(l) do v[#v + 1] = q end storage.caidos = v end
end
-- Lo que sigue faltando: si alguien ya ha puesto algo en ese sitio, se olvida.
local function caidos(s, f, d)
  recuerda_fantasmas(s, f)
  local l, hay = {}, {}; local pasa = { ["straight-rail"] = 1, ["entity-ghost"] = 1, ["tile-ghost"] = 1, ["land-mine"] = 1, character = 1, ["construction-robot"] = 1, ["logistic-robot"] = 1, ["item-request-proxy"] = 1 }
  for _, q in pairs(storage.caidos or {}) do
    local libre = q.tipo ~= "locomotive" and q.tipo ~= "cargo-wagon" and q.tipo ~= "fluid-wagon"
    if libre and not sirve(s, q) then libre = false; sin_fantasma(s, f, q.name, q.x, q.y); inutil(q) end      -- se agotó después
    if libre then
      local p = prototypes.entity[q.name]; local rail = q.tipo and q.tipo:find("rail")
      local w, h = p and math.max(.2, p.tile_width / 2 - .15) or .3, p and math.max(.2, p.tile_height / 2 - .15) or .3
      if not rail and (q.dir or 0) % 8 == 4 then w, h = h, w end
      for _, e in pairs(s.find_entities_filtered(rail and { position = { q.x, q.y }, radius = .3, force = f } or { area = { { q.x - w, q.y - h }, { q.x + w, q.y + h } }, force = f })) do
        if e.name == q.name and (e.type ~= "straight-rail" or e.direction == q.dir) or not pasa[e.type] and q.tipo ~= "straight-rail" and not (q.tipo == "splitter" and e.type == "transport-belt" and e.direction == q.dir) then libre = false end
      end
    end
    local k = q.name .. q.x .. "," .. q.y .. (q.tipo == "straight-rail" and "d" .. (q.dir or 0) % 8 or "")
    if libre and not (d.olvida and d.olvida[q.name .. q.x .. "," .. q.y]) then
      if hay[k] then l[hay[k]] = q else l[#l + 1] = q; hay[k] = #l end
    end
  end
  storage.caidos = l; local a = {}; for _, q in pairs(storage.ataques or {}) do if game.tick - q[3] < 72000 then a[#a + 1] = q end end; local si = {}; for k, v in pairs(storage.sitios or {}) do while v[1] and game.tick - v[1][2] > 648000 do table.remove(v, 1) end; if not v[1] then storage.sitios[k] = nil else si[#si + 1] = { k, v } end end
  return { l = l, ataques = a, sitios = si, inutiles = storage.inutiles or {} }
end

local function torretas(s, f, d)
  local l, vis, n, m, v, k, sin_luz, fluidos = {}, {}, 0, 0, 0, 0, 0, {}
  local tipo = d.tipo or "ammo-turret"
  if d.en then for _, p in pairs(d.en) do for _, e in pairs(s.find_entities_filtered{ force = f, type = tipo, position = p, radius = .3 }) do if not vis[e.unit_number or e] then vis[e.unit_number or e] = true; l[#l + 1] = e end end end
  else l = s.find_entities_filtered{ force = f, type = tipo, area = d.area } end
  if tipo == "land-mine" then return { n = #l } end
  for _, e in pairs(l) do
    n = n + 1; k = k + (e.kills or 0)
    if tipo == "ammo-turret" then local c = e.get_inventory(defines.inventory.turret_ammo).get_item_count(); m = m + c; if c < 3 then v = v + 1 end
    elseif tipo == "fluid-turret" then local c = e.get_fluid(1); if c and c.amount > 0 then fluidos[c.name] = (fluidos[c.name] or 0) + 1 else v = v + 1 end
    elseif not e.is_connected_to_electric_network() or e.status == defines.entity_status.no_power or e.energy <= 0 then sin_luz = sin_luz + 1 end
  end
  return { n = n, balas = m, vacias = v, muertos = k, sin_luz = sin_luz, fluidos = fluidos }
end

-- Meter objetos a mano en laboratorios, calderas, hornos o silos.
local rango_bala = { ["firearm-magazine"] = 1, ["piercing-rounds-magazine"] = 2, ["uranium-rounds-magazine"] = 3 }
local function mete(s, f, d)
  local l, n = {}, 0
  if d.en then for _, p in pairs(d.en) do for _, e in pairs(s.find_entities_filtered{ force = f, type = d.tipos, position = p, radius = .3 }) do l[#l + 1] = e end end
  elseif d.parada then l = tren.carbon(s, d.parada, d.carbon); if #l == 0 then l = tren.locomotoras(s, d.parada) else for _, e in pairs(tren.locomotoras(s, d.parada)) do if e.get_fuel_inventory().is_empty() then l[#l + 1] = e end end end else for _, e in pairs(s.find_entities_filtered{ force = f, type = d.tipos, area = d.area }) do l[#l + 1] = e end end
  local g, hueco, llena, mejor, sin_sitio, cambia = {}, 0, false, false, false, {}
  local comb = (prototypes.item[d.objeto] and prototypes.item[d.objeto].fuel_value or 0) > 0
  local function entrada(e) return e.type == "rocket-silo" and e.get_inventory(defines.inventory.crafter_input) or e.type == "ammo-turret" and e.get_inventory(defines.inventory.turret_ammo) or e end
  local function cuenta(e) return cambia[e] and 0 or entrada(e).get_item_count(d.objeto) end
  for _, e in pairs(l) do
    local inv = entrada(e)
    if inv.can_insert{ name = d.objeto, count = 1 } then
      g[#g + 1] = e
      if e.type == "ammo-turret" then hueco = hueco + inv.get_insertable_count(d.objeto) end
    elseif d.cambia and e.name == "gun-turret" and rango_bala[d.objeto] and inv[1].valid_for_read and rango_bala[inv[1].name] and inv[1].name ~= d.objeto then
      local p = inv[1]
      if rango_bala[d.objeto] < rango_bala[p.name] and p.count >= 5 then mejor = true
      elseif bolsa().get_insertable_count{ name = p.name, quality = p.quality.name } < p.count then sin_sitio = true
      else cambia[e] = true; g[#g + 1] = e; hueco = hueco + prototypes.item[d.objeto].stack_size end
    elseif inv.get_item_count(d.objeto) > 0 or (e.type == "ammo-turret" and not inv.is_empty()) or (e.type == "container" and not e.get_inventory(defines.inventory.chest).is_empty()) or (comb and e.get_fuel_inventory() and not e.get_fuel_inventory().is_empty()) then
      llena = true
    end
  end
  if d.mira then return { sitios = #l, caben = #g, hueco = hueco, llena = llena, mejor = mejor, sin_sitio = sin_sitio } end
  local hay = d.pagado and d.cantidad or math.min(d.cantidad, materiales(s, f)[d.objeto] or 0)
  if d.por_torreta then hay = math.min(hay, #g * d.por_torreta) end
  local u, toc, dev = {}, {}, {}; for _, e in pairs(g) do u[#u + 1] = e end
  while n < hay and #u > 0 do      -- primero en las más vacías, y lo que no quepa en una pasa a las que aún tengan hueco
    table.sort(u, function(a, b) return cuenta(a) < cuenta(b) end)
    local m, j = cuenta(u[1]), 1
    while j < #u and cuenta(u[j + 1]) == m do j = j + 1 end
    local meta = j < #u and math.min(hay - n, j * (cuenta(u[j + 1]) - m)) or (hay - n)
    local sig, dado = {}, 0
    for i = 1, j do
      local e = u[i]; local inv = entrada(e); local k = math.min(math.ceil((meta - dado) / (j - i + 1)), meta - dado)
      if k > 0 and cambia[e] then
        local p = inv[1]; local nombre, total = p.name, p.count
        local vuelto = bolsa().get_insertable_count{ name = nombre, quality = p.quality.name } >= total and bolsa().insert(p) or 0
        if vuelto == total then p.clear(); cambia[e] = nil
        else if vuelto > 0 then p.count = total - vuelto end; sin_sitio = true; k = 0 end
        if vuelto > 0 then dev[nombre] = (dev[nombre] or 0) + vuelto end
      end
      local c = k > 0 and inv.insert{ name = d.objeto, count = k } or 0
      n = n + c; dado = dado + c; if c > 0 then toc[e.unit_number or e] = true end
      if c == k and inv.can_insert{ name = d.objeto, count = 1 } then sig[#sig + 1] = e end
    end
    for i = j + 1, #u do sig[#sig + 1] = u[i] end
    u = sig
  end
  local sit, todas = 0, true; for _ in pairs(toc) do sit = sit + 1 end
  for _, e in pairs(g) do if entrada(e).can_insert{ name = d.objeto, count = 1 } then todas = false break end end
  if n > 0 and not d.pagado then cobra(s, f, { [d.objeto] = n }) end
  if n > 0 and d.parada then tren.combustible(s, d, d.objeto) end
  if d.pagado and n < d.cantidad then bolsa().insert{ name = d.objeto, count = d.cantidad - n } end      -- lo pagado que no cupo vuelve
  return { n = n, sitios = sit, presentes = #l, llena = todas and not sin_sitio, devuelto = dev, sin_sitio = sin_sitio }
end

local function estado_ataque(s, f, d)
  if d.tanques then return tanques.estado() end
  local v, cb, r, u = 0, 0, 0, 0
  for id, e in pairs(storage.ataque or {}) do
    if e and e.valid and e.name ~= "tank" then
      v = v + 1
      if e.get_inventory(defines.inventory.turret_ammo).get_item_count() > 0 then cb = cb + 1 end
      if r == 0 and s.count_entities_filtered{ force = "enemy", type = { "unit", "turret", "unit-spawner" }, position = e.position, radius = 18, limit = 1 } > 0 then r = 1 end
      if u == 0 and s.count_entities_filtered{ force = "enemy", type = "unit", position = e.position, radius = 18, limit = 1 } > 0 then u = 1 end
    elseif not (e and e.valid) then storage.ataque[id] = nil end
  end
  return { v = v, cb = cb, r = r, u = u }
end

local function recoge_ataque(s, f, d)
  if d.tanques then return tanques.fin() end
  local b, n, antes, desp, dev = bolsa(), 0, {}, {}, {}
  for _, i in pairs(b.get_contents()) do if i.quality == "normal" then antes[i.name] = (antes[i.name] or 0) + i.count end end
  local a = storage.ataque or {}; storage.ataque = {}
  for id, e in pairs(a) do
    if e and e.valid and e.force == f then
      if e.name == "tank" then storage.ataque[id] = e
      elseif e.mine{ inventory = b, force = true, raise_destroyed = true } then n = n + 1 else e.destroy{ raise_destroy = true } end
    end
  end
  if d.fin and not next(storage.ataque) then storage.ataque = nil; storage.sin_fantasma = nil end
  for _, i in pairs(b.get_contents()) do if i.quality == "normal" then desp[i.name] = (desp[i.name] or 0) + i.count end end
  for k, v in pairs(desp) do local dif = v - (antes[k] or 0); if dif > 0 then dev[k] = dif end end
  return { n = n, devuelto = dev }
end

local function mano(hechas, tiempos)
  local ahora, l, n, s = game.tick, {}, {}, {}; local desde = ahora - 216000
  for _, q in ipairs(storage.mano or {}) do
    if q.fin > desde then
      l[#l + 1] = q; local parte = math.min(1, (q.fin - desde) / math.max(1, q.fin - q.ini))
      for i, t in pairs(q.tiempos) do s[i] = (s[i] or 0) + t * parte; n[i] = (n[i] or 0) + q.hechas[i] * parte end
    end
  end
  if tiempos and next(tiempos) then
    local total = 0; for _, t in pairs(tiempos) do total = total + t end
    l[#l + 1] = { ini = ahora - total * 60, fin = ahora, hechas = hechas, tiempos = tiempos }
  end
  storage.mano = l; local total = 0; for _, t in pairs(s) do total = total + t end
  return { segundos = total, hechas = n, tiempos = s }
end

local function con(fn) return function(j)
  local d = helpers.json_to_table(j or "{}")
  return helpers.table_to_json(fn(game.surfaces[d.superficie or "nauvis"], game.forces[d.fuerza or "player"], d))
end end

remote.add_interface("companero_ia", {
  planos = con(function(s, f, d) return planoteca.lista(d) end), pon_plano = con(function(s, f, d) return planoteca.pon(s, f, d, limpia) end), quita_plano = con(planoteca.quita), vale_plano = con(function() return planoteca.vale(script) end), ficha = con(function(s, f, d) return planoteca.ficha(d) end),
  zona = con(terreno.zona), cabe = con(terreno.cabe), piezas = con(piezas), desmonta = con(desmonta), recoge = con(recoge), caidos = con(caidos), torretas = con(torretas), quien_fluido = con(quien_fluido), luz = con(luz), atasco = con(atasco), restos = con(restos), estado_ataque = con(estado_ataque), recoge_ataque = con(recoge_ataque), fabrica = con(fabrica), mete = con(mete),
  plan_tanques = con(tanques.plan), coloca_tanques = con(tanques.coloca), activa_tanques = con(tanques.activa),
  tren = con(function(s, f, d) return tren.poner(s, f, d, materiales, cobra, bolsa()) end), revisa_tren = con(tren.revisa), cabe_todo = con(tren.cabe_todo), semaforos_antes = con(tren.semaforos_antes), cambia_semaforos = con(function(s, f, d) return tren.cambia_semaforos(s, f, d, bolsa(), cobra) end), quita_tren = con(function(s, f, d) return tren.quitar(s, d, bolsa()) end),
  repara_trenes = con(function(s, f, d) return tren.repara(s, f, d, bolsa()) end),
  materiales = con(function(s, f) return materiales(s, f) end),
  cobra = con(function(s, f, d) local r = cobra(s, f, d.q, d.tanques); local b = bolsa() for i, n in pairs(d.sale or {}) do local k = b.insert{ name = i, count = n } if k < n then for _, e in pairs(cofres(s, f)) do if k >= n then break end k = k + e.insert{ name = i, count = n - k } end end end if d.tiempos then mano(d.cuenta, d.tiempos) end return { falta = r.falta, salud = r.salud, nuevas = apunta(s, f, d.cuenta or {}) } end),
  mano = con(function() return mano() end),
  -- En un mapa recién creado, sin jugadores, se explora el principio como haría uno al llegar.
  empieza = con(function(s, f)
    bolsa(); if #game.players > 0 or storage.explorado then return { ok = true } end
    storage.explorado = true; s.request_to_generate_chunks({ 0, 0 }, 9); s.force_generate_chunk_requests(); f.chart(s, { { -280, -280 }, { 280, 280 } }); return { ok = true, nuevo = true }
  end),
  -- Para comparar partidas: trabajo de laboratorio hecho (minutos de un laboratorio normal) y frascos gastados en total.
  medida = con(function(s, f)
    local t = 0
    for _, x in pairs(f.technologies) do if not x.prototype.research_trigger then
      local p = x.researched and 1 or (f.current_research and f.current_research.name == x.name and f.research_progress or x.saved_progress or 0)
      t = t + p * x.research_unit_count * x.research_unit_energy / 3600
    end end
    local q = {}; for n, c in pairs(f.get_item_production_statistics(s).output_counts) do if n:find("science%-pack$") then q[n] = c end end
    return { tick = game.tick, trabajo = t, frascos = q }
  end),
  explorado = function() return storage.explorado or false end,
  hecho = function() return storage.hecho or {} end,
  escaneos = function() return storage.escaneos or 0 end,
  -- El registro de fábricas viaja dentro de la propia partida guardada.
  registro = function(j) if j then storage.registro = j end return storage.registro or "{}" end,
  -- Los nombres de los yacimientos, y con cuánto mineral se vieron por primera vez.
  yacimientos = function(j) if j then storage.yacimientos = j end return storage.yacimientos or "{}" end,
  -- Segunda opinión sobre las cuentas, si está instalado el mod de la calculadora.
  calcular = con(function(s, f, d)
    return calculadora and calculadora(s, f, d) or { error = "no calculator" }
  end),
})

-- Sin jugadores dentro, los radares trabajan pero el juego no destapa el mapa: en un mapa nuevo cuenta como visto lo generado, así que se genera lo que escanean.
script.on_event(defines.events.on_sector_scanned, function(e)
  storage.escaneos = (storage.escaneos or 0) + 1
  if storage.explorado and #game.connected_players == 0 and e.radar.valid and e.radar.surface.name == "nauvis" then e.radar.surface.request_to_generate_chunks({ e.chunk_position.x * 32 + 16, e.chunk_position.y * 32 + 16 }, 0) end
end)
