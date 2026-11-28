import json
import tempfile
import unittest
from pathlib import Path

from corpus_quality_gate import main


class CorpusQualityGateTests(unittest.TestCase):
    def test_rejects_bad_reading_and_short_long(self):
        rows=[dict(id='a',group='daily',kana='カタカナ',answers=['日本語'],reviewed=True),
              dict(id='b',group='long',kana='ミジカイ',answers=['短い'],reviewed=True)]
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'x.jsonl'; p.write_text('\n'.join(json.dumps(r,ensure_ascii=False) for r in rows))
            import sys
            old=sys.argv; sys.argv=['gate',str(p),'--minimum-daily','1','--minimum-long','1']
            try:
                self.assertEqual(main(),2)
            finally: sys.argv=old
