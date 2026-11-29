#!/usr/bin/env python3
"""Freeze explicitly reviewed kana/reference fixtures before decoding.

Input JSONL: id, group (daily/long), kana, answers (list), reviewed (true).
Does not infer readings, consult candidates, or silently accept unreviewed rows.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

from ajimee import PUNCT, romaji


def compile_rows(rows, minimum_daily=200, minimum_long=60):
    groups = {'daily': [], 'long': []}
    seen_ids, seen_keys = set(), set()
    for number, row in enumerate(rows, 1):
        if set(row) != {'id', 'group', 'kana', 'answers', 'reviewed'}:
            raise ValueError(f'row {number}: incorrect fields')
        name, group, kana, answers = (row[k] for k in ('id', 'group', 'kana', 'answers'))
        if not isinstance(name, str) or not re.fullmatch('[a-z0-9_-]+', name) or name in seen_ids:
            raise ValueError(f'row {number}: invalid or duplicate id')
        seen_ids.add(name)
        if group not in groups or row['reviewed'] is not True:
            raise ValueError(f'{name}: group invalid or explicit reading/reference review missing')
        if not isinstance(kana, str) or not re.fullmatch('[ァ-ヺー]+', kana):
            raise ValueError(f'{name}: provide explicit punctuation-free katakana')
        if not isinstance(answers, list) or not answers or any(
            not isinstance(s, str) or not s or PUNCT.search(s) or '|' in s or
            any(ord(c) < 32 for c in s) for s in answers
        ) or len(set(answers)) != len(answers):
            raise ValueError(f'{name}: invalid or duplicate answers')
        keys = romaji(kana)
        if keys in seen_keys:
            raise ValueError(f'{name}: reading duplicates another fixture')
        seen_keys.add(keys)
        groups[group].append((name, keys, answers))
    if len(groups['daily']) < minimum_daily or len(groups['long']) < minimum_long:
        raise ValueError(f'need at least {minimum_daily} daily and {minimum_long} long cases')
    return groups


def load_extra(path, start=81, group='daily'):
    rows = []
    for line in path.read_text(encoding='utf-8').splitlines():
        if not line or line.startswith('#'):
            continue
        kana, answers = line.split('\t')
        rows.append(dict(id=f'{group}-v2-{start + len(rows):03}', group=group,
                         kana=kana, answers=answers.split('|'), reviewed=True))
    return rows


def freeze(source, destination, daily_extra=None, long_extra=None):
    raw = source.read_bytes()
    rows = [json.loads(line) for line in raw.decode('utf-8').splitlines() if line]
    if daily_extra:
        rows.extend(load_extra(daily_extra))
    if long_extra:
        rows.extend(load_extra(long_extra, start=1, group='long'))
    groups = compile_rows(rows)
    if destination.exists():
        raise ValueError('destination already exists; do not replace a frozen suite')
    destination.mkdir(parents=True)
    hashes = {'source_sha256': hashlib.sha256(raw).hexdigest(), 'files': {}}
    if daily_extra:
        hashes['daily_extra_sha256'] = hashlib.sha256(daily_extra.read_bytes()).hexdigest()
    if long_extra:
        hashes['long_extra_sha256'] = hashlib.sha256(long_extra.read_bytes()).hexdigest()
    for group, cases in groups.items():
        data = ''.join(f'{keys}\t{"|".join(answers)}\n' for _, keys, answers in cases).encode()
        (destination / (group + '.tsv')).write_bytes(data)
        hashes['files'][group + '.tsv'] = {'sha256': hashlib.sha256(data).hexdigest(), 'cases': len(cases)}
    (destination / 'provenance.json').write_text(json.dumps(hashes, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(hashes))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--daily-extra', type=Path, help='explicitly reviewed kana/reference TSV, IDs start at 81')
    parser.add_argument('--long-extra', type=Path, help='explicitly reviewed long-reading TSV, IDs start at 1')
    args = parser.parse_args()
    try:
        freeze(args.source, args.destination, args.daily_extra, args.long_extra)
    except (ValueError, KeyError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
