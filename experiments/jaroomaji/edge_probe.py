#!/usr/bin/env python3
"""Measure direct Edge-33M or Zenz v3 kana conversion using a local llama-server."""
import argparse
import json
import math
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener

from ajimee import PUNCT, romaji


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('dataset', type=Path)
    p.add_argument('--port', type=int, required=True)
    p.add_argument('--context-rows', action='store_true')
    p.add_argument('--feed-context', action='store_true')
    p.add_argument('--zenz-v3', action='store_true', help='use the azooKey v3 prompt and tokenizer')
    a = p.parse_args()
    if not 1 <= a.port <= 65535:
        p.error('invalid port')
    if a.feed_context and not a.context_rows:
        p.error('--feed-context requires --context-rows')
    opener = build_opener(ProxyHandler({}))

    def post(endpoint, payload):
        req = Request(f'http://127.0.0.1:{a.port}/{endpoint}', json.dumps(payload).encode(),
                      {'Content-Type': 'application/json'})
        with opener.open(req, timeout=10) as response:
            return json.load(response)

    # Verify that tokenization recognizes the model-specific control markers.
    markers = post('tokenize', {'content': '\uee02\uee00\uee01', 'add_special': False,
                                'parse_special': True})['tokens']
    expected_markers = [172, 120, 204, 172, 120, 202, 172, 120, 203] if a.zenz_v3 else [6000, 6001, 6002]
    if markers != expected_markers:
        raise RuntimeError(f'unexpected control tokens: {markers}')
    hits = skipped = limited = 0
    times = []
    for row in json.loads(a.dataset.read_text(encoding='utf-8')):
        if bool(row['context_text']) != a.context_rows:
            continue
        reading = PUNCT.sub('', row['input'])
        try:
            romaji(reading)
        except KeyError:
            skipped += 1
            continue
        context = row['context_text'] if a.feed_context else ''
        prefix = '\uee02' + context if context or not a.zenz_v3 else ''
        text = prefix + '\uee00' + reading + '\uee01'
        ids = post('tokenize', {'content': text, 'add_special': False, 'parse_special': True})['tokens']
        result = post('completion', {'prompt': ids, 'n_predict': min(128, len(reading) + 16),
                                     'temperature': 0, 'top_k': 1, 'cache_prompt': False, 'seed': 1})
        timing = result['timings']
        times.append(timing['prompt_ms'] + timing['predicted_ms'])
        limited += not (result.get('stop_type') == 'eos' or result.get('stopped_eos') is True)
        hits += PUNCT.sub('', result['content']) in {PUNCT.sub('', x) for x in row['expected_output']}
    if not times:
        p.error('no cases evaluated')
    print(json.dumps(dict(cases=len(times), skipped=skipped, top1=hits, non_eos=limited,
                          cpu_inference_p95_ms=round(sorted(times)[math.ceil(.95 * len(times)) - 1], 3))))


if __name__ == '__main__':
    main()
