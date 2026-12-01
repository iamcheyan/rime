#!/usr/bin/env python3
"""Apply reviewed Chinese lexicon removals across generated dictionary views.

This intentionally only removes terms listed in an explicit reviewed manifest;
heuristic candidates are reported separately and never deleted automatically.
"""
from __future__ import annotations

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DICT_DIR = ROOT / "sbzr.chrome.extension" / "dicts"
MANIFEST = ROOT / "analysis" / "lexicon-cleanup-reviewed.tsv"
DEFAULT_FILES = sorted(DICT_DIR.glob("*.dict.yaml"))


def load_manifest(path: Path) -> set[str]:
    terms: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        term = line.split("\t", 1)[0].strip()
        if term:
            terms.add(term)
    return terms


def clean_file(path: Path, terms: set[str], dry_run: bool) -> tuple[int, int]:
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    removed = 0
    found = 0
    out: list[str] = []
    body = False
    for line in lines:
        if line.strip() == "...":
            body = True
            out.append(line)
            continue
        if body and line and not line.startswith("#") and "\t" in line:
            text = line.split("\t", 1)[0]
            if text in terms:
                found += 1
                removed += 1
                continue
        out.append(line)
    if removed and not dry_run:
        path.write_text("".join(out), encoding="utf-8")
    return found, removed


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    terms = load_manifest(args.manifest)
    total = 0
    touched = 0
    for path in DEFAULT_FILES:
        found, removed = clean_file(path, terms, args.dry_run)
        if found:
            touched += 1
            total += removed
            print(f"{path.relative_to(ROOT)}\t{removed}")
    print(f"reviewed_terms={len(terms)} files_touched={touched} rows_removed={total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
