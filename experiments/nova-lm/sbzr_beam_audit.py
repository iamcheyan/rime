#!/usr/bin/env python3
"""Locate where reference paths disappear in sandbox-only SBZR traces."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path


def diagnose(text, limit, edges, beams):
    # Backward reachability: which gold offsets still have a valid suffix?
    suffix = defaultdict(set, {limit: {len(text)}})
    for right, left, fragments in sorted(edges, reverse=True):
        for end in suffix[right]:
            for word in fragments:
                start = end - len(word)
                if start >= 0 and text.startswith(word, start):
                    suffix[left].add(start)
    if 0 not in suffix[0]:
        return 'lookup_or_width', None
    if text in beams[limit]:
        return 'survived', None
    # A viable path can jump over a key boundary, so only report the first
    # position after which no retained prefix can cross to a viable suffix.
    exits = [right for right, left, fragments in edges for prefix in beams.get(left, ())
             if text.startswith(prefix) for word in fragments
             if len(prefix) + len(word) in suffix[right] and text.startswith(word, len(prefix))]
    return 'pruned', max(exits, default=0)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('cases', type=Path)
    p.add_argument('trace', type=Path)
    args = p.parse_args()
    traces = {}
    for line in args.trace.read_text().splitlines():
        if not line.startswith('sbzr-trace\t'):
            continue
        _, kind, *fields = line.split('\t')
        if kind == 'begin':
            edges, beams = [], {0: ['']}
            traces[fields[0]] = edges, beams
        else:
            right, left, *texts = fields
            if kind == 'beam':
                beams[int(right)] = texts
            else:
                edges.append((int(right), int(left), texts))
    counts = defaultdict(Counter)
    for line in args.cases.read_text().splitlines():
        group, keys, text = line.split('\t')
        if keys not in traces:
            counts[group]['not_traced'] += 1
            continue
        edges, beams = traces[keys]
        label, last = diagnose(text, len(keys), edges, beams)
        counts[group][label] += 1
        if label == 'pruned':
            counts[group]['pruned_before_final'] += last < len(keys)
    for group, stats in sorted(counts.items()):
        print(group, dict(stats))


if __name__ == '__main__':
    main()
