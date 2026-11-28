#!/usr/bin/env python3
"""Offline contrastive infill scoring: compare only local spelling substitutions."""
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


def frames(base, other):
    if len(base) != len(other):
        return ()
    changes = [i for i, (a, b) in enumerate(zip(base, other, strict=True)) if a != b]
    if not changes:
        return ()
    start, end = changes[0], changes[-1] + 1
    # One local substitution, with shared context on both sides.
    if end - start > 3 or start < 2 or end + 2 > len(base):
        return ()
    return tuple((base[start-w:end+w], other[start-w:end+w]) for w in (2, 1))


def select(a, b, counts):
    pa, pb = distribution(a), distribution(b)
    mass = {text: pa.get(text, 0.) + pb.get(text, 0.) for text in dict.fromkeys((*pa, *pb))}
    head = max(mass, key=mass.__getitem__)
    winner, best = head, 0.
    for text, score in mass.items():
        if not score or text == head:
            continue
        for old, new in frames(head, text):
            n, m = counts[old], counts[new]
            if n + m < 8:
                continue
            # Corpus-match log odds supply modest evidence, not a prior over the whole sentence.
            value = math.log(score / mass[head]) + .5 * math.log((m + 2) / (n + 2))
            if value > best:
                winner, best = text, value
            break
    return head, winner


def count_frames(corpus, needed, excluded):
    with corpus.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != SOURCE_SHA:
            raise ValueError('unexpected corpus snapshot')
    counts, seen = Counter(), set()
    sizes = sorted({len(text) for text in needed})
    with bz2.open(corpus, 'rt', encoding='utf-8') as stream:
        for line in stream:
            _, lang, raw = line.rstrip('\n').split('\t', 2)
            if lang != 'jpn':
                continue
            text = clean(raw)
            if text in excluded or text in seen:
                continue
            seen.add(text)
            for n in sizes:
                for i in range(len(text) - n + 1):
                    gram = text[i:i+n]
                    if gram in needed:
                        counts[gram] += 1
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('corpus', 'source', 'diphylleia', 'cymbidium'):
        parser.add_argument(name, type=Path)
    a = parser.parse_args()
    source = [json.loads(line) for line in a.source.read_text(encoding='utf-8').splitlines()]
    models = [json.loads(p.read_text(encoding='utf-8')) for p in (a.diphylleia, a.cymbidium)]
    rows = list(zip(source, *models, strict=True))
    needed, excluded = set(), set()
    for i, (item, left, right) in enumerate(rows):
        if left['id'] != i or right['id'] != i:
            raise ValueError('decoder row mismatch')
        head, _ = select(left, right, Counter())
        pool = set(left['candidates'][:6]) | set(right['candidates'][:6])
        excluded.update(clean(text) for text in pool | set(item['answers']))
        for text in pool:
            for pair in frames(head, text):
                needed.update(pair)
    counts = count_frames(a.corpus, needed, excluded)
    print(json.dumps(dict(frames=len(needed), observed=len(counts))))
    stats = {}
    for item, left, right in rows:
        head, winner = select(left, right, counts)
        gold = set(item['answers'])
        s = stats.setdefault(item['group'], Counter(cases=0, baseline=0, reranked=0, changed=0, gained=0, lost=0))
        s.update(dict(cases=1, baseline=head in gold, reranked=winner in gold, changed=head != winner,
                      gained=head not in gold and winner in gold, lost=head in gold and winner not in gold))
    print(json.dumps(stats))


if __name__ == '__main__':
    main()
