-- Shortcuts are complete inputs, never pieces of a kana-kanji sentence.
local M = {}
local entries
function M.init(env)
  if entries then return end
  entries = {}
  local path = rime_api.get_user_data_dir() .. '/sbzr.chrome.extension/dicts.jp/jaroomaji.abbrev.dict.yaml'
  local file = io.open(path, 'r')
  if not file then return end
  for line in file:lines() do
    if line:sub(1, 1) ~= '#' then
      local text, code = line:match('^([^\t]+)\t([a-z]+)\t%d+%s*$')
      if code then
        entries[code] = entries[code] or {}
        table.insert(entries[code], text)
      end
    end
  end
  file:close()
end
function M.func(input, seg, env)
  if seg.start ~= 0 or input ~= env.engine.context.input then return end
  for i, text in ipairs(entries[input] or {}) do
    local cand = Candidate('jp_shortcut', seg.start, seg._end, text, '〔略〕')
    cand.quality = 100 - i * 0.001
    yield(cand)
  end
end
return M
