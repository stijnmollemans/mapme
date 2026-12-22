"""Attribution graph in the circuit-tracer JSON format (spec-fase2 G1, M3).

Mirrors ``circuit_tracer.frontend.graph_models`` (circuit-tracer 0.5.5, MIT) so that a
graph produced by ``create_graph_files`` loads here and is written back unchanged
(G8: herlaadbaar). Validation is our own: circuit-tracer itself is not imported.
Only JSON is accepted; pickle/``.pt`` files are never loaded (M3).
"""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

# Upper bounds against oversized or hostile imports (N8). A pruned graph from
# circuit-tracer is typically a few hundred to a few thousand nodes.
MAX_NODES = 50_000
MAX_LINKS = 500_000

FeatureType = Literal[
    "cross layer transcoder",
    "mlp reconstruction error",
    "embedding",
    "logit",
]


class _Open(BaseModel):
    """Unknown fields from newer circuit-tracer versions are kept, so export round-trips."""

    model_config = ConfigDict(extra="allow", allow_inf_nan=False)


class GraphMetadata(_Open):
    slug: str
    scan: str
    transcoder_list: list[str] = Field(default_factory=list)
    prompt_tokens: list[str]
    prompt: str
    node_threshold: float | None = None
    schema_version: Literal[1] | None = 1


class QParams(_Open):
    pinnedIds: list[str] = Field(default_factory=list)  # noqa: N815 (circuit-tracer name)
    supernodes: list[list[str]] = Field(default_factory=list)
    linkType: str = "both"  # noqa: N815
    clickedId: str = ""  # noqa: N815
    sg_pos: str = ""


class GraphNode(_Open):
    node_id: str
    feature: int
    layer: str
    ctx_idx: int = Field(ge=0)
    feature_type: FeatureType
    token_prob: float = 0.0
    is_target_logit: bool = False
    run_idx: int = 0
    reverse_ctx_idx: int = 0
    jsNodeId: str  # noqa: N815
    clerp: str = ""
    influence: float | None = None
    activation: float | None = None

    @property
    def index(self) -> int:
        """Feature index within its layer: ids are ``{layer}_{index}_{position}``."""
        parts = self.node_id.split("_")
        return int(parts[1]) if len(parts) > 1 and parts[1].isdecimal() else self.feature


class GraphLink(_Open):
    source: str
    target: str
    weight: float


class AttributionGraph(_Open):
    metadata: GraphMetadata
    qParams: QParams = Field(default_factory=QParams)  # noqa: N815
    nodes: list[GraphNode] = Field(max_length=MAX_NODES)
    links: list[GraphLink] = Field(max_length=MAX_LINKS)

    @model_validator(mode="after")
    def _check(self) -> AttributionGraph:
        ids = [n.node_id for n in self.nodes]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate node_id in attribution graph")
        known = set(ids)
        for link in self.links:
            if link.source not in known or link.target not in known:
                raise ValueError(f"link {link.source}->{link.target} references unknown node")
        n_tokens = len(self.metadata.prompt_tokens)
        for n in self.nodes:
            if n.layer != "E" and not re.fullmatch(r"-?\d{1,6}", n.layer, re.ASCII):
                raise ValueError(f"node {n.node_id} has an unknown layer")
            if n_tokens and n.ctx_idx >= n_tokens:
                raise ValueError(f"node {n.node_id} has ctx_idx beyond the prompt tokens")
        return self

    @classmethod
    def from_json(cls, text: str | bytes) -> AttributionGraph:
        return cls.model_validate_json(text)

    def to_dict(self) -> dict[str, Any]:
        """Circuit-tracer compatible dict (field names as circuit-tracer writes them)."""
        return self.model_dump(mode="json")

    def layers(self) -> list[str]:
        """Layers bottom-up: embeddings ("E"), transcoder layers, then the logit layer."""

        def key(layer: str) -> tuple[int, int]:
            return (-1, 0) if layer == "E" else (0, int(layer))

        return sorted({n.layer for n in self.nodes}, key=key)

    def redacted(self) -> AttributionGraph:
        """Copy without anything that shows the text: prompt, tokens, labels and token ids.

        The context of an attribution can contain raw reasoning text (N3), so a default
        export leaves all token text out. Structure and weights are kept. Token ids (in the
        node ids of tokens and logits) turn back into text with the public tokenizer, so those
        nodes are renumbered. Unknown fields are dropped, because they could hold anything.
        """
        taken = {n.node_id for n in self.nodes}
        renamed: dict[str, str] = {}
        nodes = []
        for i, n in enumerate(self.nodes):
            values = _known(n)
            if n.feature_type in ("embedding", "logit"):
                number = i
                while (new := f"{n.layer}_{number}_{n.ctx_idx}") in taken:
                    number += len(self.nodes)
                taken.add(new)
                renamed[n.node_id] = new
                values |= {"node_id": new, "jsNodeId": new, "feature": 0, "clerp": ""}
            nodes.append(GraphNode.model_construct(**values))
        links = [
            GraphLink.model_construct(
                source=renamed.get(x.source, x.source),
                target=renamed.get(x.target, x.target),
                weight=x.weight,
            )
            for x in self.links
        ]
        tokens = [""] * len(self.metadata.prompt_tokens)
        meta = _known(self.metadata) | {"prompt": "", "prompt_tokens": tokens}
        return AttributionGraph.model_construct(
            metadata=GraphMetadata.model_construct(**meta),
            qParams=QParams(),
            nodes=nodes,
            links=links,
        )


def _known(item: BaseModel) -> dict[str, Any]:
    return {name: getattr(item, name) for name in type(item).model_fields}
