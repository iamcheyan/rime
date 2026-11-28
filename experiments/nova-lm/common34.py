#!/usr/bin/env python3
"""Generate a bounded, additive SBZR three/four-character vocabulary."""
import argparse
from collections import Counter, defaultdict
import hashlib
import re
import runpy
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[2]
NAME = 'sbzr_nova_common34'
DIGEST = 'cd4ce8e745fbedd5a269f80e92023a7f88e8a994e8ded26b2192e8e0a4e5e644'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--per-length', type=int, default=1000)
    a = p.parse_args()
    if not 1 <= a.per_length <= 5000:
        p.error('--per-length must be 1–5000')
    with a.archive.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != DIGEST:
            p.error('expected the pinned Wanxiang v18.1.8 zrm-fuzhu archive')
    helper = runpy.run_path(str(ROOT / 'scripts/add-shortcut-word.py'))
    chars = helper['load_char_map']()
    derive = helper['derive_sbzr_code']
    existing = defaultdict(set)
    known = set()
    for table in re.findall(r'^  - (sbzr\S+)$', (ROOT / 'sbzr_nova.dict.yaml').read_text(), re.M):
        if table == NAME:
            continue
        with (ROOT / (table + '.dict.yaml')).open() as f:
            for line in f:
                cols = line.rstrip('\n').split('\t')
                if len(cols) >= 2 and re.fullmatch('[a-z]{4,8}', cols[1]) and not cols[0].startswith('#'):
                    existing[cols[1]].add(cols[0])
                    known.add(cols[0])
    readings, freq = defaultdict(set), Counter()
    with zipfile.ZipFile(a.archive) as z, z.open('dicts/jichu.pro.dict.yaml') as f:
        for raw in f:
            row = raw.decode().rstrip().split('\t')
            if len(row) != 3 or not re.fullmatch('[\u4e00-\u9fff]{3,4}', row[0]) or not row[2].isdigit():
                continue
            word, reading, weight = row
            syllables = tuple(s.split(';')[0] for s in reading.split())
            if len(syllables) == len(word) and all(c in chars for c in word):
                readings[word].add(syllables)
                freq[word] = max(freq[word], int(weight))
    added = Counter()
    stats = Counter()
    with a.output.open('x') as out:
        out.write('# Adapted from rime-wanxiang jichu.pro v18.1.8 (CC BY 4.0)\n'
                  '# https://github.com/amzxyz/rime-wanxiang | https://creativecommons.org/licenses/by/4.0/\n'
                  '# Frequency-filtered and recoded with the SBZR canonical-character rules.\n'
                  f'---\nname: {NAME}\nversion: "1"\nsort: by_weight\nuse_preset_vocabulary: false\n...\n')
        for word in sorted(freq, key=lambda word: (-freq[word], word)):
            size = len(word)
            if freq[word] < 100 or added[size] >= a.per_length or len(readings[word]) != 1:
                continue
            short = derive(word, chars)
            full = ''.join(chars[ch] for ch in word)
            if not re.fullmatch('[a-z]{4}', short) or not re.fullmatch(f'[a-z]{{{2*size}}}', full):
                continue
            codes = [c for c in (short, full) if word not in existing[c] and len(existing[c]) <= (4 if c == short else 1)]
            if not codes:
                continue
            stats['new_words'] += word not in known
            for code in codes:
                # Avoid directly overriding existing entries; new terms still serve as alternatives.
                weight = 100 if existing[code] else 400
                out.write(f'{word}\t{code}\t{weight}\n')
                stats['short' if code == short else 'full'] += 1
                stats['collision'] += bool(existing[code])
                existing[code].add(word)
            added[size] += 1
    print(f'3-character={added[3]} 4-character={added[4]} {dict(stats)}')


if __name__ == '__main__':
    main()
