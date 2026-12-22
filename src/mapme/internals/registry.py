"""Supported models and transcoder sets for local attribution (spec-fase2 G2, M4, M6).

Transcoder references follow the circuit-tracer 0.5.5 documentation ("Available
Transcoders"). Licences are only filled in where we checked them; otherwise the UI
asks the user to read the model card before downloading (M6). Nothing here downloads.
"""

from __future__ import annotations

import importlib.util
from dataclasses import asdict, dataclass, field

CIRCUIT_TRACER_SPEC = "circuit-tracer~=0.5.5"
DTYPE_BYTES = {"float32": 4, "bfloat16": 2}


QWEN3_CHAT = "<|im_start|>user\n{question}<|im_end|>\n<|im_start|>assistant\n<think>\n{thinking}"
HARMONY_CHAT = (
    "<|start|>user<|message|>{question}<|end|>"
    "<|start|>assistant<|channel|>analysis<|message|>{thinking}"
)


@dataclass(frozen=True)
class Transcoders:
    ref: str
    kind: str  # "PLT" (per-layer) or "CLT" (cross-layer)
    license: str | None = None

    @property
    def url(self) -> str:
        return f"https://huggingface.co/{self.ref}"


@dataclass(frozen=True)
class SupportedModel:
    id: str
    hf_model: str
    label: str
    params_b: float
    license: str
    transcoders: Transcoders
    default: bool = False
    notes: list[str] = field(default_factory=list)
    # (Neuronpedia model id, source with {layer}) for G7 labels; None = no labels known.
    neuronpedia: tuple[str, str] | None = None
    # Precision the model and transcoders are loaded in. circuit-tracer defaults to float32,
    # which doubles memory; only the smallest model keeps it (its real graphs were made so).
    dtype: str = "bfloat16"
    # How the model expects a question and its own reasoning (fase 6 L3).
    chat_form: str = QWEN3_CHAT

    @property
    def weights_gb(self) -> float:
        """Estimated download of the model weights in bf16 (2 bytes per parameter)."""
        return round(self.params_b * 2, 1)

    @property
    def min_memory_gb(self) -> float:
        """Rough working memory in the load dtype: weights, transcoders, activations (estimate)."""
        return round(self.params_b * DTYPE_BYTES[self.dtype] * 2.5 + 2, 0)

    def to_dict(self) -> dict[str, object]:
        data = asdict(self)
        data["transcoders"]["url"] = self.transcoders.url
        data["model_url"] = f"https://huggingface.co/{self.hf_model}"
        data["weights_gb"] = self.weights_gb
        data["min_memory_gb"] = self.min_memory_gb
        data["labels_available"] = self.neuronpedia is not None
        data.pop("neuronpedia")
        data.pop("chat_form")
        return data


MODELS: tuple[SupportedModel, ...] = (
    SupportedModel(
        "qwen3-0.6b", "Qwen/Qwen3-0.6B", "Qwen3 0.6B", 0.6, "Apache-2.0",
        Transcoders("mwhanna/qwen3-0.6b-transcoders-lowl0", "PLT", "MIT"), default=True,
        dtype="float32",
    ),
    SupportedModel(
        "qwen3-1.7b", "Qwen/Qwen3-1.7B", "Qwen3 1.7B", 1.7, "Apache-2.0",
        Transcoders("mwhanna/qwen3-1.7b-transcoders-lowl0", "PLT"), default=True,
    ),
    SupportedModel(
        "qwen3-4b", "Qwen/Qwen3-4B", "Qwen3 4B", 4.0, "Apache-2.0",
        Transcoders("mwhanna/qwen3-4b-transcoders", "PLT"),
        neuronpedia=("qwen3-4b", "{layer}-transcoder-hp"),
    ),
    SupportedModel(
        "qwen3-8b", "Qwen/Qwen3-8B", "Qwen3 8B", 8.0, "Apache-2.0",
        Transcoders("mwhanna/qwen3-8b-transcoders", "PLT"), notes=["GPU aanbevolen"],
    ),
    SupportedModel(
        "qwen3-14b", "Qwen/Qwen3-14B", "Qwen3 14B", 14.0, "Apache-2.0",
        Transcoders("mwhanna/qwen3-14b-transcoders-lowl0", "PLT"), notes=["GPU nodig"],
    ),
    SupportedModel(
        "gpt-oss-20b", "openai/gpt-oss-20b", "gpt-oss 20B", 21.0, "Apache-2.0",
        Transcoders("mntss/clt-131k", "CLT"), notes=["GPU nodig"],
        chat_form=HARMONY_CHAT,
    ),
)  # fmt: skip


def get(model_id: str) -> SupportedModel:
    for m in MODELS:
        if m.id == model_id:
            return m
    raise KeyError(model_id)


def extra_installed() -> bool:
    """True when the optional ``mapme[internals]`` extra is installed (M1)."""
    return all(importlib.util.find_spec(name) is not None for name in ("torch", "circuit_tracer"))
