#!/usr/bin/env python3
"""Freeze external diagnostic suites; do not treat automatic readings as gold."""
import argparse
import bz2
import hashlib
import json
import re
from pathlib import Path

from ajimee import PUNCT, romaji
from sudachipy import dictionary


TATOEBA_SHA = 'ef6fb586c43ff35fdae75cbb43a07ecd49b1795a1ba547d080df50189a8a9cee'
AJIMEE_SHA = 'e9eb668fd6aa14b1e26436f429b5550108af0a1dfd443b8cea0bcb3ab3028fca'
TO_KATAKANA = str.maketrans({cp: cp + 96 for cp in range(0x3041, 0x3097)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('tatoeba', 'ajimee', 'output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    for path, expected in ((args.tatoeba, TATOEBA_SHA), (args.ajimee, AJIMEE_SHA)):
        with path.open('rb') as source:
            if hashlib.file_digest(source, 'sha256').hexdigest() != expected:
                parser.error(f'{path}: unexpected snapshot checksum')
    tokenizer = dictionary.Dictionary().create()
    seen = set()
    long_rows = []
    for row in json.loads(args.ajimee.read_text(encoding='utf-8')):
        kana = PUNCT.sub('', row['input'])
        if not row['context_text'] or len(kana) < 14:
            continue
        try:
            keys = romaji(kana)
        except KeyError:
            continue
        if keys not in seen:
            seen.add(keys)
            long_rows.append((keys, '|'.join(PUNCT.sub('', s) for s in row['expected_output']), row['index']))
    daily_pool = []
    with bz2.open(args.tatoeba, 'rt', encoding='utf-8') as lines:
        for line in lines:
            identifier, lang, text = line.rstrip('\n').split('\t', 2)
            plain = PUNCT.sub('', text)
            if (lang == 'jpn' and 8 <= len(plain) <= 23 and text.endswith(('。', '？', '！'))
                    and re.fullmatch('[ぁ-ゖァ-ヺー一-龯々]+', plain)):
                key = hashlib.sha256(f'jp-diagnostic-v1:{identifier}'.encode()).digest()
                daily_pool.append((key, identifier, plain))
    daily_rows = []
    for _, identifier, plain in sorted(daily_pool):
        kana = ''.join(m.surface() if re.fullmatch('[ぁ-ゖァ-ヺー]+', m.surface()) else m.reading_form()
                       for m in tokenizer.tokenize(plain)).translate(TO_KATAKANA)
        if not 10 <= len(kana) <= 34:
            continue
        try:
            keys = romaji(kana)
        except KeyError:
            continue
        if keys in seen:
            continue
        seen.add(keys)
        daily_rows.append((keys, plain, identifier))
        if len(daily_rows) == 200:
            break
    if len(daily_rows) < 200 or len(long_rows) < 60:
        parser.error('too few eligible cases')
    args.output.mkdir()
    for name, rows in [('daily', daily_rows), ('long', long_rows)]:
        (args.output / f'{name}.tsv').write_text(''.join(f'{key}\t{text}\n' for key, text, _ in rows), encoding='utf-8')
        (args.output / f'{name}-ids.txt').write_text(''.join(f'{identifier}\n' for _, _, identifier in rows), encoding='utf-8')
        print(f'{name}: {len(rows)}')


if __name__ == '__main__':
    main()
