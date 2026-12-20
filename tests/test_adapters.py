import json
from pathlib import Path

import pytest

from mapme.adapters import Delta, OllamaAdapter, OpenAICompatAdapter, ThinkTagSplitter
from mapme.net import RemoteNotAllowedError

FIXTURES = Path(__file__).parent / "fixtures"


class FakeTransport:
    def __init__(self, lines: list[bytes]):
        self.lines = lines
        self.requests: list[dict] = []

    def __call__(self, method, url, body, headers, timeout):
        self.requests.append(
            {
                "method": method,
                "url": url,
                "body": json.loads(body) if body else None,
                "headers": headers,
            }
        )
        yield from self.lines


def lines_of(name: str) -> list[bytes]:
    return [line.encode() for line in (FIXTURES / name).read_text(encoding="utf-8").splitlines()]


def test_ollama_streams_and_builds_trace():
    fake = FakeTransport(lines_of("ollama_stream.ndjson"))
    adapter = OllamaAdapter("deepseek-r1:8b", think="high", transport=fake)
    seen: list[Delta] = []
    trace = adapter.complete("What is 5 squared?", on_delta=seen.append)
    assert [d.kind for d in seen] == ["thinking", "thinking", "answer"]
    assert trace.answer == "25" and "5 squared is 25" in trace.thinking
    assert trace.meta.adapter == "ollama" and trace.meta.remote is False
    assert trace.meta.params["think"] == "high"
    req = fake.requests[0]
    assert req["url"] == "http://localhost:11434/api/chat"
    assert req["body"]["think"] == "high" and req["body"]["stream"] is True


def test_ollama_error_is_raised():
    fake = FakeTransport([b'{"error": "model not found"}'])
    with pytest.raises(RuntimeError, match="model not found"):
        OllamaAdapter("nope", transport=fake).complete("hi")


def test_ollama_list_models():
    fake = FakeTransport([b'{"models": [{"name": "qwen3:8b"}, {"name": "gpt-oss:20b"}]}'])
    assert OllamaAdapter("x", transport=fake).list_models() == ["qwen3:8b", "gpt-oss:20b"]
    assert fake.requests[0]["method"] == "GET"


def test_openai_sse_reasoning_field():
    fake = FakeTransport(lines_of("openai_stream.sse"))
    adapter = OpenAICompatAdapter("gpt-oss-20b", reasoning_effort="low", transport=fake)
    trace = adapter.complete("Days in a leap year?")
    assert trace.thinking == "Days in a leap year: 366." and trace.answer == "366 days."
    assert trace.meta.params == {"reasoning_effort": "low", "source_format": "openai"}
    assert fake.requests[0]["url"] == "http://localhost:8000/v1/chat/completions"
    assert fake.requests[0]["body"]["reasoning_effort"] == "low"


def test_openai_think_tags_in_streamed_content():
    chunks = ["<thi", "nk>Half of ", "50 is 25.</th", "ink>2", "5"]
    lines = [
        ("data: " + json.dumps({"choices": [{"delta": {"content": c}}]})).encode() for c in chunks
    ] + [b"data: [DONE]"]
    seen: list[Delta] = []
    trace = OpenAICompatAdapter("deepseek-r1", transport=FakeTransport(lines)).complete(
        "Half of 50?", on_delta=seen.append
    )
    assert "".join(d.text for d in seen if d.kind == "thinking") == "Half of 50 is 25."
    assert "".join(d.text for d in seen if d.kind == "answer") == "25"
    assert trace.thinking == "Half of 50 is 25." and trace.answer == "25"


def test_remote_requires_consent_and_is_flagged():
    with pytest.raises(RemoteNotAllowedError):
        OpenAICompatAdapter("amazon/ergo", base_url="https://gpu.example.com/v1")
    fake = FakeTransport(lines_of("openai_stream.sse"))
    adapter = OpenAICompatAdapter(
        "amazon/ergo",
        base_url="https://gpu.example.com/v1",
        allow_remote=True,
        api_key="secret-key",
        transport=fake,
    )
    trace = adapter.complete("q")
    assert trace.meta.remote is True
    assert fake.requests[0]["headers"]["Authorization"] == "Bearer secret-key"
    assert "secret-key" not in trace.to_json(include_raw=True)
    assert "secret-key" not in repr(adapter)


def test_splitter_handles_text_without_tags():
    s = ThinkTagSplitter()
    out = list(s.feed("plain <b>answer</b>")) + list(s.flush())
    assert "".join(d.text for d in out) == "plain <b>answer</b>"
    assert {d.kind for d in out} == {"answer"}
