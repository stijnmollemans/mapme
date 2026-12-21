"""Exports of attribution graphs (spec-fase2 G8, M5).

JSON is the circuit-tracer format and can be loaded again (here or in circuit-tracer's own
viewer). GraphML and CSV add the MapMe disclaimer about the replacement model (M5).
"""

from __future__ import annotations

import io
import json
import zipfile
from xml.etree import ElementTree as ET

from mapme.export import GRAPHML_NS, _csv, _data
from mapme.internals.graph import AttributionGraph, GraphNode
from mapme.trace import INTERNALS_DISCLAIMER, InternalGraph


def node_label(graph: AttributionGraph, n: GraphNode) -> str:
    tokens = graph.metadata.prompt_tokens
    token = tokens[n.ctx_idx] if n.ctx_idx < len(tokens) else ""
    if n.feature_type == "embedding":
        return json.dumps(token, ensure_ascii=False) if token else f"#{n.ctx_idx}"
    if n.feature_type == "logit":
        return n.clerp or f"logit {n.feature}"
    if n.feature_type == "mlp reconstruction error":
        return f"L{n.layer} fout"
    return n.clerp or f"L{n.layer}/F{n.node_id.split('_')[1]}"


def meta_rows(item: InternalGraph) -> list[tuple[str, str]]:
    md = item.graph.metadata
    unexplained = "" if item.unexplained is None else f"{item.unexplained:.4f}"
    return [
        ("slug", md.slug),
        ("scan", md.scan),
        ("transcoders", ", ".join(md.transcoder_list)),
        ("target_token", item.target.token),
        ("target_position", str(item.target.position)),
        ("target_step", item.target.step_id or ""),
        ("unexplained_share", unexplained),
        ("disclaimer", INTERNALS_DISCLAIMER),
    ]


_NODE_COLS = [
    "node_id", "label", "feature_type", "layer", "ctx_idx", "token", "feature",
    "activation", "influence", "token_prob", "is_target_logit",
]  # fmt: skip


def _node_values(graph: AttributionGraph, n: GraphNode) -> list[object]:
    tokens = graph.metadata.prompt_tokens
    token = tokens[n.ctx_idx] if n.ctx_idx < len(tokens) else ""
    return [
        n.node_id, node_label(graph, n), n.feature_type, n.layer, n.ctx_idx, token, n.feature,
        "" if n.activation is None else n.activation,
        "" if n.influence is None else n.influence,
        n.token_prob, str(n.is_target_logit).lower(),
    ]  # fmt: skip


def graph_to_json(item: InternalGraph) -> str:
    return json.dumps(item.graph.to_dict(), ensure_ascii=False, indent=2)


def graph_to_csv_zip(item: InternalGraph) -> bytes:
    g = item.graph
    tables = {
        "meta.csv": _csv(["key", "value"], meta_rows(item)),
        "nodes.csv": _csv(_NODE_COLS, [_node_values(g, n) for n in g.nodes]),
        "links.csv": _csv(
            ["source", "target", "weight"], [[x.source, x.target, x.weight] for x in g.links]
        ),
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in tables.items():
            zf.writestr(name, "\ufeff" + content)
    return buf.getvalue()


def graph_to_graphml(item: InternalGraph) -> str:
    g = item.graph
    ET.register_namespace("", GRAPHML_NS)
    root = ET.Element(f"{{{GRAPHML_NS}}}graphml")
    types = {"ctx_idx": "int", "feature": "long", "activation": "double", "influence": "double",
             "token_prob": "double", "is_target_logit": "boolean"}  # fmt: skip
    keys = [("graph", k, "string") for k, _ in meta_rows(item)]
    keys += [("node", c, types.get(c, "string")) for c in _NODE_COLS[1:]]
    keys += [("edge", "weight", "double")]
    for domain, name, typ in keys:
        ET.SubElement(
            root,
            f"{{{GRAPHML_NS}}}key",
            {"id": f"{domain[0]}_{name}", "for": domain, "attr.name": name, "attr.type": typ},
        )
    graph = ET.SubElement(
        root,
        f"{{{GRAPHML_NS}}}graph",
        {"id": g.metadata.slug or "attribution", "edgedefault": "directed"},
    )
    for k, v in meta_rows(item):
        _data(graph, f"g_{k}", v)
    for n in g.nodes:
        el = ET.SubElement(graph, f"{{{GRAPHML_NS}}}node", {"id": n.node_id})
        for col, v in zip(_NODE_COLS[1:], _node_values(g, n)[1:], strict=True):
            if v != "":
                _data(el, f"n_{col}", v)
    for i, link in enumerate(g.links):
        el = ET.SubElement(
            graph,
            f"{{{GRAPHML_NS}}}edge",
            {"id": f"e{i + 1}", "source": link.source, "target": link.target},
        )
        _data(el, "e_weight", link.weight)
    ET.indent(root)
    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def top_features(item: InternalGraph, k: int = 10) -> list[dict[str, object]]:
    """Strongest transcoder features by total absolute link weight (for reports)."""
    g = item.graph
    strength: dict[str, float] = {}
    for link in g.links:
        for end in (link.source, link.target):
            strength[end] = strength.get(end, 0.0) + abs(link.weight)
    feats = [n for n in g.nodes if n.feature_type == "cross layer transcoder"]
    feats.sort(key=lambda n: strength.get(n.node_id, 0.0), reverse=True)
    return [
        {"label": node_label(g, n), "layer": n.layer, "position": n.ctx_idx,
         "strength": round(strength.get(n.node_id, 0.0), 4), "activation": n.activation}
        for n in feats[:k]
    ]  # fmt: skip


def report_lines(item: InternalGraph, *, include_raw: bool) -> list[tuple[str, str]]:
    """Key facts per graph for the Markdown and PDF section "Interne analyse"."""
    md = item.graph.metadata
    token = item.target.token if include_raw else ""  # same rule as Trace.to_json (N3)
    share = "onbekend" if item.unexplained is None else f"{item.unexplained:.0%}"
    return [
        ("Doel", (json.dumps(token, ensure_ascii=False) if token else "(verborgen)")
         + f", positie {item.target.position}"),
        ("Transcoders", ", ".join(md.transcoder_list) or md.scan),
        ("Knopen / verbindingen", f"{len(item.graph.nodes)} / {len(item.graph.links)}"),
        ("Niet verklaard", share),
    ]  # fmt: skip
