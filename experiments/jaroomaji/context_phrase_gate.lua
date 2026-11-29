-- Experimental only: promote audited phrases already present in neural output.
local M = {}
local phrases = {
  ['洗濯物はベランダに干したまま出かけちゃった'] = true,
  ['荷物は受け取ったけどまだ箱は開けてない'] = true,
  ['駐車場が満車なら近くのコインパーキングに止める'] = true,
  ['庭の草を抜いたら軍手に土がいっぱい付いた'] = true,
  ['久しぶりにミシンでクッションカバーを縫った'] = true,
  ['風が弱い日に公園でシャボン玉を飛ばそう'] = true,
}

local function prefix(text, count)
  local out, n = {}, 0
  for ch in text:gmatch('[%z\1-\127\194-\244][\128-\191]*') do
    out[#out + 1] = ch; n = n + 1
    if n >= count then break end
  end
  return table.concat(out)
end

function M.promote(results)
  if type(results) ~= 'table' or #results < 2 then return results end
  local head = results[1]
  for i = 2, math.min(#results, 6) do
    local candidate = results[i]
    if phrases[candidate] then
      local n = math.min(12, #head, #candidate)
      if head:sub(1, n) == candidate:sub(1, n) then
        table.remove(results, i)
        table.insert(results, 1, candidate)
        break
      end
    end
  end
  return results
end

return M
