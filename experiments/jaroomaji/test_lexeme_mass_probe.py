import math
import unittest

from lexeme_mass_probe import select


class LexemeMassTests(unittest.TestCase):
    def test_shared_lexeme_can_accumulate_probability(self):
        names = {'物を揃える': 'same', 'ものをそろえる': 'same', '別の候補': 'other'}
        self.assertEqual(select(['別の候補', '物を揃える', 'ものをそろえる'],
                                [math.log(.4), math.log(.3), math.log(.3)], names.get), 1)

    def test_duplicates_do_not_increase_mass(self):
        self.assertEqual(select(['A', 'B', 'B'], [-1., -1.2, -1.2], lambda s: s), 0)

    def test_unknown_words_never_share_a_group(self):
        self.assertEqual(select(['A', 'B', 'C'], [-1., -1.1, -1.2], lambda _: None), 0)

    def test_invalid_scores_are_rejected(self):
        with self.assertRaises(ValueError):
            select(['A'], [float('nan')], lambda s: s)
