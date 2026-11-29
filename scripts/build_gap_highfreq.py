#!/usr/bin/env python3
"""Build the SBZR high-frequency gap layer from pinned contextual Rime Ice pinyin."""
import argparse
from collections import Counter
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re
import subprocess

from freeze_lexicon_quality import DICT, ROOT
from gen_sbzr_dict import word_to_code

EVIDENCE = ROOT / 'analysis/lexicon-quality'
NAME = 'sbzr.chrome.extension/dicts/sbzr.gap-highfreq'
CORE = NAME.replace('gap-highfreq', 'core-rank') + '.dict.yaml'
STAGE1 = {'A1', 'A2', 'A3', 'A4', 'A5', 'A6', 'A9', 'A10', 'A11', 'A12', 'A13', 'B1', 'B2', 'B6'}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(word, pinyin):
    if len(word) != len(pinyin.split()):
        return None
    code = word_to_code(pinyin)
    return code if code and re.fullmatch('[a-z]{4}', code) else None


def eligible(data, existing):
    counts = Counter()
    records = []
    for line in data.decode('utf-8').split('\n...\n', 1)[1].splitlines():
        if not line or line.startswith('#'):
            continue
        cols = line.split('\t')
        if len(cols) < 2 or not cols[1].strip() or cols[1].isdecimal():
            counts['without_pinyin'] += 1
            continue
        if len(cols) != 3 or not re.fullmatch('[0-9]+', cols[2]) or not 2 <= len(cols[0]) <= 4:
            counts['other_length_or_format'] += 1
            continue
        word, pinyin, weight = cols
        if word in existing:
            counts['existing_surface'] += 1
            continue
        code = encode(word, pinyin)
        if code is None:
            counts['encode_failed'] += 1
            continue
        records.append((word, code, int(weight)))
    return sorted(records, key=lambda row: -row[2]), counts


def select(records, explicit_threshold=None):
    # Stable sort preserves the upstream row order for tied weights.
    by_word = {}
    for word, _, weight in records:
        by_word.setdefault(word, weight)
    if len(by_word) < 3000:
        raise ValueError('fewer than 3000 eligible surfaces')
    threshold = list(by_word.values())[2999] if explicit_threshold is None else explicit_threshold
    qualified = [word for word, w in by_word.items() if w >= threshold]
    if len(qualified) < 3000:
        raise ValueError('threshold would violate the 3000-surface gate')
    words = set(qualified[:8000])
    # Retain all qualifying contextual codes, at the best source weight per pair.
    pairs = {}
    for word, code, weight in records:
        if word in words and weight >= threshold:
            pairs.setdefault((word, code), weight)
    return threshold, pairs, len(qualified)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--ice-clone', type=Path, required=True)
    p.add_argument('--stage1-snapshot', type=Path, required=True)
    p.add_argument('--encoder-audit', type=Path, required=True)
    p.add_argument('--sources', choices=('base.dict.yaml',), default='base.dict.yaml')
    p.add_argument('--min-weight', type=int, help='override the automatically maximal threshold, within the task gates')
    args = p.parse_args()
    pin = json.loads((EVIDENCE/'baseline-manifest.json').read_text(encoding='utf-8'))
    snapshot_bytes = args.stage1_snapshot.read_bytes()
    snapshot = json.loads(snapshot_bytes)
    core_sha = sha((ROOT/CORE).read_bytes())
    if snapshot.get('stage') != 1 or snapshot['provenance'].get('core_rank_sha256') != core_sha or any(
            snapshot['checks'].get(g, {}).get('status') != 'PASS' for g in STAGE1):
        p.error('need a successful stage-1 snapshot for this exact core layer')
    base_path = str((DICT/'base.dict.yaml').relative_to(ROOT))
    base = (ROOT/base_path).read_bytes()
    evidence = json.loads(args.encoder_audit.read_text(encoding='utf-8'))
    if (evidence['ice_commit'] != pin['rime_ice'] or evidence['ice_base_sha256'] != pin['rime_ice_base_sha256']
            or evidence['sbzr_base_sha256'] != sha(base) or evidence['checked'] != 50 or evidence['matches'] < 48):
        p.error('encoder audit did not pass for the frozen inputs')
    ice = subprocess.check_output(['git', '-C', args.ice_clone, 'show', f'{pin["rime_ice"]}:cn_dicts/{args.sources}'])
    if sha(ice) != pin['rime_ice_base_sha256']:
        p.error('Rime Ice source checksum mismatch')
    # Read only the public active base tables pinned before stage 1. The core
    # layer does not add surfaces; using the originals also makes reruns stable.
    existing = set()
    for name, expected in pin['source_sha256'].items():
        if 'userdb' in name or name.startswith('sync/'):
            p.error(f'forbidden baseline source: {name}')
        obj = subprocess.check_output(['git', '-C', ROOT, 'show', f'{pin["rime_base"]}:{name}'])
        if sha(obj) != expected:
            p.error(f'baseline checksum mismatch: {name}')
        existing.update(row[0] for row in csv.reader(io.StringIO(obj.decode('utf-8').split('\n...\n', 1)[1]),
                                                    delimiter='\t', quoting=csv.QUOTE_NONE)
                        if len(row) >= 2 and row[0] and not row[0].startswith('#'))
    frozen_path = EVIDENCE/'missing-frozen.tsv'
    frozen = list(csv.DictReader(io.StringIO(frozen_path.read_text(encoding='utf-8')), delimiter='\t'))
    records, counts = eligible(ice, existing)
    threshold, pairs, eligible_before_cap = select(records, args.min_weight)
    failed = []
    for row in frozen:
        word, pinyin = row['text'], row['pinyin']
        code = encode(word, pinyin)
        if code is None:
            failed.append({'text': word, 'pinyin': pinyin, 'status': 'encode_failed'})
        elif (word, code) not in pairs:
            p.error(f'valid frozen entry excluded by selection: {word}/{code}')
    lo, hi = min(pairs.values()), max(pairs.values())
    low_log, high_log = math.log1p(lo), math.log1p(hi)

    def weight(n):
        return 6000 + round(1999*(math.log1p(n)-low_log)/(high_log-low_log)) if hi > lo else 6000

    data = (f'# Derived from iDvel/rime-ice cn_dicts/base.dict.yaml at {pin["rime_ice"]}.\n'
            '# Upstream license: GPL-3.0, https://github.com/iDvel/rime-ice/blob/main/LICENSE\n'
            '# Generated by scripts/build_gap_highfreq.py using gen_sbzr_dict.word_to_code.\n'
            f'---\nname: {NAME}\nversion: "1"\nsort: by_weight\nuse_preset_vocabulary: false\n'
            'columns:\n  - text\n  - code\n  - weight\n...\n'
            + ''.join(f'{w}\t{c}\t{weight(n)}\n' for (w,c),n in pairs.items())).encode('utf-8')
    path = ROOT/(NAME + '.dict.yaml')
    path.write_bytes(data)
    manifest = dict(command='python3 scripts/build_gap_highfreq.py --sources base.dict.yaml --ice-clone "$ICE" '
                    '--encoder-audit "$AUDIT/encoder-audit.json" --stage1-snapshot "$STAGE1"'
                    + (f' --min-weight {args.min_weight}' if args.min_weight is not None else ''),
                    source=args.sources, ice_commit=pin['rime_ice'], ice_sha256=sha(ice),
                    input_sha256={'stage1_snapshot': sha(snapshot_bytes), 'core_rank': core_sha,
                                  'missing_frozen': sha(frozen_path.read_bytes()), 'base': sha(base),
                                  'encoder': sha((ROOT/'scripts/gen_sbzr_dict.py').read_bytes()),
                                  'encoder_audit': sha(args.encoder_audit.read_bytes())},
                    sha256=sha(data), rows=len(pairs), surfaces=len({w for w,c in pairs}), threshold=threshold,
                    eligible_before_cap=eligible_before_cap, total_eligible_rows=len(records), skipped=dict(counts),
                    weight_range=[weight(lo),weight(hi)], raw_weight_range=[lo,hi],
                    formula='6000 + round(1999 * (log1p(w)-log1p(lo))/(log1p(hi)-log1p(lo))); constant 6000 if hi == lo',
                    frozen_encode_failed=failed)
    (EVIDENCE/'gap-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'gap: {manifest["surfaces"]} new surfaces, {len(pairs)} pairs, threshold={threshold}, frozen encode failures={len(failed)}')


if __name__ == '__main__':
    main()
