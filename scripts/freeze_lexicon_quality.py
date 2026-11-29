#!/usr/bin/env python3
"""Freeze phase-0 samples and ranks using a freshly built, isolated replay sandbox."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DICT = ROOT / 'sbzr.chrome.extension/dicts'
PIN = '887e3d5bf85aa0320cd6b633cb1534ad59e99887'


def rows(path):
    with path.open(encoding='utf-8') as fh:
        body = False
        for line in fh:
            if line.strip() == '...':
                body = True
                continue
            if body and line.strip() and not line.startswith('#'):
                yield line.rstrip('\r\n').split('\t')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tsv(path, header, records):
    with path.open('x', encoding='utf-8') as f:
        for row in (header, *records):
            f.write('\t'.join(map(str, row)) + '\n')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('sandbox', 'shared', 'replay', 'lua-plugin', 'ice-clone', 'output'):
        p.add_argument('--' + name, required=True, type=Path)
    a = p.parse_args()
    sandbox = a.sandbox.resolve()
    if not sandbox.is_relative_to('/tmp') or not (sandbox/'build/sbzr.table.bin').stat().st_size:
        p.error('require a compiled isolated sandbox under /tmp')
    if any(x.name.endswith(('.userdb', '.userdb.txt')) for x in sandbox.rglob('*')):
        p.error('baseline replay requires an empty user DB')
    doc = (ROOT/'docs/SBZR_LEXICON_QUALITY_GOAL.md').read_text(encoding='utf-8')
    mandatory = re.findall(r'^\| (\S+) \| `([a-z]+)` \|', doc.split('### 4.2')[0], re.M)
    assert len(mandatory) == 16
    best = {}
    for row in rows(DICT/'sbzr.common-frequency.dict.yaml'):
        if len(row) < 3:
            continue
        word, code, weight = row[:3]
        if len(word) == 2 and re.fullmatch('[a-z]{4}',code) and weight.isdecimal():
            best[word] = min(best.get(word,(0,code)), (-int(weight),code))
    sample = sorted((v[0],w,v[1]) for w,v in best.items() if w not in dict(mandatory))[:200]
    assert len(sample)==200
    probes = [(f'M{i:02}',w,c,'mandatory') for i,(w,c) in enumerate(mandatory,1)]
    probes += [(f'S{i:03}',w,c,'sample200') for i,(_,w,c) in enumerate(sample,1)]
    idioms = [(r[0],r[1]) for r in rows(DICT/'chengyu.dict.yaml') if len(r)>1 and re.fullmatch('[a-z]{4}',r[1])][:30]
    extras = [('这个','zzge'),('这个','zzg'),('没有','mzyb'),('没有','myb'),('中国','zsgo')]
    assert len(idioms)==30
    codes = sorted({c for _,_,c,_ in probes}|{c for _,c in idioms+extras})
    env = {k:v for k,v in os.environ.items() if not k.startswith('RIME_REPLAY_')}
    home = sandbox.parent/'home'
    env.update(HOME=str(home), LD_PRELOAD=str(a.lua_plugin.resolve()), XDG_CONFIG_HOME=str(home/'config'), XDG_DATA_HOME=str(home/'data'), XDG_CACHE_HOME=str(home/'cache'))
    replay = subprocess.run([a.replay.resolve(),sandbox,a.shared.resolve(),'sbzr'], text=True,
        input='\n'.join(codes)+'\n',capture_output=True,check=True,env=env,cwd=sandbox.parent)
    if replay.stderr:
        raise SystemExit(replay.stderr)
    menu = [line.split('\t') for line in replay.stdout.splitlines()]
    assert [line[0] for line in menu] == codes
    rime = {r[0]:r[2:] for r in menu}
    js = """
      const fs=require('node:fs'), path=require('node:path');
      const root=process.argv[1]; global.window={};
      require(path.join(root,'shared/dicts.js')); require(path.join(root,'shared/sbzr-core.js'));
      const tables=window.SBZR_DICTS.DEFAULT_RIME_PATHS;
      const index=window.SBZRShared.buildCodeIndexFromTexts(tables.map(p=>fs.readFileSync(path.join(root,p),'utf8')));
      const menus=Object.fromEntries(JSON.parse(fs.readFileSync(0,'utf8')).map(c=>[c,(index[c]||[]).slice(0,30)]));
      console.log(JSON.stringify({tables,menus}));
    """
    ext = json.loads(subprocess.check_output(['node','-e',js,str(DICT.parent)],input=json.dumps(codes),text=True))
    data = (ROOT/'sbzr.dict.yaml').read_text(encoding='utf-8').split('import_tables:\n',1)[1].split('\n...',1)[0]
    paths = [ROOT/(n+'.dict.yaml') for n in re.findall(r'^  - (\S+)$',data,re.M)]
    public = [p for p in paths if not re.search(r'\.userdb(?:\.full)?\.dict\.yaml$',p.name)]
    have = {r[0] for p in public for r in rows(p)}
    ice_sha = subprocess.check_output(['git','-C',a.ice_clone,'rev-parse','HEAD'],text=True).strip()
    ice = subprocess.check_output(['git','-C',a.ice_clone,'show',f'{ice_sha}:cn_dicts/base.dict.yaml'])
    missing = []
    for line in ice.decode().splitlines():
        c = line.split('\t')
        if len(c)==3 and not c[0].startswith('#') and 2<=len(c[0])<=4 and c[0] not in have and c[1].strip() and c[2].isdecimal():
            missing.append((c[0],c[1],int(c[2])))
    missing = sorted(missing,key=lambda r:-r[2])[:200]
    assert missing

    def rank(index, key, text):
        values=index[key]
        return values.index(text)+1 if text in values else 'absent'

    a.output.mkdir(parents=True,exist_ok=True)
    results = [(i,w,c,g,rank(rime,c,w),rank(ext['menus'],c,w)) for i,w,c,g in probes]
    tsv(a.output/'probes.tsv', ('id','text','code','set','baseline_rime_rank','baseline_ext_rank'),results)
    for name, items in [('idioms-baseline.tsv',idioms),('aliases-baseline.tsv',extras)]:
        tsv(a.output/name,('text','code','baseline_rime_rank','baseline_ext_rank'),[(w,c,rank(rime,c,w),rank(ext['menus'],c,w)) for w,c in items])
    tsv(a.output/'missing-frozen.tsv',('text','pinyin','ice_weight'),missing)
    (a.output/'baseline-candidates.json').write_text(json.dumps({'rime':rime,'extension':ext},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    manifest = {'rime_base':PIN,'rime_ice':ice_sha,'rime_ice_base_sha256':hashlib.sha256(ice).hexdigest(),
        'omitted_imports':[str(x.relative_to(ROOT)) for x in paths if x not in public],
        'sandbox_table_sha256':digest(sandbox/'build/sbzr.table.bin'),
        'source_sha256':{str(x.relative_to(ROOT)):digest(x) for x in public},
        'librime_debian_packages':subprocess.check_output(['dpkg-query','-W','librime1t64','librime-plugin-lua'],text=True).splitlines()}
    (a.output/'baseline-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    for group in ('mandatory','sample200'):
        subset=[r for r in results if r[3]==group]
        print(group,len(subset),'Rime #1:',sum(r[4]==1 for r in subset),'extension #1:',sum(r[5]==1 for r in subset),
            'Rime top3:',sum(isinstance(r[4],int) and r[4]<=3 for r in subset),
            'extension top3:',sum(isinstance(r[5],int) and r[5]<=3 for r in subset))
    print('idiom top30:',sum(rank(rime,c,w)!='absent' for w,c in idioms),'/',len(idioms))
    print('frozen missing rows:',len(missing),'unique surfaces:',len({r[0] for r in missing}))


if __name__=='__main__':
    main()
