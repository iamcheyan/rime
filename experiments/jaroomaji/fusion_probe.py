#!/usr/bin/env python3
"""Measure two local Setsuna models and fixed rank fusion, outside Rime."""
import argparse
import json
import math
from pathlib import Path
import subprocess
import tempfile

from ajimee import PUNCT, romaji


def decode(engine, manifest, requests):
    with tempfile.TemporaryDirectory(prefix='jp-fusion-') as work:
        run = subprocess.run([engine, 'daemon', '--manifest', manifest], cwd=work,
                             input=''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in requests),
                             text=True, encoding='utf-8', capture_output=True, check=True, timeout=120)
    ready, *rows = map(json.loads, run.stdout.splitlines())
    if not ready.get('ready'):
        raise ValueError('engine not ready')
    for request, row in zip(requests, rows, strict=True):
        if request['id'] != row['id'] or not row['candidates']:
            raise ValueError(f'invalid response for {request["id"]}')
    return rows


def fuse(fast, slow, fast_weight):
    combined = {}
    for candidates, weight in ((fast, fast_weight), (slow, 1 - fast_weight)):
        for rank, text in enumerate(dict.fromkeys(candidates), start=1):
            combined[text] = combined.get(text, 0.0) + weight / rank
    return sorted(combined, key=combined.get, reverse=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('engine', 'fast', 'slow', 'dataset'):
        p.add_argument(name, type=Path)
    p.add_argument('--context', action='store_true', help='also supply reference left context on the context split')
    p.add_argument('--context-rows', action='store_true', help='select the split with reference left context')
    p.add_argument('--include-report', type=Path, help='optional local-only row-level report')
    args = p.parse_args()
    if args.context and not args.context_rows:
        p.error('--context requires --context-rows')
    requests, targets = [], []
    convert = str.maketrans({cp: cp - 96 for cp in range(0x30A1, 0x30F7)})
    for row in json.loads(args.dataset.read_text(encoding='utf-8')):
        if bool(row['context_text']) != args.context_rows:
            continue
        kana = PUNCT.sub('', row['input'])
        try:
            romaji(kana)
        except KeyError:
            continue
        requests.append({'id': len(requests), 'reading': kana.translate(convert),
                         'context': row['context_text'] if args.context else ''})
        targets.append({PUNCT.sub('', s) for s in row['expected_output']})
    if not requests:
        p.error('no eligible requests')
    results = [decode(args.engine.resolve(), path.resolve(), requests) for path in (args.fast, args.slow)]
    cutoffs = (1, 6, 20)
    hits = {name: [0] * len(cutoffs) for name in ('fast', 'slow', 'fusion-60', 'fusion-50', 'fusion-40', 'union-oracle')}
    rows = []
    for target, fast, slow in zip(targets, *results, strict=True):
        a, b = ([PUNCT.sub('', s) for s in r['candidates']] for r in (fast, slow))
        rankings = {'fast': a, 'slow': b, **{f'fusion-{w}': fuse(a, b, w / 100) for w in (60, 50, 40)}}
        for name, ranking in rankings.items():
            for i, cutoff in enumerate(cutoffs):
                hits[name][i] += bool(target.intersection(ranking[:cutoff]))
        for i, cutoff in enumerate(cutoffs):
            hits['union-oracle'][i] += bool(target.intersection(a[:cutoff] + b[:cutoff]))
        rows.append({'id': fast['id'], 'hits': {n: bool(target.intersection(q[:1])) for n, q in rankings.items()}})
    times = [sorted(r['engine_ms'] for r in group)[math.ceil(len(group) * .95) - 1] for group in results]
    summary = {'cases': len(requests), 'top1_top6_top20': hits, 'engine_p95_ms_fast_slow': times}
    print(json.dumps(summary))
    if args.include_report:
        with args.include_report.open('x', encoding='utf-8') as report:
            json.dump({'summary': summary, 'rows': rows}, report, indent=2)


if __name__ == '__main__':
    main()
