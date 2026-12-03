-- Short-lived ranking bonus for candidates backed by a user's last selection.
local M = {}
local HALF_LIFE_SECONDS = 86400
local MAX_BONUS = 0.5

function M.bonus(updated_at, now)
  local stamp = tonumber(updated_at) or 0
  if stamp <= 0 then return 0 end
  now = tonumber(now) or os.time()
  local age = math.max(0, now - stamp)
  return MAX_BONUS * math.exp(-age / HALF_LIFE_SECONDS)
end

function M.quality(base, updated_at, now)
  return (tonumber(base) or 0) + M.bonus(updated_at, now)
end

return M
