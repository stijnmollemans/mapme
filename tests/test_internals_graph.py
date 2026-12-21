"""Spec-fase2 G1, M3, N3 and §5: attribution graph model and mapme.trace/2."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from mapme import Node, NodeType, Trace, TraceMeta
from mapme.internals import AttributionGraph
from mapme.trace import SCHEMA_ID, SCHEMA_ID_V2, InternalGraph, Internals

FIXTURES = Path(__file__).parent / "fixtures" / "internals"
GRAPHS = sorted(FIXTURES.glob("*.json"))
THINKING = "Belgie, hoofdstad. Dat is Brussel."


def load(name: str) -> AttributionGraph:
    return AttributionGraph.from_json((FIXTURES / name).read_text(encoding="utf-8"))


def trace_with(internals: Internals | None) -> Trace:
    return Trace(
        meta=TraceMeta(model="qwen3:0.6b", adapter="ollama"),
        prompt="Wat is de hoofdstad van België?",
        thinking=THINKING,
        answer="Brussel",
        nodes=[
            Node(id="n1", type=NodeType.REPHRASE, span=(0, 18), summary="Vraag"),
            Node(id="n2", type=NodeType.CONCLUSION, span=(19, len(THINKING)), summary="Brussel"),
        ],
        internals=internals,
    )


def internals_for(graph: AttributionGraph) -> Internals:
    return Internals(
        graphs=[
            InternalGraph(
                target={"token": " Brussel", "position": 5, "step_id": "n2"},
                unexplained=0.2,
                graph=graph,
            )
        ],
        step_influence={"n2": [{"step": "n1", "share": 0.7}]},
    )


def test_at_least_two_fixtures():
    assert len(GRAPHS) >= 2


@pytest.mark.parametrize("path", GRAPHS, ids=lambda p: p.name)
def test_fixture_round_trips_unchanged(path: Path):
    raw = json.loads(path.read_text(encoding="utf-8"))
    graph = AttributionGraph.model_validate(raw)
    assert graph.to_dict() == raw


@pytest.mark.parametrize("path", GRAPHS, ids=lambda p: p.name)
def test_layers_run_from_embeddings_to_logits(path: Path):
    graph = AttributionGraph.model_validate_json(path.read_text(encoding="utf-8"))
    layers = graph.layers()
    assert layers[0] == "E"
    logit_layer = {n.layer for n in graph.nodes if n.feature_type == "logit"}
    assert layers[-1] in logit_layer
    assert sum(n.is_target_logit for n in graph.nodes) == 1


def test_unknown_fields_are_kept_for_newer_versions():
    raw = json.loads((FIXTURES / "qwen3_capital.json").read_text(encoding="utf-8"))
    raw["metadata"]["future_field"] = "x"
    assert AttributionGraph.model_validate(raw).to_dict()["metadata"]["future_field"] == "x"


@pytest.mark.parametrize(
    "mutate, message",
    [
        (lambda g: g["links"].append({**g["links"][0], "source": "nope"}), "unknown node"),
        (lambda g: g["nodes"].append(dict(g["nodes"][0])), "duplicate node_id"),
        (lambda g: g["nodes"][0].update(ctx_idx=99), "ctx_idx"),
        (lambda g: g["nodes"][0].update(feature_type="pickle"), "feature_type"),
        (lambda g: g["metadata"].update(schema_version=2), "schema_version"),
        (lambda g: g.pop("nodes"), "nodes"),
    ],
)
def test_invalid_graphs_are_rejected(mutate, message):
    raw = json.loads((FIXTURES / "qwen3_capital.json").read_text(encoding="utf-8"))
    mutate(raw)
    with pytest.raises(ValidationError, match=message):
        AttributionGraph.model_validate(raw)


def test_non_json_is_rejected():
    with pytest.raises(ValidationError):
        AttributionGraph.from_json(b"\x80\x04\x95 pickle bytes")


def test_v1_trace_stays_v1():
    t = trace_with(None)
    assert t.schema_ == SCHEMA_ID
    data = json.loads(t.to_json(include_raw=True))
    assert data["schema"] == SCHEMA_ID
    assert "internals" not in data


def test_trace_with_internals_is_v2_and_round_trips():
    t = trace_with(internals_for(load("qwen3_capital.json")))
    assert t.schema_ == SCHEMA_ID_V2
    again = Trace.from_json(t.to_json(include_raw=True))
    assert again == t
    assert again.schema_ == SCHEMA_ID_V2


def test_v1_file_still_loads():
    t = Trace.from_json(trace_with(None).to_json(include_raw=True))
    assert t.internals is None


def test_default_export_leaves_token_text_out():
    t = trace_with(internals_for(load("qwen3_capital.json")))
    data = json.loads(t.to_json())
    g = data["internals"]["graphs"][0]
    assert g["target"]["token"] == ""
    assert g["graph"]["metadata"]["prompt"] == ""
    assert set(g["graph"]["metadata"]["prompt_tokens"]) == {""}
    assert all(n["clerp"] == "" for n in g["graph"]["nodes"] if n["feature_type"] == "logit")
    assert "Brussel" not in json.dumps(data["internals"])
    # structure and weights survive, and the export is still a valid trace
    assert len(g["graph"]["links"]) == len(t.internals.graphs[0].graph.links)
    Trace.from_json(json.dumps(data))


def test_internals_must_reference_known_steps():
    bad = internals_for(load("qwen3_capital.json"))
    bad.step_influence = {"n9": []}
    with pytest.raises(ValidationError, match="unknown step"):
        trace_with(bad)


def test_unexplained_is_a_share():
    with pytest.raises(ValidationError):
        InternalGraph(
            target={"token": "x", "position": 0}, unexplained=1.5, graph=load("gptoss_vat.json")
        )
