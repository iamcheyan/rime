import unittest

from azookey_probe import corroborated_choice, coverage


class AzooKeyCoverageTests(unittest.TestCase):
    def setUp(self):
        self.fixture = dict(kana='キカイ', answers=['機械'], group='daily')
        self.query = dict(query='キカイ', answer=['機械'], tag=['daily'])
        self.models = [[dict(id=0, candidates=['機会'])]] * 2
        self.plain = dict(query='キカイ', answers=['機械'], outputs=[dict(text='機械')])
        self.zenz = dict(self.plain, outputs=[dict(text='機会')])

    def test_added_coverage_does_not_change_neural_baseline(self):
        report = coverage([self.fixture], [self.query], self.models, [[self.plain], [self.zenz]])
        self.assertEqual(report['daily']['neural'], 0)
        self.assertEqual(report['daily']['neural_dictionary'], 1)
        self.assertEqual(report['daily']['neural_zenz'], 0)

    def test_corroboration_only_promotes_shared_existing_candidate(self):
        choose = corroborated_choice
        self.assertEqual(choose(['A', 'B'], ['A', 'B'], ['B'], ['C', 'B'], ['B']), 'B')
        self.assertEqual(choose(['A', 'B'], ['A', 'B'], ['C'], ['B'], ['B']), 'A')
        self.assertEqual(choose(['A', 'B'], ['A', 'B'], ['B'], ['B', 'A'], ['B']), 'A')
        self.assertEqual(choose(['A', 'B'], ['A', 'B'], ['B'], ['B'], ['B', 'A']), 'A')
        self.assertEqual(choose(['A', 'B'], ['A', 'B'], ['B'], ['B'], []), 'A')

    def test_mismatched_reference_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'row mismatch'):
            coverage([self.fixture], [self.query], self.models,
                     [[self.plain], [dict(self.zenz, answers=['機会'])]])
