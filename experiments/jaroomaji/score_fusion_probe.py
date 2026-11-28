#!/usr/bin/env python3
"""Offline fixed-weight mixture over truncated model candidate lists."""
import argparse
import json
import math
from pathlib import Path

from fusion_probe import fuse


def distribution(row, limit=6):
    candidates = row['candidates'][:limit]
    scores = row['candidate_scores'][:limit]
    if not candidates or len(candidates) != len(scores) or any(
        not isinstance(s, (float, int)) or not math.isfinite(s) for s in scores
    ):
        raise ValueError('missing or nonfinite candidate scores')
    by_text = {}
    for candidate, score in zip(candidates, scores, strict=True):
        by_text[candidate] = max(score, by_text.get(candidate, -math.inf))
    peak = max(by_text.values())
    masses = {text: math.exp(score - peak) for text, score in by_text.items()}
    total = math.fsum(masses.values())
    return {text: mass / total for text, mass in masses.items()}


def rank(a, b):
    pa, pb = distribution(a), distribution(b)
    # Missing candidates contribute zero; scores are conditional on each shortlist.
    union = dict.fromkeys((*pa, *pb))
    return sorted(union, key=lambda text: pa.get(text, 0.) + pb.get(text, 0.), reverse=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('source', 'diphylleia', 'cymbidium'):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    population = [json.loads(line) for line in args.source.read_text(encoding='utf-8').splitlines()]
    models = [json.loads(path.read_text(encoding='utf-8')) for path in (args.diphylleia, args.cymbidium)]
    stats = {}
    for i, (item, a, b) in enumerate(zip(population, *models, strict=True)):
        if a['id'] != i or b['id'] != i:
            raise ValueError(f'decoder row mismatch at {i}')
        gold = set(item['answers'])
        old = fuse(a['candidates'][:6], b['candidates'][:6], .5)[0]
        new = rank(a, b)[0]
        counts = stats.setdefault(item['group'], dict(cases=0, rank_top1=0, score_top1=0, changed=0, gained=0, lost=0))
        counts['cases'] += 1
        counts['rank_top1'] += old in gold
        counts['score_top1'] += new in gold
        counts['changed'] += old != new
        counts['gained'] += old not in gold and new in gold
        counts['lost'] += old in gold and new not in gold
    print(json.dumps(stats))


if __name__ == '__main__':
    main()
