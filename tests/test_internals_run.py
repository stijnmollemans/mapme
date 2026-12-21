"""Spec-fase2 G2, G3, M3, M4: local attribution run (without torch, compute is faked)."""

import json
import os
import threading
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mapme.internals import attribute as attribution
from mapme.internals import registry
from mapme.server import TraceStore, create_app

FIXTURE = Path(__file__).parent / "fixtures" / "internals" / "qwen3_capital.json"
RUN = {"model_id": "qwen3-0.6b", "prompt": "De hoofdstad van België is", "confirm_download": True}


def events(text: str) -> list[tuple[str, dict]]:
    out = []
    for block in text.strip().split("\n\n"):
        lines = [x for x in block.split("\n") if not x.startswith(":")]
        if lines:
            out.append((lines[0][7:], json.loads(lines[1][6:])))
    return out


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(TraceStore()), base_url="http://localhost")


@pytest.fixture
def fake_extra(monkeypatch):
    monkeypatch.setattr(registry, "extra_installed", lambda: True)

    def compute(opts, progress, cancel):
        assert opts.model_id == "qwen3-0.6b" and opts.target == " Brussel"
        for stage in attribution.STAGES:
            progress(stage)
        return attribution.to_internal_graph(json.loads(FIXTURE.read_text(encoding="utf-8")))

    monkeypatch.setattr(attribution, "compute", compute)


def test_run_streams_stages_then_graph(client, fake_extra):
    r = client.post("/api/internals/run", json={**RUN, "target": " Brussel"})
    assert r.status_code == 200
    evs = events(r.text)
    assert [e[1]["stage"] for e in evs if e[0] == "stage"] == list(attribution.STAGES)
    kind, graph = evs[-1]
    assert kind == "graph"
    assert graph["target"]["token"] == " Brussel"
    assert client.get(f"/api/internals/graphs/{graph['id']}").status_code == 200


def test_run_needs_download_confirmation(client, fake_extra):
    r = client.post("/api/internals/run", json={**RUN, "confirm_download": False})
    assert r.status_code == 400


def test_run_without_extra_explains_how_to_install(client, monkeypatch):
    monkeypatch.setattr(registry, "extra_installed", lambda: False)
    r = client.post("/api/internals/run", json=RUN)
    assert r.status_code == 501
    assert "mapme[internals]" in r.json()["detail"]


def test_unknown_model(client, fake_extra):
    assert client.post("/api/internals/run", json={**RUN, "model_id": "x"}).status_code == 404


def test_errors_are_reported_as_events(client, monkeypatch):
    monkeypatch.setattr(registry, "extra_installed", lambda: True)

    def boom(opts, progress, cancel):
        raise attribution.UnsafeWeightsError("alleen pickle")

    monkeypatch.setattr(attribution, "compute", boom)
    evs = events(client.post("/api/internals/run", json=RUN).text)
    assert evs == [("error", {"message": "UnsafeWeightsError: alleen pickle"})]


def test_compute_without_extra_raises(monkeypatch):
    monkeypatch.setattr(registry, "extra_installed", lambda: False)
    with pytest.raises(attribution.ExtraMissingError):
        attribution.compute(attribution.RunOptions("qwen3-0.6b", "x"))


@pytest.mark.parametrize(
    "files, ok",
    [
        (["config.json", "model.safetensors"], True),
        (["model-00001-of-00002.safetensors", "pytorch_model.bin"], True),
        (["config.json", "pytorch_model.bin"], False),
        (["model.pt"], False),
        (["README.md"], False),
    ],
)
def test_only_safetensors_repositories_are_loaded(files, ok):
    if ok:
        attribution.check_safetensors(files, "org/repo")
    else:
        with pytest.raises(attribution.UnsafeWeightsError):
            attribution.check_safetensors(files, "org/repo")


def test_cancel_stops_at_next_stage(monkeypatch):
    """The checkpoint between stages raises once cancel is set."""
    monkeypatch.setattr(registry, "extra_installed", lambda: True)
    cancel = threading.Event()
    cancel.set()

    class Stop(Exception):
        pass

    def fake_load(model, progress):
        progress("check")  # the checkpoint must raise before anything is loaded
        raise Stop

    monkeypatch.setattr(attribution, "_load", fake_load)
    pytest.importorskip("circuit_tracer")
    with pytest.raises(attribution.CancelledError):
        attribution.compute(attribution.RunOptions("qwen3-0.6b", "x"), cancel=cancel)


@pytest.mark.skipif(
    os.environ.get("MAPME_INTERNALS_E2E") != "1",
    reason="downloads Qwen3-0.6B and its transcoders; run in the internals CI workflow",
)
def test_real_attribution_with_qwen3_0_6b():
    """Acceptance criterion 2 (spec-fase2 §8): G2 with Qwen3-0.6B on CPU."""
    stages: list[str] = []
    item = attribution.compute(
        attribution.RunOptions("qwen3-0.6b", "The capital of Belgium is", max_feature_nodes=512),
        stages.append,
    )
    assert stages == list(attribution.STAGES)
    g = item.graph
    assert {n.feature_type for n in g.nodes} >= {"embedding", "logit", "cross layer transcoder"}
    assert item.unexplained is not None
    out = Path(os.environ.get("MAPME_INTERNALS_OUT", "internals-out"))
    out.mkdir(exist_ok=True)
    (out / "qwen3_0.6b_capital.json").write_text(json.dumps(g.to_dict(), ensure_ascii=False))
