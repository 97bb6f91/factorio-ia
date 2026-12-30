-- Ojos para la IA: resume una zona del mapa y responde si algo cabe. Nunca informa de zonas sin explorar.
local M = {}
-- Suelos donde no se construye. Lava y vacío solo existen con Space Age.
local LIQUIDO = {}
for _, n in pairs { "water_tile", "lava_tile", "empty_space", "out_of_map" } do if prototypes.collision_layer[n] then LIQUIDO[#LIQUIDO + 1] = n end end
local DURO, MENA, BLANDO = 2, 1, 0   -- 2: no se puede construir; 1: se puede, pero taparía mineral

-- Factorio no revela el mapa hasta que entra un jugador. En un mapa nuevo ('storage.explorado') se da por visto el trozo generado al empezar.
local function conoce(s, f, c, todo) if todo or storage.explorado then return s.is_chunk_generated(c) end return f.is_chunk_charted(s, c) end

local function lee(s, f, cx, cy, r, todo, aparta_minas)
  local x0, y0, n = math.floor(cx) - r, math.floor(cy) - r, 2 * r
  local g, minas = {}, {}; for _, p in ipairs(aparta_minas or {}) do minas[p[1] .. "," .. p[2]] = true end
  for i = 0, n * n - 1 do g[i] = 0 end
  local function pon(x, y, v) local a, b = x - x0, y - y0 if a >= 0 and b >= 0 and a < n and b < n and g[b * n + a] < v then g[b * n + a] = v end end
  local function caja(b, v) for y = math.floor(b.left_top.y + .01), math.ceil(b.right_bottom.y - .01) - 1 do for x = math.floor(b.left_top.x + .01), math.ceil(b.right_bottom.x - .01) - 1 do pon(x, y, v) end end end
  -- La caja de un acantilado viene sin girar, con su giro aparte: se marcan las casillas que toca ya girada (ejes separadores).
  local function girada(b, v)
    local w = (b.orientation or 0) * 2 * math.pi
    if w == 0 then return caja(b, v) end
    local mx, my, hx, hy = (b.left_top.x + b.right_bottom.x) / 2, (b.left_top.y + b.right_bottom.y) / 2, (b.right_bottom.x - b.left_top.x) / 2, (b.right_bottom.y - b.left_top.y) / 2
    local c, z, m = math.cos(w), math.sin(w), .4     -- m: medio lado de una cinta, la pieza de una casilla que más ocupa
    local ac, az = math.abs(c), math.abs(z)
    local ex, ey = hx * ac + hy * az, hx * az + hy * ac
    for y = math.floor(my - ey) - 1, math.ceil(my + ey) do for x = math.floor(mx - ex) - 1, math.ceil(mx + ex) do
      local dx, dy = x + .5 - mx, y + .5 - my
      if math.abs(dx) < ex + m and math.abs(dy) < ey + m and math.abs(dx * c + dy * z) < hx + m * (ac + az) and math.abs(dy * c - dx * z) < hy + m * (ac + az) then pon(x, y, v) end
    end end
  end
  local area = { { x0, y0 }, { x0 + n, y0 + n } }
  local o = { x0 = x0, y0 = y0, n = n, g = g, sin_explorar = 0, agua = 0, arboles = {}, rocas = {}, acantilados = 0, minerales = {}, enemigos = {}, propios = {}, nombres = {}, nidos = {} }
  for y = math.floor(y0 / 32), math.floor((y0 + n - 1) / 32) do for x = math.floor(x0 / 32), math.floor((x0 + n - 1) / 32) do
    if not conoce(s, f, { x, y }, todo) then o.sin_explorar = o.sin_explorar + 1
      for b = 0, 31 do for a = 0, 31 do pon(x * 32 + a, y * 32 + b, 2) end end end end end
  local visto = function(p) return conoce(s, f, { math.floor(p.x / 32), math.floor(p.y / 32) }, todo) end
  for _, t in pairs(s.find_tiles_filtered { area = area, collision_mask = LIQUIDO }) do
    if visto(t.position) then o.agua = o.agua + 1; pon(t.position.x, t.position.y, 2)
      local d = (t.position.x - cx) ^ 2 + (t.position.y - cy) ^ 2
      if not o.agua_d or d < o.agua_d then o.agua_d = d; o.agua_cerca = { x = t.position.x, y = t.position.y } end end end
  for _, e in pairs(s.find_entities(area)) do
    if e.valid and visto(e.position) then
      local t, p = e.type, e.position
      if t == "tree" then o.arboles[#o.arboles + 1] = p
      elseif t == "simple-entity" then o.rocas[#o.rocas + 1] = p
      elseif t == "entity-ghost" or t == "tile-ghost" then
        if t == "entity-ghost" and e.force == f then     -- lo que ya está planeado también ocupa sitio
          local q = "ghost of " .. e.ghost_name
          if not minas[p.x .. "," .. p.y] or e.ghost_type ~= "land-mine" then caja(e.bounding_box, 2) end
          o.nombres[#o.nombres + 1] = { n = q, b = e.bounding_box }; o.propios[q] = (o.propios[q] or 0) + 1
        end
      elseif t == "cliff" then o.acantilados = o.acantilados + 1; girada(e.bounding_box, 2)
      elseif t == "resource" then
        local m = o.minerales[e.name] or { cantidad = 0, casillas = 0, x1 = p.x, x2 = p.x, y1 = p.y, y2 = p.y }
        m.cantidad = m.cantidad + e.amount; if e.prototype.infinite_resource then m.rinde = (m.rinde or 0) + 100 * e.amount / e.prototype.normal_resource_amount end; m.casillas = m.casillas + 1
        m.x1, m.x2, m.y1, m.y2 = math.min(m.x1, p.x), math.max(m.x2, p.x), math.min(m.y1, p.y), math.max(m.y2, p.y)
        o.minerales[e.name] = m; caja(e.bounding_box, 1)     -- un pozo de petróleo ocupa 3x3
      elseif t ~= "character" and t ~= "item-entity" and t ~= "corpse" and t ~= "fish" and t ~= "unit" and e.prototype.collision_mask and next(e.prototype.collision_mask.layers or {}) then
        if t ~= "land-mine" or not minas[p.x .. "," .. p.y] or e.force ~= f then caja(e.bounding_box, 2) end
        local d = (e.force == f) and o.propios or ((t == "unit-spawner" or t == "turret") and o.enemigos) or nil
        if d then d[e.name] = (d[e.name] or 0) + 1 end
        if d == o.enemigos then o.nidos[#o.nidos + 1] = p end
        if e.force == f or d then o.nombres[#o.nombres + 1] = { n = e.name, b = e.bounding_box } end

      end
    end
  end
  return o
end

-- Mayores rectángulos libres, sin solaparse (algoritmo del histograma).
local function huecos(o, cuantos, min)
  local n, g, usados, out = o.n, {}, {}, {}
  for i = 0, n * n - 1 do g[i] = o.g[i] end
  for _ = 1, cuantos do
    local h, best = {}, { a = 0 }
    for x = 0, n do h[x] = 0 end
    for y = 0, n - 1 do
      local pila = {}
      for x = 0, n do
        h[x] = x < n and (g[y * n + x] == 0 and h[x] + 1 or 0) or 0
        local ini = x
        while #pila > 0 and pila[#pila][2] >= h[x] do
          local p = table.remove(pila); ini = p[1]
          local w = x - p[1]
          if w >= min and p[2] >= min and w * p[2] > best.a then best = { a = w * p[2], x = p[1], y = y - p[2] + 1, w = w, h = p[2] } end
        end
        pila[#pila + 1] = { ini, h[x] }
      end
    end
    if best.a == 0 then break end
    for y = best.y, best.y + best.h - 1 do for x = best.x, best.x + best.w - 1 do g[y * n + x] = 3 end end
    out[#out + 1] = { x = best.x + o.x0, y = best.y + o.y0, ancho = best.w, alto = best.h }
  end
  return out
end

local function dentro(l, x, y, w, h) local k = 0 for _, p in pairs(l) do if p.x >= x and p.y >= y and p.x < x + w and p.y < y + h then k = k + 1 end end return k end

-- Casillas hasta el nido o gusano más cercano a un rectángulo.
local function peligro(o, x, y, w, h) local m for _, p in pairs(o.nidos) do
  local a, b = math.max(x - p.x, 0, p.x - x - w), math.max(y - p.y, 0, p.y - y - h); local q = math.floor(math.sqrt(a * a + b * b)) if not m or q < m then m = q end end return m end

function M.zona(s, f, d)
  local o = lee(s, f, d.x, d.y, math.min(d.radio or 48, 96), d.prueba, d.aparta_minas)
  local hs = huecos(o, 5, d.minimo or 8)
  for _, q in pairs(hs) do q.arboles = dentro(o.arboles, q.x, q.y, q.ancho, q.alto); q.rocas = dentro(o.rocas, q.x, q.y, q.ancho, q.alto); q.enemigo = peligro(o, q.x, q.y, q.ancho, q.alto) end
  return { x0 = o.x0, y0 = o.y0, lado = o.n, sin_explorar = o.sin_explorar, agua = o.agua, agua_cerca = o.agua_cerca, acantilados = o.acantilados,
    arboles = #o.arboles, rocas = #o.rocas, minerales = o.minerales, enemigos = o.enemigos, propios = o.propios, huecos = hs }
end

-- ¿Cabe un rectángulo de ancho x alto con la esquina noroeste en x,y? Si no, qué estorba y el sitio válido más cercano.
function M.cabe(s, f, d)
  local w, h, x, y = d.ancho, d.alto, math.floor(d.x), math.floor(d.y)
  local o = lee(s, f, x + w / 2, y + h / 2, math.min(96, math.max(w, h) + 32), d.prueba)
  local n, sum = o.n, {}
  for b = 0, n do sum[b * (n + 1)] = 0; sum[b] = 0 end
  for a = 0, n do sum[a] = 0 end
  for b = 1, n do sum[b * (n + 1)] = 0 for a = 1, n do sum[b * (n + 1) + a] = sum[(b - 1) * (n + 1) + a] + sum[b * (n + 1) + a - 1] - sum[(b - 1) * (n + 1) + a - 1] + (o.g[(b - 1) * n + a - 1] > 0 and 1 or 0) end end
  local function malas(a, b) a, b = a - o.x0, b - o.y0
    if a < 0 or b < 0 or a + w > n or b + h > n then return nil end
    return sum[(b + h) * (n + 1) + a + w] - sum[b * (n + 1) + a + w] - sum[(b + h) * (n + 1) + a] + sum[b * (n + 1) + a] end
  local r = { cabe = malas(x, y) == 0, arboles = dentro(o.arboles, x, y, w, h), rocas = dentro(o.rocas, x, y, w, h), enemigo = peligro(o, x, y, w, h), estorba = {} }
  if not r.cabe then
    local c = { mineral = 0, bloqueado = 0 }
    for b = y, y + h - 1 do for a = x, x + w - 1 do local v = o.g[(b - o.y0) * n + a - o.x0] if v == 1 then c.mineral = c.mineral + 1 elseif v == 2 then c.bloqueado = c.bloqueado + 1 end end end
    r.estorba.casillas_mineral = c.mineral; r.estorba.casillas_bloqueadas = c.bloqueado
    r.estorba.agua = s.count_tiles_filtered { area = { { x, y }, { x + w, y + h } }, collision_mask = LIQUIDO }
    r.estorba.acantilados = s.count_entities_filtered { area = { { x, y }, { x + w, y + h } }, type = "cliff" }
    r.estorba.construcciones = {}
    for _, e in pairs(o.nombres) do if e.b.left_top.x < x + w and e.b.right_bottom.x > x and e.b.left_top.y < y + h and e.b.right_bottom.y > y then r.estorba.construcciones[e.n] = (r.estorba.construcciones[e.n] or 0) + 1 end end
    if r.estorba.agua == 0 and r.estorba.acantilados == 0 and not next(r.estorba.construcciones) then r.estorba.otros = c.bloqueado end
    local best
    for b = o.y0, o.y0 + n - h do for a = o.x0, o.x0 + n - w do if malas(a, b) == 0 then local q = (a - x) ^ 2 + (b - y) ^ 2 if not best or q < best.q then best = { q = q, x = a, y = b } end end end end
    if best then r.mas_cercano = { x = best.x, y = best.y, distancia = math.floor(math.sqrt(best.q) + .5), arboles = dentro(o.arboles, best.x, best.y, w, h), enemigo = peligro(o, best.x, best.y, w, h) } end
  end
  return r
end
return M
