"""What if a step were different? (spec-fase4 J4-J6)"""

import json
from urllib.error import HTTPError

import pytest
from fastapi.testclient import TestClient

from mapme.branch import UnsupportedFormatError, chat_prompt
from mapme.report import to_markdown, to_pdf
from mapme.server import create_app
from mapme.trace import Trace

CHATML = "{{ range .Messages }}<|im_start|>user{{ .Content }}<|im_end|>{{ end }}<think>"
DEEPSEEK = "<｜User｜>{{ .Prompt }}<｜Assistant｜><think>"
TEXT = "<think>Eerst 17 + 25 = 41.\n\nDus het is 41.</think>Het is 41."
QUESTION = "Hoeveel is 17 + 25?"


class FakeOllama:
    """Answers like Ollama in raw mode: text goes on inside the reasoning of the prompt."""

    def __init__(self, reply=("Dus het ", "is 42.</th", "ink>Het is ", "42."), **show):
        self.reply = [{"response": r} if isinstance(r, str) else r for r in reply]
        self.show = {"template": CHATML, **show}
        self.sent: list[dict] = []

    def __call__(self, method, url, body, headers, timeout):
        assert url.startswith("http://localhost:11434/api/")
        data = json.loads(body)
        if url.endswith("/show"):
            if data["model"] == "missing":
                raise HTTPError(url, 404, "not found", {}, None)
            if data["model"] == "down":
                raise ConnectionError("down")
            yield json.dumps(self.show).encode()
            return
        self.sent.append(data)
        for chunk in self.reply:
            yield json.dumps(chunk).encode() + b"\n"


def start(fake, text=TEXT, prompt=QUESTION):
    client = TestClient(create_app(transport=fake), base_url="http://localhost")
    return client, client.post("/api/import", json={"text": text, "prompt": prompt}).json()


def branch(client, view, node="n1", model="qwen3", **body):
    url = f"/api/traces/{view['id']}/branch"
    return client.post(url, json={"node_id": node, "model": model, **body})


def last(response):
    kind, data = response.text.strip().split("\n\n")[-1].split("\n", 1)
    return kind.removeprefix("event: "), json.loads(data.removeprefix("data: "))


def full(client, view):
    url = f"/api/traces/{view['id']}/export?format=json&include_raw=true"
    return Trace.from_json(client.get(url).text)


def test_the_model_reasons_on_from_the_users_correction():
    fake = FakeOllama()
    client, before = start(fake)
    kind, after = last(branch(client, before, text="Eerst 17 + 25 = 42."))
    assert kind == "trace"
    assert fake.sent == [
        {
            "model": "qwen3",
            "prompt": f"<|im_start|>user\n{QUESTION}<|im_end|>\n<|im_start|>assistant\n<think>\n"
            "Eerst 17 + 25 = 42.\n\n",
            "raw": True,
            "stream": True,
        }
    ]
    variant = full(client, after)
    assert variant.thinking == "Eerst 17 + 25 = 42.\n\nDus het is 42."
    assert variant.answer == "Het is 42." and variant.prompt == QUESTION
    assert after["meta"]["params"]["branch"] == {"from": before["id"], "step": 1, "mode": "replace"}
    assert after["thinking"] == "" and after["signals"] == []
    assert client.get(f"/api/traces/{before['id']}").json() == before  # untouched
    ids = [before["id"], after["id"]]
    groups = client.post("/api/compare-answers", json={"trace_ids": ids}).json()["groups"]
    assert [g["outcome"] for g in groups] == ["41", "42"]


def test_without_text_the_step_is_reasoned_again_after_the_steps_before_it():
    fake = FakeOllama(template=DEEPSEEK, system="Wees kort.")
    client, before = start(fake)
    _, after = last(branch(client, before, node="n2"))
    assert fake.sent[0]["prompt"] == (
        f"Wees kort.<｜User｜>{QUESTION}<｜Assistant｜><think>\nEerst 17 + 25 = 41.\n\n"
    )
    variant = full(client, after)
    assert variant.thinking == "Eerst 17 + 25 = 41.\n\nDus het is 42."
    assert after["meta"]["params"]["branch"]["mode"] == "again"
    assert "| Variant | vanaf stap 2, opnieuw geredeneerd |" in to_markdown(variant)
    assert to_pdf(variant).startswith(b"%PDF")


def test_steps_before_the_change_keep_the_users_type():
    client, before = start(FakeOllama())
    client.patch(f"/api/traces/{before['id']}/nodes/n1", json={"type": "assumption"})
    _, after = last(branch(client, before, node="n2"))
    assert [n["type"] for n in after["nodes"]] == ["assumption", "conclusion"]


def test_reasoning_that_ollama_splits_off_itself_is_kept_apart():
    fake = FakeOllama(reply=[{"thinking": "Dus 42."}, {"response": "Het is 42."}])
    client, before = start(fake)
    variant = full(client, last(branch(client, before))[1])
    assert (variant.thinking, variant.answer) == ("Dus 42.", "Het is 42.")


def test_output_that_stops_halfway_stays_reasoning():
    client, before = start(FakeOllama(reply=["Dus het is geheim"]))
    _, after = last(branch(client, before))
    assert after["answer"] == ""
    assert "no_answer" in {s["kind"] for s in after["signals"]}


def test_an_error_of_the_model_is_reported():
    client, before = start(FakeOllama(reply=[{"error": "out of memory"}]))
    assert last(branch(client, before)) == (
        "error",
        {"message": "RuntimeError: Ollama: out of memory"},
    )


@pytest.mark.parametrize(
    ("body", "status", "reason"),
    [
        ({"model": "gpt-oss:120b-cloud"}, 403, "servers van Ollama"),
        ({"model": "missing"}, 502, "niet geïnstalleerd"),
        ({"model": "down"}, 502, "niet bereikbaar"),
        ({"node": "n9"}, 404, "node"),
        ({"text": "a</think>b"}, 422, "think"),
    ],
)
def test_refusals_say_why_and_send_no_reasoning(body, status, reason):
    fake = FakeOllama()
    client, before = start(fake)
    response = branch(client, before, **body)
    assert response.status_code == status and reason in response.json()["detail"]
    assert fake.sent == []


def test_unknown_chat_format_is_refused_not_guessed():
    fake = FakeOllama(template="<|start|>user<|message|>{{ .Prompt }}<|end|>")
    client, before = start(fake)
    assert branch(client, before).status_code == 422
    with pytest.raises(UnsupportedFormatError):
        chat_prompt("{{ .Prompt }}", "", "x")


def test_the_models_own_template_as_newer_ollama_versions_show_it():
    """Seen in Ollama 0.40 (workflow Live models): it holds the closing tag only."""
    template = (
        "{{bos_token}}{{'<｜User｜>' + message['content']}}{% if '</think>' in content %}"
        "{% set content = content.split('</think>')[-1] %}{% endif %}"
        "{{'<｜Assistant｜>' + content}}"
    )
    assert chat_prompt(template, "", "x") == "<｜User｜>x<｜Assistant｜><think>\n"


def test_a_question_and_raw_text_are_needed():
    client, view = start(FakeOllama(), prompt="")
    assert branch(client, view).status_code == 422
    exported = client.get(f"/api/traces/{view['id']}/export?format=json").text
    bare = client.post("/api/import", json={"text": exported}).json()
    assert branch(client, bare).status_code == 422
