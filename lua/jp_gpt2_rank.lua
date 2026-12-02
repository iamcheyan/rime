-- Opt-in local language-model ranking for Japanese Rime candidate spans using Zenzai (zenz).
local M = {}
local scorers = {}

local function log_debug(...)
  local path = os.getenv('RIME_MODEL_DIAGNOSTIC_LOG')
  if not path or path == '' then return end
  local file = io.open(path, 'a')
  if not file then return end
  local parts = {}
  for i = 1, select('#', ...) do parts[#parts + 1] = tostring(select(i, ...)) end
  file:write(os.date('!%Y-%m-%dT%H:%M:%SZ'), '\t', table.concat(parts, '\t'), '\n')
  file:close()
end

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

local function path_join(dir, name)
  dir = normalize_path(dir)
  name = normalize_path(name)
  if dir:sub(-1) == '/' or dir:sub(-1) == '\\' then return dir .. name end
  return dir .. SEP .. name
end

local function preload_runtime(dir)
  -- Windows does not search the directory of a DLL loaded by package.loadlib.
  -- Pin the adjacent LLVM-MinGW runtimes before opening the Zenz module.
  -- Always pass backslashes to Windows LoadLibraryExA per MSDN guidance.
  for _, name in ipairs({'libunwind.dll', 'libc++.dll'}) do
    local path = path_join(dir, name)
    local probe = io.open(path, 'rb')
    if probe then
      probe:close()
      local ok, res, err = pcall(package.loadlib, path, '*')
      if not ok or not res then log_debug('runtime_load_failed', path, tostring(err or res)) end
    end
  end
end

local ROMAJI_MAP = {
  kya="キャ", kyu="キュ", kye="キェ", kyo="キョ",
  sha="シャ", shu="シュ", she="シェ", sho="ショ", sya="シャ", syu="シュ", sye="シェ", syo="ショ",
  cha="チャ", chu="チュ", che="チェ", cho="チョ", tya="チャ", tyu="チュ", tye="チェ", tyo="チョ",
  nya="ニャ", nyu="ニュ", nye="ニェ", nyo="ニョ",
  hya="ヒャ", hyu="ヒュ", hye="ヒェ", hyo="ヒョ",
  mya="ミャ", myu="ミュ", mye="ミェ", myo="ミョ",
  rya="リャ", ryu="リュ", rye="リェ", ryo="リョ",
  gya="ギャ", gyu="ギュ", gye="ギェ", gyo="ギョ",
  ja="ジャ", ju="ジュ", je="ジェ", jo="ジョ", zya="ジャ", zyu="ジュ", zye="ジェ", zyo="ジョ",
  bya="ビャ", byu="ビュ", bye="ビェ", byo="ビョ",
  pya="ピャ", pyu="ピュ", pye="ピェ", pyo="ピョ",
  tsu="ツ", shi="シ", chi="チ",
  ka="カ", ki="キ", ku="ク", ke="ケ", ko="コ",
  sa="サ", si="シ", su="ス", se="セ", so="ソ",
  ta="タ", ti="チ", tu="ツ", te="テ", to="ト",
  na="ナ", ni="ニ", nu="ヌ", ne="ネ", no="ノ",
  ha="ハ", hi="ヒ", fu="フ", hu="フ", he="ヘ", ho="ホ",
  ma="マ", mi="ミ", mu="ム", me="メ", mo="モ",
  ya="ヤ", yu="ユ", yo="ヨ",
  ra="ラ", ri="リ", ru="ル", re="レ", ro="ロ",
  wa="ワ", wo="ヲ",
  ga="ガ", gi="ギ", gu="グ", ge="ゲ", go="ゴ",
  za="ザ", zi="ジ", zu="ズ", ze="ゼ", zo="ゾ",
  da="ダ", di="ヂ", du="ヅ", de="デ", ["do"]="ド",
  ba="バ", bi="ビ", bu="ブ", be="ベ", bo="ボ",
  pa="パ", pi="ピ", pu="プ", pe="ペ", po="ポ",
  fa="ファ", fi="フィ", fe="フェ", fo="フォ",
  a="ア", i="イ", u="ウ", e="エ", o="オ",
  nn="ン", n="ン"
}

local function is_pure_kana(s)
  if not s or s == '' then return false end
  local i, n = 1, #s
  while i <= n do
    local b1 = s:byte(i)
    if b1 == 0xE3 and i + 2 <= n then
      local b2, b3 = s:byte(i + 1), s:byte(i + 2)
      local cp = ((b1 % 16) * 4096) + ((b2 % 64) * 64) + (b3 % 64)
      if (cp >= 0x3041 and cp <= 0x3096) or (cp >= 0x30A1 and cp <= 0x30FA) or cp == 0x30FC then
        i = i + 3
      else
        return false
      end
    else
      return false
    end
  end
  return true
end

local function to_katakana(s)
  if not s or s == '' then return '' end
  local res = {}
  local i, n = 1, #s
  while i <= n do
    local b1 = s:byte(i)
    if b1 == 0xE3 and i + 2 <= n then
      local b2, b3 = s:byte(i + 1), s:byte(i + 2)
      local cp = ((b1 % 16) * 4096) + ((b2 % 64) * 64) + (b3 % 64)
      if cp >= 0x3041 and cp <= 0x3096 then
        local kcp = cp + 0x60
        res[#res + 1] = string.char(
          0xE0 + math.floor(kcp / 4096),
          0x80 + (math.floor(kcp / 64) % 64),
          0x80 + (kcp % 64)
        )
        i = i + 3
      else
        res[#res + 1] = s:sub(i, i + 2)
        i = i + 3
      end
    else
      res[#res + 1] = string.char(b1)
      i = i + 1
    end
  end
  return table.concat(res)
end

local function romaji_to_katakana(romaji)
  if not romaji or romaji == '' then return '' end
  local s = romaji:lower():gsub('[^a-z]', '')
  local out = {}
  local i, n = 1, #s
  while i <= n do
    if i + 1 <= n and s:sub(i, i) == s:sub(i + 1, i + 1) and s:sub(i, i) ~= 'n' then
      out[#out + 1] = "ッ"
      i = i + 1
    else
      local matched = false
      for len = 4, 1, -1 do
        if i + len - 1 <= n then
          local chunk = s:sub(i, i + len - 1)
          local k = ROMAJI_MAP[chunk]
          if k then
            out[#out + 1] = k
            i = i + len
            matched = true
            break
          end
        end
      end
      if not matched then
        i = i + 1
      end
    end
  end
  return table.concat(out)
end

local function load_scorer()
  local home = os.getenv('HOME') or ''
  local user_dir = normalize_path(rime_api.get_user_data_dir())
  local roots = {
    path_join(user_dir, 'sbzr-japanese-local'),
  }
  if not IS_WINDOWS and home ~= '' then
    roots[#roots + 1] = path_join(path_join(home, 'Library/Rime'), 'sbzr-japanese-local')
    roots[#roots + 1] = path_join(path_join(home, '.local/share/fcitx5/rime'), 'sbzr-japanese-local')
  end
  for _, root in ipairs(roots) do
    local f = io.open(path_join(root, 'runtime.txt'), 'r')
    if f then
      local module, host = trim(f:read('*l')), trim(f:read('*l'))
      f:close()
      log_debug("load_scorer found root:", root, "module:", module)
      if module and module:match('^sbzr_japanese_native%-%x+%.%a+$') then
        local lib_path = path_join(root, module)
        local model_path = path_join(root, 'model.gguf')
        local key = lib_path .. '\0' .. model_path
        if scorers[key] == nil then
          scorers[key] = false
          preload_runtime(root)
          if host and host ~= '' then
            pcall(package.loadlib, normalize_path(host), '*')
          end
          local open, open_err = package.loadlib(lib_path, 'luaopen_sbzr_japanese_native')
          log_debug("load_scorer open:", tostring(open), tostring(open_err or ''))
          if open then
            local ok, scorer = pcall(function() return open().load(model_path, 4) end)
            log_debug(ok and scorer and 'model_load_ok' or 'model_load_failed', tostring(scorer))
            if ok and scorer then scorers[key] = scorer; log_debug('scorer_ready') end
          end
        end
        return scorers[key] or nil
      end
    end
  end
  log_debug("load_scorer returned nil")
  return nil
end

M.current_history = ''
M.last_active_time = os.time()

function M.clear_history()
  M.current_history = ''
  M.last_active_time = os.time()
  log_debug("History cleared via clear_history")
end

local function remember_commit(history, text)
  local boundary
  for _, mark in ipairs({ '。', '！', '？', '!', '?', '\n', '\r', '、', ',', '　', ' ', '」', '』', '）', ')', '】', ']', '；', ';', '：', ':' }) do
    local from = 1
    while true do
      local first, last = text:find(mark, from, true)
      if not first then break end
      if not boundary or last > boundary then boundary = last end
      from = last + 1
    end
  end
  local combined = boundary and text:sub(boundary + 1) or (history .. text)
  if #combined > 96 then
    local first = #combined - 95
    while first <= #combined do
      local byte = combined:byte(first)
      if not byte or byte < 128 or byte > 191 then break end
      first = first + 1
    end
    combined = combined:sub(first)
  end
  return combined
end

function M.init(env)
  env.enabled_option = 'jp_gpt2_on'
  env.load_attempted = false
  log_debug("M.init initialized with option:", env.enabled_option)
  env.commit_conn = env.engine.context.commit_notifier:connect(function(context)
    if not context:get_option(env.enabled_option) then
      M.clear_history()
      return
    end
    local text = context:get_commit_text()
    if text and text ~= '' then
      local now = os.time()
      if now - (M.last_active_time or now) > 4 then
        M.current_history = ''
      end
      M.last_active_time = now
      M.current_history = remember_commit(M.current_history, text)
      log_debug("Commit text:", text, "new_history:", M.current_history)
    end
  end)
  env.option_conn = env.engine.context.option_update_notifier:connect(function(context, name)
    if name == env.enabled_option and not context:get_option(name) then
      M.clear_history()
      log_debug("Option updated: cleared history")
    end
  end)
end

function M.fini(env)
  if env.commit_conn then env.commit_conn:disconnect() end
  if env.option_conn then env.option_conn:disconnect() end
end

function M.func(input, env)
  local opt_val = env.engine.context:get_option(env.enabled_option)
  if not opt_val then
    for c in input:iter() do yield(c) end
    return
  end
  if not env.load_attempted then
    env.load_attempted = true
    env.scorer = load_scorer()
  end
  if not env.scorer then
    log_debug('scorer_unavailable')
    for c in input:iter() do yield(c) end
    return
  end

  local code = env.engine.context.input or ''
  local candidates, groups = {}, {}
  for c in input:iter() do
    candidates[#candidates + 1] = c
    if c.type ~= 'completion' and c.text ~= code and c.start ~= nil and c._end ~= nil then
      local key = c.start .. ':' .. c._end
      local group = groups[key]
      if not group then group = { first = #candidates, start = c.start, _end = c._end, span = c._end - c.start, indexes = {} }; groups[key] = group end
      group.indexes[#group.indexes + 1] = #candidates
    end
  end

  local chosen
  for _, group in pairs(groups) do
    if #group.indexes > 1 and (not chosen or group.span > chosen.span or
      (group.span == chosen.span and (#group.indexes > #chosen.indexes or
        (#group.indexes == #chosen.indexes and group.first < chosen.first)))) then
      chosen = group
    end
  end
  if not chosen then
    for _, c in ipairs(candidates) do yield(c) end
    return
  end
  while #chosen.indexes > 16 do chosen.indexes[#chosen.indexes] = nil end

  local texts = {}
  for i, index in ipairs(chosen.indexes) do
    texts[i] = candidates[index].text
  end

  local reading = ''
  if chosen.start and chosen._end and chosen._end > chosen.start then
    local seg = code:sub(chosen.start + 1, chosen._end)
    reading = romaji_to_katakana(seg)
  end
  if reading == '' and code ~= '' then
    reading = romaji_to_katakana(code)
  end
  if reading == '' then
    for _, text in ipairs(texts) do
      if is_pure_kana(text) then
        reading = to_katakana(text)
        break
      end
    end
  end

  local now = os.time()
  if now - (M.last_active_time or now) > 4 then
    M.current_history = ''
  end
  M.last_active_time = now

  local ok, scores = pcall(env.scorer.score, env.scorer, M.current_history, reading, texts)
  if not ok or type(scores) ~= 'table' or #scores ~= #chosen.indexes then
    log_debug("score_failed", tostring(ok), tostring(scores))
    for _, c in ipairs(candidates) do yield(c) end
    return
  end

  local score_values = {}
  for i = 1, #scores do score_values[#score_values + 1] = tostring(scores[i]) end
  log_debug('score_ok', 'candidates=' .. tostring(#texts), 'reading=' .. reading, table.concat(score_values, ','))
  local order = {}
  for i = 1, #chosen.indexes do order[i] = i end
  table.sort(order, function(a, b)
    if scores[a] ~= scores[b] then return scores[a] > scores[b] end
    return a < b
  end)

  log_debug("Reranked for history:", M.current_history, "reading:", reading, "top1:", candidates[chosen.indexes[order[1]]].text, "score:", scores[order[1]])

  local ranked = {}
  for i, position in ipairs(order) do ranked[chosen.indexes[position]] = i end
  local emitted = false
  for i, c in ipairs(candidates) do
    if ranked[i] then
      if not emitted and i == chosen.first then
        emitted = true
        for _, position in ipairs(order) do
          local candidate = candidates[chosen.indexes[position]]
          if position == order[1] then
            yield(ShadowCandidate(candidate, candidate.type, candidate.text, '〔Zenz〕'))
          else
            yield(candidate)
          end
        end
      end
    else
      yield(c)
    end
  end
end

return M
