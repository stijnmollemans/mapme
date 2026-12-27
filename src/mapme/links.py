"""Which earlier steps does a step build on? (spec-verbanden V1-V5). Offline, rule based.

A link needs evidence in the text: a figure or a name taken over from an earlier step, or an
explicit reference such as "step 2". Without evidence a step only comes after the previous one,
and the link says so. A shared figure is a strong hint, not proof of what the model used.

Edge direction as in ``segment``: the later step is the source.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from typing import Literal

from mapme.arithmetic import NUMBER, plain_numbers, readings
from mapme.figures import REFERENCE
from mapme.trace import EdgeType, NodeType, Trace

Basis = Literal[
    "figure",  # uses a figure of the other step
    "name",  # uses a variable or a name from code of the other step
    "reference",  # names the other step ("step 2")
    "wording",  # the words point back ("so", "wait"), without a figure or name
    "order",  # only comes after the other step
]

MAX_LINKS = 6  # a step that sums up everything would otherwise hide the rest of the diagram
MAX_SHOWN = 4
_SMALL = 12  # such numbers come back by chance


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
_RESULT_SIGN = re.compile(r"(?:=|≈|\\approx)[ \t]*(?:\\boxed\{|\$|€|£|\*\*)*[ \t]*-?$")
_FORMULA = re.compile(r"[\d)][ \t]*(?:\\times|\\cdot|\\div|[x×*·+\-−/÷])[ \t]*[\d(]")

# Names: `code`, snake_case, camelCase, call(), and variables that get a value.
_CODE = re.compile(
    r"`(?P<tick>[^`\n]{2,40})`"
    r"|(?<![\w\\])(?P<bare>[A-Za-z]\w*_\w+|[a-z]+(?:[A-Z][a-z0-9]+)+|[A-Za-z_]\w+(?=\(\)))"
)
_VARIABLE = r"(?<![A-Za-z\\_])(?P<var>[A-Za-z](?:_\{?\w{1,3}\}?|\d)?)"
_DEFINES = re.compile(_VARIABLE + r"(?:\([a-z]\))?[ \t]*=(?!=)")
_USES = re.compile(_VARIABLE + r"(?![A-Za-z'’_])")

_STEP_WORD = r"(?:step|stap|étape|equation|vergelijking|équation|eq\.)"
_STEP_REFERENCE = re.compile(rf"\b{_STEP_WORD}[ ]\(?(?P<n>\d{{1,2}})\b", re.I)
_STEP_HEADING = re.compile(
    rf"^\W*(?:{_STEP_WORD}[ ]\(?(?P<a>\d{{1,2}})\b|(?P<b>\d{{1,2}})[.)](?=\s))", re.I
)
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
        result = bool(_RESULT_SIGN.search(text[max(0, m.start() - 20) : m.start()]))
        found.append(_Figure(m[0].strip(), tuple(dict.fromkeys(keys)), result, small))
    return found


class _Linker:
    """Reads the steps in order and remembers where each figure and name was last seen."""

    def __init__(self, prompt: str) -> None:
        self.given = {k for f in _figures(prompt) for k in f.keys}
        self.seen: dict[float, int] = {}
        self.calculated: set[float] = set()  # result of a calculation in the reasoning
        self.names: dict[str, int] = {}
        self.variables: dict[str, int] = {}
        self.headings: dict[int, int] = {}

    def evidence(self, i: int, text: str) -> dict[int, tuple[Basis, bool, list[str]]]:
        """Per earlier step: the basis, whether this step only recalculates it, and on what."""
        found: dict[int, tuple[Basis, bool, list[str]]] = {}

        def add(target: int | None, basis: Basis, again: bool, on: str) -> None:
            if target is None or target == i:
                return
            old = found.get(target)
            if old is None:
                found[target] = (basis, again, [on])
            else:
                shown = old[2] if on in old[2] else [*old[2], on]
                found[target] = (old[0], old[1] or again, shown)

        heading = _STEP_HEADING.search(text)
        for m in _STEP_REFERENCE.finditer(text, heading.end() if heading else 0):
            add(self.headings.get(int(m["n"])), "reference", False, m[0])
        if heading:
            self.headings[int(heading["a"] or heading["b"])] = i

        figures = _figures(text)
        formula = bool(_FORMULA.search(text))
        here: set[float] = set()  # calculated in this very step
        for f in figures:
            if any(k in here for k in f.keys):
                continue
            known = [k for k in f.keys if k in self.seen]
            again = f.result and formula
            if again:
                here.update(f.keys)
            if not known:
                continue
            target = max(self.seen[k] for k in known)
            computed = any(k in self.calculated for k in known)
            if target != i - 1 and (f.small or (not computed and self._is_given(f))):
                continue
            if f.small and not computed:
                continue
            add(target, "figure", again and computed, f.text)
        for f in figures:
            for k in f.keys:
                self.seen[k] = i
                if f.result:
                    self.calculated.add(k)

        self._names(i, text, add)
        return found

    def _is_given(self, f: _Figure) -> bool:
        return any(k in self.given for k in f.keys)

    def _names(self, i: int, text: str, add: Callable[[int | None, Basis, bool, str], None]):
        for name in dict.fromkeys(m["tick"] or m["bare"] for m in _CODE.finditer(text)):
            add(self.names.get(name), "name", False, name)
            self.names[name] = i
        defined = {m["var"] for m in _DEFINES.finditer(text)}
        for name in dict.fromkeys(m["var"] for m in _USES.finditer(text)):
            if name in self.variables:
                add(self.variables[name], "name", False, name)
        for name in defined:
            self.variables[name] = i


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


def reasons(trace: Trace) -> dict[tuple[str, str], Reason]:
    """Why each relation is there (V5), per (source, target). Empty without the raw reasoning.

    A relation that the rules do not find, for example from an older version, has no reason.
    """
    if not trace.thinking or not trace.nodes:
        return {}
    from mapme.segment import rejects

    ids = [n.id for n in trace.nodes]
    texts = [trace.raw_text(i) for i in ids]
    present = {(e.source, e.target) for e in trace.edges}
    common = f"{trace.prompt}\n{trace.answer}"
    out = {}
    for link in link_steps([n.type for n in trace.nodes], texts, rejects, trace.prompt):
        key = (ids[link.source], ids[link.target])
        if key in present:
            a, b = trace.nodes[link.source], trace.nodes[link.target]
            visible = f"{common}\n{a.summary}\n{b.summary}"
            on = [x for x in link.on if re.search(rf"(?<!\w){re.escape(x)}(?!\w)", visible)]
            out[key] = Reason(link.basis, on[:MAX_SHOWN])
    return out
