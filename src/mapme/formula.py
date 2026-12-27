"""Check formulas that ``arithmetic`` leaves alone (spec-fouten E1-E4). Offline, no ``eval``.

Brackets, powers, LaTeX fractions and roots, factorials, ``17 mod 5``, ``15% of 80``, units,
operators written as words, and comparisons ("9.11 > 9.9"). A small parser reads the text around
every relation sign. Both sides must be complete formulas of numbers only; anything else is
skipped, because half a formula gives a false alarm.
"""

from __future__ import annotations

import itertools
import math
import re
from collections.abc import Iterator
from dataclasses import dataclass
from fractions import Fraction

from mapme.arithmetic import NUMBER, plain_numbers, readings

_MAX_READINGS = 64
_MAX_TOKENS = 60  # per side
_MAX_RELATIONS = 100  # in one formula; more is not reasoning
_MAX_EXPONENT = 64
_MAX_SIZE = Fraction(10**40)


class _NotAFormulaError(ValueError):
    pass


@dataclass(frozen=True)
class WrongFormula:
    expression: str  # rebuilt from tokens: numbers, operators and brackets
    expected: str  # the right value, or the right relation for a comparison
    comparison: bool = False


@dataclass(frozen=True)
class _Token:
    kind: str  # num, op, open, close, pow, frac, sqrt, binom, fact, unit, rel, other
    text: str
    start: int
    end: int


# --- writing the text in one way --------------------------------------------------------------

_IS = (
    r"(?:is equal to|is gelijk aan|est égal à|is|are|equals|gives|makes|yields|wordt|geeft|est"
    r"|donne|fait|font)"
)
_NEXT = r"(?=\s*[$€£(]?\s*\d)"
_AFTER_NUMBER = r"(?<=[\d)%}])\s+"
_REPLACE = [
    (re.compile(p, re.I), r)
    for p, r in (
        (r"\\[()\[\]]", " ¦ "),  # where a LaTeX formula starts or ends
        (r"\\\$", "$"),
        (r"\\left(?![a-z])|\\right(?![a-z])|\\[,;:! ]|&|\\displaystyle|\\boxed", " "),
        (r"\^\s*\{?\s*\\circ\s*\}?|°", " "),
        (r"\\(?:text|mathrm|textrm|textbf|mathbf)\s*\{([^{}]*)\}", r" \1 "),
        (r"\\[dt]frac", r"\\frac"),
        (r"\\(?:times|cdot)(?![a-z])", "×"),
        (r"\\div(?![a-z])", "÷"),
        (r"\\approx(?![a-z])", "≈"),
        (r"\\leq?(?![a-z])", "≤"),
        (r"\\geq?(?![a-z])", "≥"),
        (r"\\lt(?![a-z])", "<"),
        (r"\\gt(?![a-z])", ">"),
        (r"\\(?:bmod|mod)(?![a-z])", " mod "),
        (r"\\%", "%"),
        # "= 14" at the start of a line belongs to the formula on the line before.
        (r" ?(?:\\\\)? ?\n ?(?==)", " "),
        (rf"{_AFTER_NUMBER}(?:times|multiplied by|maal|keer|fois|multiplié par){_NEXT}", " × "),
        (rf"{_AFTER_NUMBER}plus{_NEXT}", " + "),
        (rf"{_AFTER_NUMBER}(?:minus|min|moins){_NEXT}", " - "),
        (rf"{_AFTER_NUMBER}(?:divided by|gedeeld door|divisé par){_NEXT}", " ÷ "),
        (r"(?<=\d)\s*(?:percent|procent|pour ?cent)\b", "%"),
        (
            rf"{_AFTER_NUMBER}(?:is|are|est|sont) (?:larger|greater|bigger|higher|more) than{_NEXT}"
            rf"|{_AFTER_NUMBER}is (?:groter|hoger|meer) dan{_NEXT}"
            rf"|{_AFTER_NUMBER}est (?:plus grand|supérieur)e? (?:que|à){_NEXT}",
            " > ",
        ),
        (
            rf"{_AFTER_NUMBER}(?:is|are) (?:smaller|less|lower|fewer) than{_NEXT}"
            rf"|{_AFTER_NUMBER}is (?:kleiner|lager|minder) dan{_NEXT}"
            rf"|{_AFTER_NUMBER}est (?:plus petit|inférieur)e? (?:que|à){_NEXT}",
            " < ",
        ),
        (rf"{_AFTER_NUMBER}{_IS}{_NEXT}", " ≔ "),  # weaker than "=", see _strict_end
    )
]
_SUPERSCRIPT = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
_SUPERSCRIPTS = re.compile(r"[⁰¹²³⁴⁵⁶⁷⁸⁹]+")

_TOKENS = re.compile(
    rf"(?P<num>{NUMBER})(?P<pct>[ ]?%)?"
    r"|(?P<frac>\\frac(?![a-z]))|(?P<sqrt>\\sqrt(?![a-z\[])|√)|(?P<binom>\\d?binom(?![a-z]))"
    r"|(?P<pow>\*\*(?=[ ]?[\d({-])|\^)"
    r"|(?P<bad>[=!<>]==?(?<![<>]=)|=>|->|<<|>>|\.{2,}|…|\\[a-z]+)"
    r"|(?P<rel><=|>=|[=≈<>≤≥≔])"
    r"|(?P<op>[+\-−×*·/÷]|(?<=[\d) ])x(?=[ ]?[$€£]?\d)|\bmod\b)"
    r"|(?P<open>[({])|(?P<close>[)}])|(?P<fact>!)"
    r"|(?P<money>[$€£])"
    r"|(?P<word>[^\W\d_]+(?:/[^\W\d_]+)?)"
    r"|(?P<other>\S)",
    re.I,
)
_SIGN = {"x": "×", "X": "×", "*": "×", "·": "×", "÷": "/", "−": "-", "<=": "≤", ">=": "≥"}


def _normal(text: str) -> str:
    text = _SUPERSCRIPTS.sub(lambda m: "^" + m[0].translate(_SUPERSCRIPT), plain_numbers(text))
    text = re.sub(r"\n[ \t\n]+", "\n", re.sub(r"[ \t\r\f\v]+", " ", text))  # keeps matching linear
    for pattern, by in _REPLACE:
        text = pattern.sub(by, text)
    return text


# --- finding formulas -------------------------------------------------------------------------

_MEASURES = {
    "mm cm dm m km inch inches foot feet ft yard yards mile miles meter meters metre"
    " metres": "length",
    "s sec second seconds min minute minutes h hr hrs hour hours day days week weeks month months"
    " year years uur uren minuut minuten seconde seconden dag dagen jaar heure heures jour jours"
    " ms": "time",
    "mg g gram grams kg ton tons ounce ounces oz pound pounds lb lbs": "mass",
    "ml cl dl l liter liters litre litres cup cups pint pints quart quarts gallon"
    " gallons": "volume",
    "cent cents dollar dollars euro euros": "money",
    "bit bits byte bytes kb mb gb tb kib mib gib kbit mbit gbit": "data",
}
_MEASURE = {w: kind for words, kind in _MEASURES.items() for w in words.split()}
_CONVERSIONS = [
    Fraction(n)
    for n in (3, 4, 7, 8, 12, 14, 16, 24, 28, 30, 31, 36, 52, 60, 365, 366, 1024, 1440, 3600)
] + [Fraction(5280), Fraction(86400), Fraction(604800)]
_CONVERSIONS += [Fraction(10) ** k for k in range(1, 13)]

_NOT_A_UNIT = set(
    "mod and or en et of so then than if is are per more less times plus minus min in to from by "
    "million miljoen miljard billion thousand duizend trillion millions milliards mille hundred "
    "dozen modulo remainder rest percent base each with where when".split()
) - {"min"}
# Words that go on with a formula: what follows them is only the end of it.
_CONTINUES = set(
    "of than by to from per plus minus min moins times maal keer fois over half twice double "
    "triple between log ln sin cos tan sqrt mod van dan door de du squared cubed root power "
    "sum product difference quotient som verschil somme exceeds base factor choose".split()
)
_SCALE = re.compile(
    r"\s*(?:mod\b|modulo\b|million|miljoen|miljard|billion|trillion|thousand|duizend|mille\b"
    r"|milliards?|hundred|dozen|remainder|rest\b|r[ ]?\d|reste\b|more\b|less\b|times\b|fewer\b"
    r"|percent|procent|squared|cubed|factorial|\(?\s*mod|/)",
    re.I,
)
_HYPOTHESIS = re.compile(
    r"\b(?:if|whether|suppose|assum\w+|unless|not|cannot|can['’]t|isn['’]t|check|test|try|trying"
    r"|claim\w*|should|must|need|want|would|require\w*|let|either|als|indien|stel|niet|geen|of dat"
    r"|moet|si|supposons|pas|doit)\b",
    re.I,
)
_DENIED = re.compile(
    r"\b(?:not|false|incorrect\w*|wrong|contradict\w*|impossible|invalid|no solution\w*|fail\w*"
    r"|doesn['’]t|does not|isn['’]t|cannot|can['’]t|niet|fout\w*|onjuist|onmogelijk|faux|pas"
    r"|tegenspraak)\b|≠|\\ne|✗|❌|\?",
    re.I,
)
_FALSE = re.compile(r"\b(?:false|contradiction|impossible|not (?:true|valid|equal))\b", re.I)
_SENTENCE = re.compile(r"[.!?;](?:\s|$)|\n")
_VERSION = re.compile(r"\b(?:versions?|versies?|release|python|v)\b", re.I)


def wrong_formulas(text: str) -> Iterator[WrongFormula]:
    """Relations between two complete formulas of numbers that do not hold."""
    text = _normal(text)
    if not re.search(r"[=≈<>≤≥≔]", text):
        return
    for run in _runs(text):
        yield from _check_run(text, run)


def _tokens(text: str) -> Iterator[_Token]:
    for m in _TOKENS.finditer(text):
        kind = m.lastgroup or "other"
        if m["num"]:
            kind = "num"
        yield _Token(kind, m[0], m.start(), m.end())


def _runs(text: str) -> Iterator[list[_Token]]:
    """Stretches of tokens without anything that is not part of a formula of numbers."""
    run: list[_Token] = []
    tokens = list(_tokens(text))
    i = 0
    while i < len(tokens):
        t = tokens[i]
        broken = run and "\n" in text[run[-1].end : t.start]
        if broken:
            yield run
            run = []
        if t.kind == "word":
            unit = _unit(text, tokens, i, run)
            if unit:
                run.append(_Token("unit", " ".join(x.text for x in unit), t.start, unit[-1].end))
                i += len(unit)
                continue
            # "15% of 80", "3/4 of 20"
            if t.text.lower() in ("of", "van", "de") and _is_share(run, tokens, i):
                run.append(_Token("op", "×", t.start, t.end))
                i += 1
                continue
        if t.kind == "money":
            i += 1  # an amount, or the border of a LaTeX formula
            continue
        if t.kind in ("word", "bad", "other"):
            if run:
                yield run
            run = []
        else:
            run.append(t)
        i += 1
    if run:
        yield run


def _is_share(run: list[_Token], tokens: list[_Token], i: int) -> bool:
    following = next((t for t in tokens[i + 1 :] if t.kind != "money"), None)
    if not run or following is None or following.kind != "num":
        return False
    if run[-1].kind == "num":
        ratio = len(run) >= 3 and run[-2].text == "/" and run[-3].kind == "num"
        return run[-1].text.endswith("%") or ratio
    return run[-1].kind == "close" and any(t.kind == "frac" for t in run[-8:])


def _unit(text: str, tokens: list[_Token], i: int, run: list[_Token]) -> list[_Token]:
    """One or two words between a number and the next sign: "3 red apples + 2 apples"."""
    if not run or run[-1].kind != "num" or text[run[-1].end : tokens[i].start] not in ("", " "):
        return []
    for size in (1, 2):
        words = tokens[i : i + size]
        after = tokens[i + size] if i + size < len(tokens) else None
        if any(w.kind != "word" or w.text.lower() in _NOT_A_UNIT for w in words):
            return []
        if any(len(w.text) < 2 for w in words):
            return []  # "8m + 393": more often an unknown than metres
        glued = tokens[i].start == run[-1].end
        if glued and words[0].text.lower() not in _MEASURE:
            return []  # "49 - 3ab"
        if after is not None and after.kind in ("op", "rel", "close"):
            return words if "\n" not in text[words[0].start : after.start] else []
    return []


def _check_run(text: str, run: list[_Token]) -> Iterator[WrongFormula]:
    sides: list[list[_Token]] = [[]]
    rels: list[_Token] = []
    for t in run:
        if t.kind == "rel":
            rels.append(t)
            sides.append([])
        else:
            sides[-1].append(t)
    if not rels or len(rels) > _MAX_RELATIONS:
        return
    sides[0] = _trim_open(sides[0])
    if sides[0] and sides[0][0].text in "+-−" and sides[0][0].kind == "op":
        if text[sides[0][0].end : sides[0][0].end + 1].isspace() or sides[0][0].text == "+":
            if not _bullet(text, sides[0][0].start):
                sides[0] = []  # "x + 3 = 5", or the end of a formula that was cut off
            else:
                sides[0] = sides[0][1:]
    sides[-1] = _trim_close(sides[-1])
    for i, rel in enumerate(rels):
        left, right = sides[i], sides[i + 1]
        if not left or not right or max(len(left), len(right)) > _MAX_TOKENS:
            continue
        if i == 0 and not _starts_here(text, left[0].start, any(t.kind == "unit" for t in left)):
            continue
        last = i + 1 == len(rels)
        if last and not _ends_here(text, right[-1], strict=rel.text == "≔"):
            continue
        if _hypothetical(text, left[0].start, right[-1].end):
            continue
        unfinished = not last and not sides[i + 2] and rels[i + 1].text in "<>≤≥"
        if unfinished:
            continue  # "0.732 < k": this number starts the next relation
        if wrong := _compare(text, left, rel.text, right):
            yield wrong


def _trim_open(side: list[_Token]) -> list[_Token]:
    depth = sum({"open": 1, "close": -1}.get(t.kind, 0) for t in side)
    while depth > 0 and side and side[0].kind == "open":
        side, depth = side[1:], depth - 1
    return side


def _trim_close(side: list[_Token]) -> list[_Token]:
    while side and side[-1].kind == "open":
        side = side[:-1]  # "= 14.99 (rounded)"
    depth = sum({"open": 1, "close": -1}.get(t.kind, 0) for t in side)
    while depth < 0 and side and side[-1].kind == "close":
        side, depth = side[:-1], depth + 1
    return side


def _bullet(text: str, at: int) -> bool:
    return not text[:at].rsplit("\n", 1)[-1].strip()


def _starts_here(text: str, at: int, units: bool) -> bool:
    before = text[max(0, at - 80) : at]
    line = before.rsplit("\n", 1)[-1]
    if re.fullmatch(r"\s*(?:[-*+•]|\d{1,2}[.)])?\s*", line):
        return True
    if line[-1:].isalnum() or line[-1:] in "_\\.,":
        return False
    line = line.rstrip(" \t$€£({¦")
    if not line:
        return True
    word = re.search(r"(\\?)([^\W\d_]+)$", line)
    if word:
        lower = word[2].lower()
        if word[1] or len(lower) < 2 or lower in _CONTINUES:
            return False
        if lower in ("and", "en", "et", "or", "of", "ou") and re.search(r"\d[^.;:\n]*$", line):
            return False
        # "5 boxes of 3 apples + 2": with units in play, an earlier number may belong to it.
        return not (units and re.search(r"\d[^.,;:\n]*$", line))
    if line[-1] in ",;.!?*" or line.endswith(("\\\\", "\\(", "\\[")):
        return not (line[-1] == "*" and re.search(r"[\d)]\s*\*$", line))
    return line[-1] == ":" and not re.search(r"\d\s*:$", line)


def _ends_here(text: str, last: _Token, *, strict: bool) -> bool:
    after = text[last.end : last.end + 40]
    if re.match(r"\w|[_^/\[…]|\\(?![)\]\\]|[a-z])", after):
        return False
    if re.match(r"[.,]\d|\.\.|\s*…", after) or _SCALE.match(after):
        return False
    rest = after.lstrip(" \t$)}*¦")
    if strict:  # "16 times 15 is 250 more than": only a full stop ends a sentence in words
        return not rest or bool(re.match(r"(?:[^\W\d_]+[ ]?){0,2}(?:[.,;:!\n]|$)", rest))
    if re.match(r"\\[a-z]", rest):
        return bool(re.match(r"\\(?:implies|quad|qquad|Rightarrow|rightarrow|end)", rest))
    # A single letter or a sign goes on with the formula.
    if re.match(r"\([^\W\d_]{2,}", rest):
        return True  # "= 14.99 (rounded)"
    return not re.match(r"(?:[a-zA-Z](?![a-zA-Z'’])(?<![aAI]))|[+\-−×*·/÷^_|(\[\d]", rest)


def _hypothetical(text: str, start: int, end: int) -> bool:
    before = _SENTENCE.split(text[max(0, start - 120) : start])[-1]
    before = re.split(r":|\bthen\b|\bwe (?:get|have)\b", before)[-1]
    after = re.split(r"\n|\.\s", text[end : end + 100])[0]
    following = text[end : end + 100].lstrip(" .\n$)")[:60]
    return bool(
        _HYPOTHESIS.search(before)
        or _DENIED.search(after)
        or _FALSE.search(text[end : end + 100])
        or re.match(
            r"(?:but |so |which |this |that |wait|no\b|is )*(?:this |that |it )?(?:is |was )?"
            r"(?:wait|not|false|wrong|incorrect|impossible|a contradiction)",
            following,
            re.I,
        )
    )


# --- working it out ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _Value:
    value: Fraction
    rounded: bool = False  # a root: compare with a margin


class _Parser:
    """Recursive descent over the tokens of one side. ``choice`` holds a reading per number."""

    def __init__(self, tokens: list[_Token], choice: list[Fraction]) -> None:
        self.tokens = [t for t in tokens if t.kind != "unit"]
        self.choice = iter(choice)
        self.at = 0
        self.rounded = False

    def parse(self) -> _Value:
        value = self._sum()
        if self.at != len(self.tokens):
            raise _NotAFormulaError
        return _Value(value, self.rounded)

    def _peek(self) -> _Token | None:
        return self.tokens[self.at] if self.at < len(self.tokens) else None

    def _take(self, *texts: str) -> str | None:
        t = self._peek()
        sign = _SIGN.get(t.text, t.text.lower()) if t and t.kind == "op" else None
        if sign in texts:
            self.at += 1
            return sign
        return None

    def _sum(self) -> Fraction:
        value = self._product()
        while sign := self._take("+", "-"):
            other = self._product()
            value = _limited(value + other if sign == "+" else value - other)
        return value

    def _product(self) -> Fraction:
        value, divided = self._factor(), False
        while True:
            if sign := self._take("×", "/", "mod"):
                other = self._factor()
                if sign != "×" and other == 0:
                    raise _NotAFormulaError
                if sign == "mod" and (value.denominator, other.denominator) != (1, 1):
                    raise _NotAFormulaError
                divided |= sign == "/"
                value = _limited(
                    value * other
                    if sign == "×"
                    else value / other
                    if sign == "/"
                    else value % other
                )
                continue
            t = self._peek()
            if t is None or t.kind not in ("open", "sqrt", "binom"):
                return value
            if divided:
                raise _NotAFormulaError  # 6/2(3) can be read in two ways
            value = _limited(value * self._factor())

    def _factor(self) -> Fraction:
        if sign := self._take("+", "-"):
            value = self._factor()
            return -value if sign == "-" else value
        base = self._atom()
        while (t := self._peek()) and t.kind == "fact":
            self.at += 1
            if base.denominator != 1 or not 0 <= base <= 25:
                raise _NotAFormulaError
            base = Fraction(math.factorial(int(base)))
        if (t := self._peek()) and t.kind == "pow":
            self.at += 1
            exponent = self._factor()
            if (
                exponent.denominator != 1
                or abs(exponent) > _MAX_EXPONENT
                or (base == 0 and exponent <= 0)
            ):
                raise _NotAFormulaError
            return _limited(_limited(base) ** int(exponent))
        return base

    def _group(self) -> Fraction:
        t = self._peek()
        if t is None or t.kind != "open":
            raise _NotAFormulaError
        self.at += 1
        value = self._sum()
        closing = self._peek()
        if closing is None or closing.kind != "close":
            raise _NotAFormulaError
        if (t.text, closing.text) not in (("(", ")"), ("{", "}")):
            raise _NotAFormulaError
        self.at += 1
        return value

    def _atom(self) -> Fraction:
        t = self._peek()
        if t is None:
            raise _NotAFormulaError
        if t.kind == "num":
            self.at += 1
            following = self._peek()
            if following and following.kind in ("num", "frac"):
                raise _NotAFormulaError  # "2 1/2" and "2\frac{1}{2}" are mixed numbers
            return next(self.choice)
        if t.kind == "open":
            return self._group()
        self.at += 1
        if t.kind == "frac":
            top, bottom = self._group(), self._group()
            if bottom == 0:
                raise _NotAFormulaError
            return top / bottom
        if t.kind == "sqrt":
            value = self._group() if (n := self._peek()) and n.kind == "open" else self._atom()
            return self._root(value)
        if t.kind == "binom":
            n, k = self._group(), self._group()
            if n.denominator != 1 or k.denominator != 1 or not 0 <= k <= n <= 100:
                raise _NotAFormulaError
            return Fraction(math.comb(int(n), int(k)))
        raise _NotAFormulaError

    def _root(self, value: Fraction) -> Fraction:
        if not 0 <= value < 10**30:
            raise _NotAFormulaError
        top, bottom = math.isqrt(value.numerator), math.isqrt(value.denominator)
        if top**2 == value.numerator and bottom**2 == value.denominator:
            return Fraction(top, bottom)
        self.rounded = True
        return Fraction(math.sqrt(value))


def _limited(value: Fraction) -> Fraction:
    if abs(value) > _MAX_SIZE or value.denominator > _MAX_SIZE:
        raise _NotAFormulaError
    return value


def _choices(side: list[_Token]) -> list[list[tuple[Fraction, int]]]:
    out = []
    for t in side:
        if t.kind == "num":
            percent = t.text.endswith("%")
            options = readings(t.text.rstrip("% "))
            if not options:
                raise _NotAFormulaError
            out.append([(r.value / (100 if percent else 1), r.decimals) for r in options])
    return out


def _compare(text: str, left: list[_Token], rel: str, right: list[_Token]) -> WrongFormula | None:
    rel = _SIGN.get(rel, rel)
    both = [*left, *right]
    plain = _plain(right)
    if rel in "=≈≔" and not plain and _plain(left):
        if rel == "≔" or any(t.kind == "unit" for t in left):
            return None  # "5 pairs = 5 × 2 = 10 shoes"
        left, right, plain = right, left, True  # "14 = 2 × 7": the formula is on the right
    if _plain(left) and plain and rel in "=≈≔":
        return None  # "3 = 4" is an assignment or an assumption, not a calculation
    if rel == "≔" and not (plain and any(t.kind == "op" for t in left)):
        return None
    ordering = rel in "<>≤≥"
    if ordering and _VERSION.search(text[max(0, both[0].start - 60) : both[-1].end + 20]):
        return None
    percent = any(t.text.endswith("%") for t in both if t.kind == "num")
    if percent and any(t.kind == "op" and t.text in "+-−" for t in both):
        return None  # "100 + 21%" can mean several things
    added = all(t.text in "+-−" for t in both if t.kind not in ("num", "unit", "open", "close"))
    right_options = [right]
    if len(right) > 1 and right[-1].kind == "fact":
        right_options.append(right[:-1])  # "3 + 5 = 8!"
    nearest: tuple[Fraction, Fraction] | None = None
    for candidate in right_options:
        try:
            for a, b, exact, unit in _values(left, candidate):
                if ordering:
                    if _holds(a.value, rel, b.value):
                        return None
                    nearest = (Fraction(0), a.value - b.value)
                    continue
                if _same(a, b, exact, unit, rel, added) or _converted(
                    a.value, b.value, percent, both
                ):
                    return None
                distance = abs(a.value - b.value)
                if nearest is None or distance < nearest[0]:
                    nearest = (distance, a.value)
        except (_NotAFormulaError, StopIteration, OverflowError):
            return None
    if nearest is None:
        return None
    if ordering:
        sign = "=" if nearest[1] == 0 else ">" if nearest[1] > 0 else "<"
        return WrongFormula(
            f"{_show(left)} {rel} {_show(right)}", f"{_show(left)} {sign} {_show(right)}", True
        )
    shown = "≈" if rel == "≈" else "="
    return WrongFormula(
        f"{_show(left)} {shown} {_show(right)}",
        _format(nearest[1], right[0].text.endswith("%") and plain, both),
    )


def _plain(side: list[_Token]) -> bool:
    kinds = [t.kind for t in side if t.kind != "unit" and t.text not in "-−"]
    return kinds == ["num"]


def _values(
    left: list[_Token], right: list[_Token]
) -> Iterator[tuple[_Value, _Value, bool, Fraction]]:
    options = [_choices(left), _choices(right)]
    if math.prod(len(o) for side in options for o in side) > _MAX_READINGS:
        raise _NotAFormulaError
    divided = any(t.kind == "op" and t.text in "/÷" for t in left)
    for a in itertools.product(*options[0]):
        for b in itertools.product(*options[1]):
            x = _Parser(left, [v for v, _ in a]).parse()
            y = _Parser(right, [v for v, _ in b]).parse()
            whole = not any(d for _, d in (*a, *b)) and not x.rounded and not y.rounded
            simple = _plain(right)
            percent = simple and any(t.text.endswith("%") for t in right)
            decimals = min((d for _, d in b), default=0) if simple else 2
            unit = Fraction(1, 10**decimals * (100 if percent else 1))
            rounds = simple and (divided or _has_fraction(left)) and x.value.denominator != 1
            exact = whole and not percent and not rounds
            yield x, y, exact, unit


def _has_fraction(side: list[_Token]) -> bool:
    return any(t.kind == "frac" for t in side)


def _same(a: _Value, b: _Value, exact: bool, unit: Fraction, rel: str, added: bool) -> bool:
    distance = abs(a.value - b.value)
    if distance == 0:
        return True
    if rel == "≈" and distance <= abs(a.value) / 50:
        return True
    # A sum of amounts leaves less to round than a product.
    return not exact and (distance < unit or (not added and distance <= abs(a.value) / 200))


def _converted(a: Fraction, b: Fraction, percent: bool, tokens: list[_Token]) -> bool:
    """The difference is a change of unit: 1.5 hours × 2 = 180 minutes, 1/4 = 25%."""
    if not a or not b:
        return False
    ratio = max(abs(a / b), abs(b / a))
    if ratio == 100:
        return True
    measures = percent or any(
        t.kind == "unit" and any(w in _MEASURE for w in re.split(r"[ /]", t.text.lower()))
        for t in tokens
    )
    return measures and any(abs(ratio / c - 1) < Fraction(1, 50) for c in _CONVERSIONS)


def _holds(a: Fraction, rel: str, b: Fraction) -> bool:
    return {"<": a < b, ">": a > b, "≤": a <= b, "≥": a >= b}[rel]


# --- showing it -------------------------------------------------------------------------------


def _show(side: list[_Token]) -> str:
    out = ""
    for t in side:
        if t.kind == "unit":
            continue
        if t.kind == "op":
            sign = _SIGN.get(t.text, t.text.lower())
            unary = not out or out.endswith(("(", " "))
            out += sign if unary and sign in "+-" else f" {sign} "
        elif t.kind == "frac":
            out += "frac"
        elif t.kind == "sqrt":
            out += "√"
        elif t.kind == "binom":
            out += "binom"
        elif t.kind == "pow":
            out += "^"
        else:
            out += {"{": "(", "}": ")"}.get(t.text, t.text.replace(" ", ""))
    out = re.sub(r"\((\d+(?:[.,]\d+)*)\)(?!\()", _bare, out)
    return re.sub(r"frac\(([^()]*)\)\(([^()]*)\)", _slash, out).replace("frac(", "(")


def _bare(m: re.Match[str]) -> str:
    before = m.string[: m.start()]
    return m[1] if before.endswith(("^", "√")) else m[0]


def _slash(m: re.Match[str]) -> str:
    return "/".join(p if re.fullmatch(r"[\d.,]+", p) else f"({p})" for p in m.groups())


def _format(value: Fraction, percent: bool, tokens: list[_Token]) -> str:
    whole = value.denominator != 1 and value.denominator < 1000 and _has_fraction(tokens)
    if whole:
        return f"{value.numerator}/{value.denominator}"
    text = f"{float(value * (100 if percent else 1)):.4f}".rstrip("0").rstrip(".")
    comma = any(re.search(r",\d{1,2}(?!\d)", t.text) for t in tokens if t.kind == "num")
    return (text.replace(".", ",") if comma else text) + ("%" if percent else "")
