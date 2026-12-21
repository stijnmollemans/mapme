"""Feature labels from Neuronpedia, only after explicit consent (spec-fase2 G7, M4).

Only the Neuronpedia model id, the transcoder source (which encodes the layer) and the
feature index leave the computer: never the prompt, tokens or reasoning text.
Endpoint: ``GET https://www.neuronpedia.org/api/feature/{model}/{source}/{index}``.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable

from mapme.internals import registry
from mapme.internals.graph import AttributionGraph
from mapme.net import Transport

API = "https://www.neuronpedia.org/api/feature"
MAX_LABELS = 50
_SAFE = re.compile(r"^[A-Za-z0-9._-]+$")


class LabelsUnavailableError(LookupError):
    """No Neuronpedia mapping is known for this model."""


def feature_refs(graph: AttributionGraph, limit: int = MAX_LABELS) -> list[tuple[str, int]]:
    """(layer, feature index) of the strongest transcoder features, without duplicates."""
    strength: dict[str, float] = {}
    for link in graph.links:
        for end in (link.source, link.target):
            strength[end] = strength.get(end, 0.0) + abs(link.weight)
    feats = [n for n in graph.nodes if n.feature_type == "cross layer transcoder"]
    feats.sort(key=lambda n: strength.get(n.node_id, 0.0), reverse=True)
    seen: list[tuple[str, int]] = []
    for n in feats:
        ref = (n.layer, int(n.node_id.split("_")[1]))
        if ref not in seen:
            seen.append(ref)
        if len(seen) == limit:
            break
    return seen


def url_for(model: registry.SupportedModel, layer: str, index: int) -> str:
    if model.neuronpedia is None:
        raise LabelsUnavailableError(f"geen Neuronpedia-labels bekend voor {model.label}")
    np_model, source = model.neuronpedia
    source = source.format(layer=layer)
    for part in (np_model, source):
        if not _SAFE.match(part):
            raise ValueError(f"unsafe path part: {part!r}")
    return f"{API}/{np_model}/{source}/{int(index)}"


def _description(data: object) -> str:
    if isinstance(data, dict):
        for exp in data.get("explanations") or []:
            if isinstance(exp, dict) and isinstance(exp.get("description"), str):
                return exp["description"].strip()[:200]
    return ""


def fetch_labels(
    model: registry.SupportedModel,
    refs: Iterable[tuple[str, int]],
    transport: Transport,
    timeout: float = 10.0,
) -> dict[str, str]:
    """Labels keyed ``"{layer}_{index}"``; features without a label are left out."""
    labels: dict[str, str] = {}
    for layer, index in refs:
        url = url_for(model, layer, index)
        try:
            body = b"".join(transport("GET", url, None, {"Accept": "application/json"}, timeout))
            text = _description(json.loads(body))
        except (OSError, ValueError):
            continue
        if text:
            labels[f"{layer}_{index}"] = text
    return labels


def apply_labels(graph: AttributionGraph, labels: dict[str, str]) -> AttributionGraph:
    """Copy of ``graph`` with ``clerp`` set on labelled feature nodes."""
    nodes = []
    for n in graph.nodes:
        key = f"{n.layer}_{n.node_id.split('_')[1]}"
        if n.feature_type == "cross layer transcoder" and key in labels:
            n = n.model_copy(update={"clerp": labels[key]})
        nodes.append(n)
    return graph.model_copy(update={"nodes": nodes})
