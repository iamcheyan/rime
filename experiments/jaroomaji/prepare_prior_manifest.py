#!/usr/bin/env python3
"""Copy a Cymbidium artifact to a new experiment directory and attach verified priors."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil

PRIORS = {
    'pairs': ('Bletilla-v0.1-small.pairs.bin', 'b781f34fcb598244f8230bae80c5bea996b8d37a0fabffab0254e8b497c94976'),
    'words': ('Bletilla-v0.1-small.words.tsv', 'ed56c407ad4512954dee62b5b122901b1194272d32e39643f8b895adec27d110'),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('manifest', 'priors', 'destination'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--pair-weight', type=float, default=.25)
    parser.add_argument('--word-weight', type=float, default=0.)
    args = parser.parse_args()
    source = args.manifest.resolve()
    dest = args.destination.resolve()
    if dest.is_relative_to(source.parent) or dest.exists():
        parser.error('destination must be new and outside the source model directory')
    model = json.loads(source.read_text(encoding='utf-8'))
    model['rescore'] = {}
    files = []
    for (key, (name, checksum)), weight in zip(PRIORS.items(), (args.pair_weight, args.word_weight), strict=True):
        if not math.isfinite(weight) or not 0 <= weight <= 1:
            parser.error('weights must be finite and in [0, 1]')
        model['decode_defaults'][key[:-1] + '_weight'] = weight
        if not weight:
            continue
        path = args.priors / name
        with path.open('rb') as f:
            if hashlib.file_digest(f, 'sha256').hexdigest() != checksum:
                parser.error(f'unexpected SHA-256: {path}')
        files.append(path)
        model['rescore'][key] = name
    shutil.copytree(source.parent, dest)
    for path in files:
        with path.open('rb') as src, (dest / path.name).open('xb') as dst:
            shutil.copyfileobj(src, dst)
    manifest = dest / source.name
    manifest.write_text(json.dumps(model, indent=2) + '\n', encoding='utf-8')
    print(manifest)


if __name__ == '__main__':
    main()
