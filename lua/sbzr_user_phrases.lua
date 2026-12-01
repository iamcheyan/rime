-- Learn adjacent explicitly committed Han characters as local user phrases.
-- Entries remain in this user's LevelDB and are never written to static tables.
local M = {}
local DB_NAME = 'sbzr_user_phrases'
local DB

local function is_han_char(text)
  return text and text:match('^[\228-\233][\128-\191][\128-\191]$') ~= nil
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
    env.current_input = context and context.input or nil
  end)
  env.commit_conn = env.engine.context.commit_notifier:connect(function(context)
    local text = context and context:get_commit_text()
    local input = env.current_input
    env.current_input = nil
    if not is_han_char(text) or not input or not input:match('^[a-z]+$') then
      env.pending = nil
      return
    end
    local previous = env.pending
    if previous and #previous.text <= 9 and #previous.code + #input <= 48 then
      local phrase = previous.text .. text
      local code = previous.code .. input
      local db = open_db(true, env)
      if db then db:update(env.schema .. '\t' .. code, phrase) end
      env.pending = {text=phrase, code=code}
    else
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
