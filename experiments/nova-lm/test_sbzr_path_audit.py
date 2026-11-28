import unittest

from sbzr_path_audit import classify, reachable


class PathAuditTests(unittest.TestCase):
    def test_exact_path_may_require_odd_edges(self):
        index = {'abc': {'你'}, 'def': {'好'}, 'ab': {'他'}}
        self.assertTrue(reachable('你好', 'abcdef', index, 8))
        self.assertFalse(reachable('你好', 'abcdef', index, 8, (2, 4, 6, 8)))
        self.assertFalse(reachable('他好', 'abcdef', index, 8))

    def test_separate_replay_and_search_failure_classes(self):
        self.assertEqual(classify(True, False, False), 'committed_correct')
        self.assertEqual(classify(False, True, True), 'miss_visible_in_candidate_replay')
        self.assertEqual(classify(False, False, True), 'miss_offscreen_exact_path')
        self.assertEqual(classify(False, False, False), 'miss_no_static_exact_path')
