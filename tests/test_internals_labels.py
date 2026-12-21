"""Spec-fase2 G7, M4: Neuronpedia labels only with consent, nothing but ids leaves."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mapme.internals import labels, registry
from mapme.internals.graph import AttributionGraph
from mapme.server import TraceStore, create_app

FIXTURE = Path(__file__).parent / "fixtures" / "internals" / "qwen3_capital.json"
TEXT = FIXTURE.read_text(encoding="utf-8")


class FakeNeuronpedia:
    def __init__(self):
        self.requests: list[tuple[str, str, bytes | None]] = []

    def __call__(self, method, url, body, headers, timeout):
        self.requests.append((method, url, body))
        index = int(url.rsplit("/", 1)[1])
        if index % 2:
            yield json.dumps({"explanations": []}).encode()
        else:
            yield json.dumps({"explanations": [{"description": f"label {index}"}]}).encode()


def test_only_models_with_known_mapping_have_labels():
    m = registry.get("qwen3-4b")
    assert labels.url_for(m, "7", 130) == (
        "https://www.neuronpedia.org/api/feature/qwen3-4b/7-transcoder-hp/130"
    )
    with pytest.raises(labels.LabelsUnavailableError):
        labels.url_for(registry.get("qwen3-0.6b"), "7", 1)
    with pytest.raises(ValueError):
        labels.url_for(registry.get("qwen3-4b"), "7/../x", 1)


def test_feature_refs_are_unique_and_limited():
    graph = AttributionGraph.from_json(TEXT)
    refs = labels.feature_refs(graph, limit=5)
    assert len(refs) == len(set(refs)) == 5


def test_fetch_and_apply_labels():
    graph = AttributionGraph.from_json(TEXT)
    fake = FakeNeuronpedia()
    refs = labels.feature_refs(graph)
    found = labels.fetch_labels(registry.get("qwen3-4b"), refs, fake)
    assert found and all(v.startswith("label ") for v in found.values())
    labelled = labels.apply_labels(graph, found)
    clerps = [n.clerp for n in labelled.nodes if n.clerp.startswith("label ")]
    assert len(clerps) >= len(found)


def test_errors_are_skipped():
    def broken(*args):
        raise OSError("offline")

    graph = AttributionGraph.from_json(TEXT)
    assert labels.fetch_labels(registry.get("qwen3-4b"), labels.feature_refs(graph), broken) == {}


def test_endpoint_needs_consent_and_sends_only_ids():
    fake = FakeNeuronpedia()
    client = TestClient(create_app(TraceStore(), transport=fake), base_url="http://localhost")
    gid = client.post("/api/internals/import", json={"text": TEXT}).json()["id"]
    url = f"/api/internals/graphs/{gid}/labels"
    assert client.post(url, json={"model_id": "qwen3-4b"}).status_code == 400
    assert fake.requests == []
    r = client.post(url, json={"model_id": "qwen3-4b", "consent": True})
    assert r.status_code == 200
    assert r.json()["labelled"] > 0
    graph = AttributionGraph.from_json(TEXT)
    secrets = [graph.metadata.prompt, *graph.metadata.prompt_tokens]
    for method, sent_url, body in fake.requests:
        assert method == "GET" and body is None
        assert sent_url.startswith("https://www.neuronpedia.org/api/feature/qwen3-4b/")
        assert not any(tok.strip() and tok.strip() in sent_url for tok in secrets)
    again = client.get(f"/api/internals/graphs/{gid}").json()
    assert any(n["clerp"].startswith("label ") for n in again["graph"]["nodes"])
    r = client.post(url, json={"model_id": "qwen3-0.6b", "consent": True})
    assert r.status_code == 422
