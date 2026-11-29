local function accept(cache, reading, context, current)
  local key = reading .. '\0' .. context
  if cache[key] and current == reading then return cache[key] end
  return nil
end

local cache = {
  ['あめ\0'] = {'雨'},
  ['はこ\0'] = {'箱'},
}
assert(accept(cache, 'あめ', '', 'あめ')[1] == '雨')
assert(accept(cache, 'はこ', '', 'はこ')[1] == '箱')
assert(accept(cache, 'あめ', '', 'はこ') == nil)
assert(accept(cache, 'あめ', '文脈', 'あめ') == nil)
print('cache state: 4 checks passed')
