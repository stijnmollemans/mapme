"""Trace data model: schemas ``mapme.trace/1`` (spec §6), ``/2`` (spec-fase2 §5), ``/3`` (fase 5)
``/4`` (fase 6), ``/5`` (agent runs) and ``/6`` (check by a model).

``mapme.trace/2`` is ``mapme.trace/1`` plus an optional ``internals`` object. A trace
without internals is still written as ``mapme.trace/1``, so v1 files stay unchanged.
``mapme.trace/3`` adds an optional ``review`` and is only written when there is one.
``mapme.trace/4`` adds ``internals.step_effects``, also only when filled.
``mapme.trace/5`` adds ``turn``, ``role`` and ``tool`` per step, only for an agent run.
``mapme.trace/6`` adds ``check``: what a local model said about the steps, only when there is one.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PrivateAttr,
    SerializerFunctionWrapHandler,
    model_serializer,
    model_validator,
)

from mapme.internals.graph import AttributionGraph

SCHEMA_ID = "mapme.trace/1"
SCHEMA_ID_V2 = "mapme.trace/2"
SCHEMA_ID_V3 = "mapme.trace/3"
SCHEMA_ID_V4 = "mapme.trace/4"
SCHEMA_ID_V5 = "mapme.trace/5"
SCHEMA_ID_V6 = "mapme.trace/6"

DISCLAIMER = (
    "De redeneertekst is uitvoer van het model en geen bewezen verklaring van het interne "
    "proces. / The reasoning text is model output, not a proven account of the model's "
    "internal process."
)

INTERNALS_DISCLAIMER = (
    "Deze graaf beschrijft een vervangend model (transcoders) dat het echte model benadert, "
    "niet het model zelf. / This graph describes a replacement model that approximates the "
    "real model."
)


class NodeType(StrEnum):
    REPHRASE = "rephrase"
    ASSUMPTION = "assumption"
    DERIVATION = "derivation"
    CHECK = "check"
    CORRECTION = "correction"
    TANGENT = "tangent"
    CONCLUSION = "conclusion"
    # Only in agent runs (docs/sdlc/spec-agents.md A3)
    MESSAGE = "message"
    TOOL_CALL = "tool_call"
    TOOL_RESULT = "tool_result"


AGENT_TYPES = frozenset({NodeType.MESSAGE, NodeType.TOOL_CALL, NodeType.TOOL_RESULT})


class EdgeType(StrEnum):
    FOLLOWS_FROM = "follows_from"
    CORRECTS = "corrects"
    REJECTS = "rejects"
    ALTERNATIVE_TO = "alternative_to"
    REFERS_TO = "refers_to"
    RESULT_OF = "result_of"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Annotation(_Strict):
    text: str = ""
    label: Literal["error", "crucial", "doubtful"] | None = None


class ToolUse(_Strict):
    """The tool of a call or a result in an agent run."""

    name: str
    error: bool = Field(False, description="True if the result says that the tool failed")


class Node(_Strict):
    id: str
    type: NodeType
    span: tuple[int, int] = Field(description="Character offsets [start, end) in Trace.thinking")
    summary: str
    summary_source: Literal["heuristic", "model"] = "heuristic"
    tokens: int | None = None
    annotations: list[Annotation] = Field(default_factory=list)
    turn: int | None = Field(None, ge=1, description="Agent run: turn of the model, from 1")
    role: Literal["user", "system", "assistant"] | None = Field(
        None, description="Who wrote a step of type message"
    )
    tool: ToolUse | None = None

    @property
    def is_reasoning(self) -> bool:
        """Prose by the model: not a tool, and not a message of the user or the system."""
        return self.tool is None and self.role in (None, "assistant")

    @model_serializer(mode="wrap")
    def _leave_out_agent_fields(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        """Older versions refuse unknown fields, so empty ones are not written."""
        data = handler(self)
        for name in ("turn", "role", "tool"):
            if data.get(name) is None:
                data.pop(name, None)
        return data

    @model_validator(mode="after")
    def _span_ordered(self) -> Node:
        start, end = self.span
        if start < 0 or end < start:
            raise ValueError(f"invalid span {self.span} for node {self.id}")
        return self


class Edge(_Strict):
    source: str
    target: str
    type: EdgeType


class TraceMeta(_Strict):
    model: str
    adapter: str
    params: dict[str, Any] = Field(default_factory=dict)
    created: datetime = Field(default_factory=lambda: datetime.now(UTC))
    disclaimer: str = DISCLAIMER
    remote: bool = Field(False, description="True if inference ran on a non-local server (N1)")


class AttributionTarget(_Strict):
    """What a graph explains (G3): a token at a context position, optionally of a step."""

    token: str
    position: int = Field(ge=0)
    step_id: str | None = Field(None, description="Reasoning step the explained token belongs to")


class StepEffect(_Strict):
    """Probability of the explained token, with every step and without each one (fase 6 L2).

    The token itself is raw reasoning text, so it is not stored here (N3).
    """

    probability: float = Field(ge=0, le=1)
    without: dict[str, float] = Field(description="Probability when the step with this id is out")


class InternalGraph(_Strict):
    target: AttributionTarget
    unexplained: float | None = Field(
        None, ge=0, le=1, description="Share of influence on error nodes (M5)"
    )
    graph: AttributionGraph
    _effect: StepEffect | None = PrivateAttr(None)  # result of the same run, stored per step

    @property
    def effect(self) -> StepEffect | None:
        return self._effect

    def set_effect(self, effect: StepEffect | None) -> None:
        self._effect = effect


PROMPT_STEP = "prompt"  # pseudo-step for the question in step influence (G5)


class StepShare(_Strict):
    step: str
    share: float = Field(ge=0, le=1)


class Internals(_Strict):
    graphs: list[InternalGraph] = Field(default_factory=list)
    step_influence: dict[str, list[StepShare]] = Field(
        default_factory=dict, description="Per step id: internal influence of earlier steps (G5)"
    )
    step_effects: dict[str, StepEffect] = Field(
        default_factory=dict,
        description="Per step id: what leaving out each earlier step does (fase 6 L2)",
    )

    @model_serializer(mode="wrap")
    def _leave_out_empty_effects(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        """Older versions refuse unknown fields, so an empty one is not written."""
        data = handler(self)
        if not data.get("step_effects"):
            data.pop("step_effects", None)
        return data


class Review(_Strict):
    """A person's judgement of the whole analysis (spec-fase5 K1). Not a signature."""

    verdict: Literal["approved", "rejected"]
    reviewer: str = Field(min_length=1, max_length=120)
    remark: str = Field("", max_length=2000)
    date: datetime = Field(default_factory=lambda: datetime.now(UTC))
    outdated: bool = Field(False, description="True if a step was changed after the review (K3)")


class ModelCheck(_Strict):
    """Opinion of a local model on the reasoning (spec-fouten E10). It can be wrong."""

    model: str = Field(max_length=200)
    step: str | None = Field(None, description="First wrong step; null: the model found none")
    kind: Literal["calculation", "logic", "fact", "code", "other"] | None = None
    reason: str = Field("", max_length=200, description="Written by the model")
    date: datetime = Field(default_factory=lambda: datetime.now(UTC))


class Trace(_Strict):
    schema_: Literal[
        "mapme.trace/1",
        "mapme.trace/2",
        "mapme.trace/3",
        "mapme.trace/4",
        "mapme.trace/5",
        "mapme.trace/6",
    ] = Field(SCHEMA_ID, alias="schema")
    meta: TraceMeta
    prompt: str
    thinking: str
    answer: str
    nodes: list[Node] = Field(default_factory=list)
    edges: list[Edge] = Field(default_factory=list)
    internals: Internals | None = None
    review: Review | None = None
    check: ModelCheck | None = None

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    @model_validator(mode="after")
    def _check_graph(self) -> Trace:
        ids = [n.id for n in self.nodes]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate node ids")
        known = set(ids)
        for e in self.edges:
            if e.source not in known or e.target not in known:
                raise ValueError(f"edge {e.source}->{e.target} references unknown node")
        limit = len(self.thinking)
        for n in self.nodes:
            if n.span[1] > limit:
                raise ValueError(f"span of node {n.id} exceeds thinking length {limit}")
        if self.check is not None and self.check.step not in {None, *known}:
            raise ValueError(f"check references unknown step {self.check.step}")
        if self.internals is not None:
            self._check_internals(known)
        self.update_schema()
        return self

    def update_schema(self) -> None:
        """The oldest schema that holds everything in this trace, so older versions can read it."""
        if self.check is not None:
            self.schema_ = SCHEMA_ID_V6
        elif self.is_agent_run:
            self.schema_ = SCHEMA_ID_V5
        elif self.internals is not None and self.internals.step_effects:
            self.schema_ = SCHEMA_ID_V4
        elif self.review is not None:
            self.schema_ = SCHEMA_ID_V3
        else:
            self.schema_ = SCHEMA_ID if self.internals is None else SCHEMA_ID_V2

    @property
    def is_agent_run(self) -> bool:
        return any(n.turn is not None for n in self.nodes)

    def steps_changed(self) -> None:
        """K3: a review counts for what was reviewed; a later change must stay visible."""
        if self.review is not None:
            self.review.outdated = True

    def _check_internals(self, known: set[str]) -> None:
        assert self.internals is not None
        for g in self.internals.graphs:
            if g.target.step_id is not None and g.target.step_id not in known:
                raise ValueError(f"graph target references unknown step {g.target.step_id}")
        for step, shares in self.internals.step_influence.items():
            for s in [step, *(x.step for x in shares if x.step != PROMPT_STEP)]:
                if s not in known:
                    raise ValueError(f"step influence references unknown step {s}")
        for step, effect in self.internals.step_effects.items():
            for s in (step, *effect.without):
                if s not in known:
                    raise ValueError(f"step effect references unknown step {s}")

    def raw_text(self, node_id: str) -> str:
        """Return the raw reasoning text of a node. Callers must gate this behind opt-in (N3)."""
        node = next(n for n in self.nodes if n.id == node_id)
        return self.thinking[node.span[0] : node.span[1]]

    def to_json(self, *, include_raw: bool = False) -> str:
        """Serialise to JSON. Raw reasoning is left out unless explicitly requested (N3)."""
        data = self.model_dump(mode="json", by_alias=True)
        if not include_raw:
            data["thinking"] = ""
            data["nodes"] = [{**n, "span": [0, 0]} for n in data["nodes"]]
            data["meta"]["params"] = {**data["meta"]["params"], "raw_reasoning_excluded": True}
            if self.internals is not None:
                data["internals"]["graphs"] = [
                    {
                        **g.model_dump(mode="json"),
                        "target": {**g.target.model_dump(mode="json"), "token": ""},
                        "graph": g.graph.redacted().to_dict(),
                    }
                    for g in self.internals.graphs
                ]
        if self.internals is None:
            data.pop("internals", None)
        if self.review is None:
            data.pop("review", None)
        if self.check is None:
            data.pop("check", None)
        return json.dumps(data, ensure_ascii=False, indent=2)

    @classmethod
    def from_json(cls, text: str) -> Trace:
        return cls.model_validate_json(text)


def json_schema() -> dict[str, Any]:
    return Trace.model_json_schema(by_alias=True)
