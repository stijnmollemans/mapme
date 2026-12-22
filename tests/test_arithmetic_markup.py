"""Calculations in bold or LaTeX markup, as models write their answers."""

import pytest

from mapme.arithmetic import wrong_calculations


@pytest.mark.parametrize(
    "text",
    [
        "Dus **7,50 + 0,45 = 8,00**.",
        "Dus **7,50 + 0,45** = 8,00.",
        "**7,50 + 0,45 = 8,00**",
        "Totaal: 7{,}50 + 0{,}45 = 8{,}00 euro",
    ],
)
def test_marked_up_calculations_are_checked(text):
    assert [w.expected for w in wrong_calculations(text)] == ["7,95"]


def test_a_latex_percentage_is_checked():
    assert [w.expected for w in wrong_calculations(r"180 \times 15\% = 28")] == ["27"]
    assert list(wrong_calculations(r"180 \times 15\% = 27")) == []


@pytest.mark.parametrize(
    "text",
    [
        "Dus **7,50 + 0,45 = 7,95**.",
        "2 ** 3 + 4 = 12",
        "2**3 + 4 = 12",
        "x **3 + 4 = 12",
        r"0{,}45 + 1 = 1{,}45",
        r"100\% - 15\% = 85\%",
        r"(1 + 21\%) \times 100 = 121",
    ],
)
def test_right_calculations_and_powers_give_no_alarm(text):
    assert list(wrong_calculations(text)) == []
