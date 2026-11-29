import unittest

from coverage_probe import ranked


def row(candidates, scores=None):
    return {'candidates': candidates, 'candidate_scores': scores or [0.] * len(candidates)}


class CoverageProbeTests(unittest.TestCase):
    def test_union_deduplicates_in_model_order(self):
        self.assertEqual(ranked(row(['A', 'B']), row(['B', 'C']), 2, 'union'), ['A', 'B', 'C'])

    def test_score_sums_normalized_mass_from_both_models(self):
        a, b = row(['A', 'B'], [0., -0.1]), row(['C', 'B'], [0., -0.1])
        self.assertEqual(ranked(a, b, 2, 'score')[0], 'B')

    def test_gate_preserves_agreement_and_expands_disagreement(self):
        self.assertEqual(ranked(row(['A', 'B']), row(['A', 'C']), 2, 'gated'), ['A'])
        self.assertEqual(ranked(row(['A', 'B']), row(['C', 'D']), 2, 'gated'), ['A', 'B', 'C', 'D'])
