"""Spec-fase2 G1, M1, M3, M5: importing circuit-tracer graphs."""

import json
import os
import pickle
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mapme.internals.importer import (
    GraphImportError,
    parse_graph,
    target_of,
    unexplained_share,
)
from mapme.server import TraceStore, create_app

FIXTURES = Path(__file__).parent / "fixtures" / "internals"
QWEN = (FIXTURES / "qwen3_capital.json").read_text(encoding="utf-8")
GPTOSS = (FIXTURES / "gptoss_vat.json").read_text(encoding="utf-8")


class _Evil:
    """Unpickling this would create the marker file named in the environment."""

    def __reduce__(self):
        return (os.system, (f"touch {os.environ['MAPME_PICKLE_MARKER']}",))


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(TraceStore()), base_url="http://localhost")


def test_parse_both_fixtures():
    for text in (QWEN, GPTOSS):
        graph = parse_graph(text, "graph.json")
        assert graph.layers()[0] == "E"


def test_target_and_unexplained():
    graph = parse_graph(QWEN)
    assert target_of(graph) == {"token": " Brussel", "position": 5}
    share = unexplained_share(graph)
    assert share is not None and 0 < share < 1


@pytest.mark.parametrize("name", ["graph.pt", "graph.PTH", "g.pkl", "g.pickle", "w.bin", "c.ckpt"])
def test_refuses_executable_formats_by_name(name):
    with pytest.raises(GraphImportError, match="code uitvoeren"):
        parse_graph(QWEN, name)


def test_refuses_other_extensions():
    with pytest.raises(GraphImportError, match="alleen JSON"):
        parse_graph(QWEN, "graph.yaml")


def test_malicious_pickle_is_refused_and_never_executed(tmp_path, monkeypatch, client):
    marker = tmp_path / "pwned"
    monkeypatch.setenv("MAPME_PICKLE_MARKER", str(marker))
    payload = pickle.dumps(_Evil(), protocol=4).decode("latin-1")
    for name in (None, "graph.json"):
        with pytest.raises(GraphImportError, match="binair"):
            parse_graph(payload, name)
        r = client.post("/api/internals/import", json={"text": payload, "filename": name})
        assert r.status_code == 422
    assert not marker.exists()


def test_refuses_torch_zip_and_garbage():
    with pytest.raises(GraphImportError, match="binair"):
        parse_graph("PK\x03\x04archive/data.pkl")
    with pytest.raises(GraphImportError, match="geen JSON"):
        parse_graph("[1, 2]")
    with pytest.raises(GraphImportError, match="ongeldige JSON"):
        parse_graph("{not json")


def test_invalid_graph_gives_readable_error():
    data = json.loads(QWEN)
    data["links"][0]["target"] = "missing"
    with pytest.raises(GraphImportError, match="geen geldige circuit-tracer-graaf"):
        parse_graph(json.dumps(data))


def test_endpoint_standalone_import_shows_tokens_and_disclaimer(client):
    r = client.post("/api/internals/import", json={"text": QWEN, "filename": "qwen.json"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["target"]["token"] == " Brussel"
    assert body["layers"][0] == "E"
    assert "vervangend model" in body["disclaimer"]
    assert 0 < body["unexplained"] < 1
    assert body["graph"]["metadata"]["prompt_tokens"][4] == " België"
    again = client.get(f"/api/internals/graphs/{body['id']}")
    assert again.json()["graph"] == body["graph"]


def test_endpoint_attaches_to_trace_and_hides_token_text(client):
    imported = client.post(
        "/api/import",
        json={"text": "<think>Belgie. Hoofdstad is Brussel.</think>Brussel", "prompt": "?"},
    ).json()
    r = client.post("/api/internals/import", json={"text": QWEN, "trace_id": imported["id"]})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["trace"]["schema"] == "mapme.trace/2"
    assert body["target"]["token"] == ""
    assert set(body["graph"]["metadata"]["prompt_tokens"]) == {""}
    assert "Brussel" not in json.dumps(body["trace"]["internals"])
    exported = client.get(f"/api/traces/{imported['id']}/export?format=json")
    assert json.loads(exported.text)["schema"] == "mapme.trace/2"


def test_endpoint_unknown_trace_or_graph(client):
    assert (
        client.post("/api/internals/import", json={"text": QWEN, "trace_id": "x"}).status_code
        == 404
    )
    assert client.get("/api/internals/graphs/nope").status_code == 404


def test_internals_import_works_without_torch():
    code = (
        "import sys, mapme.internals, mapme.internals.importer, mapme.server; "
        "assert 'torch' not in sys.modules and 'circuit_tracer' not in sys.modules"
    )
    subprocess.run([sys.executable, "-c", code], check=True)
