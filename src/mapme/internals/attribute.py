"""Local attribution with circuit-tracer (spec-fase2 G2, G3, M2, M3, M4).

Needs the optional extra ``mapme[internals]``; every heavy import happens inside the
functions, so this module itself loads without torch (M1).

Security (M3): no ``.pt`` or pickle file is ever written or read. The graph goes from
circuit-tracer's in-memory ``Graph`` through ``prune_graph`` straight to our JSON model.
Before loading, the model repository must offer ``.safetensors`` weights; transformers
then loads those instead of pickled ``.bin`` files. circuit-tracer itself only fetches
``*.safetensors`` transcoder files.
"""

from __future__ import annotations

import os
import threading
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from mapme.internals import registry
from mapme.internals.graph import AttributionGraph
from mapme.internals.importer import target_of, unexplained_share
from mapme.trace import AttributionTarget, InternalGraph

# Read when huggingface_hub is imported, which only happens inside the functions below (N1, M4).
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

Progress = Callable[[str], None]
STAGES = ("check", "load", "attribute", "prune", "build")
UNSAFE_WEIGHTS = (".bin", ".pt", ".pth", ".pkl", ".pickle", ".ckpt")


class ExtraMissingError(RuntimeError):
    """The ``mapme[internals]`` extra is not installed."""


class CancelledError(RuntimeError):
    """The user cancelled the run."""


class UnsafeWeightsError(RuntimeError):
    """A repository only offers pickled weights (M3)."""


@dataclass
class RunOptions:
    model_id: str
    prompt: str
    target: str | None = None  # a token string; None = salient logits (G3)
    max_feature_nodes: int = 4096
    node_threshold: float = 0.8
    edge_threshold: float = 0.98
    max_prompt_tokens: int = 256
    # G5: explain the last token of the text itself (the end of a reasoning step)
    target_last_token: bool = False
    step_id: str | None = None


def check_safetensors(files: list[str], repo: str) -> None:
    """Refuse a repository whose weights are only available in a pickle-based format."""
    if any(f.endswith(".safetensors") for f in files):
        return
    if any(f.endswith(UNSAFE_WEIGHTS) for f in files):
        raise UnsafeWeightsError(f"{repo} heeft alleen pickle-gewichten; MapMe laadt die niet")
    raise UnsafeWeightsError(f"{repo} heeft geen .safetensors-gewichten")


_cache: dict[str, Any] = {}
_lock = threading.Lock()


def _load(model: registry.SupportedModel, progress: Progress) -> Any:
    import torch  # fails early with a clear error if the extra is missing
    from circuit_tracer import ReplacementModel
    from huggingface_hub import HfApi

    if model.id in _cache:
        return _cache[model.id]
    progress("check")
    check_safetensors(HfApi().list_repo_files(model.hf_model), model.hf_model)
    progress("load")
    rm = ReplacementModel.from_pretrained(
        model.hf_model,
        model.transcoders.ref,
        lazy_encoder=True,
        lazy_decoder=True,
        dtype=getattr(torch, model.dtype),
    )
    _cache.clear()  # keep one model in memory
    _cache[model.id] = rm
    return rm


# Backward passes per batch times context tokens, per 0.6B parameters. circuit-tracer's
# default batch of 512 needs ~8 GB extra for 50 tokens with Qwen3-0.6B on CPU.
BATCH_TOKEN_BUDGET = 4000


def batch_size_for(model: registry.SupportedModel, n_tokens: int) -> int:
    """Attribution batch size that keeps memory roughly constant as the text grows (M2)."""
    budget = BATCH_TOKEN_BUDGET * 0.6 / max(model.params_b, 0.6)
    return int(max(8, min(512, budget // max(n_tokens, 1))))


def compute(
    opts: RunOptions,
    progress: Progress = lambda _stage: None,
    cancel: threading.Event | None = None,
) -> InternalGraph:
    """Compute, prune and convert an attribution graph. Blocking; run it in a worker."""
    if not registry.extra_installed():
        raise ExtraMissingError('installeer de uitbreiding: pip install "mapme[internals]"')
    cancel = cancel or threading.Event()
    model = registry.get(opts.model_id)

    def checkpoint(stage: str) -> None:
        if cancel.is_set():
            raise CancelledError("geannuleerd")
        progress(stage)

    from circuit_tracer import attribute
    from circuit_tracer.graph import prune_graph
    from circuit_tracer.utils.create_graph_files import (
        build_model,
        create_nodes,
        create_used_nodes_and_edges,
    )
    from transformers import AutoTokenizer

    with _lock:  # one run at a time; attribution needs all memory
        rm = _load(model, checkpoint)
        tokenizer = AutoTokenizer.from_pretrained(model.hf_model)
        ids = tokenizer(opts.prompt)["input_ids"]
        if len(ids) > opts.max_prompt_tokens:
            raise ValueError(f"tekst is langer dan {opts.max_prompt_tokens} tokens")
        prompt: str | list[int] = opts.prompt
        targets = [opts.target] if opts.target else None
        if opts.target_last_token:
            if len(ids) < 2:
                raise ValueError("tekst is te kort")
            prompt, targets = ids[:-1], [tokenizer.decode(ids[-1:])]
        checkpoint("attribute")
        graph = attribute(
            prompt,
            rm,
            attribution_targets=targets,
            max_feature_nodes=opts.max_feature_nodes,
            batch_size=batch_size_for(model, len(ids)),
        )
        checkpoint("prune")
        node_mask, edge_mask, scores = (
            t.cpu() for t in prune_graph(graph, opts.node_threshold, opts.edge_threshold)
        )
        checkpoint("build")
        graph.to("cpu")
        nodes = create_nodes(graph, node_mask, tokenizer, scores)
        used_nodes, used_edges = create_used_nodes_and_edges(graph, nodes, edge_mask)
        slug = f"mapme-{model.id}"
        ct_model = build_model(
            graph, used_nodes, used_edges, slug, model.transcoders.ref, opts.node_threshold,
            tokenizer,
        )  # fmt: skip
    return to_internal_graph(ct_model.model_dump(mode="json"), opts.step_id)


def to_internal_graph(data: dict[str, Any], step_id: str | None = None) -> InternalGraph:
    graph = AttributionGraph.model_validate(data)
    target = AttributionTarget(**target_of(graph), step_id=step_id)
    return InternalGraph(target=target, unexplained=unexplained_share(graph), graph=graph)
