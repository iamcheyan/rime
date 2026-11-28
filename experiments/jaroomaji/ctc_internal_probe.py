#!/usr/bin/env python3
"""Compare beam rank with exact CTC scores on the same model's fixed shortlist."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import re
import subprocess

from fusion_probe import decode
from ngram_probe import DEV_SHA, gsd

HIRA = {cp: cp - 96 for cp in range(0x30a1, 0x30f7)}


def winner(candidates, scores):
    if not candidates or len(candidates) != len(scores):
        raise ValueError('candidate/score count mismatch')
    if any(s is not None and not math.isfinite(s) for s in scores):
        raise ValueError('nonfinite CTC score')
    # An unscorable baseline is not evidence that a rival is better.
    if scores[0] is None:
        return candidates[0]
    return candidates[max(range(len(scores)), key=lambda i: scores[i] if scores[i] is not None else -math.inf)]


def evaluate(scorer, manifest, cases, decoded):
    requests = [dict(id=i, reading=reading, candidates=row['candidates'][:6])
                for i, ((reading, _), row) in enumerate(zip(cases, decoded, strict=True))]
    if any(row['id'] != req['id'] for row, req in zip(decoded, requests, strict=True)):
        raise ValueError('decoder row mismatch')
    active = [req for req in requests if len(req['candidates']) > 1]
    results = {}
    if active:
        response = subprocess.run([scorer, manifest], input=''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in active),
                                  text=True, encoding='utf-8', capture_output=True, check=True, timeout=120)
        ready, *rows = map(json.loads, response.stdout.splitlines())
        if ready.get('ready') is not True:
            raise ValueError('CTC scorer failed to initialize')
        for req, row in zip(active, rows, strict=True):
            if row['id'] != req['id'] or not math.isfinite(row['ms']) or row['ms'] < 0:
                raise ValueError('CTC response mismatch')
            results[req['id']] = row
    stats = Counter(cases=len(cases), scored=len(active))
    for req, (_, gold) in zip(requests, cases, strict=True):
        texts = req['candidates']
        head = texts[0]
        row = results.get(req['id'])
        selected = winner(texts, row['scores']) if row else head
        before, after = head in gold, selected in gold
        stats.update(baseline=before, exact=after, changed=head != selected,
                     gained=after and not before, lost=before and not after,
                     unscorable_head=bool(row and row['scores'][0] is None))
    times = sorted(r['ms'] for r in results.values())
    return dict(stats, score_p95_ms=times[math.ceil(.95 * len(times)) - 1] if times else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('engine', 'scorer', 'manifest', 'dev', 'v3'):
        parser.add_argument(name, type=Path)
    a = parser.parse_args()
    from sudachipy import dictionary
    tok = dictionary.Dictionary(dict='core').create()
    manifest, engine, scorer = a.manifest.resolve(), a.engine.resolve(), a.scorer.resolve()
    dev = []
    for text in gsd(a.dev, DEV_SHA):
        reading = ''.join(m.surface() if re.fullmatch('[ぁ-ゖァ-ヺー]+', m.surface()) else m.reading_form()
                          for m in tok.tokenize(text)).translate(HIRA)
        if re.fullmatch('[ぁ-ゖー]{8,76}', reading):
            dev.append((reading, {text}))
    decoded = decode(engine, manifest, [dict(id=i, reading=y) for i, (y, _) in enumerate(dev)])
    print(json.dumps(dict(suite='gsd_dev', **evaluate(scorer, manifest, dev, decoded))), flush=True)
    source = [json.loads(line) for line in (a.v3 / 'source.jsonl').read_text(encoding='utf-8').splitlines()]
    for group in ('daily', 'long'):
        cases = [(r['kana'].translate(HIRA), set(r['answers'])) for r in source if r['group'] == group]
        decoded = decode(engine, manifest, [dict(id=i, reading=y) for i, (y, _) in enumerate(cases)])
        print(json.dumps(dict(suite=group, **evaluate(scorer, manifest, cases, decoded))), flush=True)


if __name__ == '__main__':
    main()
