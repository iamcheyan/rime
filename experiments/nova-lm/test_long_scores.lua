local module = assert(package.loadlib(arg[1], 'luaopen_sbzr_nova_native'))()
local scorer = assert(module.load(arg[2], 6, true))
local text = string.rep('今天打字很舒服', 9) -- 63 characters
local batch = {text .. '好', text .. '啊'}
assert(#batch[1] == 64 * 3)
local result = assert(scorer:score(batch))
assert(#result == 2 and result[1] == result[1] and result[2] == result[2])
local repeated = assert(scorer:score_bounded(batch, 1))
assert(repeated[1] == result[1] and repeated[2] == result[2])
local oversized = {}
for i = 1, 12 do oversized[i] = text .. '好' end
assert(scorer:score(oversized) == nil) -- would exceed 512 nodes without sharing
assert(scorer:score({text .. '好好好', text}) == nil) -- 66-character limit
local short = assert(scorer:score({'我今天身体很舒服', '我今天身体不舒服'}))
assert(#short == 2)
print('Long scoring PASS: 64-character batch, cache, capacity rejection and recovery')
