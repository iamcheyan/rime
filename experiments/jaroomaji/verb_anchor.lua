-- Experimental guard: do not replace an explicit, verified verb suffix with a
-- different homophone. Reading and spelling must both match the Rime source.
local M = {}
local function ends(text, suffix)
  return #text >= #suffix and text:sub(-#suffix) == suffix
end

function M.build(rows)
  local by_reading = {}
  for _, row in ipairs(rows) do
    local text, reading = row[1], row[2]
    if #reading >= 9 and #text >= 9 then
      by_reading[reading] = by_reading[reading] or {}
      by_reading[reading][text] = true
    end
  end
  local result = {}
  for reading, texts in pairs(by_reading) do
    result[#result + 1] = {reading = reading, texts = texts}
  end
  table.sort(result, function(a, b)
    if #a.reading ~= #b.reading then return #a.reading > #b.reading end
    return a.reading < b.reading
  end)
  return result
end

function M.load(root, projection)
  local rows = {}
  -- Only explicit, attested lexical forms; not phrase-level auxiliaries.
  for _, name in ipairs({'verb_forms', 'sudachi_verbs', 'polite_forms'}) do
    local file = io.open(root .. '/sbzr.chrome.extension/dicts.jp/jaroomaji.' .. name .. '.dict.yaml', 'r')
    if file then
      for line in file:lines() do
        if line:sub(1, 1) ~= '#' then
          local text, code = line:match('^([^\t]+)\t([a-z ]+)\t%d+%s*$')
          if text then
            local reading = projection:apply(code:gsub(' ', ''))
            if reading and reading ~= '' then rows[#rows + 1] = {text, reading} end
          end
        end
      end
      file:close()
    end
  end
  return M.build(rows)
end

function M.supported_source(entries, reading, original, results)
  if type(results) ~= 'table' or results[2] ~= original then return false end
  return M.keep_source(entries, reading, original, results[1])
end

function M.keep_source(entries, reading, original, proposed)
  for _, entry in ipairs(entries) do
    if ends(reading, entry.reading) then
      local source_ok, model_ok = false, false
      for text in pairs(entry.texts) do
        if ends(original, text) then
          local prefix = original:sub(1, #original - #text)
          -- Require an identical nonempty left side and equal UTF-8 byte
          -- length: this guard only covers a local same-width substitution,
          -- never a correction of an earlier segmentation or omitted word.
          source_ok = source_ok or (#prefix > 0 and #original == #proposed and
            proposed:sub(1, #prefix) == prefix)
        end
        model_ok = model_ok or ends(proposed, text)
      end
      -- Only the longest recognized reading is relevant. If two legal forms
      -- share it, either is acceptable to the guard (not necessarily to gold).
      return source_ok and not model_ok
    end
  end
  return false
end
return M
