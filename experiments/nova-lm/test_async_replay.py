import unittest

from async_replay import Input, simulate, split_requests


class AsyncTests(unittest.TestCase):
    def test_immediate_space_cannot_use_unfinished_result(self):
        result = simulate([Input(0, 'abcd', 50, 1)], 0)
        self.assertFalse(result['ready'])
        self.assertEqual(result['extra_wait_ms'], 50)

    def test_late_old_result_not_used_for_new_generation(self):
        result = simulate([Input(0, 'abcd', 50, 1), Input(10, 'abcdef', 5, 2)], 52)
        self.assertFalse(result['ready'])
        self.assertEqual(result['stale_discarded'], 1)
        self.assertEqual(result['extra_wait_ms'], 3)

    def test_repeated_text_does_not_override_generation(self):
        result = simulate([Input(0, 'abcd', 30, 1), Input(5, 'ab', 2, 2),
                           Input(10, 'abcd', 5, 3)], 31)
        self.assertFalse(result['ready'])
        self.assertEqual(result['coalesced'], 1)
        self.assertEqual(result['extra_wait_ms'], 4)

    def test_result_ready_before_space(self):
        self.assertTrue(simulate([Input(0, 'abcd', 10, 1)], 15)['ready'])

    def test_old_candidate_cleared_on_key(self):
        result = simulate([Input(0, 'abcd', 1, 1), Input(2, 'abcdef', 10, 2)], 2)
        self.assertFalse(result['ready'])
        self.assertEqual(result['extra_wait_ms'], 10)

    def test_splits_only_unrelated_inputs(self):
        groups = split_requests([('abcd', 1), ('abcdef', 2), ('abcd', 3), ('ijkl', 4)])
        self.assertEqual(list(map(len, groups)), [3, 1])
