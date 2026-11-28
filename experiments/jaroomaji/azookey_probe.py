#!/usr/bin/env python3
"""Prepare paired azooKey evaluations or check results, without changing reference answers."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path

from freeze_acceptance import compile_rows, load_extra

HERE = Path(__file__).resolve().parent


def export(path):
    rows = [json.loads(line) for line in (HERE / 'acceptance-draft.jsonl').read_text().splitlines()]
    rows.extend(load_extra(HERE / 'acceptance-daily-extra.tsv'))
    rows.extend(load_extra(HERE / 'acceptance-long.tsv', 1, 'long'))
    compile_rows(rows)
    result = [dict(query=row['kana'], answer=row['answers'], tag=[row['group']]) for row in rows]
    with path.open('x', encoding='utf-8') as out:
        json.dump(result, out, ensure_ascii=False, indent=2)


def summarize(source, result):
    expected = json.loads(source.read_text(encoding='utf-8'))
    output = json.loads(result.read_text(encoding='utf-8'))
    groups = {}
    for reference, item in zip(expected, output['items'], strict=True):
        if reference['query'] != item['query'] or reference['answer'] != item['answers']:
            raise ValueError('inputs or references do not match')
        counts = groups.setdefault(reference['tag'][0], Counter())
        texts = [candidate['text'] for candidate in item['outputs']]
        answers = set(reference['answer'])
        counts['cases'] += 1
        counts['top1'] += bool(texts and texts[0] in answers)
        counts['top6'] += bool(answers.intersection(texts[:6]))
    return dict(groups=groups, total_conversion_seconds=output['execution_time'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    command = parser.add_subparsers(dest='command', required=True)
    command.add_parser('export').add_argument('output', type=Path)
    compare = command.add_parser('score')
    compare.add_argument('source', type=Path)
    compare.add_argument('result', type=Path)
    compare.add_argument('--baseline', type=Path, help='paired prior azooKey evaluation for gains/losses')
    compare.add_argument('--timing-log', type=Path,
                         help='case-ms instrumentation from the isolated Evaluate command')
    compare.add_argument('--incremental-log', type=Path, help='one incremental-ms line per input kana')
    args = parser.parse_args()
    if args.command == 'export':
        export(args.output)
    else:
        result = summarize(args.source, args.result)
        if args.baseline:
            summarize(args.source, args.baseline)  # Validate matching queries and references first.
            src = json.loads(args.source.read_text(encoding='utf-8'))
            old, new = [json.loads(p.read_text(encoding='utf-8'))['items'] for p in (args.baseline, args.result)]
            changes = {}
            for reference, a, b in zip(src, old, new, strict=True):
                group = reference['tag'][0]
                counts = changes.setdefault(group, Counter())
                before = bool(a['outputs']) and a['outputs'][0]['text'] in reference['answer']
                after = bool(b['outputs']) and b['outputs'][0]['text'] in reference['answer']
                counts['gained'] += after and not before
                counts['lost'] += before and not after
                counts['changed'] += [r['text'] for r in a['outputs'][:1]] != [r['text'] for r in b['outputs'][:1]]
            result['baseline_changes'] = changes
        if args.timing_log:
            times = [float(line.split('\t')[1]) for line in args.timing_log.read_text().splitlines()
                     if line.startswith('case-ms\t')]
            source = json.loads(args.source.read_text(encoding='utf-8'))
            if len(times) != len(source) or not all(math.isfinite(t) and t >= 0 for t in times):
                raise ValueError('timing rows do not match the evaluation input')
            grouped = {}
            for row, ms in zip(source, times, strict=True):
                grouped.setdefault(row['tag'][0], []).append(ms)
            result['whole_conversion_p95_ms'] = {
                group: sorted(ms)[math.ceil(.95 * len(ms)) - 1] for group, ms in grouped.items()}
        if args.incremental_log:
            times = [float(line.split('\t')[1]) for line in args.incremental_log.read_text().splitlines()
                     if line.startswith('incremental-ms\t')]
            source = json.loads(args.source.read_text(encoding='utf-8'))
            if len(times) != sum(len(r['query']) for r in source) or not all(math.isfinite(t) and t >= 0 for t in times):
                raise ValueError('incremental timing rows do not match input kana')
            grouped = {}
            offset = 0
            for row in source:
                n = len(row['query'])
                grouped.setdefault(row['tag'][0], []).extend(times[offset:offset+n])
                offset += n
            result['incremental_kana_p95_ms'] = {g: sorted(ms)[math.ceil(.95*len(ms))-1] for g, ms in grouped.items()}
            result['first_kana_ms'] = times[0]
        print(json.dumps(result))


if __name__ == '__main__':
    main()
