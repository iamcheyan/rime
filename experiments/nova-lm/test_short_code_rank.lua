-- Short double-pinyin phrases must reach Nova without inventing context.
package.loaded.sbzr_nova_sentence = {
  init = function() end, fini = function() end,
  decode = function() return {} end,
}
function Candidate(kind, start, finish, text, comment)
  return {type = kind, start = start, _end = finish, text = text, comment = comment}
end
function ShadowCandidate(c, kind, text, comment)
  return Candidate(kind, c.start, c._end, text, comment)
end
local module = dofile('lua/sbzr_nova_rank.lua')
local score_calls, contexts, nova_enabled = 0, {}, true
local env = {
  engine = {context = {input = 'abcd', get_option = function(_, name)
    return name == 'sbzr_nova_on' and nova_enabled
  end}},
  nova = {
    score = function() error('short words must not use legacy score()') end,
    score_context = function(_, texts, context)
      score_calls = score_calls + 1
      contexts[#contexts + 1] = context
      if context == '' then return {0, 1} end
      return {1, 0}
    end,
  },
  pinyin = false,
  enabled = true,
}
local function rerank(code, candidates, history, enabled)
  env.engine.context.input, nova_enabled = code, enabled ~= false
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
local candidates = {Candidate('phrase', 0, 4, '你好', ''), Candidate('phrase', 0, 4, '泥壕', '')}
local out = rerank('abcd', candidates, '')
assert(score_calls == 1 and contexts[1] == '', 'short score uses truthful empty context')
assert(out[1].text == '泥壕', 'Nova can promote a two-character candidate')
out = rerank('abcd', candidates, '今天')
assert(score_calls == 2 and contexts[2] == '今天', 'committed context is passed unchanged')
assert(out[1].text == '你好', 'real context can reverse the ranking')
out = rerank('abcd', candidates, '', false)
assert(score_calls == 2 and out[1].text == '你好', 'disabling Nova preserves source order')
-- Short one-syllable code is below the existing minimum input length and must
-- pass through; Japanese/mixed text must never be treated as an all-Han phrase.
out = rerank('ab', candidates, '')
assert(score_calls == 2, 'short code below two syllables is not scored')
out = rerank('abcd', {Candidate('phrase', 0, 4, '日本語', ''), Candidate('phrase', 0, 4, '你好A', '')}, '')
assert(score_calls == 2 and #out == 2, 'Japanese and mixed candidates pass through safely')
print('Short-code Nova rank PASS: empty/real context, toggle, short input, Japanese and mixed text')
