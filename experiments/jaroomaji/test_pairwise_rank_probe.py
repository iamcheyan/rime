import unittest

import numpy as np

from pairwise_rank_probe import candidates, choose, fit


class PairwiseRankTests(unittest.TestCase):
    def test_candidate_features_keep_rank_and_cross_model_support(self):
        a = dict(candidates=['機械', '機会', '機械'], candidate_scores=[0, -1, -2])
        b = dict(candidates=['機会'], candidate_scores=[0])
        pool, features = candidates(a, b)
        self.assertEqual(pool, ['機会', '機械'])
        self.assertEqual(tuple(features[0, 2:5]), (.5, 1., 1.))
        self.assertEqual(tuple(features[1, 2:5]), (1., 0., 0.))

    def test_fit_learns_preference_and_margin_can_keep_original(self):
        x = np.array([[0.], [1.]])
        weights = fit([({'right'}, ['wrong', 'right'], x)])
        self.assertEqual(choose(x, weights, 0.), 1)
        self.assertEqual(choose(x, weights, 1.), 0)

    def test_out_of_pool_reference_is_not_a_training_pair(self):
        with self.assertRaisesRegex(ValueError, 'no training pairs'):
            fit([({'missing'}, ['candidate'], np.array([[1.]]))])
