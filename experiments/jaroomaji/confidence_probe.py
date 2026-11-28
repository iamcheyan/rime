#!/usr/bin/env python3
"""Offline comparison of margin-gated switching between two kana decoders."""
import argparse
import json
import math
from pathlib import Path

from fusion_probe import decode


def margin(row):
    scores = row['candidate_scores']
    if len(scores) < 2 or scores[0] is None or scores[1] is None:
        return None  # Missing alternatives are not proof of confidence.
    gap = scores[0] - scores[1]
    return gap if math.isfinite(gap) and gap >= 0 else None


def select(base, alternate, minimum):
    gap = margin(alternate)
    if gap is not None and gap >= minimum:
        return alternate['candidates'][0]
    return base['candidates'][0]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('engine', 'baseline', 'alternate', 'fixtures', 'trace'):
        p.add_argument(name, type=Path)
    p.add_argument('--additional-trace', action='append', type=Path, default=[])
    p.add_argument('--regression', nargs='+', type=Path, help='also compare sentence regression suites')
    a = p.parse_args()
    trace = {}
    for path in [a.trace, *a.additional_trace]:
        for line in path.read_text(encoding='utf-8').splitlines():
            if line.startswith('reading\t'):
                _, key, reading = line.split('\t', 2)
                if trace.setdefault(key, reading) != reading:
                    raise ValueError(f'inconsistent reading for {key!r}')
    cases = []
    sources = [(group, a.fixtures / f'{group}.tsv') for group in ('daily', 'long')]
    sources.extend(('regression', path) for path in a.regression or [])
    for group, path in sources:
        for line in path.read_text(encoding='utf-8').splitlines():
            if not line or line.startswith('#'):
                continue
            key, text = line.split('\t')
            cases.append((group, trace[key], set(text.split('|'))))
    requests = [dict(id=i, reading=reading) for i, (_, reading, _) in enumerate(cases)]
    base, other = (decode(a.engine.resolve(), m.resolve(), requests) for m in (a.baseline, a.alternate))
    thresholds = (0., .5, 1., 2., 4., 8.)
    for group in dict.fromkeys(name for name, _, _ in cases):
        subset = [(g, b, f) for (name, _, g), b, f in zip(cases, base, other, strict=True) if name == group]
        result = dict(suite=group, cases=len(subset), baseline=sum(b['candidates'][0] in g for g, b, _ in subset),
                      alternate=sum(f['candidates'][0] in g for g, _, f in subset),
                      oracle=sum(b['candidates'][0] in g or f['candidates'][0] in g for g, b, f in subset))
        # Both decoders must run before the gap is known. This excludes Rime and scheduling.
        sequential = sorted(b['engine_ms'] + f['engine_ms'] for _, b, f in subset)
        result['sequential_engine_p95_ms'] = round(sequential[math.ceil(.95 * len(sequential)) - 1], 3)
        result['gates'] = []
        for minimum in thresholds:
            gained = lost = changes = 0
            for gold, b, f in subset:
                original = b['candidates'][0]
                selected = select(b, f, minimum)
                changes += original != selected
                gained += original not in gold and selected in gold
                lost += original in gold and selected not in gold
            result['gates'].append(dict(minimum=minimum, changed=changes, gained=gained, lost=lost,
                                        top1=result['baseline'] + gained - lost))
        print(json.dumps(result))


if __name__ == '__main__':
    main()
