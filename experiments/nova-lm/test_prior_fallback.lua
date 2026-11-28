-- Run from repository root with Lua 5.2 or later.
local alternatives = {}
package.loaded.sbzr_nova_sentence = {
  init = function() end,
  fini = function() end,
  decode = function() return alternatives end,
}
function Candidate(kind, start, finish, text, comment)
  return {type = kind, start = start, _end = finish, text = text, comment = comment}
end
function ShadowCandidate(c, kind, text, comment)
  return Candidate(kind, c.start, c._end, text, comment)
end
local filter = dofile('experiments/nova-lm/sbzr_blind_candidates.lua')
local function run(native_type, scores, margin, alternative, same_length)
  local keys = 'abcdefgh'
  alternatives = type(alternative) == 'table' and alternative or {{text = alternative or '今晚吃饭'}}
  local env = {
    engine = {context = {input = keys}},
    search_policy = {max_keys = 112, bigrams = {['今晚'] = 3, ['晚吃'] = 2, ['吃饭'] = 3}},
    scorer = {score_bounded = function() return scores end},
    same_length_scores = same_length,
    prior_margin = margin, wait_ms = 16, max_score_keys = 48, score_limit = 2,
  }
  local yielded = {}
  yield = function(c) yielded[#yielded + 1] = c end
  local values = {Candidate(native_type, 0, #keys, '今晚吃反', ''), Candidate('table', 0, 4, '今晚', '')}
  filter.func({iter = function()
    local i = 0
    return function() i = i + 1; return values[i] end
  end}, env)
  return yielded
end

local function top(...) return run(...)[1].text end
assert(top('sentence', nil, 0.16) == '今晚吃饭')
assert(top('sentence', nil, nil) == '今晚吃反')
assert(top('sentence', {0, -1}, 0.16) == '今晚吃反')
assert(top('sentence', {0, 1}, 0.16) == '今晚吃饭')
assert(top('sentence', nil, 0.16, '吃饭') == '今晚吃反')
assert(top('zdy', nil, 0.16) == '今晚吃反')
assert(top('user_phrase', nil, 0.16) == '今晚吃反')
assert(top('sentence', nil, 4) == '今晚吃反')
assert(top('sentence', {0, 1}, nil, {{text = '吃饭'}, {text = '今晚吃饭'}}, true) == '今晚吃饭')
assert(top('sentence', {0, 1}, nil, {{text = '吃饭'}}, true) == '今晚吃反')
local fallback = run('sentence', nil, 0.16)
assert(#fallback == 3 and fallback[1].comment == '〔搭配〕')
assert(fallback[2].text == '今晚吃反' and fallback[3].text == '今晚')
print('Prior fallback tests passed: timeout, opt-in, model precedence, length, threshold and protected candidates')
