#!/usr/bin/env python3
"""Diagnostic upper-bound test with externally annotated reading boundaries."""
import argparse
import json
from pathlib import Path

from ajimee import PUNCT
from fusion_probe import decode

HIRAGANA = {cp: cp - 96 for cp in range(0x30A1, 0x30F7)}


def cases(dataset):
    result = []
    skipped = []
    for row in dataset:
        parts = row['splitted_input_for_limited_input_length']
        if len(parts) < 2:
            continue
        parts = [PUNCT.sub('', part).translate(HIRAGANA) for part in parts]
        reading = PUNCT.sub('', row['input']).translate(HIRAGANA)
        if not all(parts) or ''.join(parts) != reading:
            skipped.append(row['index'])
            continue
        result.append((reading, parts, {PUNCT.sub('', t) for t in row['expected_output']}))
    return result, skipped


def probe(rows, convert):
    whole = convert([dict(id=i, reading=reading) for i, (reading, _, _) in enumerate(rows)])
    baseline = [r['candidates'][0] in gold for (_, _, gold), r in zip(rows, whole, strict=True)]
    result = {'cases': len(rows), 'whole_top1': sum(baseline)}
    for carry in (False, True):
        joined = [''] * len(rows)
        engine_ms = [0.] * len(rows)
        for step in range(max(len(parts) for _, parts, _ in rows)):
            requests = [dict(id=i, reading=parts[step], context=joined[i] if carry else '')
                        for i, (_, parts, _) in enumerate(rows) if len(parts) > step]
            for r in convert(requests):
                joined[r['id']] += r['candidates'][0]
                engine_ms[r['id']] += r['engine_ms']
        hits = [text in gold for text, (_, _, gold) in zip(joined, rows, strict=True)]
        result['split_with_' + ('generated_context' if carry else 'empty_context')] = {
            'top1': sum(hits),
            'gained': sum(not old and new for old, new in zip(baseline, hits, strict=True)),
            'lost': sum(old and not new for old, new in zip(baseline, hits, strict=True)),
            'sequential_engine_p95_ms': round(sorted(engine_ms)[(95 * len(rows) + 99) // 100 - 1], 3),
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('engine', 'manifest', 'dataset'):
        parser.add_argument(name, type=Path)
    a = parser.parse_args()
    rows, skipped = cases(json.loads(a.dataset.read_text(encoding='utf-8')))
    if not rows:
        parser.error('no eligible annotated boundaries')
    result = probe(rows, lambda requests: decode(a.engine.resolve(), a.manifest.resolve(), requests))
    print(json.dumps({**result, 'skipped_mismatched_splits': skipped}))


if __name__ == '__main__':
    main()
