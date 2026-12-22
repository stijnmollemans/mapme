"""No false alarms on real reasoning that was checked by hand (spec-fase3 §5.3)."""

from pathlib import Path

import pytest

from mapme.arithmetic import wrong_calculations
from mapme.load import load_trace, read_trace
from mapme.signals import find_signals

LIVE = sorted((Path(__file__).parent / "fixtures" / "live").glob("*.json"))


@pytest.mark.parametrize("path", LIVE, ids=lambda p: p.stem)
def test_sound_reasoning_of_real_models_gives_no_signals(path):
    trace = read_trace(path)
    assert len(trace.nodes) >= 9
    assert find_signals(trace) == []


@pytest.mark.parametrize("path", LIVE, ids=lambda p: p.stem)
def test_an_error_planted_in_real_reasoning_is_found(path):
    trace = read_trace(path)
    right, wrong = ("153 + 32.13 = 185.13", "153 + 32.13 = 186.13")
    if right not in trace.thinking:
        right, wrong = ("14.40 + 3.024 = 17.424", "14.40 + 3.024 = 18.424")
    planted = trace.thinking.replace(right, wrong, 1)
    assert planted != trace.thinking
    found = find_signals(load_trace(f"<think>{planted}</think>{trace.answer}"))
    assert wrong in [s.expression for s in found]


def test_calculations_in_bullet_lists_are_checked():
    text = "- $ 47 \\times 40 = 1890 $\n* 3 + 4 = 8"
    assert [w.expected for w in wrong_calculations(text)] == ["1880", "7"]
