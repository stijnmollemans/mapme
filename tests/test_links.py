"""spec-verbanden V1-V5: links between steps that rest on evidence in the text."""

import csv
import io
import json
from pathlib import Path

import pytest

from mapme.analysis import analyse
from mapme.export import to_csv, to_graphml
from mapme.links import reasons
from mapme.load import read_trace
from mapme.parsers import RawTrace
from mapme.report import to_markdown, to_pdf
from mapme.segment import build_trace

LIVE = Path(__file__).parent / "fixtures" / "live"


def relink(name):
    old = read_trace(LIVE / name)
    raw = RawTrace(old.thinking, old.answer, "test")
    return build_trace(raw, prompt=old.prompt, adapter="import")


def trace_of(*steps, prompt="", answer=""):
    raw = RawTrace("\n\n".join(steps), answer, "test")
    return build_trace(raw, prompt=prompt, adapter="import")


def links(trace):
    why = reasons(trace)
    return {(e.source, e.target, e.type.value): why[e.source, e.target].basis for e in trace.edges}


def test_the_total_builds_on_both_subtotals():
    found = links(relink("deepseek_r1_1.5b_receipt.json"))
    total = {k: v for k, v in found.items() if k[0] == "n9"}
    assert total == {
        ("n9", "n4", "follows_from"): "figure",
        ("n9", "n8", "follows_from"): "figure",
    }
    assert found["n5", "n4", "follows_from"] == "order"  # a new part of the sum, no shared figure


def test_a_recalculated_result_checks_the_earlier_step():
    trace = trace_of(
        "Rent is 3 * 450 = 1350.", "The deposit is separate.", "Again: 450 + 900 = 1350."
    )
    assert ("n3", "n1", "refers_to") in links(trace)


def test_names_and_references():
    trace = trace_of(
        "Step 1: the function parse_row() splits a line.",
        "Step 2: let k = 7 be the number of columns.",
        "The cache is not relevant.",
        "The bug sits in parse_row, not elsewhere.",
        "Using k, the index runs too far.",
        "This contradicts step 1.",
    )
    found = links(trace)
    assert found["n4", "n1", "follows_from"] == "name"
    assert found["n5", "n2", "follows_from"] == "name"
    assert found["n6", "n1", "follows_from"] == "reference"


@pytest.mark.parametrize(
    "steps",
    [
        ("There are 3 shops.", "It rains.", "Each has 3 doors."),  # small numbers come back
        ("On 12 March 2024 it opened.", "It rains.", "In 2024 it closed."),  # a year
        ("A cat sleeps.", "It rains.", "A dog barks."),  # "A" is an article, not a variable
    ],
)
def test_chance_is_no_link(steps):
    found = links(trace_of(*steps))
    assert not {k for k in found if k[:2] == ("n3", "n1")}


def test_figures_of_the_question_link_only_to_the_previous_step():
    steps = ("The price is 180.", "The colour is blue.", "Take 180 and halve it.")
    assert ("n3", "n1", "follows_from") not in links(trace_of(*steps, prompt="A coat costs 180."))
    assert ("n3", "n1", "follows_from") in links(trace_of(*steps))


def test_shared_figures_stay_hidden_unless_visible_elsewhere():
    """N3: the raw reasoning is not shown, so neither is a figure that is only there."""
    hidden = "The first sentence says little. The code is 7781."
    trace = trace_of(hidden, "It rains.", "A second sentence. Compare 7781.")
    assert reasons(trace)["n3", "n1"].on == []
    for text in (to_markdown(trace), to_graphml(trace), *to_csv(trace).values()):
        assert "7781" not in text
    assert reasons(trace_of(hidden, "It rains.", "Compare 7781."))["n3", "n1"].on == ["7781"]


def test_exports_say_why():
    trace = relink("deepseek_r1_1.5b_receipt.json")
    rows = list(csv.DictReader(io.StringIO(to_csv(trace)["edges.csv"])))
    row = next(r for r in rows if (r["source"], r["target"]) == ("n9", "n4"))
    assert (row["basis"], row["shared"]) == ("figure", "7.95")
    relation = next(r for r in analyse(trace).steps[8].relations if r.step == "n4")
    assert (relation.basis, relation.shared) == ("figure", ["7.95"])
    text = to_markdown(trace).replace("\\", "")
    assert "volgt uit stap 4 (cijfer 7.95)" in text
    assert "komt na stap 4 (geen verband gevonden)" in text and "n4 -.-> n5" in text
    assert to_pdf(trace).startswith(b"%PDF")


def test_without_raw_text_relations_stay_but_have_no_reason():
    trace = relink("deepseek_r1_1.5b_receipt.json")
    bare = type(trace).from_json(trace.to_json())
    assert bare.edges == trace.edges and reasons(bare) == {}
    assert json.loads(trace.to_json())["schema"] == "mapme.trace/1"
