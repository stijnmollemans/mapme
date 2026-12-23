"""French reasoning text and French texts of the interface (spec N6)."""

import re
from pathlib import Path

import pytest

from mapme.load import load_trace
from mapme.segment import classify, split
from mapme.signals import find_signals
from mapme.summarise import PROMPT, PROMPT_FR, PROMPT_NL, prompt_for
from mapme.trace import DISCLAIMER, INTERNALS_DISCLAIMER, EdgeType, NodeType

UI = Path(__file__).parents[1] / "ui" / "src"


def example():
    sample = (UI / "sample.ts").read_text(encoding="utf-8").split("  fr: {")[1]
    prompt = re.search(r'prompt: "(.*)"', sample)[1]
    return load_trace(re.search(r"text: `(.*?)`", sample, flags=re.S)[1], prompt=prompt)


def test_the_french_example_shows_what_the_other_languages_show():
    trace = example()
    assert [n.type for n in trace.nodes] == [
        NodeType.REPHRASE,
        NodeType.DERIVATION,
        NodeType.DERIVATION,
        NodeType.CONCLUSION,
        NodeType.CORRECTION,
        NodeType.CONCLUSION,
    ]
    assert ("n5", EdgeType.CORRECTS, "n4") in {(e.source, e.type, e.target) for e in trace.edges}
    assert [(s.kind, s.node_id, s.expected) for s in find_signals(trace)] == [
        ("arithmetic", "n3", "240"),
        ("revised", "n4", "430"),
        ("answer_mismatch", "n6", "420"),
    ]


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Mais attendez, le tarif est de 21 %.", NodeType.CORRECTION),
        ("Non, ce n'est pas correct.", NodeType.CORRECTION),
        ("Ça ne marche pas.", NodeType.CORRECTION),
        ("Vérifions : 17 + 25 = 42.", NodeType.CHECK),
        ("Je dois vérifier la sortie.", NodeType.CHECK),
        ("D’un autre côté, c'est un service.", NodeType.TANGENT),
        ("Une autre approche consiste à diviser.", NodeType.TANGENT),
        ("Supposons que le prix soit hors taxe.", NodeType.ASSUMPTION),
        ("Par conséquent, le total est 42.", NodeType.CONCLUSION),
        ("Donc d'abord les frais.", NodeType.DERIVATION),
    ],
)
def test_french_markers(text, expected):
    assert classify(text, index=2, total=6) is expected


def test_french_markers_split_a_paragraph():
    text = "Cela fait 6. Attendez, il y en a deux. Donc 12. La donnée reste."
    assert [s.text for s in split(text)] == [
        "Cela fait 6.",
        "Attendez, il y en a deux.",
        "Donc 12. La donnée reste.",
    ]


def test_french_numbers_written_out_and_references_raise_no_signal():
    text = (
        "<think>Deux articles à 3 euros : 2 × 3 = 6 euros.</think>Étape 1 : 6 euros le 3 février."
    )
    trace = load_trace(text, prompt="Combien coûtent deux articles à 3 euros ?")
    assert find_signals(trace) == []


def test_the_english_verb_attends_is_not_a_correction():
    assert classify("Attends to both cases.", index=2, total=6) is NodeType.DERIVATION
    assert classify("Attends, c'est faux.", index=2, total=6) is NodeType.CORRECTION


def test_a_summary_is_asked_in_the_language_of_the_step():
    assert prompt_for("Donc le total est de 6 euros pour les deux.").startswith(PROMPT_FR)
    assert prompt_for("Dus het totaal is 6 euro voor de twee.").startswith(PROMPT_NL)
    assert prompt_for("So the total is 6 euros for the two.").startswith(PROMPT)
    assert prompt_for("2 + 2 = 4").startswith(PROMPT)


def test_every_disclaimer_has_a_french_version():
    french = (UI / "fr.ts").read_text(encoding="utf-8")
    for disclaimer in (DISCLAIMER, INTERNALS_DISCLAIMER):
        assert f'"{disclaimer.split(" / ")[1]}":' in french
