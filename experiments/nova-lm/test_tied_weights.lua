-- Compare native builds from before and after the tied-weight storage change.
local function scorer(path)
  local open = assert(package.loadlib(path, 'luaopen_sbzr_nova_native'))
  return assert(open().load(arg[3], 4))
end
assert(#arg == 3, 'usage: lua5.4 test_tied_weights.lua BEFORE.so AFTER.so gpt2.gguf')
local before, after = scorer(arg[1]), scorer(arg[2])
local roots = {'我今天身体', '现在打字', '明天上午', '我们一起', '这个问题', '正常输入'}
local endings = {'不是很舒服', '感觉非常好', '需要再看看', '应该可以用', '已经完成了', '还有点问题'}
local count = 0
for _, root in ipairs(roots) do
  for _, tail in ipairs(endings) do
    local batch = {root .. tail, root .. '非常方便', root .. '可以继续使用'}
    local a, b = assert(before:score(batch)), assert(after:score(batch))
    assert(#a == #batch and #b == #batch)
    for i = 1, #batch do
      assert(a[i] == b[i], ('score changed: %s (%s vs %s)'):format(batch[i], a[i], b[i]))
      count = count + 1
    end
  end
end
print(('PASS: %d native scores exactly identical'):format(count))
