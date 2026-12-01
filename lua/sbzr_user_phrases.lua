-- Learn explicitly committed Han phrases as local user phrases.
-- A single commit may be one character or a whole word. Adjacent commits are
-- also joined. Entries stay in this user's LevelDB and are never written to
-- static tables.
local M = {}
local DB_NAME = 'sbzr_user_phrases'
local DB
local MAX_CHARS = 32
local MAX_CODE = 96

local function han_len(text)
  if not text or #text == 0 or #text % 3 ~= 0 then return nil end
  local count = 0
  for _ in text:gmatch('[\228-\233][\128-\191][\128-\191]') do count = count + 1 end
  if count * 3 ~= #text or count > MAX_CHARS then return nil end
  return count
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
  env.update_conn = env.engine.context.update_notifier:connect(function(context)
    -- Commit clears the composition before commit_notifier runs. Keep the last
    -- real spelling so the commit still has a code to store.
    local input = context and context.input or nil
    if input and input:match('^[a-z]+$') then env.last_code = input end
  end)
  env.commit_conn = env.engine.context.commit_notifier:connect(function(context)
    local text = context and context:get_commit_text()
    local input = env.last_code
    env.last_code = nil
    local chars = han_len(text)
    if not chars or not input or not input:match('^[a-z]+$') or #input > MAX_CODE then
      env.pending = nil
      return
    end
    local function remember(code, phrase)
      if not han_len(phrase) or han_len(phrase) < 2 then return end
      local db = open_db(true, env)
      if db then db:update(env.schema .. '\t' .. code, phrase) end
    end
    local previous = env.pending
    local previous_chars = previous and han_len(previous.text)
    if previous_chars and previous_chars + chars <= MAX_CHARS and #previous.code + #input <= MAX_CODE then
      local phrase = previous.text .. text
      local code = previous.code .. input
      remember(code, phrase)
      env.pending = {text=phrase, code=code}
    else
      remember(input, text)
      env.pending = {text=text, code=input}
    end
  end)
end

function M.fini(env)
  if env.update_conn then env.update_conn:disconnect() end
  if env.commit_conn then env.commit_conn:disconnect() end
end

function M.func(input, segment, env)
  if not input or not input:match('^[a-z]+$') then return end
  local db = open_db(false, env)
  local text = db and db:fetch(env.schema .. '\t' .. input)
  if not text or #text < 6 then return end
  local candidate = Candidate('sbzr_user_phrases', segment.start, segment._end, text, '〔自造词〕')
  candidate.quality = 1000000000
  yield(candidate)
end

return M
