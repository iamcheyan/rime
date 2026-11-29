#!/usr/bin/env python3
"""Score Japanese candidate strings with rinna/japanese-gpt2-small locally.

Usage: score_candidates.py [--context TEXT] CANDIDATE [CANDIDATE ...]
Each candidate is scored as the mean next-token log probability of its continuation.
No network access is needed when the model is already cached locally.
"""
import argparse
import os

os.environ.setdefault('HF_HUB_OFFLINE', '1')
os.environ.setdefault('TRANSFORMERS_OFFLINE', '1')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--context', default='', help='committed Japanese prefix used as context')
    parser.add_argument('candidates', nargs='+')
    args = parser.parse_args()

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    model_id = os.path.expanduser('~/.local/share/japanese-gpt2/model')
    tokenizer = AutoTokenizer.from_pretrained(model_id, use_fast=False, local_files_only=True)
    tokenizer.do_lower_case = True
    model = AutoModelForCausalLM.from_pretrained(model_id, local_files_only=True)
    model.eval()
    print(f'Loaded {model_id} ({sum(p.numel() for p in model.parameters()):,} parameters)', file=__import__('sys').stderr)

    prefix = tokenizer.encode(args.context, add_special_tokens=False)
    if not prefix:
        raise SystemExit('A non-empty --context is required to score a continuation.')
    rows = []
    with torch.inference_mode():
        for candidate in args.candidates:
            ids = tokenizer.encode(args.context + candidate, add_special_tokens=False)
            common = 0
            while common < min(len(prefix), len(ids)) and prefix[common] == ids[common]:
                common += 1
            if common == 0 or len(ids) <= common:
                raise SystemExit(f'No continuation tokens after context for {candidate!r}')
            input_ids = torch.tensor([ids[:-1]], dtype=torch.long)
            logits = model(input_ids).logits[0]
            start = common - 1
            target = torch.tensor(ids[common:], dtype=torch.long)
            logp = logits[start:start + len(target)].log_softmax(-1).gather(1, target[:, None]).squeeze(1)
            mean = float(logp.mean())
            rows.append((mean, candidate, len(target)))
    rows.sort(reverse=True)
    for score, candidate, count in rows:
        print(f'{score: .4f}\t{count:2d} tokens\t{candidate}')


if __name__ == '__main__':
    main()
