-- Opt-in filter for an isolated SBZR scheme. Missing model/module => unchanged candidates.
local M = {}
local shared = {}
local native_modules = {}
local limit = 12
local sentence = require('sbzr_nova_sentence')
local IS_WINDOWS = package.config:sub(1, 1) == '\\'
local SEP = IS_WINDOWS and '\\' or '/'

local function normalize_path(path)
  if not path then return nil end
  if IS_WINDOWS then return (path:gsub('/', '\\')) end
  return path
end

local function trim(value)
  if not value then return nil end
  return (value:gsub('^%s+', ''):gsub('[\r\n%s]+$', ''))
end

local function file_exists(path)
  if not path or path == '' then return false end
  local f = io.open(path, 'rb')
  if not f then return false end
  f:close()
  return true
end

local function diag(env, message)
  if not env.model_diagnostic then return end
  local path = env.model_diagnostic
  local file = io.open(path, 'a')
  if file then file:write(os.date('!%Y-%m-%dT%H:%M:%SZ'), '\t', message, '\n'); file:close() end
end

local function path_join(dir, name)
  dir = normalize_path(dir)
  name = normalize_path(name)
  if dir:sub(-1) == '/' or dir:sub(-1) == '\\' then return dir .. name end
  return dir .. SEP .. name
end

local function preload_runtime(dir, report)
  -- Windows does not search the directory of a DLL loaded by package.loadlib.
  -- Preload libunwind before libc++, because libc++ imports it.
  -- Always pass backslashes to Windows LoadLibraryExA per MSDN guidance.
  for _, name in ipairs({'libunwind.dll', 'libc++.dll'}) do
    local path = path_join(dir, name)
    if file_exists(path) then
      local ok, result, err = pcall(package.loadlib, path, '*')
      if not ok or not result then
        report('runtime_load_failed\t' .. path .. '\t' .. tostring(err or result))
      else
        report('runtime_load_ok\t' .. path)
      end
    end
  end
end

local function eligible(c, n, min_chars)
  if c.start ~= 0 or c._end ~= n
    or c.type == 'zdy'
    or c.type == 'sbzr_user_phrases'
    or c.type == 'sbzr_learned_sentence' then
    return false
  end
  local chars = 0
  for ch in c.text:gmatch('[\228-\233][\128-\191][\128-\191]') do
    local a, b, d = ch:byte(1, 3)
    local cp = (a - 224) * 4096 + (b - 128) * 64 + d - 128
    if cp < 0x4e00 or cp > 0x9fff then return false end
    chars = chars + 1
  end
  return chars >= (min_chars or 4) and chars <= 32 and chars * 3 == #c.text
end

M.current_history = ''
M.last_active_time = os.time()

local function trim_history(text)
  if #text > 36 then text = text:sub(#text - 35) end
  while #text > 0 and text:byte(1) >= 0x80 and text:byte(1) <= 0xbf do
    text = text:sub(2)
  end
  return text
end

local function remember_commit(text)
  local boundary = 0
  for _, mark in ipairs({'。', '！', '？', '!', '?', '\n', '\r', '、', ',', '，', '；', ';', '：', ':', ' '}) do
    local from = 1
    while true do
      local first, last = text:find(mark, from, true)
      if not first then break end
      if last > boundary then boundary = last end
      from = last + 1
    end
  end
  if boundary > 0 then
    M.current_history = text:sub(boundary + 1)
  else
    M.current_history = M.current_history .. text
  end
  M.current_history = trim_history(M.current_history)
  M.last_active_time = os.time()
end

local function open_native(env, lib, lua_host)
  lib = normalize_path(lib)
  lua_host = normalize_path(lua_host)
  if native_modules[lib] ~= nil then return native_modules[lib] or nil end
  native_modules[lib] = false
  local module_dir = lib:match('^(.*)[/\\][^/\\]+$')
  if module_dir then preload_runtime(module_dir, function(message) diag(env, message) end) end
  -- Fcitx may load its Rime addon locally; publish its Lua symbols before opening our module.
  if lua_host and lua_host ~= '' then
    local ok_host, host_err = package.loadlib(lua_host, '*')
    if not ok_host then diag(env, 'lua_host_load_failed\t' .. lua_host .. '\t' .. tostring(host_err)); return nil end
  end
  local open, open_error = package.loadlib(lib, 'luaopen_sbzr_nova_native')
  if not open then diag(env, 'module_load_failed\t' .. lib .. '\t' .. tostring(open_error)); return nil end
  local ok_mod, mod = pcall(open)
  if not ok_mod or type(mod) ~= 'table' then
    diag(env, 'module_init_failed\t' .. lib .. '\t' .. tostring(mod))
    return nil
  end
  native_modules[lib] = mod
  return mod
end

local function load_scorer_from(env, lib, model, lua_host, threads)
  lib = normalize_path(lib)
  model = normalize_path(model)
  local key = lib .. '\0' .. model .. '\0' .. threads
  if shared[key] ~= nil then return shared[key] or nil end
  local mod = open_native(env, lib, lua_host)
  if not mod or type(mod.load) ~= 'function' then return nil end
  shared[key] = false
  local ok, scorer = pcall(mod.load, model, threads, true)
  if ok and scorer then
    shared[key] = scorer
    diag(env, 'model_load_ok\t' .. model)
  else
    diag(env, 'model_load_failed\t' .. model .. '\t' .. tostring(scorer))
  end
  return shared[key] or nil
end

local function resolve_runtime(cfg)
  local lib = normalize_path(trim(cfg:get_string('sbzr_nova/library')))
  local model = normalize_path(trim(cfg:get_string('sbzr_nova/model')))
  local lua_host = nil
  local user_dir = normalize_path(rime_api.get_user_data_dir())
  local local_root = path_join(user_dir, 'sbzr-nova-local')
  local default_model = path_join(local_root, 'gpt2.gguf')

  if not lib or not model then
    local runtime = io.open(path_join(local_root, 'runtime.txt'), 'r')
    if runtime then
      local module = trim(runtime:read('*l'))
      lua_host = trim(runtime:read('*l'))
      runtime:close()
      if module and module:match('^sbzr_nova_native%-%x+%.%a+$') then
        lib = lib or path_join(local_root, module)
        model = model or default_model
      end
    end
  end

  if IS_WINDOWS then
    -- Zero-command Windows support: fall back directly to the prebuilt DLL shipped
    -- in windows\artifacts\ and any already-cached gpt2.gguf weights.
    if not lib or not file_exists(lib) then
      local bundled = path_join(path_join(path_join(user_dir, 'windows'), 'artifacts'), 'sbzr_nova_native.dll')
      if file_exists(bundled) then lib = bundled end
    end
    if not model or not file_exists(model) then
      local candidates = {
        default_model,
        path_join(path_join(path_join(user_dir, 'windows'), 'artifacts'), 'gpt2.gguf'),
      }
      local local_app = os.getenv('LOCALAPPDATA')
      if local_app and local_app ~= '' then
        local cache_dir = path_join(path_join(local_app, 'Triweave'), 'RimeModels')
        candidates[#candidates + 1] = path_join(cache_dir, 'nova-gpt2.gguf')
        candidates[#candidates + 1] = path_join(path_join(cache_dir, 'sbzr_nova_native'), 'gpt2.gguf')
      end
      for _, candidate in ipairs(candidates) do
        if file_exists(candidate) then
          model = candidate
          break
        end
      end
    end
  end

  return lib, model, lua_host, default_model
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
  -- Full pinyin has variable-length codes, so the double-pinyin syllable
  -- assumptions (even length, 2/4/6/8 chunking) must not apply there.
  env.pinyin = cfg:get_bool('sbzr_nova/pinyin') or false
  env.model_diagnostic = os.getenv('RIME_MODEL_DIAGNOSTIC_LOG')
  diag(env, 'filter_init')
  env.history_option = 'sbzr_nova_on'
  env.commit_conn = env.engine.context.commit_notifier:connect(function(context)
    if not context:get_option(env.history_option) then
      M.current_history = ''
      return
    end
    local text = context:get_commit_text()
    if text and text ~= '' then
      local now = os.time()
      if now - M.last_active_time > 4 then M.current_history = '' end
      remember_commit(text)
    end
  end)
  env.option_conn = env.engine.context.option_update_notifier:connect(function(context, name)
    if name == env.history_option and not context:get_option(name) then M.current_history = '' end
  end)
  local lib, model, lua_host, download_target = resolve_runtime(cfg)
  local threads = env.chat_profile and 6 or 4
  if not lib then diag(env, 'missing_runtime'); return end
  if model and file_exists(model) then
    env.nova = load_scorer_from(env, lib, model, lua_host, threads)
    diag(env, env.nova and 'scorer_ready' or 'scorer_unavailable')
    return
  end
  -- On Windows, if the bundled DLL exists but gpt2.gguf has not been downloaded yet,
  -- kick off a silent, SHA-256-verified background download once and hot-load it when ready.
  if IS_WINDOWS and os.getenv('RIME_NOVA_NO_AUTO_DOWNLOAD') ~= '1' then
    local mod = open_native(env, lib, lua_host)
    if mod and type(mod.ensure_model) == 'function' then
      local ok, started = pcall(mod.ensure_model, download_target)
      diag(env, 'auto_download\t' .. tostring(ok and started) .. '\t' .. download_target)
      env.pending_model = {
        lib = lib,
        model = download_target,
        lua_host = lua_host,
        threads = threads,
        next_check = os.time() + 5,
      }
      return
    end
  end
  diag(env, 'missing_model\t' .. tostring(model or download_target))
end

function M.fini(env)
  if env.commit_conn then env.commit_conn:disconnect() end
  if env.option_conn then env.option_conn:disconnect() end
  M.current_history = ''
  sentence.fini(env)
end

function M.func(input, env)
  if not env.nova and env.pending_model then
    local now = os.time()
    if now >= env.pending_model.next_check then
      local p = env.pending_model
      if file_exists(p.model) then
        env.nova = load_scorer_from(env, p.lib, p.model, p.lua_host, p.threads)
        env.pending_model = nil
        diag(env, env.nova and 'scorer_ready' or 'scorer_unavailable')
      else
        p.next_check = now + 5
      end
    end
  end
  local code = env.engine.context.input
  local contextual = M.current_history ~= ''
  if os.time() - M.last_active_time > 4 then
    M.current_history = ''
    contextual = false
  end
  if not env.nova or not env.engine.context:get_option('sbzr_nova_on') or #code < 4 or not code:match('^[a-z]+$') then
    for c in input:iter() do yield(c) end
    return
  end
  if not env.pinyin and #code % 2 ~= 0 then
    for c in input:iter() do yield(c) end
    return
  end
  local first, positions, texts, seen = {}, {}, {}, {}
  -- The bounded decoder slices double-pinyin codes by syllable width, so it is
  -- only used for the double-pinyin schema. Full pinyin relies on the
  -- translator's own segmentation and only reranks the returned candidates.
  local long = not env.pinyin and #code >= 8 and #code % 2 == 0
  local late_limit = env.chat_profile and 6 or 4
  local score_limit = long and (#code <= 16 and limit or late_limit) or limit
  if env.pinyin then score_limit = math.min(score_limit, 4) end
  if contextual then score_limit = math.min(score_limit, 4) end
  -- Full pinyin already requires whole-input coverage, so short results such as
  -- 你好 (2 characters) are legitimate candidates and must not be filtered out.
  -- A complete double-pinyin syllable consumes two keys, so short inputs
  -- cannot produce a four-character phrase. Keep the four-character floor
  -- once the code can represent one, but admit shorter complete candidates.
  local min_chars = (env.pinyin or contextual) and 1 or math.min(4, #code / 2)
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
      -- Full pinyin always scores against the (possibly empty) prefix so short
      -- whole-input words use the contextual path instead of the legacy
      -- four-character one.
      -- The native legacy score() intentionally rejects texts under four
      -- Han characters. score_context() accepts short words even with an
      -- empty prefix, so use it when this code admits short candidates.
      local use_context = contextual or env.pinyin or min_chars < 4
      local scorer = use_context and env.nova.score_context or env.nova.score
      local ok, scores
      if use_context then
        ok, scores = pcall(scorer, env.nova, texts, M.current_history)
      else
        ok, scores = pcall(scorer, env.nova, texts)
      end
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
        local model_wins = p > 1 and scores[best] - scores[1] >= 0.35
        if model_wins then
          -- ShadowCandidate keeps the genuine candidate for Rime learning.
          local c = first[p]
          yield(ShadowCandidate(c, c.type, c.text, env.model_comment or c.comment))
        else
          p = 1
          local c = first[1]
          if best == 1 and scores[1] ~= nil then
            -- Mark model agreement too, so later recency cannot undo it.
            yield(ShadowCandidate(c, c.type, c.text, env.model_comment or c.comment))
          else
            yield(c)
          end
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
    elseif (#first == 0 and not eligible(c, #code, min_chars)) or #first == limit then
      flush()
      passthrough = true
      yield(c)
    else
      first[#first + 1] = c
      if #texts < score_limit and eligible(c, #code, min_chars) and not seen[c.text] then
        seen[c.text] = true
        positions[#positions + 1] = #first
        texts[#texts + 1] = c.text
      end
    end
  end
  if not passthrough then flush() end
end

return M
