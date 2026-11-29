#!/usr/bin/env python3
"""Emit the exact model-level long cases missing from both shortlist pools."""
import argparse,json
from pathlib import Path

def main():
 p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('diphylleia',type=Path);p.add_argument('cymbidium',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 s=[json.loads(x) for x in a.source.read_text().splitlines()]; d=json.loads(a.diphylleia.read_text()); c=json.loads(a.cymbidium.read_text()); out=[]
 for ref,x,y in zip(s,d,c,strict=True):
  if ref['group']!='long': continue
  gold=set(ref['answers']); pool=set(x['candidates'][:6]+y['candidates'][:6])
  if not gold.intersection(pool): out.append({'id':ref['id'],'reading':ref['kana'],'gold':list(gold),'diphylleia_head':x['candidates'][0],'cymbidium_head':y['candidates'][0],'diphylleia_n':len(x['candidates']),'cymbidium_n':len(y['candidates'])})
 a.output.write_text(json.dumps({'cases':len(out),'rows':out},ensure_ascii=False,indent=2)+'\n');print(json.dumps({'cases':len(out),'ids':[x['id'] for x in out]}))
if __name__=='__main__':main()
