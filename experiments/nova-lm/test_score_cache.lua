-- lua test_score_cache.lua /path/to/test/module.so /path/to/gpt2.gguf
local open = assert(package.loadlib(arg[1], 'luaopen_sbzr_nova_native'))
local scorer = assert(open().load(arg[2], 6))
local a = {'我今天身体不是很舒服', '我今天身体不适很舒服'}
local b = {a[2], a[1]}
local expected = assert(scorer:score(a))
assert(#expected == 2)
for _ = 1, 10 do
  local actual = assert(scorer:score_bounded(a, 1))
  assert(actual[1] == expected[1] and actual[2] == expected[2])
end
local actual = assert(scorer:score(b))
assert(actual[1] == expected[2] and actual[2] == expected[1])
-- A cold bounded batch may time out; retry only the same complete batch,
-- allowing the worker to finish between calls. Never accept a shorter score list.
local c = {'使用这个打长句非常方便', '使用这个大长句非常方便'}
local reference = assert(scorer:score(c))
local fresh = assert(open().load(arg[2], 6))
local cold = fresh:score_bounded(c, 1)
local result = cold
local deadline = os.clock() + 10
while not result and os.clock() < deadline do
  local wait = os.clock() + .01
  while os.clock() < wait do end
  result = fresh:score_bounded(c, 1)
end
assert(result and #result == 2)
assert(result[1] == reference[1] and result[2] == reference[2])
assert(fresh:score_bounded({'混入ASCII abc', c[1]}, 1) == nil)
assert(scorer:score_bounded(a, 1)[1] == expected[1])
local batch = {a[1], a[2], '使用这个打长句非常方便', '今天打字的效果非常舒服',
  '我们现在应该可以休息了', '明天上午再来看看这个问题'}
local full = assert(scorer:score(batch))
assert(#full == 6)
for n = 2, 6 do
  local subset = {}
  for i = 1, n do subset[i] = batch[i] end
  local scores = assert(scorer:score(subset))
  for i = 1, n do assert(math.abs(scores[i] - full[i]) < 1e-4) end
end
local stats = scorer:stats()
assert(stats.hits >= 11 and stats.launched >= 3 and stats.calls >= stats.hits)
-- Keep an unrelated long batch in flight; an already cached batch remains usable.
local long = {}
for i = 1, 12 do long[i] = string.rep('今天打字很舒服', 3) .. '好' end
scorer:score_bounded(long, 1)
local before = scorer:stats().hits
local hot = assert(scorer:score_bounded(a, 1))
assert(hot[1] == expected[1] and scorer:stats().hits == before + 1)
print('Score cache PASS: exact repeat, batch order, cold timeout retry and invalid candidate rejection')
