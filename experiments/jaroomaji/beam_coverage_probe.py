#!/usr/bin/env python3
"""Measure Setsuna continue_beam candidate coverage and inference cost."""
import argparse
import json
import subprocess
from pathlib import Path


def decode(engine, manifest, requests, beam):
    payload = ''.join(json.dumps({**r, 'continue_beam': beam}, ensure_ascii=False) + '\n' for r in requests)
    proc = subprocess.run([str(engine), 'daemon', '--manifest', str(manifest)], input=payload,
                          text=True, encoding='utf-8', capture_output=True, check=True, timeout=180)
    ready, *lines = map(json.loads, proc.stdout.splitlines())
    if not ready.get('ready') or len(lines) != len(requests):
        raise ValueError('invalid daemon response')
    for req, row in zip(requests, lines, strict=True):
        if row['id'] != req['id'] or not row['candidates']:
            raise ValueError('invalid or empty decoded row')
    return lines


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('engine', 'manifest', 'source'):
        p.add_argument(name, type=Path)
    p.add_argument('--max-beam', choices=(1, 2, 3), type=int, default=3)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    source = [json.loads(line) for line in a.source.read_text(encoding='utf-8').splitlines()]
    hira = {cp: cp - 96 for cp in range(0x30a1, 0x30f7)}
    requests = [dict(id=i, reading=r['kana'].translate(hira), context='') for i, r in enumerate(source)]
    results = {}
    for beam in range(a.max_beam + 1):
        rows = decode(a.engine.resolve(), a.manifest.resolve(), requests, beam)
        results[str(beam)] = rows
        report = {}
        for group in ('daily', 'long'):
            cases = [(s, row) for s, row in zip(source, rows, strict=True) if s['group'] == group]
            report[group] = dict(cases=len(cases), candidates_min=min(len(row['candidates']) for _, row in cases),
                candidates_p50=sorted(len(row['candidates']) for _, row in cases)[len(cases)//2],
                candidates_max=max(len(row['candidates']) for _, row in cases),
                top1=sum(bool(set(s['answers']).intersection(row['candidates'][:1])) for s,row in cases),
                top6=sum(bool(set(s['answers']).intersection(row['candidates'][:6])) for s,row in cases),
                top20=sum(bool(set(s['answers']).intersection(row['candidates'][:20])) for s,row in cases),
                covered=sum(bool(set(s['answers']).intersection(row['candidates'])) for s,row in cases),
                engine_p95_ms=sorted(row['engine_ms'] for _,row in cases)[int(len(cases)*.95)])
        report['beam']=beam
        print(json.dumps(report), flush=True)
    with a.output.open('x', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False)


if __name__ == '__main__':
    main()
