"""Defects found in the independent recheck of 2026-12-22. Each test failed before its fix."""

import copy
import json
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from fastapi.testclient import TestClient

from mapme.arithmetic import wrong_calculations
from mapme.cli import main
from mapme.export import to_graphml
from mapme.internals.step_influence import Segment, token_steps
from mapme.load import load_trace
from mapme.parsers import ParseError, parse_any
from mapme.server import create_app
from mapme.signals import find_signals
from mapme.summarise import HeuristicSummariser
from mapme.trace import Trace

GRAPH = json.loads(
    (Path(__file__).parent / "fixtures/internals/qwen3_capital.json").read_text("utf-8")
)


@pytest.fixture
def client():
    return TestClient(create_app(), base_url="http://localhost", raise_server_exceptions=False)


# --- raw reasoning must never end up in the answer (N3) ---------------------------------------


@pytest.mark.parametrize(
    ("text", "answer"),
    [
        ("<think>a.</think>answer <think>SECRET cut off", "answer"),
        ("SECRET</think>mid <think>b</think>end", "mid end"),
        ("<think>a <think>b</think> SECRET</think>ans", "ans"),
        ("<think><think>SECRET</think>ans", "ans"),
        ("<think>SECRET</think>ans</think>", "ans"),
        ('data: {"choices":[{"delta":{"reasoning":"SECRET"}}]}\n\ndata: {"choices":[{"de', ""),
        ('{"message":{"thinking":"SECRET"}}\n{"message":{"thin', ""),
        (
            ': PROCESSING\n\ndata: {"choices":[{"delta":{"reasoning":"SECRET","content":"x"}}]}'
            "\n\ndata: [DONE]",
            "x",
        ),
        (
            'event: message\nid: 1\ndata: {"choices":[{"delta":{"reasoning":"SECRET"}}]}\n\n'
            'data: {"choices":[{"delta":{"content":"x"}}]}',
            "x",
        ),
        (
            json.dumps(
                {
                    "model": "gpt-oss:20b",
                    "response": "<|channel|>analysis<|message|>SECRET<|end|><|start|>assistant"
                    "<|channel|>final<|message|>ok<|return|>",
                }
            ),
            "ok",
        ),
        (
            "<|channel|>analysis<|message|>SECRET<|end|><|start|>assistant"
            '<|channel|>final <|constrain|>json<|message|>{"a":1}<|return|>',
            '{"a":1}',
        ),
        (
            json.dumps(
                {
                    "choices": [
                        {
                            "message": {
                                "content": [
                                    {
                                        "type": "thinking",
                                        "thinking": [{"type": "text", "text": "SECRET"}],
                                    },
                                    {"type": "text", "text": "ans"},
                                ]
                            }
                        }
                    ]
                }
            ),
            "ans",
        ),
    ],
)
def test_reasoning_is_separated_from_the_answer(text, answer):
    raw = parse_any(text)
    assert raw.answer == answer
    assert "SECRET" in raw.thinking


def test_json_cut_off_halfway_is_refused_instead_of_shown_as_answer():
    with pytest.raises(ParseError):
        parse_any('{"model":"qwen3","message":{"thinking":"SECRET and then the conn')


# --- odd input gives a clear error, never a crash ----------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        '[{"choices":[]},3]',
        '{"message":"hi"}',
        '{"choices":"x"}',
        '{"choices":["x"]}',
        "[" * 100_000,
    ],
)
def test_malformed_responses_are_refused(client, text):
    assert client.post("/api/import", json={"text": text}).status_code == 422


@pytest.mark.parametrize(
    "text", ['{"choices":null}', '{"message":{"content":3}}', '{"model":3,"response":"x"}']
)
def test_unexpected_field_types_do_not_crash(client, text):
    assert client.post("/api/import", json={"text": text}).status_code in (200, 422)


def test_broken_and_split_emoji_do_not_crash(client):
    lines = [
        r'{"message":{"thinking":"ok \ud83d"}}',
        r'{"message":{"thinking":"\ude00 \ud800."}}',
        r'{"message":{"content":"x \ud800"}}',
    ]
    r = client.post("/api/import", json={"text": "\n".join(lines)})
    assert r.status_code == 200
    raw = client.get(f"/api/traces/{r.json()['id']}/nodes/n1/raw?confirm=true").json()["text"]
    assert raw == "ok \U0001f600 \ufffd."


def test_broken_emoji_in_a_live_run():
    chunks = [rb'{"message":{"content":"x \ud83d"}}', rb'{"message":{"content":"\ude00"}}']
    app = create_app(transport=lambda *a: iter(chunks))
    c = TestClient(app, base_url="http://localhost", raise_server_exceptions=False)
    r = c.post("/api/run", json={"adapter": "ollama", "model": "m", "prompt": "p"})
    assert "event: trace" in r.text and "event: error" not in r.text


def test_graphml_with_control_characters_is_valid_xml():
    trace = load_trace("<think>a\x00b\x0c c</think>x\x01y")
    ET.fromstring(to_graphml(trace, include_raw=True))


@pytest.mark.parametrize("url", ["localhost:11434", "ftp://localhost", "http://"])
def test_model_list_with_invalid_address(client, url):
    r = client.get("/api/models", params={"adapter": "ollama", "base_url": url})
    assert r.status_code == 422


@pytest.mark.parametrize("body", [b"<html>", b"[]", b'{"models":null,"data":null}'])
@pytest.mark.parametrize("adapter", ["ollama", "openai"])
def test_model_list_with_unexpected_reply(adapter, body):
    app = create_app(transport=lambda *a: iter([body]))
    c = TestClient(app, base_url="http://localhost", raise_server_exceptions=False)
    assert c.get("/api/models", params={"adapter": adapter}).status_code in (200, 502)


@pytest.mark.parametrize("cmd", ["convert", "analyse"])
def test_cli_reports_an_output_that_cannot_be_written(tmp_path, capsys, cmd):
    src = tmp_path / "a.txt"
    src.write_text("<think>a.</think>b")
    out = str(tmp_path / "missing" / "out")
    args = [cmd, str(src), out] if cmd == "convert" else [cmd, str(src), "--output", out]
    assert main(args) == 1
    assert "missing" in capsys.readouterr().err


# --- calculations: right ones must not be reported ---------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "1\u00a0200 + 300 = 1500",
        "3 × 400 = 1\u202f200 euro",
        "1\u202f200 × 2 = 2\u202f400",
        r"3 \times 400 = 1{,}200",
        r"3 \times 400 = 1\,200",
        "1'200 + 300 = 1'500",
        r"1/10 = 10\%",
        "-5 + 3 = -2",
        "100 : 4 + 1 = 26",
        "17:30 + 2 = 19:30",
        "17:30 + 2 = 19",
        "0x10 + 1 = 17",
    ],
)
def test_right_calculation_is_not_reported(text):
    assert list(wrong_calculations(text)) == []


@pytest.mark.parametrize(
    "text",
    [
        "3 × 400 = 1\u202f300",
        r"3 \times 400 = 1{,}300",
        r"1/10 = 20\%",
        "- 5 + 3 = 9",
        "Stap 2: 3 + 4 = 8",
    ],
)
def test_wrong_calculation_is_still_reported(text):
    assert len(list(wrong_calculations(text))) == 1


# --- summaries must not change figures ---------------------------------------------------------


@pytest.mark.parametrize(
    ("step", "summary"),
    [
        ("Dus -250 euro is het saldo.", "-250 euro is het saldo."),
        ("So -5 + 3 = -2.", "-5 + 3 = -2."),
        ("2*3 + 1 = 7", "2*3 + 1 = 7"),
        ("3 * 4 = 12", "3 * 4 = 12"),
        ("2**3 = 8", "2**3 = 8"),
        ("The margin is > 5%.", "The margin is > 5%."),
        ("The field is net_amount here.", "The field is net_amount here."),
        ("So-called tax applies.", "So-called tax applies."),
        ("**Stap 1**: *totaal* en `code`", "Stap 1: totaal en code"),
        ("## Kop", "Kop"),
        ("> citaat", "Citaat"),
    ],
)
def test_summary_keeps_the_meaning(step, summary):
    assert HeuristicSummariser()(step)[0] == summary


def test_no_false_alarm_after_reloading_an_export_without_raw_text():
    trace = load_trace("<think>First 2*3 + 1 = 7 here.\n\nSo it is 7.</think>7")
    assert find_signals(Trace.from_json(trace.to_json())) == []


# --- internals ---------------------------------------------------------------------------------


def _graph(change):
    g = copy.deepcopy(GRAPH)
    change(g)
    return json.dumps(g)


@pytest.mark.parametrize(
    "change",
    [
        lambda g: g["nodes"][0].update(layer="abc"),
        lambda g: g["links"][0].update(weight=float("nan")),
        lambda g: g["nodes"][0].update(activation=float("inf")),
    ],
)
def test_graph_with_impossible_values_is_refused(client, change):
    r = client.post("/api/internals/import", json={"text": _graph(change)})
    assert r.status_code == 422


def test_deeply_nested_graph_is_refused(client):
    r = client.post("/api/internals/import", json={"text": '{"a":' + "[" * 100_000})
    assert r.status_code == 422


def test_graph_with_other_node_ids_can_be_exported(client):
    def rename(g):
        node = next(n for n in g["nodes"] if n["feature_type"] == "cross layer transcoder")
        old, node["node_id"] = node["node_id"], "custom"
        for link in g["links"]:
            for end in ("source", "target"):
                if link[end] == old:
                    link[end] = "custom"

    r = client.post("/api/internals/import", json={"text": _graph(rename)})
    for fmt in ("json", "csv", "graphml"):
        url = f"/api/internals/graphs/{r.json()['id']}/export?format={fmt}"
        assert client.get(url).status_code == 200


def test_tokens_after_a_wide_gap_still_belong_to_their_step():
    text = "a" + " " * 12 + "b c"
    steps = token_steps(["a", " " * 12, "b", " c"], text, [Segment(0, len(text), "n1")])
    assert steps == ["n1"] * 4


def test_step_influence_needs_the_raw_text(client):
    trace = load_trace("<think>One.\n\nSo two.</think>x", prompt="q")
    tid = client.post("/api/import", json={"text": trace.to_json()}).json()["id"]
    body = {"trace_id": tid, "node_id": "n2", "model_id": "qwen3-0.6b", "confirm_download": True}
    r = client.post("/api/internals/step-influence", json=body)
    assert r.status_code == 422
