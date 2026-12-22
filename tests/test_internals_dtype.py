"""Spec-fase2 M2: the memory estimate must match the precision the model is loaded in.

Found by the simulated PO test SC1: Qwen3-1.7B was loaded in float32 (circuit-tracer's
default) while the registry estimated memory for bfloat16, and a 16 GB machine ran out of
memory.
"""

import sys
import types

from mapme.internals import attribute, registry

BYTES = {"float32": 4, "bfloat16": 2}


def test_every_model_declares_a_load_dtype_used_by_its_estimate():
    for m in registry.MODELS:
        assert m.dtype in BYTES
        assert m.min_memory_gb >= m.params_b * BYTES[m.dtype] * 2


def test_qwen3_1_7b_fits_a_16_gb_machine():
    m = registry.get("qwen3-1.7b")
    assert m.dtype == "bfloat16"
    assert m.min_memory_gb <= 14


def test_load_passes_the_registry_dtype(monkeypatch):
    seen = {}

    class FakeReplacementModel:
        @staticmethod
        def from_pretrained(model, transcoders, **kwargs):
            seen.update(kwargs)
            return object()

    class FakeApi:
        def list_repo_files(self, _repo):
            return ["model.safetensors"]

    torch = types.SimpleNamespace(float32="f32", bfloat16="bf16")
    monkeypatch.setitem(sys.modules, "torch", torch)
    monkeypatch.setitem(
        sys.modules, "circuit_tracer", types.SimpleNamespace(ReplacementModel=FakeReplacementModel)
    )
    monkeypatch.setitem(sys.modules, "huggingface_hub", types.SimpleNamespace(HfApi=FakeApi))
    attribute._cache.clear()
    try:
        attribute._load(registry.get("qwen3-1.7b"), lambda _s: None)
    finally:
        attribute._cache.clear()
    assert seen["dtype"] == "bf16"
