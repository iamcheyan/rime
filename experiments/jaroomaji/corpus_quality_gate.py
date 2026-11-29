#!/usr/bin/env python3
"""Validate reviewed Japanese fixtures before they can influence tuning."""
import argparse, json, re
from collections import Counter
from pathlib import Path
from ajimee import romaji
from sudachipy import dictionary

KANA = re.compile(r'^[ァ-ヺー]+$')

def main():
    p=argparse.ArgumentParser(); p.add_argument('source',type=Path); p.add_argument('--minimum-daily',type=int,default=200); p.add_argument('--minimum-long',type=int,default=60); p.add_argument('--long-min-kana',type=int,default=45); p.add_argument('--max-duplicate-shape',type=int,default=3); a=p.parse_args()
    tok=dictionary.Dictionary(dict='core').create(); rows=[]; errors=[]; keys=set(); shapes=Counter()
    for n,line in enumerate(a.source.read_text(encoding='utf-8').splitlines(),1):
        try:r=json.loads(line)
        except Exception as e: errors.append((n,'json',str(e))); continue
        if set(r) != {'id','group','kana','answers','reviewed'}: errors.append((n,'fields',r.get('id'))); continue
        kana=r['kana']; answers=r['answers']
        if r['reviewed'] is not True or r['group'] not in ('daily','long'): errors.append((n,'metadata',r['id']))
        if not KANA.fullmatch(kana): errors.append((n,'kana-format',r['id']))
        if not isinstance(answers,list) or not answers or len(set(answers)) != len(answers): errors.append((n,'answers',r['id']))
        try:key=romaji(kana)
        except Exception:key=None
        if not key or key in keys: errors.append((n,'duplicate-or-bad-reading',r['id']))
        else: keys.add(key)
        if r['group']=='long' and len(kana) < a.long_min_kana: errors.append((n,'long-too-short',r['id']))
        # Shape is a coarse token/POS pattern; repeated templates cannot dominate.
        toks=tok.tokenize(answers[0]) if answers else []
        shape=' '.join('/'.join(m.part_of_speech()[:2]) for m in toks)
        shapes[shape]+=1; rows.append(r)
    for shape,count in shapes.items():
        if count > a.max_duplicate_shape: errors.append((0,'repeated-shape',f'{count}:{shape}'))
    counts=Counter(r['group'] for r in rows)
    result={'rows':len(rows),'daily':counts['daily'],'long':counts['long'],'unique_readings':len(keys),'errors':len(errors),'repeated_shapes':sum(c>a.max_duplicate_shape for c in shapes.values())}
    print(json.dumps(result,ensure_ascii=False))
    if errors:
        for e in errors[:20]: print(json.dumps({'error':e},ensure_ascii=False))
        return 2
    if counts['daily'] < a.minimum_daily or counts['long'] < a.minimum_long: return 2
    return 0

if __name__=='__main__': raise SystemExit(main())
