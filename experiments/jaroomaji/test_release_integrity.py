import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from ajimee import validate_timings, verify_frozen


class ReleaseIntegrityTests(unittest.TestCase):
    def test_frozen_hash_rejects_modified_references(self):
        with tempfile.TemporaryDirectory() as work:
            p = Path(work)
            files = {}
            for group in ('daily', 'long'):
                data = f'{group}kana\t日本語\n'.encode()
                (p / f'{group}.tsv').write_bytes(data)
                files[group + '.tsv'] = dict(sha256=hashlib.sha256(data).hexdigest(), cases=1)
            manifest = p / 'provenance.json'
            manifest.write_text(json.dumps({'files': files}))
            paths = [p / 'daily.tsv', p / 'long.tsv']
            self.assertEqual(verify_frozen(manifest, paths)['files']['daily']['cases'], 1)
            paths[1].write_text('longkana\t別の答え\n')
            with self.assertRaisesRegex(ValueError, 'mismatch'):
                verify_frozen(manifest, paths)

    def test_bad_timings_cannot_pass_latency_gate(self):
        for values in ([float('nan')], [float('inf')], [-1.], [], [0., 1.]):
            with self.subTest(values=values), self.assertRaises(ValueError):
                validate_timings(values, 1)
        validate_timings([0., 1.], 2)
