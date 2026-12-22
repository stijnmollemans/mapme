"""Summaries by a local model, on request (spec-fase3 H10)."""

import json

import pytest
from fastapi.testclient import TestClient

from mapme.server import create_app
from mapme.summarise import OllamaSummariser, prompt_for

TEXT = "<think>Wait, first 17 + 25.\n\nSo it is 42.</think>42"


class FakeOllama:
    def __init__(self, fail_on: str = "", down: bool = False):
        self.fail_on, self.down = fail_on, down
        self.prompts: list[str] = []

    def __call__(self, method, url, body, headers, timeout):
        assert url.startswith("http://localhost:11434/")
        if self.down:
            raise ConnectionError("down")
        if url.endswith("/api/tags"):
            yield json.dumps({"models": [{"name": "qwen3:latest"}]}).encode()
            return
        prompt = json.loads(body)["prompt"]
        if self.fail_on and self.fail_on in prompt:
            raise TimeoutError
        self.prompts.append(prompt)
        yield json.dumps({"response": "<think>hm</think>Telt twee getallen op."}).encode()


def start(fake):
    client = TestClient(create_app(transport=fake), base_url="http://localhost")
    return client, client.post("/api/import", json={"text": TEXT}).json()


def last_event(response):
    kind, data = response.text.strip().split("\n\n")[-1].split("\n", 1)
    return kind.removeprefix("event: "), json.loads(data.removeprefix("data: "))


def summaries(view):
    return [(n["summary"], n["summary_source"]) for n in view["nodes"]]


def test_a_local_model_rewrites_the_summaries_and_the_default_can_come_back():
    client, before = start(FakeOllama())
    url = f"/api/traces/{before['id']}/summaries"
    response = client.post(url, json={"model": "qwen3"})
    assert response.text.count("event: progress") == 2
    kind, after = last_event(response)
    assert kind == "trace" and after["thinking"] == ""
    assert summaries(after) == [("Telt twee getallen op.", "model")] * 2
    assert summaries(client.get(f"/api/traces/{before['id']}").json()) == summaries(after)
    assert after["signals"] == before["signals"]
    _, restored = last_event(client.post(url, json={}))
    assert summaries(restored) == summaries(before)


def test_a_failing_step_keeps_the_default_summary():
    client, before = start(FakeOllama(fail_on="So it is 42"))
    _, after = last_event(
        client.post(f"/api/traces/{before['id']}/summaries", json={"model": "qwen3"})
    )
    assert [s for _, s in summaries(after)] == ["model", "heuristic"]


@pytest.mark.parametrize(
    ("fake", "model", "status"),
    [
        (FakeOllama(down=True), "qwen3", 502),
        (FakeOllama(), "unknown", 502),
        (FakeOllama(), "gpt-oss:120b-cloud", 403),
        (FakeOllama(), "glm-5:cloud", 403),
    ],
)
def test_refuses_with_a_reason_before_any_step_is_sent(fake, model, status):
    client, before = start(fake)
    response = client.post(f"/api/traces/{before['id']}/summaries", json={"model": model})
    assert response.status_code == status and response.json()["detail"]
    assert fake.prompts == []


def test_needs_the_raw_text():
    client, before = start(FakeOllama())
    exported = client.get(f"/api/traces/{before['id']}/export?format=json").text
    trace_id = client.post("/api/import", json={"text": exported}).json()["id"]
    assert client.post(f"/api/traces/{trace_id}/summaries", json={}).status_code == 422
    assert client.post("/api/traces/nope/summaries", json={}).status_code == 404


@pytest.mark.parametrize(
    ("step", "start"),
    [
        ("Dus het totaal is 7,50 + 0,45 = 7,95 euro.", "Vat"),
        ("So the total is 7.50 + 0.45 = 7.95 euros.", "Summarise"),
        ("等等，我再想想。", "Summarise"),
    ],
)
def test_the_instruction_is_in_the_language_of_the_step(step, start):
    prompt = prompt_for(step)
    assert prompt.startswith(start) and prompt.endswith(step)


def reply(**fields):
    def transport(method, url, body, headers, timeout):
        yield json.dumps(fields).encode()

    return OllamaSummariser("m", transport=transport)


def test_a_summary_with_invented_figures_is_not_used():
    """DeepSeek-R1 1.5B made "2 cups at 3.50 euro" out of 3 bottles at 2.50."""
    step = "First, 3 bottles at 2.50 euro each, so 1.200 in all."
    assert reply(response="Next, 2 cups at 3.50 euro.")(step)[1] == "heuristic"
    assert reply(response="3 flessen van 2,50 euro, samen 1200.")(step)[1] == "model"


def test_a_summary_that_was_cut_off_is_not_used():
    assert reply(response="I'll", done_reason="length")("I'll add them.")[1] == "heuristic"
    assert reply(response="Adds them.", done_reason="stop")("I'll add them.")[1] == "model"
