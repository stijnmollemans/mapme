"""Half formulas after a LaTeX command or an operator in words are not calculations."""

import pytest

from mapme.arithmetic import wrong_calculations


@pytest.mark.parametrize(
    "text",
    [
        r"\( x \times 3 + 4 = 10 \) with x = 2",
        r"\frac{1}{2} \times 3 + 4 = 5.5",
        r"y \cdot 5 - 2 = 8",
        "2 maal 3 + 4 = 10",
        "2 times 3 + 4 = 10",
        "20 minus 3 + 4 = 21",
    ],
)
def test_a_formula_that_starts_earlier_is_skipped(text):
    assert list(wrong_calculations(text)) == []


@pytest.mark.parametrize(
    "text", [r"\[ 7,50 + 0,45 = 8,00 \text{ euro} \]", r"\quad 7,50 + 0,45 = 8,00"]
)
def test_a_whole_formula_in_latex_is_still_checked(text):
    assert [w.expected for w in wrong_calculations(text)] == ["7,95"]
