#!/usr/bin/env python3
"""Classify frozen-report misses without changing references or candidates."""
import argparse,json
from collections import Counter
from pathlib import Path
from sudachipy import dictionary

def sig(tok,text):
    ms=tok.tokenize(text)
    if not ms or any(m.is_oov() for m in ms): return None
    return tuple((m.normalized_form(),m.reading_form(),m.part_of_speech()[:4]) for m in ms)

def main():
    p=argparse.ArgumentParser();p.add_argument('report',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    tok=dictionary.Dictionary(dict='core').create(); data=json.loads(a.report.read_text()); out=Counter(); rows=[]
    for r in data['rows']:
        if r['top1']: continue
        expected=set(r['expected']); head=r['candidates'][0] if r['candidates'] else ''
        label='missing'
        if expected.intersection(r['candidates'][:30]):
            if sig(tok,head) and any(sig(tok,x)==sig(tok,head) for x in expected): label='orthographic_variant'
            else: label='ranked_lower'
        out[label]+=1; rows.append(dict(index=r['index'],label=label,head=head,expected=list(expected),top30=r['candidates'][:30]))
    result={'summary':dict(out),'misses':rows};a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps(result['summary'],ensure_ascii=False))
if __name__=='__main__':main()
