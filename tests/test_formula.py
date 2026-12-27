"""Formulas and claims that spec-fouten.md adds. False alarms matter as much as missed errors."""

import random
import time

import pytest

from mapme.formula import wrong_formulas
from mapme.load import load_trace
from mapme.signals import ERROR_KINDS, SignalKind, describe, find_signals


def errors(thinking, answer="ok", prompt=""):
    trace = load_trace(f"<think>{thinking}</think>{answer}", prompt=prompt)
    return [
        (s.kind.value, s.expression, s.expected)
        for s in find_signals(trace)
        if s.kind in ERROR_KINDS
    ]


@pytest.mark.parametrize(
    ("text", "kind", "expression", "expected"),
    [
        ("(120 + 80 + 100) / 3 = 110.", "arithmetic", "(120 + 80 + 100) / 3 = 110", "100"),
        ("2^12 = 2048", "arithmetic", "2^12 = 2048", "4096"),
        ("3² + 4² = 26", "arithmetic", "3^2 + 4^2 = 26", "25"),
        (r"\frac{3}{4} + \frac{1}{6} = \frac{4}{10}", "arithmetic", "3/4 + 1/6 = 4/10", "11/12"),
        (r"so $\sqrt{16} + 3 = 8$", "arithmetic", "√16 + 3 = 8", "7"),
        ("17 mod 5 = 3.", "arithmetic", "17 mod 5 = 3", "2"),
        ("5! = 100", "arithmetic", "5! = 100", "120"),
        ("2 × (3 + 4) = 2 × 7 = 15", "arithmetic", "2 × 7 = 15", "14"),
        ("$3(4) + 2 \\\\\n&= 15$", "arithmetic", "3(4) + 2 = 15", "14"),
        ("15% of 80 is 14.", "arithmetic", "15% × 80 = 14", "12"),
        ("15% van 80 is 14.", "arithmetic", "15% × 80 = 14", "12"),
        ("16 times 15 is 250.", "arithmetic", "16 × 15 = 250", "240"),
        ("16 keer 15 is 250.", "arithmetic", "16 × 15 = 250", "240"),
        ("16 fois 15 est 250.", "arithmetic", "16 × 15 = 250", "240"),
        ("6 boxes * 12 eggs/box = 70 eggs", "arithmetic", "6 × 12 = 70", "72"),
        ("The sum of 3, 4, and 5 is 13.", "arithmetic", "3 + 4 + 5 = 13", "12"),
        (
            "Waits: 20, 40, 80. Adding those up gives 150.",
            "arithmetic",
            "20 + 40 + 80 = 150",
            "140",
        ),
        ("9.11 is larger than 9.9", "comparison", "9.11 > 9.9", "9.11 < 9.9"),
        ("3x = 15.\n\nDivide by 3: x = 6.", "equation", "3x = 15 → x = 6", "x = 5"),
        ("$x/2 = 4$ so $x = 2$", "equation", "x/2 = 4 → x = 2", "x = 8"),
    ],
)
def test_wrong_claims_are_found(text, kind, expression, expected):
    assert errors(text) == [(kind, expression, expected)]


@pytest.mark.parametrize(
    "text",
    [
        "x^2 + 3(4) = 20 and 2x + (3 + 4) = 20",
        "f(3) = 3(2) + 1 = 7 and a(3) - 2(4) = 9",
        "a_1 = 3, a_2 = 2(3) + 1 = 7, P(3) = 1/6, C(5, 2) = 10",
        r"$\log_{10}(100) + 3(2) = 8$ and $\frac{x}{3} = 4$, so $x = 12$",
        r"$\sqrt{50} = 5\sqrt{2} \approx 7.07$ and $2\frac{1}{2} = 2.5$",
        r"$\binom{10}{3} = \frac{10 \cdot 9 \cdot 8}{3 \cdot 2 \cdot 1} = 120$",
        r"$\frac{10}{3} = 3.33$ and 10^{-3} = 0.001",
        r"$x = \frac{-3 \pm 5}{2}$, so x = 1 or x = -4",
        "1.5 hours × 2 = 180 minutes and 120 km / 2 h = 60 km/h = 16.67 m/s",
        "100 ÷ 7 = 14 remainder 2 and (10 + 13) / 5 = 4 R 3",
        "If (3 + 4) = 8 then we stop. (3 + 4) = 8 is false. Is (3 + 4) = 8?",
        "If 3 > 5 then all follows. Version 9.11 > 9.9.",
        "5 more than 3 times 4 is 17. Half of 16 times 15 is 120.",
        "16 times 15 is 240 more than 0. She has 3 times as many as Tom.",
        "S = 1 + 2 + 3 + ... + (10) = 55",
        "The numbers 3, 4, and 5 add up to 12. De som van 3, 4 en 5 is 12.",
        "x + y = 3 so x = 2. x = 3 or x = 4. 3x = 10 so x = 3.33.",
        "Let x = 3. Then 2x + 1 = 7. Next let x = 4. Then 2x + 1 = 9.",
        "3x + 5 = 2x + 9, so x = 4. Hence 7 - x = 3.",
        "3 + 5 = 8! And 200 + 20% = 240, 15/60 = 25%.",
        "9:45 + 30 minutes = 10:15 and 2:3 = 4:6",
    ],
)
def test_right_or_unclear_claims_are_left_alone(text):
    assert errors(text) == []


def test_random_formulas_are_right_until_the_result_changes():
    rng = random.Random(7)
    for _ in range(400):
        a, b, c, d = (rng.randint(2, 40) for _ in range(4))
        formula, value = rng.choice(
            [
                (f"({a} + {b}) × {c}", (a + b) * c),
                (f"{a} × ({b} - {c}) + {d}", a * (b - c) + d),
                (rf"{a}^2 + {b} \cdot {c}", a**2 + b * c),
                (rf"\frac{{{a * b}}}{{{a}}} + ({c})({d})", b + c * d),
                (f"-({a} - {b}) + {c} * {d}", b - a + c * d),
            ]
        )
        assert list(wrong_formulas(f"so {formula} = {value}.")) == [], formula
        (wrong,) = wrong_formulas(f"so {formula} = {value + 3}.")
        assert wrong.expected == str(value), formula


def test_swapped_digits_from_the_question():
    question = "I have 48 GB VRAM and 7 billion parameters."
    assert errors("We have 84 GB VRAM.", prompt=question) == [("misquoted", "84", "48")]
    assert errors("We have 48 GB VRAM. Twice is 96 GB VRAM.", prompt=question) == []
    assert errors("48 + 36 = 84, so 84 GB VRAM.", prompt=question) == []


@pytest.mark.parametrize(
    ("conclusion", "answer", "expected"),
    [
        ("So option A is better.", "Choose option B.", "A"),
        ("So option A is better.", "Choose option A.", None),
        ("So option A is better.", "Option A beats option B.", None),
        ("So the answer is yes.", "No, that fails.", "yes"),
        ("Dus het antwoord is ja.", "Ja, dat klopt.", None),
    ],
)
def test_an_answer_that_turns_the_choice_around(conclusion, answer, expected):
    trace = load_trace(f"<think>We compare both.\n\n{conclusion}</think>{answer}")
    found = [s.expected for s in find_signals(trace) if s.kind is SignalKind.ANSWER_MISMATCH]
    assert found == ([expected] if expected else [])


def test_every_kind_has_a_text_and_no_sentence_from_the_reasoning():
    secret = "never reveal this"
    text = f"{secret} 9.11 > 9.9 {secret}.\n\n{secret}: 3x = 15, {secret} so x = 6."
    trace = load_trace(f"<think>{text}</think>ok")
    signals = find_signals(trace)
    assert {s.kind.value for s in signals} >= {"comparison", "equation"}
    index = {n.id: i for i, n in enumerate(trace.nodes, start=1)}
    assert all("reveal" not in str(s.to_dict()) + describe(s, index) for s in signals)


@pytest.mark.parametrize(
    "piece", ["1+", "(", "1=1=", " ", "\n", "3x = 5 so ", "²", "1, ", "\\frac{"]
)
def test_hostile_input_stays_fast(piece):
    start = time.monotonic()
    errors("1" + piece * (100_000 // len(piece)) + "= 3")
    assert time.monotonic() - start < 10
