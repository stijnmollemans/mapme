"""Rules that came out of the measurement on ReasoningFlow (spec-verbanden §6)."""

from mapme.links import NEAR
from mapme.parsers import RawTrace
from mapme.segment import build_trace


def pairs(*steps):
    raw = RawTrace("\n\n".join(steps), "", "test")
    trace = build_trace(raw, prompt="", adapter="import")
    return {(e.source, e.target) for e in trace.edges}


def test_a_figure_with_two_possible_sources_gives_no_link():
    steps = ["The rent is 450.", "It rains.", "The fee is 450.", "The sun shines.", "Take 450."]
    assert not pairs(*steps) & {("n5", "n1"), ("n5", "n3")}


def test_a_figure_from_long_ago_gives_no_link():
    rain = [f"Rain on roof {chr(97 + i)}." for i in range(NEAR)]
    assert ("n11", "n1") in pairs("The rent is 450.", *rain[:-1], "Take 450.")
    assert ("n12", "n1") not in pairs("The rent is 450.", *rain, "Take 450.")


def test_a_variable_links_only_at_its_first_use():
    found = pairs("Let k = 70.", "It rains.", "Now k grows.", "The sun shines.", "Then k shrinks.")
    assert ("n3", "n1") in found
    assert ("n5", "n1") not in found
