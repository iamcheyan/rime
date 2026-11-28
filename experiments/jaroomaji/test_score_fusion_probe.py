import math
import unittest

from score_fusion_probe import distribution, rank


def row(candidates, scores):
    return {'candidates': candidates, 'candidate_scores': scores}


class ScoreFusionTests(unittest.TestCase):
    def test_shared_second_can_win(self):
        a = row(['機械', '器械'], [0, -.1])
        b = row(['機会', '器械'], [0, -.1])
        self.assertEqual(rank(a, b)[0], '器械')

    def test_distribution_ignores_duplicate_mass_and_score_offset(self):
        a = distribution(row(['A', 'B', 'A'], [-1000, -1001, -1002]))
        b = distribution(row(['A', 'B'], [0, -1]))
        self.assertEqual(a, b)
        self.assertAlmostEqual(sum(a.values()), 1.0)

    def test_rejects_invalid_scores(self):
        for scores in ([], [None], [math.nan], [math.inf]):
            with self.subTest(scores=scores), self.assertRaises(ValueError):
                distribution(row(['A'], scores))
