#!/usr/bin/env python3
"""Prepare paired azooKey evaluations or check results, without changing reference answers."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path

from freeze_acceptance import compile_rows, load_extra

HERE = Path(__file__).resolve().parent


def export(path, source=None):
    rows = [json.loads(line) for line in (source or HERE / 'acceptance-draft.jsonl').read_text(encoding='utf-8').splitlines()]
    if source is None:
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


def paired_rows(fixtures, exported, models, converters):
    for i, (ref, query, a, b, dictionary, zenz) in enumerate(zip(fixtures, exported, *models, *converters, strict=True)):
        if query != dict(query=ref['kana'], answer=ref['answers'], tag=[ref['group']]):
            raise ValueError(f'export does not match fixture at row {i}')
        if a['id'] != i or b['id'] != i or any(
            row['query'] != query['query'] or row['answers'] != query['answer'] for row in (dictionary, zenz)
        ):
            raise ValueError(f'decoder or converter row mismatch at row {i}')
        yield ref, a, b, dictionary, zenz


def coverage(fixtures, exported, models, converters):
    groups = {}
    for ref, a, b, dictionary, zenz in paired_rows(fixtures, exported, models, converters):
        neural = set(a['candidates'][:6] + b['candidates'][:6])
        plain, ranked = ({x['text'] for x in row['outputs']} for row in (dictionary, zenz))
        gold = set(ref['answers'])
        counts = groups.setdefault(ref['group'], Counter(cases=0))
        counts['cases'] += 1
        for name, pool in dict(neural=neural, dictionary=plain, zenz=ranked,
                               neural_dictionary=neural | plain, neural_zenz=neural | ranked,
                               combined=neural | plain | ranked).items():
            counts[name] += bool(gold & pool)
    return groups


def corroborated_choice(ranking, left, right, plain, zenz):
    head = ranking[0]
    # A Zenz choice may promote an existing candidate, but never introduce one.
    if not zenz or zenz[0] == head or head in plain[:3] or head in zenz:
        return head
    alt = zenz[0]
    if alt in plain[:3] and alt in left[:6] and alt in right[:6]:
        return alt
    return head


def corroboration(fixtures, exported, models, converters):
    from score_fusion_probe import rank

    groups = {}
    for ref, a, b, dictionary, zenz in paired_rows(fixtures, exported, models, converters):
        ranking = rank(a, b)
        plain, ranked = ([x['text'] for x in row['outputs']] for row in (dictionary, zenz))
        head = ranking[0]
        winner = corroborated_choice(ranking, a['candidates'], b['candidates'], plain, ranked)
        before, after = head in ref['answers'], winner in ref['answers']
        groups.setdefault(ref['group'], Counter()).update(
            cases=1, baseline=before, reranked=after, changed=head != winner,
            gained=after and not before, lost=before and not after)
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    command = parser.add_subparsers(dest='command', required=True)
    prepare = command.add_parser('export')
    prepare.add_argument('output', type=Path)
    prepare.add_argument('--source', type=Path, help='optional reviewed JSONL instead of v2')
    for probe in ('coverage', 'corroboration'):
        combined = command.add_parser(probe)
        for name in ('fixtures', 'exported', 'diphylleia', 'cymbidium', 'dictionary', 'zenz'):
            combined.add_argument(name, type=Path)
    compare = command.add_parser('score')
    compare.add_argument('source', type=Path)
    compare.add_argument('result', type=Path)
    compare.add_argument('--baseline', type=Path, help='paired prior azooKey evaluation for gains/losses')
    compare.add_argument('--timing-log', type=Path,
                         help='case-ms instrumentation from the isolated Evaluate command')
    compare.add_argument('--incremental-log', type=Path, help='one incremental-ms line per input kana')
    args = parser.parse_args()
    if args.command == 'export':
        export(args.output, args.source)
    elif args.command in ('coverage', 'corroboration'):
        def read(path):
            return json.loads(path.read_text(encoding='utf-8'))

        fixtures = [json.loads(line) for line in args.fixtures.read_text(encoding='utf-8').splitlines()]
        compile_rows(fixtures)
        models = [read(args.diphylleia), read(args.cymbidium)]
        converters = [read(args.dictionary)['items'], read(args.zenz)['items']]
        evaluate = coverage if args.command == 'coverage' else corroboration
        print(json.dumps(evaluate(fixtures, read(args.exported), models, converters)))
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
