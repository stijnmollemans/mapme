"""Spec-fase2 §8 criterion 1: G1, G4 and G8 with real circuit-tracer graphs, without torch."""

import io
import json
import subprocess
import sys
from pathlib import Path

import networkx as nx
import pytest
from fastapi.testclient import TestClient

from mapme.internals.export import graph_to_graphml, top_features
from mapme.internals.importer import parse_graph, target_of, unexplained_share
from mapme.internals.step_influence import step_shares
from mapme.server import TraceStore, create_app
from mapme.trace import InternalGraph

REAL = sorted((Path(__file__).parent / "fixtures" / "internals" / "real").glob("*.json"))


def test_there_are_real_graphs():
    assert len(REAL) >= 2


@pytest.mark.parametrize("path", REAL, ids=lambda p: p.name)
def test_real_graph_imports_shows_and_exports(path: Path):
    text = path.read_text(encoding="utf-8")
    graph = parse_graph(text, path.name)
    assert graph.to_dict() == json.loads(text)  # loads unchanged (G8 herlaadbaar)
    assert graph.metadata.scan == "mwhanna/qwen3-0.6b-transcoders-lowl0"
    layers = graph.layers()
    assert layers[0] == "E" and len(layers) > 10
    target = target_of(graph)
    assert target["token"] and target["position"] == len(graph.metadata.prompt_tokens) - 1
    share = unexplained_share(graph)
    assert share is not None and 0 < share < 1
    item = InternalGraph(target=target, unexplained=share, graph=graph)
    g = nx.read_graphml(io.StringIO(graph_to_graphml(item)))
    assert g.number_of_edges() == len(graph.links)
    assert len(top_features(item)) == 10
    shares = step_shares(graph, ["prompt"] * len(graph.metadata.prompt_tokens))
    assert [s.step for s in shares] == ["prompt"] and shares[0].share == pytest.approx(1)


def test_english_capital_graph_predicts_brussels():
    graph = parse_graph((REAL[0].parent / "qwen3_0.6b_capital.json").read_text(encoding="utf-8"))
    assert target_of(graph)["token"] == " Brussels"


def test_endpoint_serves_a_real_graph():
    client = TestClient(create_app(TraceStore()), base_url="http://localhost")
    text = REAL[0].read_text(encoding="utf-8")
    r = client.post("/api/internals/import", json={"text": text, "filename": REAL[0].name})
    assert r.status_code == 200
    assert len(r.json()["graph"]["links"]) == len(json.loads(text)["links"])


def test_without_torch():
    code = (
        "import sys, json, pathlib; from mapme.internals.importer import parse_graph; "
        f"parse_graph(pathlib.Path({str(REAL[0])!r}).read_text()); "
        "assert 'torch' not in sys.modules"
    )
    subprocess.run([sys.executable, "-c", code], check=True)
