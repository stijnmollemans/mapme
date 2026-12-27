"""Pasted text is not trusted: a long, damaged conversation must not keep MapMe busy."""

import json
import time

import pytest

from mapme.load import load_trace

REPEAT = 20_000


@pytest.mark.parametrize(
    "text",
    ["<tool_call>a" * REPEAT, "<|channel|>analysis<|message|>a" * REPEAT, "a." * REPEAT],
    ids=["open_call_tags", "harmony", "dotted_words"],
)
def test_damaged_text_is_read_in_linear_time(text):
    messages = [
        {"role": "user", "content": "Go"},
        {"role": "assistant", "content": text},
        {"role": "tool", "content": text},
        {"role": "assistant", "content": "Done."},
    ]
    start = time.perf_counter()
    load_trace(json.dumps({"messages": messages}))
    assert time.perf_counter() - start < 5
