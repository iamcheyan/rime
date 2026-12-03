package.path = os.getenv('PWD') .. '/lua/?.lua;' .. package.path
local recency = require("candidate_recency")
local now = os.time()
local fresh = recency.bonus(now, now)
local day_old = recency.bonus(now - 86400, now)
local week_old = recency.bonus(now - 7 * 86400, now)
local legacy = recency.bonus(0, now)
assert(fresh > day_old and day_old > week_old and week_old > legacy)
assert(math.abs(fresh - 0.5) < 1e-12)
assert(math.abs(day_old - 0.5 / math.exp(1)) < 1e-12)
assert(legacy == 0)
assert(recency.quality(1000, now, now) > recency.quality(1000, now - 86400, now))

local emitted = {}
_G.yield = function(candidate) emitted[#emitted + 1] = candidate end
_G.Candidate = function(kind, start, finish, text, comment)
  return {type=kind, start=start, _end=finish, text=text, comment=comment}
end
local zdy = dofile(os.getenv("PWD") .. "/lua/zdy_translator.lua")
zdy.func("umail", {start=0, _end=5}, {})
assert(#emitted == 3)
assert(emitted[1].quality == 1000 and emitted[2].quality == 1000)
assert(emitted[1].quality < 1000000000)

package.preload.ascii_learning = function()
  return {query=function() return {
    {text='recentword', updated_at=now},
    {text='olderword', updated_at=now - 86400},
  } end}
end
emitted = {}
local learned_ascii = dofile(os.getenv('PWD') .. '/lua/learned_ascii_translator.lua')
learned_ascii.func('word', {start=0, _end=4}, {})
assert(emitted[1].text == 'recentword' and emitted[2].text == 'olderword')
assert(emitted[1].quality > emitted[2].quality)
assert(emitted[1].quality < 1000000000)

emitted = {}
_G.rime_api = {get_user_data_dir=function() return os.getenv('PWD') end}
local shortcut = dofile(os.getenv('PWD') .. '/lua/jaroomaji_shortcut.lua')
shortcut.init({})
shortcut.func('arig', {start=0, _end=4}, {engine={context={input='arig'}}})
assert(#emitted > 0 and emitted[1].text == 'ありがとう')
assert(emitted[1].quality == 99998 / 100000000)

emitted = {}
local prediction = dofile("lua/jp_predictive_filter.lua")
local native = {type="script", start=0, _end=4, text="ありっ", comment="", quality=0.25}
local translation = {iter=function() local done=false; return function() if done then return nil end; done=true; return native end end}
prediction.func(translation, {engine={context={input="arig"}}})
assert(emitted[1] == native)
assert(#emitted > 1 and emitted[2].text == "ありがとう")
assert(emitted[2].quality == native.quality)

print(string.format("recency and candidate-priority checks: fresh=%.6f day=%.6f week=%.6f legacy=%.6f", fresh, day_old, week_old, legacy))
