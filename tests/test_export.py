import csv
import io
import json
import zipfile
from pathlib import Path

import networkx as nx
import pytest

from mapme.export import export, to_csv, to_graphml, to_json
from mapme.parsers import parse_any
from mapme.segment import build_trace
from mapme.trace import Annotation, Trace

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def trace() -> Trace:
    raw = parse_any((FIXTURES / "deepseek_r1_tags.txt").read_text(encoding="utf-8"))
    t = build_trace(raw, prompt="What is 17 + 25?", adapter="import", params={"think": True})
    t.nodes[0].annotations.append(Annotation(text="=SUM(A1) looks fine", label="crucial"))
    return t


def rows(text: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(text)))


def test_json_round_trip_with_raw(trace):
    assert Trace.from_json(to_json(trace, include_raw=True)) == trace


def test_csv_tables_and_metadata(trace):
    out = to_csv(trace)
    meta = {r["key"]: r["value"] for r in rows(out["meta.csv"])}
    assert meta["model"] == "unknown" and meta["adapter"] == "import"
    assert meta["raw_reasoning_included"] == "false"
    assert "geen bewezen verklaring" in meta["disclaimer"]
    nodes = rows(out["nodes.csv"])
    assert [n["id"] for n in nodes] == [n.id for n in trace.nodes]
    assert "raw_text" not in nodes[0]
    assert {n["span_end"] for n in nodes} == {"0"}
    assert len(rows(out["edges.csv"])) == len(trace.edges)


def test_csv_neutralises_formula_injection(trace):
    nodes = rows(to_csv(trace)["nodes.csv"])
    assert nodes[0]["annotation_texts"] == "'=SUM(A1) looks fine"
    assert nodes[0]["annotation_labels"] == "crucial"


def test_csv_raw_only_on_request(trace):
    nodes = rows(to_csv(trace, include_raw=True)["nodes.csv"])
    assert nodes[0]["raw_text"] == trace.raw_text("n1")


def test_graphml_loads_in_networkx(trace):
    g = nx.parse_graphml(to_graphml(trace))
    assert set(g.nodes) == {n.id for n in trace.nodes}
    assert g.number_of_edges() == len(trace.edges)
    assert g.graph["model"] == "unknown" and "disclaimer" in g.graph
    assert g.graph["raw_reasoning_included"] == "false"
    first = g.nodes["n1"]
    assert first["summary"] == trace.nodes[0].summary
    assert "raw_text" not in first
    assert json.loads(first["annotations"])[0]["label"] == "crucial"
    src, dst = next(iter(g.edges))
    assert g.edges[src, dst]["type"] in {"follows_from", "corrects", "refers_to", "alternative_to"}


def test_graphml_raw_only_on_request(trace):
    g = nx.parse_graphml(to_graphml(trace, include_raw=True))
    assert g.nodes["n1"]["raw_text"] == trace.raw_text("n1")


def test_export_writes_files(trace, tmp_path):
    export(trace, "json", tmp_path / "t.json")
    export(trace, "graphml", tmp_path / "t.graphml")
    export(trace, "csv", tmp_path / "t.zip")
    assert Trace.from_json((tmp_path / "t.json").read_text(encoding="utf-8")).nodes
    with zipfile.ZipFile(tmp_path / "t.zip") as zf:
        assert sorted(zf.namelist()) == ["edges.csv", "figures.csv", "meta.csv", "nodes.csv"]
        assert zf.read("nodes.csv").decode("utf-8").startswith("\ufeffid,")
    with pytest.raises(ValueError):
        export(trace, "docx", tmp_path / "t.docx")  # type: ignore[arg-type]
