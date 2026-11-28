import unittest

from freeze_acceptance import compile_rows, load_extra
from pathlib import Path
import json


def sample(name='d1', group='daily', kana='デンチヲコウカンシマス'):
    return dict(id=name, group=group, kana=kana, answers=['電池を交換します'], reviewed=True)


class FreezeTests(unittest.TestCase):
    def test_checked_in_daily_draft_has_200_distinct_readings(self):
        root = Path(__file__).parent
        rows = [json.loads(l) for l in (root / 'acceptance-draft.jsonl').read_text(encoding='utf-8').splitlines()]
        rows += load_extra(root / 'acceptance-daily-extra.tsv')
        self.assertEqual(len(compile_rows(rows, 200, 0)['daily']), 200)

    def test_checked_in_complete_suite_has_60_distinct_long_readings(self):
        root = Path(__file__).parent
        rows = [json.loads(l) for l in (root / 'acceptance-draft.jsonl').read_text(encoding='utf-8').splitlines()]
        rows += load_extra(root / 'acceptance-daily-extra.tsv')
        rows += load_extra(root / 'acceptance-long.tsv', 1, 'long')
        groups = compile_rows(rows)
        self.assertEqual((len(groups['daily']), len(groups['long'])), (200, 60))

    def test_requires_minimum_case_counts(self):
        with self.assertRaisesRegex(ValueError, 'at least'):
            compile_rows([sample()])

    def test_rejects_unreviewed_data(self):
        row = {**sample(), 'reviewed': False}
        with self.assertRaisesRegex(ValueError, 'review missing'):
            compile_rows([row], 1, 0)

    def test_rejects_duplicate_readings_across_suites(self):
        with self.assertRaisesRegex(ValueError, 'duplicates'):
            compile_rows([sample(), sample('l1', 'long')], 1, 1)

    def test_explicit_kana_and_predeclared_answers(self):
        rows = compile_rows([sample()], 1, 0)
        self.assertEqual(rows['daily'][0], ('d1', 'dennchiwokoukannshimasu', ['電池を交換します']))
        for answer in ('電池を交換します。', '電池を交換します|電池', ''):
            with self.subTest(answer=answer), self.assertRaises(ValueError):
                compile_rows([{**sample(), 'answers': [answer]}], 1, 0)
