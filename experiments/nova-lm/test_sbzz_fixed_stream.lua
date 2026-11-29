-- Run from the repository root: lua5.4 experiments/nova-lm/test_sbzz_fixed_stream.lua
local consumed, output = 0, {}
package.loaded.lib = {
  yield = function(c) output[#output + 1] = c; coroutine.yield() end,
  current = function(ctx) return ctx.input end,
  Candidate = function(kind, start, finish, text, comment)
    return {type = kind, start = start, _end = finish, text = text, comment = comment}
  end,
}
package.loaded['sbxlm.core'] = {state = {}}
local filter = dofile('lua/sbxlm/fix.lua')
local function run(schema, phrases, expected, want_streaming)
  consumed, output = 0, {}
  local segment = {start = 0, _end = 2}
  local ctx = {input = 'ni', get_option = function() return false end,
    composition = {toSegmentation = function() return {back = function() return segment end} end}}
  local env = {fixed = {ni = phrases}, engine = {context = ctx, schema = {
    schema_id = schema, config = {get_bool = function() return false end}}}}
  local entries = {'泥', '你', '逆', '尼', '拟', '你', '倪', '匿'}
  local co = coroutine.wrap(function() filter.func({iter = function() return function()
    consumed = consumed + 1
    local text = entries[consumed]
    if text then return {type = 'table', text = text, comment = 'original'} end
  end end}, env) end)
  for i = 1, #expected do
    co()
    assert(output[i] and output[i].text == expected[i], ('unexpected candidate #%d'):format(i))
    if want_streaming and i == 3 then assert(consumed == 4, 'fixed filter drained the source before returning the next candidate') end
  end
  co()
  assert(#output == #expected)
end
local expected = {'你', '尼', '泥', '逆', '拟', '倪', '匿'}
run('sbzz', {'你', '尼'}, expected, true)
run('sbhz', {'你', '尼'}, expected, false)
run('sbzz', {'你', '不存在'}, {'你', '不存在', '泥', '逆', '尼', '拟', '倪', '匿'}, false)
print('PASS: SBZZ streams after fixed entries, preserves order and suppresses duplicates; missing fixed entries still work')
