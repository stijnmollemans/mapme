"""Signals: deterministic checks that point to steps worth a second look (spec-fase3 H1-H4,
spec-fouten.md).

Offline and rule based, except ``model_doubt``: that repeats what a local model said on request.
A signal is a hint, not a verdict, and no signal does not mean that the reasoning is right. Signals
are computed on demand and never stored in the trace. They hold step ids and calculations rebuilt
from numbers and operators, never sentences of raw reasoning (N3). The reason of ``model_doubt`` is
written by that model, like a summary.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Any

from mapme.arithmetic import NUMBER, calculations, plain_numbers, same_number
from mapme.claims import misquoted, turned_choice, wrong_solutions, wrong_sums
from mapme.figures import unsourced_figures
from mapme.formula import wrong_formulas
from mapme.trace import EdgeType, NodeType, Trace


class SignalKind(StrEnum):
    ARITHMETIC = "arithmetic"
    ANSWER_MISMATCH = "answer_mismatch"
    REVISED = "revised"
    REPEATED = "repeated"
    OPEN_DOUBT = "open_doubt"
    NO_ANSWER = "no_answer"
    UNSOURCED = "unsourced"
    COMPARISON = "comparison"
    EQUATION = "equation"
    MISQUOTED = "misquoted"
    TOOL_ERROR = "tool_error"
    NO_RESULT = "no_result"
    MODEL_DOUBT = "model_doubt"


# These say that something is wrong; the other kinds only ask for a second look.
ERROR_KINDS = frozenset(
    {SignalKind.ARITHMETIC, SignalKind.COMPARISON, SignalKind.EQUATION, SignalKind.MISQUOTED}
)


@dataclass(frozen=True)
class Signal:
    kind: SignalKind
    node_id: str | None  # None: the signal is about the answer, not about a step
    related: str | None = None  # the other step it is about
    expression: str | None = None  # arithmetic: the calculation as stated
    expected: str | None = None  # arithmetic: right value; otherwise the step's own result
    count: int | None = None  # repeated: number of repeats
    reason: str | None = None  # model_doubt: what the model says is wrong
    model: str | None = None  # model_doubt: the model that says so

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        if self.kind is not SignalKind.MODEL_DOUBT:
            del data["reason"], data["model"]
        return data


def find_signals(trace: Trace) -> list[Signal]:
    """Signals in reading order of the steps they point to; those about the answer come last."""
    answer = _calculations(trace.answer, None)
    if not trace.nodes:
        return list(answer)
    texts = _texts(trace)
    found = [
        *_arithmetic(trace, texts),
        *_equations(trace, texts),
        *_misquoted(trace, texts),
        *_conclusions(trace, texts),
        *_repeated(trace, texts),
        *_ending(trace, texts),
        *_tools(trace),
        *_model_doubt(trace),
    ]
    order = {n.id: i for i, n in enumerate(trace.nodes)}
    unsourced = (Signal(SignalKind.UNSOURCED, None, expected=f) for f in unsourced_figures(trace))
    return [*sorted(found, key=lambda s: order[s.node_id]), *answer, *unsourced]


def is_complete(trace: Trace) -> bool:
    """False for a trace without raw text: only its summaries could be checked."""
    return bool(trace.thinking) or not trace.nodes


def estimate_tokens(text: str) -> int:
    """Rough token count without a tokenizer: 4 characters per token, CJK about 1.5."""
    cjk = sum("\u3040" <= c <= "\u9fff" or "\uac00" <= c <= "\ud7af" for c in text)
    return max(1, round(cjk / 1.5 + (len(text) - cjk) / 4))


def _texts(trace: Trace) -> list[str]:
    if not trace.thinking:
        return [n.summary for n in trace.nodes]
    return [plain_numbers(trace.thinking[n.span[0] : n.span[1]]) for n in trace.nodes]


def _arithmetic(trace: Trace, texts: list[str]) -> Iterator[Signal]:
    for node, text in zip(trace.nodes, texts, strict=True):
        if node.is_reasoning:  # what a user or a tool wrote is not checked (spec-agents A7)
            yield from _calculations(text, node.id)


def _calculations(text: str, node_id: str | None) -> Iterator[Signal]:
    checked = list(calculations(text))
    wrong = [(SignalKind.ARITHMETIC, w.expression, w.expected) for _, _, w in checked if w]
    seen = {_figures(f"{left} {right}") for left, right, _ in checked}
    for f in wrong_formulas(text):
        if _figures(f.expression) not in seen:
            kind = SignalKind.COMPARISON if f.comparison else SignalKind.ARITHMETIC
            wrong.append((kind, f.expression, f.expected))
    seen |= {_figures(expression) for _, expression, _ in wrong}
    for c in wrong_sums(text):
        if _figures(c.expression) not in seen:
            wrong.append((SignalKind.ARITHMETIC, c.expression, c.expected))
    for kind, expression, expected in dict.fromkeys(wrong):
        yield Signal(kind, node_id, expression=expression, expected=expected)


def _figures(text: str) -> tuple[str, ...]:
    return tuple(re.findall(NUMBER, text))


def _equations(trace: Trace, texts: list[str]) -> Iterator[Signal]:
    # ";" keeps an equation from being linked to one before a message or a tool result.
    own = [t if n.is_reasoning else ";" for n, t in zip(trace.nodes, texts, strict=True)]
    for i, wrong in dict.fromkeys(wrong_solutions(own)):
        yield Signal(
            SignalKind.EQUATION,
            trace.nodes[i].id,
            expression=wrong.expression,
            expected=wrong.expected,
        )


def _misquoted(trace: Trace, texts: list[str]) -> Iterator[Signal]:
    """Against the question, or the first step when there is none: that one often repeats it."""
    own = [(n, t) for n, t in zip(trace.nodes, texts, strict=True) if n.is_reasoning]
    given = trace.prompt.strip()
    if not given and own:
        given, own = own[0][1], own[1:]
    # A figure that a user or a tool wrote has a source of its own.
    others = " ".join(t for n, t in zip(trace.nodes, texts, strict=True) if not n.is_reasoning)
    known = set(re.findall(NUMBER, others))
    for i, stated, right in misquoted(given, [t for _, t in own]):
        if stated not in known:
            yield Signal(SignalKind.MISQUOTED, own[i][0].id, expression=stated, expected=right)


# --- conclusions and answer ----------------------------------------------------------------

_SAME_TOPIC = 0.7
_RESULT = re.compile(
    rf"(?:=|≈|\b(?:is|are|equals|bedraagt|wordt|be|est|sont|vaut)\b:?)[ \t*€$£]*(-?{NUMBER})", re.I
)


def _result(text: str) -> str | None:
    """The last number that a step presents as an outcome."""
    found = _RESULT.findall(text)
    return found[-1] if found else None


def _about(text: str) -> frozenset[str]:
    """The words of a conclusion without its figures: what it is about."""
    return frozenset(re.findall(r"[^\W\d_]{2,}", text.lower()))


def _conclusions(trace: Trace, texts: list[str]) -> Iterator[Signal]:
    last_step = next(
        (i for i in reversed(range(len(texts))) if trace.nodes[i].type is NodeType.CONCLUSION), None
    )
    if last_step is not None and (chosen := turned_choice(texts[last_step], trace.answer)):
        yield Signal(SignalKind.ANSWER_MISMATCH, trace.nodes[last_step].id, expected=chosen)
        return
    results = [
        (i, n, r, _about(text))
        for i, (n, text) in enumerate(zip(trace.nodes, texts, strict=True))
        if n.type is NodeType.CONCLUSION and (r := _result(text)) is not None
    ]
    if not results:
        return
    in_answer = re.findall(NUMBER, plain_numbers(trace.answer))
    corrections = [i for i, n in enumerate(trace.nodes) if n.type is NodeType.CORRECTION]
    for k, (i, node, result, about) in enumerate(results):
        # Partial results ("the VAT is 3", "the total is 25") differ without being revised, so
        # only a later conclusion about the same thing counts, with a correction in between.
        later = next(
            (
                other
                for j, other, other_result, other_about in results[k + 1 :]
                if any(i < c < j for c in corrections)
                and len(about & other_about) >= _SAME_TOPIC * len(about | other_about)
                and not same_number(result, other_result)
            ),
            None,
        )
        # A result that is still used after a correction was confirmed, not revised.
        first_fix = next((c for c in corrections if c > i), len(texts))
        still_used = any(
            same_number(result, n) for t in texts[first_fix:] for n in re.findall(NUMBER, t)
        )
        if later is not None and len(about) >= 2 and not still_used:
            yield Signal(SignalKind.REVISED, node.id, related=later.id, expected=result)
    last_i, last, outcome, _ = results[-1]
    # Only when it is the last conclusion of all: a later one without a number may differ.
    # In an agent run a later tool result can change the outcome.
    is_final = not any(
        n.type is NodeType.CONCLUSION or not n.is_reasoning for n in trace.nodes[last_i + 1 :]
    )
    if is_final and in_answer and not any(same_number(outcome, n) for n in in_answer):
        yield Signal(SignalKind.ANSWER_MISMATCH, last.id, expected=outcome)


# --- repetition ------------------------------------------------------------------------------

_MIN_WORDS = 6
_WINDOW = 40  # look back this many steps for near-duplicates; exact ones are always found
_SIMILAR = 0.85


def _repeated(trace: Trace, texts: list[str]) -> Iterator[Signal]:
    """Steps that say (almost) the same as an earlier one: a sign of a loop."""
    exact: dict[tuple[str, ...], int] = {}
    recent: list[tuple[int, frozenset[str], tuple[str, ...]]] = []
    repeats: dict[int, list[int]] = {}
    for i, text in enumerate(texts):
        words = tuple(re.findall(rf"{NUMBER}|[^\W\d_]+", text.lower()))
        if len(words) < _MIN_WORDS or not trace.nodes[i].is_reasoning:
            continue
        numbers = tuple(w for w in words if w[0].isdigit())
        bag = frozenset(words)
        original = exact.get(words)
        if original is None:
            original = next(
                (
                    j
                    for j, other, other_numbers in recent
                    if numbers == other_numbers  # same sentence, other figures: not a repeat
                    and len(bag & other) >= _SIMILAR * len(bag | other)
                ),
                None,
            )
        if original is not None:
            repeats.setdefault(original, []).append(i)
            continue
        exact[words] = i
        recent = [*recent[1 - _WINDOW :], (i, bag, numbers)]
    for original, copies in repeats.items():
        steps = [trace.nodes[i] for i in (original, *copies)]
        if len(copies) == 1 and all(n.type is NodeType.CONCLUSION for n in steps):
            continue  # stating a conclusion again after a check is not a loop
        yield Signal(
            SignalKind.REPEATED,
            trace.nodes[copies[0]].id,
            related=trace.nodes[original].id,
            count=len(copies),
        )


def _ending(trace: Trace, texts: list[str]) -> Iterator[Signal]:
    last = trace.nodes[-1]
    settled = bool(
        set(re.findall(NUMBER, texts[-1])) & set(re.findall(NUMBER, plain_numbers(trace.answer)))
    )
    if last.type in {NodeType.CORRECTION, NodeType.TANGENT} and not settled:
        yield Signal(SignalKind.OPEN_DOUBT, last.id)
    # A run that ends on a call gets the signal that its result is missing.
    if not trace.answer.strip() and last.type is not NodeType.TOOL_CALL:
        yield Signal(SignalKind.NO_ANSWER, last.id)


# --- tools in an agent run (spec-agents A5) ---------------------------------------------------


def _tools(trace: Trace) -> Iterator[Signal]:
    results = {e.target: e.source for e in trace.edges if e.type is EdgeType.RESULT_OF}
    same: dict[tuple[str, str], list[str]] = {}
    for node in trace.nodes:
        if node.tool is not None and node.tool.error:
            yield Signal(SignalKind.TOOL_ERROR, node.id)
        if node.type is not NodeType.TOOL_CALL:
            continue
        if node.id not in results:
            yield Signal(SignalKind.NO_RESULT, node.id)
        elif trace.thinking:
            # Asking again is normal while something changes, so the result must be the same too.
            key = trace.raw_text(node.id), trace.raw_text(results[node.id])
            same.setdefault(key, []).append(node.id)
    for first, *again in same.values():
        if again:
            yield Signal(SignalKind.REPEATED, again[0], related=first, count=len(again))


def _model_doubt(trace: Trace) -> Iterator[Signal]:
    c = trace.check
    if c is not None and c.step is not None:
        yield Signal(SignalKind.MODEL_DOUBT, c.step, reason=c.reason, model=c.model)


# --- text for reports and the command line ---------------------------------------------------


def place(signal: Signal, index: dict[str, int]) -> str:
    """Where to look: "stap 3" or "antwoord"."""
    return f"stap {index[signal.node_id]}" if signal.node_id else "antwoord"


def describe(signal: Signal, index: dict[str, int]) -> str:
    """One Dutch sentence. ``index`` maps step ids to their number in the report."""
    other = f"stap {index[signal.related]}" if signal.related else ""
    match signal.kind:
        case SignalKind.ARITHMETIC:
            return f"Berekening klopt niet: {signal.expression} (verwacht {signal.expected})"
        case SignalKind.ANSWER_MISMATCH:
            return f"Uitkomst {signal.expected} van deze conclusie staat niet in het antwoord"
        case SignalKind.REVISED:
            return f"Uitkomst {signal.expected} is later herzien in {other}"
        case SignalKind.REPEATED:
            times = "keer" if signal.count == 1 else "keren"
            return f"Herhaalt {other} ({signal.count} {times})"
        case SignalKind.OPEN_DOUBT:
            return "De redenering eindigt op een correctie of zijspoor, zonder conclusie"
        case SignalKind.NO_ANSWER:
            return "Er is geen antwoord: de uitvoer is mogelijk afgebroken"
        case SignalKind.UNSOURCED:
            return f"Het getal {signal.expected} staat niet in de vraag of de redenering"
        case SignalKind.COMPARISON:
            return f"Vergelijking klopt niet: {signal.expression} (het is {signal.expected})"
        case SignalKind.EQUATION:
            return (
                f"Volgt niet uit de vorige stap: {signal.expression} (verwacht {signal.expected})"
            )
        case SignalKind.MISQUOTED:
            return (
                f"Cijfer verkeerd overgenomen: {signal.expression} in plaats van {signal.expected}"
            )
        case SignalKind.TOOL_ERROR:
            return "De tool gaf een fout terug"
        case SignalKind.NO_RESULT:
            return "Van deze toolaanroep staat geen resultaat in het gesprek"
        case SignalKind.MODEL_DOUBT:
            return f"Volgens {signal.model} klopt deze stap niet: {signal.reason}"
