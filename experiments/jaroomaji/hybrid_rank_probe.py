#!/usr/bin/env python3
"""Train a small pairwise ranker on GSD development text, audit on external-v1."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import random
import re
import signal
import statistics
import subprocess
import time

from ajimee import romaji
from fusion_probe import decode
from mozc_probe import replay
from ngram_probe import DEV_SHA, TRAIN_SHA, LanguageModel, gsd


def case_features(neural, lexical, model):
    nr = {s: i for i, s in reversed(list(enumerate(neural['candidates'][:20])))}
    mr = {s: i for i, s in reversed(list(enumerate(lexical)))}
    scores = neural['candidate_scores']
    for s in dict.fromkeys((*nr, *mr)):
        n, m = nr.get(s), mr.get(s)
        yield s, (
            float(n is not None), float(m is not None), float(n == 0), float(m == 0),
            1 / (1 + n) if n is not None else 0., 1 / (1 + m) if m is not None else 0.,
            max(-1., (scores[n] - scores[0]) / 20) if n is not None else -1.,
            model.score(s) / (10 * max(1, len(s))),
        )


def fit(groups, seed=13):
    """Regularized logistic loss on positive-versus-negative candidate pairs."""
    rng = random.Random(seed)
    groups = [(next((v for s, v in candidates if s in gold), None),
               [v for s, v in candidates if s not in gold]) for candidates, gold in groups]
    groups = [(p, n) for p, n in groups if p is not None and n]
    w = [0.] * 8
    for _ in range(20):
        rng.shuffle(groups)
        for positive, negatives in groups:
            for negative in rng.sample(negatives, min(8, len(negatives))):
                delta = [a - b for a, b in zip(positive, negative, strict=True)]
                margin = max(-35., min(35., sum(a * b for a, b in zip(w, delta, strict=True))))
                scale = 0.025 / (1 + math.exp(margin))
                w = [a * .99998 + scale * b for a, b in zip(w, delta, strict=True)]
    return w


def forced_score(scorer, manifest, name, cases, groups, neural):
    requests = [{'id': i, 'reading': reading, 'candidates': list(dict.fromkeys(
        [*n['candidates'][:20], *(s for s, _ in c)]))}
        for i, ((_, reading, _), (c, _), n) in enumerate(zip(cases, groups, neural, strict=True))]
    response = subprocess.run([scorer.resolve(), manifest.resolve()],
                              input=''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in requests),
                              encoding='utf-8', capture_output=True, check=True, timeout=60)
    ready, *ranked = map(json.loads, response.stdout.splitlines())
    if not ready.get('ready'):
        raise RuntimeError('CTC scorer not ready')
    forced_top1 = gained = lost = 0
    for req, out, (_, gold) in zip(requests, ranked, groups, strict=True):
        if req['id'] != out['id'] or len(req['candidates']) != len(out['scores']):
            raise RuntimeError('mismatched CTC scores')
        winner = max(zip(req['candidates'], out['scores'], strict=True),
                     key=lambda row: row[1] if row[1] is not None else -math.inf)[0]
        before, after = req['candidates'][0] in gold, winner in gold
        forced_top1 += after
        gained += after and not before
        lost += before and not after
    print(json.dumps(dict(suite=name, forced_top1=forced_top1, gained=gained, lost=lost,
                          forced_p95_ms=statistics.quantiles([r['ms'] for r in ranked], n=100, method='inclusive')[94])))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('engine', 'manifest', 'mozc', 'train', 'dev', 'external', 'projection_trace'):
        p.add_argument(name, type=Path)
    p.add_argument('--ctc-scorer', type=Path, help='also force-score all pooled candidates with the same CTC model')
    a = p.parse_args()
    from sudachipy import dictionary
    tokenizer = dictionary.Dictionary(dict='core').create()
    model = LanguageModel(gsd(a.train, TRAIN_SHA))
    hira = str.maketrans({cp: cp - 96 for cp in range(0x30a1, 0x30f7)})
    kata = str.maketrans({cp: cp + 96 for cp in range(0x3041, 0x3097)})
    dev = []
    seen = set()
    for text in gsd(a.dev, DEV_SHA):
        if text in seen:
            continue
        seen.add(text)
        reading = ''.join(m.surface() if re.fullmatch('[ぁ-ゖァ-ヺー]+', m.surface()) else m.reading_form()
                          for m in tokenizer.tokenize(text)).translate(hira)
        if not re.fullmatch('[ぁ-ゖー]{8,55}', reading):
            continue
        try:
            keys = romaji(reading.translate(kata))
        except KeyError:
            continue
        dev.append((keys, reading, {text}))
    trace = {keys: reading for line in a.projection_trace.read_text().splitlines() if line.startswith('reading\t')
             for _, keys, reading in [line.split('\t')]}

    def evaluate(cases):
        requests = [{'id': i, 'reading': yomi} for i, (_, yomi, _) in enumerate(cases)]
        neural = decode(a.engine.resolve(), a.manifest.resolve(), requests)
        lexical = replay(str(a.mozc.resolve()), [(k, g) for k, _, g in cases], 9, 96)
        groups, elapsed = [], []
        for (_, _, gold), n, m in zip(cases, neural, lexical, strict=True):
            start = time.perf_counter_ns()
            groups.append((list(case_features(n, m, model)), gold))
            elapsed.append((time.perf_counter_ns() - start) / 1e6)
        return groups, neural, statistics.quantiles(elapsed, n=100, method='inclusive')[94]

    def timeout(*_):
        raise TimeoutError('hybrid benchmark exceeded deadline')

    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(180)
    try:
        groups, _, _ = evaluate(dev)
        train, tune = [], []
        for case, group in zip(dev, groups, strict=True):
            # Stable split by reading, so duplicates never straddle the split.
            bucket = hashlib.sha256(case[0].encode()).digest()[0] % 4
            (tune if bucket == 0 else train).append(group)
        weights = fit(train)

        def pick(candidates, strength):
            if strength == 0:
                return next(s for s, f in candidates if f[2])
            return max(candidates, key=lambda row: (
                row[1][6] + strength * sum(x * y for x, y in zip(row[1], weights, strict=True))
            ))[0]

        sweep = {s: sum(pick(c, s) in g for c, g in tune) for s in (0, .05, .1, .2, .4, 1.)}
        strength = max(sweep, key=sweep.get)
        print(json.dumps({'ranker_training_cases': len(train), 'tuning_cases': len(tune),
                          'tuning_sweep': sweep, 'chosen_strength': strength}), flush=True)
        for name in ('daily', 'long'):
            cases = [(keys, trace[keys], set(text.split('|'))) for keys, text in
                     (line.split('\t') for line in (a.external / (name + '.tsv')).read_text().splitlines())]
            groups, neural, ms = evaluate(cases)
            if a.ctc_scorer:
                forced_score(a.ctc_scorer, a.manifest, name, cases, groups, neural)
            score = lambda f: sum(x * y for x, y in zip(f, weights, strict=True))
            print(json.dumps(dict(suite=name, count=len(cases), feature_p95_ms=ms,
                                  baseline=sum(n['candidates'][0] in g for n, (_, g) in zip(neural, groups, strict=True)),
                                  hybrid=sum(max(c, key=lambda r: score(r[1]))[0] in g for c, g in groups),
                                  gated_hybrid=sum(pick(c, strength) in g for c, g in groups),
                                  covered=sum(any(s in g for s, _ in c) for c, g in groups))), flush=True)
    finally:
        signal.alarm(0)


if __name__ == '__main__':
    main()
