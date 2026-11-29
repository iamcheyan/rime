#!/usr/bin/env python3
"""Select a conservative lexicon gate on GSD, then apply it to sandbox reports."""
import argparse
from functools import partial
import json
import math
from pathlib import Path
import re
import subprocess

from fusion_probe import decode
from ngram_probe import DEV_SHA, gsd


def gate(neural, costs, maximum_gap, required_saving):
    scores = neural['candidate_scores'][:6]
    if not scores or costs[0] is None or not math.isfinite(costs[0]):
        return 0
    eligible = [i for i in range(1, len(costs)) if costs[i] is not None and math.isfinite(costs[i])
                and scores[0] - scores[i] <= maximum_gap and costs[0] - costs[i] >= required_saving]
    return min(eligible, key=lambda i: (costs[i], i)) if eligible else 0


def evaluate(engine, manifest, scorer, lexicon, cases):
    requests = [dict(id=i, reading=kana) for i, (kana, _) in enumerate(cases)]
    neural = decode(engine, manifest, requests)
    process = subprocess.run([scorer, lexicon],
                             input=''.join(json.dumps({**r, 'candidates': n['candidates'][:6]}, ensure_ascii=False) + '\n'
                                           for r, n in zip(requests, neural, strict=True)),
                             text=True, encoding='utf-8', capture_output=True, check=True, timeout=60)
    ready, *rows = map(json.loads, process.stdout.splitlines())
    if not ready.get('ready'):
        raise RuntimeError('lexicon startup failed')
    for r, n, l in zip(requests, neural, rows, strict=True):
        if r['id'] != l['id'] or len(l['costs']) != len(n['candidates'][:6]):
            raise RuntimeError('inconsistent lexicon response')
    return neural, rows


def score(cases, neural, lexical, gap, saving):
    hits = gains = losses = changes = 0
    for (_, gold), n, l in zip(cases, neural, lexical, strict=True):
        pos = gate(n, l['costs'], gap, saving)
        before, after = n['candidates'][0] in gold, n['candidates'][pos] in gold
        hits += after
        gains += after and not before
        losses += before and not after
        changes += pos != 0
    return dict(top1=hits, gained=gains, lost=losses, changes=changes)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('engine', 'manifest', 'scorer', 'lexicon', 'dev', 'report', 'trace'):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    from sudachipy import dictionary
    tokenizer = dictionary.Dictionary(dict='core').create()
    hira = str.maketrans({cp: cp - 96 for cp in range(0x30A1, 0x30F7)})
    dev = []
    for text in gsd(a.dev, DEV_SHA):
        reading = ''.join(m.surface() if re.fullmatch('[ぁ-ゖァ-ヺー]+', m.surface()) else m.reading_form()
                          for m in tokenizer.tokenize(text)).translate(hira)
        if re.fullmatch('[ぁ-ゖー]{8,76}', reading):
            dev.append((reading, {text}))
    run = partial(evaluate, a.engine.resolve(), a.manifest.resolve(), a.scorer.resolve(), a.lexicon.resolve())
    neural, costs = run(dev)
    best = (0., math.inf)
    result = score(dev, neural, costs, *best)
    for gap in (.1, .25, .5, 1.):
        for saving in (2., 4., 8., 16.):
            next_ = score(dev, neural, costs, gap, saving)
            # Prefer no changes on ties; do not use the later report to choose thresholds.
            if (next_['top1'], -next_['changes']) > (result['top1'], -result['changes']):
                best, result = (gap, saving), next_
    print(json.dumps(dict(dev_cases=len(dev), baseline=score(dev, neural, costs, 0, math.inf)['top1'],
                          selected_gap=best[0], selected_saving=best[1] if math.isfinite(best[1]) else None,
                          selected=result)))
    trace = {k:y for _, k, y in (line.split('\t') for line in a.trace.read_text().splitlines()
                                if line.startswith('reading\t'))}
    rows = json.loads(a.report.read_text(encoding='utf-8'))['rows']
    for group in dict.fromkeys(r['index'].split(':')[0] for r in rows):
        cases = [(trace[r['keys']], set(r['expected'])) for r in rows if r['index'].startswith(group + ':')]
        neural, costs = run(cases)
        ms = sorted(r['ms'] for r in costs)
        print(json.dumps(dict(suite=group, cases=len(cases), baseline=score(cases, neural, costs, 0, math.inf)['top1'],
                              **score(cases, neural, costs, *best), lexicon_p95_ms=ms[math.ceil(.95*len(ms))-1])))


if __name__ == '__main__':
    main()
