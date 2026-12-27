"""Measure the signals on ProcessBench: how many wrong steps are found, how many false alarms.

    uv run python scripts/benchmark.py FOLDER [--examples N] [--output result.json]

FOLDER holds the JSON files of https://huggingface.co/datasets/Qwen/ProcessBench: solutions by
open models, in which people marked the first wrong step. Nothing is downloaded here. Half of the
set, chosen by a hash of the id, is for developing rules ("dev"); examples are only ever printed
from that half. The other half ("test") shows how the rules do on reasoning they have not seen.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from bisect import bisect_right
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from mapme.parsers import RawTrace
from mapme.segment import build_trace
from mapme.signals import ERROR_KINDS, find_signals
from mapme.trace import Trace

Found = tuple[int, str, str]  # step, kind, what the signal says


@dataclass(frozen=True)
class Item:
    id: str
    subset: str
    trace: Trace
    starts: list[int]  # where each marked step starts in the reasoning
    label: int | None  # first wrong step, from 0; None: every step is right

    @property
    def half(self) -> str:
        return "dev" if hashlib.sha256(self.id.encode()).digest()[0] % 2 else "test"

    def signals(self) -> list[Found]:
        spans = {n.id: n.span[0] for n in self.trace.nodes}
        return sorted(
            (
                bisect_right(self.starts, spans[s.node_id]) - 1,
                s.kind.value,
                f"{s.expression} -> {s.expected}",
            )
            for s in find_signals(self.trace)
            if s.node_id and s.kind in ERROR_KINDS
        )

    def step(self, number: int) -> str:
        end = [*self.starts, len(self.trace.thinking)][number + 1]
        return self.trace.thinking[self.starts[number] : end].strip()


@dataclass
class Score:
    wrong: int = 0  # solutions with a wrong step
    right: int = 0
    found: int = 0  # wrong solutions with a signal on or after the first wrong step
    located: int = 0  # the first signal is exactly on the first wrong step
    early: int = 0  # wrong solutions with a signal on a step that people called right
    false_alarms: int = 0  # right solutions with a signal
    kinds: Counter[str] = field(default_factory=Counter)

    def add(self, label: int | None, signals: list[Found]) -> None:
        steps = [step for step, _, _ in signals]
        self.kinds.update({kind for _, kind, _ in signals})
        if label is None:
            self.right += 1
            self.false_alarms += bool(steps)
        else:
            self.wrong += 1
            self.found += any(s >= label for s in steps)
            self.located += steps[:1] == [label]
            self.early += any(s < label for s in steps)

    def to_dict(self) -> dict[str, Any]:
        located = self.located / self.wrong if self.wrong else 0.0
        silent = 1 - self.false_alarms / self.right if self.right else 0.0
        both = located + silent
        return {
            "wrong_solutions": self.wrong,
            "found": self.found,
            "located": self.located,
            "signal_before_the_error": self.early,
            "right_solutions": self.right,
            "false_alarms": self.false_alarms,
            "f1": round(2 * located * silent / both, 3) if both else 0.0,
            "solutions_per_kind": dict(sorted(self.kinds.items())),
        }


def read_items(folder: Path) -> list[Item]:
    items = []
    for path in sorted(folder.glob("*.json")):
        for row in json.loads(path.read_text(encoding="utf-8")):
            steps = [s.strip() for s in row["steps"]]
            starts, at = [], 0
            for s in steps:
                starts.append(at)
                at += len(s) + 2
            raw = RawTrace(thinking="\n\n".join(steps), answer="", source_format="processbench")
            trace = build_trace(raw, prompt=row["problem"], adapter="import")
            label = None if row["label"] < 0 else row["label"]
            items.append(Item(row["id"], path.stem, trace, starts, label))
    return items


def measure(items: Iterable[Item]) -> tuple[dict[str, Score], list[dict[str, Any]]]:
    scores: dict[str, Score] = {}
    examples: list[dict[str, Any]] = []
    for item in items:
        signals = item.signals()
        for name in (f"{item.half}/{item.subset}", f"{item.half}/all"):
            scores.setdefault(name, Score()).add(item.label, signals)
        if item.half == "dev":
            examples += _examples(item, signals)
    return dict(sorted(scores.items())), examples


def _examples(item: Item, signals: list[Found]) -> list[dict[str, Any]]:
    out = [
        {"id": item.id, "what": "false alarm", "kind": kind, "says": says, "step": item.step(step)}
        for step, kind, says in signals
        if item.label is None or step < item.label
    ]
    if item.label is not None and not any(step == item.label for step, _, _ in signals):
        out.append({"id": item.id, "what": "missed", "step": item.step(item.label)})
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure the signals on ProcessBench.")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--examples", type=int, default=0, help="print up to N of each sort")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    scores, examples = measure(read_items(args.folder))
    text = json.dumps({name: score.to_dict() for name, score in scores.items()}, indent=2)
    if args.output:
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)
    for what in ("false alarm", "missed"):
        chosen = [e for e in examples if e["what"] == what]
        chosen.sort(key=lambda e: hashlib.sha256(e["id"].encode()).digest())  # from every subset
        for e in chosen[: args.examples]:
            print(json.dumps(e, ensure_ascii=False)[:1200])


if __name__ == "__main__":
    main()
