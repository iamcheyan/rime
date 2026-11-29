#!/usr/bin/env python3
"""Test a character n-gram reranker; tune only on GSD dev, never on AJIMEE."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
from statistics import quantiles
from time import perf_counter_ns
import unicodedata

from ajimee import PUNCT
from fusion_probe import decode

TRAIN_SHA = 'ccc2ae8c190a33ca69dce2538c69eb28d9b8b4facb90d8b1e4aa6b077b9d1c23'
DEV_SHA = '01a371062c5a1cf1ef6cb2c80e9ae53349354cad835ee7c3f3204edd86d18e80'
WEIGHTS = (0, .025, .05, .1, .2, .4, .8, 1.6)


def clean(text):
    return PUNCT.sub('', unicodedata.normalize('NFKC', text))


def gsd(path, checksum):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != checksum:
        raise ValueError(f'{path}: unexpected GSD r2.17 file')
    return [clean(s.removeprefix('# text = ')) for s in raw.decode().splitlines() if s.startswith('# text = ')]


class LanguageModel:
    def __init__(self, sentences):
        self.counts = Counter()
        self.contexts = Counter()
        for text in sentences:
            stream = '\x01\x01' + text + '\x02'
            for i in range(2, len(stream)):
                for n in (1, 2, 3):
                    gram = stream[i + 1 - n:i + 1]
                    self.counts[gram] += 1
                    self.contexts[gram[:-1]] += 1
        self.vocab = sum(len(k) == 1 for k in self.counts)

    def score(self, text):
        stream = '\x01\x01' + text + '\x02'
        c, h = self.counts, self.contexts
        total = 0.
        for i in range(2, len(stream)):
            u, b, t = stream[i], stream[i - 1:i + 1], stream[i - 2:i + 1]
            p = (c[u] + .1) / (h[''] + .1 * (self.vocab + 1))
            p = (c[b] + 5 * p) / (h[b[:-1]] + 5)
            p = (c[t] + 5 * p) / (h[t[:-1]] + 5)
            total += math.log(p)
        return total


def features(rows, model):
    output, ms = [], []
    for row in rows:
        start = perf_counter_ns()
        candidates = [(clean(s), p, model.score(clean(s))) for s, p in
                      zip(row['candidates'][:6], row['candidate_scores'][:6], strict=True)]
        ms.append((perf_counter_ns() - start) / 1e6)
        output.append(candidates)
    return output, quantiles(ms, n=100, method='inclusive')[94]


def hits(rows, targets, weight):
    return sum((max(c, key=lambda row: row[1] + weight * row[2]) if weight else c[0])[0] in gold
               for c, gold in zip(rows, targets, strict=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('engine', 'manifest', 'train', 'dev', 'ajimee'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    from sudachipy import dictionary

    sentences = gsd(args.train, TRAIN_SHA)
    dev = gsd(args.dev, DEV_SHA)
    tokenizer = dictionary.Dictionary(dict='core').create()
    to_hira = str.maketrans({cp: cp - 96 for cp in range(0x30a1, 0x30f7)})
    seen = set(sentences)
    pairs = []
    for text in dev:
        if text in seen:
            continue
        reading = ''.join(m.surface() if all('ぁ' <= c <= 'ゖ' for c in m.surface()) else m.reading_form()
                          for m in tokenizer.tokenize(text)).translate(to_hira)
        if not 8 <= len(reading) <= 76 or not all('ぁ' <= c <= 'ゖ' or c == 'ー' for c in reading):
            continue
        pairs.append((reading, {text}))
        seen.add(text)
    decoder = lambda pairs: decode(args.engine.resolve(), args.manifest.resolve(),
                                   [{'id': i, 'reading': reading} for i, (reading, _) in enumerate(pairs)])
    model = LanguageModel(sentences)
    ranked, timing = features(decoder(pairs), model)
    targets = [gold for _, gold in pairs]
    sweep = {w: hits(ranked, targets, w) for w in WEIGHTS}
    weight = max(sweep, key=sweep.get)
    print(json.dumps({'gsd_dev': len(pairs), 'sweep': sweep, 'chosen': weight,
                      'top6_coverage': sum(any(s in t for s, _, _ in c) for c, t in zip(ranked, targets, strict=True)),
                      'rerank_dev_p95_ms': timing}))
    data = json.loads(args.ajimee.read_text(encoding='utf-8'))
    for context_rows in (False, True):
        pairs = [(clean(r['input']).translate(to_hira), {clean(t) for t in r['expected_output']})
                 for r in data if bool(r['context_text']) == context_rows]
        ranked, timing = features(decoder(pairs), model)
        targets = [gold for _, gold in pairs]
        print(json.dumps({'context_partition_no_context_fed': context_rows, 'cases': len(pairs),
                          'baseline': hits(ranked, targets, 0), 'reranked': hits(ranked, targets, weight),
                          'top6_coverage': sum(any(s in t for s, _, _ in c) for c, t in zip(ranked, targets, strict=True)),
                          'rerank_p95_ms': timing}))


if __name__ == '__main__':
    main()
