import subprocess
import sys
import tempfile
from pathlib import Path
import unittest

from audit_nova_lattice import graphs

HERE = Path(__file__).resolve().parent


class PrefixRequestTests(unittest.TestCase):
    def test_only_complete_edges_are_copied(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / 'input').write_text(
                'begin\tabcdefghij\nedge\t0\t4\t你好\nedge\t4\t8\t世界\n'
                'edge\t8\t10\t呀\nend\n', encoding='utf-8')
            result = subprocess.run([sys.executable, HERE / 'lattice_prefix_requests.py',
                                     root / 'input', root / 'out'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            lines = (root / 'out').read_text().splitlines()
            self.assertEqual([line for line in lines if line.startswith('begin\t')],
                             ['begin\tabcdefgh', 'begin\tabcdefghij', 'begin\tabcdefghij',
                              'begin\tabcdefgh', 'begin\tabcdefghij'])
            blocks = (root / 'out').read_text().split('end\n')[:-1]
            for block in blocks:
                key = block.splitlines()[0].split('\t')[1]
                if len(key) == 8:
                    self.assertNotIn('呀', block)
                else:
                    self.assertIn('edge\t8\t10\t呀', block)

    def test_no_cases_outside_range(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / 'input').write_text('begin\tabcdefgh\nend\n')
            result = subprocess.run([sys.executable, HERE / 'lattice_prefix_requests.py',
                                     root / 'input', root / 'out', '--start', '1'],
                                    capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((root / 'out').exists())
