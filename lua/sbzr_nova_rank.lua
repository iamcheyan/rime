-- Opt-in filter for an isolated SBZR scheme. Missing model/module => unchanged candidates.
local M = {}
local shared = {}
local limit = 12
local sentence = require('sbzr_nova_sentence')
local function diag(env, message)
  if not env.model_diagnostic then return end
  local path = env.model_diagnostic
  local file = io.open(path, 'a')
  if file then file:write(os.date('!%Y-%m-%dT%H:%M:%SZ'), '\t', message, '\n'); file:close() end
end
local function path_join(dir, name)
  if dir:sub(-1) == '/' or dir:sub(-1) == '\\' then return dir .. name end
  return dir .. '/' .. name
end

local function preload_runtime(dir, report)
  -- Windows does not search the directory of a DLL loaded by package.loadlib.
  -- Pin the adjacent LLVM-MinGW runtimes before opening our native module.
  for _, name in ipairs({'libunwind.dll', 'libc++.dll'}) do
    local path = path_join(dir, name)
    local probe = io.open(path, 'rb')
    if probe then
      probe:close()
      local ok, result = pcall(package.loadlib, path, '*')
      if not ok or not result then report('runtime_load_failed\t' .. path .. '\t' .. tostring(result))
      else report('runtime_load_ok\t' .. path) end
    end
  end
end

local function eligible(c, n)
  if c.start ~= 0 or c._end ~= n or c.type == 'zdy' then return false end
  local chars = 0
  for ch in c.text:gmatch('[\228-\233][\128-\191][\128-\191]') do
    local a, b, d = ch:byte(1, 3)
    local cp = (a - 224) * 4096 + (b - 128) * 64 + d - 128
    if cp < 0x4e00 or cp > 0x9fff then return false end
    chars = chars + 1
  end
  return chars >= 4 and chars <= 32 and chars * 3 == #c.text
end

function M.init(env)
  sentence.init(env)
  local cfg = env.engine.schema.config
  local switches = cfg:get_list('switches')
  if switches then
    for i = 0, switches.size - 1 do
      local path = 'switches/@' .. i
      if cfg:get_string(path .. '/name') == 'sbzr_nova_on' then
        local label = cfg:get_string(path .. '/states/@1')
        local name = label and label:match('^(.+) 开$')
        if name then env.model_comment = '〔' .. name .. '〕' end
        break
      end
    end
  end
  env.chat_profile = cfg:get_string('sbzr_nova/profile') == 'chat_trial'
  env.model_diagnostic = os.getenv('RIME_MODEL_DIAGNOSTIC_LOG')
  diag(env, 'filter_init')
  local lib = cfg:get_string('sbzr_nova/library')
  local model = cfg:get_string('sbzr_nova/model')
  local lua_host
  if not lib or not model then
    local root = rime_api.get_user_data_dir() .. '/sbzr-nova-local/'
    local runtime = io.open(root .. 'runtime.txt', 'r')
    if runtime then
      local module = runtime:read('*l')
      lua_host = runtime:read('*l')
      runtime:close()
      if module and module:match('^sbzr_nova_native%-%x+%.%a+$') then
        lib = lib or (root .. module)
        model = model or (root .. 'gpt2.gguf')
      end
    end
  end
  if not lib or not model then diag(env, 'missing_runtime'); return end
  local module_dir = lib:match('^(.*)[/\\][^/\\]+$')
  if module_dir then preload_runtime(module_dir, function(message) diag(env, message) end) end
  local threads = env.chat_profile and 6 or 4
  local key = lib .. '\0' .. model .. '\0' .. threads
  if shared[key] == nil then
    shared[key] = false
    -- Fcitx may load its Rime addon locally; publish its Lua symbols before opening our module.
    if lua_host and lua_host ~= '' and not package.loadlib(lua_host, '*') then diag(env, 'lua_host_load_failed\t' .. lua_host); return end
    local open, open_error = package.loadlib(lib, 'luaopen_sbzr_nova_native')
    if not open then diag(env, 'module_load_failed\t' .. tostring(open_error)); return end
    local ok, scorer = pcall(function() return open().load(model, threads) end)
    if ok and scorer then shared[key] = scorer; diag(env, 'model_load_ok\t' .. model) else diag(env, 'model_load_failed\t' .. tostring(scorer)) end
  end
  env.nova = shared[key]
  diag(env, env.nova and 'scorer_ready' or 'scorer_unavailable')
end

M.fini = sentence.fini

function M.func(input, env)
  local code = env.engine.context.input
  if not env.nova or not env.engine.context:get_option('sbzr_nova_on') or #code < 4 or #code % 2 ~= 0 or not code:match('^[a-z]+$') then
    for c in input:iter() do yield(c) end
    return
  end
  local first, positions, texts, seen = {}, {}, {}, {}
  local long = #code >= 8 and #code % 2 == 0
  local late_limit = env.chat_profile and 6 or 4
  local score_limit = long and (#code <= 16 and limit or late_limit) or limit
  local per_shape = env.chat_profile and #code <= 12 and 3 or 2
  local function flush()
    if long and #texts > 0 then
      local shapes = {}
      for _, row in ipairs(sentence.decode(code, env)) do
        if #texts >= score_limit then break end
        if #row.text >= 12 and not seen[row.text] and (shapes[row.shape] or 0) < per_shape then
          shapes[row.shape] = (shapes[row.shape] or 0) + 1
          seen[row.text] = true
          first[#first + 1] = Candidate('nova_sentence', 0, #code, row.text, '〔组句〕')
          positions[#positions + 1] = #first
          texts[#texts + 1] = row.text
        end
      end
    end
    if #texts > 1 then
      local ok, scores = pcall(env.nova.score, env.nova, texts)
      if not ok then diag(env, 'score_failed\t' .. tostring(scores)) end
      if ok and type(scores) == 'table' then
        local values = {}
        for i = 1, #scores do values[#values + 1] = tostring(scores[i]) end
        diag(env, 'score_ok\t' .. tostring(#texts) .. '\t' .. table.concat(values, ','))
        local best = 1
        for i = 2, #texts do
          if scores[i] and scores[best] and scores[i] > scores[best] then
            best = i
          end
        end
        local p = positions[best]
        if p > 1 and scores[best] - scores[1] >= 0.35 then
          -- ShadowCandidate keeps the genuine candidate for Rime learning.
          local c = first[p]
          yield(ShadowCandidate(c, c.type, c.text, env.model_comment or c.comment))
        else
          p = 1
          yield(first[1])
        end
        if not long then
          for i, c in ipairs(first) do if i ~= p then yield(c) end end
          return
        end
        -- Keep full-sentence alternatives together before partial candidates.
        local emitted = {}
        local order = {}
        for j, i in ipairs(positions) do
          emitted[i] = true
          if i ~= p then order[#order + 1] = j end
        end
        table.sort(order, function(a, b)
          if scores[a] ~= scores[b] then return scores[a] > scores[b] end
          return a < b
        end)
        for _, j in ipairs(order) do yield(first[positions[j]]) end
        for i, c in ipairs(first) do
          if not emitted[i] then yield(c) end
        end
        return
      end
    end
    for _, c in ipairs(first) do yield(c) end
  end
  local passthrough = false
  for c in input:iter() do
    if passthrough then
      yield(c)
    elseif (#first == 0 and not eligible(c, #code)) or #first == limit then
      flush()
      passthrough = true
      yield(c)
    else
      first[#first + 1] = c
      if #texts < score_limit and eligible(c, #code) and not seen[c.text] then
        seen[c.text] = true
        positions[#positions + 1] = #first
        texts[#texts + 1] = c.text
      end
    end
  end
  if not passthrough then flush() end
end

return M
