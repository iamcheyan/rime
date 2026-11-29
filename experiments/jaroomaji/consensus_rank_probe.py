#!/usr/bin/env python3
"""Fixed consensus ranking over two decoder shortlists, offline only."""
import argparse,json
from collections import Counter
from pathlib import Path

def rank(a,b):
 scores={}
 for pool in (a[:6],b[:6]):
  for i,text in enumerate(dict.fromkeys(pool)):
   scores[text]=scores.get(text,0)+1/(i+1)
 return sorted(scores,key=lambda x:(scores[x],-(a.index(x) if x in a else 99)),reverse=True)

def main():
 p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('a',type=Path);p.add_argument('b',type=Path);p.add_argument('--output',type=Path,required=True);args=p.parse_args();src=[json.loads(x) for x in args.source.read_text().splitlines()]; aa=json.loads(args.a.read_text());bb=json.loads(args.b.read_text());rows=[]; stats={}
 for ref,a,b in zip(src,aa,bb,strict=True):
  order=rank(a['candidates'],b['candidates']); head=a['candidates'][0]; winner=order[0];gold=set(ref['answers']); s=stats.setdefault(ref['group'],Counter(cases=0));s['cases'] += 1;s.update(baseline=head in gold,ranked=winner in gold,changed=head!=winner,gained=winner in gold and head not in gold,lost=head in gold and winner not in gold)
  rows.append({'id':ref['id'],'head':head,'winner':winner,'gold':list(gold)})
 args.output.write_text(json.dumps({'summary':stats,'rows':rows},ensure_ascii=False,indent=2)+'\n');print(json.dumps(stats,ensure_ascii=False))
if __name__=='__main__':main()
