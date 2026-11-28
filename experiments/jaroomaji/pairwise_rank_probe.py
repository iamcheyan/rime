#!/usr/bin/env python3
"""Train a small candidate ranker on GSD, never on the v3 references."""
import argparse
import json
from pathlib import Path
import re
from time import perf_counter_ns

import numpy as np

from fusion_probe import decode
from ngram_probe import DEV_SHA, TRAIN_SHA, gsd
from score_fusion_probe import distribution


def candidates(a, b):
    pa, pb = distribution(a), distribution(b)
    ra, rb = ({text: 1 / (i + 1) for i, text in reversed(list(enumerate(row['candidates'][:6])))}
              for row in (a, b))
    pool = sorted(dict.fromkeys((*pa, *pb)), key=lambda t: -(pa.get(t, 0) + pb.get(t, 0)))
    features = []
    for t in pool:
        n = len(t)
        features.append([pa.get(t, 0), pb.get(t, 0), ra.get(t, 0), rb.get(t, 0),
                         float(t in pa and t in pb), n / 60,
                         sum('一' <= c <= '龯' for c in t) / n,
                         sum('ァ' <= c <= 'ヺ' for c in t) / n])
    return pool, np.asarray(features)


def fit(examples):
    diffs = []
    for gold, pool, x in examples:
        positives = [i for i, t in enumerate(pool) if t in gold]
        negatives = [i for i, t in enumerate(pool) if t not in gold]
        if positives and negatives:
            pairs = np.asarray([x[i] - x[j] for i in positives for j in negatives])
            diffs.extend(pairs / np.sqrt(len(pairs)))
    if not diffs:
        raise ValueError('no training pairs')
    x = np.asarray(diffs)
    # Weighted ridge: each source sentence has the same aggregate pair weight.
    return np.linalg.solve(x.T @ x + 10 * np.eye(x.shape[1]), x.T @ np.ones(len(x)))


def choose(x, weights, margin):
    scores = x @ weights
    winner = int(scores.argmax())
    return winner if scores[winner] - scores[0] > margin else 0


def evaluate(rows, weights, margin):
    times, base, ranked, gained, lost = [], 0, 0, 0, 0
    for gold, a, b in rows:
        start = perf_counter_ns()
        pool, x = candidates(a, b)
        pos = choose(x, weights, margin)
        times.append((perf_counter_ns() - start) / 1e6)
        before, after = pool[0] in gold, pool[pos] in gold
        base += before
        ranked += after
        gained += after and not before
        lost += before and not after
    return dict(cases=len(rows), baseline=base, ranked=ranked, gained=gained, lost=lost,
                feature_score_p95_ms=float(np.quantile(times, .95, method='higher')))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('train', 'dev', 'engine', 'diphylleia', 'cymbidium', 'v3'):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    from sudachipy import dictionary
    tok = dictionary.Dictionary(dict='core').create()
    hira = {cp: cp - 96 for cp in range(0x30a1, 0x30f7)}
    v3 = [json.loads(line) for line in (args.v3 / 'source.jsonl').read_text().splitlines()]
    excluded = {t for r in v3 for t in r['answers']}
    dev = [t for t in gsd(args.dev, DEV_SHA) if t not in excluded]
    excluded.update(dev)
    train = list(dict.fromkeys(t for t in gsd(args.train, TRAIN_SHA) if t not in excluded))

    def gen(texts, limit):
        cases = []
        for text in texts:
            reading = ''.join(m.surface() if re.fullmatch('[ぁ-ゖァ-ヺー]+', m.surface()) else m.reading_form()
                              for m in tok.tokenize(text)).translate(hira)
            if re.fullmatch('[ぁ-ゖー]{8,76}', reading):
                cases.append((reading, {text}))
            if len(cases) == limit:
                break
        req = [dict(id=i, reading=r) for i, (r, _) in enumerate(cases)]
        a, b = (decode(args.engine.resolve(), m.resolve(), req) for m in (args.diphylleia, args.cymbidium))
        return [(g, x, y) for (_, g), x, y in zip(cases, a, b, strict=True)]

    train_rows = gen(train, 1200)
    weights = fit((gold, *candidates(a, b)) for gold, a, b in train_rows)
    dev_rows = gen(dev, None)
    trial = [(m, evaluate(dev_rows, weights, m)) for m in (0., .05, .10, .20, .35)]
    margin, best = max(trial, key=lambda t: (t[1]['ranked'], -t[1]['lost'], t[0]))
    # A diagnostic run may show a poor transfer, but the baseline stays available.
    print(json.dumps(dict(train_cases=len(train_rows), margin=margin, dev=best, trials=trial)), flush=True)
    a, b = (json.loads((args.v3 / f'offline-{m}.json').read_text()) for m in ('diphylleia', 'cymbidium'))
    if any(x['id'] != i or y['id'] != i for i, (x, y) in enumerate(zip(a, b, strict=True))):
        raise ValueError('v3 decoder row mismatch')
    for group in ('daily', 'long'):
        rows = [(set(r['answers']), x, y) for r, x, y in zip(v3, a, b, strict=True) if r['group'] == group]
        print(json.dumps(dict(group=group, **evaluate(rows, weights, margin))))


if __name__ == '__main__':
    main()
