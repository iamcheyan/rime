#!/usr/bin/env python3
"""Rerank paired sandbox candidate reports with Zenz, offline only."""
import argparse
import json
import math
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('scorer', 'model', 'baseline', 'alternate', 'trace'):
        parser.add_argument(name, type=Path)
    a = parser.parse_args()
    trace = {}
    for line in a.trace.read_text(encoding='utf-8').splitlines():
        if line.startswith('reading\t'):
            _, key, reading = line.split('\t', 2)
            if trace.setdefault(key, reading) != reading:
                parser.error(f'inconsistent reading: {key}')
    kata = str.maketrans({cp: cp + 96 for cp in range(0x3041, 0x3097)})
    base, other = [json.loads(p.read_text(encoding='utf-8'))['rows'] for p in (a.baseline, a.alternate)]
    requests = []
    for x, y in zip(base, other, strict=True):
        for key in ('index', 'keys', 'expected'):
            if x[key] != y[key]:
                parser.error('reports are not paired')
        # Stop at partial or non-Japanese fallback candidates instead of scoring fragments.
        # For these reports the first candidate is always a whole model result.
        c = list(dict.fromkeys([x['candidates'][0], y['candidates'][0]]))
        reading = trace[x['keys']].translate(kata)
        requests.append((x['index'].split(':')[0], reading, c, set(x['expected'])))
    if not requests:
        parser.error('empty reports')
    # Agreements do not need rescoring.
    changed = [r for r in requests if len(r[2]) == 2]
    lines = []
    for _, reading, candidates, _ in changed:
        values = [reading, *candidates]
        if any(not s or any(ord(ch) < 32 for ch in s) for s in values):
            parser.error('unsafe control character in scoring input')
        quote = lambda s: json.dumps(s, ensure_ascii=False)
        lines.append(f'{quote(reading)} {len(candidates)} ' + ' '.join(map(quote, candidates)))
    result = subprocess.run([a.scorer.resolve(), a.model.resolve()], input='\n'.join(lines) + '\n',
                            encoding='utf-8', capture_output=True, check=True, timeout=120)
    ready, *rows = result.stdout.splitlines()
    if ready != 'ready' or len(rows) != len(changed):
        raise RuntimeError('unexpected scorer response')
    scored = iter(rows)
    totals, timings = {}, {}
    for group, _, candidates, gold in requests:
        stats = totals.setdefault(group, dict(cases=0, baseline=0, reranked=0, gained=0, lost=0, disagreements=0))
        before = candidates[0] in gold
        winner = candidates[0]
        if len(candidates) == 2:
            ms, s1, s2 = map(float, next(scored).split('\t'))
            if not all(map(math.isfinite, (ms, s1, s2))):
                raise RuntimeError('non-finite timing or score')
            timings.setdefault(group, []).append(ms)
            stats['disagreements'] += 1
            winner = candidates[int(s2 > s1)]
        after = winner in gold
        stats['cases'] += 1
        stats['baseline'] += before
        stats['reranked'] += after
        stats['gained'] += after and not before
        stats['lost'] += before and not after
    for group, stats in totals.items():
        ms = sorted(timings.get(group, []))
        stats['scoring_p95_ms_on_disagreements'] = round(ms[math.ceil(.95 * len(ms)) - 1], 3) if ms else None
    print(json.dumps(totals))


if __name__ == '__main__':
    main()
