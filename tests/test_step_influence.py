"""Spec-fase2 G5, G6, G8: step influence and the text-versus-internal comparison."""

import csv
import io
import json
import os
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mapme import Edge, EdgeType, Node, NodeType, Trace, TraceMeta
from mapme.export import to_csv
from mapme.internals import attribute as attribution
from mapme.internals import registry, step_influence
from mapme.internals.graph import AttributionGraph
from mapme.server import TraceStore, create_app
from mapme.trace import PROMPT_STEP, Internals, StepShare

PROMPT = "Btw op frisdrank?"
THINKING = "Frisdrank is voeding. Maar suiker telt mee. Dus 21%."
FIXTURE = Path(__file__).parent / "fixtures" / "internals" / "qwen3_capital.json"


def make_trace() -> Trace:
    return Trace(
        meta=TraceMeta(model="qwen3:0.6b", adapter="ollama"),
        prompt=PROMPT,
        thinking=THINKING,
        answer="21%",
        nodes=[
            Node(id="n1", type=NodeType.ASSUMPTION, span=(0, 21), summary="voeding"),
            Node(id="n2", type=NodeType.CORRECTION, span=(22, 43), summary="suiker"),
            Node(id="n3", type=NodeType.CONCLUSION, span=(44, len(THINKING)), summary="21%"),
        ],
        edges=[Edge(source="n3", target="n2", type=EdgeType.FOLLOWS_FROM)],
    )


def test_context_ends_with_the_step_and_marks_every_range():
    context, segments = step_influence.context_for_step(make_trace(), "n2")
    assert context == PROMPT + "\n" + THINKING[:43]
    assert [s.step for s in segments] == [PROMPT_STEP, "n1", "n2"]
    for seg in segments[1:]:
        text = context[seg.start : seg.end]
        assert text in THINKING


def test_unknown_step():
    with pytest.raises(KeyError):
        step_influence.context_for_step(make_trace(), "n9")


def test_tokens_map_to_steps_and_skip_special_tokens():
    context, segments = step_influence.context_for_step(make_trace(), "n3")
    tokens = ["<|im_start|>", "Btw", " op", " fris", "drank", "?", "\n", "Fris", "drank",
              " is", " voeding", ".", " Maar", " suiker", " telt", " mee", ".", " Dus", " 21",
              "%"]  # fmt: skip
    steps = step_influence.token_steps(tokens, context, segments)
    assert steps[0] is None
    assert steps[1:6] == [PROMPT_STEP] * 5
    assert steps[7:12] == ["n1"] * 5
    assert steps[12:17] == ["n2"] * 5
    assert steps[17:] == ["n3"] * 3


def test_shares_sum_to_one_and_follow_link_weight():
    graph = AttributionGraph.from_json(FIXTURE.read_text(encoding="utf-8"))
    n = len(graph.metadata.prompt_tokens)
    steps = [None, PROMPT_STEP, PROMPT_STEP, "n1", "n1", "n2"][:n]
    shares = step_influence.step_shares(graph, steps)
    assert sum(s.share for s in shares) == pytest.approx(1, abs=1e-3)
    assert [s.share for s in shares] == sorted((s.share for s in shares), reverse=True)
    assert {s.step for s in shares} <= {PROMPT_STEP, "n1", "n2"}


def test_comparison_flags_disagreements():
    trace = make_trace()
    shares = [StepShare(step="n1", share=0.6), StepShare(step=PROMPT_STEP, share=0.38),
              StepShare(step="n2", share=0.02)]  # fmt: skip
    rows = {r["step"]: r for r in step_influence.compare(trace, "n3", shares)}
    assert rows["n2"]["relation"] == "follows_from"
    assert rows["n2"]["flag"] == "text_without_internal"
    assert rows["n1"]["flag"] == "internal_without_text"
    assert rows[PROMPT_STEP]["flag"] is None
    assert "n3" not in rows


def test_step_influence_round_trips_and_exports_csv():
    trace = make_trace()
    trace.internals = Internals(step_influence={"n3": [StepShare(step=PROMPT_STEP, share=1.0)]})
    again = Trace.from_json(trace.to_json(include_raw=True))
    assert again.internals.step_influence["n3"][0].step == PROMPT_STEP
    rows = list(csv.reader(io.StringIO(to_csv(again)["step_influence.csv"])))
    assert rows == [["step", "influenced_by", "share"], ["n3", PROMPT_STEP, "1.0"]]


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(TraceStore()), base_url="http://localhost")


def _store_trace(client: TestClient) -> str:
    body = json.loads(make_trace().to_json(include_raw=True))
    return client.post("/api/import", json={"text": json.dumps(body)}).json()["id"]


def test_endpoint_attaches_graph_and_influence(client, monkeypatch):
    monkeypatch.setattr(registry, "extra_installed", lambda: True)
    seen = {}

    def compute(opts, progress, cancel):
        seen["opts"] = opts
        progress("attribute")
        return attribution.to_internal_graph(
            json.loads(FIXTURE.read_text(encoding="utf-8")), opts.step_id
        )

    monkeypatch.setattr(attribution, "compute", compute)
    tid = _store_trace(client)
    r = client.post(
        "/api/internals/step-influence",
        json={"trace_id": tid, "node_id": "n3", "model_id": "qwen3-0.6b", "confirm_download": True},
    )
    assert r.status_code == 200
    assert seen["opts"].target_last_token and seen["opts"].step_id == "n3"
    assert seen["opts"].prompt.endswith("Dus 21%.")
    last = r.text.strip().split("\n\n")[-1].split("\n")
    assert last[0] == "event: influence"
    body = json.loads(last[1][6:])
    assert body["trace"]["schema"] == "mapme.trace/2"
    assert [row["step"] for row in body["comparison"]] == [PROMPT_STEP, "n1", "n2"]
    assert "n3" in body["trace"]["internals"]["step_influence"]
    assert THINKING not in r.text  # raw reasoning never reaches the UI (N3)
    graph = client.get(f"/api/internals/graphs/{body['graph_id']}").json()
    assert graph["target"]["step_id"] == "n3"
    zipped = client.get(f"/api/traces/{tid}/export?format=csv").content
    assert "step_influence.csv" in zipfile.ZipFile(io.BytesIO(zipped)).namelist()


def test_endpoint_checks(client, monkeypatch):
    tid = _store_trace(client)
    base = {"trace_id": tid, "node_id": "n3", "model_id": "qwen3-0.6b", "confirm_download": True}
    monkeypatch.setattr(registry, "extra_installed", lambda: False)
    assert client.post("/api/internals/step-influence", json=base).status_code == 501
    monkeypatch.setattr(registry, "extra_installed", lambda: True)
    bad = {**base, "confirm_download": False}
    assert client.post("/api/internals/step-influence", json=bad).status_code == 400
    bad = {**base, "node_id": "n9"}
    assert client.post("/api/internals/step-influence", json=bad).status_code == 404
    bad = {**base, "trace_id": "nope"}
    assert client.post("/api/internals/step-influence", json=bad).status_code == 404


@pytest.mark.skipif(
    os.environ.get("MAPME_INTERNALS_E2E") != "1",
    reason="downloads Qwen3-0.6B and its transcoders; run in the internals CI workflow",
)
def test_real_step_influence_with_qwen3_0_6b():
    """Acceptance criterion 2 (spec-fase2 §8): G5 with Qwen3-0.6B on CPU."""
    trace = make_trace()
    context, segments = step_influence.context_for_step(trace, "n3")
    item = attribution.compute(
        attribution.RunOptions(
            "qwen3-0.6b", context, target_last_token=True, step_id="n3", max_feature_nodes=512
        )
    )
    steps = step_influence.token_steps(item.graph.metadata.prompt_tokens, context, segments)
    assert {PROMPT_STEP, "n1", "n2", "n3"} <= {s for s in steps if s}
    shares = step_influence.step_shares(item.graph, steps)
    assert sum(s.share for s in shares) == pytest.approx(1, abs=1e-3)
    rows = step_influence.compare(trace, "n3", shares)
    print("step influence:", json.dumps(rows))
