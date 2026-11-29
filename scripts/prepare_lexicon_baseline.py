#!/usr/bin/env python3
"""Build a fresh /tmp SBZR-only baseline sandbox without loading personal data."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--shared', type=Path, required=True)
    p.add_argument('--rime-include', type=Path, required=True)
    p.add_argument('--rime-library', default='-l:librime.so.1', help='compiler library flag or path')
    a = p.parse_args()
    run = Path(tempfile.mkdtemp(prefix='sbzr-lexicon-baseline-', dir='/tmp'))
    user, home = run/'user', run/'home'
    home.mkdir()
    names = set('sbzr.schema.yaml sbzr.custom.yaml sbzr.dict.yaml easy_en.schema.yaml easy_en.custom.yaml easy_en.dict.yaml rime.lua key_bindings.yaml key_bindings.custom.yaml punctuation.yaml pinyin.yaml symbols.yaml grammar.yaml'.split())
    for base in ('sbzr', 'easy_en'):
        text = (ROOT/f'{base}.dict.yaml').read_text(encoding='utf-8')
        imports = text.split('import_tables:\n', 1)[1].split('\n...', 1)[0]
        for name in re.findall(r'^  - (\S+)$', imports, re.M):
            if not re.fullmatch(r'(?:sbzr\.chrome\.extension/dicts(?:\.en)?/)?[\w.+-]+', name):
                p.error(f'unsafe table path: {name}')
            if not re.search(r'\.userdb(?:\.full)?$', name):
                names.add(f'{name}.dict.yaml')
    for directory in ('lua', 'opencc'):
        names.update(str(x.relative_to(ROOT)) for x in (ROOT/directory).glob('*') if x.is_file() and x.name != 'sbzr_dict_data.lua')
    for name in sorted(names):
        src, dst = ROOT/name, user/name
        if src.resolve() != src or not src.is_file():
            p.error(f'expected regular source file: {src}')
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
    dst = user/'sbzr.dict.yaml'
    dst.write_text(re.sub(r'^  - .*\.userdb(?:\.full)?\n', '', dst.read_text(encoding='utf-8'), flags=re.M), encoding='utf-8')
    dst = user/'sbzr.schema.yaml'
    text = dst.read_text(encoding='utf-8')
    if text.count('  - name: sbzr_nova_on\n    reset: 1') != 1:
        p.error('expected exactly one stock Nova switch')
    dst.write_text(text.replace('  - name: sbzr_nova_on\n    reset: 1', '  - name: sbzr_nova_on\n    reset: 0', 1), encoding='utf-8')
    (user/'default.custom.yaml').write_text('patch:\n  schema_list:\n    - schema: sbzr\n  "switcher/save_options": []\n', encoding='utf-8')
    for schema in ('sbzr', 'easy_en'):
        with (user/f'{schema}.custom.yaml').open('a', encoding='utf-8') as f:
            f.write('\n  "translator/enable_user_dict": false\n')
            if schema == 'sbzr':
                f.write('  "easy_en/enable_user_dict": false\n')
    env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home/'config'), XDG_DATA_HOME=str(home/'data'), XDG_CACHE_HOME=str(home/'cache'))
    with (run/'deploy.log').open('w') as log:
        subprocess.run(['rime_deployer', '--build', user, a.shared.resolve(), user/'build'], check=True, env=env, cwd=run, stdout=log, stderr=subprocess.STDOUT)
    if not (user/'build/sbzr.table.bin').stat().st_size:
        p.error('empty compiled SBZR table')
    subprocess.run(['cc', '-O2', '-Wall', '-Wextra', '-I', a.rime_include.resolve(), ROOT/'experiments/nova-lm/replay.c', a.rime_library, '-o', run/'replay'], check=True)
    print(run)


if __name__ == '__main__':
    main()
