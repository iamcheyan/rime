#!/usr/bin/env python3
"""Compare suffix reconversion with and without the model's own prefix as context."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path

from split_probe import boundaries, run


# Long kana anchors minimize accidental matches inside a kanji reading.
ANCHORS = ('ているので', 'ていたので', 'のために', 'けれども', 'てから', 'したあと',
           'ながら', 'するとき', 'してから', 'するまで', 'ないように', 'ためには')


def anchor_cuts(reading, surface):
    cuts = set()
    for marker in ANCHORS:
        if reading.count(marker) != 1 or surface.count(marker) != 1:
            continue
        cut = reading.index(marker) + len(marker)
        index = surface.index(marker) + len(marker)
        if 8 <= cut <= len(reading) - 8 and index < len(surface):
            cuts.add((cut, index))
    return sorted(cuts, key=lambda pair: (abs(pair[0] * 2 - len(reading)), pair))


def split_requests(requests, rows, *, kana_anchors=False, aligner_rows=None):
    owners, jobs = [], []
    if aligner_rows is None:
        aligner_rows = [None] * len(rows)
    for req, row, aligner in zip(requests, rows, aligner_rows, strict=True):
        if req['id'] != row['id']:
            raise ValueError('whole-reading row mismatch')
        reading = req['reading']
        surface = row['candidates'][0]
        alignment = row['candidate_reading_pos'][0]
        if not alignment and aligner is not None:
            if aligner['id'] != req['id']:
                raise ValueError('alignment row mismatch')
            # Transfer positions only for the identical surface, not an approximate match.
            alignment = next((pos for text, pos in zip(aligner['candidates'],
                aligner['candidate_reading_pos'], strict=True) if text == surface and pos), [])
        cuts = boundaries(reading, surface, alignment)
        if not alignment and kana_anchors:
            cuts = anchor_cuts(reading, surface)
        if cuts:
            cut, index = cuts[0]
            prefix = row['candidates'][0][:index]
            owners.append((req['id'], prefix))
            jobs.append(dict(id=len(jobs), reading=reading[cut:], context=prefix))
    return owners, jobs


def compare(source, whole, owners, suffix):
    variants = {i: [prefix + tail for tail in row['candidates'][:3]]
                for (i, prefix), row in zip(owners, suffix, strict=True)}
    result = Counter()
    for i, (ref, row) in enumerate(zip(source, whole, strict=True)):
        original = row['candidates'][:6]
        added = variants.get(i, [])
        gold = set(ref['answers'])
        before, after = original[0] in gold, (added or original)[0] in gold
        covered = bool(gold.intersection(original))
        result.update(cases=1, split_cases=i in variants, split_baseline_misses=i in variants and not before,
                      baseline_top1=before,
                      split_first_top1=after, gained=after and not before, lost=before and not after,
                      baseline_coverage=covered, combined_coverage=bool(gold.intersection(original + added)),
                      new_coverage=not covered and bool(gold.intersection(added)))
    return dict(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('engine', 'manifest', 'source'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--kana-anchors', action='store_true',
                        help='try unique shared kana anchors if model alignment is unavailable')
    parser.add_argument('--alignment-manifest', type=Path,
                        help='borrow alignment only for an identical surface from this model')
    a = parser.parse_args()
    engine, manifest = a.engine.resolve(), a.manifest.resolve()
    source = [r for line in a.source.read_text(encoding='utf-8').splitlines()
              if (r := json.loads(line))['group'] == 'long']
    hira = {cp: cp - 96 for cp in range(0x30a1, 0x30f7)}
    requests = [dict(id=i, reading=r['kana'].translate(hira)) for i, r in enumerate(source)]
    whole = run(engine, manifest, requests)
    alignment = run(engine, a.alignment_manifest.resolve(), requests) if a.alignment_manifest else None
    owners, jobs = split_requests(requests, whole, kana_anchors=a.kana_anchors, aligner_rows=alignment)
    align_ms = sorted(row['engine_ms'] for row in alignment or [])
    print(json.dumps(dict(rows_with_alignment=sum(bool(r['candidate_reading_pos'][0]) for r in whole),
                          kana_anchors=a.kana_anchors, suffix_requests=len(jobs),
                          extra_aligner_p95_ms=align_ms[math.ceil(len(align_ms) * .95) - 1] if align_ms else None)))
    for use_context in (False, True):
        suffix = run(engine, manifest, jobs if use_context else [dict(j, context='') for j in jobs]) if jobs else []
        result = compare(source, whole, owners, suffix)
        ms = sorted(row['engine_ms'] for row in suffix)
        print(json.dumps(dict(context=use_context, **result,
                              suffix_engine_p95_ms=ms[math.ceil(len(ms)*.95)-1] if ms else None)))


if __name__ == '__main__':
    main()
