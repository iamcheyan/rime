#!/usr/bin/env python3
"""Compare a local Setsuna decoder to the no-context AJIMEE stress replay."""
import argparse
import json
import math
from pathlib import Path
import subprocess
import tempfile

from ajimee import PUNCT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('engine', 'manifest', 'dataset'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--keep-punctuation', action='store_true')
    parser.add_argument('--context-rows', action='store_true')
    parser.add_argument('--feed-context', action='store_true', help='feed benchmark-supplied left context')
    a = parser.parse_args()
    if a.feed_context and not a.context_rows:
        parser.error('--feed-context requires --context-rows')
    rows = [row for row in json.loads(a.dataset.read_text(encoding='utf-8'))
            if bool(row['context_text']) == a.context_rows]
    normalize = (lambda value: value) if a.keep_punctuation else (lambda value: PUNCT.sub('', value))
    requests = [{'id': i, 'reading': normalize(row['input']).translate(
        {cp: cp - 96 for cp in range(0x30A1, 0x30F7)}),
        'context': row['context_text'] if a.feed_context else ''} for i, row in enumerate(rows)]
    with tempfile.TemporaryDirectory(prefix='setsuna-probe-') as work:
        run = subprocess.run([str(a.engine.resolve()), 'daemon', '--manifest', str(a.manifest.resolve())],
                             input=''.join(json.dumps(item, ensure_ascii=False) + '\n' for item in requests),
                             text=True, encoding='utf-8', capture_output=True, timeout=60, cwd=work)
    if run.returncode:
        raise RuntimeError(run.stderr)
    ready, *results = map(json.loads, run.stdout.splitlines())
    if not ready.get('ready'):
        raise RuntimeError(f'Unexpected startup: {ready!r}')
    hits = [0, 0, 0]
    times = []
    for request, row, result in zip(requests, rows, results, strict=True):
        if request['id'] != result['id']:
            raise RuntimeError(f'Unexpected response: {result!r}')
        targets = {normalize(s) for s in row['expected_output']}
        candidates = [normalize(s) for s in result['candidates']]
        for i, cutoff in enumerate((1, 6, 20)):
            hits[i] += bool(targets.intersection(candidates[:cutoff]))
        times.append(result['engine_ms'])
    print(json.dumps(dict(cases=len(rows), top1=hits[0], top6=hits[1], top20=hits[2],
                          engine_p95_ms=round(sorted(times)[math.ceil(len(times) * .95) - 1], 3))))


if __name__ == '__main__':
    main()
