import bz2
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent


class PriorTests(unittest.TestCase):
    def test_frequency_and_association_exclude_targets(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'cases').write_text('chat\tabcd\t测试句子\n', encoding='utf-8')
            with bz2.open(root / 'corpus', 'wt', encoding='utf-8') as out:
                for i, tail in enumerate('甲乙丙丁戊己庚辛'):
                    out.write(f'{i}\tcmn\t你好世界{tail}\n')
                out.write('9\tcmn\t测试句子\n')
            for mode in ('frequency', 'association'):
                flags = ['--association'] if mode == 'association' else []
                result = subprocess.run([sys.executable, HERE / 'build_sbzr_bigram.py',
                                         root / 'corpus', root / 'cases', root / mode,
                                         '--trigrams', *flags], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                values = dict(line.split('\t') for line in (root / mode).read_text().splitlines())
                self.assertIn('你好', values)
                self.assertIn('你好世', values)
                self.assertNotIn('测试', values)
                if mode == 'association':
                    self.assertTrue(all(0 <= float(v) <= 6 for v in values.values()))

    def test_association_with_written_requires_separate_method(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'cases').write_text('')
            (root / 'written').write_text('这是一个新的测试文件', encoding='utf-8')
            with bz2.open(root / 'corpus', 'wt', encoding='utf-8') as out:
                out.write('1\tcmn\t你好世界\n')
            run = subprocess.run([sys.executable, HERE / 'build_sbzr_bigram.py', root / 'corpus',
                                  root / 'cases', root / 'out', '--association', '--written', root / 'written'],
                                 capture_output=True, text=True)
            self.assertNotEqual(run.returncode, 0)
            self.assertFalse((root / 'out').exists())
