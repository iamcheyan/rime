#!/usr/bin/env python3
"""Compare draft acceptance-set keys against an independent Sudachi reading.

Disagreements need review; agreement is not proof of naturalness or correctness.
This command does not modify fixtures or run any conversion candidate model.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from ajimee import PUNCT, romaji
from sudachipy import dictionary

KATA = str.maketrans({cp: cp + 96 for cp in range(0x3041, 0x3097)})
KANA = re.compile(r'[ぁ-ゖァ-ヺー]+')


def compare_keys(keys):
    keys = keys.replace(' ', '').replace("n'", 'nn')
    for src, target in (('shi', 'si'), ('chi', 'ti'), ('tsu', 'tu'), ('fu', 'hu'),
                        ('sha', 'sya'), ('shu', 'syu'), ('sho', 'syo')):
        keys = keys.replace(src, target)
    # These positions allow single n in jaroomaji; preserve nn before n/vowels/y.
    return re.sub(r'nn(?=[bcdfghjklmpqrstvwxyz]|$)', 'n', keys)


def audit(path, tokenizer):
    counts = Counter()
    flagged = []
    seen = set()
    for line_no, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        if not line or line.startswith('#'):
            continue
        counts['rows'] += 1
        keys, *fields = line.split('\t')
        if len(fields) != 1 or not fields[0] or not re.fullmatch(r'[a-z -]+', keys):
            counts['invalid_format'] += 1
            flagged.append({'line': line_no, 'reason': 'invalid_format'})
            continue
        stripped = keys.replace(' ', '')
        if keys != stripped:
            counts['contains_spaces'] += 1
            flagged.append({'line': line_no, 'reason': 'contains_spaces'})
        if stripped in seen:
            counts['duplicate_keys'] += 1
            flagged.append({'line': line_no, 'reason': 'duplicate_keys'})
        seen.add(stripped)
        answers = fields[0].split('|')
        if not all(answers) or len(set(answers)) != len(answers):
            counts['invalid_answers'] += 1
            flagged.append({'line': line_no, 'reason': 'invalid_answers'})
        review = []
        for text in dict.fromkeys(answers):
            plain = PUNCT.sub('', text)
            reading = ''.join(m.surface() if KANA.fullmatch(m.surface()) else m.reading_form()
                              for m in tokenizer.tokenize(plain)).translate(KATA)
            try:
                other = romaji(reading)
            except KeyError:
                other = None
            if not other or compare_keys(keys) != compare_keys(other):
                review.append({'expected': text, 'sudachi_keys': other})
        if review:
            counts['review_reading'] += 1
            flagged.append({'line': line_no, 'keys': keys, 'answers': review, 'reason': 'review_reading'})
        else:
            counts['reading_agrees'] += 1
    return dict(counts), flagged


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('daily', 'long', 'report'):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    tokenizer = dictionary.Dictionary(dict='core').create()
    result = {}
    for group, path in (('daily', a.daily), ('long', a.long)):
        counts, flagged = audit(path, tokenizer)
        result[group] = {'counts': counts, 'flagged': flagged}
    with a.report.open('x', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(json.dumps({name: data['counts'] for name, data in result.items()}))


if __name__ == '__main__':
    main()
