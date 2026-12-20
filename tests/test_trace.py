import json

import pytest
from pydantic import ValidationError

from mapme import Edge, EdgeType, Node, NodeType, Trace, TraceMeta
from mapme.trace import DISCLAIMER, SCHEMA_ID, json_schema

THINKING = "The user asks 2+2. Assume decimal. 2+2=4. Wait, check: yes 4."


def make_trace() -> Trace:
    return Trace(
        meta=TraceMeta(model="qwen3:8b", adapter="ollama", params={"think": True}),
        prompt="What is 2+2?",
        thinking=THINKING,
        answer="4",
        nodes=[
            Node(id="n1", type=NodeType.ASSUMPTION, span=(19, 33), summary="Assume decimal"),
            Node(id="n2", type=NodeType.DERIVATION, span=(35, 40), summary="2+2=4"),
            Node(id="n3", type=NodeType.CHECK, span=(42, len(THINKING)), summary="Verify result"),
        ],
        edges=[
            Edge(source="n1", target="n2", type=EdgeType.FOLLOWS_FROM),
            Edge(source="n2", target="n3", type=EdgeType.FOLLOWS_FROM),
        ],
    )


def test_defaults_include_schema_and_disclaimer():
    t = make_trace()
    assert t.schema_ == SCHEMA_ID
    assert t.meta.disclaimer == DISCLAIMER
    assert t.meta.remote is False


def test_round_trip_with_raw_is_lossless():
    t = make_trace()
    again = Trace.from_json(t.to_json(include_raw=True))
    assert again == t


def test_default_export_excludes_raw_reasoning():
    data = json.loads(make_trace().to_json())
    assert data["thinking"] == ""
    assert all(n["span"] == [0, 0] for n in data["nodes"])
    assert data["meta"]["params"]["raw_reasoning_excluded"] is True
    assert [n["summary"] for n in data["nodes"]] == ["Assume decimal", "2+2=4", "Verify result"]
    Trace.from_json(json.dumps(data))  # still valid


def test_raw_text_uses_span():
    assert make_trace().raw_text("n2") == "2+2=4"


def test_rejects_edge_to_unknown_node():
    t = make_trace()
    with pytest.raises(ValidationError, match="unknown node"):
        Trace.model_validate(
            {
                **t.model_dump(by_alias=True),
                "edges": [{"source": "n1", "target": "nX", "type": "follows_from"}],
            }
        )


def test_rejects_duplicate_ids_and_bad_spans():
    t = make_trace().model_dump(by_alias=True)
    dup = {**t, "nodes": [t["nodes"][0], t["nodes"][0]], "edges": []}
    with pytest.raises(ValidationError, match="duplicate"):
        Trace.model_validate(dup)
    with pytest.raises(ValidationError, match="invalid span"):
        Node(id="x", type=NodeType.CHECK, span=(5, 2), summary="")
    too_long = {**t, "nodes": [{**t["nodes"][0], "span": (0, 999)}], "edges": []}
    with pytest.raises(ValidationError, match="exceeds"):
        Trace.model_validate(too_long)


def test_rejects_unknown_fields():
    with pytest.raises(ValidationError):
        Trace.model_validate({**make_trace().model_dump(by_alias=True), "extra": 1})


def test_json_schema_exposes_schema_field():
    assert "schema" in json_schema()["properties"]
