#!/usr/bin/env python3
"""Diagnostic only: can matching the typed reading reject a bad first candidate?"""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import re
import time

from sudachipy import dictionary
from ajimee import PUNCT

HIRAGANA = {cp: cp - 96 for cp in range(0x30A1, 0x30F7)}
KANA = re.compile(r'[ぁ-ゖァ-ヺー]+')


def reading(tokenizer, text):
    pieces = []
    for token in tokenizer.tokenize(PUNCT.sub('', text)):
        surface = token.surface()
        if KANA.fullmatch(surface):
            pieces.append(surface)
        elif not token.is_oov() and KANA.fullmatch(token.reading_form()):
            pieces.append(token.reading_form())
        else:
            return None
    return ''.join(pieces).translate(HIRAGANA) or None


def guard(candidates, typed, pronounce):
    """Promote an exact-reading alternative only if the first is analyzably wrong."""
    if not candidates or not typed:
        return 0
    first = pronounce(candidates[0])
    if first is None or first == typed:
        return 0
    return next((i for i, s in enumerate(candidates[1:], 1) if pronounce(s) == typed), 0)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('report', type=Path, help='ajimee.py --include-candidates report')
    p.add_argument('trace', type=Path, help='sandbox reading<TAB>keys<TAB>reading log')
    a = p.parse_args()
    traces = {}
    for line in a.trace.read_text(encoding='utf-8').splitlines():
        if line.startswith('reading\t'):
            _, keys, yomi = line.split('\t', 2)
            if traces.setdefault(keys, yomi) != yomi:
                raise ValueError(f'inconsistent reading for {keys!r}')
    tokenizer = dictionary.Dictionary(dict='core').create()
    stats, timings = {}, {}
    for row in json.loads(a.report.read_text(encoding='utf-8'))['rows']:
        group = row['index'].split(':', 1)[0]
        totals = stats.setdefault(group, Counter())
        expected = set(row['expected'])
        typed = traces[row['keys']]
        candidates = row['candidates'][:6]
        # ASCII, emojis, and other non-Japanese candidates must not count as a
        # reading mismatch. Preserve them as-is for this conservative probe.
        start = time.perf_counter_ns()
        pos = guard(candidates, typed, lambda s: reading(tokenizer, s))
        timings.setdefault(group, []).append((time.perf_counter_ns() - start) / 1e6)
        before = bool(candidates and candidates[0] in expected)
        after = bool(candidates and candidates[pos] in expected)
        totals.update(rows=1, baseline=int(before), guarded=int(after), changed=int(pos != 0),
                      gained=int(after and not before), lost=int(before and not after))
    for group, stats_ in stats.items():
        sample = sorted(timings[group])
        print(json.dumps({'suite': group, **stats_, 'guard_p95_ms': sample[math.ceil(.95 * len(sample)) - 1]}))


if __name__ == '__main__':
    main()
