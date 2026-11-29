-- Persist only explicitly committed Chinese sentences in the local Rime
-- user-data directory. Never export these entries to sync/static tables.
local M = {}
local DB_NAME = 'sbzr_learned_sentence'
local DB

local function is_han_sentence(text)
  if not text or #text < 12 or #text > 96 or #text % 3 ~= 0 then return false end
  return text:match('^[\228-\233\128-\191]+$') ~= nil
end

local function valid_input(input)
  return input and #input >= 8 and #input <= 48 and #input % 2 == 0 and input:match('^[a-z]+$')
end

local function open_db(create, env)
  if DB and DB:loaded() then
    env.db_checked = true
    return DB
  end
  if not create and env.db_checked then return nil end
  if not create then
    local root = rime_api.get_user_data_dir()
    local marker = io.open(root .. '/' .. DB_NAME .. '.userdb/CURRENT', 'rb')
    if not marker then
      env.db_checked = true
      return nil
    end
    marker:close()
  end
  DB = DB or LevelDb(DB_NAME)
  if DB and not DB:loaded() then DB:open() end
  env.db_checked = true
  return DB
end

function M.init(env)
  env.db_checked = false
  -- Do not create a user DB merely because Rime queried a candidate. Stage 1/2
  -- acceptance must remain history-free; the DB is created on a real commit.
  env.update_conn = env.engine.context.update_notifier:connect(function(context)
    local input = context and context.input
    if valid_input(input) then env.input = input end
  end)
  env.commit_conn = env.engine.context.commit_notifier:connect(function(context)
    local text = context and context:get_commit_text()
    local input = env.input or (context and context.input)
    env.input = nil
    if not valid_input(input) or not is_han_sentence(text) then return end
    local db = open_db(true, env)
    if db then db:update(input, text) end
  end)
end

function M.fini(env)
  if env.update_conn then env.update_conn:disconnect() end
  if env.commit_conn then env.commit_conn:disconnect() end
end

function M.func(input, segment, env)
  if not valid_input(input) then return end
  local db = open_db(false, env)
  local text = db and db:fetch(input)
  if not is_han_sentence(text) then return end
  local candidate = Candidate('sbzr_learned_sentence', segment.start, segment._end, text, '〔学习〕')
  candidate.quality = 1000000000
  yield(candidate)
end

return M
