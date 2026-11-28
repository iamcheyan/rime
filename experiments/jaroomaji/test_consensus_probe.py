import unittest

from consensus_probe import distance, rank


class ConsensusTests(unittest.TestCase):
    def test_unicode_edits(self):
        self.assertEqual(distance('', 'かな'), 2)
        self.assertEqual(distance('雨が降る', '雨が降った'), 2)
        self.assertEqual(distance('雨が降る', '雨が降る'), 0)

    def test_equal_support_prefers_baseline(self):
        self.assertEqual(rank(['雨'], ['飴']), '雨')

    def test_agreement_beats_either_isolated_first_choice(self):
        self.assertEqual(rank(['雨が降る', '雨が降った'], ['雪が降った', '雨が降った']), '雨が降った')
