"""Compare the answers of several runs of one question (spec-fase3 H11). Offline, rule based.

Runs that disagree are a reason to look closer. Runs that agree can still all be wrong.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from mapme.arithmetic import NUMBER, plain_numbers, same_number
from mapme.trace import Trace

_BOXED = re.compile(r"\\boxed\s*\{((?:[^{}]|\{[^{}]*\})*)\}")
_BOLD = re.compile(r"\*\*([^*\n]+)\*\*")
_STATED = re.compile(
    rf"(?:=|≈|\b(?:is|are|equals|bedraagt|betaalt|pays|costs?|kost|wordt)\b:?)"
    rf"[ \t*€$£]*(-?{NUMBER})(?![ ]?%)",
    re.I,
)
_FIGURE = re.compile(rf"(?<![\w.,])-?{NUMBER}(?![ ]?%)(?![\w])")
_NUMBERING = re.compile(r"\b(?:step|stap)\s+\d+|^\s*(?:#+\s*)?\d+[.)]\s", re.I | re.M)
_SHORT = 60  # a text answer longer than this is worded differently every time


@dataclass(frozen=True)
class Group:
    outcome: str
    trace_ids: list[str]


def outcome(answer: str) -> str | None:
    """The result an answer states, or None when that cannot be told reliably."""
    text = plain_numbers(answer).replace("\\%", "%")
    text = _NUMBERING.sub("", text).strip()
    for pattern in (_BOXED, _BOLD):
        marked = [f for part in pattern.findall(text) if (f := _FIGURE.findall(part))]
        if marked:
            return marked[-1][-1]
    if stated := _STATED.findall(text):
        return stated[-1]
    plain = re.sub(r"[*_`#\\\[\]]", "", text).strip().rstrip(".!")
    if not plain or len(plain) > _SHORT or "\n" in plain:
        return None
    figures = _FIGURE.findall(plain)
    return figures[0] if len(figures) == 1 else plain


def same_outcome(a: str, b: str) -> bool:
    if re.fullmatch(rf"-?{NUMBER}", a) and re.fullmatch(rf"-?{NUMBER}", b):
        return a.startswith("-") == b.startswith("-") and same_number(a, b)
    return a.casefold() == b.casefold()


def compare_answers(traces: Sequence[tuple[str, Trace]]) -> tuple[list[Group], list[str]]:
    """Groups with the same outcome, largest first, and the ids without a clear outcome."""
    groups: list[Group] = []
    unclear: list[str] = []
    for trace_id, trace in traces:
        found = outcome(trace.answer)
        if found is None:
            unclear.append(trace_id)
            continue
        group = next((g for g in groups if same_outcome(g.outcome, found)), None)
        if group:
            group.trace_ids.append(trace_id)
        else:
            groups.append(Group(found, [trace_id]))
    return sorted(groups, key=lambda g: -len(g.trace_ids)), unclear
