-- Full-pinyin gate: odd-length codes must reach the reranker, and the
-- double-pinyin sentence decoder must stay out of the full-pinyin path.
package.loaded.sbzr_nova_sentence = {
  init = function() end, fini = function() end,
  decode = function() error('full pinyin must not use the double-pinyin decoder') end,
}
function Candidate(kind, start, finish, text, comment)
  return {type = kind, start = start, _end = finish, text = text, comment = comment}
end
function ShadowCandidate(c, kind, text, comment)
  return Candidate(kind, c.start, c._end, text, comment)
end
local module = dofile('lua/sbzr_nova_rank.lua')

local score_calls, last_context = 0, nil
local env = {
  engine = { context = { input = 'nihao',
    get_option = function() return true end } },
  nova = {
    score = function(_, texts) score_calls = score_calls + 1; return {0, 1} end,
    score_context = function(_, texts, history)
      score_calls = score_calls + 1
      last_context = history
      return {0, 1}
    end,
  },
  pinyin = true,
}

local function rerank(code, candidates, history)
  env.engine.context.input = code
  module.current_history = history or ''
  module.last_active_time = os.time()
  local out = {}
  yield = function(c) out[#out + 1] = c end
  module.func({iter = function()
    local i = 0
    return function() i = i + 1; return candidates[i] end
  end}, env)
  return out
end

local han = {'你好', '你 好'}
local candidates = {
  Candidate('table', 0, 5, han[1], ''),
  Candidate('table', 0, 5, han[2], ''),
}
-- The second candidate is not pure Han, so only one is scoreable: the gate must
-- still run, not abort on the odd code length.
local out = rerank('nihao', candidates, '')
assert(score_calls == 0, 'single eligible candidate should not call the model')
assert(#out == 2, 'candidates must pass through unchanged')

candidates = {
  Candidate('table', 0, 5, '你好', ''),
  Candidate('table', 0, 5, '泥壕', ''),
}
out = rerank('nihao', candidates, '')
assert(score_calls == 1, 'odd-length full-pinyin code must reach the reranker')
assert(out[1].text == '泥壕', 'higher-context candidate should be promoted')

out = rerank('nihao', candidates, '今天晚上')
assert(last_context == '今天晚上', 'committed context must be forwarded')
assert(out[1].text == '泥壕')

-- User-coined phrases at rank 1 must not be demoted by Nova.
score_calls = 0
candidates = {
  Candidate('sbzr_user_phrases', 0, 7, '分桶', '〔自造词〕'),
  Candidate('phrase', 0, 7, '粪桶', ''),
}
out = rerank('fentong', candidates, '')
assert(score_calls == 0 and out[1].text == '分桶', 'user phrases must stay at rank 1')

-- Double pinyin keeps its even-length gate.
env.pinyin = false
score_calls = 0
candidates = {
  Candidate('table', 0, 5, '你好', ''),
  Candidate('table', 0, 5, '泥壕', ''),
}
out = rerank('nihao', candidates, '')
assert(score_calls == 0 and out[1].text == '你好', 'double pinyin still rejects odd codes')

print('Pinyin router PASS: odd lengths rerank, user phrases protected, decoder unused, double pinyin gate kept')
