import unittest

import lexicon_quality_accept as accept


class AcceptanceTests(unittest.TestCase):
    def test_replay_distinguishes_empty_menu_from_missing_response(self):
        self.assertEqual(accept.parse_replay(['abcd'], 'abcd\t0.001\n'), {'abcd': []})
        with self.assertRaises(ValueError):
            accept.parse_replay(['abcd'], '')

    def test_variants_are_checked_across_public_tables(self):
        baseline = {('这个', 'zege'), ('这个', 'zzg'), ('这个', 'zegerf'), ('别的', 'bide')}
        current = {('这个', 'zege'), ('这个', 'zegerf')}
        self.assertEqual(accept.variant_misses({'这个'}, baseline, current), [('这个', 'zzg')])

    def test_a8_reports_regression_even_if_still_in_top_three(self):
        before = {'S001': {'rime': 2, 'extension': 1}, 'S002': {'rime': 'absent', 'extension': 2}}
        after = {'S001': {'rime': 3, 'extension': 1}, 'S002': {'rime': 1, 'extension': 'absent'}}
        self.assertEqual(accept.regressions(before, after), ['S001/rime:2→3', 'S002/extension:2→absent'])

    def test_a4_requires_exact_code_and_core_weight_for_first_choice(self):
        weights = {('目标', 'abcd'): 8100, ('其他', 'aaaa'): 9000, ('靠前', 'abcd'): 8100}
        self.assertFalse(accept.sample_ok('目标', 'abcd', ['其他', '目标'], weights))
        self.assertTrue(accept.sample_ok('目标', 'abcd', ['靠前', '目标'], weights))

    def test_shortcut_selection_excludes_pinned_static_conflicts(self):
        rows = [('甲', 'abcd', '25000'), ('乙', 'abcd', '24000'), ('丙', 'efgh', '25000')]
        selected, conflicts = accept.select_shortcuts(rows)
        self.assertEqual(selected, [('丙', 'efgh')])
        self.assertEqual(conflicts, {'abcd': sorted(['甲', '乙'])})

    def test_shortcut_report_discloses_conflicts_outside_selection_length(self):
        _, conflicts = accept.select_shortcuts([('ssh', 'ssh', '25000'), ('SSH', 'ssh', '24000')])
        self.assertEqual(conflicts, {'ssh': ['SSH', 'ssh']})

    def test_a8_rejects_query_error_instead_of_comparing_it_to_absent(self):
        prior = {'M01': {'rime': 'absent', 'extension': 1}}
        current = {'M01': {'rime': 'error', 'extension': 1}}
        with self.assertRaises(ValueError):
            accept.regressions(prior, current)


if __name__ == '__main__':
    unittest.main()
