import math
import unittest

from ctc_internal_probe import winner


class CtcInternalTests(unittest.TestCase):
    def test_prefers_higher_score_and_keeps_stable_ties(self):
        self.assertEqual(winner(['機会', '機械'], [-3, -1]), '機械')
        self.assertEqual(winner(['機会', '機械'], [-3, -3]), '機会')

    def test_missing_score_does_not_trigger_override(self):
        self.assertEqual(winner(['機会', '機械'], [None, -1]), '機会')
        self.assertEqual(winner(['機会', '機械'], [-1, None]), '機会')

    def test_rejects_missing_rows_and_nonfinite_scores(self):
        for scores in ([], [math.inf], [math.nan]):
            with self.subTest(scores=scores), self.assertRaises(ValueError):
                winner(['機械'], scores)
