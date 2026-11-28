#!/usr/bin/env python3
"""Rerank paired sandbox candidate reports with Zenz, offline only."""
import argparse
import json
import math
from pathlib import Path
import subprocess

from fusion_probe import decode


def candidate_pool(base, alternate, depth, disagreement_only):
    if not base or not alternate:
        raise ValueError('both decoders must provide a first candidate')
    if disagreement_only and base[0] == alternate[0]:
        return base[:1]
    return list(dict.fromkeys(base[:depth] + alternate[:depth]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('scorer', 'model', 'baseline', 'alternate', 'trace'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--depth', type=int, choices=(1, 2, 4), default=1,
                        help='per-engine candidate depth; >1 requires whole-reading engine-only reports')
    parser.add_argument('--engine', type=Path, help='generate whole-reading candidates using Setsuna')
    parser.add_argument('--manifests', nargs=2, type=Path, metavar=('BASE', 'ALT'),
                        help='manifests for --engine; positional reports supply keys and references')
    parser.add_argument('--disagreement-only', action='store_true',
                        help='rerank the expanded pool only when the two first choices differ')
    a = parser.parse_args()
    if bool(a.engine) != bool(a.manifests):
        parser.error('--engine and --manifests must be supplied together')
    trace = {}
    for line in a.trace.read_text(encoding='utf-8').splitlines():
        if line.startswith('reading\t'):
            _, key, reading = line.split('\t', 2)
            if trace.setdefault(key, reading) != reading:
                parser.error(f'inconsistent reading: {key}')
    kata = str.maketrans({cp: cp + 96 for cp in range(0x3041, 0x3097)})
    base, other = [json.loads(p.read_text(encoding='utf-8'))['rows'] for p in (a.baseline, a.alternate)]
    for x, y in zip(base, other, strict=True):
        for key in ('index', 'keys', 'expected'):
            if x[key] != y[key]:
                parser.error('reports are not paired')
    if not base:
        parser.error('empty reports')
    if a.engine:
        readings = [dict(id=i, reading=trace[x['keys']]) for i, x in enumerate(base)]
        for report, manifest in zip((base, other), a.manifests, strict=True):
            for x, generated in zip(report, decode(a.engine.resolve(), manifest.resolve(), readings), strict=True):
                x.update(engine_only=True, candidates=generated['candidates'])
    requests = []
    for x, y in zip(base, other, strict=True):
        if a.depth > 1 and not (x.get('engine_only') is True and y.get('engine_only') is True):
            parser.error('expanded pools require engine-only reports, not mixed Rime fallback candidates')
        c = candidate_pool(x['candidates'], y['candidates'], a.depth, a.disagreement_only)
        reading = trace[x['keys']].translate(kata)
        requests.append((x['index'].split(':')[0], reading, c, set(x['expected'])))
    changed = [r for r in requests if len(r[2]) > 1]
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
        stats = totals.setdefault(group, dict(cases=0, baseline=0, reranked=0, gained=0, lost=0, scored_cases=0))
        before = candidates[0] in gold
        winner = candidates[0]
        if len(candidates) > 1:
            ms, *scores = map(float, next(scored).split('\t'))
            if len(scores) != len(candidates) or not all(map(math.isfinite, [ms, *scores])):
                raise RuntimeError('missing or non-finite timing or score')
            timings.setdefault(group, []).append(ms)
            stats['scored_cases'] += 1
            winner = candidates[max(range(len(scores)), key=scores.__getitem__)]
        after = winner in gold
        stats['covered'] = stats.get('covered', 0) + bool(gold.intersection(candidates))
        stats['cases'] += 1
        stats['baseline'] += before
        stats['reranked'] += after
        stats['gained'] += after and not before
        stats['lost'] += before and not after
    for group, stats in totals.items():
        ms = sorted(timings.get(group, []))
        stats['scoring_p95_ms_on_scored_cases'] = round(ms[math.ceil(.95 * len(ms)) - 1], 3) if ms else None
    print(json.dumps(totals))


if __name__ == '__main__':
    main()
