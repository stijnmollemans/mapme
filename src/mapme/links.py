"""Which earlier steps does a step build on? (spec-verbanden V1-V5). Offline, rule based.

A link needs evidence in the text: a figure or a name taken over from an earlier step, or an
explicit reference such as "step 2". Without evidence a step only comes after the previous one,
and the link says so. Sharing words, formulas or a heading in a numbered list was measured too and
left out: too many of those links were wrong. A shared figure is a hint, not proof of what the
model used.

Edge direction as in ``segment``: the later step is the source.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from itertools import groupby
from typing import Literal

from mapme.arithmetic import NUMBER, plain_numbers, readings
from mapme.figures import REFERENCE
from mapme.trace import AGENT_TYPES, EdgeType, Node, NodeType, Trace

Basis = Literal[
    "figure",  # uses a figure of the other step
    "name",  # uses a name from code, or a variable that the other step introduces
    "reference",  # names the other step ("step 2")
    "wording",  # the words point back ("so", "wait"), without a figure or name
    "order",  # only comes after the other step
]

MAX_LINKS = 6  # a step that sums up everything would otherwise hide the rest of the diagram
MAX_SHOWN = 4
_SMALL = 12  # such numbers come back by chance
# Chosen on 240 traces of ReasoningFlow (scripts/measure_links.py, docs/sdlc/spec-verbanden.md).
NEAR = 10  # steps since the last mention; further back it is mostly chance


@dataclass
class Link:
    source: int
    target: int
    type: EdgeType
    basis: Basis
    on: list[str] = field(default_factory=list)  # figures or names as written; raw text (N3)


@dataclass(frozen=True)
class Reason:
    basis: Basis
    on: list[str]  # only what is visible without the raw reasoning (N3)


_FIGURE = re.compile(rf"(?<![A-Za-z0-9_.,^])(?P<num>{NUMBER})(?P<pct>[ ]?\\?%)?+(?![A-Za-z_]*\d)")
_FORMULA = re.compile(r"[\d)][ \t]*(?:\\times|\\cdot|\\div|[x×*·+\-−/÷])[ \t]*[\d(]")

# Names: `code`, snake_case, camelCase and call(). A variable only counts at its first use after
# "let x = ...": later on it is everywhere, and only 12% of those links were right.
_CODE = re.compile(
    r"`(?P<tick>[^`\n]{2,40})`"
    r"|(?<![\w\\])(?P<bare>[A-Za-z]\w*_\w+|[a-z]+(?:[A-Z][a-z0-9]+)+|[A-Za-z_]\w+(?=\(\)))"
)
# "let k = 7", "stel x = 3", "soit n = 2"
_VARIABLE = r"(?<![A-Za-z\\_])(?P<var>(?![aAI]\b)[A-Za-z](?:_\{?\w{1,3}\}?|\d)?)"
_DEFINES = re.compile(
    r"\b(?:let|set|define|denote|call|stel|noem|soit|posons)\b[^.\n]{0,25}?"
    + _VARIABLE
    + r"[ \t]*+(?:=|(?:be|denote|represent)\b)",
    re.I,
)
_USES = re.compile(_VARIABLE + r"(?![A-Za-z'’_])")
_Add = Callable[..., None]

_STEP_WORD = r"(?:step|stap|étape|equation|vergelijking|équation|eq\.)"
_STEP_REFERENCE = re.compile(rf"\b{_STEP_WORD}[ ]\(?(?P<n>\d{{1,2}})\b", re.I)
_STEP_HEADING = re.compile(rf"^\W*{_STEP_WORD}[ ]\(?(?P<n>\d{{1,2}})\b", re.I)
_POINTS_BACK = re.compile(
    r"^\W*(?:so|thus|hence|therefore|that|this|these|those|then|yes|yep|adding|which|but|and"
    r"|dus|dat|dit|deze|daarom|daarna|vervolgens|ja|kortom|maar|en"
    r"|donc|cela|ça|ce|cette|ces|ensuite|alors|oui|mais|et)\b"
    r"|^\W*(?:所以|因此|那么|这)",
    re.I,
)


@dataclass(frozen=True)
class _Figure:
    text: str
    keys: tuple[float, ...]
    result: bool  # stands after an equals sign
    small: bool


def _figures(text: str) -> list[_Figure]:
    text = REFERENCE.sub(" ", plain_numbers(text))
    found = []
    for m in _FIGURE.finditer(text):
        scale = 100 if m["pct"] else 1
        values = [(float(r.value) / scale, r.decimals) for r in readings(m["num"])]
        if not values:
            continue
        keys = [round(v, 9) for v, _ in values]
        keys += [round(v, 2) for v, d in values if d > 2 and scale == 1 and v >= 1]  # 25.374: 25.37
        small = all(d == 0 and v <= _SMALL for v, d in values) and scale == 1
        before = text[max(0, m.start() - 20) : m.start()].rstrip(" \t$€£*-")
        before = before.removesuffix("\\boxed{").rstrip(" \t$")
        result = before.endswith(("=", "≈", "\\approx"))
        found.append(_Figure(m[0].strip(), tuple(dict.fromkeys(keys)), result, small))
    return found


class _Memory:
    """Where each figure or name was mentioned, as runs of consecutive steps."""

    def __init__(self) -> None:
        self.runs: dict[object, list[list[int]]] = {}

    def add(self, key: object, i: int) -> None:
        runs = self.runs.setdefault(key, [])
        if runs and i - runs[-1][1] <= 1:
            runs[-1][1] = i
        else:
            runs.append([i, i])

    def previous(self, key: object, i: int) -> bool:
        runs = self.runs.get(key)
        return bool(runs) and runs[-1][1] == i - 1

    def source(self, key: object, i: int) -> int | None:
        """The one place it can come from: mentioned in a single stretch, not long ago."""
        runs = self.runs.get(key, [])
        return runs[0][1] if len(runs) == 1 and i - runs[0][1] <= NEAR else None


_Evidence = dict[int, tuple[Basis, bool, list[str]]]


class _Linker:
    """Reads the steps in order and remembers where everything was mentioned."""

    def __init__(self, prompt: str) -> None:
        self.given = {k for f in _figures(prompt) for k in f.keys}
        self.figures, self.names = _Memory(), _Memory()
        self.variables: dict[str, int] = {}  # introduced, and not used yet since then
        self.calculated: set[float] = set()  # result of a calculation in the reasoning
        self.headings: dict[int, int] = {}

    def evidence(self, i: int, text: str) -> _Evidence:
        """Per earlier step: the basis, whether this step only recalculates it, and on what."""
        found: _Evidence = {}

        def add(target: int | None, basis: Basis, on: Iterable[str], again: bool = False) -> None:
            if target is None or target == i:
                return
            old_basis, old_again, shown = found.get(target, (basis, False, []))
            shown = list(dict.fromkeys([*shown, *on]))
            found[target] = (old_basis, old_again or again, shown)

        heading = _STEP_HEADING.search(text)
        for m in _STEP_REFERENCE.finditer(text, heading.end() if heading else 0):
            target = self.headings.get(int(m["n"]))
            if target is not None and i - target <= NEAR:
                add(target, "reference", [m[0]])
        if heading:
            self.headings[int(heading["n"])] = i

        self._link_figures(i, text, add)
        for name in sorted({m["tick"] or m["bare"] for m in _CODE.finditer(text)}):
            add(self.names.source(name, i), "name", [name])
            self.names.add(name, i)
        for name in sorted({m["var"] for m in _USES.finditer(text)} & self.variables.keys()):
            target = self.variables.pop(name)
            if i - target <= NEAR:
                add(target, "name", [name])
        for m in _DEFINES.finditer(text):
            self.variables[m["var"]] = i
        return found

    def _link_figures(self, i: int, text: str, add: _Add) -> None:
        figures = _figures(text)
        formula = bool(_FORMULA.search(text))
        results: dict[int, list[str]] = {}  # recalculated here, per earlier step
        inputs: set[int] = set()
        here: set[float] = set()
        for f in figures:
            if any(k in here for k in f.keys):
                continue
            again = f.result and formula
            if again:
                here.update(f.keys)
            computed = any(k in self.calculated for k in f.keys)
            if any(self.figures.previous(k, i) for k in f.keys):
                if not f.small or computed:
                    add(i - 1, "figure", [f.text], again and computed)
                continue
            if f.small or any(k in self.given for k in f.keys):
                continue
            target = next((t for k in f.keys if (t := self.figures.source(k, i)) is not None), None)
            if target is None:
                continue
            if again:
                results.setdefault(target, []).append(f.text)
            else:
                inputs.add(target)
                add(target, "figure", [f.text])
        for target, on in results.items():
            if target in inputs:  # the same calculation, not only the same result by chance
                add(target, "figure", on, True)
        for f in figures:
            for k in f.keys:
                self.figures.add(k, i)
                if f.result:
                    self.calculated.add(k)


def link_steps(
    types: Sequence[NodeType], texts: Sequence[str], rejects: Callable[[str], bool], prompt: str
) -> Iterator[Link]:
    """Links from each step to earlier ones: at least one per step, except for the first."""
    linker = _Linker(prompt)
    mainline = 0  # last step that is not a tangent
    for i, (kind, text) in enumerate(zip(types, texts, strict=True)):
        evidence = linker.evidence(i, text)
        if i == 0:
            continue
        if types[i - 1] is not NodeType.TANGENT:
            mainline = i - 1
        fixed: tuple[int, EdgeType] | None = None
        if rejects(text):
            fixed = (i - 1, EdgeType.REJECTS)
        elif kind is NodeType.CORRECTION:
            fixed = (i - 1, EdgeType.CORRECTS)
        elif kind is NodeType.TANGENT:
            fixed = (mainline, EdgeType.ALTERNATIVE_TO)
        elif not evidence:
            check = kind is NodeType.CHECK
            back = check or _POINTS_BACK.search(text)
            edge = EdgeType.REFERS_TO if check else EdgeType.FOLLOWS_FROM
            yield Link(i, i - 1, edge, "wording" if back else "order")
        if fixed:
            basis, _, on = evidence.pop(fixed[0], ("wording", False, []))
            yield Link(i, *fixed, basis, on)
        ranked = sorted(evidence.items(), key=lambda x: (-len(x[1][2]), -x[0]))[:MAX_LINKS]
        for target, (basis, again, on) in sorted(ranked, reverse=True):
            checks = again or kind is NodeType.CHECK
            yield Link(
                i, target, EdgeType.REFERS_TO if checks else EdgeType.FOLLOWS_FROM, basis, on
            )


def reasoning_runs(nodes: Iterable[Node]) -> Iterator[list[Node]]:
    """Steps that are linked together: in an agent run the reasoning between two other events."""
    for (_, agent), run in groupby(nodes, key=lambda n: (n.turn, n.type in AGENT_TYPES)):
        if not agent:
            yield list(run)


def reasons(trace: Trace) -> dict[tuple[str, str], Reason]:
    """Why each relation is there (V5), per (source, target). Empty without the raw reasoning.

    A relation that the rules do not find, for example from an older version, has no reason.
    """
    if not trace.thinking or not trace.nodes:
        return {}
    from mapme.segment import rejects

    present = {(e.source, e.target) for e in trace.edges}
    common = f"{trace.prompt}\n{trace.answer}"
    out = {}
    for run in reasoning_runs(trace.nodes):
        texts = [trace.raw_text(n.id) for n in run]
        for link in link_steps([n.type for n in run], texts, rejects, trace.prompt):
            a, b = run[link.source], run[link.target]
            if (a.id, b.id) not in present:
                continue
            visible = f"{common}\n{a.summary}\n{b.summary}"
            on = [x for x in link.on if re.search(rf"(?<!\w){re.escape(x)}(?!\w)", visible, re.I)]
            out[a.id, b.id] = Reason(link.basis, on[:MAX_SHOWN])
    return out
