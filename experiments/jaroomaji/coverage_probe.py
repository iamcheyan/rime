#!/usr/bin/env python3
"""Measure candidate coverage and stable rank fusion with optional Rime candidates."""
import argparse
import json
from collections import Counter
from pathlib import Path

from fusion_probe import fuse
from score_fusion_probe import distribution


def ranked(a, b, depth, mode, native=None):
    left, right = a['candidates'][:depth], b['candidates'][:depth]
    if mode == 'union':
        return list(dict.fromkeys(left + right))
    if mode == 'gated':
        return list(dict.fromkeys(left[:1] if left and right and left[0] == right[0] else left + right))
    if mode == 'rank':
        result = fuse(left, right, .5)
    elif mode == 'score':
        pa, pb = distribution(a), distribution(b)
        mass = {text: pa.get(text, 0.) + pb.get(text, 0.) for text in dict.fromkeys((*pa, *pb))}
        result = sorted(mass, key=mass.__getitem__, reverse=True)
    else:
        raise ValueError(mode)
    if native:
        missing = [text for text in native if text not in result]
        result.extend(missing)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('diphylleia', type=Path)
    p.add_argument('cymbidium', type=Path)
    p.add_argument('--rime', type=Path, help='optional same-case Rime report')
    args = p.parse_args()
    source = [json.loads(line) for line in args.source.read_text(encoding='utf-8').splitlines()]
    models = [json.loads(args.source.with_name(f'offline-{name}.json').read_text(encoding='utf-8'))
              for name in ('diphylleia', 'cymbidium')]
    native_rows = json.loads(args.rime.read_text(encoding='utf-8'))['rows'] if args.rime else [None]*len(source)
    if not (len(source) == len(models[0]) == len(models[1]) == len(native_rows)):
        raise ValueError('case counts differ')
    for depth in (1, 2, 4, 6):
        for mode in ('union', 'rank', 'score'):
            totals = {}
            for i, (item, a, b, rime) in enumerate(zip(source, *models, native_rows, strict=True)):
                if a['id'] != i or b['id'] != i:
                    raise ValueError('decoder row mismatch')
                native = rime['candidates'] if rime else None
                candidates = ranked(a, b, depth, mode, native)
                gold = set(item['answers'])
                s = totals.setdefault(item['group'], Counter(cases=0, top1=0, top6=0, top20=0, covered=0,
                    native_covered=0, model_covered=0, native_top1=0, agreed=0))
                s.update(dict(cases=1, top1=bool(candidates and candidates[0] in gold),
                    top6=bool(gold.intersection(candidates[:6])), top20=bool(gold.intersection(candidates[:20])),
                    covered=bool(gold.intersection(candidates)),
                    native_covered=bool(native and gold.intersection(native)),
                    native_top1=bool(native and native[0] in gold),
                    model_covered=bool(gold.intersection(a['candidates'][:depth]+b['candidates'][:depth])),
                    agreed=bool(a['candidates'] and b['candidates'] and a['candidates'][0] == b['candidates'][0])))
            for group, result in totals.items():
                print(json.dumps(dict(depth=depth, mode=mode, group=group, **result)))


if __name__ == '__main__':
    main()
