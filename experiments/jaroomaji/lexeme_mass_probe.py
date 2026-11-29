#!/usr/bin/env python3
"""Sum model mass over conservative lexeme-equivalent candidate spellings."""
import argparse
from functools import lru_cache
import json
import math
from pathlib import Path
import re
from time import perf_counter

from audit_variants import signature
from fusion_probe import decode
from ngram_probe import DEV_SHA, gsd


def select(candidates, scores, identify):
    if len(candidates) != len(scores) or not candidates:
        raise ValueError('candidate/score count mismatch')
    groups = {}
    for i, (text, score) in enumerate(zip(candidates, scores, strict=True)):
        if not math.isfinite(score):
            raise ValueError('non-finite model score')
        key = identify(text)
        key = ('known', key) if key is not None else ('unknown', text)
        group = groups.setdefault(key, {})
        # Duplicate strings are not independent probability mass.
        if text not in group or score > scores[group[text]]:
            group[text] = i
    def mass(indices):
        best = max(scores[i] for i in indices)
        return best + math.log(math.fsum(math.exp(scores[i]-best) for i in indices))
    winner = max(groups.values(), key=lambda g: mass(g.values()))
    return max(winner.values(), key=scores.__getitem__)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('engine', 'manifest', 'dev', 'report', 'trace'):
        parser.add_argument(name, type=Path)
    a = parser.parse_args()
    from sudachipy import dictionary
    tok = dictionary.Dictionary(dict='core').create()
    identify = lru_cache(maxsize=8192)(lambda s: signature(tok, s))
    hira = str.maketrans({cp:cp-96 for cp in range(0x30a1,0x30f7)})
    dev = []
    for text in gsd(a.dev, DEV_SHA):
        reading = ''.join(m.surface() if re.fullmatch('[ぁ-ゖァ-ヺー]+',m.surface()) else m.reading_form()
                          for m in tok.tokenize(text)).translate(hira)
        if re.fullmatch('[ぁ-ゖー]{8,76}',reading): dev.append((reading,{text}))
    def evaluate(cases):
        rows=decode(a.engine.resolve(),a.manifest.resolve(),[dict(id=i,reading=y) for i,(y,_) in enumerate(cases)])
        hits=base=gained=lost=0;ms=[]
        for row,(_,gold) in zip(rows,cases,strict=True):
            start=perf_counter(); pos=select(row['candidates'][:20],row['candidate_scores'][:20],identify);ms.append((perf_counter()-start)*1000)
            before=row['candidates'][0] in gold; after=row['candidates'][pos] in gold
            base+=before;hits+=after;gained+=after and not before;lost+=before and not after
        return dict(cases=len(cases),baseline=base,grouped=hits,gained=gained,lost=lost,
                    grouping_p95_ms=sorted(ms)[math.ceil(.95*len(ms))-1])
    print(json.dumps(dict(suite='independent_dev',**evaluate(dev))),flush=True)
    trace={k:y for _,k,y in (l.split('\t') for l in a.trace.read_text().splitlines() if l.startswith('reading\t'))}
    rows=json.loads(a.report.read_text())['rows']
    for group in dict.fromkeys(r['index'].split(':')[0] for r in rows):
        cases=[(trace[r['keys']],set(r['expected'])) for r in rows if r['index'].startswith(group+':')]
        print(json.dumps(dict(suite=group,**evaluate(cases))),flush=True)


if __name__=='__main__': main()
