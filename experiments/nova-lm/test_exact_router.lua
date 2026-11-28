local calls = {}
Component = {Translator = function(_, namespace, kind)
  assert(kind == 'table_translator')
  return {query = function(_, input, seg)
    calls[#calls + 1] = namespace
    return {iter = function()
      local done = false
      return function()
        if not done then done = true; return {text = namespace, quality = 1000} end
      end
    end}
  end}
end}
local module = dofile('experiments/nova-lm/sbzr_exact_router.lua')
local env = {engine = {context = {input = ''}}}
module.init(env)
local result
yield = function(c) result = c end
for _, row in ipairs({{'abc', 0, 'abc', 'three_code'}, {'abcd', 0, 'abcd', 'translator'},
    {'abc', 2, 'zzabc', 'translator'}, {'abc', 0, 'abcdefgh', 'translator'},
    {'ab1', 0, 'ab1', 'translator'}, {'ABC', 0, 'ABC', 'translator'},
    {'ab', 0, 'ab', 'translator'}}) do
  env.engine.context.input = row[3]
  module.func(row[1], {start = row[2], _end = #row[1]}, env)
  assert(calls[#calls] == row[4] and result.text == row[4] and result.quality == 1000)
end
assert(#calls == 7)
print('Exact/three-code routing: 7 isolation cases PASS')
