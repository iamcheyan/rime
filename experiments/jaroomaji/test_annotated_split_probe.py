import unittest

from annotated_split_probe import cases


class AnnotatedSplitTests(unittest.TestCase):
    def test_mismatched_annotation_is_skipped(self):
        rows, skipped = cases([{
            'index': 'a', 'input': 'カナ', 'expected_output': ['かな'],
            'splitted_input_for_limited_input_length': ['カ', 'ナ'],
        }, {
            'index': 'b', 'input': 'カナ', 'expected_output': ['かな'],
            'splitted_input_for_limited_input_length': ['カナ', 'X'],
        }])
        self.assertEqual(len(rows), 1)
        self.assertEqual(skipped, ['b'])
