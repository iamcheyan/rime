#!/usr/bin/env python3
"""Measure independently trained lexical/POS bigram scoring, outside Rime."""
import argparse
import bz2
from collections import Counter
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import re
from time import perf_counter

from fusion_probe import decode
from ngram_probe import DEV_SHA, clean, gsd
from large_ngram_probe import SOURCE_SHA


class WordModel:
    def __init__(self, tokenizer, skip_window=0):
        self.tokenizer = tokenizer
        self.skip_window = skip_window
        self.skip_pair, self.skip_ctx, self.content_one = Counter(), Counter(), Counter()
        self.content_count = 0
        self.one, self.two, self.ctx = Counter(), Counter(), Counter()
        self.pos_one, self.pos_two, self.pos_ctx = Counter(), Counter(), Counter()
        self.word_count = self.pos_count = 0

    def tokens(self, text):
        # Exact normalized lexeme, not pronunciation: never merge semantic homophones.
        return [(m.normalized_form(), tuple(m.part_of_speech()[:4])) for m in self.tokenizer.tokenize(text)]

    def add(self, text):
        self.score.cache_clear()
        words = self.tokens(text)
        if self.skip_window:
            content = [word for word, pos in words if pos[0] in ('名詞', '動詞', '形容詞')]
            for i, word in enumerate(content):
                self.content_one[word] += 1
                self.content_count += 1
                for other in content[max(0, i-self.skip_window):i]:
                    self.skip_pair[other, word] += 1
                    self.skip_ctx[other] += 1
        prev, previous_pos = '<BOS>', ('<BOS>',)
        for word, pos in words + [('<EOS>', ('<EOS>',))]:
            self.word_count += 1
            self.pos_count += 1
            self.one[word] += 1
            self.two[prev, word] += 1
            self.ctx[prev] += 1
            self.pos_one[pos] += 1
            self.pos_two[previous_pos, pos] += 1
            self.pos_ctx[previous_pos] += 1
            prev, previous_pos = word, pos

    @lru_cache(maxsize=8192)
    def score(self, text):
        word_total = pos_total = 0.
        tokens = self.tokens(text)
        if self.skip_window:
            content = [word for word, pos in tokens if pos[0] in ('名詞', '動詞', '形容詞')]
            total, pairs = 0., 0
            for i, word in enumerate(content):
                uni = (self.content_one[word] + .1) / (self.content_count + .1 * (len(self.content_one) + 1))
                for other in content[max(0, i-self.skip_window):i]:
                    pair = (self.skip_pair[other, word] + 5 * uni) / (self.skip_ctx[other] + 5)
                    # Score association beyond the unigram prior, not word rarity twice.
                    total += math.log(pair / uni)
                    pairs += 1
            return total / max(1, pairs), 0.
        prev, previous_pos = '<BOS>', ('<BOS>',)
        for word, pos in tokens + [('<EOS>', ('<EOS>',))]:
            uni = (self.one[word] + .1) / (self.word_count + .1 * (len(self.one) + 1))
            pair = (self.two[prev, word] + 5 * uni) / (self.ctx[prev] + 5)
            p_uni = (self.pos_one[pos] + .1) / (self.pos_count + .1 * (len(self.pos_one) + 1))
            p_pair = (self.pos_two[previous_pos, pos] + 5 * p_uni) / (self.pos_ctx[previous_pos] + 5)
            word_total += math.log(pair)
            pos_total += math.log(p_pair)
            prev, previous_pos = word, pos
        return word_total, pos_total


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('corpus', 'dev', 'engine', 'manifest', 'report', 'trace', 'ajimee', 'excluded'):
        p.add_argument(name, type=Path)
    p.add_argument('--skip-window', choices=(0, 2, 4), type=int, default=0,
                   help='content-word skip association instead of adjacent word/POS features')
    p.add_argument('--train-limit', type=int, default=50000)
    a = p.parse_args()
    if not 1000 <= a.train_limit <= 250000:
        p.error('--train-limit must be 1000–250000')
    from sudachipy import dictionary
    with a.corpus.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != SOURCE_SHA:
            p.error('unexpected corpus snapshot')
    dev = gsd(a.dev, DEV_SHA)
    excluded = set(dev)
    rows = json.loads(a.report.read_text(encoding='utf-8'))['rows']
    for row in rows:
        excluded.update(map(clean, row['expected']))
    for line in a.excluded.read_text(encoding='utf-8').splitlines():
        if line and not line.startswith('#'):
            excluded.update(clean(t) for t in line.split('\t')[-1].split('|'))
    for row in json.loads(a.ajimee.read_text(encoding='utf-8')):
        excluded.update(map(clean, row['expected_output']))
        excluded.add(clean(row['original_text']))
    # Deterministic subset by sentence ID; no evaluation-dependent corpus choice.
    pool = []
    with bz2.open(a.corpus, 'rt', encoding='utf-8') as f:
        for line in f:
            identifier, lang, text = line.rstrip('\n').split('\t', 2)
            text = clean(text)
            if lang == 'jpn' and text not in excluded and 4 <= len(text) <= 160:
                pool.append((hashlib.sha256(('word-model-v1:' + identifier).encode()).digest(), text))
    model = WordModel(dictionary.Dictionary(dict='core').create(), skip_window=a.skip_window)
    start = perf_counter()
    seen = set()
    for _, text in sorted(pool):
        if text in seen:
            continue
        seen.add(text)
        model.add(text)
        if len(seen) == a.train_limit:
            break
    print(json.dumps(dict(training_cases=len(seen), vocab=len(model.one), seconds=perf_counter()-start)), flush=True)
    hira = str.maketrans({cp: cp - 96 for cp in range(0x30a1, 0x30f7)})
    cases = []
    for text in dev:
        reading = ''.join(m.surface() if re.fullmatch('[ぁ-ゖァ-ヺー]+', m.surface()) else m.reading_form()
                          for m in model.tokenizer.tokenize(text)).translate(hira)
        if re.fullmatch('[ぁ-ゖー]{8,76}', reading):
            cases.append((reading, {text}))

    def evaluate(cases):
        neural = decode(a.engine.resolve(), a.manifest.resolve(), [dict(id=i, reading=y) for i, (y, _) in enumerate(cases)])
        features, times = [], []
        for n in neural:
            start = perf_counter()
            features.append([(s, p, *model.score(s)) for s,p in zip(n['candidates'][:6], n['candidate_scores'][:6], strict=True)])
            times.append((perf_counter()-start)*1000)
        return features, sorted(times)[math.ceil(.95*len(times))-1]

    def hits(features, cases, weights):
        w, p = weights
        return sum(max(c, key=lambda row: row[1] + w*row[2] + p*row[3])[0] in gold
                   for c, (_,gold) in zip(features,cases,strict=True))
    features, _ = evaluate(cases)
    weights = (0., .1, .25, .5, 1., 2., 4.) if a.skip_window else (0., .025,.05,.1,.2)
    pos_weights = (0.,) if a.skip_window else (0., .05,.1)
    sweep = {(w,p):hits(features,cases,(w,p)) for w in weights for p in pos_weights}
    best = max(sweep,key=sweep.get)
    print(json.dumps(dict(dev_cases=len(cases), baseline=sweep[0.,0.], best_weights=best, best=sweep[best])),flush=True)
    trace = {k:y for _,k,y in (line.split('\t') for line in a.trace.read_text().splitlines() if line.startswith('reading\t'))}
    for group in dict.fromkeys(r['index'].split(':')[0] for r in rows):
        cases=[(trace[r['keys']],set(r['expected'])) for r in rows if r['index'].startswith(group+':')]
        features,timing=evaluate(cases)
        print(json.dumps(dict(suite=group,cases=len(cases),baseline=hits(features,cases,(0.,0.)),reranked=hits(features,cases,best),score_p95_ms=timing)),flush=True)


if __name__ == '__main__':
    main()
