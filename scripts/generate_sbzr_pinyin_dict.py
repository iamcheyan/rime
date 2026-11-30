#!/usr/bin/env python3
"""Generate the full-pinyin view of the public SBZR lexicon.

The canonical words and weights come from sbzr.dict.yaml's public imports.
Contextual pinyin comes from a pinned Rime Ice checkout; existing four-key
codes for four-or-more Han characters are retained as shared abbreviations.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from gen_sbzr_dict import word_to_code
PIN = '927e1cf1d3eeb9bf4be85e3f684dba4dd485b6f6'
TABLES = ('base.dict.yaml', 'ext.dict.yaml', '8105.dict.yaml')
OUT = ROOT / 'sbzr.chrome.extension/dicts/sbzr_pinyin.dict.yaml'
HAN = re.compile(r'^[\u3400-\u4dbf\u4e00-\u9fff]+$')
PINYIN = re.compile(r'^[a-z]+(?: [a-z]+)*$')


def body(path: Path):
    started = False
    with path.open(encoding='utf-8', errors='strict') as stream:
        for line in stream:
            if not started:
                if line.strip() == '...':
                    started = True
                continue
            line = line.rstrip('\r\n')
            if not line or line.startswith('#'):
                continue
            yield line.split('\t')


def public_lexicon():
    imports = ROOT / 'sbzr.dict.yaml'
    block = imports.read_text(encoding='utf-8').split('import_tables:', 1)[1].split('\n...', 1)[0]
    weights: dict[str, int] = defaultdict(int)
    abbreviations: dict[tuple[str, str], int] = {}
    directory = ROOT / 'sbzr.chrome.extension/dicts'
    for rel in re.findall(r'^  - (.+)$', block, re.M):
        table = rel.rsplit('/', 1)[-1]
        if table.endswith(('.shortcut', '.userdb', '.userdb.full')):
            continue
        path = directory / f'{table}.dict.yaml'
        if not path.is_file():
            path = ROOT / f'{table}.dict.yaml'
        if not path.is_file():
            continue
        for cols in body(path):
            if len(cols) < 2:
                continue
            text, code = cols[:2]
            if not HAN.fullmatch(text):
                continue
            try:
                weight = int(cols[2]) if len(cols) > 2 else 100
            except ValueError:
                weight = 100
            weights[text] = max(weights[text], weight)
            if len(text) >= 4 and re.fullmatch('[a-z]{4}', code):
                key = (text, code)
                abbreviations[key] = max(abbreviations.get(key, 0), weight)
    return weights, abbreviations


def generate(ice_dir: Path, output: Path):
    weights, abbreviations = public_lexicon()
    pronunciations: dict[tuple[str, str], int] = {}
    for filename in TABLES:
        for cols in body(ice_dir / filename):
            if len(cols) < 2:
                continue
            text, pinyin = cols[:2]
            if text not in weights or not HAN.fullmatch(text) or not PINYIN.fullmatch(pinyin):
                continue
            if len(pinyin.split()) != len(text):
                continue
            key = (text, pinyin)
            pronunciations[key] = weights[text]

    rows: dict[tuple[str, str], int] = dict(pronunciations)
    for key, weight in abbreviations.items():
        rows[key] = max(rows.get(key, 0), weight)
    for (text, pinyin), weight in pronunciations.items():
        if len(text) >= 4:
            code = word_to_code(pinyin)
            if code:
                key = (text, code)
                rows[key] = max(rows.get(key, 0), weight)
    if not pronunciations:
        raise ValueError('No SBZR words matched the pinned Rime Ice pronunciations')

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('w', encoding='utf-8', newline='\n') as stream:
        stream.write(
            '# Rime dictionary\n'
            '# Derived from the public SBZR lexicon and Rime Ice contextual pinyin.\n'
            f'# Rime Ice commit: {PIN}\n'
            '# Rime Ice is GPL-3.0; https://github.com/iDvel/rime-ice/blob/main/LICENSE\n'
            '# Four-or-more-character SBZR abbreviations are shared with the SBZR schema.\n'
            '---\n'
            'name: sbzr_pinyin\n'
            'version: "1.0"\n'
            'sort: by_weight\n'
            'use_preset_vocabulary: false\n'
            'columns:\n'
            '  - text\n'
            '  - code\n'
            '  - weight\n'
            '...\n'
        )
        for (text, code), weight in sorted(rows.items(), key=lambda item: (-item[1], item[0][1], item[0][0])):
            stream.write(f'{text}\t{code}\t{weight}\n')
    return len(pronunciations), len(abbreviations), len(rows), len(weights)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ice-clone', type=Path, required=True, help=f'Rime Ice checkout at {PIN}')
    parser.add_argument('--out', type=Path, default=OUT)
    args = parser.parse_args()
    import subprocess
    commit = subprocess.check_output(['git', '-C', str(args.ice_clone), 'rev-parse', 'HEAD'], text=True).strip()
    if commit != PIN:
        raise ValueError(f'Rime Ice checkout must be pinned at {PIN}; got {commit}')
    result = generate(args.ice_clone / 'cn_dicts', args.out)
    print(f'Pinyin rows={result[0]}; shared abbreviations={result[1]}; unique rows={result[2]}; public words={result[3]}')


if __name__ == '__main__':
    main()
