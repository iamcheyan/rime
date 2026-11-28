#!/usr/bin/env python3
"""Compare a labeled Rime report with neural lists; no candidate-source inference."""
import argparse
import json
from collections import Counter
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('source', 'rime', 'diphylleia', 'cymbidium'):
        p.add_argument(name, type=Path)
    p.add_argument('--examples', type=Path, required=True)
    p.add_argument('--rime-path-label', required=True,
                   help='explicit provenance label; mixed Rime reports are not pure dictionary reports')
    a = p.parse_args()
    source = [json.loads(line) for line in a.source.read_text(encoding='utf-8').splitlines()]
    rime = json.loads(a.rime.read_text(encoding='utf-8'))['rows']
    models = [json.loads(path.read_text(encoding='utf-8')) for path in (a.diphylleia, a.cymbidium)]
    if not all(len(x) == len(source) for x in (rime, *models)):
        raise ValueError('paired report lengths differ')
    results, examples = {}, []
    for group in ('daily', 'long'):
        rows = [(s, r, f, c) for s, r, f, c in zip(source, rime, *models, strict=True) if s['group'] == group]
        stats = Counter()
        for s, r, f, c in rows:
            gold = set(s['answers'])
            dictionary = r['candidates'][0] if r['candidates'] else None
            flash, cym = f['candidates'], c['candidates']
            union = list(dict.fromkeys(flash + cym))
            stats.update(dict(cases=1, rime_top1=dictionary in gold,
                diphylleia_top1=bool(flash and flash[0] in gold), cymbidium_top1=bool(cym and cym[0] in gold),
                rime_top1_in_flash6=dictionary in flash[:6], rime_top1_in_cym6=dictionary in cym[:6],
                rime_top1_in_model_union=dictionary in union,
                gold_in_rime30=bool(gold.intersection(r['candidates'])),
                gold_in_model_union=bool(gold.intersection(union)),
                dictionary_only_gold=bool(gold.intersection(r['candidates']) and not gold.intersection(union)),
                models_only_gold=bool(gold.intersection(union) and not gold.intersection(r['candidates']))))
            if dictionary != (flash[0] if flash else None):
                fr = next((i + 1 for i, x in enumerate(flash) if x == dictionary), None)
                cr = next((i + 1 for i, x in enumerate(cym) if x == dictionary), None)
                examples.append(dict(group=group, index=s['id'], gold=s['answers'], rime=dictionary,
                    rime_hit=dictionary in gold, flash_head=flash[0] if flash else None, flash_rank=fr,
                    cym_head=cym[0] if cym else None, cym_rank=cr, flash_top6=flash[:6], cym_top6=cym[:6]))
        results[group] = dict(stats)
    print(json.dumps(dict(rime_path_label=a.rime_path_label, results=results)))
    with a.examples.open('x', encoding='utf-8') as stream:
        json.dump(examples, stream, ensure_ascii=False, indent=2)
    print(json.dumps(dict(rime_neural_head_disagreements=len(examples), examples_path=str(a.examples))))


if __name__ == '__main__':
    main()
