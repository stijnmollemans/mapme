"""Spec-fase2 G8, M5, N3: exports of attribution graphs."""

import csv
import io
import json
import zipfile
from pathlib import Path

import networkx as nx
import pytest
from fastapi.testclient import TestClient

from mapme.internals.export import (
    graph_to_csv_zip,
    graph_to_graphml,
    graph_to_json,
    top_features,
)
from mapme.internals.importer import parse_graph, target_of, unexplained_share
from mapme.report import to_markdown, to_pdf
from mapme.server import TraceStore, create_app
from mapme.trace import InternalGraph, Trace

FIXTURES = Path(__file__).parent / "fixtures" / "internals"
QWEN = (FIXTURES / "qwen3_capital.json").read_text(encoding="utf-8")


def item(text: str = QWEN) -> InternalGraph:
    g = parse_graph(text)
    return InternalGraph(target=target_of(g), unexplained=unexplained_share(g), graph=g)


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(TraceStore()), base_url="http://localhost")


def test_json_export_reloads_identically():
    assert json.loads(graph_to_json(item())) == json.loads(QWEN)
    assert parse_graph(graph_to_json(item())) == item().graph


def test_graphml_is_readable_and_carries_weights_and_disclaimer():
    it = item()
    g = nx.read_graphml(io.StringIO(graph_to_graphml(it)))
    assert g.number_of_nodes() == len(it.graph.nodes)
    assert g.number_of_edges() == len(it.graph.links)
    assert "vervangend model" in g.graph["disclaimer"]
    link = it.graph.links[0]
    assert g.edges[link.source, link.target]["weight"] == pytest.approx(link.weight)
    emb = next(n for n in it.graph.nodes if n.feature_type == "embedding" and n.ctx_idx == 4)
    assert g.nodes[emb.node_id]["token"] == " België"


def test_csv_zip_has_three_tables_with_bom():
    it = item()
    with zipfile.ZipFile(io.BytesIO(graph_to_csv_zip(it))) as zf:
        assert sorted(zf.namelist()) == ["links.csv", "meta.csv", "nodes.csv"]
        nodes = list(csv.DictReader(io.StringIO(zf.read("nodes.csv").decode("utf-8-sig"))))
        links = list(csv.DictReader(io.StringIO(zf.read("links.csv").decode("utf-8-sig"))))
        meta = dict(csv.reader(io.StringIO(zf.read("meta.csv").decode("utf-8-sig"))))
    assert len(nodes) == len(it.graph.nodes) and len(links) == len(it.graph.links)
    assert meta["target_token"] == " Brussel"
    assert "vervangend model" in meta["disclaimer"]


def test_top_features_are_sorted_by_strength():
    feats = top_features(item(), k=5)
    assert len(feats) == 5
    strengths = [f["strength"] for f in feats]
    assert strengths == sorted(strengths, reverse=True)


def _attached(client: TestClient) -> tuple[str, dict]:
    tid = client.post(
        "/api/import", json={"text": "<think>Belgie. Dus Brussel.</think>Brussel", "prompt": "?"}
    ).json()["id"]
    body = client.post("/api/internals/import", json={"text": QWEN, "trace_id": tid}).json()
    return tid, body


def test_reports_get_internal_analysis_section(client):
    tid, _ = _attached(client)
    md = client.get(f"/api/traces/{tid}/export?format=markdown").text
    assert "## Interne analyse" in md
    assert "vervangend model" in md
    assert "verborgen" in md and 'Brussel"' not in md.split("## Interne analyse")[1]
    pdf = client.get(f"/api/traces/{tid}/export?format=pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")


def test_v1_report_has_no_internal_section():
    trace = Trace.from_json(
        json.dumps(
            {"meta": {"model": "m", "adapter": "a"}, "prompt": "p", "thinking": "", "answer": "a"}
        )
    )
    assert "Interne analyse" not in to_markdown(trace)
    assert to_pdf(trace).startswith(b"%PDF")


def test_endpoint_exports_standalone_graph(client):
    gid = client.post("/api/internals/import", json={"text": QWEN}).json()["id"]
    r = client.get(f"/api/internals/graphs/{gid}/export?format=json")
    assert r.status_code == 200
    assert json.loads(r.text) == json.loads(QWEN)
    assert "attachment" in r.headers["content-disposition"]
    assert client.get(f"/api/internals/graphs/{gid}/export?format=graphml").text.startswith("<?xml")
    assert client.get(f"/api/internals/graphs/{gid}/export?format=csv").content[:2] == b"PK"
    assert client.get(f"/api/internals/graphs/{gid}/export?format=pdf").status_code == 422


def test_endpoint_attached_graph_export_hides_tokens_unless_opted_in(client):
    _, body = _attached(client)
    gid = body["id"]
    hidden = json.loads(client.get(f"/api/internals/graphs/{gid}/export?format=json").text)
    assert set(hidden["metadata"]["prompt_tokens"]) == {""}
    assert hidden["metadata"]["prompt"] == ""
    shown = client.get(f"/api/internals/graphs/{gid}/export?format=json&include_raw=true")
    assert json.loads(shown.text) == json.loads(QWEN)
    assert client.get(f"/api/internals/graphs/{gid}").json()["target"]["token"] == ""
    assert client.get(f"/api/internals/graphs/{gid.split(':')[0]}:9").status_code == 404
