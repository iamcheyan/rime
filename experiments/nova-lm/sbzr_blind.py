#!/usr/bin/env python3
"""Build fixed SBZR replay samples and an isolated frequency-only experiment."""
import argparse
import bz2
from collections import Counter
import hashlib
import math
from pathlib import Path
import re
import runpy

import jieba

ROOT = Path(__file__).resolve().parents[2]
HAN = r'[\u4e00-\u9fff]'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('tatoeba', 'article', 'output'):
        p.add_argument(name, type=Path)
    p.add_argument('--trial', type=Path, help='existing external sandbox to reweight')
    p.add_argument('--seed', default='sbzr-replay-v1', help='deterministic sample order')
    p.add_argument('--exclude', action='append', type=Path, default=[], help='previous cases.tsv')
    args = p.parse_args()
    args.output.mkdir()
    helper = runpy.run_path(str(ROOT / 'scripts/add-shortcut-word.py'))
    charmap = helper['load_char_map']()
    derive = helper['derive_sbzr_code']
    seen = set()
    excluded = set()
    for path in args.exclude:
        for line in path.read_text(encoding='utf-8').splitlines():
            if line and not line.startswith('#'):
                _, keys, text = line.split('\t')
                seen.add(keys)
                excluded.add(text)
    thresholds = {'chat': (6, 20), 'article': (12, 65)}

    def samples(name, sentences, count):
        rows = []
        low, high = thresholds[name]
        for text in sentences:
            if text in excluded or not low <= len(text) <= high or any(c not in charmap for c in text):
                continue
            words = [piece for w in jieba.cut(text, HMM=False) for piece in (list(w) if len(w) > 4 else [w])]
            keys = ''.join(derive(w, charmap) for w in words)
            if keys in seen:
                continue
            seen.add(keys)
            rows.append((name, keys, text))
            if len(rows) == count:
                break
        return rows

    with bz2.open(args.tatoeba, 'rt', encoding='utf-8') as src:
        corpus = sorted({re.sub(r'[。！？]$', '', row.rstrip().split('\t', 2)[-1]) for row in src},
                        key=lambda text: hashlib.sha256((args.seed + ':' + text).encode()).digest())
    article = re.sub(r'```.*?```', '', args.article.read_text(encoding='utf-8'), flags=re.S)
    article = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', article)
    passages = re.findall(rf'{HAN}(?:{HAN}|[，、；：])*{HAN}(?=[。！？])', article)
    paragraphs = [re.sub(r'[，、；：]', '', s) for s in passages]
    paragraphs += re.findall(HAN + r'{12,65}', article)
    rows = samples('chat', corpus, 200) + samples('article', paragraphs, 60)
    (args.output / 'cases.tsv').write_text(''.join('\t'.join(row) + '\n' for row in rows), encoding='utf-8')
    (args.output / 'keys.txt').write_text(''.join(k+'\n' for _, k, _ in rows), encoding='utf-8')
    (args.output / 'full.keys').write_text(''.join(''.join(charmap[c] for c in text) + '\n'
                                                       for _, _, text in rows), encoding='utf-8')
    print(Counter(g for g, _, _ in rows))
    if args.trial:
        trial = args.trial.resolve()
        if trial.is_relative_to(ROOT) or ROOT.is_relative_to(trial):
            p.error('trial must be isolated from live Rime')
        # Use only Jieba's built-in prior; no replay text enters the weights.
        # Adjust exact two-character entries only; leave shortcut/user tables alone.
        changed = 0
        for name in ('sbzr.common-frequency', 'sbzr.core-twochar', 'base'):
            path = trial / 'sbzr.chrome.extension/dicts' / (name + '.dict.yaml')
            if path.is_symlink() or not path.resolve().is_relative_to(trial):
                p.error(f'{path}: unsafe sandbox path')
            lines = path.read_text(encoding='utf-8').splitlines()
            for i, line in enumerate(lines):
                fields = line.split('\t')
                if len(fields) != 3:
                    continue
                text, key, weight = fields
                if (not re.fullmatch(HAN + '{2}', text) or not re.fullmatch('[a-z]{4}', key)
                        or not weight.isdigit() or not 3000 <= int(weight) <= 10000):
                    continue
                freq = jieba.dt.FREQ.get(text, 0)
                if freq < 150:
                    continue
                bump = min(1.55, 1 + .16 * math.log(freq / 150))
                new_weight = round(int(weight) * bump)
                if new_weight != int(weight):
                    lines[i] = f'{text}\t{key}\t{new_weight}'
                    changed += 1
            path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
        print('reweighted rows:', changed)


if __name__ == '__main__':
    main()
