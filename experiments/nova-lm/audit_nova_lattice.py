#!/usr/bin/env python3
"""Attribute offline exact-code model failures without changing decoding."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path


def graphs(path):
    data = {}
    key = None
    for line in path.read_text(encoding='utf-8').splitlines():
        kind, *fields = line.split('\t')
        if kind == 'begin':
            if key is not None or len(fields) != 1 or fields[0] in data:
                raise ValueError('invalid graph header')
            key = fields[0]
            data[key] = defaultdict(list)
        elif kind == 'edge':
            if key is None or len(fields) != 3:
                raise ValueError('edge outside graph')
            start, end = map(int, fields[:2])
            if not 0 <= start < end <= len(key):
                raise ValueError('invalid edge bounds')
            data[key][start].append((end, fields[2]))
        elif kind == 'end':
            if key is None or fields:
                raise ValueError('invalid graph terminator')
            key = None
        else:
            raise ValueError('unknown record')
    if key is not None:
        raise ValueError('unterminated graph')
    return data


def reachable(key, target, graph):
    states = {0: {0}}
    for start in range(len(key)):
        for end, text in graph.get(start, ()):
            for offset in states.get(start, ()):
                if target.startswith(text, offset):
                    states.setdefault(end, set()).add(offset + len(text))
    return len(target) in states.get(len(key), ())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('cases', 'raw', 'accepted', 'results'):
        p.add_argument(name, type=Path)
    p.add_argument('--scores', type=Path, help='offline reference/top1 scores; never passed to decoding')
    args = p.parse_args()
    scores = {}
    if args.scores:
        scores = {text: float(value) for text, value in
                  (line.rsplit('\t', 1) for line in args.scores.read_text().splitlines())}
    raw, accepted = graphs(args.raw), graphs(args.accepted)
    summary = defaultdict(Counter)
    cases = [line.split('\t') for line in args.cases.read_text().splitlines()]
    rows = [line.split('\t') for line in args.results.read_text().splitlines()]
    for (group, key, target), row in zip(cases, rows, strict=True):
        if row[0] != key or key not in raw or key not in accepted:
            raise ValueError('mismatched inputs')
        a = reachable(key, target, raw[key])
        b = reachable(key, target, accepted[key])
        if b and not a:
            raise ValueError('model added a reference path outside raw graph')
        label = ('top1' if target in row[2:3] else 'lower_top6' if target in row[2:8]
                 else 'raw_path_missing' if not a else 'model_vocab_path_missing' if not b
                 else 'search_or_model_ranking')
        summary[group][label] += 1
        if args.scores and b and target not in row[2:3]:
            if len(row) < 3:
                summary[group]['empty_despite_path'] += 1
            else:
                if target not in scores or row[2] not in scores:
                    raise ValueError('missing diagnostic text score')
                reason = ('gold_scores_higher_but_search_lost' if scores[target] > scores[row[2]] + 1e-5
                          else 'model_prefers_other_text')
                summary[group][reason] += 1
    for group, counts in sorted(summary.items()):
        print(group, dict(counts))


if __name__ == '__main__':
    main()
