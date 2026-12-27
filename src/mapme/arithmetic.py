"""Check the calculations written in a text (spec-fase3 H1). Offline, no ``eval``.

Precision over recall: a calculation is only reported when no reading of its numbers makes it
right (``1.200`` is 1200 or 1.2), and anything that may be a fragment of a longer formula, a
question or a unit conversion is skipped.
"""

from __future__ import annotations

import itertools
import re
from collections.abc import Iterator
from dataclasses import dataclass
from fractions import Fraction
from math import prod

# Possessive quantifiers (++, *+): a number is never cut in half and matching stays linear.
NUMBER = r"\d++(?:[.,]\d++)*+"
_WS = r"[ \t]*+"
_AMOUNT = rf"(?:[€$£][ ]?)?{NUMBER}(?:[ ]?\\?%)?+(?:[ ]?(?:euro?\b|€))?+"
_OP = r"(?:\\times|\\cdot|\\div|[x×*·+\-−/÷])"
_CALCULATION = re.compile(
    rf"(?<![\d.,])(?!0x)(?P<left>{_AMOUNT}(?:{_WS}{_OP}{_WS}{_AMOUNT}){{1,12}}+)"
    rf"(?:\*\*)?+{_WS}(?P<eq>=|≈){_WS}\**(?:[€$£][ ]?)?(?P<right>-?{NUMBER}(?:[ ]?\\?%)?+)"
    # What follows must not continue the formula, glue a unit to it, ask or cut it off.
    rf"(?!{_WS}{_OP}{_WS}[\d(a-z\\]|{_WS}[\d(^²³?…]|[a-z]|[.,]…"
    rf"|{_WS}(?:mod|million|miljoen|miljard|billion|thousand|duizend"
    r"|millions|milliards?|mille|heures?|km|kg|kwh|kb|mb|gb|uur|hours?|h|min|minuten|minutes)\b)",
    re.I,
)
_TOKEN = re.compile(rf"(?P<num>{NUMBER})(?P<pct>[ ]?\\?%)?|(?P<op>{_OP})", re.I)
# Thousands written as 1 200 with a no-break or thin space, 1\\,200 (LaTeX) or 1'200.
_GROUPED = re.compile(r"(?<![\d.,])\d{1,3}(?:(?:\\,|[\u00a0\u2007\u2009\u202f'’])\d{3})+(?!\d)")
_SPECIAL_SPACE = re.compile(r"[\u00a0\u2007\u2009\u202f]")
_OP_SIGN = {
    "\\times": "×", "\\cdot": "×", "x": "×", "*": "×", "·": "×",
    "\\div": "/", "÷": "/", "−": "-",
}  # fmt: skip
# "2 + 1 = 1 (false)", "2 + 2 = 5 is wrong": the text says so itself.
_DENIED = re.compile(
    r"\W*(?:(?:which|this|that|but|and|it|dat|dit|wat|ce qui)\b\W*){0,2}"
    r"(?:(?:is|are|klopt|est)\b\W*)?"
    r"(?:a |an )?(?:false|wrong|incorrect|impossible|contradiction"
    r"|not (?:true|correct|equal|possible)|fout|onjuist|niet|faux|impossible)\b",
    re.I,
)
_FUNCTIONS = {"log", "ln", "sqrt", "sin", "cos", "tan", "mod"}
_OPERATOR_WORDS = {"times", "plus", "minus", "min", "maal", "keer", "fois", "moins"}
_LATEX_SPACE = {"\\quad", "\\qquad"}
_MAX_READINGS = 512
_MAX_DIGITS = 30  # longer numbers are not amounts, and slow to convert


@dataclass(frozen=True)
class WrongCalculation:
    expression: str  # rebuilt from numbers and operators only
    expected: str


@dataclass(frozen=True)
class Reading:
    value: Fraction
    decimals: int


def readings(number: str) -> list[Reading]:
    """Possible values of a number written the Dutch (1.234,56) or English (1,234.56) way."""
    if len(number) > _MAX_DIGITS:
        return []
    groups = re.split(r"[.,]", number)
    seps = re.findall(r"[.,]", number)
    if not seps:
        return [Reading(Fraction(number), 0)]
    out = []
    thousands_before = all(len(g) == 3 for g in groups[1:-1]) and seps[-1] not in seps[:-1]
    if thousands_before and len(set(seps[:-1])) <= 1:
        value = Fraction("".join(groups[:-1]) + "." + groups[-1])
        out.append(Reading(value, len(groups[-1])))
    if len(set(seps)) == 1 and len(groups[0]) <= 3 and all(len(g) == 3 for g in groups[1:]):
        out.append(Reading(Fraction("".join(groups)), 0))
    return out


def same_number(a: str, b: str) -> bool:
    """Equal in some reading, or equal after rounding to the shorter of the two."""
    for x in readings(a.lstrip("-")):
        for y in readings(b.lstrip("-")):
            if abs(x.value - y.value) < Fraction(1, 10 ** min(x.decimals, y.decimals)) and (
                x.value == y.value or x.decimals != y.decimals
            ):
                return True
    return False


def plain_numbers(text: str) -> str:
    """Write LaTeX separators and grouping spaces in numbers in the way ``readings`` knows."""
    text = text.replace("{,}", ",").replace("\\!", "")
    text = _GROUPED.sub(lambda m: re.sub(r"\D", "", m[0]), text)
    return _SPECIAL_SPACE.sub(" ", text)


def calculations(text: str) -> Iterator[tuple[str, str, WrongCalculation | None]]:
    """Every calculation that can be checked: both sides as stated, and what is wrong with it."""
    text = plain_numbers(text)
    for m in _CALCULATION.finditer(text):
        if not _is_fragment(text[: m.start()]):
            denied = _DENIED.match(text[m.end() : m.end() + 60])
            wrong = None if denied else _check(m["left"], m["eq"], m["right"])
            yield m["left"], m["right"], wrong


def wrong_calculations(text: str) -> Iterator[WrongCalculation]:
    yield from (wrong for _, _, wrong in calculations(text) if wrong)


def _is_fragment(before: str) -> bool:
    """True when the match seems to start halfway a formula ("x + 3 × 4 = 20")."""
    if before[-1:].isalnum():
        return True  # glued to a word or variable
    if re.search(r"(?:^|\s)\*\*$", before[-3:]):
        return _is_fragment(before[:-2])  # bold starts here; "2 ** 3" has a space after it
    if re.search(r"(?::\*\*|\*\*:)[ \t]*$", before[-40:]):
        return False  # a bold label: "**Total:** 8 + 17 = 25"
    if re.search(r"\d(?::|[ \t]+:[ \t]*)$", before[-40:]):
        return True  # a time (17:30) or a division written as 100 : 4
    if before.endswith("-"):
        return True  # the minus sign of the first number; a list item has a space
    before = before[-40:].rstrip(" \t$")
    if re.search(r"(?:^|\n)[ \t]*[-*+•]$", before):
        return False  # a list item, not a minus sign
    if before[-1:].isalpha():
        word = re.search(r"\\?[^\W\d_]+$", before)[0].lower()
        if word.startswith("\\"):
            return word not in _LATEX_SPACE  # "\times 3 + 4": the formula started earlier
        return len(word) == 1 or word in _FUNCTIONS | _OPERATOR_WORDS
    return before[-1:].isdigit() or before[-1:] in tuple("+-−*×·/÷^√\\_)}")


def _evaluate(values: list[Fraction], ops: list[str]) -> tuple[Fraction, Fraction]:
    """Value by operator precedence, and from left to right as models sometimes write it."""
    apply = {
        "+": lambda a, b: a + b,
        "-": lambda a, b: a - b,
        "×": lambda a, b: a * b,
        "/": lambda a, b: a / b,
    }
    running = values[0]
    total, term, sign = Fraction(0), values[0], 1
    for op, v in zip(ops, values[1:], strict=True):
        running = apply[op](running, v)
        if op in "×/":
            term = apply[op](term, v)
        else:
            total, term, sign = total + sign * term, v, 1 if op == "+" else -1
    return total + sign * term, running


def _check(left: str, eq: str, right: str) -> WrongCalculation | None:
    numbers: list[str] = []
    percents: list[bool] = []
    ops: list[str] = []
    for t in _TOKEN.finditer(left):
        if t["num"]:
            numbers.append(t["num"])
            percents.append(bool(t["pct"]))
        else:
            ops.append(_OP_SIGN.get(t["op"].lower(), t["op"]))
    if any(percents) and {"+", "-"} & set(ops):
        return None  # "100 + 21%" can mean several things
    options = [readings(n) for n in numbers]
    claim = _TOKEN.search(right.lstrip("-"))
    negative = right.startswith("-")
    claims = [
        (r.value * (-1 if negative else 1) / scale, Fraction(1, 10**r.decimals * scale))
        for r in readings(claim["num"])
        for scale in ((1, 100) if claim["pct"] else (1,))
    ]
    if not claims or not all(options) or prod(map(len, options)) > _MAX_READINGS:
        return None

    nearest: tuple[Fraction, Fraction] | None = None  # (distance, value)
    for combo in itertools.product(*options):
        values = [r.value / (100 if p else 1) for r, p in zip(combo, percents, strict=True)]
        try:
            results = _evaluate(values, ops)
        except ZeroDivisionError:
            return None
        # Whole numbers without division or percentages leave nothing to round.
        exact = eq == "=" and "/" not in ops and not any(r.decimals for r in combo)
        exact = exact and not any(percents)
        for value, (stated, unit) in itertools.product(results, claims):
            distance = abs(value - stated)
            if distance == 0 or (not exact and distance < unit):
                return None
            if eq == "≈" and distance <= abs(value) / 50:
                return None
        distance = min(abs(results[0] - stated) for stated, _ in claims)
        if nearest is None or distance < nearest[0]:
            nearest = (distance, results[0])

    shown = [n + ("%" if p else "") for n, p in zip(numbers, percents, strict=True)]
    parts = [shown[0]] + [x for pair in zip(ops, shown[1:], strict=True) for x in pair]
    stated = ("-" if negative else "") + claim["num"] + ("%" if claim["pct"] else "")
    return WrongCalculation(
        f"{' '.join(parts)} {eq} {stated}", _format(nearest[1], left + " " + right, claim["pct"])
    )


def _format(value: Fraction, like: str, percent: str | None) -> str:
    """At most 4 decimals, with the decimal sign used in the calculation itself."""
    text = f"{float(value * (100 if percent and abs(value) <= 1 else 1)):.4f}"
    text = text.rstrip("0").rstrip(".") + ("%" if percent and abs(value) <= 1 else "")
    return text.replace(".", ",") if re.search(r",\d{1,2}(?!\d)", like) else text
