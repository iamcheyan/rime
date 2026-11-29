#!/usr/bin/env python3
"""Report whether long-case gold is present in each decoder's shortlist."""
import argparse,json
from pathlib import Path

def main():
 p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('reports',nargs='+',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args(); src=[json.loads(x) for x in a.source.read_text().splitlines()]; reps=[]
 for path in a.reports:
  data=json.loads(path.read_text()); reps.append(data['rows'] if isinstance(data,dict) and 'rows' in data else data)
 out=[]
 for i,(ref,*rows) in enumerate(zip(src,*reps,strict=True)):
  if ref['group']!='long':continue
  gold=set(ref['answers']); pools=[r['candidates'] for r in rows]; out.append({'id':ref['id'],'gold':list(gold),'heads':[x[0] if x else None for x in pools],'covered':[bool(gold.intersection(x[:6])) for x in pools],'union6':bool(gold.intersection(sum((x[:6] for x in pools),[])))})
 summary={'cases':len(out),'covered_by_all':sum(x['union6'] for x in out),'missing_from_union':sum(not x['union6'] for x in out)};a.output.write_text(json.dumps({'summary':summary,'rows':out},ensure_ascii=False,indent=2)+'\n');print(json.dumps(summary))
if __name__=='__main__':main()
