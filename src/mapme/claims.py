"""Checks on what a step claims in words (spec-fouten E5-E8). Offline, rule based.

- a sum in words: "200, 400, 800. Adding those up gives 1500"
- solving an equation in x: "3x = 15. Divide by 3: x = 6"
- a figure copied wrongly from the question: 48 GB that becomes 84 GB
- a choice that turns around: "option A is better", and then the answer "option B"

Like the other rules they say nothing when in doubt.
"""

from __future__ import annotations

import itertools
import math
import re
from bisect import bisect_right
from collections.abc import Iterator
from dataclasses import dataclass
from fractions import Fraction

from mapme.arithmetic import NUMBER, plain_numbers, readings

# --- a sum in words ---------------------------------------------------------------------------

_LIST = rf"{NUMBER}(?:[ ]?,[ ]{NUMBER}){{1,30}}(?:,?[ ](?:and|en|et|&)[ ]{NUMBER})?"
_PAIR = rf"{NUMBER}[ ](?:and|en|et)[ ]{NUMBER}"
_NOT_MORE = r"(?![\d(^]|[.,]\d|[ ]*[+\-−×*/÷^=%])"
_SUMS = [
    re.compile(p, re.I)
    for p in (
        rf"(?<![\w.,/^\-−])(?P<list>{_LIST})[^\d\n]{{0,12}}\b(?:adding|summing|add)\b[^\d\n]{{0,40}}?"
        rf"\b(?:gives|is|equals|makes|get|yields|=)[ ]?(?P<sum>{NUMBER}){_NOT_MORE}",
        rf"(?<![\w.,/^\-−])(?P<list>{_LIST})[ ](?:add up to|sum to|total)[ ]"
        rf"(?P<sum>{NUMBER}){_NOT_MORE}",
        rf"\bsum of (?P<list>{_LIST}|{_PAIR}) (?:is|equals|=) (?P<sum>{NUMBER}){_NOT_MORE}",
        rf"(?<![\w.,/^\-−])(?P<list>{_LIST})[^\d\n]{{0,8}}\b(?:samen|opgeteld)\b[^\d\n]{{0,15}}"
        rf"(?P<sum>{NUMBER}){_NOT_MORE}",
        rf"\bsom van (?P<list>{_LIST}|{_PAIR}) is (?P<sum>{NUMBER}){_NOT_MORE}",
        rf"\bsomme de (?P<list>{_LIST}|{_PAIR}) (?:est|vaut|fait) (?P<sum>{NUMBER}){_NOT_MORE}",
    )
]


@dataclass(frozen=True)
class WrongClaim:
    expression: str
    expected: str


def wrong_sums(text: str) -> Iterator[WrongClaim]:
    text = re.sub(r"[$€£]", "", plain_numbers(text))
    seen: set[tuple[int, int]] = set()
    for pattern in _SUMS:
        for m in pattern.finditer(text):
            if m.span("sum") in seen:
                continue
            seen.add(m.span("sum"))
            parts = re.findall(NUMBER, m["list"])
            options = [readings(p) for p in parts]
            stated = readings(m["sum"])
            if not all(options) or not stated or math.prod(map(len, options)) > 256:
                continue
            totals = [
                (sum(r.value for r in combo), max(r.decimals for r in combo))
                for combo in itertools.product(*options)
            ]
            if any(
                abs(t - s.value) < (Fraction(1, 10**s.decimals) if d > s.decimals else 0)
                or t == s.value
                for t, d in totals
                for s in stated
            ):
                continue
            yield WrongClaim(f"{' + '.join(parts)} = {m['sum']}", _text(totals[0][0]))


def _text(value: Fraction) -> str:
    if value.denominator == 1:
        return str(value.numerator)
    if value.denominator in (2, 4, 5, 8, 10, 20, 25, 50, 100, 1000):
        return f"{float(value):.4f}".rstrip("0").rstrip(".")
    return f"{value.numerator}/{value.denominator}"


# --- solving an equation ----------------------------------------------------------------------

_TERM = r"(?:\d++(?:\.\d++)?(?:/\d++)?[ ]?[*×]?[ ]?[a-z]?(?:/\d++)?|[a-z](?:/\d++)?)"
_SIDE = rf"[-−]?[ ]?{_TERM}(?:[ ]?[+\-−][ ]?{_TERM}){{0,6}}"
_EQUATION = re.compile(
    rf"(?<![\w.,^_/)}}\]+\-−*×·=|\\(\[{{'])(?P<left>{_SIDE})[ ]?=[ ]?(?P<right>{_SIDE})"
    r"(?![\w^_(/\[{'!%°]|[.,]\d|[ ]*[+\-−*×·/÷=<>≤≥^(\\|]|[ ]+(?:or|of|ou|mod)\b)"
)
_ONE_TERM = re.compile(
    r"(?P<sign>[+\-−]?)[ ]?(?:(?P<num>\d++(?:\.\d++)?)(?:/(?P<den>\d++))?)?[ ]?[*×]?[ ]?"
    r"(?P<var>[a-z])?(?:/(?P<div>\d++))?"
)
# What may stand between two equations when the second follows from the first.
_THEREFORE = re.compile(
    r"\b(?:subtract\w*|divid\w*|add\w*|multipl\w*|simplif\w*|solv\w*|so|thus|hence|therefore|gives?"
    r"|get|yields?|means|trek|aftrekken|deel|delen|tel|dus|geeft|soustra\w*|divis\w*|donc"
    r"|on obtient)"
    r"\b|⇒|→|=>|\\(?:implies|Rightarrow|rightarrow)",
    re.I,
)
_NEW_START = re.compile(
    r"\b(?:or|either|case|another|other|second|third|if|when|let|suppose|assum\w*|try|for|instead"
    r"|substitut\w*|plug\w*|wait|check|of|geval|als|stel|andere|cas|soit|si|autre|where|not|point"
    r"|line|equations|system|and|now|next)\b|;",
    re.I,
)
_MAX_GAP = 160


def _plain_equations(text: str) -> str:
    text = re.sub(r"[$]|\\[()\[\],;! ]|\*\*", " ", plain_numbers(text))
    text = re.sub(r"^[ \t]*[-*+•][ \t]+", "", text, flags=re.M)  # list items
    text = re.sub(r"\\[dt]?frac\s*\{(\d+)\}\s*\{(\d+)\}", r"\1/\2", text)
    return re.sub(r"[ \t]+", " ", text.replace("\\cdot", "×").replace("\\times", "×"))


def wrong_solutions(texts: list[str]) -> Iterator[tuple[int, WrongClaim]]:
    """An equation in one unknown that does not follow from the one before, and in which text."""
    parts = [_plain_equations(t) for t in texts]
    starts = [0, *itertools.accumulate(len(p) + 1 for p in parts)]
    text = "\n".join(parts)
    # An equation that is not solved yet: where it ends, its unknown, the solution and its text.
    before: tuple[int, str, Fraction, str] | None = None
    for m in _EQUATION.finditer(text):
        if _cut_off(text[: m.start()][-40:], m[0]):
            before = None
            continue
        solved = _solve(m["left"], m["right"])
        if solved is None:
            before = None
            continue
        var, root = solved
        if before and before[1] == var and before[2] != root:
            gap = text[before[0] : m.start()]
            follows = len(gap) <= _MAX_GAP and _THEREFORE.search(gap)
            decimal = any("." in x for x in (before[3], m[0]))
            close = decimal and abs(root - before[2]) <= max(abs(root) / 50, Fraction(1, 20))
            if follows and not _NEW_START.search(gap) and not close:
                yield (
                    bisect_right(starts, m.start()) - 1,
                    WrongClaim(f"{before[3]} → {_tidy(m[0])}", f"{var} = {_text(before[2])}"),
                )
        # "x = 5" is an outcome; an equation after it is about something else.
        done = re.fullmatch(r"\s*[a-z]\s*=[^a-z]*", m[0])
        before = None if done else (m.end(), var, root, _tidy(m[0]))


def _cut_off(before: str, equation: str) -> bool:
    """True when the match seems to be the end of a longer formula: "x^2 - x - 72 = 0"."""
    before = before.rstrip()
    word = re.search(r"(\\?)([^\W\d_]+)$", before)
    if word:
        lower = word[2].lower()
        function = lower in ("sin", "cos", "tan", "log", "ln", "sqrt", "times", "plus", "minus")
        return bool(word[1]) and lower not in _LATEX_WORDS or len(lower) == 1 or function
    if equation[0] in "-−" and re.search(r"[\d)}\]]$", before):
        return True
    return before[-1:] in tuple("+-−*×·/÷^=<>≤≥(_|") and not re.search(r"(?:^|\n)\s*[-*+]$", before)


_LATEX_WORDS = {"implies", "rightarrow", "to", "quad", "qquad"}


def _tidy(equation: str) -> str:
    return re.sub(r"\s*=\s*", " = ", equation.strip())


def _solve(left: str, right: str) -> tuple[str, Fraction] | None:
    """The unknown and its value, for a linear equation in exactly one unknown."""
    names = set(re.findall(r"[a-z]", left + right))
    if len(names) != 1:
        return None
    a, b = _linear(left), _linear(right)
    if a is None or b is None or a[0] == b[0]:
        return None
    return names.pop(), (b[1] - a[1]) / (a[0] - b[0])


def _linear(side: str) -> tuple[Fraction, Fraction] | None:
    slope, constant, at = Fraction(0), Fraction(0), 0
    side = side.strip()
    while at < len(side):
        m = _ONE_TERM.match(side, at)
        if m is None or m.end() == at or not (m["num"] or m["var"]):
            return None
        divisor = int(m["den"] or 1) * int(m["div"] or 1)
        if divisor == 0 or len(m["num"] or "") > 15:
            return None
        value = Fraction(m["num"] or 1) / divisor * (-1 if m["sign"] in "-−" and m["sign"] else 1)
        if m["var"]:
            slope += value
        else:
            constant += value
        at = m.end()
        while at < len(side) and side[at] == " ":
            at += 1
    return slope, constant


# --- a figure copied wrongly ------------------------------------------------------------------

_LABELLED = re.compile(
    rf"(?<![\w.,/^\-−])(?P<num>{NUMBER})[ ]?(?P<unit>%|[^\W\d_]{{1,12}})"
    rf"(?:[ ](?P<noun>[^\W\d_]{{2,20}}))?"
)
_FUNCTION = set(
    "and or of the a an is are in to for per with that at by on from as so if then than but en van "
    "de het een is zijn in op te per met dat et le la les un une des du est sont "
    "dans par x times".split()
)


def _labelled(text: str) -> Iterator[tuple[str, tuple[str, str]]]:
    for m in _LABELLED.finditer(plain_numbers(text)):
        unit, noun = m["unit"].lower(), (m["noun"] or "").lower()
        if unit in _FUNCTION:
            continue
        yield m["num"], (unit, "" if noun in _FUNCTION else noun)


def misquoted(given: str, texts: list[str]) -> Iterator[tuple[int, str, str]]:
    """(index of the text, figure as stated, figure as given) for swapped digits.

    Only when the digits are the same in another order, the words behind the figure are the same,
    the given figure is the only one with those words, and nothing calculates the new figure.
    """
    source: dict[tuple[str, str], set[str]] = {}
    for num, label in _labelled(given):
        source.setdefault(label, set()).add(num)
    known = set(re.findall(NUMBER, plain_numbers(given)))
    for i, text in enumerate(texts):
        plain = plain_numbers(text)
        for num, label in _labelled(text):
            right = source.get(label, set())
            if len(right) != 1 or num in known:
                continue
            original = next(iter(right))
            swapped = sorted(num) == sorted(original) and len(re.sub(r"\D", "", num)) >= 2
            if not swapped or original in re.findall(NUMBER, plain):
                continue
            calculated = re.compile(rf"(?:=|≈|\bis\b)\s*[$€£]?\s*{re.escape(num)}(?![\d.,]\d)")
            if not any(calculated.search(plain_numbers(t)) for t in texts[: i + 1]):
                yield i, num, original


# --- a choice that turns around ---------------------------------------------------------------

_NAME = r"(?-i:[A-H]|[1-9])\b(?![.,]\d)"
_OPTION = re.compile(rf"\b(?:option|optie|choice|keuze|choix|variant)[ ]\(?(?P<name>{_NAME})", re.I)
_CHOSEN = re.compile(
    rf"\b(?:option|optie|choice|keuze|choix|variant)[ ]\(?(?P<a>{_NAME})\)?[ ]"
    r"(?:is|est)[ ](?:the |de |het |la |le )?(?:clearly |therefore |dus |donc )?"
    r"(?:better|best|correct|right|answer|beter|beste|juist\w*|meilleure?|correcte?)\b"
    rf"|\b(?:choose|pick|select|go with|answer is|kies|antwoord is|choisir|réponse est)[ ]"
    rf"(?:the )?(?:option|optie|choice|keuze|choix|variant)[ ]\(?(?P<b>{_NAME})",
    re.I,
)
_YES = re.compile(
    r"\b(?:answer|antwoord|réponse)[ ](?:is|est)[ :]*[\"'*]*(?P<word>yes|no|ja|nee|oui|non)\b", re.I
)
_FIRST = re.compile(r"^[\s*\"']*(?P<word>yes|no|ja|nee|oui|non)\b(?=[\s.,!*:;]|$)", re.I)
_POSITIVE = {"yes", "ja", "oui"}


def turned_choice(conclusion: str, answer: str) -> str | None:
    """The choice of the conclusion, when the answer makes another one."""
    names = {m["a"] or m["b"] for m in _CHOSEN.finditer(conclusion)}
    picked = {m["name"] for m in _OPTION.finditer(answer)}
    if len(names) == 1 and len(picked) == 1 and names != picked:
        return next(iter(names))
    said, first = _YES.findall(conclusion), _FIRST.match(answer)
    if said and first and (said[-1].lower() in _POSITIVE) != (first["word"].lower() in _POSITIVE):
        return said[-1].lower()
    return None
