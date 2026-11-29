import math
import unittest

from word_ngram_probe import WordModel


class FakeToken:
    def __init__(self, surface):
        self.surface = surface
    def normalized_form(self):
        return self.surface
    def part_of_speech(self):
        return ('名詞', '普通名詞', '*', '*', '*', '*')


class FakeTokenizer:
    def tokenize(self, text):
        return [FakeToken(word) for word in text.split()]


class WordModelTests(unittest.TestCase):
    def test_finite_unknown_and_repeatable(self):
        model = WordModel(FakeTokenizer())
        model.add('雨 降る')
        self.assertTrue(all(math.isfinite(s) for s in model.score('雪 降る')))
        self.assertGreater(model.score('雨 降る')[0], model.score('降る 雨')[0])
        self.assertEqual(model.score('雨 降る'), model.score('雨 降る'))

    def test_content_association_skips_intervening_words(self):
        model = WordModel(FakeTokenizer(), skip_window=2)
        model.add('机 を 移す')
        model.add('写真 を 写す')
        self.assertIn(('机', '移す'), model.skip_pair)
        self.assertNotIn(('机', '写す'), model.skip_pair)
        self.assertTrue(math.isfinite(model.score('未知 語')[0]))
        self.assertEqual(model.score('机 を 移す')[1], 0.)

    def test_added_text_invalidates_score_cache(self):
        model = WordModel(FakeTokenizer())
        model.add('雨 降る')
        old = model.score('雪 降る')
        model.add('雪 降る')
        self.assertNotEqual(model.score('雪 降る'), old)
        self.assertEqual(model.word_count, 6)
