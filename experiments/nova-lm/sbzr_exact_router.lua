-- Experimental native routing: derived prism only for a complete three-key input.
local M = {}
function M.init(env)
  env.exact = Component.Translator(env.engine, 'translator', 'table_translator')
  env.short = Component.Translator(env.engine, 'three_code', 'table_translator')
end
function M.func(input, seg, env)
  local manual = #input == 3 and input:match('^[a-z]+$') and seg.start == 0
    and env.engine.context.input == input
  local translator = manual and env.short or env.exact
  if translator then
    local stream = translator:query(input, seg)
    if stream then for candidate in stream:iter() do yield(candidate) end end
  end
end
return M
