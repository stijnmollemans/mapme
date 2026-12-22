"""Control characters in model output must not make GraphML unreadable."""

from pathlib import Path
from xml.etree import ElementTree as ET

from mapme.export import to_graphml
from mapme.internals.export import graph_to_graphml
from mapme.internals.importer import parse_graph, target_of
from mapme.load import load_trace
from mapme.trace import InternalGraph

DIRTY = "a\x00b\x0b\x1b[0m\ufffe c"
GRAPHS = Path(__file__).parent / "fixtures" / "internals"


def test_trace_export_stays_well_formed():
    trace = load_trace(f"<think>{DIRTY} 3 + 4.\n\nDus 7.</think>{DIRTY}")
    for raw in (False, True):
        text = to_graphml(trace, include_raw=raw)
        ET.fromstring(text)
        assert "ab[0m c" in text


def test_attribution_graph_export_stays_well_formed():
    path = next(p for p in sorted(GRAPHS.glob("*.json")))
    graph = parse_graph(path.read_text(encoding="utf-8"), path.name)
    graph.nodes[0].clerp = DIRTY
    graph.metadata.slug = DIRTY
    ET.fromstring(graph_to_graphml(InternalGraph(target=target_of(graph), graph=graph)))
