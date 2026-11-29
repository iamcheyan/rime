#!/usr/bin/env python3
"""Prepare a fresh Rime sandbox without copying the user's mutable databases."""
import argparse
import json
from pathlib import Path
import re
import shutil

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('destination', type=Path)
p.add_argument('--dictionary', type=Path, help='generated sbzr_nova_extra dictionary')
p.add_argument('--library', type=Path)
p.add_argument('--model', type=Path)
p.add_argument('--profile', choices=['chat_trial'], help='opt-in short-chat benchmark profile')
a = p.parse_args()
root = Path(__file__).resolve().parents[2]
dst = a.destination.resolve()
if dst.is_relative_to(root) or dst.exists():
    p.error('destination must not exist and must be outside the Rime repository')
if bool(a.library) != bool(a.model):
    p.error('--library and --model must be supplied together')
if a.profile and not a.library:
    p.error('--profile requires --library and --model')
for f in (a.dictionary, a.library, a.model):
    if f and not f.is_file():
        p.error(f'{f} is not a file')
dst.mkdir(parents=True, mode=0o700)
for glob in ('*.schema.yaml', '*.custom.yaml', '*.dict.yaml'):
    for src in root.glob(glob):
        shutil.copyfile(src, dst / src.name)
for name in ('rime.lua', 'key_bindings.yaml', 'punctuation.yaml', 'symbols.yaml', 'pinyin.yaml'):
    shutil.copyfile(root / name, dst / name)
for name in ('lua', 'opencc', 'sbzr.chrome.extension/dicts', 'sbzr.chrome.extension/dicts.jp', 'sbzr.chrome.extension/dicts.en'):
    shutil.copytree(root / name, dst / name)
if a.dictionary:
    snippets = a.dictionary.read_text()
    m = re.search(r'^name: (sbzr[._a-zA-Z0-9]+)\s*$', snippets, re.M)
    if not m or m[1] == 'sbzr':
        p.error('expected a new dictionary name starting with sbzr')
    shutil.copyfile(a.dictionary, dst / (m[1] + '.dict.yaml'))
    d = dst / 'sbzr.dict.yaml'
    (dst / 'sbzr_nova.dict.yaml').write_text(d.read_text().replace('name: sbzr\n', 'name: sbzr_nova\n', 1).replace('import_tables:\n', f'import_tables:\n  - {m[1]}\n', 1))
clone = (dst / 'sbzr.schema.yaml').read_text().replace('schema_id: sbzr\n', 'schema_id: sbzr_nova\n', 1).replace('name: "声笔自然"', 'name: "声笔自然·Nova 实验"', 1)
if a.dictionary:
    clone = clone.replace('  dictionary: sbzr\n', '  dictionary: sbzr_nova\n  prism: sbzr_nova\n', 1).replace('  user_dict: sbzr\n', '  user_dict: sbzr_nova\n', 1)
if a.library:
    clone = clone.replace('    - uniquifier\n', '    - uniquifier\n    - lua_filter@*sbzr_nova_rank\n', 1)
    model_name = a.model.stem
    states = json.dumps([f'{model_name} 关', f'{model_name} 开'], ensure_ascii=False)
    clone = clone.replace('switches:\n', f'switches:\n  - name: sbzr_nova_on\n    reset: 1\n    states: {states}\n', 1)
    clone += f'\nsbzr_nova:\n  library: {json.dumps(str(a.library.resolve()), ensure_ascii=False)}\n  model: {json.dumps(str(a.model.resolve()), ensure_ascii=False)}\n'
    if a.profile:
        clone += f'  profile: {a.profile}\n'
(dst / 'sbzr_nova.schema.yaml').write_text(clone)
custom = (dst / 'sbzr.custom.yaml').read_text()
if a.library:
    custom = custom.replace('"switches/@0"', '"switches/@1"', 1)
    custom = custom.replace('  "key_binder/bindings":\n', '  "key_binder/bindings":\n    - { when: always, accept: "Control+Shift+F8", toggle: sbzr_nova_on }\n', 1)
(dst / 'sbzr_nova.custom.yaml').write_text(custom)
default = dst / 'default.custom.yaml'
default_text = default.read_text()
if '    - schema: sbzr_nova\n' not in default_text:
    default.write_text(default_text.replace('    - schema: sbzr\n', '    - schema: sbzr\n    - schema: sbzr_nova\n', 1))
