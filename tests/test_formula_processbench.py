"""Right reasoning from ProcessBench (development half) on which the first rules raised an alarm."""

import pytest

from mapme.load import load_trace
from mapme.signals import ERROR_KINDS, find_signals


def errors(thinking):
    trace = load_trace(f"<think>{thinking}</think>ok")
    return [(s.expression, s.expected) for s in find_signals(trace) if s.kind in ERROR_KINDS]


@pytest.mark.parametrize(
    "text",
    [
        "- On Monday: 5 pairs = 5 * 2 = 10 shoes\n- On Friday: 30 pairs = 30 * 2 = 60 shoes",
        "20 dimes = 20 x $0.10 = $2.00. 40 nickels = 40 x $0.05 = $2.00.",
        "Tripling $13 gives $13 × 3 = $39.",
        r"Rate per minute for 20 frogs = $\frac{1800}{9}$ = 200 flies per minute.",
        r"\[ b = 2cd = 2(\sqrt{3})(-1) = -2\sqrt{3} \]",
        r"\[ P = 3s = 3\sqrt{3} \]",
        r"So, \[7(49 - 3ab) = 42\] and \[49 - 3ab = 6\]",
        r"\[2ab = 75 \times 5400\] \[2ab = 405000\]",
        r"we get: \[ 2h + \frac{7}{2} = \frac{5}{2}, \] \[ 2h = \frac{5}{2} - \frac{7}{2}, \]",
        r"\[ 4m \leq 1 + \sqrt{8m + 393} < 4m + 2 \]",
        r"\[ \frac{90}{123} < k < \frac{180}{123} \approx 0.732 < k < 1.463 \]",
        "\\[ 2 + \\sqrt{1} = 1 \\]\n\\[ 2 + 1 = 1 \\]\n(False)",
        r"\[ x - 4 = 1 \implies x = 5 \] \[ x - 4 = 11 \implies x = 15 \]",
        r"- \( x - 9 = 0 \) gives \( x = 9 \)" + "\n" + r"- \( x + 2 = 0 \) gives \( x = -2 \)",
        r"$$900 - 9y + 5y = 640,$$ which simplifies further to: $$900 - 4y = 640.$$",
        r"\(n^2 - 4n = 0 \), so \( n(n - 4) = 0 \). Since \( n \) is positive, \( n = 4 \).",
        r"\[ x^2 - x - 72 = 0 \] so we get \[x = 9.\]",
        r"\[ \cos^2 y = \frac{1}{4} \] so we get \[ \cos y = \pm \frac{1}{2} \]",
        r"\[ 3 \cdot 4 = 4 \cdot n \] Simplify this to: \[ 12 = 4n \]",
        r"to get \(5(-y) - 9y = 42\), which gives \(-5y - 9y = 42\), or \(-14y = 42\).",
        r"If \( n = 1 \), Bob wins by subtracting \( 1^2 = 1 \) from \( n \), so \( n = 0 \).",
    ],
)
def test_right_reasoning_gives_no_alarm(text):
    assert errors(text) == []


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (r"\[ \$20 - \$13.00 = \$6.00 \]", ("20 - 13.00 = 6.00", "7")),
        (
            "Total cost = $4.20 + $9.45 + $1.35 = $14.99 (round to two decimal places).",
            ("4.20 + 9.45 + 1.35 = 14.99", "15"),
        ),
        (r"Second, \(168 = 2^3 \times 7\).", ("2^3 × 7 = 168", "56")),
        (
            "If Sam had 70 loaves, then the bakery has 7 * 70 - 40 = 470 - 40 = 430 loaves.",
            ("7 × 70 - 40 = 470 - 40", "450"),
        ),
        (r"\(2x + 6 = 28\), so \(2x = 21\)", ("2x + 6 = 28 → 2x = 21", "x = 11")),
    ],
)
def test_wrong_steps_are_found(text, expected):
    assert errors(text) == [expected]
