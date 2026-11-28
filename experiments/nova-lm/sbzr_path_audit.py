#!/usr/bin/env python3
"""Separate exact static dictionary path coverage from decoder pruning."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re


def reachable(text, keys, index, max_width, widths=None):
    widths = tuple(widths) if widths is not None else range(1, max_width + 1)
    states = {0: {0}}
    for pos in range(len(keys)):
        for offset in states.get(pos, ()):
            for width in widths:
                if width > len(keys) - pos:
                    continue
                for fragment in index.get(keys[pos:pos + width], ()):
                    if text.startswith(fragment, offset):
                        states.setdefault(pos + width, set()).add(offset + len(fragment))
    return len(text) in states.get(len(keys), ())


def classify(committed, screened, exact):
    if committed:
        return 'committed_correct'
    if screened:
        return 'miss_visible_in_candidate_replay'
    if exact:
        return 'miss_offscreen_exact_path'
    return 'miss_no_static_exact_path'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('rime_dir', 'cases', 'candidates'):
        p.add_argument(name, type=Path)
    p.add_argument('--space', type=Path, help='actual Space replay, separate from candidate-list replay')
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
    commits = ([line.split('\t') for line in args.space.read_text().splitlines()]
               if args.space else [None] * len(cases))
    counts = defaultdict(Counter)
    for (group, keys, text), row, commit in zip(cases, rows, commits, strict=True):
        if keys != row[0]:
            raise ValueError('replay keys do not match sample keys')
        stats = counts[group]
        stats['total'] += 1
        screened = text in row[2:8]
        exact = reachable(text, keys, index, 16)
        stats['screen'] += screened
        stats['exact_path_8'] += reachable(text, keys, index, 8)
        stats['exact_path_even_8'] += reachable(text, keys, index, 8, (2, 4, 6, 8))
        stats['exact_path_16'] += exact
        if commit is not None:
            if len(commit) != 4 or commit[0] != keys:
                raise ValueError('Space replay must have four fields and match sample keys')
            float(commit[1])
            float(commit[2])
            stats[classify(commit[3] == text, screened, exact)] += 1
    for group, stats in sorted(counts.items()):
        print(group, dict(stats))


if __name__ == '__main__':
    main()
