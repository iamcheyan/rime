-- Shortcuts are complete inputs, never pieces of a kana-kanji sentence.
local M = {}
local entries
function M.init(env)
  if entries then return end
  entries = {}
  local path = rime_api.get_user_data_dir() .. '/rime-data/dicts.jp/jaroomaji.abbrev.dict.yaml'
  local file = io.open(path, 'r')
  if not file then return end
  for line in file:lines() do
    if line:sub(1, 1) ~= '#' then
      local text, code, weight = line:match('^([^\t]+)\t([a-z]+)\t(%d+)%s*$')
      if code then
        entries[code] = entries[code] or {}
        table.insert(entries[code], {text=text, weight=tonumber(weight) or 0})
      end
    end
  end
  file:close()
end
function M.func(input, seg, env)
  if seg.start ~= 0 or input ~= env.engine.context.input then return end
  local ranked = entries[input] or {}
  table.sort(ranked, function(a, b)
    if a.weight ~= b.weight then return a.weight > b.weight end
    return a.text < b.text
  end)
  for _, entry in ipairs(ranked) do
    local cand = Candidate('jp_shortcut', seg.start, seg._end, entry.text, '〔略〕')
    cand.quality = entry.weight / 100000000
    yield(cand)
  end
end
return M
