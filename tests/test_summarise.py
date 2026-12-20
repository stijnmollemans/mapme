import json

import pytest

from mapme.segment import segment
from mapme.summarise import (
    SUMMARY_MAX,
    HeuristicSummariser,
    OllamaSummariser,
    RemoteNotAllowedError,
)

heuristic = HeuristicSummariser()


@pytest.mark.parametrize(
    ("step", "expected"),
    [
        ("Wait, that carry is wrong. Recompute.", "That carry is wrong."),
        ("Let me check: 17 + 20 = 37, plus 5 is 42.", "17 + 20 = 37, plus 5 is 42."),
        ("So the answer is **42**.", "The answer is 42."),
        (
            "Wacht, bedoelt de gebruiker inclusief btw? Dan 121.",
            "Bedoelt de gebruiker inclusief btw?",
        ),
        ("等等，我再想想。还有别的吗？", "我再想想。"),
        ("Plain step without marker", "Plain step without marker"),
    ],
)
def test_heuristic_strips_markers_and_takes_first_sentence(step, expected):
    assert heuristic(step) == (expected, "heuristic")


def test_heuristic_never_exceeds_limit():
    summary, _ = heuristic("word " * 200)
    assert len(summary) <= SUMMARY_MAX


class FakeOllama:
    def __init__(self, response: str | Exception):
        self.response = response
        self.calls: list[tuple[str, dict]] = []

    def __call__(self, method, url, body, headers, timeout):
        self.calls.append((url, json.loads(body)))
        if isinstance(self.response, Exception):
            raise self.response
        yield json.dumps({"response": self.response}).encode()


def test_model_summary_used_and_marked():
    fake = FakeOllama('"Checks the sum by splitting 17 into 10 and 7."')
    s = OllamaSummariser("qwen3:0.6b", transport=fake)
    assert s("Let me check: 17+25 ...") == (
        "Checks the sum by splitting 17 into 10 and 7.",
        "model",
    )
    url, body = fake.calls[0]
    assert url == "http://localhost:11434/api/generate"
    assert body["model"] == "qwen3:0.6b" and body["stream"] is False and body["think"] is False
    assert "Let me check" in body["prompt"]


def test_model_failure_falls_back_to_heuristic():
    s = OllamaSummariser("qwen3:0.6b", transport=FakeOllama(ConnectionError("down")))
    assert s("Wait, wrong. More.") == ("Wrong.", "heuristic")


def test_empty_model_reply_falls_back():
    s = OllamaSummariser("m", transport=FakeOllama("   "))
    assert s("Some step.")[1] == "heuristic"


def test_remote_server_requires_explicit_permission():
    with pytest.raises(RemoteNotAllowedError):
        OllamaSummariser("m", base_url="https://gpu.example.com")
    OllamaSummariser(
        "m", base_url="https://gpu.example.com", allow_remote=True, transport=FakeOllama("")
    )


def test_rejects_non_http_urls():
    with pytest.raises(ValueError):
        OllamaSummariser("m", base_url="file:///etc/passwd")


def test_segment_uses_given_summariser():
    nodes, _ = segment("A.\n\nB.", summariser=OllamaSummariser("m", transport=FakeOllama("Short.")))
    assert [(n.summary, n.summary_source) for n in nodes] == [("Short.", "model")] * 2


def test_heuristic_strips_stacked_markers():
    assert heuristic("Wait, let me double-check: 17 + 20 = 37.") == ("17 + 20 = 37.", "heuristic")
