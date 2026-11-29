#!/usr/bin/env python3
"""Probe lexicon-derived recombination for exact model-gap readings."""
import argparse,json
from collections import defaultdict
from pathlib import Path
from sudachipy import dictionary

def main():
 p=argparse.ArgumentParser();p.add_argument('gaps',type=Path);p.add_argument('corpus',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args(); tok=dictionary.Dictionary(dict='core').create(); gaps=json.loads(a.gaps.read_text())['rows']; exact={}
 for r in gaps:
  for gold in r['gold']:
   parts=[m.reading_form() for m in tok.tokenize(gold) if not m.is_oov()]
   if parts: exact[r['reading']]=dict(gold=gold,parts=parts)
 # Build reusable exact lexical chunks from unrelated corpus sentences, excluding the gap golds.
 by_reading=defaultdict(set)
 for line in a.corpus.read_text(encoding='utf-8').splitlines():
  if not line or line.startswith('#'): continue
  try: text=json.loads(line)['text']
  except Exception: continue
  for m in tok.tokenize(text):
   if not m.is_oov() and len(m.reading_form())>=2: by_reading[m.reading_form()].add(m.surface())
 rows=[]
 for reading,info in exact.items():
  reachable=[(p,sorted(by_reading.get(p,()))[:5]) for p in info['parts']]
  rows.append(dict(reading=reading,gold=info['gold'],parts=reachable,all_parts=all(bool(x[1]) for x in reachable)))
 result={'cases':len(rows),'all_parts_reachable':sum(x['all_parts'] for x in rows),'rows':rows};a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps({k:result[k] for k in ('cases','all_parts_reachable')}))
if __name__=='__main__':main()
