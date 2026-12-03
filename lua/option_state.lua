-- Preserve user switch states per schema across in-session schema changes and restarts.
-- The file is local user state, intentionally not committed or synced.
local M = {}
local STATE_FILE = 'triweave-option-state.tsv'
local defaults = {
  chinese = { sbzr_nova_on=true },
  sbzr = { sbzr_nova_on=true, ascii_mode=false, ascii_punct=false, zh_trad=false, enable_en=true },
  sbzr_pinyin = { sbzr_nova_on=true, ascii_mode=false, ascii_punct=false, zh_trad=false, enable_en=true },
  sbzr_mix = { ascii_mode=false, ascii_punct=false, zh_trad=false, enable_en=true },
  jaroomaji = { ascii_mode=false, full_shape=false, enable_en=true, jp_gpt2_on=true },
  easy_en = { ascii_mode=false },
}
local values
local path
local saving = false

local function state_schema(schema, option)
  if option == 'sbzr_nova_on' and (schema == 'sbzr' or schema == 'sbzr_pinyin') then
    return 'chinese'
  end
  return schema
end

local function load()
  if values then return end
  values = {}
  local file = io.open(path, 'rb')
  if not file then return end
  for line in file:lines() do
    local schema, option, value = line:match('^([%w_]+)\t([%w_]+)\t([01])$')
    if schema and defaults[schema] and defaults[schema][option] ~= nil then
      values[schema] = values[schema] or {}
      values[schema][option] = value == '1'
    end
  end
  file:close()
end

local function save()
  if saving then return end
  saving = true
  local temp = path .. '.tmp'
  local file = io.open(temp, 'wb')
  if file then
    for schema, options in pairs(values) do
      for option, value in pairs(options) do
        file:write(schema, '\t', option, '\t', value and '1' or '0', '\n')
      end
    end
    file:close()
    os.rename(temp, path)
  end
  saving = false
end

function M.init(env)
  env.schema = env.engine.schema.schema_id
  env.options = defaults[env.schema]
  if not env.options then return end
  path = rime_api.get_user_data_dir() .. '/' .. STATE_FILE
  load()
  for option, default in pairs(env.options) do
    local owner = state_schema(env.schema, option)
    values[owner] = values[owner] or {}
    local value = values[owner][option]
    if value == nil then value = default end
    env.engine.context:set_option(option, value)
    values[owner][option] = value
  end
  env.option_conn = env.engine.context.option_update_notifier:connect(function(context, option)
    if env.options[option] == nil then return end
    local owner = state_schema(env.schema, option)
    values[owner] = values[owner] or {}
    local value = context:get_option(option)
    if values[owner][option] == value then return end
    values[owner][option] = value
    save()
  end)
end

function M.func(key, env)
  return 2 -- kNoop: observe switch changes without consuming keys.
end

function M.fini(env)
  if env.option_conn then env.option_conn:disconnect() end
end

return M
