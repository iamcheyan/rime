import unittest

from lexicon_gate_probe import gate


class LexiconGateTests(unittest.TestCase):
    def test_requires_both_small_score_gap_and_cost_saving(self):
        neural = {'candidate_scores': [-1., -1.2, -3.]}
        self.assertEqual(gate(neural, [10., 5., 0.], .25, 4.), 1)
        self.assertEqual(gate(neural, [10., 8., 0.], .25, 4.), 0)
        self.assertEqual(gate(neural, [10., 5., 0.], .1, 4.), 0)

    def test_unknown_cost_does_not_trigger_promotion(self):
        neural = {'candidate_scores': [-1., -1.1]}
        self.assertEqual(gate(neural, [None, 0.], .25, 4.), 0)
        self.assertEqual(gate(neural, [10., None], .25, 4.), 0)
