-- Sandbox only. Reuses the schema's existing romaji rules; a missing backend is a no-op.
local M = {}
local models = {}

local function trace(env, keys, status, count)
  if env.route_trace then
    io.stderr:write(('jp-route\t%d\t%s\t%d\n'):format(#keys, status, count or 0))
  end
end

function M.init(env)
  env.route_trace = os.getenv('RIME_SETSUNA_ROUTE_TRACE') == '1'
  local gate_ok, gate = pcall(require, 'context_phrase_gate')
  env.phrase_gate = gate_ok and gate or nil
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
    if cfg:get_string('setsuna/verb_anchor') == 'true' then
      local ok, anchor = pcall(require, 'verb_anchor')
      if ok then
        env.anchor_module = anchor
        env.anchors = anchor.load(rime_api.get_user_data_dir(), projection)
      end
    end
  end
  -- Experimental opt-in. Only the last actual commit in this Rime session;
  -- never read surrounding application text or persist it.
  if env.decoder and cfg:get_string('setsuna/committed_context') == 'true' then
    env.commit_conn = env.engine.context.commit_notifier:connect(function(ctx)
      local text = ctx:get_commit_text() or ''
      local tail = #text > 96 and text:sub(-96):gsub('^[\128-\191]+', '') or text
      env.left_context = not ctx:get_option('ascii_mode') and tail:find('[\227-\233][\128-\191][\128-\191]') and tail or ''
      env.last_reading, env.last_context, env.last_results = nil, nil, nil
    end)
  end
end

function M.fini(env)
  if env.commit_conn then env.commit_conn:disconnect() end
end

function M.func(input, env)
  local ctx = env.engine.context
  local keys = ctx.input
  -- Pass through without lookahead when the backend is unavailable or input is ineligible.
  if not env.decoder or #keys < 8 or #keys > 240 or ctx:get_option('ascii_mode') or
      not keys:match('^[a-z-]+$') or not keys:match('[aeioun-]$') then
    trace(env, keys, env.decoder and 'ineligible' or 'no-decoder')
    for c in input:iter() do yield(c) end
    return
  end
  local iter, state, var = input:iter()
  local first = iter(state, var)
  -- Preserve explicit abbreviations and learned phrases.
  if first and (first.start ~= 0 or first.type == 'jp_shortcut' or first.type == 'user_phrase') then
    trace(env, keys, 'preserved-source')
    if first then yield(first) end
    if first then for c in iter, state, first do yield(c) end end
    return
  end
  local reading = env.projection:apply(keys)
  local context = env.left_context or ''
  if reading ~= env.last_reading or context ~= env.last_context then
    env.last_reading, env.last_context = reading, context
    local ok, results = pcall(env.decoder.convert, env.decoder, reading, context)
    env.last_results = ok and results or nil
  elseif not env.last_results then
    -- Repeated rendering may collect a completed exact-reading result, but
    -- never submits another blocking request for a timed-out key.
    local ok, results = pcall(env.decoder.poll, env.decoder, reading, context)
    env.last_results = ok and results or nil
  end
  if env.phrase_gate and env.last_results then
    env.last_results = env.phrase_gate.promote(env.last_results)
  end
  local count = env.last_results and #env.last_results or 0
  trace(env, keys, count > 0 and 'model' or 'fallback', count)
  local emitted = {}
  if first and first.start == 0 and first._end == #keys and env.anchors and
      env.anchor_module.supported_source(env.anchors, reading, first.text, env.last_results) then
    emitted[first.text] = true
    yield(first)
  end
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
