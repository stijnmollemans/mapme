"""Automated part of the acceptance test (spec §9, intent success criteria).

See docs/sdlc/acceptance-report.md for the criteria that need a person or real models.
"""

import json
import socket
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mapme.parsers import parse_any
from mapme.segment import build_trace
from mapme.server import TraceStore, create_app

FIXTURES = Path(__file__).parent / "fixtures"
MODEL_FIXTURES = {
    "deepseek-r1": "deepseek_r1_tags.txt",
    "qwen3": "qwen3_open_template.txt",
    "gpt-oss": "gpt_oss_harmony.txt",
    "ollama": "ollama_chat.json",
    "openai-compatible": "openai_vllm.json",
}


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(TraceStore()), base_url="http://localhost")


@pytest.fixture
def no_network(monkeypatch):
    """Fail on any outbound connection: the core must work offline (N1, SC4)."""

    def refuse(self, address):
        raise AssertionError(f"network connection attempted: {address}")

    monkeypatch.setattr(socket.socket, "connect", refuse)


def graph(view: dict) -> tuple:
    nodes = [(n["id"], n["type"], n["summary"], n["annotations"]) for n in view["nodes"]]
    edges = [(e["source"], e["target"], e["type"]) for e in view["edges"]]
    return nodes, edges


@pytest.mark.parametrize("family,fixture", MODEL_FIXTURES.items())
def test_every_model_family_imports_offline(client, no_network, family, fixture):
    text = (FIXTURES / fixture).read_text(encoding="utf-8")
    r = client.post("/api/import", json={"text": text, "prompt": "q"})
    assert r.status_code == 200, (family, r.text)
    view = r.json()
    assert view["nodes"], family
    assert "geen bewezen verklaring" in view["meta"]["disclaimer"]  # F10
    for fmt in ("json", "csv", "graphml", "markdown", "pdf"):
        e = client.get(f"/api/traces/{view['id']}/export?format={fmt}")
        assert e.status_code == 200 and e.content, (family, fmt)


def test_json_export_reimports_as_identical_graph(client):
    """Spec §9.3 / SC3: JSON export -> import gives an identical graph, edits included."""
    text = (FIXTURES / "deepseek_r1_tags.txt").read_text(encoding="utf-8")
    view = client.post("/api/import", json={"text": text, "prompt": "17+25?"}).json()
    node = view["nodes"][-1]["id"]
    patched = client.patch(
        f"/api/traces/{view['id']}/nodes/{node}",
        json={"type": "check", "annotations": [{"text": "carry", "label": "doubtful"}]},
    ).json()

    exported = client.get(f"/api/traces/{view['id']}/export?format=json").text
    again = client.post("/api/import", json={"text": exported})
    assert again.status_code == 200, again.text
    assert graph(again.json()) == graph(patched)
    assert again.json()["prompt"] == "17+25?"
    assert again.json()["meta"]["model"] == patched["meta"]["model"]


def test_json_export_with_raw_reimports_with_raw_text(client):
    text = (FIXTURES / "deepseek_r1_tags.txt").read_text(encoding="utf-8")
    view = client.post("/api/import", json={"text": text}).json()
    exported = client.get(f"/api/traces/{view['id']}/export?format=json&include_raw=true").text
    again = client.post("/api/import", json={"text": exported}).json()
    assert again["has_raw"] is True
    assert graph(again) == graph(view)


def test_long_trace_is_mapped_within_ten_seconds():
    """N4 / SC1: a 5,000-token trace becomes a graph within 10 s (heuristic segmentation)."""
    steps = [
        "First I compute the subtotal for line {i}.",
        "Wait, that is wrong, the discount comes first.",
        "Let me double-check: the sum stays the same.",
        "I assume prices include VAT.",
        "So the total rises by four percent.",
    ]
    thinking = "\n\n".join(steps[i % 5].format(i=i) for i in range(700))
    assert len(thinking.split()) > 5000
    start = time.perf_counter()
    trace = build_trace(parse_any(f"<think>{thinking}</think>ok"), prompt="q", adapter="import")
    elapsed = time.perf_counter() - start
    assert len(trace.nodes) >= 500
    assert elapsed < 10, f"{elapsed:.1f} s"
    json.loads(trace.to_json())
