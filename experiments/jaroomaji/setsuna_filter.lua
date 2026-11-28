-- Sandbox only. Reuses the schema's existing romaji rules; a missing backend is a no-op.
local M = {}
local models = {}

function M.init(env)
  local cfg = env.engine.schema.config
  local lib = cfg:get_string('setsuna/library')
  local manifest = cfg:get_string('setsuna/manifest')
  if not lib or not manifest then return end
  local id = lib .. '\0' .. manifest
  if models[id] == nil then
    local ok, session = pcall(function()
      return assert(package.loadlib(lib, 'luaopen_jaroomaji_setsuna'))().open(manifest)
    end)
    models[id] = ok and session or false
  end
  local projection = Projection()
  if env.engine.schema.config:get_list('translator/preedit_format') and
      projection:load(cfg:get_list('translator/preedit_format')) then
    env.projection = projection
    env.decoder = models[id]
  end
end

function M.func(input, env)
  local ctx = env.engine.context
  local keys = ctx.input
  -- Pass through without lookahead when the backend is unavailable or input is ineligible.
  if not env.decoder or #keys < 8 or #keys > 240 or ctx:get_option('ascii_mode') or
      not keys:match('^[a-z-]+$') or not keys:match('[aeioun-]$') then
    for c in input:iter() do yield(c) end
    return
  end
  local iter, state, var = input:iter()
  local first = iter(state, var)
  -- Preserve explicit abbreviations and learned phrases.
  if first and (first.start ~= 0 or first.type == 'jp_shortcut' or first.type == 'user_phrase') then
    if first then yield(first) end
    if first then for c in iter, state, first do yield(c) end end
    return
  end
  local reading = env.projection:apply(keys)
  if reading ~= env.last_reading then
    env.last_reading = reading
    local ok, results = pcall(env.decoder.convert, env.decoder, reading)
    env.last_results = ok and results or nil
  end
  local emitted = {}
  for _, text in ipairs(env.last_results or {}) do
    if not emitted[text] and text ~= '' then
      local c = Candidate('jp_setsuna', 0, #keys, text, '〔神经转换〕')
      c.preedit = reading
      emitted[text] = true
      yield(c)
    end
  end
  if first and not (first._end == #keys and emitted[first.text]) then yield(first) end
  if first then
    for c in iter, state, first do
      if c._end ~= #keys or not emitted[c.text] then yield(c) end
    end
  end
end
return M
