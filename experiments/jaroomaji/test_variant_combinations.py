import unittest

from variant_combinations import expand


class VariantCombinationTests(unittest.TestCase):
    def test_combines_disjoint_prelisted_edits(self):
        self.assertEqual(expand(['私が林檎を食べた', 'わたしが林檎を食べた', '私がりんごを食べた']),
                         {'私が林檎を食べた', 'わたしが林檎を食べた', '私がりんごを食べた', 'わたしがりんごを食べた'})

    def test_does_not_expand_overlapping_edits(self):
        answers = ['abcde', 'aXe', 'abYe']
        self.assertEqual(expand(answers), set(answers))

    def test_keeps_original_answers_when_expansion_would_exceed_limit(self):
        answers = ['私が林檎を食べた', 'わたしが林檎を食べた', '私がりんごを食べた']
        self.assertEqual(expand(answers, limit=2), set(answers))
