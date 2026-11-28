#!/usr/bin/env python3
"""Build local character n-gram priors, excluding supplied replay texts."""
import argparse
import bz2
from collections import Counter
import math
from pathlib import Path
import re

HAN = re.compile(r'[\u4e00-\u9fff]+')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source', 'cases', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--exclude', action='append', type=Path, default=[])
    parser.add_argument('--trigrams', action='store_true')
    args = parser.parse_args()
    excluded = set()
    for path in (args.cases, *args.exclude):
        excluded.update(''.join(HAN.findall(line.split('\t')[2])) for line in
                        path.read_text(encoding='utf-8').splitlines() if line and not line.startswith('#'))
    seen = set()
    pairs = Counter()
    for line in bz2.open(args.source, 'rt', encoding='utf-8'):
        _, lang, text = line.rstrip('\n').split('\t', 2)
        parts = HAN.findall(text)
        key = ''.join(parts)
        if lang != 'cmn' or not key or key in excluded or key in seen:
            continue
        seen.add(key)
        for part in parts:
            pairs.update(a + b for a, b in zip(part, part[1:]))
            if args.trigrams:
                pairs.update(a + b + c for a, b, c in zip(part, part[1:], part[2:]))
    # Discount the benefit of rare pairs. Score within and across words alike.
    with args.output.open('x', encoding='utf-8') as f:
        for pair, count in sorted(pairs.items()):
            if count >= 3:
                print(pair, round(math.log1p(count / 3), 4), sep='\t', file=f)
    print(f'{len(seen)} distinct training sentences, {len(excluded)} exclusions')


if __name__ == '__main__':
    main()
