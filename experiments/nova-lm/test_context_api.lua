-- Native API smoke test for context-aware candidate scoring.
local open = assert(package.loadlib(arg[1], 'luaopen_sbzr_nova_native'))
local scorer = assert(open().load(arg[2], 4, true))
local scores_a = assert(scorer:score_context({'事业', '视野'}, '她毕业后开始自己的'))
local scores_b = assert(scorer:score_context({'事业', '视野'}, '登上山顶可以开阔'))
assert(#scores_a == 2 and #scores_b == 2)
assert(scores_a[1] > scores_a[2], 'career context should prefer 事业')
assert(scores_b[2] > scores_b[1], 'horizon context should prefer 视野')
print('Context API PASS: same candidates change order under different Chinese contexts')
