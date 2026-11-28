#!/usr/bin/env python3
"""Check whether dictionary reading agreement safely rejects a neural first choice."""
import argparse
from collections import Counter
import json
from pathlib import Path
from time import perf_counter_ns
import math

from reading_guard_probe import HIRAGANA, KANA


def pronounce(tokens):
    pieces = []
    for token in tokens:
        text = token.surface()
        if not KANA.fullmatch(text):
            if token.is_oov():
                return None
            text = token.reading_form()
            if not KANA.fullmatch(text):
                return None
        pieces.append(text)
    return ''.join(pieces).translate(HIRAGANA) or None


def verdict(typed, readings):
    if not readings or None in readings or len(set(readings)) != 1:
        return 'unknown'
    return 'match' if readings[0] == typed else 'mismatch'


def choose(typed, candidates, readings):
    status = verdict(typed, readings(candidates[0]))
    if status != 'mismatch':
        return 0, status
    return next((i for i, c in enumerate(candidates[1:], 1)
                 if verdict(typed, readings(c)) == 'match'), 0), status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('decoded', type=Path)
    args = parser.parse_args()
    from sudachipy import dictionary, tokenizer
    tok = dictionary.Dictionary(dict='core').create()
    modes = (tokenizer.Tokenizer.SplitMode.A, tokenizer.Tokenizer.SplitMode.C)

    def readings(text):
        return tuple(pronounce(tok.tokenize(text, mode)) for mode in modes)

    source = [json.loads(line) for line in args.source.read_text(encoding='utf-8').splitlines()]
    decoded = json.loads(args.decoded.read_text(encoding='utf-8'))
    totals, timings = {}, {}
    for i, (ref, row) in enumerate(zip(source, decoded, strict=True)):
        candidates = row['candidates'][:6]
        if row['id'] != i or not candidates:
            raise ValueError(f'invalid decode at row {i}')
        typed = ref['kana'].translate(HIRAGANA)
        start = perf_counter_ns()
        pos, status = choose(typed, candidates, readings)
        timings.setdefault(ref['group'], []).append((perf_counter_ns() - start) / 1e6)
        before, after = candidates[0] in ref['answers'], candidates[pos] in ref['answers']
        totals.setdefault(ref['group'], Counter()).update(cases=1, baseline=before, reranked=after,
            changed=pos != 0, gained=after and not before, lost=before and not after,
            unknown_head=status == 'unknown', mismatch_head=status == 'mismatch',
            correct_head_marked_mismatch=before and status == 'mismatch')
    for group, stats in totals.items():
        ms = sorted(timings[group])
        print(json.dumps(dict(group=group, **stats, guard_p95_ms=ms[math.ceil(.95 * len(ms)) - 1])))


if __name__ == '__main__':
    main()
