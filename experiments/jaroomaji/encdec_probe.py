#!/usr/bin/env python3
"""Benchmark a pinned EncDec-35M checkout against existing diagnostic cases."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
from time import perf_counter

WEIGHTS_SHA = '6fd08d24654026de5c405f2ff05403c2fe783b9c51898c5105379028fef0512f'
KATA = str.maketrans({cp: cp + 96 for cp in range(0x3041, 0x3097)})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('model_dir', type=Path, help='reviewed upstream Python sources and model files')
    p.add_argument('report', type=Path, help='existing Rime diagnostic JSON with candidates')
    p.add_argument('trace', type=Path, help='isolated Rime reading trace')
    a = p.parse_args()
    root = a.model_dir.resolve()
    with (root / 'model.safetensors').open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != WEIGHTS_SHA:
            p.error('unexpected model weights')
    import torch
    from safetensors.torch import load_file

    sys.path.insert(0, str(root))
    from modeling_encdec import EncDecConfig, EncDecKKCModel
    from tokenization_encdec import EncDecTokenizer

    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    cfg = EncDecConfig.load(root / 'config.json')
    model = EncDecKKCModel(cfg).eval()
    result = model.load_state_dict(load_file(str(root / 'model.safetensors')), strict=False)
    missing = {'lm_head.weight'} if cfg.tie_word_embeddings else set()
    if set(result.missing_keys) - missing or result.unexpected_keys:
        raise RuntimeError(f'weights mismatch: {result}')
    if cfg.tie_word_embeddings:
        model.lm_head.weight = model.embed_tokens.weight
    tok = EncDecTokenizer.load(root)
    traces = {}
    for line in a.trace.read_text(encoding='utf-8').splitlines():
        if line.startswith('reading\t'):
            _, key, kana = line.split('\t', 2)
            if traces.setdefault(key, kana) != kana:
                raise RuntimeError(f'conflicting readings for {key!r}')
    prefix = torch.tensor([[tok.bos_token_id]], dtype=torch.long)

    @torch.inference_mode()
    def convert(kana):
        ids = torch.tensor([tok.encode_kana(kana)], dtype=torch.long)
        result = model.generate_greedy(prefix, ids, max_new_tokens=min(128, len(kana) * 2 + 16))[0].tolist()
        return tok.decode_output(result, has_context=False), cfg.eos_token_id in result

    assert convert('ニホンゴ') == ('日本語', True)
    totals = {}
    for row in json.loads(a.report.read_text(encoding='utf-8'))['rows']:
        kana = traces[row['keys']].translate(KATA)
        start = perf_counter()
        text, eos = convert(kana)
        ms = (perf_counter() - start) * 1000
        group = row['index'].split(':')[0]
        counts, times = totals.setdefault(group, (dict(baseline=0, top1=0, gained=0, lost=0, incomplete=0), []))
        times.append(ms)
        before, now = row['top1'], eos and text in row['expected']
        for name, value in dict(baseline=before, top1=now, gained=now and not before,
                                lost=before and not now, incomplete=not eos).items():
            counts[name] += value
    for group, (counts, times) in totals.items():
        print(json.dumps(dict(suite=group, cases=len(times), **counts,
                              conversion_p95_ms=round(sorted(times)[math.ceil(.95 * len(times)) - 1], 3))))


if __name__ == '__main__':
    main()
