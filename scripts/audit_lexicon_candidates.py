#!/usr/bin/env python3
"""Print a bounded review sample of low-weight active three-character entries.

This is an audit aid only. It never edits dictionaries, and absence from a
reference corpus is not treated as evidence that a term is invalid.
"""
from __future__ import annotations

import argparse
import csv
import random
from collections import defaultdict
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
DICT_DIR = ROOT / "sbzr.chrome.extension" / "dicts"
ACTIVE_DICTS = (
    "base.dict.yaml",
    "sbzr.full.dict.yaml",
    "sbzr.common-frequency.dict.yaml",
    "sbzr.core-rank.dict.yaml",
    "sbzr.core-twochar.dict.yaml",
    "sbzr.gap-highfreq.dict.yaml",
    "sbzr.single.dict.yaml",
    "sbzr.len1.dict.yaml",
    "sbzr.len1.full.dict.yaml",
    "sbzr.extended.diming.dict.yaml",
    "sbzr.extended.japan.dict.yaml",
    "sbzr.extended.duoyin.dict.yaml",
    "sbzr.extended.shici.dict.yaml",
    "sbzr.extended.wuzhong.dict.yaml",
    "sbzr.rimeice.1-2字.dict.yaml",
    "chengyu.dict.yaml",
)
ACTIVE_ROOT = ("sbzr_common34.dict.yaml", "sbzr_extra.dict.yaml")
PROTECTED = {
    "sbzr.shortcut.dict.yaml", "sbzr.userdb.dict.yaml",
    "sbzr.userdb.full.dict.yaml", "sbzr.common-frequency.dict.yaml",
    "sbzr.core-rank.dict.yaml", "sbzr.extended.diming.dict.yaml",
    "sbzr.extended.japan.dict.yaml", "chengyu.dict.yaml",
}
EXTERNAL = ROOT / "analysis/wordfreq-external/external_comparison.tsv"


def rows(path: Path):
    body = False
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip() == "...":
            body = True
            continue
        if body and line and not line.startswith("#") and "\t" in line:
            cols = line.split("\t")
            if len(cols) >= 3:
                try:
                    yield cols[0], cols[1], int(cols[2])
                except ValueError:
                    pass


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--seed", type=int, default=2471,
                        help="fixed random seed for a reproducible review sample")
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be positive")

    found = defaultdict(list)
    protected = set()
    for path in [*(DICT_DIR / name for name in ACTIVE_DICTS), *(ROOT / name for name in ACTIVE_ROOT)]:
        if not path.exists():
            continue
        name = path.name
        for text, code, weight in rows(path):
            if not re.fullmatch(r"[\u4e00-\u9fff]{3}", text):
                continue
            found[text].append((name, code, weight))
            if name in PROTECTED:
                protected.add(text)

    evidence = defaultdict(dict)
    if EXTERNAL.exists():
        with EXTERNAL.open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f, delimiter="\t"):
                if row["source"] in ("SUBTLEX-CH", "CppJieba"):
                    evidence[row["text"]][row["source"]] = row["external_rank"]

    candidates = []
    for text, entries in found.items():
        if text in protected:
            continue
        weight = max(entry[2] for entry in entries)
        if weight <= 2200:
            candidates.append((text, weight, len(entries), ",".join(sorted({e[0] for e in entries}))))
    candidates.sort(key=lambda item: (-item[1], item[0]))
    sample = random.Random(args.seed).sample(candidates, min(args.limit, len(candidates)))

    print("text\tmax_weight\tactive_rows\tactive_sources\tSUBTLEX_rank\tCppJieba_rank")
    for text, weight, count, sources in sample:
        refs = evidence.get(text, {})
        print(f"{text}\t{weight}\t{count}\t{sources}\t{refs.get('SUBTLEX-CH', '')}\t{refs.get('CppJieba', '')}")
    print(f"# candidates={len(candidates)} sample_rows={len(sample)} seed={args.seed}; corpus absence is not a deletion rule")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
