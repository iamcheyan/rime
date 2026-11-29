#!/usr/bin/env python3
"""Cross-check the existing encoder against the original SBZR base and pinned Rime Ice."""
import argparse
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess

from freeze_lexicon_quality import DICT, ROOT, rows
from gen_sbzr_dict import word_to_code

EVIDENCE = ROOT / 'analysis/lexicon-quality'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ice-clone', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path, help='new directory for the audit')
    args = parser.parse_args()
    pin = json.loads((EVIDENCE / 'baseline-manifest.json').read_text(encoding='utf-8'))
    ice = subprocess.check_output(['git', '-C', args.ice_clone, 'show',
                                   f'{pin["rime_ice"]}:cn_dicts/base.dict.yaml'])
    ice_sha = hashlib.sha256(ice).hexdigest()
    if ice_sha != pin['rime_ice_base_sha256']:
        parser.error('Rime Ice source differs from the frozen manifest')
    base_path = DICT / 'base.dict.yaml'
    base_sha = hashlib.sha256(base_path.read_bytes()).hexdigest()
    if base_sha != pin['source_sha256'][str(base_path.relative_to(ROOT))]:
        parser.error('SBZR base differs from the frozen baseline')
    codes = defaultdict(set)
    for row in rows(base_path):
        if len(row) >= 2:
            codes[row[0]].add(row[1])
    preferred = {}
    no_pinyin = 0
    body = False
    for line in ice.decode('utf-8').splitlines():
        if line.strip() == '...':
            body = True
        if not body or line.startswith('#'):
            continue
        fields = line.split('\t')
        if len(fields) < 2:
            continue
        word, pinyin = fields[:2]
        if not pinyin.strip() or re.fullmatch('[0-9]+', pinyin):
            no_pinyin += 1
            continue
        if word not in codes or not re.fullmatch('[a-z]+(?: +[a-z]+)*', pinyin.strip()):
            continue
        weight = int(fields[2]) if len(fields) >= 3 and re.fullmatch('[0-9]+', fields[2]) else 0
        if word not in preferred or weight > preferred[word][0]:
            preferred[word] = weight, pinyin.strip()
    overlap = sorted(preferred)
    step = len(overlap) // 50
    if not step:
        parser.error('need at least 50 surfaces for the encoder gate')
    checks = []
    for word in overlap[::step][:50]:
        weight, pinyin = preferred[word]
        code = word_to_code(pinyin)
        checks.append((word, pinyin, weight, code or '', '|'.join(sorted(codes[word])), int(code in codes[word])))
    passed = sum(row[-1] for row in checks)
    args.output.mkdir(parents=True, exist_ok=False)
    header = ['text', 'pinyin', 'ice_weight', 'generated_code', 'existing_codes', 'match']
    for name, subset in [('encoder-audit.tsv', checks), ('encoder-mismatch.tsv', [r for r in checks if not r[-1]])]:
        with (args.output / name).open('x', encoding='utf-8', newline='') as f:
            writer = csv.writer(f, delimiter='\t', lineterminator='\n')
            writer.writerow(header)
            writer.writerows(subset)
    manifest = {'ice_commit': pin['rime_ice'], 'ice_base_sha256': ice_sha, 'sbzr_base_sha256': base_sha,
                'policy': 'Highest integer weight context pinyin per surface; equal weights retain source order. Sort surfaces by Unicode; take first 50 at fixed floor(overlap/50) stride.',
                'overlap': len(overlap), 'step': step, 'checked': len(checks), 'matches': passed,
                'ignored_rows_without_pinyin': no_pinyin}
    (args.output / 'encoder-audit.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'encoder preflight: {passed}/50; overlap={len(overlap)}; fixed stride={step}; missing pinyin ignored={no_pinyin}')
    return int(passed < 48)


if __name__ == '__main__':
    raise SystemExit(main())
