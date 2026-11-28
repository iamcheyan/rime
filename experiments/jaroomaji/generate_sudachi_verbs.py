#!/usr/bin/env python3
"""Generate four standard forms only when Sudachi attests the exact stem and reading."""
import argparse
import csv
import hashlib
import io
from pathlib import Path
import zipfile

HERE = Path(__file__).resolve().parent
SHA256 = '61c4a35906d4582db4767e5036acfe3fb8e712c33e74818602cb39637fba8719'
NAME = 'sbzr.chrome.extension/dicts.jp/jaroomaji.sudachi_verbs'
# Final kana: continuative ending, negative ending, te/ta stem ending, stem class, voiced suffix.
GODAN = {
    'ク': ('キ', 'カ', 'イ', 'イ音便', False), 'グ': ('ギ', 'ガ', 'イ', 'イ音便', True),
    'ス': ('シ', 'サ', 'シ', '一般', False), 'ツ': ('チ', 'タ', 'ッ', '促音便', False),
    'ウ': ('イ', 'ワ', 'ッ', '促音便', False), 'ル': ('リ', 'ラ', 'ッ', '促音便', False),
    'ム': ('ミ', 'マ', 'ン', '撥音便', True), 'ブ': ('ビ', 'バ', 'ン', '撥音便', True),
    'ヌ': ('ニ', 'ナ', 'ン', '撥音便', True),
}
KANA = ('アイウエオ カキクケコ サシスセソ タチツテト ナニヌネノ '
        'ハヒフヘホ マミムメモ ヤユヨ ラリルレロ ワヲン ガギグゲゴ '
        'ザジズゼゾ ダヂヅデド バビブベボ パピプペポ ッ').replace(' ', '')
ROMAJI = dict(zip(KANA, ('a i u e o ka ki ku ke ko sa si su se so ta ti tu te to na ni nu ne no '
                        'ha hi hu he ho ma mi mu me mo ya yu yo ra ri ru re ro wa wo nn '
                        'ga gi gu ge go za zi zu ze zo da di du de do ba bi bu be bo pa pi pu pe po xtu').split(), strict=True))


def hira(kana):
    return ''.join(chr(ord(c) - 96) for c in kana)


def expected(word, reading, kind):
    if kind.startswith('五段-') and reading[-1] in GODAN and word.endswith(hira(reading[-1])):
        polite, negative, short, inflection, voiced = GODAN[reading[-1]]
        if (word, reading) == ('行く', 'イク'):
            short, inflection = 'ッ', '促音便'
        polite_stem = (word[:-1] + hira(polite), reading[:-1] + polite)
        negative_stem = (word[:-1] + hira(negative), reading[:-1] + negative)
        short_stem = (word[:-1] + hira(short), reading[:-1] + short)
    elif kind.startswith(('上一段-', '下一段-')) and word.endswith('る') and reading.endswith('ル'):
        polite_stem = negative_stem = short_stem = (word[:-1], reading[:-1])
        inflection, voiced = '一般', False
    else:
        return ()  # Irregular verbs stay in the separately verified manual table.
    return ((polite_stem, '連用形-一般', 'マス'),
            (short_stem, '連用形-' + inflection, 'デ' if voiced else 'テ'),
            (short_stem, '連用形-' + inflection, 'ダ' if voiced else 'タ'),
            (negative_stem, '未然形-一般', 'ナイ'))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive', type=Path)
    p.add_argument('output', type=Path)
    a = p.parse_args()
    with a.archive.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != SHA256:
            p.error('expected the pinned Sudachi small_lex.zip (20260428)')
    choices = {tuple(line.split('\t')): set() for line in (HERE / 'sudachi-verbs.tsv').read_text(encoding='utf-8').splitlines()
               if line and not line.startswith('#')}
    with zipfile.ZipFile(a.archive) as z, z.open('small_lex.csv') as f:
        for row in csv.reader(io.TextIOWrapper(f, encoding='utf-8')):
            if len(row) < 14 or row[5] != '動詞' or not row[9].startswith(('五段-', '上一段-', '下一段-')):
                continue
            surface, kind, form, reading = row[0], row[9], row[10], row[11]
            for ref in row[12:14]:
                parts = ref.split(',')
                if len(parts) == 8 and parts[5] == kind:
                    key = parts[0], parts[-1]
                    if key in choices:
                        choices[key].add((kind, form, surface, reading))
    groups, skipped = {}, []
    for (word, reading), stems in choices.items():
        kinds = {s[0] for s in stems}
        if len(kinds) != 1:
            skipped.append((word, reading, 'no unique modern verb class'))
            continue
        kind = next(iter(kinds))
        rules = expected(word, reading, kind)
        if not rules or not all((kind, form, stem, yomi) in stems for (stem, yomi), form, _ in rules):
            skipped.append((word, reading, 'missing exact attested stem'))
            continue
        if any(ch not in ROMAJI for (_, yomi), _, suffix in rules for ch in yomi + suffix):
            skipped.append((word, reading, 'unsupported kana'))
            continue
        groups[word, reading] = [(stem + hira(suffix), ' '.join(ROMAJI[ch] for ch in yomi + suffix))
                                 for (stem, yomi), _, suffix in rules]
    with a.output.open('x', encoding='utf-8', newline='\n') as out:
        out.write('# Generated from SudachiDict small_lex 20260428; see experiments/jaroomaji/SUDACHI.md.\n'
                  f'---\nname: {NAME}\nversion: "20260428.1"\nsort: by_weight\nuse_preset_vocabulary: false\n...\n')
        seen = set()
        for (word, reading), forms in sorted(groups.items()):
            out.write(f'# {word} ({reading})\n')
            for text, code in forms:
                if (text, code) not in seen:
                    seen.add((text, code))
                    out.write(f'{text}\t{code}\t65000\n')
    for item in sorted(skipped):
        print('skip:', *item)
    print(f'{len(groups)} verbs, {len(seen)} entries, {len(skipped)} skipped')


if __name__ == '__main__':
    main()
