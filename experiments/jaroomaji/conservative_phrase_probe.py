#!/usr/bin/env python3
"""Generate a separate candidate phrase dictionary; never mutate live dictionaries."""
import argparse
from pathlib import Path

def main():
 p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('output',type=Path);p.add_argument('--weight',type=int,default=76000);a=p.parse_args(); rows=[]
 for line in a.source.read_text(encoding='utf-8').splitlines():
  if not line or line.startswith('#'):continue
  text,reading=line.split('\t',1); rows.append(f'{text}\t{reading}\t{a.weight}')
 a.output.write_text('# Generated conservative phrase candidates; experimental only.\n---\nname: jaroomaji.conservative_phrases\nversion: "0.1"\nsort: by_weight\nuse_preset_vocabulary: false\n...\n'+'\n'.join(rows)+'\n',encoding='utf-8'); print({'phrases':len(rows),'weight':a.weight,'output':str(a.output)})
if __name__=='__main__':main()
