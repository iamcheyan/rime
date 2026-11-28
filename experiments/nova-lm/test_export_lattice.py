import subprocess
import sys
import tempfile
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent


class ExportTests(unittest.TestCase):
    def test_exports_only_selected_exact_edges(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / 'keys').write_text('abcdefgh\n', encoding='utf-8')
            (root / 'trace').write_text(
                'sbzr-trace\tbegin\tabcdefgh\n'
                'sbzr-trace\tedge\t4\t0\t你好\tbad\n'
                'sbzr-trace\tedge\t8\t4\t世界\n'
                'sbzr-trace\tbeam\t8\t-1\t你好世界\n'
                'sbzr-trace\tbegin\tijklmnop\n'
                'sbzr-trace\tedge\t8\t0\t不应该导出\n', encoding='utf-8')
            result = subprocess.run([sys.executable, HERE / 'export_lattice.py', root / 'trace',
                                     root / 'keys', root / 'out'], text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((root / 'out').read_text(),
                             'begin\tabcdefgh\nedge\t0\t4\t你好\nedge\t4\t8\t世界\nend\n')

    def test_missing_trace_does_not_produce_empty_graph(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / 'keys').write_text('abcdefgh\n')
            (root / 'trace').write_text('')
            result = subprocess.run([sys.executable, HERE / 'export_lattice.py', root / 'trace',
                                     root / 'keys', root / 'out'], text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)


if __name__ == '__main__':
    unittest.main()
