#!/usr/bin/env python3
"""Model a latest-only worker with measured costs; this is not UI integration."""
import argparse
from dataclasses import dataclass
import heapq
import json
import math
from pathlib import Path


@dataclass(frozen=True)
class Input:
    at: float
    keys: str
    cost: float
    generation: int


def simulate(inputs, commit_at):
    events = [(item.at, 1, item.generation, item) for item in inputs]
    heapq.heapify(events)
    current = None
    busy = False
    pending = None
    completed = None
    stale = accepted = coalesced = 0

    def start(item, at):
        nonlocal busy
        busy = True
        heapq.heappush(events, (at + item.cost, 0, item.generation, item))

    for_commit = None
    while events and events[0][0] <= commit_at:
        at, kind, _, item = heapq.heappop(events)
        if kind == 1:
            current = item
            # A changed generation invalidates any displayed model result.
            completed = None
            if busy:
                coalesced += pending is not None
                pending = item
            else:
                start(item, at)
        else:
            busy = False
            if current is not None and item.generation == current.generation:
                completed = item
                accepted += 1
            else:
                stale += 1
            if pending is not None:
                next_ = pending
                pending = None
                start(next_, at)
    if completed and current and completed.generation == current.generation:
        for_commit = completed.generation
    remaining = None
    if current:
        # Drain without new input, retaining generation checks.
        if completed and completed.generation == current.generation:
            remaining = 0.
        while remaining is None and events:
            at, kind, _, item = heapq.heappop(events)
            if kind != 0:
                continue
            if item.generation == current.generation:
                remaining = max(0., at - commit_at)
                break
            if pending:
                start(pending, at)
                pending = None
    return dict(ready=for_commit is not None, extra_wait_ms=remaining,
                stale_discarded=stale, accepted=accepted, coalesced=coalesced)


def split_requests(rows):
    groups, group, last = [], [], ''
    for keys, cost in rows:
        # This measured fixture contains one full graph per sentence, prefixes,
        # a repeated full request, backspace and re-extension. A non-prefix edit
        # starts another independent sample for this timing diagnostic.
        if group and not (keys.startswith(last) or last.startswith(keys)):
            groups.append(group)
            group = []
        group.append((keys, cost))
        last = keys
    if group:
        groups.append(group)
    return groups


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('measured_requests', type=Path)
    p.add_argument('--include-edit-tail', action='store_true',
                   help='include the fixture final repeat/backspace/retype; default evaluates first full typing')
    args = p.parse_args()
    rows = []
    for line in args.measured_requests.read_text().splitlines():
        key, cost, *_ = line.split('\t')
        cost = float(cost)
        if not math.isfinite(cost) or cost < 0:
            raise ValueError('invalid elapsed time')
        rows.append((key, cost))
    groups = split_requests(rows)
    if not args.include_edit_tail:
        trimmed = []
        for group in groups:
            first_pass = []
            previous = ''
            for item in group:
                if len(item[0]) <= len(previous):
                    break
                first_pass.append(item)
                previous = item[0]
            if first_pass:
                trimmed.append(first_pass)
        groups = trimmed
    for interval in (10., 40., 80., 120.):
        for pause in (0., 20., 60.):
            summary = []
            for group in groups:
                timeline, at, previous = [], 0., ''
                for i, (keys, cost) in enumerate(group):
                    # Repeats have no extra key event. Edits consume one key
                    # per two-letter block in this even-code fixture.
                    common = 0
                    for a, b in zip(previous, keys):
                        if a != b:
                            break
                        common += 1
                    distance = len(previous) + len(keys) - 2 * common
                    at += interval * distance
                    timeline.append(Input(at, keys, cost, i))
                    previous = keys
                summary.append(simulate(timeline, at + pause))
            waits = sorted(s['extra_wait_ms'] for s in summary if s['extra_wait_ms'] is not None)
            print(json.dumps(dict(key_interval_ms=interval, pause_before_commit_ms=pause,
                                  samples=len(groups), ready=sum(s['ready'] for s in summary),
                                  extra_wait_p95_ms=waits[math.ceil(.95 * len(waits)) - 1] if waits else None,
                                  stale_discarded=sum(s['stale_discarded'] for s in summary))))


if __name__ == '__main__':
    main()
