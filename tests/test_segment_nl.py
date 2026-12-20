"""Dutch discourse markers (acceptance report §3, F4): found missing in the v1 acceptance test."""

import pytest

from mapme.segment import classify, segment, split
from mapme.trace import EdgeType, NodeType


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Maar wacht, wordt de maaltijd ter plaatse geconsumeerd?", NodeType.CORRECTION),
        ("Wacht even, dat is 12%.", NodeType.CORRECTION),
        ("Nee, wacht, het tarief is 21%.", NodeType.CORRECTION),
        ("Dat klopt niet, de korting gaat eerst.", NodeType.CORRECTION),
        ("Een alternatieve lezing is dat het om een menu gaat.", NodeType.TANGENT),
        ("Een andere interpretatie: het is een cateringdienst.", NodeType.TANGENT),
        ("Aan de andere kant kan het ook een dienst zijn.", NodeType.TANGENT),
        ("Of misschien bedoelt de gebruiker iets anders.", NodeType.TANGENT),
        ("Even nakijken: 17 + 25 = 42.", NodeType.CHECK),
        ("Laat me dat nog eens nakijken.", NodeType.CHECK),
        ("Ik ga ervan uit dat de prijzen inclusief btw zijn.", NodeType.ASSUMPTION),
        ("Ik neem aan dat het om een kmo gaat.", NodeType.ASSUMPTION),
        ("Kortom: 6% voor de maaltijd.", NodeType.CONCLUSION),
        ("Samengevat geldt 21% voor frisdrank.", NodeType.CONCLUSION),
    ],
)
def test_dutch_markers(text, expected):
    assert classify(text, index=2, total=6) is expected


def test_dutch_markers_split_a_paragraph():
    texts = [
        s.text
        for s in split("Dat is 6%. Maar wacht, ter plaatse is het 12%. Kortom: het hangt ervan af.")
    ]
    assert texts == [
        "Dat is 6%.",
        "Maar wacht, ter plaatse is het 12%.",
        "Kortom: het hangt ervan af.",
    ]


def test_dutch_relations():
    _, edges = segment(
        "Voeding valt onder 6%.\n\nMaar wacht, ter plaatse is het 12%.\n\n"
        "Een alternatieve lezing is een menu.\n\nKortom: het hangt ervan af."
    )
    rel = {(e.source, e.type, e.target) for e in edges}
    assert ("n2", EdgeType.CORRECTS, "n1") in rel
    assert ("n3", EdgeType.ALTERNATIVE_TO, "n2") in rel
