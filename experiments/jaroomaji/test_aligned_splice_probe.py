import unittest
from unittest.mock import patch

from aligned_splice_probe import splice


class AlignedSpliceTests(unittest.TestCase):
    def test_splices_at_shared_boundary_and_respects_budget(self):
        row = {'candidates': ['雨なので傘', '雪なので靴'], 'candidate_reading_pos': [[], []]}
        with patch('aligned_splice_probe.boundaries', return_value=[(10, 4)]):
            self.assertEqual(splice('reading', row), ['雨なので靴', '雪なので傘'])
            self.assertEqual(splice('reading', row, budget=1), ['雨なので靴'])
            self.assertEqual(splice('reading', row, budget=0), [])
            row['candidates'].append('雨なので靴')
            self.assertEqual(splice('reading', row, depth=2), ['雪なので傘'])

    def test_rejects_a_different_surface_anchor(self):
        row = {'candidates': ['雨なので傘', '雪だけど靴'], 'candidate_reading_pos': [[], []]}
        with patch('aligned_splice_probe.boundaries', return_value=[(10, 4)]):
            self.assertEqual(splice('reading', row), [])
