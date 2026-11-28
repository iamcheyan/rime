#!/usr/bin/env python3
"""Select score/length/script calibration on GSD dev, apply unchanged to diagnostics."""
import argparse
import json
import math
from pathlib import Path
import re

from fusion_probe import decode
from ngram_probe import DEV_SHA, gsd


def choose(candidates, scores, alpha, bonus):
    if not candidates or len(candidates) != len(scores):
        raise ValueError('candidate score mismatch')
    if any(not math.isfinite(s) for s in scores):
        raise ValueError('nonfinite score')
    return max(range(len(candidates)), key=lambda i:
               scores[i] / max(1, len(candidates[i])) ** alpha
               + bonus * sum('\u4e00' <= c <= '\u9fff' for c in candidates[i]))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('engine', 'manifest', 'dev', 'report', 'trace'):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    from sudachipy import dictionary
    tok = dictionary.Dictionary(dict='core').create()
    hira = str.maketrans({cp: cp - 96 for cp in range(0x30a1, 0x30f7)})
    dev = []
    for text in gsd(a.dev, DEV_SHA):
        reading = ''.join(t.surface() if re.fullmatch('[ぁ-ゖァ-ヺー]+', t.surface()) else t.reading_form()
                          for t in tok.tokenize(text)).translate(hira)
        if re.fullmatch('[ぁ-ゖー]{8,76}', reading):
            dev.append((reading, {text}))

    def run(cases):
        return decode(a.engine.resolve(), a.manifest.resolve(),
                      [dict(id=i, reading=y) for i, (y, _) in enumerate(cases)])

    def score(rows, cases, params):
        total = changed = gained = lost = 0
        for row, (_, gold) in zip(rows, cases, strict=True):
            c, s = row['candidates'][:6], row['candidate_scores'][:6]
            pos = choose(c, s, *params)
            before, after = c[0] in gold, c[pos] in gold
            total += after
            changed += pos != 0
            gained += after and not before
            lost += before and not after
        return dict(top1=total, changed=changed, gained=gained, lost=lost)

    rows = run(dev)
    best = (0., 0.)
    selected = score(rows, dev, best)
    for alpha in (0., .25, .5, 1.):
        for bonus in (0., -.1, .1, -.25, .25, -.5, .5):
            trial = score(rows, dev, (alpha, bonus))
            if (trial['top1'], -trial['changed']) > (selected['top1'], -selected['changed']):
                best, selected = (alpha, bonus), trial
    print(json.dumps(dict(suite='dev', cases=len(dev), parameters=best, selected=selected)), flush=True)
    trace = {}
    for line in a.trace.read_text(encoding='utf-8').splitlines():
        if line.startswith('reading\t'):
            _, key, reading = line.split('\t', 2)
            if trace.setdefault(key, reading) != reading:
                raise ValueError('inconsistent trace')
    source = json.loads(a.report.read_text(encoding='utf-8'))['rows']
    for group in dict.fromkeys(r['index'].split(':')[0] for r in source):
        cases = [(trace[r['keys']], set(r['expected'])) for r in source if r['index'].startswith(group + ':')]
        rows = run(cases)
        print(json.dumps(dict(suite=group, cases=len(cases), baseline=score(rows, cases, (0.,0.))['top1'],
                              calibrated=score(rows, cases, best))), flush=True)


if __name__ == '__main__':
    main()
