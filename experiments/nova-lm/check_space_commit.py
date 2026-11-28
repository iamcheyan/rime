#!/usr/bin/env python3
"""Measure real immediate Space submissions, without candidate-list inspection."""
import argparse
import math
import os
from pathlib import Path
import subprocess


def p95(values):
    return sorted(values)[math.ceil(.95 * len(values)) - 1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('replay', 'sandbox', 'shared', 'cases', 'output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    sandbox = args.sandbox.resolve()
    if sandbox == root or sandbox.is_relative_to(root):
        parser.error('use an external compiled sandbox; commits can change learning state')
    cases = [line.split('\t') for line in args.cases.read_text(encoding='utf-8').splitlines()
             if line and not line.startswith('#')]
    if not cases or any(len(c) != 3 for c in cases):
        parser.error('expected group / keys / target rows')
    # Fail closed: each independent case must run without learning from earlier gold.
    schema = (sandbox / 'build/sbzr.schema.yaml').read_text(encoding='utf-8')
    if '  enable_user_dict: true' in schema or '  encode_commit_history: true' in schema:
        parser.error('disable learning in this sandbox before committing test inputs')
    result = subprocess.run([str(args.replay.resolve()), str(sandbox), str(args.shared.resolve()), 'sbzr'],
                            input=''.join(c[1] + '\n' for c in cases), text=True, encoding='utf-8',
                            capture_output=True, check=True, timeout=180,
                            env={**os.environ, 'RIME_REPLAY_SPACE_COMMIT': '1', 'RIME_REPLAY_KEY_TIMES': '1'})
    rows = [line.split('\t') for line in result.stdout.splitlines()]
    timings = result.stderr.splitlines()
    if any(not line.startswith('key-ms\t') for line in timings):
        raise ValueError('unexpected stderr; inspect the failed sandbox run')
    key_ms = [float(line.split('\t')[1]) for line in timings]
    if len(key_ms) != sum(len(c[1]) for c in cases):
        raise ValueError('missing key timings')
    for (_, key, _), row in zip(cases, rows, strict=True):
        if len(row) != 4 or row[0] != key:
            raise ValueError('invalid submission row')
    with args.output.open('x', encoding='utf-8') as out:
        out.write(result.stdout)
    for group in sorted({c[0] for c in cases}):
        selected = [(c, row) for c, row in zip(cases, rows) if c[0] == group]
        print(f'{group}: committed exact {sum(c[2] == row[3] for c, row in selected)}/{len(selected)}; '
              f'empty {sum(not row[3] for _, row in selected)}')
    sentence_slowest = [float(row[1]) for row in rows]
    print(f'key P95 {p95(key_ms):.3f} ms; Space P95 {p95([float(r[2]) for r in rows]):.3f} ms')
    print(f'Slowest key per sentence: P95 {p95(sentence_slowest):.3f} ms; '
          f'max {max(sentence_slowest):.3f} ms; '
          f'keys over 20 ms {sum(ms > 20 for ms in key_ms)}/{len(key_ms)}')


if __name__ == '__main__':
    main()
