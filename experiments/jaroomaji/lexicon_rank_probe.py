#!/usr/bin/env python3
"""Offline diagnostic weight sweep; input reports are not release evaluation."""
import argparse
import json
import math
from pathlib import Path
import subprocess

from fusion_probe import decode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('engine', 'manifest', 'scorer', 'lexicon', 'report', 'trace'):
        parser.add_argument(name, type=Path)
    a = parser.parse_args()
    trace = {}
    for line in a.trace.read_text(encoding='utf-8').splitlines():
        if line.startswith('reading\t'):
            _, key, reading = line.split('\t', 2)
            if trace.setdefault(key, reading) != reading:
                raise ValueError(f'inconsistent reading: {key!r}')
    source = json.loads(a.report.read_text(encoding='utf-8'))['rows']
    requests = [dict(id=i, reading=trace[r['keys']]) for i, r in enumerate(source)]
    if not requests:
        parser.error('empty reports')
    model = decode(a.engine.resolve(), a.manifest.resolve(), requests)
    payload = [{**req, 'candidates': row['candidates'][:6]} for req, row in zip(requests, model, strict=True)]
    process = subprocess.run([a.scorer.resolve(), a.lexicon.resolve()],
                             input=''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in payload),
                             text=True, encoding='utf-8', capture_output=True, check=True, timeout=45)
    ready, *lex = map(json.loads, process.stdout.splitlines())
    if not ready.get('ready'):
        raise RuntimeError('lexicon scorer failed to start')
    for req, row in zip(payload, lex, strict=True):
        if req['id'] != row['id'] or len(req['candidates']) != len(row['costs']):
            raise RuntimeError('mismatched lexicon response')
    for group in dict.fromkeys(row['index'].split(':')[0] for row in source):
        rows = [(s, n, cost) for s, n, cost in zip(source, model, lex, strict=True)
                if s['index'].startswith(group + ':')]
        ms = sorted(row['ms'] for _, _, row in rows)
        summary = dict(suite=group, cases=len(rows), lexicon_p95_ms=ms[math.ceil(.95 * len(ms)) - 1], sweep=[])
        for weight in (0., .05, .1, .2, .4, .8):
            hits = gained = lost = 0
            for row, neural, lexicon in rows:
                c, scores = neural['candidates'][:6], neural['candidate_scores'][:6]
                costs = lexicon['costs']
                winner = 0 if weight == 0 else max(range(len(c)), key=lambda i: scores[i] - weight * (costs[i] if costs[i] is not None else 100))
                before, after = c[0] in row['expected'], c[winner] in row['expected']
                hits += after
                gained += after and not before
                lost += before and not after
            summary['sweep'].append(dict(weight=weight, top1=hits, gained=gained, lost=lost))
        print(json.dumps(summary))


if __name__ == '__main__':
    main()
