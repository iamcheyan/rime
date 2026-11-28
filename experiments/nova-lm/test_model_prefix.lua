-- Compare cached model prefixes to a fresh full forward pass, including resets.
local module = assert(package.loadlib(arg[1], 'luaopen_sbzr_nova_native'))()
local fresh = assert(module.load(arg[2], 6, false))
local cached = assert(module.load(arg[2], 6, true))
local roots = {'我今天身体', '现在打字', '明天上午', '我们一起', '这个问题', '正常输入'}
local endings = {'不是很舒服', '感觉非常好', '需要再看看', '应该可以用', '已经完成了', '还有点问题'}
for n = 1, 90 do
  local root = roots[(n - 1) % #roots + 1]
  local tail = endings[math.floor((n - 1) / #roots) % #endings + 1]
  local batch = {root .. tail, root .. '非常方便'}
  if n % 3 == 0 then batch = {batch[2], batch[1], root .. '可以继续使用'} end
  local a, b = assert(fresh:score(batch)), assert(cached:score(batch))
  assert(#a == #b)
  for i = 1, #a do assert(math.abs(a[i] - b[i]) < 1e-4, n .. ':' .. i) end
end
print('Model prefix score parity PASS: 90 batches with extension, replacement, order changes and capacity turnover')
