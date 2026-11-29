#!/usr/bin/env python3
"""Conservative context-gated phrase promotion, offline only."""
import argparse,json
from collections import Counter
from pathlib import Path

def main():
 p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('report',type=Path);p.add_argument('phrases',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 src=[json.loads(x) for x in a.source.read_text().splitlines()]; rows=json.loads(a.report.read_text())['rows']; phrases={x.split('\t',1)[0] for x in a.phrases.read_text().splitlines() if x and not x.startswith('#')}; stats={}; details=[]
 for ref,row in zip(src,rows,strict=True):
  if row['index'].split(':')[0] != ref['group']: raise ValueError('row mismatch')
  gold=set(ref['answers']); head=row['candidates'][0] if row['candidates'] else ''; winner=head
  # only promote a phrase already in top6 when its full text starts with the same
  # non-empty context as the model head; no substring-only or global promotion.
  for cand in row['candidates'][1:6]:
   if cand in phrases and head and cand[:max(1,min(12,len(cand)//3))] == head[:max(1,min(12,len(head)//3))]:
    winner=cand; break
  s=stats.setdefault(ref['group'],Counter(cases=0,baseline=0,reranked=0,changed=0,gained=0,lost=0)); before=head in gold; after=winner in gold
  s.update(cases=1,baseline=before,reranked=after,changed=head!=winner,gained=after and not before,lost=before and not after)
  if head!=winner: details.append({'index':row['index'],'head':head,'winner':winner,'expected':list(gold)})
 a.output.write_text(json.dumps({'summary':stats,'changes':details},ensure_ascii=False,indent=2)+'\n');print(json.dumps(stats,ensure_ascii=False))
if __name__=='__main__':main()
