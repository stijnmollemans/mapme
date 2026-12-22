"""Signals (spec-fase3 H1-H4). False alarms matter as much as missed errors."""

import json

import pytest

from mapme.arithmetic import wrong_calculations
from mapme.load import load_trace
from mapme.signals import SignalKind, describe, find_signals, is_complete
from mapme.trace import Trace

RECEIPT = """<think>
De gebruiker vraagt het totaal van een kassabon met 6% en 21% btw.

Eerst de voeding: 3 × 2,50 = 7,50 euro. De btw daarop is 7,50 × 0,06 = 0,45 euro.

Dan de frisdrank: 12 × 1,20 = 14,40 euro. De btw is 14,40 * 0,21 = 3,24 euro.

Dus het totaal is 21,90 + 0,45 + 3,24 = 25,59 euro.

Wacht, ik moet de btw op frisdrank nakijken. 14,40 × 0,21 = 3,02 euro.

Dus het totaal is 21,90 + 0,45 + 3,02 = 25,37 euro.
</think>
Het totaal is 25,59 euro."""


def kinds(trace):
    return [(s.kind.value, s.node_id) for s in find_signals(trace)]


@pytest.mark.parametrize(
    ("text", "expression", "expected"),
    [
        ("17 + 25 = 41", "17 + 25 = 41", "42"),
        ("De btw is 14,40 * 0,21 = 3,24 euro.", "14,40 × 0,21 = 3,24", "3,024"),
        (r"$14.40 \times 0.21 = 3.24$", "14.40 × 0.21 = 3.24", "3.024"),
        ("€ 21,90 + € 0,45 = € 22,34", "21,90 + 0,45 = 22,34", "22,35"),
        ("1.200 + 300 = 1.600", "1.200 + 300 = 1.600", "1500"),
        ("2 + 3 × 4 = 15", "2 + 3 × 4 = 15", "14"),
        ("200 × 21% = 24", "200 × 21% = 24", "42"),
        ("10 - 13 = 3", "10 - 13 = 3", "-3"),
        ("1.234,50 + 0,50 = 1.236,00", "1.234,50 + 0,50 = 1.236,00", "1235"),
        ("100 / 3 ≈ 35", "100 / 3 ≈ 35", "33.3333"),
        ("so 7 x 8 = **54**.", "7 × 8 = 54", "56"),
    ],
)
def test_wrong_calculations_are_found(text, expression, expected):
    assert [(w.expression, w.expected) for w in wrong_calculations(text)] == [
        (expression, expected)
    ]


@pytest.mark.parametrize(
    "text",
    [
        "17 + 25 = 42",
        "14,40 × 0,21 = 3,02",  # rounded
        "14.40 * 0.21 = 3.024",
        "100 / 3 = 33.33 and 100 / 3 ≈ 33 and 2 / 3 = 0.66",
        "1.200 + 300 = 1.500 and 1,200 + 300 = 1,500 and 1.5 + 0.125 = 1.625",
        "1.234,50 + 0,50 = 1.235,00",
        "2 + 3 × 4 = 14 and 2 + 3 × 4 = 20",  # precedence, or read from left to right
        "3 / 12 = 25% and 200 × 21% = 42",
        "10 - 13 = -3",
        "x + 3 × 4 = 20 and 2x + 3 = 7 and y - 3 - 2 = 5",  # unknowns
        "(1 + 2) × 3 + 4 = 13 and 2 × (3 + 4) = 14",  # brackets
        "10^2 + 5 = 105 and 3² + 4² = 25 and log 8 + 2 = 5",
        "3 × 4 = 2 × 6 = 12",
        "Is 3 × 7 = 20? No.",
        "10 + 5 = 3 (mod 12)",
        "2 × 1.5 = 3 million and 5 × 200 = 1 km",
        "100 + 21% = 121",
        "3 + 4 = 7…, 21,90 + 0,45 = 22,…",
        "on 2026-12-22 = Tuesday, version 1.2.3 + 1 = 2",
        "5 / 0 = 0",
        "1 234 + 5 = 1 239",
    ],
)
def test_correct_or_ambiguous_calculations_are_left_alone(text):
    assert list(wrong_calculations(text)) == []


def test_receipt_points_to_the_error_and_the_wrong_answer():
    trace = load_trace(RECEIPT)
    assert kinds(trace) == [
        ("arithmetic", "n3"),
        ("revised", "n4"),
        ("answer_mismatch", "n6"),
    ]
    index = {n.id: i for i, n in enumerate(trace.nodes, start=1)}
    text = [describe(s, index) for s in find_signals(trace)]
    assert text == [
        "Berekening klopt niet: 14,40 × 0,21 = 3,24 (verwacht 3,024)",
        "Uitkomst 25,59 is later herzien in stap 6",
        "Uitkomst 25,37 van deze conclusie staat niet in het antwoord",
    ]


def test_a_sound_trace_has_no_signals():
    sound = RECEIPT.replace("3,24", "3,02").replace("25,59", "25,37")
    assert find_signals(load_trace(sound)) == []


def test_a_rounded_answer_matches():
    ok = load_trace("<think>We divide.\n\nSo the result is 33.3333.</think>About 33.33 euro.")
    assert find_signals(ok) == []


def test_loops_are_reported_once_with_a_count():
    line = "Let me think about the rate for soft drinks in the shop."
    trace = load_trace(f"<think>{line}\n\nOther words here.\n\n{line}\n\n{line} </think>ok")
    (signal,) = find_signals(trace)
    assert (signal.kind, signal.node_id, signal.related) == (SignalKind.REPEATED, "n3", "n1")
    assert signal.count == 2


def test_same_sentence_with_other_figures_is_not_a_loop():
    steps = [f"The VAT on item {i} costing {i}0 euro is due now." for i in (1, 2)]
    assert find_signals(load_trace("<think>" + "\n\n".join(steps) + "</think>ok")) == []


def test_open_ending_and_missing_answer():
    trace = load_trace("<think>It is A.\n\nWait, maybe that is wrong")
    assert kinds(trace) == [("open_doubt", "n2"), ("no_answer", "n2")]


def test_export_without_raw_text_is_checked_on_summaries_and_marked_incomplete():
    trace = load_trace(RECEIPT)
    assert is_complete(trace)
    redacted = Trace.from_json(trace.to_json())
    assert not is_complete(redacted)
    assert "answer_mismatch" in {s.kind.value for s in find_signals(redacted)}


def test_signals_carry_no_sentences_from_the_raw_reasoning():
    secret = "SYSTEM PROMPT internal code never reveal"
    trace = load_trace(f"<think>First.\n\nFine. {secret}: 17 + 25 = 41 {secret}</think>42")
    dumped = json.dumps([s.to_dict() for s in find_signals(trace)])
    assert "17 + 25 = 41" in dumped and "SYSTEM" not in dumped and "secret" not in dumped


def test_hostile_input_stays_fast():
    import time

    t0 = time.perf_counter()
    list(wrong_calculations("1 + " * 50_000 + "= 3"))
    list(wrong_calculations("1.000," * 50_000))
    list(wrong_calculations("9" * 200_000 + " + 1 = 3"))
    assert time.perf_counter() - t0 < 5
