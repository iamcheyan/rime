#!/usr/bin/env python3
"""Measure candidate recombination after one CTC decode, without suffix inference."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
from time import perf_counter_ns

from split_probe import boundaries, run


def splice(reading, row, depth=6, budget=12):
    if budget <= 0:
        return []
    texts = row['candidates'][:depth]
    alignments = row['candidate_reading_pos'][:depth]
    parts = []
    for text, alignment in zip(texts, alignments, strict=True):
        parts.append({(cut, text[index-2:index]): (text[:index], text[index:])
                      for cut, index in boundaries(reading, text, alignment) if index >= 2})
    seen = set(row['candidates'])
    added = []
    # Prefer pairs involving higher candidates; ties are stable, not gold-driven.
    pairs = sorted((i+j, i, j) for i in range(len(parts)) for j in range(len(parts)) if i != j)
    for _, i, j in pairs:
        for key, (prefix, _) in parts[i].items():
            if key not in parts[j]:
                continue
            text = prefix + parts[j][key][1]
            if text not in seen:
                seen.add(text)
                added.append(text)
                if len(added) == budget:
                    return added
    return added


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('engine', 'manifest', 'source'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    source = [json.loads(line) for line in args.source.read_text(encoding='utf-8').splitlines()]
    hira = {cp: cp - 96 for cp in range(0x30a1, 0x30f7)}
    reqs = [dict(id=i, reading=r['kana'].translate(hira)) for i, r in enumerate(source)]
    rows = run(args.engine.resolve(), args.manifest.resolve(), reqs)
    for group in ('daily', 'long'):
        totals = Counter()
        times = []
        for item, req, row in zip(source, reqs, rows, strict=True):
            if item['group'] != group:
                continue
            gold = set(item['answers'])
            start = perf_counter_ns()
            added = splice(req['reading'], row)
            times.append((perf_counter_ns() - start) / 1e6)
            candidates = row['candidates']
            top6 = bool(gold.intersection(candidates[:6]))
            full = bool(gold.intersection(candidates))
            new = bool(gold.intersection(added))
            totals.update(cases=1, top1=candidates[0] in gold, top6=top6, full=full,
                          rows_with_splices=bool(added), added_count=len(added),
                          top6_plus_splices=top6 or new, full_plus_splices=full or new)
        print(json.dumps(dict(group=group, **totals, splice_p95_ms=sorted(times)[math.ceil(.95*len(times))-1])))


if __name__ == '__main__':
    main()
