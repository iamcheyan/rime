import unittest

from mozc_probe import alternatives, combine, preedit


class MozcPreeditTests(unittest.TestCase):
    def test_join_all_conversion_segments_not_just_focused_candidate(self):
        line = ('(output . ((preedit . ((cursor . 5)(segment '
                '((annotation . highlight)(value . "学校に"))'
                '((annotation . underline)(value . "行きます")))))'
                '(all-candidate-words . ((candidates ((value . "学校」")))))))')
        self.assertEqual(preedit(line), '学校に行きます')

    def test_reject_unconverted_input(self):
        with self.assertRaises(ValueError):
            preedit('(preedit . ((segment ((annotation . underline)(value . "あ")))))')

    def test_only_single_segment_alternatives_within_budget(self):
        line = ('(all-candidate-words . ((candidates '
                '((id . 0)(value . "朝"))'
                '((id . 1)(value . "朝ご飯")(num-segments-in-candidate . 2))'
                '((id . 2)(value . "麻")(num-segments-in-candidate . 1))))))')
        self.assertEqual(alternatives(line, 2), [])
        self.assertEqual(alternatives(line, 3), ['麻'])

    def test_ranked_combinations_are_bounded(self):
        choices = [['甲', '乙'], ['丙', '丁'], ['戊', '己']]
        self.assertEqual(combine(['甲', '丙', '戊'], choices, 1, 2), ['甲丙戊'])
        candidates = combine(['甲', '丙', '戊'], choices, 96, 2)
        self.assertIn('乙丁戊', candidates)
        self.assertNotIn('乙丁己', candidates)
        self.assertEqual(len(candidates), 7)

    def test_reject_missing_preedit(self):
        with self.assertRaises(ValueError):
            preedit('(output . ())')
