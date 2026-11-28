#!/usr/bin/env python3
"""Repair explicit kana only when Sudachi reproduces the reviewed answer reading."""
import argparse, json
from pathlib import Path
from ajimee import romaji
from sudachipy import dictionary


def reading(tok, text):
    pieces=[]
    for m in tok.tokenize(text):
        if m.is_oov(): return None
        pieces.append(m.reading_form())
    return ''.join(pieces)


def main():
    p=argparse.ArgumentParser(); p.add_argument('source',type=Path); p.add_argument('output',type=Path); p.add_argument('audit',type=Path); a=p.parse_args()
    tok=dictionary.Dictionary(dict='core').create(); rows=[]; audit=[]; seen=set()
    for n,line in enumerate(a.source.read_text(encoding='utf-8').splitlines(),1):
        r=json.loads(line); readings=[reading(tok,x) for x in r['answers']]
        keys=[]
        for x in readings:
            if x:
                try: keys.append(romaji(x))
                except KeyError: pass
        if not keys or len(set(keys)) != 1:
            audit.append({'line':n,'id':r['id'],'action':'drop','reason':'unresolved_or_variant_reading','kana':r['kana'],'answers':r['answers'],'derived_keys':keys}); continue
        key=keys[0]
        if key in seen:
            audit.append({'line':n,'id':r['id'],'action':'drop','reason':'duplicate_derived_reading','kana':r['kana'],'derived_key':key}); continue
        seen.add(key); old=romaji(r['kana'])
        if old != key:
            audit.append({'line':n,'id':r['id'],'action':'repair','old_kana':r['kana'],'new_reading':readings[0],'old_key':old,'new_key':key})
            r['kana']=readings[0]
        else: audit.append({'line':n,'id':r['id'],'action':'keep'})
        rows.append(r)
    a.output.write_text('\n'.join(json.dumps(r,ensure_ascii=False) for r in rows)+'\n')
    a.audit.write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'kept':len(rows),'daily':sum(r['group']=='daily' for r in rows),'long':sum(r['group']=='long' for r in rows),'audit':len(audit)}))

if __name__=='__main__': main()
