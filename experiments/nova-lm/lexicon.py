#!/usr/bin/env python3
"""Convert an opt-in, bounded subset of the Wanxiang table used by Nova."""
import argparse
from collections import Counter
import hashlib
from pathlib import Path
import re
import runpy
import zipfile

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('archive', type=Path)
p.add_argument('output', type=Path)
p.add_argument('--limit', type=int, default=500)
a = p.parse_args()
root = Path(__file__).resolve().parents[2]
if not 1 <= a.limit <= 2000 or a.output.resolve().is_relative_to(root):
    p.error('use a limit of 1–2000 and put the generated table outside the repo')
with a.archive.open('rb') as f:
    if hashlib.file_digest(f, 'sha256').hexdigest() != 'cd4ce8e745fbedd5a269f80e92023a7f88e8a994e8ded26b2192e8e0a4e5e644':
        p.error('expected the pinned Wanxiang v18.1.8 zrm-fuzhu archive')
helper = runpy.run_path(str(root / 'scripts/add-shortcut-word.py'))
chars = helper['load_char_map']()
known, codes = set(), Counter()
for table in re.findall(r'^  - (sbzr\.chrome\.extension/\S+)$', (root / 'sbzr.dict.yaml').read_text(), re.M):
    with (root / (table + '.dict.yaml')).open() as f:
        for line in f:
            cols = line.rstrip('\n').split('\t')
            if len(cols) >= 2 and not cols[0].startswith('#'):
                known.add(cols[0]); codes[cols[1]] += 1
with zipfile.ZipFile(a.archive) as z:
    source = z.read('dicts/jichu.pro.dict.yaml').decode().splitlines()
reads, freq = {}, {}
for line in source:
    row = line.split('\t')
    if len(row) != 3 or not re.fullmatch('[一-龥]{2,4}', row[0]) or not row[2].isdigit():
        continue
    word, reading, weight = row
    if word in known or not all(c in chars for c in word):
        continue
    syllables = tuple(s.split(';')[0] for s in reading.split())
    if len(syllables) != len(word):
        continue
    reads.setdefault(word, set()).add(syllables)
    freq[word] = max(freq.get(word, 0), int(weight))
entries = []
used = set()
for word in sorted(freq, key=lambda w: (-freq[w], w)):
    if len(reads[word]) != 1:
        continue  # ambiguous in the source: don't manufacture variants
    code = helper['derive_sbzr_code'](word, chars)
    if not code or not re.fullmatch('[a-z]{4}', code) or codes[code] > 3 or code in used:
        continue
    used.add(code)
    entries.append((word, code))
    if len(entries) == a.limit:
        break
with a.output.open('x') as f:
    f.write('# Adapted from rime-wanxiang jichu.pro v18.1.8 (CC BY 4.0)\n'
            '# https://github.com/amzxyz/rime-wanxiang | https://creativecommons.org/licenses/by/4.0/\n'
            '# Filtered and recoded using the SBZR canonical-character rules.\n'
            '---\nname: sbzr_nova_extra\nversion: "1"\nsort: by_weight\nuse_preset_vocabulary: false\n...\n')
    for word, code in entries:
        f.write(f'{word}\t{code}\t100\n')
print(f'{len(entries)} entries; {sum(bool(codes[c]) for _, c in entries)} existing full-code collisions')
