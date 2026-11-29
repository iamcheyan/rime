import unittest

from zenz_rank_probe import candidate_pool


class CandidatePoolTests(unittest.TestCase):
    def test_gate_keeps_shared_first_choice(self):
        self.assertEqual(candidate_pool(['甲', '乙'], ['甲', '丙'], 4, True), ['甲'])
        self.assertEqual(candidate_pool(['甲', '乙'], ['甲', '丙'], 4, False), ['甲', '乙', '丙'])

    def test_disagreement_keeps_both_candidate_lists_without_duplicates(self):
        self.assertEqual(candidate_pool(['甲', '乙', '丁'], ['丙', '乙', '戊'], 2, True),
                         ['甲', '乙', '丙'])

    def test_empty_decoder_output_is_invalid(self):
        for base, other in (([], ['甲']), (['甲'], [])):
            with self.assertRaises(ValueError):
                candidate_pool(base, other, 4, True)
