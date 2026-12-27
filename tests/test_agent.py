"""Agent runs: turns, tool calls and tool results (docs/sdlc/spec-agents.md)."""

import json

import pytest
from fastapi.testclient import TestClient

from mapme.analysis import analyse, to_analysis
from mapme.export import to_csv, to_graphml
from mapme.figures import trace_figures
from mapme.load import load_trace
from mapme.parsers import ParseError
from mapme.report import to_markdown, to_pdf
from mapme.server import TraceStore, create_app
from mapme.signals import SignalKind, find_signals
from mapme.trace import Trace
from mapme.training import judge, training_rows

QUESTION = "What do 3 licences cost, with today's price?"
THINK_1 = "The user wants a total. I need the price first."
THINK_2 = "The price is 19.5 euro. So 3 x 19.5 = 58.5."
ANSWER = "Three licences cost 58.5 euro."
ARGS = {"product": "licence", "currency": "EUR"}
RESULT = '{"price": 19.5}'


def _chat(reasoning="reasoning", **result) -> dict:
    call = {"name": "get_price", "arguments": json.dumps(ARGS)}
    return {
        "model": "qwen3",
        "messages": [
            {"role": "user", "content": QUESTION},
            {
                "role": "assistant",
                "content": None,
                reasoning: THINK_1,
                "tool_calls": [{"id": "c1", "type": "function", "function": call}],
            },
            {"role": "tool", "tool_call_id": "c1", "content": RESULT, **result},
            {"role": "assistant", reasoning: THINK_2, "content": ANSWER},
        ],
    }


OPENAI = _chat()
OLLAMA = {
    "messages": [
        {"role": "user", "content": QUESTION},
        {
            "role": "assistant",
            "thinking": THINK_1,
            "tool_calls": [{"function": {"index": 0, "name": "get_price", "arguments": ARGS}}],
        },
        {"role": "tool", "tool_name": "get_price", "content": RESULT},
        {"role": "assistant", "thinking": THINK_2, "content": ANSWER},
    ]
}
ANTHROPIC = {
    "messages": [
        {"role": "user", "content": QUESTION},
        {
            "role": "assistant",
            "content": [
                {"type": "thinking", "thinking": THINK_1, "signature": "x"},
                {"type": "tool_use", "id": "t1", "name": "get_price", "input": ARGS},
            ],
        },
        {
            "role": "user",
            "content": [
                {
                    "type": "tool_result",
                    "tool_use_id": "t1",
                    "content": [{"type": "text", "text": RESULT}],
                }
            ],
        },
        {
            "role": "assistant",
            "content": [
                {"type": "thinking", "thinking": THINK_2, "signature": "x"},
                {"type": "text", "text": ANSWER},
            ],
        },
    ]
}


def _reasoning_item(text: str) -> dict:
    return {
        "type": "reasoning",
        "summary": [],
        "content": [{"type": "reasoning_text", "text": text}],
    }


RESPONSES = {
    "object": "response",
    "input": QUESTION,
    "output": [
        _reasoning_item(THINK_1),
        {
            "type": "function_call",
            "id": "fc_1",
            "call_id": "c1",
            "name": "get_price",
            "arguments": json.dumps(ARGS),
        },
        {"type": "function_call_output", "call_id": "c1", "output": RESULT},
        _reasoning_item(THINK_2),
        {
            "type": "message",
            "role": "assistant",
            "content": [{"type": "output_text", "text": ANSWER}],
        },
    ],
}
HARMONY = (
    f"<|start|>user<|message|>{QUESTION}<|end|>"
    f"<|start|>assistant<|channel|>analysis<|message|>{THINK_1}<|end|>"
    "<|start|>assistant<|channel|>commentary to=functions.get_price <|constrain|>json"
    f"<|message|>{json.dumps(ARGS)}<|call|>"
    f"<|start|>functions.get_price to=assistant<|channel|>commentary<|message|>{RESULT}<|end|>"
    f"<|start|>assistant<|channel|>analysis<|message|>{THINK_2}<|end|>"
    f"<|start|>assistant<|channel|>final<|message|>{ANSWER}<|return|>"
)
TAGS = {
    "messages": [
        {"role": "user", "content": QUESTION},
        {
            "role": "assistant",
            "content": f"<think>{THINK_1}</think><tool_call>"
            f"{json.dumps({'name': 'get_price', 'arguments': ARGS})}</tool_call>",
        },
        {"role": "tool", "content": RESULT},
        {"role": "assistant", "content": f"<think>{THINK_2}</think>{ANSWER}"},
    ]
}
FORMATS = {
    "openai": json.dumps(OPENAI),
    "vllm": json.dumps(_chat("reasoning_content")),
    "list": json.dumps(OPENAI["messages"]),
    "lines": "\n".join(json.dumps(m) for m in OPENAI["messages"]),
    "ollama": json.dumps(OLLAMA),
    "anthropic": json.dumps(ANTHROPIC),
    "responses": json.dumps(RESPONSES),
    "harmony": HARMONY,
    "tags": json.dumps(TAGS),
}


def _load(messages: list[dict], **more) -> Trace:
    return load_trace(json.dumps({"messages": messages, **more}))


def _call(name: str, args: dict, call_id: str) -> dict:
    return {"id": call_id, "function": {"name": name, "arguments": json.dumps(args)}}


def _tool(call_id: str, content: str) -> dict:
    return {"role": "tool", "tool_call_id": call_id, "content": content}


def _kinds(trace: Trace) -> list[tuple[SignalKind, str | None]]:
    return [(s.kind, s.node_id) for s in find_signals(trace)]


@pytest.mark.parametrize("name", FORMATS)
def test_every_format_gives_the_same_run(name):
    trace = load_trace(FORMATS[name])
    assert (trace.prompt, trace.answer) == (QUESTION, ANSWER)
    assert [(n.type.value, n.turn, n.tool and n.tool.name) for n in trace.nodes] == [
        ("rephrase", 1, None),
        ("tool_call", 1, "get_price"),
        ("tool_result", 1, "get_price"),
        ("derivation", 2, None),
        ("conclusion", 2, None),
    ]
    assert [(e.source, e.type.value, e.target) for e in trace.edges] == [
        ("n2", "follows_from", "n1"),
        ("n3", "result_of", "n2"),
        ("n4", "follows_from", "n3"),
        ("n5", "follows_from", "n4"),
    ]
    assert trace.schema_ == "mapme.trace/5"
    assert find_signals(trace) == []


@pytest.mark.parametrize("include_raw", [True, False])
def test_an_export_can_be_read_back(include_raw):
    trace = load_trace(FORMATS["openai"])
    text = trace.to_json(include_raw=include_raw)
    assert load_trace(text).to_json(include_raw=include_raw) == text
    assert ("19.5 euro" in json.loads(text)["thinking"]) is include_raw


def test_a_normal_trace_keeps_its_format():
    data = json.loads(load_trace("<think>One. So two.</think>Two.").to_json(include_raw=True))
    assert data["schema"] == "mapme.trace/1"
    assert not {"turn", "role", "tool"} & set(data["nodes"][0])
    step = json.loads(to_analysis(load_trace("<think>One.</think>Two.")))["steps"][0]
    assert not {"turn", "role", "tool"} & set(step)


def test_one_question_without_tools_is_a_normal_trace():
    trace = _load(
        [{"role": "user", "content": "1+1?"}, {"role": "assistant", "content": "2"}], model="m"
    )
    assert (trace.prompt, trace.answer, trace.meta.model) == ("1+1?", "2", "m")
    assert not trace.is_agent_run


def test_calls_made_together_keep_their_own_result():
    trace = _load(
        [
            {"role": "user", "content": "Compare."},
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [_call("get", {"id": 1}, "a"), _call("get", {"id": 2}, "b")],
            },
            _tool("b", "two"),
            _tool("a", "one"),
            {"role": "assistant", "reasoning": "Both are known.", "content": "Done."},
        ]
    )
    assert [(e.source, e.type.value, e.target) for e in trace.edges] == [
        ("n3", "result_of", "n2"),
        ("n4", "result_of", "n1"),
        ("n5", "follows_from", "n3"),
        ("n5", "follows_from", "n4"),
    ]


def test_a_later_question_and_an_earlier_reply_are_messages():
    trace = _load(
        [
            {"role": "system", "content": "Be brief."},
            {"role": "user", "content": "First?"},
            {"role": "assistant", "content": "One."},
            {"role": "user", "content": "Second?"},
            {"role": "assistant", "content": "Two."},
        ]
    )
    assert (trace.prompt, trace.answer) == ("First?", "Two.")
    assert [(n.type.value, n.role, n.turn) for n in trace.nodes] == [
        ("message", "system", 1),
        ("message", "assistant", 1),
        ("message", "user", 2),
    ]


@pytest.mark.parametrize(
    "result",
    [
        {"content": "Error: not found"},
        {"content": '{"error": "not found"}'},
        {"content": "Traceback (most recent call last):\n  File"},
        {"content": '{"isError": true, "content": []}'},
        {"is_error": True},
    ],
)
def test_a_failing_tool_is_a_signal(result):
    trace = load_trace(json.dumps(_chat(**result)))
    assert (SignalKind.TOOL_ERROR, "n3") in _kinds(trace)


@pytest.mark.parametrize("content", ["0 errors found", '{"error": null}', "No error: all good"])
def test_a_result_about_errors_is_not_a_failing_tool(content):
    assert SignalKind.TOOL_ERROR not in {
        k for k, _ in _kinds(load_trace(json.dumps(_chat(content=content))))
    }


def _polling(*results: str) -> Trace:
    messages = [{"role": "user", "content": "Is it ready?"}]
    for i, result in enumerate(results):
        call = _call("status", {"job": 7}, f"c{i}")
        messages += [
            {"role": "assistant", "content": None, "tool_calls": [call]},
            _tool(f"c{i}", result),
        ]
    return _load([*messages, {"role": "assistant", "content": "Yes."}])


def test_the_same_call_with_the_same_result_is_a_loop():
    signals = [s for s in find_signals(_polling("busy", "busy", "busy", "ready"))]
    assert [(s.kind, s.node_id, s.related, s.count) for s in signals] == [
        (SignalKind.REPEATED, "n3", "n1", 2)
    ]
    assert find_signals(_polling("10%", "50%", "ready")) == []


def test_a_call_without_a_result_is_a_signal_and_not_a_missing_answer():
    trace = _load(OPENAI["messages"][:2])
    assert trace.answer == ""
    assert _kinds(trace) == [(SignalKind.NO_RESULT, "n2")]


def test_a_run_that_stops_after_a_result_has_no_answer():
    assert _kinds(_load(OPENAI["messages"][:3])) == [(SignalKind.NO_ANSWER, "n3")]


def test_only_text_by_the_model_is_recalculated():
    result = "2 + 2 = 5"
    assert find_signals(load_trace(json.dumps(_chat(content=result)))) == []
    wrong = json.loads(json.dumps(OPENAI))
    wrong["messages"][3]["reasoning"] = "So 3 x 19.5 = 60.5."
    assert SignalKind.ARITHMETIC in {s.kind for s in find_signals(_load(wrong["messages"]))}


def test_figures_from_a_tool_and_figures_from_nowhere():
    messages = [*OPENAI["messages"][:3], {"role": "assistant", "content": "19.5 euro, was 7777."}]
    trace = _load(messages)
    figures = trace_figures(trace)
    assert [(f.value, f.origin, f.node_id) for f in figures.answer] == [
        ("19.5", "tool", "n3"),
        ("7777", "answer", None),
    ]
    assert [s.expected for s in find_signals(trace)] == ["7777"]


def test_a_single_answer_with_calls_streamed_or_not():
    delta = {"index": 0, "id": "c", "function": {"name": "get", "arguments": '{"a"'}}
    more = {"index": 0, "function": {"arguments": ": 1}"}}
    chunks = [{"model": "m", "choices": [{"delta": {"reasoning": "I look it up."}}]}]
    chunks += [{"choices": [{"delta": {"tool_calls": [d]}}]} for d in (delta, more)]
    stream = "\n".join(f"data: {json.dumps(c)}" for c in chunks) + "\ndata: [DONE]"
    call = {"id": "c", "function": {"name": "get", "arguments": '{"a": 1}'}}
    message = {"role": "assistant", "reasoning": "I look it up.", "tool_calls": [call]}
    whole = json.dumps({"model": "m", "choices": [{"message": message}]})
    for text in (stream, whole):
        trace = load_trace(text, prompt="Look it up")
        assert trace.meta.model == "m"
        assert [n.summary for n in trace.nodes] == ["I look it up.", "get(a=1)"]


def test_secrets_are_hidden_in_summaries_and_full_text_needs_a_choice():
    args = {"api_key": "sk-12 34", "cmd": 'curl -H "Authorization: Bearer abc.def" x', "n": 1}
    trace = _load(
        [
            {"role": "user", "content": "Go"},
            {"role": "assistant", "content": None, "tool_calls": [_call("run", args, "a")]},
            _tool("a", "password=hunter2 max_tokens: 500"),
        ]
    )
    shown = to_analysis(trace) + to_markdown(trace) + trace.to_json() + to_graphml(trace)
    shown += "".join(to_csv(trace).values())
    for secret in ("sk-12", "34", "abc.def", "hunter2"):
        assert secret not in "".join(n.summary for n in trace.nodes)
    for secret in ("sk-12", "abc.def", "hunter2"):
        assert secret not in shown
    assert "max_tokens: 500" in trace.nodes[1].summary
    assert "hunter2" in trace.to_json(include_raw=True)


@pytest.mark.parametrize(
    "messages",
    [
        [{"role": "user", "content": "Hello?"}],
        [{"role": "wizard", "content": "x"}],
        [{"content": "x"}],
        ["x"],
        [{"role": "assistant", "tool_calls": ["x"]}],
        [{"role": ["user"], "content": "x"}],
        [],
    ],
)
def test_what_cannot_be_read_is_an_error(messages):
    with pytest.raises(ParseError):
        _load(messages)


def test_an_image_is_mentioned_and_not_dropped():
    image = [{"type": "text", "text": "See"}, {"type": "image_url", "image_url": {"url": "x"}}]
    trace = _load(
        [
            {"role": "user", "content": "Look"},
            {"role": "assistant", "content": "What?"},
            {"role": "user", "content": image},
            {"role": "assistant", "content": "A cat."},
        ]
    )
    assert [n.summary for n in trace.nodes] == ["What?", "See", "[image_url]"]


def test_reports_and_tables_show_turn_and_tool():
    trace = load_trace(json.dumps(_chat(content="Error: down")))
    text = to_markdown(trace)
    assert "Toolresultaat" in text and "resultaat van stap 2" in text
    assert "Beurt: 1, tool: get\\_price \\(fout\\)" in text
    header, *rows = to_csv(trace)["nodes.csv"].splitlines()
    assert header.endswith("turn,role,tool,tool_error")
    assert rows[2].endswith("1,,get_price,true")
    assert 'key="n_tool">get_price<' in to_graphml(trace)
    assert to_pdf(trace).startswith(b"%PDF")
    step = analyse(trace).steps[2]
    assert (step.turn, step.tool.name, step.tool.error) == (1, "get_price", True)


def test_an_agent_run_is_no_training_text():
    trace = load_trace(json.dumps(_chat()))
    trace.review = {"verdict": "approved", "reviewer": "x"}
    trace = Trace.model_validate(trace.model_dump(by_alias=True))
    assert judge(trace).result.label is True
    assert training_rows([judge(trace)]) == {"sft": [], "kto": [], "dpo": []}


def test_the_api_keeps_tool_steps_what_they_are():
    store = TraceStore()
    client = TestClient(create_app(store), base_url="http://localhost")
    view = client.post("/api/import", json={"text": FORMATS["openai"]}).json()
    url = f"/api/traces/{view['id']}"
    assert view["nodes"][1]["tool"] == {"name": "get_price", "error": False}
    assert client.patch(f"{url}/nodes/n2", json={"type": "check"}).status_code == 422
    assert client.patch(f"{url}/nodes/n1", json={"type": "tool_call"}).status_code == 422
    assert client.patch(f"{url}/nodes/n1", json={"type": "check"}).status_code == 200
    branch = client.post(f"{url}/branch", json={"node_id": "n1", "model": "m"})
    assert branch.status_code == 422
    client.post(f"{url}/summaries", json={})
    assert store.get(view["id"]).nodes[1].summary.startswith("get_price(product=")
