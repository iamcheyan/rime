-- Bounded full-coverage SBZR decoder. No new codes or free-form generation.
local M = {}
local widths = {2, 4, 6, 8}
local default_beam, default_options, default_per_shape = 36, 6, 5

function M.init(env)
  env.sentence_memory = Memory(env.engine, env.engine.schema, 'translator')
  env.sentence_cache = {}
end

function M.fini(env)
  if env.sentence_memory then env.sentence_memory:disconnect() end
end

local function reverse_han(text)
  local chars = {}
  for i = #text - 2, 1, -3 do chars[#chars + 1] = text:sub(i, i + 2) end
  return table.concat(chars)
end

local function lookup(code, env, options, reverse)
  local key = (reverse and 'r' or 'f') .. options .. ':' .. code
  if reverse then code = code:reverse() end
  local cache, memory = env.sentence_cache, env.sentence_memory
  if cache[key] then return cache[key] end
  if env.sentence_cache_size == 512 then
    cache = {}; env.sentence_cache = cache; env.sentence_cache_size = 0
  end
  local entries, seen = {}, {}
  if memory:dict_lookup(code, false, options * 2) then
    for e in memory:iter_dict() do
      if not seen[e.text] and e.text:match('^[\228-\233\128-\191]+$') and #e.text % 3 == 0 then
        seen[e.text] = true
        entries[#entries + 1] = {text = reverse and reverse_han(e.text) or e.text, weight = e.weight}
        if #entries == options then break end
      end
    end
  end
  cache[key] = entries
  env.sentence_cache_size = (env.sentence_cache_size or 0) + 1
  return entries
end

function M.decode(code, env, policy)
  local reverse = policy and policy.reverse
  if reverse then code = code:reverse() end
  local max_keys = policy and policy.max_keys or 48
  local max_bytes = (policy and policy.max_chars or 32) * 3
  local absolute_weight = policy and policy.absolute_weight
  local bigrams = policy and policy.bigrams
  local bigram_weight = policy and policy.bigram_weight or 0
  local trigram_weight = policy and policy.trigram_weight or 0
  local word_weight = bigrams and (policy.word_weight or 0) or 0
  local odd_short = policy and policy.odd_short and #code % 2 ~= 0
  local all_codes = policy and policy.all_codes or odd_short
  local steps = odd_short and {2, 3, 4, 6, 8} or (all_codes and {1, 2, 3, 4, 5, 6, 7, 8} or widths)
  local stride = all_codes and 1 or 2
  if not env.sentence_memory or #code < 8 or #code > max_keys or (not all_codes and #code % 2 ~= 0) then return {} end
  local paths = {[0] = {{text = '', cost = 0, parts = 0, shape = ''}}}
  local first = stride
  local beam = policy and policy.beam or default_beam
  local options = policy and policy.options or default_options
  local per_shape = policy and policy.per_shape or default_per_shape
  local per_tail = policy and policy.per_tail
  local per_head = policy and policy.per_head
  local recombine = policy and policy.recombine
  -- Diagnostic oracle: exact top-K for this truncated dictionary lattice,
  -- without the global beam, lookahead, or shape quotas.
  local exact_k = word_weight == 0 and policy and policy.exact_k
  local lookahead = not exact_k and bigrams and (policy.lookahead or 0) or 0
  local horizon = lookahead > 0 and 8 or 0
  local expansions = 0
  local trace = policy and policy.trace
  local previous = not all_codes and not exact_k and not trace and policy and policy.incremental and env.sentence_search
  if previous and previous.policy == policy and previous.max_keys == max_keys
      and previous.max_bytes == max_bytes and previous.absolute_weight == absolute_weight
      and previous.bigrams == bigrams and previous.bigram_weight == bigram_weight
      and previous.trigram_weight == trigram_weight and previous.beam == beam
      and previous.options == options and previous.per_shape == per_shape
      and previous.per_tail == per_tail and previous.per_head == per_head
      and previous.reverse == reverse and previous.lookahead == lookahead
      and previous.recombine == recombine and previous.word_weight == word_weight
      and previous.prefix_score == policy.prefix_score and previous.prefix_weight == policy.prefix_weight then
    if previous.code == code then return previous.final end
    -- The last beam forbids single-token paths; it cannot serve as an
    -- intermediate beam. Reuse only unchanged, previously interior prefixes.
    local common = 0
    for right = 2, math.min(#code, #previous.code), 2 do
      if code:sub(right - 1, right) ~= previous.code:sub(right - 1, right) then break end
      common = right
    end
    -- A changed key can also affect the lookahead of earlier beams.
    for right = 2, math.min(common - horizon, #code - 2, #previous.code - 2), 2 do
      paths[right] = previous.paths[right]
      first = right + 2
    end
  end
  for right = first, #code, stride do
    local nexts = {}
    for _, width in ipairs(steps) do
      local left = right - width
      local entries
      if left >= 0 and (paths[left] or trace) then
        entries = lookup(code:sub(left + 1, right), env, options, reverse)
        if trace and not exact_k then trace('edge', right, left, entries) end
      end
      if paths[left] then
        local internal, heads = {}, {}
        if bigrams then
          for rank, entry in ipairs(entries) do
            local text, sum = entry.text, 0
            for i = 1, #text - 5, 3 do sum = sum + (bigrams[text:sub(i, i + 5)] or 0) end
            sum = sum * bigram_weight
            if trigram_weight > 0 then
              for i = 1, #text - 8, 3 do
                sum = sum + trigram_weight * (bigrams[text:sub(i, i + 8)] or 0)
              end
            end
            internal[rank], heads[rank] = sum, text:sub(1, 3)
          end
        end
        for _, prefix in ipairs(paths[left]) do
          local tail = bigrams and prefix.text:sub(-3)
          local tail2 = bigrams and trigram_weight > 0 and prefix.text:sub(-6)
          for rank, entry in ipairs(entries) do
            local text = entry.text
            if #prefix.text + #text <= max_bytes and (not odd_short or width ~= 3 or not prefix.odd_used) then
              -- Relative-only weights make every code's first entry equally cheap,
              -- even when that entry is much rarer than a competing segmentation.
              local lexical_cost = absolute_weight and math.max(0, -8 - entry.weight) * absolute_weight
                or math.max(0, entries[1].weight - entry.weight) * 0.45
              local bonus = 0
              if bigrams then
                bonus = internal[rank] + bigram_weight * (bigrams[tail .. heads[rank]] or 0)
                if tail2 then
                  if #tail2 == 6 then bonus = bonus + trigram_weight * (bigrams[tail2 .. heads[rank]] or 0) end
                  if #tail == 3 and #text >= 6 then
                    bonus = bonus + trigram_weight * (bigrams[tail .. text:sub(1, 6)] or 0)
                  end
                end
              end
              if word_weight > 0 and prefix.word then
                bonus = bonus + word_weight * (bigrams[prefix.word .. '|' .. text] or 0)
              end
              if exact_k then
                expansions = expansions + 1
                if expansions > 1000000 then return {}, 'budget' end
              end
              nexts[#nexts + 1] = {text = prefix.text .. text,
                cost = prefix.cost + 0.22 + lexical_cost - bonus
                  + math.log(rank) * 0.10 + math.abs(#text / 3 - width / 2) * 0.95
                  + (width == 2 and 0.48 or (width > 4 and 0.65 or 0)),
                parts = prefix.parts + 1, shape = prefix.shape .. width,
                odd_used = prefix.odd_used or width % 2 ~= 0,
                word = word_weight > 0 and text or nil}
            end
          end
        end
      end
    end
    if horizon > 0 and right < #code and #nexts > beam then
      local continuations, by_tail = {}, {}
      for _, width in ipairs(widths) do
        if right + width <= #code then
          local entries = lookup(code:sub(right + 1, right + width), env, options, reverse)
          for rank, entry in ipairs(entries) do
            continuations[#continuations + 1] = {entry.text:sub(1, 3), math.log(rank) * 0.25}
          end
        end
      end
      if #continuations > 0 then
        for _, row in ipairs(nexts) do
          local tail = row.text:sub(-3)
          local bonus = by_tail[tail]
          if not bonus then
            bonus = 0
            for _, edge in ipairs(continuations) do
              bonus = math.max(bonus, (bigrams[tail .. edge[1]] or 0) - edge[2])
            end
            by_tail[tail] = bonus
          end
          row.priority = row.cost - lookahead * bonus
        end
      end
    end
    table.sort(nexts, function(a, b)
      local x, y = a.priority or a.cost, b.priority or b.cost
      if x ~= y then return x < y end
      return a.text < b.text
    end)
    -- Experimental prefix scorer. It only reorders existing exact-code
    -- paths, and never supplies new characters or uses a reference answer.
    if policy and policy.prefix_score and right >= 8 and right % 8 == 0 then
      local shortlist, unique = {}, {}
      for _, row in ipairs(nexts) do
        if not unique[row.text] and #row.text >= 12 and #row.text <= 96 then
          unique[row.text] = true
          shortlist[#shortlist + 1] = row
          if #shortlist == 12 then break end
        end
      end
      if #shortlist > 1 then
        local texts = {}
        for i, row in ipairs(shortlist) do texts[i] = row.text end
        local scores = policy.prefix_score(texts)
        if scores and #scores == #shortlist then
          -- Relative prefix advantage: keep the lexical-best reference at
          -- its original cost, and propagate model advantages to later steps.
          -- This is an offline heuristic, not an exact LM probability search.
          local reference = scores[1]
          for i, row in ipairs(shortlist) do
            row.cost = row.cost - policy.prefix_weight * (scores[i] - reference)
            row.priority = row.cost
          end
          table.sort(nexts, function(a, b)
            local x, y = a.priority or a.cost, b.priority or b.cost
            if x ~= y then return x < y end
            return a.text < b.text
          end)
        end
      end
    end
    local kept, seen, counts, groups = {}, {}, {}, {}
    local diversify = (recombine or per_head or per_tail) and right < #code
    local function retain(limit_group)
      for _, row in ipairs(nexts) do
        local group
        if limit_group then
          -- Future costs depend on the last two characters; length also
          -- matters for the output limit. Preserve alternatives per state.
          group = recombine and (#row.text .. ':' .. row.text:sub(-6))
            or (per_head and row.text:sub(1, 6) or row.text:sub(-6))
        end
        -- The same surface can end in different words; they are distinct
        -- scoring states until the sentence is complete.
        local identity = word_weight > 0 and right < #code and (row.text .. '|' .. row.word) or row.text
        if (not group or (groups[group] or 0) < (recombine or per_head or per_tail))
            and (counts[row.shape] or 0) < per_shape and not seen[identity]
            and (right < #code or row.parts > 1) then
          seen[identity] = true
          counts[row.shape] = (counts[row.shape] or 0) + 1
          if group then groups[group] = (groups[group] or 0) + 1 end
          kept[#kept + 1] = row
          if #kept == beam then return end
        end
      end
    end
    if exact_k then
      for _, row in ipairs(nexts) do
        if not seen[row.text] and (right < #code or row.parts > 1) then
          local state = #row.text .. ':' .. row.text:sub(-6)
          if (groups[state] or 0) < exact_k then
            groups[state] = (groups[state] or 0) + 1
            seen[row.text] = true
            kept[#kept + 1] = row
            if right == #code and #kept == exact_k then break end
          end
        end
      end
    else
      retain(diversify)
      -- When there are few distinct tails, do not leave beam slots empty.
      if diversify and #kept < beam then retain(false) end
    end
    if trace and (not exact_k or right == #code) then trace('beam', right, kept) end
    if #kept > 0 then paths[right] = kept end
  end
  local final = paths[#code] or {}
  if reverse then
    local restored = {}
    for i, row in ipairs(final) do
      restored[i] = {text = reverse_han(row.text), cost = row.cost, parts = row.parts, shape = row.shape:reverse()}
    end
    final = restored
  end
  if not all_codes and not exact_k and not trace and policy and policy.incremental then
    paths[#code] = nil
    env.sentence_search = {code = code, paths = paths, final = final, policy = policy,
      max_keys = max_keys, max_bytes = max_bytes, absolute_weight = absolute_weight,
      bigrams = bigrams, bigram_weight = bigram_weight, trigram_weight = trigram_weight,
      beam = beam, options = options, per_shape = per_shape, per_tail = per_tail, per_head = per_head, reverse = reverse,
      lookahead = lookahead, recombine = recombine, word_weight = word_weight,
      prefix_score = policy.prefix_score, prefix_weight = policy.prefix_weight}
  end
  return final
end

return M
