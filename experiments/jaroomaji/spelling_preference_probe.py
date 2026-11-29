#!/usr/bin/env python3
"""Offline corpus preference among spelling variants already in a model shortlist."""
import argparse
import bz2
from collections import Counter
from functools import cache
import hashlib
import json
import math
from pathlib import Path

from large_ngram_probe import SOURCE_SHA
from ngram_probe import clean


def diff(a, b):
    if a is None or b is None or len(a) != len(b):
        return None
    if any(x[1:] != y[1:] for x, y in zip(a, b, strict=True)):
        return None
    changes = [(x, y) for x, y in zip(a, b, strict=True) if x[0] != y[0]]
    return changes[0] if len(changes) == 1 else None


def select(changes, scores, counts):
    if not scores or scores[0] is None:
        return 0
    winner, best = 0, 0.
    for i, (change, score) in enumerate(zip(changes, scores[1:], strict=True), 1):
        if change is None or score is None:
            continue
        old, new = change
        if counts[new] < 8:
            continue
        value = score - scores[0] + .5 * math.log((counts[new] + 2) / (counts[old] + 2))
        if value > best:
            best, winner = value, i
    return winner


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('corpus', 'source', 'decoded'):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    from sudachipy import dictionary
    tok = dictionary.Dictionary(dict='core').create()

    def token(m):
        return m.surface(), m.normalized_form(), m.reading_form(), m.part_of_speech()

    @cache
    def profile(text):
        words = tok.tokenize(text)
        return tuple(map(token, words)) if words and not any(m.is_oov() for m in words) else None

    refs = [json.loads(line) for line in a.source.read_text(encoding='utf-8').splitlines()]
    decoded = json.loads(a.decoded.read_text(encoding='utf-8'))
    exclude = {clean(t) for r in refs for t in r['answers']}
    cases, targets = [], set()
    for i, (ref, row) in enumerate(zip(refs, decoded, strict=True)):
        c, s = row['candidates'][:6], row['candidate_scores'][:6]
        if row['id'] != i or not c or len(c) != len(s) or any(x is not None and not math.isfinite(x) for x in s):
            raise ValueError(f'invalid decode row {i}')
        changes = [diff(profile(c[0]), profile(t)) for t in c[1:]]
        targets.update(t for pair in changes if pair for t in pair)
        exclude.update(map(clean, c))
        cases.append((ref, c, s, changes))
    with a.corpus.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != SOURCE_SHA:
            raise ValueError('unexpected corpus snapshot')
    surfaces = {t[0] for t in targets}
    counts, seen = Counter(), set()
    with bz2.open(a.corpus, 'rt', encoding='utf-8') as f:
        for line in f:
            _, lang, text = line.rstrip('\n').split('\t', 2)
            text = clean(text)
            if lang != 'jpn' or not text or text in exclude or text in seen:
                continue
            seen.add(text)
            counts.update({token(m) for m in tok.tokenize(text) if m.surface() in surfaces and not m.is_oov()} & targets)
    print(json.dumps(dict(corpus_cases=len(seen), queried_forms=len(targets), observed_forms=len(counts))))
    stats = {}
    for ref, candidates, scores, changes in cases:
        pos = select(changes, scores, counts)
        before, after = candidates[0] in ref['answers'], candidates[pos] in ref['answers']
        stats.setdefault(ref['group'], Counter()).update(cases=1, eligible=any(changes), baseline=before,
            reranked=after, changed=pos != 0, gained=after and not before, lost=before and not after)
    print(json.dumps(stats))


if __name__ == '__main__':
    main()
