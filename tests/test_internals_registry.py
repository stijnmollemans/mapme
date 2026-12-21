"""Spec-fase2 G2, M1, M4, M6: model registry and the optional extra."""

import tomllib
from pathlib import Path

from fastapi.testclient import TestClient

from mapme.internals import registry
from mapme.server import TraceStore, create_app

ROOT = Path(__file__).parent.parent


def test_defaults_are_the_small_qwen3_models():
    assert [m.id for m in registry.MODELS if m.default] == ["qwen3-0.6b", "qwen3-1.7b"]


def test_every_model_has_licence_and_transcoders_and_unique_id():
    ids = [m.id for m in registry.MODELS]
    assert len(ids) == len(set(ids))
    for m in registry.MODELS:
        assert m.license
        assert m.transcoders.ref.count("/") == 1
        assert m.transcoders.kind in {"PLT", "CLT"}
        assert m.weights_gb > 0 and m.min_memory_gb > m.weights_gb


def test_spec_models_are_covered():
    ids = {m.id for m in registry.MODELS}
    assert {"qwen3-0.6b", "qwen3-1.7b", "qwen3-14b", "gpt-oss-20b"} <= ids


def test_extra_is_optional_and_pinned():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert not any("torch" in d or "circuit" in d for d in project["dependencies"])
    extra = project["optional-dependencies"]["internals"]
    assert registry.CIRCUIT_TRACER_SPEC in extra


def test_endpoint_lists_models_without_downloading(monkeypatch):
    def no_network(*args, **kwargs):
        raise AssertionError("no network access allowed")

    monkeypatch.setattr("socket.socket.connect", no_network)
    client = TestClient(create_app(TraceStore()), base_url="http://localhost")
    body = client.get("/api/internals/models").json()
    assert body["extra_installed"] is registry.extra_installed()
    assert "mapme[internals]" in body["install_hint"]
    first = body["models"][0]
    assert first["id"] == "qwen3-0.6b"
    assert (
        first["transcoders"]["url"] == "https://huggingface.co/mwhanna/qwen3-0.6b-transcoders-lowl0"
    )
    assert first["model_url"] == "https://huggingface.co/Qwen/Qwen3-0.6B"
