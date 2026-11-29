from collections import Counter
import unittest

from spelling_preference_probe import diff, select


class SpellingPreferenceTests(unittest.TestCase):
    def test_matches_lexeme_not_just_reading(self):
        old = ('子供たち', '子供達', 'コドモタチ', ('名詞',))
        new = ('子どもたち', *old[1:])
        self.assertEqual(diff((old,), (new,)), (old, new))
        self.assertIsNone(diff((('機会', '機会', 'キカイ', ('名詞',)),),
                               (('機械', '機械', 'キカイ', ('名詞',)),)))
        self.assertIsNone(diff((old, old), (new, new)))
        self.assertIsNone(diff(None, (new,)))

    def test_requires_corpus_support_and_overcomes_model_gap(self):
        pair = [('old', 'new')]
        self.assertEqual(select(pair, [0, -.2], Counter(new=7)), 0)
        self.assertEqual(select(pair, [0, -.2], Counter(new=8)), 1)
        self.assertEqual(select(pair, [0, -5], Counter(new=8)), 0)
        self.assertEqual(select(pair, [None, 0], Counter(new=8)), 0)
