#!/usr/bin/env python3
"""Apply reviewed removals and weight caps across active dictionary views.

Only explicit manifest entries are changed. Heuristic candidates are never
deleted or reweighted automatically. Inactive source tables are left intact.
"""
from __future__ import annotations

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DICT_DIR = ROOT / "sbzr.chrome.extension" / "dicts"
MANIFEST = ROOT / "analysis" / "lexicon-cleanup-reviewed.tsv"
DEMOTIONS = ROOT / "analysis" / "lexicon-cleanup-demotions.tsv"
CORRECTIONS = ROOT / "analysis" / "lexicon-cleanup-corrections.tsv"
ACTIVE_FILES = (
    ROOT / "sbzr_common34.dict.yaml",
    ROOT / "sbzr_extra.dict.yaml",
    DICT_DIR / "base.dict.yaml",
    DICT_DIR / "sbzr.full.dict.yaml",
    DICT_DIR / "sbzr_pinyin.dict.yaml",
    DICT_DIR / "sbzr.extended.duoyin.dict.yaml",
)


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


def load_demotions(path: Path) -> dict[str, int]:
    result: dict[str, int] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        cols = line.split("\t")
        result[cols[0].strip()] = int(cols[1])
    return result


def load_corrections(path: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        cols = line.split("\t")
        if len(cols) < 2:
            raise ValueError(f"invalid correction row: {line}")
        source, target = cols[:2]
        if not source or not target or source == target:
            raise ValueError(f"invalid correction mapping: {line}")
        result[source] = target
    return result


def clean_file(path: Path, terms: set[str], demotions: dict[str, int], corrections: dict[str, str], dry_run: bool) -> tuple[int, int, int, int]:
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    removed = 0
    demoted = 0
    corrected = 0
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
            cols = line.rstrip("\r\n").split("\t")
            if text in corrections and len(cols) >= 2:
                cols[0] = corrections[text]
                text = cols[0]
                corrected += 1
                line = "\t".join(cols) + ("\r\n" if line.endswith("\r\n") else "\n")
            if text in demotions:
                if len(cols) >= 3:
                    try:
                        weight = int(cols[2])
                    except ValueError:
                        pass
                    else:
                        cap = demotions[text]
                        if weight > cap:
                            cols[2] = str(cap)
                            line = "\t".join(cols) + ("\r\n" if line.endswith("\r\n") else "\n")
                            demoted += 1
        out.append(line)
    if (removed or demoted or corrected) and not dry_run:
        path.write_text("".join(out), encoding="utf-8")
    return found, removed, demoted, corrected


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--demotions", type=Path, default=DEMOTIONS)
    parser.add_argument("--corrections", type=Path, default=CORRECTIONS)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    terms = load_manifest(args.manifest)
    demotions = load_demotions(args.demotions)
    corrections = load_corrections(args.corrections)
    total = 0
    total_demoted = 0
    total_corrected = 0
    touched = 0
    for path in ACTIVE_FILES:
        found, removed, demoted, corrected = clean_file(path, terms, demotions, corrections, args.dry_run)
        if found or demoted or corrected:
            touched += 1
            total += removed
            total_demoted += demoted
            total_corrected += corrected
            print(f"{path.relative_to(ROOT)}\tremoved={removed}\tdemoted={demoted}\tcorrected={corrected}")
    print(f"reviewed_terms={len(terms)} demotion_terms={len(demotions)} correction_terms={len(corrections)} files_touched={touched} rows_removed={total} rows_demoted={total_demoted} rows_corrected={total_corrected}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
