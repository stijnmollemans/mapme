"""Random calculations in many notations: right ones stay silent, wrong ones are found."""

import random
from decimal import ROUND_HALF_UP, Decimal

from mapme.arithmetic import wrong_calculations

CENT = Decimal("0.01")
STYLES = [
    lambda x: f"{x:,}".translate(str.maketrans(",.", ".,")),  # 1.234,56
    lambda x: f"{x:,}",  # 1,234.56
    lambda x: str(x).replace(".", ","),
    str,
]
TEMPLATES = [
    "Dus {} = {} euro.",
    "Dus **{} = {}**.",
    r"\[ {} = {} \text{{ euro}} \]",
    "- {} = {}, klaar",
    "| {} = {} |",
]


def test_random_calculations():
    rng = random.Random(7)
    for _ in range(4000):
        write = rng.choice(STYLES)
        a, b, c = (Decimal(rng.randint(100, 999_999)) / 100 for _ in range(3))
        rate = rng.choice([6, 12, 21])
        times = rng.choice(["×", "*", "x", r"\times"])
        left, value = rng.choice(
            [
                (f"{write(a)} + {write(b)} + {write(c)}", a + b + c),
                (f"{write(a + b)} - {write(b)}", a),
                (f"{write(a)} {times} {write(b)}", a * b),
                (f"{write(a)} {times} {rate}%", a * rate / 100),
                (f"{write(a)} / {write(b)}", a / b),
            ]
        )
        value = value.quantize(CENT, ROUND_HALF_UP)
        template = rng.choice(TEMPLATES)
        right = template.format(left, write(value))
        assert list(wrong_calculations(right)) == [], right
        wrong = template.format(left, write(value + max(Decimal(2), (value / 10).quantize(CENT))))
        assert list(wrong_calculations(wrong)), wrong
