#!/usr/bin/env python3
"""Flag potential spelling variants in diagnostic reports, not in the release gate."""
import argparse
from collections import Counter
from functools import cache
import json
from pathlib import Path

def signature(tokenizer, text):
    """Conservative identity of lexemes, readings, POS and inflection; no kana-only folding."""
    tokens = tokenizer.tokenize(text)
    if not tokens or any(m.is_oov() for m in tokens):
        return None
    return tuple((m.normalized_form(), m.reading_form(), m.part_of_speech()) for m in tokens)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', type=Path, help='JSON generated with --include-candidates')
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    from sudachipy import dictionary
    tokenizer = dictionary.Dictionary(dict='core').create()

    @cache
    def identify(text):
        return signature(tokenizer, text)

    data = json.loads(args.report.read_text(encoding='utf-8'))
    counts = {}
    details = []
    for row in data['rows']:
        group = row['index'].partition(':')[0] if ':' in row['index'] else 'public'
        counts.setdefault(group, Counter())
        candidates = row['candidates']
        if row['top1']:
            label = 'exact'
        else:
            head = identify(candidates[0]) if candidates else None
            if head and any(identify(t) == head for t in row['expected']):
                label = 'potential_variant'
            elif row['top30']:
                label = 'exact_only_lower'
            else:
                label = 'exact_missing'
            details.append({**row, 'audit': label})
        counts[group][label] += 1
    with args.output.open('x', encoding='utf-8') as out:
        json.dump({'counts': counts, 'mismatches': details}, out, ensure_ascii=False, indent=2)
    print(json.dumps(counts))


if __name__ == '__main__':
    main()
