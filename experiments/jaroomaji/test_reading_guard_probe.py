import unittest

try:
    from reading_guard_probe import guard, reading
except ModuleNotFoundError as exc:
    if exc.name != 'sudachipy':
        raise
    raise unittest.SkipTest('reading probe requires the isolated Sudachi environment') from exc


class ReadingGuardTests(unittest.TestCase):
    def test_promote_first_reading_match(self):
        candidates = ['朝一で', '朝市で', 'あさいちで']
        readings = dict(zip(candidates, ('あさひとつで', 'あさいちで', 'あさいちで')))
        self.assertEqual(guard(candidates, 'あさいちで', readings.get), 1)

    def test_keep_homophones_and_unknowns(self):
        readings = {'雨': 'あめ', '飴': 'あめ'}
        self.assertEqual(guard(['雨', '飴'], 'あめ', readings.get), 0)
        self.assertEqual(guard(['☔', '雨'], 'あめ', readings.get), 0)

    def test_keep_first_when_nothing_matches(self):
        self.assertEqual(guard(['朝', '昼'], 'よる', {'朝': 'あさ', '昼': 'ひる'}.get), 0)

    def test_real_analyzer_reading(self):
        from sudachipy import dictionary
        tokenizer = dictionary.Dictionary(dict='core').create()
        self.assertEqual(reading(tokenizer, '本を読む。'), 'ほんをよむ')
        self.assertIsNone(reading(tokenizer, 'QZX🐈'))
