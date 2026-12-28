"""Exporters for JSON, CSV and GraphML (spec F8, N2, N3; plan step 5).

Every export carries the trace metadata (model, adapter, parameters, creation time, remote flag)
and the disclaimer (N2). Raw reasoning text is only included with ``include_raw=True`` (N3).
Markdown and PDF reports live in ``mapme.report``, the export for code and AI models in
``mapme.analysis``.
"""

from __future__ import annotations

import csv
import io
import json
import re
import zipfile
from pathlib import Path
from typing import Literal, get_args
from xml.etree import ElementTree as ET

from mapme.analysis import to_analysis
from mapme.figures import trace_figures
from mapme.links import reasons
from mapme.trace import Node, Trace

Format = Literal["analysis", "json", "csv", "graphml", "markdown", "pdf"]
FORMATS: tuple[Format, ...] = get_args(Format)
GRAPHML_NS = "http://graphml.graphdrawing.org/xmlns"
_NOT_XML = re.compile("[^\t\n\r\u0020-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")
_FORMULA_START = ("=", "+", "-", "@", "\t", "\r", "\n")


# Added to the steps of an agent run (docs/sdlc/spec-agents.md A8)
_AGENT_COLUMNS = ["turn", "role", "tool", "tool_error"]


def _agent_values(n: Node) -> list[int | str | None]:
    tool = (n.tool.name, str(n.tool.error).lower()) if n.tool else (None, None)
    return [n.turn, n.role, *tool]


def to_json(trace: Trace, *, include_raw: bool = False) -> str:
    return trace.to_json(include_raw=include_raw)


def meta_rows(trace: Trace, *, include_raw: bool) -> list[tuple[str, str]]:
    m, r, c = trace.meta, trace.review, trace.check
    review = [
        ("review_verdict", r.verdict),
        ("reviewer", r.reviewer),
        ("review_date", r.date.isoformat()),
        ("review_remark", r.remark),
        ("review_outdated", str(r.outdated).lower()),
    ] if r else []  # fmt: skip
    check = [
        ("check_model", c.model),
        ("check_date", c.date.isoformat()),
        ("check_step", c.step or ""),
        ("check_kind", c.kind or ""),
        ("check_reason", c.reason),
    ] if c else []  # fmt: skip
    return [
        ("schema", trace.schema_),
        ("model", m.model),
        ("adapter", m.adapter),
        ("params", json.dumps(m.params, ensure_ascii=False, sort_keys=True)),
        ("created", m.created.isoformat()),
        ("remote", str(m.remote).lower()),
        ("raw_reasoning_included", str(include_raw).lower()),
        ("disclaimer", m.disclaimer),
        *review,
        *check,
    ]


def to_csv(trace: Trace, *, include_raw: bool = False) -> dict[str, str]:
    """Return ``{"meta.csv", "nodes.csv", "edges.csv"}`` contents.

    ``figures.csv``, ``step_influence.csv`` and ``step_effects.csv`` are added when there is
    something in them.
    """
    node_cols = ["id", "type", "summary", "summary_source", "span_start", "span_end", "tokens"]
    node_cols += ["annotation_labels", "annotation_texts"] + (["raw_text"] if include_raw else [])
    node_cols += _AGENT_COLUMNS if trace.is_agent_run else []
    nodes = []
    for n in trace.nodes:
        row = [n.id, n.type.value, n.summary, n.summary_source, *_span(n.span, include_raw)]
        row += [n.tokens if n.tokens is not None else ""]
        row += [
            "|".join(a.label for a in n.annotations if a.label),
            " | ".join(a.text for a in n.annotations if a.text),
        ]
        if include_raw:
            row.append(trace.raw_text(n.id))
        if trace.is_agent_run:
            row += ["" if v is None else v for v in _agent_values(n)]
        nodes.append(row)
    why = reasons(trace)  # spec-verbanden V5
    edges = []
    for e in trace.edges:
        reason = why.get((e.source, e.target))
        because = [reason.basis, " | ".join(reason.on)] if reason else ["", ""]
        edges.append([e.source, e.target, e.type.value, *because])
    tables = {
        "meta.csv": _csv(["key", "value"], meta_rows(trace, include_raw=include_raw)),
        "nodes.csv": _csv(node_cols, nodes),
        "edges.csv": _csv(["source", "target", "type", "basis", "shared"], edges),
    }
    if (figures := trace_figures(trace)) and figures.answer:  # spec-fase4 J1
        rows = [[f.value, f.origin, f.node_id or ""] for f in figures.answer]
        tables["figures.csv"] = _csv(["figure", "origin", "step"], rows)
    if trace.internals is not None and trace.internals.step_influence:  # spec-fase2 G8
        rows = [
            [step, s.step, s.share]
            for step, shares in trace.internals.step_influence.items()
            for s in shares
        ]
        tables["step_influence.csv"] = _csv(["step", "influenced_by", "share"], rows)
    if trace.internals is not None and trace.internals.step_effects:  # spec-fase6 L2
        from mapme.internals.step_influence import effect_of

        rows = [
            [step, left_out, e.probability, p, effect_of(e.probability, p)]
            for step, e in trace.internals.step_effects.items()
            for left_out, p in e.without.items()
        ]
        cols = ["step", "left_out", "probability", "probability_without", "effect"]
        tables["step_effects.csv"] = _csv(cols, rows)
    return tables


def to_graphml(trace: Trace, *, include_raw: bool = False) -> str:
    ET.register_namespace("", GRAPHML_NS)
    root = ET.Element(f"{{{GRAPHML_NS}}}graphml")
    keys = [("graph", k, "string") for k, _ in meta_rows(trace, include_raw=include_raw)]
    keys += [("graph", "prompt", "string"), ("graph", "answer", "string")]
    node_keys = [
        ("type", "string"),
        ("summary", "string"),
        ("summary_source", "string"),
        ("span_start", "int"),
        ("span_end", "int"),
        ("tokens", "int"),
        ("annotations", "string"),
    ] + ([("raw_text", "string")] if include_raw else [])
    if trace.is_agent_run:
        node_keys += zip(_AGENT_COLUMNS, ("int", "string", "string", "boolean"), strict=True)
    keys += [("node", k, t) for k, t in node_keys] + [
        ("edge", k, "string") for k in ("type", "basis", "shared")
    ]
    for domain, name, typ in keys:
        ET.SubElement(
            root,
            f"{{{GRAPHML_NS}}}key",
            {"id": f"{domain[0]}_{name}", "for": domain, "attr.name": name, "attr.type": typ},
        )
    graph = ET.SubElement(
        root, f"{{{GRAPHML_NS}}}graph", {"id": "trace", "edgedefault": "directed"}
    )
    for k, v in meta_rows(trace, include_raw=include_raw) + [
        ("prompt", trace.prompt),
        ("answer", trace.answer),
    ]:
        _data(graph, f"g_{k}", v)
    for n in trace.nodes:
        el = ET.SubElement(graph, f"{{{GRAPHML_NS}}}node", {"id": n.id})
        start, end = _span(n.span, include_raw)
        values = {
            "type": n.type.value,
            "summary": n.summary,
            "summary_source": n.summary_source,
            "span_start": start,
            "span_end": end,
            "tokens": n.tokens,
            "annotations": json.dumps([a.model_dump() for a in n.annotations], ensure_ascii=False),
        }
        if include_raw:
            values["raw_text"] = trace.raw_text(n.id)
        if trace.is_agent_run:
            values |= zip(_AGENT_COLUMNS, _agent_values(n), strict=True)
        for k, v in values.items():
            if v is not None:
                _data(el, f"n_{k}", v)
    why = reasons(trace)
    for i, e in enumerate(trace.edges):
        el = ET.SubElement(
            graph,
            f"{{{GRAPHML_NS}}}edge",
            {"id": f"e{i + 1}", "source": e.source, "target": e.target},
        )
        _data(el, "e_type", e.type.value)
        if reason := why.get((e.source, e.target)):
            _data(el, "e_basis", reason.basis)
            if reason.on:
                _data(el, "e_shared", " | ".join(reason.on))
    ET.indent(root)
    return xml_text(root)


def to_csv_zip(trace: Trace, *, include_raw: bool = False) -> bytes:
    """CSV tables as one .zip, with a UTF-8 BOM per file so Excel shows accents correctly."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in to_csv(trace, include_raw=include_raw).items():
            zf.writestr(name, "\ufeff" + content)
    return buf.getvalue()


def export(trace: Trace, fmt: Format, path: str | Path, *, include_raw: bool = False) -> Path:
    """Write an export to ``path``. CSV is written as a .zip with meta/nodes/edges tables."""
    path = Path(path)
    if fmt == "analysis":
        path.write_text(to_analysis(trace, include_raw=include_raw), encoding="utf-8")
    elif fmt == "json":
        path.write_text(to_json(trace, include_raw=include_raw), encoding="utf-8")
    elif fmt == "graphml":
        path.write_text(to_graphml(trace, include_raw=include_raw), encoding="utf-8")
    elif fmt == "csv":
        path.write_bytes(to_csv_zip(trace, include_raw=include_raw))
    elif fmt == "markdown":
        from mapme.report import to_markdown

        path.write_text(to_markdown(trace, include_raw=include_raw), encoding="utf-8")
    elif fmt == "pdf":
        from mapme.report import to_pdf

        path.write_bytes(to_pdf(trace, include_raw=include_raw))
    else:
        raise ValueError(f"unknown format: {fmt}")
    return path


def _span(span: tuple[int, int], include_raw: bool) -> tuple[int, int]:
    return span if include_raw else (0, 0)


def xml_text(root: ET.Element) -> str:
    """XML as text. Control characters are not allowed in XML, so they become U+FFFD."""
    return _NOT_XML.sub("\ufffd", ET.tostring(root, encoding="unicode", xml_declaration=True))


def _safe_cell(value: object) -> object:
    """Neutralise spreadsheet formula injection in text cells (OWASP CSV injection)."""
    if isinstance(value, str) and value.startswith(_FORMULA_START):
        return "'" + value
    return value


def _csv(header: list[str], rows: list) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(header)
    writer.writerows([[_safe_cell(c) for c in row] for row in rows])
    return buf.getvalue()


def _data(parent: ET.Element, key: str, value: object) -> None:
    ET.SubElement(parent, f"{{{GRAPHML_NS}}}data", {"key": key}).text = str(value)
