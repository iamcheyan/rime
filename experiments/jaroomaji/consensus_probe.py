#!/usr/bin/env python3
"""Offline minimum edit-risk decoding on paired whole-sentence candidates."""
import argparse
from collections import Counter
from functools import cache
import json
import math
from pathlib import Path
from time import perf_counter_ns


def distance(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, row = row, [i]
        for j, y in enumerate(b, 1):
            row.append(min(prev[j] + 1, row[-1] + 1, prev[j-1] + (x != y)))
    return row[-1]


def rank(a, b, depth=4):
    votes = Counter()
    for pool in (a, b):
        unique = list(dict.fromkeys(pool[:depth]))
        weight = sum(1 / i for i in range(1, len(unique) + 1))
        for i, text in enumerate(unique, 1):
            votes[text] += 1 / (i * weight)

    @cache
    def cost(x, y):
        return distance(x, y) / max(len(x), len(y), 1)

    def risk(candidate):
        return math.fsum(w * cost(*sorted((candidate, y))) for y, w in votes.items())

    # Prefer the baseline order on a numerical tie.
    return min(votes, key=lambda x: round(risk(x), 12))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('baseline', type=Path)
    p.add_argument('alternate', type=Path)
    args = p.parse_args()
    base, alt = [json.loads(path.read_text(encoding='utf-8'))['rows'] for path in (args.baseline, args.alternate)]
    for depth in (2, 4):
        totals, timings = {}, {}
        for x, y in zip(base, alt, strict=True):
            if any(x[k] != y[k] for k in ('index', 'keys', 'expected')):
                p.error('reports do not match')
            if any(r.get('engine_only') is not True or not r['candidates'] for r in (x, y)):
                p.error('whole-reading engine reports required')
            group = x['index'].split(':')[0]
            counts = totals.setdefault(group, Counter())
            start = perf_counter_ns()
            result = rank(x['candidates'], y['candidates'], depth)
            timings.setdefault(group, []).append((perf_counter_ns() - start) / 1e6)
            before, after = x['candidates'][0] in x['expected'], result in x['expected']
            counts.update(cases=1, baseline=before, consensus=after, gained=after and not before, lost=before and not after)
        for group, counts in totals.items():
            ms = sorted(timings[group])
            print(json.dumps(dict(depth=depth, suite=group, **counts, rank_p95_ms=ms[math.ceil(.95 * len(ms)) - 1])))


if __name__ == '__main__':
    main()
