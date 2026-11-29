#!/usr/bin/env python3
"""Freeze clause probes from the three pinned Wikisource pages, before replay."""
import argparse
import csv
import re
import subprocess
import sys
from pathlib import Path

from bs4 import BeautifulSoup
from pypinyin import lazy_pinyin

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from gen_sbzr_dict import syllable_to_pair

ARTICLES = {
    'beiying': ('背影', 2570094, 'dev'),
    'hetang': ('荷塘月色', 2570152, 'dev'),
    'kongyiji': ('孔乙己', 2605389, 'holdout'),
}


def clauses(file, oldid):
    html = file.read_text(encoding='utf-8')
    if not re.search(rf'"wgRevisionId":{oldid}\b', html):
        raise ValueError(f'{file}: expected Wikipedia-family revision {oldid}')
    body = BeautifulSoup(html, 'html.parser').select_one('.mw-parser-output')
    for ref in body.select('sup.reference'):
        ref.decompose()
    text = '\n'.join(p.get_text().replace('\u200b', '') for p in body.select('p'))
    simplified = subprocess.run(['opencc', '-c', 't2s.json'], input=text, text=True,
                                capture_output=True, check=True).stdout
    for chunk in re.findall(r'[\u4e00-\u9fff]+', simplified):
        if 4 <= len(chunk) <= 12:
            yield chunk


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pages', type=Path, help='directory with pinned article HTML files')
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, delimiter='\t', lineterminator='\n')
    writer.writerow(['split', 'source', 'revision', 'code', 'target'])
    seen = set()
    for name, (title, revision, split) in ARTICLES.items():
        accepted = 0
        for chunk in clauses(args.pages / f'{name}.html', revision):
            syllables = lazy_pinyin(chunk, v_to_u=False)
            pairs = [syllable_to_pair(s) for s in syllables]
            if len(pairs) != len(chunk) or any(p is None for p in pairs):
                continue
            code = ''.join(''.join(p) for p in pairs)
            if code in seen:
                continue
            seen.add(code)
            writer.writerow([split, title, revision, code, chunk])
            accepted += 1
            if accepted == 18:
                break
        if accepted != 18:
            raise ValueError(f'{name}: only {accepted} encodable clauses')


if __name__ == '__main__':
    main()
