local M = {}
local rank = require("jp_gpt2_rank")

function M.init(env)
end

function M.func(key, env)
  -- 0xff0d = Return (Enter), 0xff1b = Escape
  -- When Return or Escape is pressed while NOT composing (e.g. preedit is empty),
  -- the user is starting a new line in the document. Clear the history.
  if (key.keycode == 0xff0d or key.keycode == 0xff1b) and not env.engine.context:is_composing() then
    rank.clear_history()
  end
  return 2 -- kNoop (pass through to Rime and OS)
end

function M.fini(env)
end

return M
