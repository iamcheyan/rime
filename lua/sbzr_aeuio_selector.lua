-- SBXLm-style conditional AEUIO candidate selection for SBZR.
-- The one-shot option is needed here because this schema also includes easy_en.

local this = {}
local K_NOOP = 2 -- librime-lua kNoop
local SELECT_KEYS = "_aeuio"
local SELECTABLE_CODE = "^[bpmfdtnlgkhjqxzcsrywv][a-z][a-z][a-z][aeuio]*$"
local AEUIO = { a = true, e = true, u = true, i = true, o = true }

function this.init(env)
  env.selector = Component.Processor(env.engine, "", "selector")
  env.commit_conn = env.engine.context.commit_notifier:connect(function(context)
    context:set_option("aeuio_select_mode", false)
  end)
end

function this.func(key_event, env)
  if key_event:release() or key_event:alt() or key_event:ctrl() or key_event:caps() then
    return K_NOOP
  end

  local key = utf8.char(key_event.keycode)
  if not AEUIO[key] then
    return K_NOOP
  end

  local context = env.engine.context
  if not context:get_option("aeuio_select_mode") then
    return K_NOOP
  end

  local input = context.input
  if not context:has_menu() or type(input) ~= "string" or not input:match(SELECTABLE_CODE) then
    return K_NOOP
  end

  local schema = env.engine.schema
  local original_keys = schema.select_keys
  schema.select_keys = SELECT_KEYS
  local result = env.selector:process_key_event(key_event)
  schema.select_keys = original_keys
  if result ~= K_NOOP then
    context:set_option("aeuio_select_mode", false)
  end
  return result
end

function this.fini(env)
  env.selector = nil
  env.commit_conn = nil
end

return this
