"""Origin of the figures in an answer (spec-fase4 J1-J3)."""

import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mapme.arithmetic import wrong_calculations
from mapme.export import to_csv
from mapme.figures import trace_figures
from mapme.load import load_trace, read_trace
from mapme.report import to_markdown, to_pdf
from mapme.server import create_app
from mapme.signals import SignalKind, find_signals

FIXTURES = Path(__file__).parent / "fixtures"
QUESTION = "Een klant koopt 3 broden van 2,50 euro (6% btw). Wat is het totaal?"


def trace(thinking, answer, prompt=QUESTION):
    return load_trace(f"<think>{thinking}</think>{answer}", prompt=prompt)


def origins(t):
    return {f.value: (f.origin, f.node_id) for f in trace_figures(t).answer}


def unsourced(t):
    return [s.expected for s in find_signals(t) if s.kind is SignalKind.UNSOURCED]


def test_each_figure_gets_its_origin():
    t = trace(
        "Eerst 3 × 2,50 = 7,50 euro.\n\nHet leveringsbedrag is 4,95 euro.",
        "Voor 3 broden betaal je 7,50 euro, plus 4,95 en 1,06 × 7,50 = 7,95 euro. Korting: 88,13.",
    )
    assert origins(t) == {
        "3": ("question", None),
        "7,50": ("calculated", "n1"),
        "4,95": ("stated", "n2"),
        "1,06": ("answer", None),
        "7,95": ("answer_calculated", None),
        "88,13": ("answer", None),
    }
    assert unsourced(t) == ["88,13"]  # 1,06 follows from the 6% in the question


def test_an_error_is_followed_to_the_answer():
    t = trace("De btw is 14,40 × 0,21 = 3,24.\n\nDus 14,40 + 3,24 = 17,64.", "Samen 17,64 euro.")
    assert origins(t) == {"17,64": ("tainted", "n2")}


def test_a_corrected_error_does_not_taint_the_answer():
    t = trace(
        "De btw is 14,40 × 0,21 = 3,24.\n\nWacht, 14,40 × 0,21 = 3,024.\n\n"
        "Dus 14,40 + 3,024 = 17,424.",
        "Samen 17,42 euro.",
    )
    assert origins(t) == {"17,42": ("calculated", "n3")}


def test_real_wrong_answer_leads_back_to_the_wrong_sum():
    t = read_trace(FIXTURES / "live_errors" / "deepseek_r1_1.5b_receipt_wrong_answer.json")
    found = origins(t)
    assert found["8,00"] == ("miscalculated", None)
    assert found["25,424"] == ("tainted", None)


@pytest.mark.parametrize("path", sorted((FIXTURES / "live").glob("*.json")), ids=lambda p: p.stem)
def test_no_false_alarm_on_real_traces(path):
    """These answers were checked by hand: every figure is right."""
    t = read_trace(path)
    assert unsourced(t) == []
    assert not {o for o, _ in origins(t).values()} & {"answer", "miscalculated", "tainted"}


@pytest.mark.parametrize(
    "answer",
    [
        "Zie art. 39bis, artikel 45 en § 77 van het wetboek.",
        "Dit geldt vanaf 31/12/2026, dus 31 december 2026 of in 2027, om 17:30.",
        "**Stap 14:** klaar.\n\n15. Punt vijftien.",
        "Vak 54 en rooster 59 van de aangifte.",
        "Er zijn 2 mogelijkheden.",
        "Je betaalt € 7.50.",
        "Afgerond 8 euro per 3 broden, dus 7,5.",
        "Dat is 6 procent, of 0,06.",
        "De prijs is 2,5 maal 3.",
    ],
)
def test_references_dates_and_notations_are_not_unsourced(answer):
    assert unsourced(trace("Eerst 3 × 2,50 = 7,50 euro.", answer)) == []


def test_percentage_and_amount_with_the_same_digits_differ():
    t = trace("Het tarief is 21%.", "Het tarief is 21%.", prompt="Welk tarief? Budget: 21 euro.")
    assert origins(t) == {"21%": ("stated", "n1")}


def test_unused_figures_of_the_question_are_listed():
    t = trace(
        "Eerst 3 × 2,50 = 7,50.\n\nMet btw: 7,50 × 1,06 = 7,95.",
        "7,95",
        prompt="3 broden van 2,50 (6% btw) en 12 blikjes van 1,20 op 1/12/2026?",
    )
    assert trace_figures(t).unused == ["12", "1,20"]


def test_number_words_count_as_a_source():
    t = trace("The customer buys three loaves.", "She buys 3.", prompt="Three loaves, 12 cans?")
    assert origins(t) == {"3": ("question", None)}


def test_nothing_to_compare_with_gives_no_signal():
    assert unsourced(trace("Even denken.", "Het is 88,13 euro.", prompt="")) == []
    assert unsourced(load_trace("Het is 88,13 euro.", prompt=QUESTION)) == []
    exported = load_trace(trace("Even denken.", "Het is 88,13 euro.").to_json())
    assert trace_figures(exported) is None and unsourced(exported) == []


def test_api_reports_and_csv_show_the_origin():
    t = trace("Eerst 3 × 2,50 = 7,50 euro.", "Het is 7,50 euro en 88,13.")
    assert "| 7,50 | berekend in stap 1, nagerekend |" in to_markdown(t)
    assert "Cijfers uit de vraag die niet terugkomen: 6%" in to_markdown(t)
    assert to_pdf(t).startswith(b"%PDF")
    assert "7,50,calculated,n1" in to_csv(t)["figures.csv"].replace('"', "")
    client = TestClient(create_app(), base_url="http://localhost")
    body = {"text": t.to_json(include_raw=True)}
    view = client.post("/api/import", json=body).json()
    assert view["figures"]["answer"][0] == {
        "value": "7,50",
        "origin": "calculated",
        "node_id": "n1",
    }
    assert view["figures"]["unused"] == ["6%"]
    assert view["signals"][-1]["kind"] == "unsourced"
    json.dumps(view)


def test_calculation_after_a_bold_label_is_checked():
    assert [w.expected for w in wrong_calculations("- **Totaal:** 8 + 17 = 26")] == ["25"]


def test_hostile_input_stays_fast():
    numbers = " ".join(f"{i * 7919 % 1000003}.{i % 89:02}" for i in range(20_000))
    t = trace(numbers, numbers[::-1], prompt=numbers[:50_000])
    start = time.perf_counter()
    find_signals(t)
    trace_figures(t)
    chain = " ".join(f"{i} + 1 = {i + 2}" for i in range(12_000))
    find_signals(trace(chain, chain))
    assert time.perf_counter() - start < 15
