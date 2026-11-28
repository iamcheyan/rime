local anchor = require('verb_anchor')
local rows = {
  {'来ていません', 'きていません'},
  {'行って', 'いって'}, {'言って', 'いって'},
}
local entries = anchor.build(rows)
assert(anchor.keep_source(entries, 'まだきていません', 'まだ来ていません', 'まだ着ていません'))
assert(not anchor.keep_source(entries, 'いって', '行って', '言って'))
assert(not anchor.keep_source(entries, 'まだきていません', 'まだきて今戦', 'まだ着ていません'))
assert(not anchor.keep_source(entries, 'あした', '明日', 'あした'))
print('verb anchor: 4 checks passed')
