#!/usr/bin/env python3
"""Reweight common multi-character words in an isolated Rime sandbox.

Reads a TSV corpus (id\\tlang\\ttext), excludes any replay case text, and
raises dictionary weights for frequent multi-char words. Benchmark sentences
are never written into the dictionary; only numeric weights change.
"""
import argparse
import bz2
from collections import Counter
import math
from pathlib import Path
import re

HAN = re.compile(r'[\u4e00-\u9fff]+')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('rime', 'corpus', 'cases'):
        p.add_argument(name, type=Path)
    p.add_argument('--strength', type=float, default=1.0)
    p.add_argument('--dry-run', action='store_true')
    p.add_argument('--min-count', type=int, default=8)
    args = p.parse_args()
    excluded = {''.join(HAN.findall(line.split('\t')[2])) for line in
                args.cases.read_text().splitlines() if line and not line.startswith('#')}
    counts = Counter()
    seen = set()
    with bz2.open(args.corpus, 'rt', encoding='utf-8') as f:
        for line in f:
            parts = line.rstrip('\n').split('\t')
            if len(parts) != 3 or parts[1] != 'cmn':
                continue
            text = parts[2]
            for i in range(len(text) - 1):
                gram2 = text[i:i + 2]
                if gram2 in excluded or gram2 in seen:
                    continue
                seen.add(gram2)
                counts[gram2] += 1
                if i + 2 < len(text):
                    gram3 = text[i:i + 3]
                    if gram3 not in excluded and gram3 not in seen:
                        seen.add(gram3)
                        counts[gram3] += 1
    changed = 0
    path = args.rime / 'build/sbzr.table.txt'
    lines = path.read_text(encoding='utf-8').splitlines()
    out = []
    for line in lines:
        if not line or line.startswith('#'):
            out.append(line)
            continue
        fields = line.split('\t')
        if len(fields) >= 3 and re.fullmatch(r'[\u4e00-\u9fff]{2,4}', fields[0]) \
                and fields[2].isdigit():
            text, key, weight = fields[0], fields[1], int(fields[2])
            n = counts.get(text, 0)
            if n >= args.min_count:
                factor = 1 + args.strength * min(1.0, math.log1p(n / 20) / 3)
                new = max(weight, round(weight * factor))
                if new != weight:
                    changed += 1
                    line = f'{text}\t{key}\t{new}'
        out.append(line)
    if not args.dry_run and changed:
        path.write_text('\n'.join(out) + '\n', encoding='utf-8')
    print(f'reweighted rows: {changed}')


if __name__ == '__main__':
    main()
