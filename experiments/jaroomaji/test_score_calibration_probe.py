import unittest

from score_calibration_probe import choose


class CalibrationTests(unittest.TestCase):
    def test_zero_parameters_preserve_model_scores(self):
        self.assertEqual(choose(['機械', '機会'], [-1., -2.], 0., 0.), 0)

    def test_length_normalization_and_script_penalty_are_explicit(self):
        self.assertEqual(choose(['あ', '日本語'], [-1., -2.], 1., 0.), 1)
        self.assertEqual(choose(['日本語', 'にほんご'], [-1., -1.1], 0., -.25), 1)

    def test_bad_scores_rejected(self):
        with self.assertRaises(ValueError):
            choose(['A'], [float('nan')], 0., 0.)
