#!/usr/bin/env python3
"""Separate exact static dictionary path coverage from decoder pruning."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re


def reachable(text, keys, index, max_width):
    states = {0: {0}}
    for pos in range(len(keys)):
        for offset in states.get(pos, ()):
            for width in range(1, min(max_width, len(keys) - pos) + 1):
                for fragment in index.get(keys[pos:pos + width], ()):
                    if text.startswith(fragment, offset):
                        states.setdefault(pos + width, set()).add(offset + len(fragment))
    return len(text) in states.get(len(keys), ())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('rime_dir', 'cases', 'candidates'):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    cases = [line.split('\t') for line in args.cases.read_text().splitlines()]
    rows = [line.split('\t') for line in args.candidates.read_text().splitlines()]
    codes = {keys[i:i+w] for _, keys, _ in cases for i in range(len(keys)) for w in range(1, 17)}
    index = defaultdict(set)
    for path in re.findall(r'^  - (\S+)$', (args.rime_dir / 'sbzr.dict.yaml').read_text().split('import_tables:\n', 1)[1], re.M):
        with (args.rime_dir / (path + '.dict.yaml')).open(encoding='utf-8') as f:
            for line in f:
                fields = line.rstrip('\r\n').split('\t')
                if len(fields) >= 2 and fields[1] in codes and not fields[0].startswith('#'):
                    index[fields[1]].add(fields[0])
    counts = defaultdict(Counter)
    for (group, keys, text), row in zip(cases, rows, strict=True):
        if keys != row[0]:
            raise ValueError('replay keys do not match sample keys')
        stats = counts[group]
        stats['total'] += 1
        stats['screen'] += text in row[2:8]
        stats['exact_path_8'] += reachable(text, keys, index, 8)
        stats['exact_path_16'] += reachable(text, keys, index, 16)
    for group, stats in sorted(counts.items()):
        print(group, dict(stats))


if __name__ == '__main__':
    main()
