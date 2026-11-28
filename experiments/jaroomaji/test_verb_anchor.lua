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
assert(anchor.supported_source(entries, 'まだきていません', 'まだ来ていません',
  {'まだ着ていません', 'まだ来ていません'}))
assert(not anchor.supported_source(entries, 'まだきていません', 'まだ来ていません',
  {'まだ着ていません', '他の候補', 'まだ来ていません'}))
assert(not anchor.supported_source(entries, 'まだきていません', 'まだ来ていません', nil))
assert(not anchor.supported_source(entries, 'いって', '行って', {'言って', '行って'}))
assert(not anchor.supported_source(entries, 'まだきていません', 'まだ来ていません',
  {'又は着ていません', 'まだ来ていません'}))
assert(not anchor.supported_source(entries, 'きていません', '来ていません',
  {'着ていません', '来ていません'}))
assert(not anchor.keep_source(entries, 'まだきていません', 'まだ来ていません', 'まだ来てはいません'))
print('verb anchor: 11 checks passed')
