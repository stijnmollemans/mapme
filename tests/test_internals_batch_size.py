"""Spec-fase2 M2: attribution must stay within the memory of an ordinary 16 GB computer.

Found by the simulated PO test SC4: step influence with Qwen3-0.6B on a ~50-token
context ran out of 16 GB, because circuit-tracer's default batch of 512 backward passes
scales with the context length. The batch now shrinks as the text grows.
"""

import sys
import types

import pytest

from mapme.internals import attribute as attribution
from mapme.internals import registry


class Stop(Exception):
    pass


def test_batch_shrinks_with_text_length_and_model_size():
    small = registry.get("qwen3-0.6b")
    big = registry.get("qwen3-1.7b")
    assert attribution.batch_size_for(small, 50) < 512
    assert attribution.batch_size_for(small, 200) < attribution.batch_size_for(small, 50)
    assert attribution.batch_size_for(big, 50) < attribution.batch_size_for(small, 50)
    for tokens in (1, 10, 50, 256):
        assert 8 <= attribution.batch_size_for(small, tokens) <= 512
    assert attribution.batch_size_for(small, 50) * 50 <= 8000


def test_compute_passes_the_batch_size(monkeypatch):
    seen = {}

    def fake_attribute(prompt, model, **kwargs):
        seen.update(kwargs)
        raise Stop

    class FakeTokenizer:
        def __call__(self, text):
            return {"input_ids": list(range(50))}

        def decode(self, ids):
            return "x"

    def module(name, **attrs):
        mod = types.ModuleType(name)
        mod.__dict__.update(attrs)
        monkeypatch.setitem(sys.modules, name, mod)

    module("circuit_tracer", attribute=fake_attribute)
    module("circuit_tracer.graph", prune_graph=None)
    module("circuit_tracer.utils")
    module(
        "circuit_tracer.utils.create_graph_files",
        build_model=None,
        create_nodes=None,
        create_used_nodes_and_edges=None,
    )
    module(
        "transformers",
        AutoTokenizer=types.SimpleNamespace(from_pretrained=lambda _name: FakeTokenizer()),
    )
    monkeypatch.setattr(registry, "extra_installed", lambda: True)
    monkeypatch.setattr(attribution, "_load", lambda model, progress: object())
    with pytest.raises(Stop):
        attribution.compute(attribution.RunOptions("qwen3-0.6b", "tekst"))
    assert seen["batch_size"] == attribution.batch_size_for(registry.get("qwen3-0.6b"), 50)
