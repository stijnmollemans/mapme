"""Measure the links between steps on ReasoningFlow, a public set labelled by other people.

Usage: uv run python scripts/measure_links.py test.jsonl [--json out.json]
Download test.jsonl (31 traces labelled by hand, Apache 2.0) from
https://huggingface.co/datasets/jinulee-v/reasoningflow. Its steps are sentences; a link between
two MapMe steps is right when the annotators linked a sentence of one to a sentence of the other.
"""

from __future__ import annotations

import argparse
import json
from bisect import bisect_right
from collections import Counter
from pathlib import Path

from mapme.links import reasons
from mapme.parsers import RawTrace
from mapme.segment import build_trace

EVIDENCE = {"figure", "name", "reference"}


def gold_links(item: dict, starts: list[int]) -> set[tuple[int, int]]:
    step = {
        n["id"]: max(0, bisect_right(starts, n["start"] + 1) - 1)
        for n in item["nodes"]
        if n["id"].startswith("resp")
    }
    pairs = ((step.get(e["dest_node_id"]), step.get(e["source_node_id"])) for e in item["edges"])
    return {(a, b) for a, b in pairs if a is not None and b is not None and a > b}


def ancestors(gold: set[tuple[int, int]], count: int) -> list[set[int]]:
    """Every step that a step builds on, directly or through others."""
    found: list[set[int]] = [set() for _ in range(count)]
    for a, b in sorted(gold):
        found[a] |= {b} | found[b]
    return found


def measure(items: list[dict]) -> dict:
    n: Counter[str] = Counter()
    for item in items:
        text = item["raw_text"]
        raw = RawTrace(text["response"], "", "measure")
        trace = build_trace(raw, prompt=text["question"], adapter="import")
        index = {node.id: i for i, node in enumerate(trace.nodes)}
        gold = gold_links(item, [node.span[0] for node in trace.nodes])
        above = ancestors(gold, len(trace.nodes))
        n["steps"] += len(trace.nodes)
        n["gold"] += len(gold)
        n["gold_far"] += sum(a - b > 1 for a, b in gold)
        for a in range(1, len(trace.nodes)):  # what MapMe 0.2.0 did for nearly every step
            n["previous"] += 1
            n["previous_right"] += (a, a - 1) in gold
        for (source, target), reason in reasons(trace).items():
            pair = (index[source], index[target])
            names = [reason.basis, "evidence" if reason.basis in EVIDENCE else "no_evidence"]
            if reason.basis != "order":
                names.append("linked")
            if reason.basis in EVIDENCE and pair[0] - pair[1] > 1:
                names += ["far", f"far_{reason.basis}"]
            for name in names:
                n[name] += 1
                n[f"{name}_right"] += pair in gold
                n[f"{name}_indirect"] += pair[1] in above[pair[0]]
    return dict(n)


def report(n: dict) -> None:
    print(f"{n['steps']} steps, {n['gold']} labelled links, {n['gold_far']} not to the previous")
    kinds = ["previous", "linked", "evidence", *sorted(EVIDENCE), "wording", "order"]
    for kind in [*kinds, "far", *(f"far_{basis}" for basis in sorted(EVIDENCE))]:
        if total := n.get(kind, 0):
            right, indirect = n[f"{kind}_right"], n.get(f"{kind}_indirect", 0)
            recall = right / (n["gold_far"] if kind.startswith("far") else n["gold"])
            print(
                f"{kind:14} {total:5}  right {right / total:4.0%}"
                f"  right or indirect {indirect / total:4.0%}  found {recall:4.0%}"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--json", type=Path, help="also write the counts to this file")
    args = parser.parse_args()
    lines = args.dataset.read_text(encoding="utf-8").splitlines()
    counts = measure([json.loads(line) for line in lines if line.strip()])
    report(counts)
    if args.json:
        args.json.write_text(json.dumps(counts, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
