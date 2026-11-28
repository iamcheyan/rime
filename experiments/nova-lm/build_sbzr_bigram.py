#!/usr/bin/env python3
"""Build local character n-gram priors, excluding supplied replay texts."""
import argparse
import bz2
from collections import Counter
import math
from pathlib import Path
import re

HAN = re.compile(r'[\u4e00-\u9fff]+')


def conditional_prior(pairs, marginals):
    """Interpolated log probabilities with a sparse exact backoff representation."""
    total = sum(marginals.values())
    norm = total + 20992  # U+4E00..U+9FFF, one pseudocount per character
    histories = Counter()
    for gram, count in pairs.items():
        histories[gram[:-1]] += count
    values = {char: math.log((count + 1) / norm) for char, count in marginals.items()}
    values['?'] = -math.log(norm)
    for history, count in histories.items():
        mass = 12 if len(history) == 1 else 8
        values['~' + history] = math.log(mass / (mass + count))
    for gram, count in sorted(pairs.items(), key=lambda item: (len(item[0]), item[0])):
        history, char = gram[:-1], gram[-1]
        backoff = values[char]
        if len(history) == 2:
            backoff = values.get(gram[1:], backoff + values.get('~' + history[-1], 0))
        mass = 12 if len(history) == 1 else 8
        values[gram] = math.log((count + mass * math.exp(backoff)) / (histories[history] + mass))
    return values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source', 'cases', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--exclude', action='append', type=Path, default=[])
    parser.add_argument('--trigrams', action='store_true')
    parser.add_argument('--conditional', action='store_true', help='write interpolated character log probabilities')
    parser.add_argument('--association', action='store_true', help='discount frequency-only rewards using marginal character counts')
    parser.add_argument('--words', action='store_true', help='include Jieba word transitions')
    parser.add_argument('--written', action='append', type=Path, default=[], help='external Markdown training article')
    parser.add_argument('--written-weight', type=float, default=1.0)
    args = parser.parse_args()
    if args.conditional and (args.association or args.written or args.words):
        parser.error('--conditional cannot be combined with --association, --written or --words')
    if not 0 <= args.written_weight <= 1:
        parser.error('--written-weight must be between 0 and 1')
    excluded = set()
    for path in (args.cases, *args.exclude):
        excluded.update(''.join(HAN.findall(line.split('\t')[2])) for line in
                        path.read_text(encoding='utf-8').splitlines() if line and not line.startswith('#'))
    seen = set()
    pairs = Counter()
    marginals = Counter()
    words = Counter()
    if args.words:
        import jieba
    for line in bz2.open(args.source, 'rt', encoding='utf-8'):
        _, lang, text = line.rstrip('\n').split('\t', 2)
        parts = HAN.findall(text)
        key = ''.join(parts)
        if lang != 'cmn' or not key or key in excluded or key in seen:
            continue
        seen.add(key)
        for part in parts:
            marginals.update(part)
            pairs.update(a + b for a, b in zip(part, part[1:]))
            if args.words:
                tokens = list(jieba.cut(part, HMM=False))
                words.update(a + '|' + b for a, b in zip(tokens, tokens[1:]) if len(a) <= 4 and len(b) <= 4)
            if args.trigrams or args.conditional:
                pairs.update(a + b + c for a, b, c in zip(part, part[1:], part[2:]))
    # Keep source files separate from replay files. Skip exact matches and
    # fragments containing an excluded passage; avoid code and link URLs.
    written = Counter()
    written_seen = set()
    for path in args.written:
        text = path.read_text(encoding='utf-8')
        text = re.sub(r'```.*?```|`[^`\n]*`|<!--.*?-->', '', text, flags=re.S)
        text = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', text)
        for part in HAN.findall(text):
            if len(part) < 6 or part in written_seen or any(s and s in part for s in excluded):
                continue
            written_seen.add(part)
            written.update(a + b for a, b in zip(part, part[1:]))
            if args.trigrams:
                written.update(a + b + c for a, b, c in zip(part, part[1:], part[2:]))
    if args.association and args.written:
        parser.error('--association currently requires no --written articles')
    if args.conditional:
        with args.output.open('x', encoding='utf-8') as f:
            for key, score in sorted(conditional_prior(pairs, marginals).items()):
                print(key, round(score, 6), sep='\t', file=f)
        print(f'{len(seen)} distinct training sentences, {len(excluded)} exclusions')
        return
    total_chars = sum(marginals.values())
    # Bounded domain bonus; one article repeating a phrase cannot dominate.
    # Discount rare pairs. Score within and across words alike.
    with args.output.open('x', encoding='utf-8') as f:
        for pair in sorted(pairs.keys() | written.keys()):
            count, prose = pairs[pair], written[pair]
            if count >= 3 or (args.written_weight and prose >= 2):
                score = (math.log1p(count / 3) if count >= 3 else 0)
                if args.association:
                    # Discount rare coincidences, compare against independently
                    # sampled characters, and clip to avoid unbounded bonuses.
                    numerator = count * total_chars ** (len(pair) - 1)
                    denominator = math.prod(max(1, marginals[ch]) for ch in pair)
                    score = min(6.0, max(0.0, math.log(numerator / denominator))) * count / (count + 10)
                if prose >= 2:
                    score += args.written_weight * min(2.0, math.log1p(prose))
                print(pair, round(score, 4), sep='\t', file=f)
        for pair, count in sorted(words.items()):
            if count >= 3:
                print(pair, round(math.log1p(count / 3), 4), sep='\t', file=f)
    print(f'{len(seen)} distinct training sentences, {len(written_seen)} written runs, {len(excluded)} exclusions')


if __name__ == '__main__':
    main()
