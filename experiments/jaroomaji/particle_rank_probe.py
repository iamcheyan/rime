#!/usr/bin/env python3
"""Test noun–case particle–verb evidence on existing offline candidates."""
import argparse
import bz2
from collections import Counter
import hashlib
import json
import math
from pathlib import Path

from large_ngram_probe import SOURCE_SHA
from ngram_probe import clean
from score_fusion_probe import distribution


def frames(tokens):
    """Conservative surface heuristic, not a dependency parse."""
    noun = particle = None
    for lemma, pos, detail in tokens:
        if pos == '名詞':
            noun, particle = lemma, None
        elif pos == '助詞' and detail == '格助詞' and noun and lemma in ('を', 'に', 'で', 'が'):
            particle = lemma
        elif pos == '動詞' and detail == '一般':
            if noun and particle:
                yield noun, particle, lemma
            noun = particle = None
        else:
            noun = particle = None


def select(pool, mass, signatures, counts):
    head = pool[0]
    best, winner = 0., head
    original = signatures[head]
    for text in pool[1:]:
        candidate = signatures[text]
        if len(original) != len(candidate) or mass[text] <= 0:
            continue
        changes = [(a, b) for a, b in zip(original, candidate, strict=True) if a != b]
        if len(changes) != 1:
            continue
        old, new = changes[0]
        # Change exactly one argument/verb, not the case relation or both words.
        if old[1] != new[1] or (old[0] != new[0] and old[2] != new[2]):
            continue
        n, m = counts[old], counts[new]
        if n + m < 8:
            continue
        value = math.log(mass[text] / mass[head]) + .5 * math.log((m + 2) / (n + 2))
        if value > best:
            best, winner = value, text
    return winner


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('corpus', type=Path)
    p.add_argument('v3', type=Path)
    a = p.parse_args()
    from sudachipy import dictionary
    tok = dictionary.Dictionary(dict='core').create()

    def extract(text):
        return tuple(frames((m.normalized_form(), *m.part_of_speech()[:2]) for m in tok.tokenize(text)))

    refs = [json.loads(l) for l in (a.v3 / 'source.jsonl').read_text().splitlines()]
    models = [json.loads((a.v3 / f'offline-{m}.json').read_text()) for m in ('diphylleia', 'cymbidium')]
    rows, signatures = [], {}
    excluded = {clean(t) for ref in refs for t in ref['answers']}
    for i, (ref, left, right) in enumerate(zip(refs, *models, strict=True)):
        if left['id'] != i or right['id'] != i:
            raise ValueError('decoder row mismatch')
        x, y = distribution(left), distribution(right)
        mass = {t: x.get(t, 0.) + y.get(t, 0.) for t in dict.fromkeys((*x, *y))}
        pool = sorted(mass, key=mass.__getitem__, reverse=True)
        rows.append((ref, pool, mass))
        for text in pool:
            if text not in signatures:
                signatures[text] = extract(text)
                excluded.add(clean(text))
    needed = {f for seq in signatures.values() for f in seq}
    with a.corpus.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != SOURCE_SHA:
            raise ValueError('unexpected corpus snapshot')
    seen, counts = set(), Counter()
    with bz2.open(a.corpus, 'rt', encoding='utf-8') as stream:
        for line in stream:
            _, lang, raw = line.rstrip('\n').split('\t', 2)
            if lang != 'jpn':
                continue
            text = clean(raw)
            if not text or text in seen or text in excluded:
                continue
            seen.add(text)
            counts.update(set(extract(text)) & needed)
    print(json.dumps(dict(corpus_cases=len(seen), queried_frames=len(needed), observed_frames=len(counts))))
    stats = {}
    for ref, pool, mass in rows:
        head, winner = pool[0], select(pool, mass, signatures, counts)
        before, after = head in ref['answers'], winner in ref['answers']
        stats.setdefault(ref['group'], Counter()).update(dict(cases=1, baseline=before, reranked=after,
            changed=head != winner, gained=after and not before, lost=before and not after))
    print(json.dumps(stats))


if __name__ == '__main__':
    main()
