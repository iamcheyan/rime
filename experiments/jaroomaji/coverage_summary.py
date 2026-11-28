#!/usr/bin/env python3
"""Summarize first/6th/30th candidate coverage by suite."""
import argparse,json
from collections import Counter
from pathlib import Path

def main():
 p=argparse.ArgumentParser();p.add_argument('report',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args(); data=json.loads(a.report.read_text()); out={}
 for group in ('daily','long'):
  rows=[r for r in data['rows'] if r['index'].startswith(group+':')]; c=Counter(cases=len(rows),top1=sum(r['top1'] for r in rows),top6=sum(r['top6'] for r in rows),top30=sum(r['top30'] for r in rows)); out[group]=dict(c)
 result={'summary':out,'interpretation':{'top1':'首选正确率','top6':'前六候选覆盖','top30':'前30候选覆盖'}};a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps(out,ensure_ascii=False))
if __name__=='__main__':main()
