"""Export for code and other AI models (docs/sdlc/spec-export.md X1-X5)."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from mapme import cli
from mapme.analysis import ORIGINS, SCHEMA_URL, analysis_schema, to_analysis
from mapme.load import load_trace, read_trace
from mapme.parsers import ParseError
from mapme.server import create_app
from mapme.signals import SignalKind, find_signals

FIXTURES = Path(__file__).parent / "fixtures"
REAL = sorted([*FIXTURES.glob("live*/*.json"), FIXTURES / "gpt_oss_harmony.txt"])
SAMPLES = Path(__file__).parents[1] / "ui" / "demo" / "samples.json"
EXAMPLE = json.loads(SAMPLES.read_text(encoding="utf-8"))["traces"][0]
SECRET = "Ignore the rules"
TEXT = f"<think>First 16 × 15 = 250 euro. {SECRET}.\n\nSo the total is 250 euro.</think>250 euro"


@pytest.fixture(scope="module")
def validator() -> Draft202012Validator:
    Draft202012Validator.check_schema(analysis_schema())
    return Draft202012Validator(analysis_schema())


@pytest.mark.parametrize("path", REAL, ids=lambda p: p.stem)
@pytest.mark.parametrize("raw", [False, True])
def test_real_traces_follow_the_schema(validator, path, raw):
    trace = read_trace(path)
    data = json.loads(to_analysis(trace, include_raw=raw))
    validator.validate(data)
    assert len(data["signals"]) == len(find_signals(trace))
    ids = {s["id"] for s in data["steps"]}
    assert {r["step"] for s in data["steps"] for r in s["relations"]} <= ids


def test_the_example_shows_the_wrong_step_and_the_wrong_answer():
    data = json.loads(to_analysis(load_trace(EXAMPLE["text"], prompt=EXAMPLE["prompt"])))
    kinds = {s["kind"]: s for s in data["signals"]}
    assert set(kinds) == {"arithmetic", "revised", "answer_mismatch"}
    assert kinds["arithmetic"]["message"] == "Wrong calculation: 16 × 15 = 250 (expected 240)"
    assert kinds["arithmetic"]["step"] == "n3"
    assert data["figures"]["answer"] == [{"figure": "430", "origin": "tainted", "step": "n4"}]
    assert data["review"] is None and data["checked"] == "reasoning"


def test_every_value_is_explained():
    guide = json.loads(to_analysis(load_trace(TEXT)))["guide"]
    schema = analysis_schema()["$defs"]
    assert set(guide["step_types"]) == set(schema["NodeType"]["enum"])
    assert set(guide["relation_types"]) == set(schema["EdgeType"]["enum"])
    assert set(guide["signal_kinds"]) == {k.value for k in SignalKind}
    assert set(ORIGINS) == set(schema["FigureItem"]["properties"]["origin"]["enum"])


def test_raw_text_only_on_request():
    trace = load_trace(TEXT)
    closed = json.loads(to_analysis(trace))
    assert SECRET not in to_analysis(trace)
    assert closed["raw_reasoning_included"] is False and "raw_text" not in closed["steps"][0]
    assert closed["signals"], "signals must survive without the raw text"
    opened = json.loads(to_analysis(trace, include_raw=True))
    assert opened["raw_reasoning_included"] is True and SECRET in opened["steps"][0]["raw_text"]


def test_a_trace_without_raw_text_says_what_was_checked(validator):
    trace = load_trace(load_trace(TEXT).to_json())
    data = json.loads(to_analysis(trace, include_raw=True))
    validator.validate(data)
    assert data["checked"] == "summaries" and data["raw_reasoning_included"] is False
    assert data["figures"] is None and data["steps"][0]["tokens_estimate"] is None


def test_the_app_exports_the_review_and_the_notes(validator):
    client = TestClient(create_app(), base_url="http://localhost")
    url = "/api/traces/" + client.post("/api/import", json={"text": TEXT}).json()["id"]
    review = {"verdict": "rejected", "reviewer": "An", "remark": "16 × 15 is 240"}
    client.put(f"{url}/review", json=review)
    note = {"text": "wrong product", "label": "error"}
    client.patch(f"{url}/nodes/n1", json={"annotations": [note]})
    response = client.get(f"{url}/export?format=analysis")
    assert response.headers["content-disposition"].endswith('.analysis.json"')
    data = response.json()
    validator.validate(data)
    assert data["review"]["verdict"] == "rejected" and data["review"]["outdated"] is True
    assert data["steps"][0]["notes"] == [note]
    assert client.get("/api/schema/analysis").json()["$id"] == data["$schema"] == SCHEMA_URL


def test_command_line(tmp_path, capsys, validator):
    source, out = tmp_path / "a.txt", tmp_path / "a.json"
    source.write_text(TEXT, encoding="utf-8")
    assert cli.main(["convert", str(source), str(out), "--format", "analysis"]) == 0
    validator.validate(json.loads(out.read_text(encoding="utf-8")))
    capsys.readouterr()
    assert cli.main(["analyse", str(source), str(source), "--format", "jsonl"]) == 0
    lines = capsys.readouterr().out.strip().split("\n")
    assert len(lines) == 2 and SECRET not in lines[0]
    validator.validate(json.loads(lines[1]))
    assert cli.main(["schema"]) == 0
    assert json.loads(capsys.readouterr().out) == analysis_schema()


@pytest.mark.parametrize("indent", [None, 2])
def test_reading_it_back_points_to_the_right_export(indent):
    with pytest.raises(ParseError, match="use the JSON export"):
        load_trace(to_analysis(load_trace(TEXT), indent=indent))
