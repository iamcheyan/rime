#!/usr/bin/env python3
"""CPU-only Aster ONNX comparison on the existing AJIMEE diagnostic data."""
import argparse
import json
import math
from pathlib import Path
from time import perf_counter

import numpy as np
import onnxruntime as ort

from ajimee import PUNCT, romaji


def beam_decode(logits, blank, width, step):
    """CTC prefix beam with separate blank and nonblank path scores."""
    neg = -math.inf
    beam = {(): (0., neg)}
    for frame in logits:
        ids = set(np.argpartition(frame, -step)[-step:].tolist()) | {blank}
        # Repeated emissions can extend the current alignment without adding a token.
        ids.update(prefix[-1] for prefix in beam if prefix)
        next_ = {}
        for prefix, (pb, pn) in beam.items():
            total = float(np.logaddexp(pb, pn))
            for i in sorted(ids):
                v = float(frame[i])
                if not math.isfinite(v):
                    continue
                if i == blank:
                    b, n = next_.get(prefix, (neg, neg))
                    next_[prefix] = (float(np.logaddexp(b, total + v)), n)
                    continue
                new = prefix + (i,)
                repeated = bool(prefix and i == prefix[-1])
                if repeated:
                    b, n = next_.get(prefix, (neg, neg))
                    next_[prefix] = (b, float(np.logaddexp(n, pn + v)))
                b, n = next_.get(new, (neg, neg))
                next_[new] = (b, float(np.logaddexp(n, (pb if repeated else total) + v)))
        beam = dict(sorted(next_.items(), key=lambda item: -np.logaddexp(*item[1]))[:width])
    return list(beam)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest', type=Path)
    p.add_argument('dataset', type=Path)
    p.add_argument('--context', action='store_true')
    p.add_argument('--greedy', action='store_true')
    a = p.parse_args()
    m = json.loads(a.manifest.read_text())
    cfg = m['decode_defaults']
    special = m['special_ids']
    blank = special['blank']
    tokens = {int(i): bytes.fromhex(v) for i, v in
              (l.split('\t') for l in (a.manifest.parent / m['vocab']).read_text().splitlines())}
    inverse = {v: i for i, v in tokens.items()}
    byte_ids = [inverse[f'<0x{i:02X}>'.encode()] for i in range(256)]
    excluded = set(special.values()) - {blank} | set(cfg['vocab_blacklist'])

    def encode(text):
        out = []
        for c in text:
            raw = c.encode()
            if raw in inverse:
                out.append(inverse[raw])
            else:
                out.extend(byte_ids[b] for b in raw)
        return out

    def decode(ids):
        inverse_bytes = dict(zip(byte_ids, range(256), strict=True))
        return b''.join(bytes([inverse_bytes[i]]) if i in inverse_bytes else tokens[i] for i in ids).decode('utf-8', 'replace')

    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(str(a.manifest.parent / m['proposal']['path']), options,
                                   providers=['CPUExecutionProvider'])
    times, beam_times = [], []
    hits = coverage = skipped = 0
    to_hira = {cp: cp - 96 for cp in range(0x30A1, 0x30F7)}
    for row in json.loads(a.dataset.read_text()):
        if bool(row['context_text']) != a.context:
            continue
        kana = PUNCT.sub('', row['input'])
        try:
            romaji(kana)
        except KeyError:
            skipped += 1
            continue
        reading = encode(kana.translate(to_hira))
        room = m['max_seq_len'] - len(reading) - 2
        if room < 0:
            skipped += 1
            continue
        ctx = encode(row['context_text'])[-min(room, cfg['max_context']):] if room else []
        ids = np.array([[special['cls'], *ctx, special['sep'], *reading]], dtype=np.int64)
        start = perf_counter()
        logits = session.run(['logits'], {'input_ids': ids, 'attention_mask': np.ones_like(ids)})[0][0]
        times.append((perf_counter() - start) * 1000)
        logits[:, list(excluded)] = -np.inf
        logits -= logits.max(axis=1, keepdims=True)
        start = perf_counter()
        if a.greedy:
            from itertools import groupby
            paths = [tuple(int(k) for k, _ in groupby(logits.argmax(axis=1)) if k != blank)]
        else:
            paths = beam_decode(logits, blank, cfg['beam_width'], cfg['top_k_per_step'])
        beam_times.append((perf_counter() - start) * 1000)
        candidates = list(dict.fromkeys(decode(t) for t in paths))
        expected = {PUNCT.sub('', t) for t in row['expected_output']}
        hits += bool(candidates and candidates[0] in expected)
        coverage += bool(expected.intersection(candidates[:6]))
    p95 = lambda t: round(sorted(t)[math.ceil(.95 * len(t)) - 1], 3)
    print(json.dumps(dict(cases=len(times), skipped=skipped, top1=hits, top6=coverage,
                          onnx_p95_ms=p95(times), python_decode_p95_ms=p95(beam_times))))


if __name__ == '__main__':
    main()
