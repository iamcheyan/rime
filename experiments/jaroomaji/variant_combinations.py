#!/usr/bin/env python3
"""Diagnostic: measure combinations of already-listed spelling alternatives.

Never adds variants from predictions or changes the frozen release gate.
"""
import argparse
from collections import Counter
from difflib import SequenceMatcher
from itertools import product
import json
from pathlib import Path


def expand(answers, limit=256):
    base, *others = answers
    edits = {}
    for answer in others:
        for op, i, j, k, l in SequenceMatcher(None, base, answer, autojunk=False).get_opcodes():
            if op != 'equal':
                edits.setdefault((i, j), {base[i:j]}).add(answer[k:l])
    spans = sorted(edits)
    # A shared boundary with an insertion, or overlapping alternatives, is ambiguous.
    for (i, j), (k, l) in zip(spans, spans[1:]):
        if j > k or (j == k and (i == j or k == l)):
            return set(answers)
    count = 1
    for variants in edits.values():
        count *= len(variants)
        if count > limit:
            return set(answers)
    expanded = set(answers)
    for variants in product(*(sorted(edits[span]) for span in spans)):
        pos, pieces = 0, []
        for (i, j), variant in zip(spans, variants, strict=True):
            pieces.extend((base[pos:i], variant))
            pos = j
        expanded.add(''.join(pieces) + base[pos:])
    return expanded


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', type=Path, help='ajimee.py --include-candidates JSON')
    args = parser.parse_args()
    results = {}
    for row in json.loads(args.report.read_text(encoding='utf-8'))['rows']:
        group = row['index'].split(':', 1)[0]
        totals = results.setdefault(group, Counter())
        expected = set(row['expected'])
        expanded = expand(row['expected'])
        candidates = row['candidates']
        totals['rows'] += 1
        for label, answers in (('exact', expected), ('expanded', expanded)):
            for n in (1, 6, 30):
                totals[f'{label}_top{n}'] += bool(answers.intersection(candidates[:n]))
    print(json.dumps(results))


if __name__ == '__main__':
    main()
