#!/usr/bin/env python3
"""Convert Rinna GPT-2 weights to GGUF while retaining their SentencePiece vocab."""
import argparse
import runpy
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--llama-source', type=Path, required=True)
    parser.add_argument('--model-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    llama = args.llama_source.resolve()
    model = args.model_dir.resolve()
    spm = model / 'spiece.model'
    if not spm.is_file():
        raise SystemExit(f'Missing SentencePiece model: {spm}')
    target = model / 'tokenizer.model'
    if not target.exists():
        target.symlink_to(spm)
    sys.path.insert(0, str(llama))
    from conversion.gpt2 import GPT2Model
    GPT2Model.set_vocab = lambda self: self._set_vocab_sentencepiece()
    script = llama / 'convert_hf_to_gguf.py'
    sys.argv = [str(script), str(model), '--outfile', str(args.output.resolve()), '--outtype', 'f16']
    runpy.run_path(str(script), run_name='__main__')


if __name__ == '__main__':
    main()
