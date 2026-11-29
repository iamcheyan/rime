#!/usr/bin/env python3
"""Measure corpus left-context preference for selected homophone pairs."""
import argparse,bz2,json,hashlib
from collections import Counter
from pathlib import Path
from large_ngram_probe import SOURCE_SHA
from ngram_probe import clean

def main():
 p=argparse.ArgumentParser();p.add_argument('corpus',type=Path);p.add_argument('source',type=Path);a=p.parse_args(); refs=[json.loads(x) for x in a.source.read_text().splitlines()]; pairs=[('歯医者','廃車'),('寝室','根室'),('歯医者','配車'),('箱','ハコ')]; counts={pair:Counter() for pair in pairs}
 with a.corpus.open('rb') as f:
  if hashlib.file_digest(f,'sha256').hexdigest()!=SOURCE_SHA: raise ValueError('unexpected corpus')
 with bz2.open(a.corpus,'rt',encoding='utf-8') as f:
  for line in f:
   _,lang,text=line.rstrip('\n').split('\t',2)
   if lang!='jpn':continue
   text=clean(text)
   for pair in pairs:
    for left,right in (pair,(pair[1],pair[0])):
     if left in text: counts[pair][left]+=1
 result={f'{a}|{b}':dict(c) for (a,b),c in counts.items()};print(json.dumps(result,ensure_ascii=False))
if __name__=='__main__':main()
