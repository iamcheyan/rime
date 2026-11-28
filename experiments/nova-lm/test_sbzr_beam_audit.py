import unittest

from sbzr_beam_audit import diagnose


class BeamAuditTests(unittest.TestCase):
    edges = [(2, 0, ['你']), (4, 2, ['好']), (4, 0, ['你好']), (6, 4, ['呀'])]

    def test_lookup_missing(self):
        self.assertEqual(diagnose('你好呀', 6, self.edges[:-1], {0: [''], 6: []}),
                         ('lookup_or_width', None))

    def test_pruned_before_final(self):
        self.assertEqual(diagnose('你好呀', 6, self.edges, {0: [''], 2: ['你'], 4: [], 6: []}),
                         ('pruned', 4))

    def test_long_edge_can_jump_over_missing_prefix(self):
        self.assertEqual(diagnose('你好呀', 6, self.edges, {0: [''], 2: [], 4: ['你好'], 6: []}),
                         ('pruned', 6))

    def test_survived(self):
        self.assertEqual(diagnose('你好呀', 6, self.edges, {0: [''], 6: ['你好呀']}),
                         ('survived', None))
