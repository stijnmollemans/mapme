"""Where does each figure in the answer come from? (spec-fase4 J1-J3). Offline, rule based.

Every figure in the answer is traced to the question, to a calculation that MapMe can redo, or to
a step that only states it. Figures are numbers, never sentences of raw reasoning (N3). A figure
with a known origin can still be the wrong one to use.
"""

from __future__ import annotations

import re
from bisect import bisect_left
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import Literal

from mapme.arithmetic import NUMBER, calculations, plain_numbers, readings
from mapme.trace import NodeType, Trace

Origin = Literal[
    "question",  # in the question
    "calculated",  # result of a calculation in a step that is right
    "miscalculated",  # result of a calculation that is wrong
    "tainted",  # right calculation, but with the result of a wrong one
    "answer_calculated",  # calculated in the answer itself
    "tool",  # in the result of a tool (agent run)
    "stated",  # in a step, without a calculation that can be redone
    "answer",  # nowhere but in the answer
]

MAX_FIGURES = 60  # an answer with more is a table; checking it all would be slow and unreadable
MAX_SOURCES = 5000  # beyond this the text is not a normal trace and tracing takes too long
_SMALL = 12  # counts such as "2 products" need no source


@dataclass(frozen=True)
class Figure:
    value: str  # as written, with its percent sign
    origin: Origin
    node_id: str | None = None


@dataclass(frozen=True)
class Figures:
    answer: list[Figure]
    unused: list[str]  # figures of the question that never come back


_PERCENT = r"(?:[ ]?\\?%|[ ]?(?:procent|percent|pour cent|pourcent)\b)"
_LOOSE = re.compile(rf"(?P<num>{NUMBER})(?P<pct>{_PERCENT})?+", re.I)
_STRICT = re.compile(rf"(?<![\w.,^])(?P<num>{NUMBER})(?P<pct>{_PERCENT})?+(?![\w^])", re.I)
_MONTH = (
    r"(?:jan|feb|fév|mar|maa|mrt|apr|avr|may|mei|mai|jun|juin|jul|juil|aug|août|sep|oct|okt|nov"
    r"|dec|déc)[a-z]{0,6}\b\.?"
)
# Numbers that are a name, a place or a date, not a quantity.
_REFERENCE = re.compile(
    r"^[ \t]*+(?:#++[ \t]*+)?(?:\*\*)?\d{1,3}[.)](?=\s|\*)"  # list numbering
    r"|\b(?:stap|step|étape|art|artikel|article|artikelen|articles|lid|paragraph|paragraaf"
    r"|paragraphe|vak|rooster|box|grid|hoofdstuk|chapter|chapitre|nr|no|bijlage|annex|annexe"
    r"|punt|point|factuur|invoice|facture)\b\.?[ ]?"
    r"\d++(?:[./]\d++)*+"
    r"|§[ ]?\d++"
    r"|\b\d{1,4}([/.-])\d{1,2}\1\d{1,4}\b"
    rf"|\b\d{{1,2}}(?:st|nd|rd|th)?[ ]{_MONTH}(?:[ ]\d{{4}}\b)?"
    rf"|\b{_MONTH}[ ]\d{{1,2}}(?:st|nd|rd|th)?\b(?:,?[ ]\d{{4}}\b)?"
    rf"|\b{_MONTH}[ ]\d{{4}}\b"
    r"|\b\d{1,2}:\d{2}\b"
    r"|\b(?:19|20)\d{2}\b(?![.,]\d|[ ]?(?:€|euro?\b|%))",  # a year
    re.I | re.M,
)
_LATEX_WORDS = re.compile(r"\\(?:text|mathrm|textrm)\{[^{}]*+\}|\\,")
_FRACTION = re.compile(r"\\[dt]?frac\{([^{}]*+)\}\{([^{}]*+)\}")
_WORDS = {
    word: str(i)
    for i, words in enumerate(
        "een één one un une|twee two deux|drie three trois|vier four quatre|vijf five cinq|zes six|"
        "zeven seven sept|acht eight huit|negen nine neuf|tien ten dix|elf eleven onze|"
        "twaalf twelve douze".split("|"),
        start=1,
    )
    for word in words.split()
}
_WORD = re.compile(rf"\b(?:{'|'.join(_WORDS)})\b", re.I)


@dataclass(frozen=True)
class _Number:
    text: str
    percent: bool
    values: tuple[tuple[float, int], ...]  # (value, decimals) for each way to read it

    @property
    def fractions(self) -> list[float]:
        return [v / 100 if self.percent else v for v, _ in self.values]


def _number(text: str, percent: bool) -> _Number | None:
    values = tuple((float(r.value), r.decimals) for r in readings(text))
    return _Number(text, percent, values) if values else None


def _without_units(text: str) -> str:
    r"""LaTeX without its words: ``24 \text{ h} \times 60 = 1440`` and ``\frac{a}{b}`` as a / b."""
    return _FRACTION.sub(r"\1 / \2", _LATEX_WORDS.sub("", text))


def _all_calculations(text: str) -> Iterator[tuple[str, str, bool]]:
    """Both sides and whether it is wrong. Without its units a conversion ("2 h + 30 min = 150
    min") can look wrong, so there only right calculations count."""
    for left, right, mistake in calculations(text):
        yield left, right, mistake is not None
    bare = _without_units(text)
    if bare != text:
        for left, right, mistake in calculations(bare):
            if mistake is None:
                yield left, right, False


def _numbers(pattern: re.Pattern[str], text: str) -> Iterator[_Number]:
    for num, pct in dict.fromkeys((m["num"], bool(m["pct"])) for m in pattern.finditer(text)):
        if number := _number(num, pct):
            yield number


def _quantities(text: str) -> list[_Number]:
    """The figures of a question or answer, each value once, without dates and references."""
    found: list[_Number] = []
    seen: set[tuple[bool, tuple[float, ...]]] = set()
    for n in _numbers(_STRICT, _REFERENCE.sub(" ", plain_numbers(text))):
        key = (n.percent, tuple(v for v, _ in n.values))
        if key not in seen:
            seen.add(key)
            found.append(n)
        if len(found) == MAX_FIGURES:
            break
    return found


def _mentions(text: str) -> list[_Number]:
    """Everything that can be a source. Broad on purpose: a missed source is a false alarm."""
    words = " ".join(_WORDS[w.lower()] for w in dict.fromkeys(_WORD.findall(text)))
    return list(_numbers(_LOOSE, f"{plain_numbers(text)} {words}"))


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= 1e-9 * max(1.0, abs(a))


def _exact(a: _Number, b: _Number) -> bool:
    if a.percent == b.percent:
        return any(_close(x, y) for x, _ in a.values for y, _ in b.values)
    return any(_close(x, y) for x in a.fractions for y in b.fractions)  # 6% and 0.06


def _rounded(a: _Number, b: _Number) -> bool:
    """25.374 and 25.37; whole numbers only from 10, or 3 would match 3.02."""
    return a.percent == b.percent and any(
        dx != dy and abs(x - y) <= 0.5000001 * 10 ** -min(dx, dy) and (min(dx, dy) or x >= 10)
        for x, dx in a.values
        for y, dy in b.values
    )


def _same_digits(a: _Number, b: _Number) -> bool:
    return any(_close(x, y) for x, _ in a.values for y, _ in b.values)


def _among(n: _Number, others: list[_Number]) -> bool:
    return any(_exact(n, o) for o in others)


_Source = tuple[Origin, str | None, _Number]


def _sources(trace: Trace) -> list[_Source]:
    """Possible origins, the most telling first."""
    found: dict[tuple[Origin, str, bool], _Source] = {}

    def add(origin: Origin, node_id: str | None, numbers: Iterable[_Number]) -> None:
        for n in numbers:
            found.setdefault((origin, n.text, n.percent), (origin, node_id, n))

    texts = {n.id: trace.thinking[n.span[0] : n.span[1]] for n in trace.nodes}
    steps = [(n.id, texts[n.id]) for n in trace.nodes if n.is_reasoning]
    question = _mentions(trace.prompt)
    add("question", None, question)
    good, bad = list(question), []
    given: list[tuple[Origin, str, list[_Number]]] = []  # agent run: not reasoning by the model
    for n in trace.nodes:
        if not n.is_reasoning:
            origin: Origin = (
                "tool" if n.type is NodeType.TOOL_RESULT
                else "question" if n.role == "user"
                else "stated"
            )  # fmt: skip
            given.append((origin, n.id, _mentions(texts[n.id])))
            good += given[-1][2] if origin != "stated" else []
    calculated: list[_Source] = []
    for node_id, text in [*steps, (None, trace.answer)]:
        for left, right, mistake in _all_calculations(text):
            inputs = _numbers(_LOOSE, left)
            if mistake:
                origin = "miscalculated"
            elif any(_among(n, bad) and not _among(n, good) for n in inputs):
                origin = "tainted"
            else:
                origin = "calculated" if node_id else "answer_calculated"
            for n in _numbers(_LOOSE, right):
                (bad if origin in ("miscalculated", "tainted") else good).append(n)
                calculated.append((origin, node_id, n))
    for wanted in ("calculated", "answer_calculated", "miscalculated", "tainted"):
        for origin, node_id, n in calculated:
            if origin == wanted:
                add(origin, node_id, [n])
    for origin, node_id, numbers in given:
        if origin != "stated":
            add(origin, node_id, numbers)
    for node_id, text in steps:
        add("stated", node_id, _mentions(text))
    for origin, node_id, numbers in given:
        if origin == "stated":
            add(origin, node_id, numbers)
    return list(found.values())


def _find(number: _Number, sources: list[_Source]) -> _Source | None:
    for same in (_exact, _rounded, _same_digits):
        for source in sources:
            if same(number, source[2]):
                return source
    return None


def _shown(n: _Number) -> str:
    return n.text + ("%" if n.percent else "")


def trace_figures(trace: Trace) -> Figures | None:
    """None when the raw reasoning is missing: summaries hold too few figures to trace any."""
    if trace.nodes and not trace.thinking:
        return None
    sources = _sources(trace)
    return _trace(trace, sources) if len(sources) <= MAX_SOURCES else None


def _trace(trace: Trace, sources: list[_Source]) -> Figures:
    answer = []
    for n in _quantities(trace.answer):
        source = _find(n, sources)
        answer.append(Figure(_shown(n), *(source[:2] if source else ("answer", None))))
    if not trace.nodes:
        return Figures(answer, [])
    used = [s for s in sources if s[0] != "question"]
    used += [("answer", None, n) for n in _mentions(trace.answer)]
    unused = [
        _shown(n)
        for n in _quantities(trace.prompt)
        if not _find(n, used) and not (n.percent and _as_factor(n, used))
    ]
    return Figures(answer, unused)


def _as_factor(n: _Number, used: list[_Source]) -> bool:
    """6% is also used as × 1.06, and a 15% discount as × 0.85."""
    wanted = [w for f in n.fractions for w in (1 + f, 1 - f)]
    return any(_close(w, v) for w in wanted for _, _, u in used for v, _ in u.values)


def unsourced_figures(trace: Trace) -> list[str]:
    """Figures that are only in the answer and do not follow from two known ones in one step.

    Precision over recall: small counts are skipped, and without a question or raw reasoning
    there is nothing to compare with.
    """
    if not trace.thinking or not trace.nodes or not trace.prompt.strip():
        return []
    sources = _sources(trace)
    if len(sources) > MAX_SOURCES:
        return []
    suspects = [
        n
        for n in _quantities(trace.answer)
        if not _find(n, sources)
        and not (not n.percent and all(d == 0 and v <= _SMALL for v, d in n.values))
    ]
    if not suspects:
        return []
    known = sorted({1.0, 100.0} | {f for _, _, n in sources for f in n.fractions})
    return [_shown(n) for n in suspects if not _derivable(n, known)]


def _derivable(n: _Number, known: list[float]) -> bool:
    def has(low: float, high: float) -> bool:
        i = bisect_left(known, low - 1e-9)
        return i < len(known) and known[i] <= high + 1e-9

    for value, decimals in n.values:
        scale = 100 if n.percent else 1
        v, half = value / scale, 0.5 * 10**-decimals / scale
        low, high = v - half, v + half
        for a in known:
            if has(low - a, high - a) or has(low + a, high + a):  # a + b, b - a
                return True
            if a > 0 and (has(low / a, high / a) or has(low * a, high * a)):  # a × b, b / a
                return True
    return False


def describe_origin(figure: Figure, index: dict[str, int]) -> str:
    """Dutch text for reports. ``index`` maps step ids to their number in the report."""
    where = f"stap {index[figure.node_id]}" if figure.node_id else "het antwoord"
    match figure.origin:
        case "question":
            return "uit de vraag"
        case "calculated":
            return f"berekend in {where}, nagerekend"
        case "answer_calculated":
            return "berekend in het antwoord, nagerekend"
        case "miscalculated":
            return f"uit een berekening die niet klopt, in {where}"
        case "tainted":
            return f"berekend in {where}, maar met een foute tussenuitkomst"
        case "tool":
            return f"uit een toolresultaat, {where}"
        case "stated":
            return f"genoemd in {where}, zonder berekening die MapMe kan narekenen"
        case _:
            return "alleen in het antwoord"
