from collections import Counter
import unittest

from local_cloze_probe import frames, select


class LocalClozeTests(unittest.TestCase):
    def test_identical_context_on_both_sides(self):
        self.assertEqual(frames('新しい機械を買う', '新しい機会を買う'),
                         (('い機械を買', 'い機会を買'), ('機械を', '機会を')))

    def test_out_of_scope_edits(self):
        for a, b in [('短い', '短かった'), ('機械を買う', '機会を買う'),
                     ('ああ甲乙丙丁いい', 'ああ戊己庚辛いい'), ('同じものです', '同じものです')]:
            with self.subTest(a=a, b=b):
                self.assertEqual(frames(a, b), ())

    def test_support_required_to_override(self):
        old, new = '新しい機会を買う', '新しい機械を買う'
        row = {'candidates': [old, new], 'candidate_scores': [0., -.4]}
        self.assertEqual(select(row, row, Counter({'い機械を買': 7})), (old, old))
        self.assertEqual(select(row, row, Counter({'い機械を買': 8})), (old, new))
