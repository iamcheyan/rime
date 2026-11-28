import unittest

from suffix_context_probe import anchor_cuts, compare, split_requests


class SuffixContextTests(unittest.TestCase):
    def test_unique_anchor_requires_room_on_both_sides(self):
        self.assertEqual(anchor_cuts('ているのでかさをもっていきます', 'ているので傘を持っていきます'), [])
        self.assertEqual(anchor_cuts('あめがふっているのでかさをもっていきます', '雨が降っているので傘を持っていきます'), [(10, 9)])
        self.assertEqual(anchor_cuts('あめがふっているのであめがふっているのでかさをもっていきます', '雨が降っているので傘を持っていきます'), [])

    def test_alignment_free_requests_are_opt_in(self):
        requests = [{'id': 0, 'reading': 'あめがふっているのでかさをもっていきます'}]
        rows = [{'id': 0, 'candidates': ['雨が降っているので傘を持っていきます'], 'candidate_reading_pos': [[]]}]
        self.assertEqual(split_requests(requests, rows), ([], []))
        owners, jobs = split_requests(requests, rows, kana_anchors=True)
        self.assertEqual(owners, [(0, '雨が降っているので')])
        self.assertEqual(jobs, [{'id': 0, 'reading': 'かさをもっていきます', 'context': '雨が降っているので'}])

    def test_coverage_counts_a_new_candidate_separately_from_first(self):
        stats = compare([{'answers': ['傘を持つ']}], [{'candidates': ['笠を持つ']}],
                        [(0, '')], [{'candidates': ['笠を持つ', '傘を持つ']}])
        self.assertEqual(stats['new_coverage'], 1)
        self.assertEqual(stats['gained'], 0)
