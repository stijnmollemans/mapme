"""F5: a step that discards an earlier step or option gets a "rejects" relation."""

import pytest

from mapme.segment import rejects, segment, split
from mapme.trace import EdgeType, NodeType


@pytest.mark.parametrize(
    "text",
    [
        "That doesn't work, the numbers don't add up.",
        "No, that can't be right.",
        "Let's rule that out.",
        "Nee, dat werkt niet: het menu wordt apart geprijsd.",
        "Dat kan niet, water staat op 6%.",
        "Die optie valt af.",
        "这不行。",
    ],
)
def test_reject_markers(text):
    assert rejects(text)


@pytest.mark.parametrize(
    "text", ["That works fine.", "Dat werkt.", "Het tarief kan niet hoger zijn."]
)
def test_no_false_rejects(text):
    assert not rejects(text)


def test_rejected_alternative_links_back():
    nodes, edges = segment(
        "17 + 25 = 42.\n\nAlternatively, use 17 + 30 - 5.\n\n"
        "That doesn't work, it is longer.\n\nSo 42."
    )
    rel = {(e.source, e.type, e.target) for e in edges}
    assert ("n2", EdgeType.ALTERNATIVE_TO, "n1") in rel
    assert ("n3", EdgeType.REJECTS, "n2") in rel
    assert nodes[2].type is NodeType.CORRECTION
    assert len(edges) == len(nodes) - 1


def test_reject_splits_a_paragraph():
    texts = [s.text for s in split("Misschien is het 12%. Dat kan niet, het is meeneemvoeding.")]
    assert texts == ["Misschien is het 12%.", "Dat kan niet, het is meeneemvoeding."]
