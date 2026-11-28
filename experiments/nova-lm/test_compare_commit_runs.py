import subprocess
import sys
import tempfile
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent


class CompareCommitTests(unittest.TestCase):
    def test_consistency_is_not_accuracy(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'cases').write_text('chat\tabcd\t你好\nchat\tefgh\t世界\n', encoding='utf-8')
            for name, text in [('a', '你好'), ('b', '泥好')]:
                (root / name).write_text(f'abcd\t1\t1\t{text}\nefgh\t1\t1\t视界\n', encoding='utf-8')
            result = subprocess.run([sys.executable, HERE / 'compare_commit_runs.py', root / 'cases',
                                     root / 'a', root / 'b'], text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('correct_per_run=[1, 0] consistent_commits=1 always_correct=0', result.stdout)

    def test_rejects_candidate_list_protocol(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'cases').write_text('chat\tabcd\t你好\n', encoding='utf-8')
            (root / 'run').write_text('abcd\t1\t你好\n', encoding='utf-8')
            result = subprocess.run([sys.executable, HERE / 'compare_commit_runs.py', root / 'cases', root / 'run'],
                                    text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
