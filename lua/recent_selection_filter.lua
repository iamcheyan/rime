-- Prioritize explicit user phrases, then model-ranked choices, then recent selections.
-- Records stay local to this Rime user and schema; nothing is synchronized.
local M = {}
local DB_NAME = 'sbzr_recent_selection'
local SEP = '\t'
local MAX_SCAN = 128
local databases = {}

local function valid_input(input)
  return type(input) == 'string' and #input > 0 and #input <= 128 and input:match("^[%w'%-]+$") ~= nil
end

local function open_db(name, create, env)
  local db = databases[name]
  if db and db:loaded() then return db end
  env.db_checked = env.db_checked or {}
  if not create and env.db_checked[name] then return nil end
  if not create then
    local marker = io.open(rime_api.get_user_data_dir() .. '/' .. name .. '.userdb/CURRENT', 'rb')
    if not marker then
      env.db_checked[name] = true
      return nil
    end
    marker:close()
  end
  db = db or LevelDb(name)
  databases[name] = db
  if db and not db:loaded() then db:open() end
  env.db_checked[name] = true
  return db
end

local function is_model_candidate(candidate)
  if not candidate then return false end
  if candidate.type == 'nova_sentence' then return true end
  local comment = candidate.comment or ''
  return comment:find('GPT-2', 1, true) ~= nil
    or comment:find('Zenz', 1, true) ~= nil
    or comment:find('组句', 1, true) ~= nil
end

local function selected_category(context)
  local comp = context and context.composition
  if not comp then return 'recent' end
  local segm = comp:toSegmentation()
  local size = segm and segm.size or 0
  if size >= 2 then return 'user' end
  if size ~= 1 then return 'recent' end
  local seg = segm:get_at(0)
  local candidate = seg and seg:get_selected_candidate()
  if not candidate then return 'recent' end
  local comment = candidate.comment or ''
  if candidate.type == 'sbzr_user_phrases' or comment:find('自造词', 1, true) then
    return 'user'
  end
  if is_model_candidate(candidate) then return 'model' end
  return 'recent'
end

local function user_phrase(env, input)
  local db = open_db('sbzr_user_phrases', false, env)
  local value = db and db:fetch(env.schema .. SEP .. input)
  if not value then return nil end
  local _, _, v2_text = value:match('^v2\t(%d+)\t(%d+)\t(.+)$')
  if v2_text then return v2_text end
  local _, v1_text = value:match('^v1\t(%d+)\t(.+)$')
  if v1_text then return v1_text end
  return value
end

local function stored_selection(env, input)
  local key = env.schema .. SEP .. input
  local db = open_db(DB_NAME, false, env)
  local value = db and db:fetch(key)
  local text, category
  if value then
    category, text = value:match('^v1\t([%a_]+)\t(.+)$')
    if not category then text, category = value, 'recent' end
  else
    text, category = user_phrase(env, input), 'user'
  end
  local existing_phrase = user_phrase(env, input)
  if text and text == existing_phrase then category = 'user' end
  return text, category
end

local function passthrough(translation)
  for candidate in translation:iter() do yield(candidate) end
end

function M.init(env)
  env.schema = env.engine.schema.schema_id
  env.last_input = nil
  env.last_category = 'recent'
  env.update_conn = env.engine.context.update_notifier:connect(function(context)
    local input = context and context.input
    if valid_input(input) then
      env.last_input = input
      env.last_category = selected_category(context)
    end
  end)
  env.commit_conn = env.engine.context.commit_notifier:connect(function(context)
    local input = context and valid_input(context.input) and context.input or env.last_input
    local text = context and context:get_commit_text()
    local category = env.last_category or 'recent'
    env.last_input = nil
    env.last_category = 'recent'
    if not valid_input(input) or not text or text == '' then return end
    local db = open_db(DB_NAME, true, env)
    if db then db:update(env.schema .. SEP .. input, 'v1\t' .. category .. '\t' .. text) end
  end)
end

function M.func(translation, env)
  local input = env.engine.context.input
  if not valid_input(input) then return passthrough(translation) end
  env.last_input = input
  local text, category = stored_selection(env, input)
  if not text or text == '' then return passthrough(translation) end

  local iter, state, control = translation:iter()
  local buffered = {}
  local selected_index, model_index
  for _ = 1, MAX_SCAN do
    local candidate = iter(state, control)
    if not candidate then break end
    control = candidate
    buffered[#buffered + 1] = candidate
    local index = #buffered
    if selected_index == nil and candidate.text == text then selected_index = index end
    if model_index == nil and is_model_candidate(candidate) then model_index = index end
    if (category == 'user' and selected_index) or (category ~= 'user' and model_index) then break end
  end

  local promote_index
  if category == 'user' then
    promote_index = selected_index
  else
    promote_index = model_index or selected_index
  end
  local priority_text
  if promote_index then
    priority_text = buffered[promote_index].text
    yield(buffered[promote_index])
    for i = 1, #buffered do
      if i ~= promote_index then yield(buffered[i]) end
    end
  else
    priority_text = text
    local first = buffered[1]
    local comment = category == 'user' and '〔自造词〕' or '〔最近上屏〕'
    local candidate = Candidate('user_sentence', first and first.start or 0,
      first and first._end or #input, text, comment)
    candidate.quality = 10000
    yield(candidate)
    for i = 1, #buffered do yield(buffered[i]) end
  end

  for candidate in function()
    control = iter(state, control)
    return control
  end do
    if candidate.text ~= priority_text then yield(candidate) end
  end
end

function M.fini(env)
  if env.update_conn then env.update_conn:disconnect() end
  if env.commit_conn then env.commit_conn:disconnect() end
end

return M
