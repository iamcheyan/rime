#!/usr/bin/env python3
"""Build a local character bigram prior, excluding all replay texts."""
import bz2
from collections import Counter
import math
from pathlib import Path
import re
import sys

HAN = re.compile(r'[\u4e00-\u9fff]+')


def main():
    source, cases, output = map(Path, sys.argv[1:])
    plain = lambda text: ''.join(HAN.findall(text))
    excluded = {plain(line.split('\t')[2]) for line in cases.read_text(encoding='utf-8').splitlines() if line}
    seen = set()
    pairs = Counter()
    for line in bz2.open(source, 'rt', encoding='utf-8'):
        _, lang, text = line.rstrip('\n').split('\t', 2)
        parts = HAN.findall(text)
        key = ''.join(parts)
        if lang != 'cmn' or not key or key in excluded or key in seen:
            continue
        seen.add(key)
        for part in parts:
            pairs.update(a + b for a, b in zip(part, part[1:]))
    # Discount the benefit of rare pairs. Score within and across words alike.
    with output.open('x', encoding='utf-8') as f:
        for pair, count in sorted(pairs.items()):
            if count >= 3:
                print(pair, round(math.log1p(count / 3), 4), sep='\t', file=f)
    print(f'{len(seen)} distinct training sentences, {len(excluded)} exclusions')


if __name__ == '__main__':
    main()
