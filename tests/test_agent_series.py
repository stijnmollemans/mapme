"""Several agent runs in one file: each conversation stays a run of its own."""

import json

import pytest

from mapme.load import load_series, load_trace
from mapme.parsers import ParseError


def _call(name="get_price", arguments='{"id": 1}') -> dict:
    return {"id": "c1", "type": "function", "function": {"name": name, "arguments": arguments}}


def _conversation(answer: str) -> dict:
    return {
        "messages": [
            {"role": "user", "content": "What does it cost?"},
            {"role": "assistant", "content": None, "tool_calls": [_call()]},
            {"role": "tool", "tool_call_id": "c1", "content": "19.5"},
            {"role": "assistant", "content": answer},
        ]
    }


def _lines(*items) -> str:
    return "\n".join(json.dumps(i) for i in items)


def _types(trace) -> list[str]:
    return [n.type for n in trace.nodes]


@pytest.mark.parametrize("write", [_lines, lambda *items: json.dumps(items)])
def test_every_conversation_is_a_run(write):
    runs = load_series(write(_conversation("It costs 19.5."), _conversation("It costs 20.")))
    assert [r.error for r in runs] == [None, None]
    assert [r.trace.answer for r in runs] == ["It costs 19.5.", "It costs 20."]
    assert all(_types(r.trace).count("tool_call") == 1 for r in runs)


def test_a_bad_conversation_is_reported_and_the_rest_is_read():
    unknown = {"messages": [{"role": "wizard", "content": "secret words"}]}
    runs = load_series(_lines(_conversation("It costs 19.5."), unknown, {"messages": []}))
    assert runs[0].trace is not None
    assert runs[1].trace is None and "secret words" not in runs[1].error
    assert runs[2].trace is None and runs[2].error


def test_tool_calls_in_a_batch_file_are_read():
    message = {"role": "assistant", "content": None, "tool_calls": [_call()]}
    chat = {"choices": [{"index": 0, "message": message, "finish_reason": "tool_calls"}]}
    call = {"type": "function_call", "call_id": "c1", "name": "get_price", "arguments": "{}"}
    runs = load_series(
        _lines(
            {"custom_id": "a", "response": {"status_code": 200, "body": chat}},
            {"custom_id": "b", "response": {"status_code": 200, "body": {"output": [call]}}},
        )
    )
    assert [r.error for r in runs] == [None, None]
    assert [r.trace.meta.params["source_id"] for r in runs] == ["a", "b"]
    assert all("tool_call" in _types(r.trace) for r in runs)


def test_two_streams_with_only_tool_calls_stay_apart():
    def stream(name):
        delta = {"tool_calls": [{"index": 0, **_call(name)}]}
        return [
            {"choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]},
        ]

    runs = load_series(_lines(*stream("first"), *stream("second")))
    names = [[n.tool.name for n in r.trace.nodes if n.type == "tool_call"] for r in runs]
    assert names == [["first"], ["second"]]


def test_one_message_per_line_with_a_damaged_line_is_an_error():
    text = _lines(*_conversation("It costs 19.5.")["messages"])
    assert load_trace(text).answer == "It costs 19.5."
    with pytest.raises(ParseError):
        load_trace(text[:-5])
