import unittest

from confidence_probe import margin, select


class ConfidenceTests(unittest.TestCase):
    def test_threshold_keeps_baseline_on_ambiguous_alternative(self):
        base = {'candidates': ['まだ来ていません']}
        other = {'candidates': ['まだ着ていません', 'まだ来ていません'],
                 'candidate_scores': [-1., -1.25]}
        self.assertEqual(select(base, other, .5), 'まだ来ていません')
        self.assertEqual(select(base, other, .25), 'まだ着ていません')

    def test_missing_or_invalid_margin_is_not_confidence(self):
        for scores in ([1.], [1., None], [1., 2.], [float('nan'), 1.], [1., -float('inf')]):
            with self.subTest(scores=scores):
                self.assertIsNone(margin({'candidate_scores': scores}))
