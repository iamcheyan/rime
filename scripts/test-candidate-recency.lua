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

-- Re-selecting a learned phrase candidate refreshes its stored recency.
local phrase_module = dofile(os.getenv('PWD') .. '/lua/sbzr_user_phrases.lua')
local refreshed
local phrase_db = {
  loaded=function() return true end,
  fetch=function(_, key)
    if key == 'sbzr\tffuots' then return 'v2\t1\t1\t分桶' end
  end,
  update=function(_, key, value) refreshed = {key=key, value=value} end,
}
_G.LevelDb = function() return phrase_db end
local update_callback, commit_callback
local phrase_context = {
  input='ffuots',
  composition={toSegmentation=function()
    return {size=1, get_at=function()
      return {get_selected_candidate=function() return {type='sbzr_user_phrases'} end}
    end}
  end},
  get_commit_text=function() return '分桶' end,
}
local phrase_env = {
  engine={
    schema={schema_id='sbzr'},
    context={
      update_notifier={connect=function(_, callback) update_callback=callback; return {disconnect=function() end} end},
      commit_notifier={connect=function(_, callback) commit_callback=callback; return {disconnect=function() end} end},
    },
  },
}
phrase_module.init(phrase_env)
update_callback(phrase_context)
commit_callback(phrase_context)
local count, updated, text = refreshed.value:match('^v2\t(%d+)\t(%d+)\t(.+)$')
assert(refreshed.key == 'sbzr\tffuots' and count == '2' and text == '分桶')
assert(tonumber(updated) >= now)
phrase_module.fini(phrase_env)

-- Recent selections move ahead of static candidates, regardless of candidate type.
_G.rime_api = {get_user_data_dir=function() return os.getenv('PWD') end}
local records = {}
local recent_db = {
  loaded=function() return true end,
  fetch=function(_, key) return records[key] end,
  update=function(_, key, value) records[key] = value end,
}
_G.LevelDb = function() return recent_db end
local recent_update, recent_commit
local selected_type = 'table'
local recent_context = {input='fanfun', text='反复调试'}
function recent_context:get_commit_text() return self.text end
recent_context.composition={toSegmentation=function()
  return {size=1, get_at=function()
    return {get_selected_candidate=function() return {type=selected_type} end}
  end}
end}
local recent_env = {
  engine={schema={schema_id='sbzr'}, context={
    update_notifier={connect=function(_, callback) recent_update=callback; return {disconnect=function() end} end},
    commit_notifier={connect=function(_, callback) recent_commit=callback; return {disconnect=function() end} end},
  }},
}
local recent_filter = dofile(os.getenv('PWD') .. '/lua/recent_selection_filter.lua')
recent_filter.init(recent_env)
recent_update(recent_context)
recent_commit(recent_context)
recent_context.input, recent_context.text = 'ffuots', '分桶'
recent_update(recent_context)
recent_commit(recent_context)
assert(records['sbzr\tffuots'] == 'v1\trecent\t分桶')
local other = {type='table', start=0, _end=6, text='静态首选'}
local selected = {type='sbzr_user_phrases', start=0, _end=6, text='分桶'}
local model = {type='table', start=0, _end=6, text='模型候选', comment='〔GPT-2〕'}
local tail = {type='table', start=0, _end=6, text='其他词'}
local candidates, index = {other, selected, tail}, 0
local recent_translation = {iter=function()
  return function() index=index+1; return candidates[index] end
end}
recent_env.engine.context.input = 'ffuots'
emitted = {}
recent_filter.func(recent_translation, recent_env)
assert(emitted[1] == selected and emitted[2] == other and emitted[3] == tail)

-- A model-ranked candidate outranks an ordinary recent selection.
candidates, index = {other, model, selected, tail}, 0
emitted = {}
recent_filter.func(recent_translation, recent_env)
assert(emitted[1] == model and emitted[2] == other)

-- An explicitly learned user phrase remains above the model candidate.
selected_type = 'sbzr_user_phrases'
recent_update(recent_context)
recent_commit(recent_context)
assert(records['sbzr\tffuots'] == 'v1\tuser\t分桶')
candidates, index = {model, other, selected, tail}, 0
emitted = {}
recent_filter.func(recent_translation, recent_env)
assert(emitted[1] == selected and emitted[2] == model)
recent_filter.fini(recent_env)

 emitted = {}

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
