#!/usr/bin/env python3
"""Train an external character 4-gram, exclude known diagnostic references, tune only GSD dev."""
import argparse
import bz2
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
from time import perf_counter

from fusion_probe import decode
from ngram_probe import DEV_SHA, clean, gsd, hits

SOURCE_SHA = 'ef6fb586c43ff35fdae75cbb43a07ecd49b1795a1ba547d080df50189a8a9cee'


class Model:
    def __init__(self, texts):
        self.counts = [Counter() for _ in range(4)]
        self.contexts = [Counter() for _ in range(4)]
        for text in texts:
            s = '\x01' * 3 + text + '\x02'
            for i in range(3, len(s)):
                for n in range(1, 5):
                    gram = s[i + 1 - n:i + 1]
                    self.counts[n-1][gram] += 1
                    self.contexts[n-1][gram[:-1]] += 1
        self.vocab = len(self.counts[0])

    def score(self, text):
        s = '\x01' * 3 + text + '\x02'
        result = 0.
        for i in range(3, len(s)):
            p = (self.counts[0][s[i]] + .1) / (self.contexts[0][''] + .1 * (self.vocab + 1))
            for n in (2, 3, 4):
                gram = s[i + 1 - n:i + 1]
                p = (self.counts[n-1][gram] + 5 * p) / (self.contexts[n-1][gram[:-1]] + 5)
            result += math.log(p)
        return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('corpus', 'dev', 'engine', 'manifest', 'references', 'trace', 'ajimee'):
        p.add_argument(name, type=Path)
    p.add_argument('--daily-count', type=int, default=205,
                   help='number of daily cases at the start of the combined references')
    a = p.parse_args()
    from sudachipy import dictionary
    with a.corpus.open('rb') as source:
        if hashlib.file_digest(source, 'sha256').hexdigest() != SOURCE_SHA:
            p.error('unexpected corpus snapshot')
    dev = gsd(a.dev, DEV_SHA)
    excluded = set(dev)
    for line in a.references.read_text(encoding='utf-8').splitlines():
        if line and not line.startswith('#'):
            excluded.update(clean(s) for s in line.split('\t')[-1].split('|'))
    ajimee = json.loads(a.ajimee.read_text(encoding='utf-8'))
    for row in ajimee:
        excluded.update(clean(s) for s in row['expected_output'])
        excluded.add(clean(row['original_text']))
    texts = set()
    with bz2.open(a.corpus, 'rt', encoding='utf-8') as source:
        for line in source:
            _, lang, text = line.rstrip('\n').split('\t', 2)
            text = clean(text)
            if lang == 'jpn' and text not in excluded and 4 <= len(text) <= 160:
                texts.add(text)
    start = perf_counter()
    model = Model(sorted(texts))
    print(json.dumps({'training_texts': len(texts), 'distinct_grams': sum(map(len, model.counts)),
                      'training_seconds': round(perf_counter()-start, 2)}), flush=True)
    tokenizer = dictionary.Dictionary(dict='core').create()
    hira = str.maketrans({cp: cp - 96 for cp in range(0x30a1, 0x30f7)})
    pairs = []
    for text in dev:
        reading = ''.join(m.surface() if re.fullmatch('[ぁ-ゖァ-ヺー]+', m.surface()) else m.reading_form()
                          for m in tokenizer.tokenize(text)).translate(hira)
        if re.fullmatch('[ぁ-ゖー]{8,76}', reading):
            pairs.append((reading, {text}))
    rows = decode(a.engine.resolve(), a.manifest.resolve(), [dict(id=i, reading=y) for i,(y,_) in enumerate(pairs)])
    feature = lambda row: [(s, p, model.score(s)) for s, p in zip(row['candidates'][:6], row['candidate_scores'][:6], strict=True)]
    dev_features = [feature(r) for r in rows]
    gold = [t for _,t in pairs]
    sweep = {w: hits(dev_features, gold, w) for w in (0., .025, .05, .1, .2, .4)}
    weight = max(sweep, key=sweep.get)
    print(json.dumps({'dev_cases':len(gold), 'sweep':sweep,'selected':weight}), flush=True)
    trace = {k:y for _,k,y in (l.split('\t') for l in a.trace.read_text().splitlines() if l.startswith('reading\t'))}
    cases = [l.split('\t') for l in a.references.read_text().splitlines() if l and not l.startswith('#')]
    rows = decode(a.engine.resolve(), a.manifest.resolve(), [dict(id=i,reading=trace[k]) for i,(k,_) in enumerate(cases)])
    if not 0 < a.daily_count < len(cases):
        p.error('--daily-count must split references into two nonempty groups')
    for label, start, end in [('daily',0,a.daily_count),('long',a.daily_count,len(cases))]:
        feats, ms = [], []
        for row in rows[start:end]:
            now = perf_counter(); feats.append(feature(row)); ms.append((perf_counter()-now)*1000)
        targets = [set(t.split('|')) for _,t in cases[start:end]]
        print(json.dumps({'suite':label,'cases':len(targets),'baseline':hits(feats,targets,0),
                          'reranked':hits(feats,targets,weight),'ranking_p95_ms':sorted(ms)[math.ceil(.95*len(ms))-1]}), flush=True)


if __name__ == '__main__':
    main()
