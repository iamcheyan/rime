-- Sandbox probe. Generate complete alternatives before optionally scoring them locally.
local decoder = require('sbzr_nova_sentence')
local M = {}
function M.fini(env)
  decoder.fini(env)
  if env.score_stats and env.scorer and env.scorer.stats then
    local stats = env.scorer:stats()
    io.stderr:write('sbzr-score-stats\t', stats.calls, '\t', stats.hits, '\t',
      stats.busy_skips, '\t', stats.timeouts, '\t', stats.launched, '\n')
  end
  if env.prefix_stats then
    io.stderr:write('sbzr-prefix-stats\t', env.prefix_stats.calls, '\t',
      env.prefix_stats.success, '\n')
  end
end

function M.init(env)
  decoder.init(env)
  local cfg = env.engine.schema.config
  local library = cfg:get_string('blind_probe/library')
  local model = cfg:get_string('blind_probe/model')
  env.score_stats = cfg:get_string('blind_probe/score_stats') == 'true'
  if cfg:get_string('blind_probe/search_policy') == 'lexical' then
    env.search_policy = {max_keys = 112, max_chars = 65, absolute_weight = 0.30,
      incremental = cfg:get_string('blind_probe/incremental') ~= 'false'}
  end
  if env.search_policy then
    env.search_policy.all_codes = cfg:get_string('blind_probe/all_codes') == 'true'
    env.search_policy.odd_short = cfg:get_string('blind_probe/odd_short') == 'true'
    env.search_policy.beam = math.max(1, math.min(96, cfg:get_int('blind_probe/beam') or 36))
    env.search_policy.options = math.max(1, math.min(24, cfg:get_int('blind_probe/options') or 6))
    env.search_policy.per_shape = math.max(1, math.min(24, cfg:get_int('blind_probe/per_shape') or 5))
    local recombine = cfg:get_int('blind_probe/recombine')
    if recombine and recombine > 0 then env.search_policy.recombine = math.min(24, recombine) end
    local per_tail = cfg:get_int('blind_probe/per_tail')
    if per_tail and per_tail > 0 then env.search_policy.per_tail = math.min(24, per_tail) end
    env.search_policy.lookahead = math.max(0, math.min(1, tonumber(cfg:get_string('blind_probe/lookahead')) or 0))
    local per_head = cfg:get_int('blind_probe/per_head')
    if per_head and per_head > 0 then env.search_policy.per_head = math.min(24, per_head) end
  end
  local prior = cfg:get_string('blind_probe/bigram_file')
  if env.search_policy and prior then
    local file = io.open(prior, 'r')
    if file then
      local pairs = {}
      for line in file:lines() do
        local key, weight = line:match('^([^\t]+)\t([0-9.]+)$')
        if key and (#key == 6 or #key == 9 or key:find('|', 1, true)) and tonumber(weight) then
          pairs[key] = tonumber(weight)
        end
      end
      file:close()
      env.forward_prior = pairs
      env.search_policy.bigrams = pairs
      env.search_policy.word_weight = math.min(1, math.max(0, tonumber(cfg:get_string('blind_probe/word_weight')) or 0))
      if cfg:get_string('blind_probe/reverse') == 'true' then
        local reversed = {}
        for gram, value in next, pairs do
          if not gram:find('|', 1, true) then
            local key = gram:sub(4, 6) .. gram:sub(1, 3)
            if #gram == 9 then key = gram:sub(7, 9) .. key end
            reversed[key] = value
          end
        end
        env.search_policy.word_weight = 0
        env.search_policy.reverse = true
        env.search_policy.incremental = false
        env.search_policy.bigrams = reversed
      end
      env.search_policy.trigram_weight = math.min(1, math.max(0, tonumber(cfg:get_string('blind_probe/trigram_weight')) or 0))
      env.search_policy.bigram_weight = math.min(1, math.max(0, tonumber(cfg:get_string('blind_probe/bigram_weight')) or 0.12))
    end
  end
  -- Explicit sandbox diagnostics only; the file contains selected replay keys.
  local trace_path = cfg:get_string('blind_probe/trace_keys')
  if env.search_policy and not env.search_policy.reverse and trace_path then
    local exact_k = cfg:get_int('blind_probe/exact_k')
    if exact_k and exact_k > 0 then env.exact_k = math.min(20, exact_k) end
    local file = io.open(trace_path, 'r')
    if file then
      env.trace_keys = {}
      for line in file:lines() do if line:match('^[a-z]+$') then env.trace_keys[line] = true end end
      file:close()
    end
  end
  env.prior_margin = tonumber(cfg:get_string('blind_probe/prior_margin'))
  env.freeze_order = cfg:get_string('blind_probe/freeze_order') == 'true'
  env.same_length_scores = cfg:get_string('blind_probe/same_length_scores') == 'true'
  env.score_limit = math.max(2, math.min(6, cfg:get_int('blind_probe/score_limit') or 2))
  env.max_score_keys = math.max(8, math.min(112, cfg:get_int('blind_probe/max_score_keys') or 12))
  env.wait_ms = math.max(0, math.min(16, cfg:get_int('blind_probe/wait_ms') or 0))
  if library and model then
    local ok, scorer = pcall(function()
      local threads = cfg:get_int('blind_probe/threads') == 6 and 6 or 4
      return assert(package.loadlib(library, 'luaopen_sbzr_nova_native'))().load(model, threads,
        cfg:get_string('blind_probe/reuse_model_prefix') == 'true')
    end)
    if ok then env.scorer = scorer end
  end
  local prefix_weight = tonumber(cfg:get_string('blind_probe/prefix_weight'))
  -- Explicitly offline: several synchronous model batches per key are costly.
  if env.scorer and env.search_policy and prefix_weight and prefix_weight > 0
      and cfg:get_string('blind_probe/offline_prefix') == 'true' then
    env.prefix_stats = {calls = 0, success = 0}
    env.search_policy.prefix_weight = math.min(2, prefix_weight)
    env.search_policy.prefix_score = function(texts)
      env.prefix_stats.calls = env.prefix_stats.calls + 1
      local ok, scores = pcall(env.scorer.score, env.scorer, texts)
      if ok and type(scores) == 'table' and #scores == #texts then
        env.prefix_stats.success = env.prefix_stats.success + 1
        return scores
      end
    end
  end
end

local function prior_score(text, pairs)
  local n = #text
  if n < 12 or n % 3 ~= 0 or text:gsub('[\228-\233][\128-\191][\128-\191]', '') ~= '' then return end
  local score = 0
  for i = 1, n - 5, 3 do score = score + (pairs[text:sub(i, i + 5)] or 0) end
  return score / (n / 3 - 1)
end

local function promote_prior(batch, env)
  local pairs = env.forward_prior or (env.search_policy and env.search_policy.bigrams)
  if not pairs or not env.prior_margin or env.prior_margin <= 0 or #batch < 2 then return end
  local base = prior_score(batch[1].text, pairs)
  if not base then return end
  -- Do not let a shorter reading or another character count win by averaging.
  local best, score = 1, base
  for i = 2, #batch do
    if #batch[i].text == #batch[1].text then
      local value = prior_score(batch[i].text, pairs)
      if value and value > score then best, score = i, value end
    end
  end
  if best ~= 1 and score - base >= env.prior_margin then
    local c = table.remove(batch, best)
    table.insert(batch, 1, ShadowCandidate(c, c.type, c.text, '〔搭配〕'))
  end
end

local function promote(batch, env, key_count)
  if not env.scorer or #batch < 2 or key_count > env.max_score_keys then return false end
  local texts, positions = {}, {}
  for i, candidate in ipairs(batch) do
    if not env.same_length_scores or #candidate.text == #batch[1].text then
      texts[#texts + 1], positions[#positions + 1] = candidate.text, i
      if #texts == env.score_limit then break end
    end
  end
  if #texts < 2 then return false end
  local method = env.scorer.score
  if env.wait_ms > 0 then method = env.scorer.score_bounded end
  if not method then return false end
  local ok, scores = pcall(method, env.scorer, texts, env.wait_ms)
  if not ok or type(scores) ~= 'table' or #scores ~= #texts then return false end
  local best = 1
  for i = 2, #scores do
    if scores[i] > scores[best] then best = i end
  end
  if best ~= 1 and scores[best] - scores[1] >= 0.35 then
    local c = table.remove(batch, positions[best])
    table.insert(batch, 1, ShadowCandidate(c, c.type, c.text, '〔Nova〕'))
  end
  return true
end

function M.func(input, env)
  local keys = env.engine.context.input
  if env.frozen and env.frozen.keys ~= keys then env.frozen = nil end
  local seen, first = {}, true
  for c in input:iter() do
    if first then
      first = false
      local batch = {c}
      if #keys >= 8 and #keys <= (env.search_policy and env.search_policy.max_keys or 48) and (env.search_policy and (env.search_policy.all_codes or env.search_policy.odd_short) or #keys % 2 == 0) and keys:match('^[a-z]+$')
          and c.start == 0 and c._end == #keys and c.type ~= 'zdy'
          and c.type ~= 'user_phrase' and c.text:find('[\228-\233][\128-\191][\128-\191]') then
        seen[c.text] = true
        local n = 0
        local policy = env.search_policy
        if env.trace_keys and env.trace_keys[keys] then
          policy = {}
          for k, v in pairs(env.search_policy) do policy[k] = v end
          policy.exact_k = env.exact_k
          if policy.exact_k then policy.lookahead = 0 end
          io.stderr:write('sbzr-trace\tbegin\t', keys, '\n')
          policy.trace = function(kind, right, left, entries)
            if kind == 'beam' then entries, left = left, -1 end
            local fields = {'sbzr-trace', kind, right, left}
            for _, row in ipairs(entries) do fields[#fields + 1] = row.text end
            io.stderr:write(table.concat(fields, '\t'), '\n')
          end
        end
        local rows, status = decoder.decode(keys, env, policy)
        if status == 'budget' then io.stderr:write('sbzr-exact-budget\t', keys, '\n') end
        for _, row in ipairs(rows) do
          if not seen[row.text] then
            seen[row.text] = true
            batch[#batch + 1] = Candidate('sbzr_blind_probe', 0, #keys, row.text, '')
            n = n + 1
            if n == 5 then break end
          end
        end
      end
      local identity = {}
      for _, candidate in ipairs(batch) do
        identity[#identity + 1] = candidate.type .. ':' .. candidate.start .. ':' .. candidate._end .. ':' .. candidate.text
      end
      identity = table.concat(identity, '\0')
      local frozen = env.freeze_order and env.frozen
      if frozen and frozen.identity == identity then
        local chosen = table.remove(batch, frozen.position)
        if frozen.comment then chosen = ShadowCandidate(chosen, chosen.type, chosen.text, frozen.comment) end
        table.insert(batch, 1, chosen)
      else
        local original = {}
        for i, candidate in ipairs(batch) do original[candidate.text] = i end
        if not promote(batch, env, #keys) then promote_prior(batch, env) end
        if env.freeze_order then
          local head = batch[1]
          local position = original[head.text]
          env.frozen = {keys = keys, identity = identity, position = position,
            comment = position > 1 and head.comment or nil}
        end
      end
      for _, candidate in ipairs(batch) do yield(candidate) end
    elseif c.start ~= 0 or c._end ~= #keys or not seen[c.text] then
      yield(c)
    end
  end
end

return M
