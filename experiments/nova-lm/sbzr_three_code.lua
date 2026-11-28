-- Experimental manual-only access to the original derived-code prism.
-- Delegate native candidate quality and order; never supply sentence edges.
local M = {}
function M.init(env)
  env.translator = Component.Translator(env.engine, 'three_code', 'table_translator')
end
function M.func(input, seg, env)
  if #input ~= 3 or not input:match('^[a-z]+$') or seg.start ~= 0
      or env.engine.context.input ~= input or not env.translator then return end
  local translation = env.translator:query(input, seg)
  if translation then
    for candidate in translation:iter() do yield(candidate) end
  end
end
return M
