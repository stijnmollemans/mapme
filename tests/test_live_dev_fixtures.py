"""Real runs on questions from software work: units inside LaTeX, long sums, a real mistake."""

from pathlib import Path

import pytest

from mapme.figures import trace_figures, unsourced_figures
from mapme.load import load_trace, read_trace
from mapme.signals import SignalKind, find_signals

FIXTURES = Path(__file__).parent / "fixtures"
RIGHT = sorted((FIXTURES / "live_dev").glob("*.json"))


@pytest.mark.parametrize("path", RIGHT, ids=lambda p: p.stem)
def test_right_answers_raise_no_alarm(path):
    trace = read_trace(path)
    assert unsourced_figures(trace) == []
    assert not {s.kind for s in find_signals(trace)} - {SignalKind.REPEATED}
    assert not {f.origin for f in trace_figures(trace).answer} & {"answer", "miscalculated"}


def test_a_real_wrong_sum_is_found():
    trace = read_trace(FIXTURES / "live_errors" / "deepseek_r1_1.5b_backoff_wrong_answer.json")
    (signal,) = find_signals(trace)
    assert signal.kind == SignalKind.ARITHMETIC and signal.expected == "6200"
    origins = {f.value: f.origin for f in trace_figures(trace).answer}
    assert origins["5,800"] == "miscalculated"


def test_units_do_not_turn_a_conversion_into_a_mistake():
    text = r"<think>So 2 \text{ h} + 30 \text{ min} = 150 \text{ min}.</think>$150$ minutes"
    trace = load_trace(text, prompt="How long are 2 h and 30 min?")
    assert find_signals(trace) == []
