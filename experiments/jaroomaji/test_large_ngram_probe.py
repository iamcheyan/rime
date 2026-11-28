import math
import unittest

from large_ngram_probe import Model


class CharacterModelTests(unittest.TestCase):
    def test_counts_are_order_independent(self):
        a = Model(['雨が降る', '風が吹く'])
        b = Model(['風が吹く', '雨が降る'])
        self.assertEqual(a.counts, b.counts)
        self.assertEqual(a.score('雨が降る'), b.score('雨が降る'))

    def test_unknown_string_has_finite_score(self):
        m = Model(['日本語'])
        self.assertTrue(math.isfinite(m.score('未知😀')))
        self.assertGreater(m.score('日本語'), m.score('語本日'))
