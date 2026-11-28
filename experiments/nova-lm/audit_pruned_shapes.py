from pathlib import Path
import collections
import sbzr_beam_audit


def read_trace(path):
    traces, beams, edges = {}, {}, {}
    current = None
    for line in path.read_text().splitlines():
        if not line.startswith('sbzr-trace\t'):
            continue
        _, kind, *fields = line.split('\t')
        if kind == 'begin':
            current = fields[0]
            edges[current], beams[current] = [], {0: ['']}
            traces[current] = edges[current], beams[current]
        elif kind == 'edge':
            right, left, *texts = fields
            edges[current].append((int(right), int(left), texts))
        elif kind == 'beam':
            right, *texts = fields
            beams[current][int(right)] = texts
    return traces


def main(cases_path, trace_path):
    rows = [line.split('\t') for line in cases_path.read_text().splitlines()]
    traces = read_trace(trace_path)
    counts = collections.Counter()
    for group, keys, text in rows:
        edges, beams = traces[keys]
        label, right = sbzr_beam_audit.diagnose(text, len(keys), edges, beams)
        if label != 'pruned':
            counts[group + '_' + label] += 1
            continue
        suffix = {len(keys): {len(text)}}
        for r, l, texts in sorted(edges, reverse=True):
            for end in suffix.get(r, ()):
                for t in texts:
                    start = end - len(t)
                    if start >= 0 and text.startswith(t, start):
                        suffix.setdefault(l, set()).add(start)
        candidates = []
        for r, l, texts in edges:
            if r != right or l not in beams:
                continue
            for prefix in beams[l]:
                if not text.startswith(prefix):
                    continue
                for t in texts:
                    if text.startswith(t, len(prefix)) and len(prefix) + len(t) in suffix.get(r, ()):
                        candidates.append(t)
        shapes = sorted(set(len(t) // 3 for t in candidates))
        counts[group + '_' + label] += 1
        counts[group + '_pruned_right_' + str(right)] += 1
        counts[group + '_pruned_lengths_' + ','.join(map(str, shapes))] += 1
        counts[group + '_pruned_words_' + str(len(candidates))] += 1
    print(*sorted(counts.items()), sep='\n')


if __name__ == '__main__':
    import sys
    main(Path(sys.argv[1]), Path(sys.argv[2]))