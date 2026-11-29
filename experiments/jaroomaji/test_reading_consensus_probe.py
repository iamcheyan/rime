import unittest

from reading_consensus_probe import choose, verdict


class ReadingConsensusTests(unittest.TestCase):
    def test_disagreement_or_missing_reading_is_unknown(self):
        self.assertEqual(verdict('きかい', ('きかい', 'きがい')), 'unknown')
        self.assertEqual(verdict('きかい', ('きかい', None)), 'unknown')
        self.assertEqual(verdict('きかい', ()), 'unknown')

    def test_promotes_only_unanimous_matching_alternative(self):
        values = {'head': ('きがい', 'きがい'), 'uncertain': ('きかい', None),
                  'match': ('きかい', 'きかい')}
        self.assertEqual(choose('きかい', list(values), values.__getitem__), (2, 'mismatch'))
        self.assertEqual(choose('きかい', ['uncertain', 'match'], values.__getitem__), (0, 'unknown'))
        self.assertEqual(choose('きかい', ['head', 'uncertain'], values.__getitem__), (0, 'mismatch'))

    def test_reading_cannot_distinguish_true_homophones(self):
        self.assertEqual(choose('きかい', ['機会', '機械'], lambda _: ('きかい', 'きかい')), (0, 'match'))
