import unittest

from mozc_probe import preedit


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

    def test_reject_missing_preedit(self):
        with self.assertRaises(ValueError):
            preedit('(output . ())')
