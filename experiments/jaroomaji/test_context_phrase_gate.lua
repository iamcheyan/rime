local gate = require('context_phrase_gate')
local x = {'洗濯物はベランダに干したままでかけちゃった', '洗濯物はベランダに干したまま出かけちゃった'}
local expected = x[2]
local y = gate.promote(x)
assert(y[1] == expected and y[2] == '洗濯物はベランダに干したままでかけちゃった')
local z = gate.promote({'廃車の予約', '歯医者の予約'})
assert(z[1] == '廃車の予約')
print('context phrase gate: 2 checks passed')
