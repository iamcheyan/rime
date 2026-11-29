-- Run from the repository root: lua5.4 experiments/nova-lm/test_sbzz_rank.lua
package.path = 'lua/?.lua;' .. package.path
local loads, scores, memories, decodes = 0, 0, 0, 0
package.loaded.sbzr_nova_sentence = {
  init = function(env) memories = memories + 1; env.sentence_memory = true end,
  fini = function() end,
  decode = function(_, env, policy)
    decodes = decodes + 1
    if env.engine.schema.schema_id == 'sbzz' then
      assert(policy and policy.incremental, 'SBZZ must reuse unchanged decoder prefixes')
    else
      assert(policy == nil, 'SBZR decoder policy must stay unchanged')
    end
    return {}
  end,
}
package.loadlib = function(path, symbol)
  assert(path == 'test.so' and symbol == 'luaopen_sbzr_nova_native')
  return function() return {load = function(model, threads)
    assert(model == 'test.gguf' and threads == 4)
    loads = loads + 1
    return {score = function(_, texts)
      scores = scores + 1
      local result = {}
      for i = 1, #texts do result[i] = i - 1 end
      return result
    end}
  end} end
end
function ShadowCandidate(c, _, text, comment)
  return {text = text, type = c.type, start = c.start, _end = c._end, comment = comment}
end
local rank = require('sbzr_nova_rank')
local function env(id, option)
  local values = {['sbzr_nova/library'] = 'test.so', ['sbzr_nova/model'] = 'test.gguf'}
  return {engine = {schema = {schema_id = id, config = {
    get_string = function(_, k) return values[k] end,
    get_list = function() return {size = 0} end,
  }}, context = {input = 'abcdefgh', get_option = function(_, k) return option[k] end}}}
end
local function query(e, kind, finish, supplied)
  local out = {}
  yield = function(c) out[#out + 1] = c.text end
  local rows = supplied or {
    {text = '今晚吃反', type = kind or 'sentence', start = 0, _end = finish or 8},
    {text = '今晚吃饭', type = 'sentence', start = 0, _end = 8},
  }
  rank.func({iter = function() local i = 0; return function() i = i + 1; return rows[i] end end}, e)
  return out[1]
end
local options = {sbzr_nova_on = true, sbzz_nova_on = false}
local zz = env('sbzz', options)
rank.init(zz)
assert(loads == 0 and memories == 0, 'SBZZ must load lazily')
assert(query(zz) == '今晚吃反' and scores == 0)
options.sbzz_nova_on = true
assert(query(zz, 'fixed') == '今晚吃反' and loads == 0, 'fixed candidates must not invoke Nova')
assert(query(zz, nil, 4) == '今晚吃反' and loads == 0, 'partial commits must not invoke Nova')
assert(query(zz, 'sbzr_learned_sentence') == '今晚吃反' and loads == 0, 'local learned candidate stays pinned')
assert(query(zz) == '今晚吃饭' and loads == 1 and memories == 1 and scores == 1)
local zr = env('sbzr', options)
rank.init(zr)
assert(loads == 1 and memories == 2, 'SBZR must reuse the loaded native scorer')
assert(query(zr) == '今晚吃饭' and scores == 2)
options.sbzz_nova_on = false
assert(query(zz) == '今晚吃反' and query(zr) == '今晚吃饭' and scores == 3)
options.sbzz_nova_on = true
local full = {}
for i = 1, 12 do
  full[i] = {text = '今晚吃' .. utf8.char(0x4e00 + i), type = 'sentence', start = 0, _end = 8}
end
local previous = decodes
assert(query(zz, nil, nil, full) == full[#full].text)
assert(decodes == previous, 'a full SBZZ scoring batch cannot accept decoder output')
assert(query(zr, nil, nil, full) == full[#full].text)
assert(decodes == previous + 1, 'SBZR decoding path stays unchanged')
print('PASS: SBZZ lazy load, protected candidates, independent switches and full-batch decode skip')
