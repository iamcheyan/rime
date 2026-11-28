#!/usr/bin/env python3
"""Replay the short-chat corpus against a compiled, isolated Rime sandbox."""
import argparse
import math
from pathlib import Path
import runpy
from statistics import median
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('replay', type=Path)
    parser.add_argument('sandbox', type=Path)
    parser.add_argument('shared', type=Path)
    parser.add_argument('output', type=Path, help='new directory for raw candidate results')
    args = parser.parse_args()
    sandbox = args.sandbox.resolve()
    if sandbox == ROOT or not (sandbox / 'build/sbzr_nova.schema.yaml').is_file():
        parser.error('use a compiled sandbox, not the live Rime directory')
    args.output.mkdir()
    helper = runpy.run_path(str(ROOT / 'scripts/add-shortcut-word.py'))
    charmap = helper['load_char_map']()
    cases = []
    split = 'tune'
    for line in (HERE / 'chat-short.txt').read_text().splitlines():
        if line == '# Held out':
            split = 'hold'
        if not line or line.startswith('#'):
            continue
        parts = line.split()
        keys = [helper['derive_sbzr_code'](word, charmap) for word in parts]
        if any(not key for key in keys):
            raise ValueError(f'Could not encode {line!r}')
        cases.append((split, ''.join(keys), ''.join(parts)))
    assert len(cases) == 180
    (args.output / 'cases.tsv').write_text(''.join('\t'.join(c) + '\n' for c in cases))
    inputs = ''.join(keys + '\n' for _, keys, _ in cases)
    for label, schema in [('original', 'sbzr'), ('off', 'sbzr_nova'), ('on', 'sbzr_nova')]:
        out = subprocess.run([str(args.replay.resolve()), str(sandbox), str(args.shared.resolve()), schema],
                             input=('@toggle\n' if label == 'off' else '') + inputs,
                             text=True, capture_output=True, check=True, timeout=180).stdout
        (args.output / f'{label}.tsv').write_text(out)
        lines = out.splitlines()
        if label == 'off' and lines.pop(0) != '@toggle\t0':
            raise ValueError('Nova did not switch off')
        rows = [row.split('\t') for row in lines]
        for (split, key, target), row in zip(cases, rows, strict=True):
            if row[0] != key:
                raise ValueError(f'Unexpected replay row for {key!r}')
        for group in ('tune', 'hold', 'all'):
            subset = [(target, row) for (split, _, target), row in zip(cases, rows) if group in (split, 'all')]
            hits = [sum(t in row[2:2+n] for t, row in subset) for n in (1, 6, 30)]
            ms = sorted(float(row[1]) for _, row in subset)
            print(f'{label:8} {group:4} n={len(ms):3} top1/6/30={hits} max-key median={median(ms):.2f}ms p95={ms[math.ceil(.95*len(ms))-1]:.2f}ms')


if __name__ == '__main__':
    main()
