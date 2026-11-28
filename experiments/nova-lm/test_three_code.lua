local calls = 0
Component = {Translator = function(_, namespace, kind)
  assert(namespace == 'three_code' and kind == 'table_translator')
  return {query = function(_, input, seg)
    calls = calls + 1
    return {iter = function()
      local i = 0
      return function()
        i = i + 1
        if i <= 2 then return {text = input .. i, quality = 1000 - i} end
      end
    end}
  end}
end}
local module = dofile('experiments/nova-lm/sbzr_three_code.lua')
local env = {engine = {context = {input = 'abc'}}}
module.init(env)
local out = {}
yield = function(c) out[#out + 1] = c end
module.func('abc', {start = 0, _end = 3}, env)
assert(calls == 1 and #out == 2 and out[1].quality == 999)
for _, test in ipairs({{'abcd', 0, 'abcd'}, {'ab', 0, 'ab'}, {'abc', 1, 'abc'},
                       {'abc', 0, 'abcdefgh'}, {'ab1', 0, 'ab1'}}) do
  env.engine.context.input = test[3]
  module.func(test[1], {start = test[2], _end = #test[1]}, env)
end
assert(calls == 1 and #out == 2)
print('Manual three-code isolation and native-quality delegation PASS')
