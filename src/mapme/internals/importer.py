"""Import of circuit-tracer graph files (spec-fase2 G1, M3).

Only JSON is accepted. Pickle and torch ``.pt``/``.pth`` files can run code when loaded,
so they are recognised by name and by content and refused before any parsing.
"""

from __future__ import annotations

import json
import re
from pathlib import PurePath

from pydantic import ValidationError

from mapme.internals.graph import AttributionGraph

MAX_IMPORT_CHARS = 50_000_000
REFUSED_SUFFIXES = {".pt", ".pth", ".pkl", ".pickle", ".bin", ".ckpt", ".npy", ".npz"}
# Pickle protocol 2+ starts with 0x80; torch.save writes a zip ("PK"); numpy "\x93NUMPY".
_BINARY_MAGIC = ("\x80", "PK\x03\x04", "\x93NUMPY")
_LOGIT_TOKEN = re.compile(r'^Output "(?P<token>.*)" \(p=')


class GraphImportError(ValueError):
    """The file is not an acceptable attribution graph."""


def parse_graph(text: str, filename: str | None = None) -> AttributionGraph:
    """Validate a circuit-tracer JSON graph. Never unpickles anything (M3)."""
    if filename:
        suffix = PurePath(filename).suffix.lower()
        if suffix in REFUSED_SUFFIXES:
            raise GraphImportError(
                f"{suffix}-bestanden worden geweigerd: ze kunnen code uitvoeren bij het laden. "
                "Exporteer de graaf als JSON (create_graph_files)."
            )
        if suffix not in {"", ".json"}:
            raise GraphImportError("alleen JSON-bestanden worden aanvaard")
    if len(text) > MAX_IMPORT_CHARS:
        raise GraphImportError("bestand is te groot")
    stripped = text.lstrip("\ufeff \t\r\n")
    if stripped.startswith(_BINARY_MAGIC):
        raise GraphImportError("binair bestand (pickle/torch) geweigerd; alleen JSON")
    if not stripped.startswith("{"):
        raise GraphImportError("geen JSON-object")
    try:
        data = json.loads(stripped)
    except json.JSONDecodeError as e:
        raise GraphImportError(f"ongeldige JSON: {e.msg} (regel {e.lineno})") from None
    except RecursionError:
        raise GraphImportError("JSON is te diep genest") from None
    try:
        return AttributionGraph.model_validate(data)
    except ValidationError as e:
        first = e.errors()[0]
        where = ".".join(str(p) for p in first["loc"])
        raise GraphImportError(
            f"geen geldige circuit-tracer-graaf: {where}: {first['msg']}"
        ) from None


def target_of(graph: AttributionGraph) -> dict[str, object]:
    """The explained output: the target logit, else the most probable logit."""
    logits = [n for n in graph.nodes if n.feature_type == "logit"]
    if not logits:
        return {"token": "", "position": 0}
    node = next((n for n in logits if n.is_target_logit), max(logits, key=lambda n: n.token_prob))
    m = _LOGIT_TOKEN.match(node.clerp)
    return {"token": m["token"] if m else "", "position": node.ctx_idx}


def unexplained_share(graph: AttributionGraph) -> float | None:
    """Share of absolute edge weight that leaves error nodes (M5).

    Error nodes stand for what the transcoders do not reconstruct, so this approximates
    how much of the graph the replacement model leaves unexplained.
    """
    errors = {n.node_id for n in graph.nodes if n.feature_type == "mlp reconstruction error"}
    total = sum(abs(link.weight) for link in graph.links)
    if total == 0:
        return None
    return sum(abs(link.weight) for link in graph.links if link.source in errors) / total
