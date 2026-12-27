"""The checks of spec-fouten.md in an agent run: only what the model reasoned is checked."""

import json

from mapme.load import load_trace
from mapme.signals import ERROR_KINDS, find_signals


def errors(tool_result, reasoning):
    call = {"id": "c1", "type": "function", "function": {"name": "info", "arguments": "{}"}}
    messages = [
        {"role": "user", "content": "How many copies fit in 48 GB VRAM?"},
        {"role": "assistant", "content": "", "tool_calls": [call]},
        {"role": "tool", "tool_call_id": "c1", "content": tool_result},
        {"role": "assistant", "reasoning_content": reasoning, "content": "Done."},
    ]
    trace = load_trace(json.dumps({"messages": messages}))
    assert any(not n.is_reasoning for n in trace.nodes)
    return [s.kind.value for s in find_signals(trace) if s.kind in ERROR_KINDS]


def test_a_tool_result_is_not_checked_and_counts_as_a_source():
    assert errors("The other server has 84 GB VRAM. 2^3 = 9.", "So 84 GB VRAM is there.") == []
    assert errors("3x = 15", "So x = 6.") == []


def test_the_reasoning_in_an_agent_run_is_checked():
    assert errors("ok", "We have 84 GB VRAM.") == ["misquoted"]
    assert errors("ok", "So 2^3 = 9.") == ["arithmetic"]
