-- Query the shared English dictionary only while English mixing is enabled.
-- Leave Japanese and the existing literal ASCII fallbacks untouched.
local M = {}

function M.init(env)
  env.english = Component.Translator(env.engine, 'easy_en', 'table_translator')
end

function M.func(input, segment, env)
  if not env.engine.context:get_option('enable_en') or not env.english then return end
  local translation = env.english:query(input, segment)
  if translation then
    for candidate in translation:iter() do yield(candidate) end
  end
end

return M
