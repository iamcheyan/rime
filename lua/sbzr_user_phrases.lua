-- Learn explicitly committed Han phrases as local user phrases.
-- A coined phrase may come from multi-segment selection in one commit (e.g.
-- typing ffts, selecting 分 then 桶) or from adjacent commits (e.g. 分 then 桶).
-- Entries stay in this user's LevelDB and are never written to static tables.
local M = {}
local recency = require('candidate_recency')
local DB_NAME = 'sbzr_user_phrases'
local DB
local MAX_CHARS = 32
local MAX_CODE = 96
local JOIN_TIMEOUT = 10

local function han_len(text)
  if not text or #text == 0 or #text % 3 ~= 0 then return nil end
  local count = 0
  for _ in text:gmatch('[\228-\233][\128-\191][\128-\191]') do count = count + 1 end
  if count * 3 ~= #text or count > MAX_CHARS then return nil end
  return count
end

local function normalize_code(input)
  if not input or #input == 0 or not input:match("^[a-z']+$") then return nil end
  local code = input:gsub("'", '')
  if #code == 0 or #code > MAX_CODE then return nil end
  return code
end

local function is_coined_composition(context)
  local comp = context and context.composition
  if not comp then return nil end
  local segm = comp:toSegmentation()
  local size = segm and segm.size or 0
  if size == 0 then return nil end
  if size >= 2 then return true end
  local seg = segm:get_at(0)
  local cand = seg and seg:get_selected_candidate()
  if cand and (cand.type == 'sentence' or cand.type == 'nova_sentence' or cand.type == 'sbzr_user_phrases') then
    return true
  end
  return false
end

local function unpack_record(value)
  if not value then return nil, 0, 0 end
  local count, updated, text = value:match('^v2\t(%d+)\t(%d+)\t(.+)$')
  if count then return text, tonumber(count) or 1, tonumber(updated) or 0 end
  count, text = value:match('^v1\t(%d+)\t(.+)$')
  if count then return text, tonumber(count) or 1, 0 end
  -- Migrate legacy plain-text entries as old, not artificially recent.
  return value, 1, 0
end

local function open_db(create, env)
  if DB and DB:loaded() then return DB end
  if not create then
    local marker = io.open(rime_api.get_user_data_dir() .. '/' .. DB_NAME .. '.userdb/CURRENT', 'rb')
    if not marker then return nil end
    marker:close()
  end
  DB = DB or LevelDb(DB_NAME)
  if DB and not DB:loaded() then DB:open() end
  return DB
end

function M.init(env)
  env.schema = env.engine.schema.schema_id
  env.pending = nil
  env.last_commit = nil
  env.last_code = nil
  env.last_coined = false
  env.update_conn = env.engine.context.update_notifier:connect(function(context)
    -- Some librime builds clear the composition before commit_notifier runs.
    -- Keep the last real spelling and composition shape so the commit still
    -- has a code to store.
    local code = normalize_code(context and context.input)
    if code then
      env.last_code = code
      local coined = is_coined_composition(context)
      if coined ~= nil then env.last_coined = coined end
    end
  end)
  env.commit_conn = env.engine.context.commit_notifier:connect(function(context)
    local text = context and context:get_commit_text()
    local input = normalize_code(context and context.input) or env.last_code
    local coined = is_coined_composition(context)
    if coined == nil then coined = env.last_coined end
    env.last_code = nil
    env.last_coined = false
    local chars = han_len(text)
    if not chars or not input then
      env.pending = nil
      env.last_commit = nil
      return
    end
    local function remember(code, phrase)
      local len = han_len(phrase)
      if not len or len < 2 or #code > MAX_CODE then return end
      local db = open_db(true, env)
      if db then
        local key = env.schema .. '\t' .. code
        local previous_text, count = unpack_record(db:fetch(key))
        if previous_text == phrase then count = count + 1 else count = 1 end
        db:update(key, 'v2\t' .. count .. '\t' .. os.time() .. '\t' .. phrase)
      end
    end
    local now = os.time()
    -- Always record a multi-segment / composed phrase under its own code,
    -- regardless of any preceding committed text.
    if coined and chars >= 2 then
      remember(input, text)
    end
    local last = env.last_commit
    local pair_code = nil
    if last and now - last.time <= JOIN_TIMEOUT and last.chars + chars <= MAX_CHARS and #last.code + #input <= MAX_CODE then
      pair_code = last.code .. input
      remember(pair_code, last.text .. text)
    end
    local previous = env.pending
    if previous and now - previous.time <= JOIN_TIMEOUT and previous.chars + chars <= MAX_CHARS and #previous.code + #input <= MAX_CODE then
      local phrase = previous.text .. text
      local code = previous.code .. input
      if code ~= pair_code then
        remember(code, phrase)
      end
      env.pending = {text=phrase, code=code, chars=previous.chars + chars, time=now}
    else
      env.pending = {text=text, code=input, chars=chars, time=now}
    end
    env.last_commit = {text=text, code=input, chars=chars, time=now}
  end)
end

function M.fini(env)
  if env.update_conn then env.update_conn:disconnect() end
  if env.commit_conn then env.commit_conn:disconnect() end
end

function M.func(input, segment, env)
  local code = normalize_code(input)
  if not code then return end
  local db = open_db(false, env)
  local text, _, updated_at = unpack_record(db and db:fetch(env.schema .. '\t' .. code))
  if not text or #text < 6 then return end
  local candidate = Candidate('sbzr_user_phrases', segment.start, segment._end, text, '〔自造词〕')
  local base_quality = 1000
  candidate.quality = recency.quality(base_quality, updated_at)
  yield(candidate)
end

return M
