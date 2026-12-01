#!/usr/bin/env python3
"""Bundle weighted Rime table entries for a desktop WebExtension."""
import argparse
import json
import math
import re
from collections import defaultdict
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCHEMES = ('sbzr', 'sbzr_pinyin')
PUBLIC_SKIP = {'sbzr.userdb', 'sbzr.userdb.full'}


def tables(root, name, seen):
    if name in seen or Path(name).name in PUBLIC_SKIP:
        return
    seen.add(name)
    path = (root / (name + '.dict.yaml')).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f'Dictionary outside source root: {name}')
    with path.open(encoding='utf-8-sig') as stream:
        for line in stream:
            if line.strip() == '---':
                break
        else:
            raise ValueError(f'Missing dictionary header: {path}')
        header = yaml.safe_load(''.join(iter_until_end(stream))) or {}
        columns = header.get('columns', ['text', 'code', 'weight'])
        text_index, code_index = columns.index('text'), columns.index('code')
        weight_index = columns.index('weight') if 'weight' in columns else None
        for line in stream:
            if line.startswith('#'):
                continue
            fields = line.rstrip('\r\n').split('\t')
            if len(fields) <= max(text_index, code_index):
                continue
            word = fields[text_index].strip()
            code = fields[code_index].replace(' ', '').lower()
            if not word or not re.fullmatch(r'[a-z]{1,40}', code):
                continue
            weight = fields[weight_index] if weight_index is not None and weight_index < len(fields) else ''
            try:
                score = float(weight.rstrip('%')) / (100 if weight.endswith('%') else 1)
            except ValueError:
                score = 0
            yield code, word, score if math.isfinite(score) else 0
    for child in header.get('import_tables', []):
        yield from tables(root, child, seen)


def iter_until_end(stream):
    for line in stream:
        if line.strip() == '...':
            return
        yield line
    raise ValueError('Unterminated dictionary header')


def compile_scheme(root, scheme, limit, budget):
    schema = yaml.safe_load((root / (scheme + '.schema.yaml')).read_text(encoding='utf-8-sig'))
    peer = next(item for item in SCHEMES if item != scheme)
    if not any(binding.get('accept', '').lower() == 'control+shift+p' and binding.get('select') == peer
               for binding in schema['key_binder']['bindings']):
        raise ValueError(f'{scheme}: Rime switch differs from extension Ctrl+Shift+P')
    groups = defaultdict(dict)
    for code, word, score in tables(root, schema['translator']['dictionary'], set()):
        words = groups[code]
        if word in words:
            words[word] = max(score, words[word])
        elif len(words) < limit:
            words[word] = score
        else:
            weakest = min(words, key=lambda candidate: (words[candidate], candidate))
            if (score, word) > (words[weakest], weakest):
                del words[weakest]
                words[word] = score
    ranked = sorted(groups, key=lambda code: (-max(groups[code].values()), code))[:budget]
    return {code: sorted(groups[code], key=lambda word: (-groups[code][word], word)) for code in sorted(ranked)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--platform', choices=('windows', 'macos', 'linux'), required=True)
    parser.add_argument('--browser', choices=('chrome', 'edge', 'firefox', 'safari'), required=True)
    parser.add_argument('--rime-dir', type=Path, default=ROOT)
    parser.add_argument('--output', type=Path, default=ROOT / 'dist' / 'webime')
    parser.add_argument('--candidates', type=int, default=6, choices=range(1, 10))
    parser.add_argument('--codes', type=int, default=60000, help='Maximum codes per scheme')
    args = parser.parse_args()
    if args.browser == 'safari' and args.platform != 'macos':
        parser.error('Safari targets macOS only')
    if args.codes < 1:
        parser.error('--codes must be positive')
    source = HERE / 'src'
    manifest = json.loads((source / 'manifest.json').read_text(encoding='utf-8'))
    if args.browser == 'firefox':
        manifest['browser_specific_settings'] = {'gecko': {
            'id': 'triweave-webime@iamcheyan.com', 'strict_min_version': '140.0',
            'data_collection_permissions': {'required': ['none']},
        }}
    lexicon = {scheme: compile_scheme(args.rime_dir.resolve(), scheme, args.candidates, args.codes) for scheme in SCHEMES}
    if not all(lexicon.values()):
        raise ValueError('Both schemes must contain dictionary entries')
    args.output.mkdir(parents=True, exist_ok=True)
    path = args.output / f"triweave-webime-{manifest['version']}-{args.platform}-{args.browser}.zip"
    with ZipFile(path, 'w', compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for file in sorted(source.iterdir()):
            if file.is_file() and file.suffix in {'.js', '.css', '.html', '.png'}:
                archive.writestr(ZipInfo(file.name), file.read_bytes(), compress_type=ZIP_DEFLATED)
        for name, data in [('manifest.json', manifest), ('dict.json', lexicon)]:
            archive.writestr(ZipInfo(name), json.dumps(data, ensure_ascii=False, separators=(',', ':')).encode(), compress_type=ZIP_DEFLATED)
    print(f'{path} ({path.stat().st_size:,} bytes)')


if __name__ == '__main__':
    main()
