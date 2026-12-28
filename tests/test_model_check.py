"""A check by a local model, from the button to the export (spec-fouten E10)."""

import io
import json
from urllib.error import HTTPError

import pytest
from fastapi.testclient import TestClient

from mapme.cli import main
from mapme.critic import CriticError, OllamaCritic, finish
from mapme.export import meta_rows
from mapme.load import load_trace
from mapme.report import to_markdown
from mapme.server import create_app
from mapme.signals import find_signals
from mapme.trace import ModelCheck, Trace

TEXT = (
    "<think>\nOnly admins can delete files.\n\nBob can read files.\n\n"
    "So Bob can delete files.\n</think>\nYes."
)
AGENT = json.dumps({"messages": [
    {"role": "user", "content": "Weather?"},
    {"role": "assistant", "content": "", "tool_calls": [
        {"id": "a", "function": {"name": "weather", "arguments": "{}"}}]},
    {"role": "tool", "tool_call_id": "a", "content": "Rain"},
    {"role": "assistant", "content": "Rain."},
]})  # fmt: skip


class Ollama:
    def __init__(self, step=3, *, lines=None, error=None):
        opinion = json.dumps({"check": "", "first_wrong_step": step, "kind": "logic",
                              "reason": "Reading is not deleting."})  # fmt: skip
        self.lines = lines or [
            {"message": {"thinking": "Hmm"}},
            {"message": {"content": opinion[:20]}},
            {"message": {"content": opinion[20:]}, "done": True},
        ]
        self.error, self.sent, self.closed = error, [], False

    def __call__(self, method, url, body, headers, timeout):
        if url.endswith("/api/tags"):
            yield b'{"models": [{"name": "qwen3:4b"}]}'
            return
        self.sent.append(json.loads(body))
        if self.error:
            raise self.error
        try:
            for line in self.lines:
                yield json.dumps(line).encode()
        finally:
            self.closed = True


def client(ollama):
    c = TestClient(create_app(transport=ollama), base_url="http://127.0.0.1:8765")
    r = c.post("/api/import", json={"text": TEXT, "prompt": "Can Bob delete files?"})
    return c, c.get(f"/api/traces/{r.json()['id']}").json()


def events(response):
    parts = [p.split("\ndata: ") for p in response.text.strip().split("\n\n")]
    return [(name.removeprefix("event: "), json.loads(data)) for name, data in parts]


def test_the_model_only_runs_on_request_and_its_doubt_becomes_a_signal():
    ollama = Ollama()
    c, trace = client(ollama)
    assert ollama.sent == [] and "check" not in trace
    got = events(c.post(f"/api/traces/{trace['id']}/check", json={"model": "qwen3:4b"}))
    assert got[0] == ("progress", {"parts": 0})
    name, after = got[-1]
    assert name == "trace"
    step = after["nodes"][-1]["id"]
    assert after["check"]["step"] == step and after["schema"] == "mapme.trace/6"
    [signal] = [s for s in after["signals"] if s["kind"] == "model_doubt"]
    assert (signal["node_id"], signal["model"]) == (step, "qwen3:4b")
    assert signal["reason"] == "Reading is not deleting."
    assert ollama.sent[0]["think"] is True
    text = c.get(f"/api/traces/{trace['id']}/export?format=analysis").json()
    assert text["model_check"]["reason"] == "Reading is not deleting."
    header = {"content-type": "application/json"}  # what the server asks of every change
    forgotten = c.delete(f"/api/traces/{trace['id']}/check", headers=header).json()
    assert "check" not in forgotten and forgotten["signals"] == trace["signals"]
    text = c.get(f"/api/traces/{trace['id']}/export?format=analysis").json()
    assert "model_check" not in text


@pytest.mark.parametrize(
    "ollama",
    [
        Ollama(lines=[{"message": {"content": ""}, "done_reason": "length"}]),
        Ollama(lines=[{"error": "out of memory"}]),
        Ollama(step=9),
        Ollama(error=TimeoutError("timed out")),
        Ollama(error=HTTPError("u", 400, "no thinking", {}, io.BytesIO())),
    ],
)
def test_no_opinion_is_an_error_and_keeps_the_earlier_check(ollama):
    c, trace = client(ollama)
    got = events(c.post(f"/api/traces/{trace['id']}/check", json={"model": "qwen3:4b"}))
    assert got[-1][0] == "error" and got[-1][1]["message"]
    assert "check" not in c.get(f"/api/traces/{trace['id']}").json()


def test_refusals_before_anything_is_sent():
    ollama = Ollama()
    c, trace = client(ollama)
    url = f"/api/traces/{trace['id']}/check"
    assert c.post(url, json={"model": "gpt-oss:120b-cloud"}).status_code == 403
    assert c.post(url, json={"model": "other"}).status_code == 502
    agent = c.post("/api/import", json={"text": AGENT}).json()
    assert c.post(f"/api/traces/{agent['id']}/check", json={"model": "qwen3:4b"}).status_code == 422
    summaries = load_trace(TEXT, prompt="")
    summaries.thinking = ""
    with pytest.raises(CriticError):
        OllamaCritic("qwen3:4b").accepts(summaries)
    assert ollama.sent == []


def test_stopping_closes_the_connection_to_the_model():
    ollama = Ollama()
    work = OllamaCritic("m", transport=ollama).stream("q", ["a", "b", "c"])
    next(work)
    work.close()
    assert ollama.closed


def test_a_clean_result_is_reported_as_an_opinion():
    trace = load_trace(TEXT, prompt="q")
    before = find_signals(trace)
    trace.check = finish(OllamaCritic("qwen3:4b", transport=Ollama(step=0)).examine(trace))
    trace.update_schema()
    assert find_signals(trace) == before and trace.check.step is None
    assert "vond geen foute stap" in to_markdown(trace)
    assert dict(meta_rows(trace, include_raw=False))["check_model"] == "qwen3:4b"
    assert Trace.from_json(trace.to_json(include_raw=True)).check == trace.check


def test_a_check_of_an_unknown_step_is_refused():
    trace = load_trace(TEXT, prompt="q")
    trace.check = ModelCheck(model="m", step="nope")
    with pytest.raises(ValueError, match="unknown step"):
        Trace.from_json(trace.to_json(include_raw=True))


def test_command_line(tmp_path, capsys):
    path = tmp_path / "a.txt"
    path.write_text(TEXT)
    ask = ["analyse", str(path), "--check-model", "qwen3:4b", "--fail-on-signals"]
    assert main(ask, transport=Ollama()) == 3
    out = capsys.readouterr().out
    assert "According to qwen3:4b this step is wrong: Reading is not deleting." in out
    assert main(ask, transport=Ollama(step=9)) == 1  # no opinion is not a clean bill
    assert "not checked" in capsys.readouterr().err
    assert main([*ask[:3], "x:cloud"], transport=Ollama()) == 2
