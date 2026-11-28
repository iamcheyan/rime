local alternative = '今晚吃饭'
package.loaded.sbzr_nova_sentence = {
  init = function() end, fini = function() end,
  decode = function() return {{text = alternative}} end,
}
function Candidate(kind, start, finish, text, comment)
  return {type = kind, start = start, _end = finish, text = text, comment = comment}
end
function ShadowCandidate(c, kind, text, comment)
  return Candidate(kind, c.start, c._end, text, comment)
end
local module = dofile('experiments/nova-lm/sbzr_blind_candidates.lua')
local calls, scores = 0, nil
local env = {engine = {context = {input = 'abcdefgh'}}, freeze_order = true,
  scorer = {score_bounded = function() calls = calls + 1; return scores end},
  wait_ms = 16, max_score_keys = 48, score_limit = 2}
local function query()
  local out = {}
  yield = function(c) out[#out + 1] = c end
  module.func({iter = function()
    local i = 0
    return function()
      i = i + 1
      if i == 1 then return Candidate('sentence', 0, #env.engine.context.input, '今晚吃反', '') end
    end
  end}, env)
  return out[1].text
end
assert(query() == '今晚吃反' and calls == 1)
scores = {0, 1}
assert(query() == '今晚吃反' and calls == 1) -- late scores do not change displayed order
alternative = '今天吃饭'
assert(query() == '今天吃饭' and calls == 2) -- changed full candidate list invalidates
scores = {1, 0}
assert(query() == '今天吃饭' and calls == 2)
env.engine.context.input = 'abcdefghij'
assert(query() == '今晚吃反' and calls == 3)
env.freeze_order = false
scores = {0, 1}
assert(query() == '今天吃饭' and calls == 4)
print('Freeze-order PASS: same batch stable, changed input/list invalidates, opt-out works')
