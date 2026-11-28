#!/usr/bin/env python3
"""Prepare paired azooKey evaluations or check results, without changing reference answers."""
import argparse
from collections import Counter
import json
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
    args = parser.parse_args()
    if args.command == 'export':
        export(args.output)
    else:
        print(json.dumps(summarize(args.source, args.result)))


if __name__ == '__main__':
    main()
