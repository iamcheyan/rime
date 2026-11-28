-- From the Rime repository root: lua experiments/nova-lm/test_incremental.lua
local decoder = dofile('lua/sbzr_nova_sentence.lua')
local dictionary = {
  ab = {{text = '你', weight = -7}, {text = '泥', weight = -9}},
  cd = {{text = '好', weight = -8}},
  ef = {{text = '吗', weight = -9}},
  gh = {{text = '呀', weight = -10}},
  abcd = {{text = '你好', weight = -7}},
  abcdefgh = {{text = '你好呀', weight = -6}},
  efgh = {{text = '吗呀', weight = -10}},
}

local function environment()
  local memory = {}
  function memory:dict_lookup(code)
    self.entries = dictionary[code]
    return self.entries ~= nil
  end
  function memory:iter_dict()
    local i = 0
    return function()
      i = i + 1
      return self.entries[i]
    end
  end
  return {sentence_memory = memory, sentence_cache = {}}
end

local cached, fresh = environment(), environment()
local policy = {incremental = true, max_keys = 112, max_chars = 65, absolute_weight = 0.30}
local baseline = {max_keys = 112, max_chars = 65, absolute_weight = 0.30}
local inputs = {
  'abcdefgh', 'abcdefgh', 'abcdefghab', 'abcdefghabcd',
  'abcdefghab', 'abcdefgh', 'abcdefcd', 'abcdefcdab',
  'abcdzzcdab', 'abcdefghabcd', 'abcdabcdabcd', 'abcdefgh',
}
for _, keys in ipairs(inputs) do
  local a, b = decoder.decode(keys, cached, policy), decoder.decode(keys, fresh, baseline)
  assert(#a == #b, keys)
  for i, row in ipairs(a) do
    assert(row.text == b[i].text and row.cost == b[i].cost and row.shape == b[i].shape, keys)
  end
end
assert(#decoder.decode('abcdefghabcd', cached, policy) > 0)
policy.absolute_weight = 0.8
baseline.absolute_weight = 0.8
local a, b = decoder.decode('abcdefghabcd', cached, policy), decoder.decode('abcdefghabcd', fresh, baseline)
assert(#a == #b)
for i, row in ipairs(a) do assert(row.text == b[i].text and row.cost == b[i].cost) end
local pairs = {['你好'] = 3, ['好吗'] = 4, ['吗呀'] = 2, ['你好吗'] = 2, ['好吗呀'] = 5}
policy.bigrams, baseline.bigrams = pairs, pairs
for _, weight in ipairs({0.16, 0.3, 0}) do
  policy.bigram_weight, baseline.bigram_weight = weight, weight
  policy.trigram_weight, baseline.trigram_weight = weight, weight
  for _, keys in ipairs(inputs) do
    local x, y = decoder.decode(keys, cached, policy), decoder.decode(keys, fresh, baseline)
    assert(#x == #y, keys)
    for i, row in ipairs(x) do assert(row.text == y[i].text and row.cost == y[i].cost, keys) end
  end
end
local test = {bigrams = {['你好吗'] = 2, ['好吗呀'] = 5}}
local function cost(rows, shape)
  for _, row in ipairs(rows) do
    if row.text == '你好吗呀' and row.shape == shape then return row.cost end
  end
end
local without = decoder.decode('abcdefgh', environment(), test)
test.trigram_weight = 0.25
local with = decoder.decode('abcdefgh', environment(), test)
assert(math.abs(cost(without, '44') - cost(with, '44') - 1.75) < 1e-9)
local reversed = decoder.decode('abcdefgh', cached, {
  reverse = true, bigrams = {['吗好你'] = 2, ['呀吗好'] = 5}, trigram_weight = 0.25,
})
assert(math.abs(cost(reversed, '44') - cost(with, '44')) < 1e-9)
for _, field in ipairs({'per_head', 'per_tail', 'recombine'}) do
  policy[field], baseline[field] = 1, 1
  for _, keys in ipairs(inputs) do
    local x, y = decoder.decode(keys, cached, policy), decoder.decode(keys, fresh, baseline)
    assert(#x == #y, keys)
    for i, row in ipairs(x) do assert(row.text == y[i].text and row.cost == y[i].cost, keys) end
  end
  policy[field], baseline[field] = nil, nil
end
-- A narrow beam forces pruning, so later edits can change earlier lookahead.
policy.beam, baseline.beam = 1, 1
policy.bigram_weight, baseline.bigram_weight = 0.16, 0.16
policy.lookahead, baseline.lookahead = 0.48, 0.48
for _, keys in ipairs(inputs) do
  local x, y = decoder.decode(keys, cached, policy), decoder.decode(keys, fresh, baseline)
  assert(#x == #y, keys)
  for i, row in ipairs(x) do
    assert(row.text == y[i].text and row.cost == y[i].cost and row.shape == y[i].shape, keys)
  end
end
-- The two distinct prefixes with the same ending must both remain eligible.
local exact = decoder.decode('abcdefgh', environment(), {exact_k = 6, beam = 1, per_shape = 1})
local texts = {}
for i, row in ipairs(exact) do
  assert(i == 1 or exact[i - 1].cost <= row.cost)
  assert(not texts[row.text])
  texts[row.text] = true
end
assert(texts['你好吗呀'] and texts['泥好吗呀'])
assert(not texts['你好呀']) -- single-chunk candidates are Rime's job
local transition = {['你好|吗呀'] = 4}
policy.bigrams, baseline.bigrams = transition, transition
for _, weight in ipairs({0, 0.25, 0.5, 0}) do
  policy.word_weight, baseline.word_weight = weight, weight
  for _, keys in ipairs(inputs) do
    local x, y = decoder.decode(keys, cached, policy), decoder.decode(keys, fresh, baseline)
    assert(#x == #y, keys)
    for i, row in ipairs(x) do assert(row.text == y[i].text and row.cost == y[i].cost, keys) end
  end
end
local before = decoder.decode('abcdefgh', environment(), {bigrams = transition})
local after = decoder.decode('abcdefgh', environment(), {bigrams = transition, word_weight = 0.25})
assert(math.abs(cost(before, '44') - cost(after, '44') - 1) < 1e-9)
local function score_prefix(texts)
  local scores = {}
  for i, text in ipairs(texts) do scores[i] = text:find('泥', 1, true) and 1 or 0 end
  return scores
end
policy.prefix_score, baseline.prefix_score = score_prefix, score_prefix
policy.prefix_weight, baseline.prefix_weight = 0.3, 0.3
for _, keys in ipairs(inputs) do
  local x, y = decoder.decode(keys, cached, policy), decoder.decode(keys, fresh, baseline)
  assert(#x == #y, keys)
  for i, row in ipairs(x) do assert(row.text == y[i].text and row.cost == y[i].cost, keys) end
end
dictionary.abc = {{text = '你', weight = -7}}
local odd_env = environment()
local legacy = decoder.decode('abcdefghabc', odd_env, {max_keys = 112})
assert(#legacy == 0)
local odd = decoder.decode('abcdefghabc', odd_env, {all_codes = true, max_keys = 112})
local found = false
for _, row in ipairs(odd) do if row.text == '你好吗呀你' then found = true end end
assert(found)
local restricted = decoder.decode('abcdefghabc', environment(), {odd_short = true, max_keys = 112})
local has_short = false
for _, row in ipairs(restricted) do
  if row.text == '你好吗呀你' then has_short = true end
  local n = 0
  for _ in row.shape:gmatch('3') do n = n + 1 end
  assert(n == 1)
end
assert(has_short)
local even_a = decoder.decode('abcdefgh', environment(), {max_keys = 112})
local even_b = decoder.decode('abcdefgh', environment(), {odd_short = true, max_keys = 112})
assert(#even_a == #even_b)
for i, row in ipairs(even_a) do assert(row.text == even_b[i].text and row.cost == even_b[i].cost) end
print('Incremental parity and restricted explicit-short-code tests passed')
