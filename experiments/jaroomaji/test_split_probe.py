import unittest

from split_probe import boundaries


class BoundaryTests(unittest.TestCase):
    def test_cut_after_complete_clause_marker(self):
        text = 'きのうほんをよみましたきょうもほんをよみます'
        cut = len('きのうほんをよみました')
        self.assertEqual(boundaries(text, text, list(range(len(text)))), [(cut, cut)])

    def test_no_cut_inside_multi_character_alignment(self):
        text = 'きのうほんをよみましたきょうもほんをよみます'
        cut = len('きのうほんをよみました')
        alignment = list(range(len(text)))
        alignment[cut] = cut - 1
        self.assertEqual(boundaries(text, text, alignment), [])

    def test_no_cut_for_missing_alignment(self):
        self.assertEqual(boundaries('ほんをよんでいました', '本を読んでいました', []), [])


if __name__ == '__main__':
    unittest.main()
