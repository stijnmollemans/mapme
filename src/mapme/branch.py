"""What if a step were different? (spec-fase4 J4-J6)

A model in the local Ollama gets the question and its own reasoning up to a step, optionally with
the user's text instead of that step, and reasons on from there. The chat API cannot continue a
half-finished reasoning, so this builds the prompt itself (``raw``) for the two chat formats that
Qwen3 and DeepSeek-R1 use. Any other format is refused rather than guessed.

Only the local Ollama: the raw reasoning is sent along (N1, N3).
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any, Literal

from mapme.adapters import Delta, ThinkTagSplitter
from mapme.net import Transport, check_cloud_model, http_transport
from mapme.parsers import RawTrace
from mapme.segment import build_trace
from mapme.summarise import ModelUnavailableError
from mapme.trace import Trace

OLLAMA = "http://localhost:11434"


class UnsupportedFormatError(ValueError):
    pass


def chat_prompt(template: str, system: str, question: str) -> str:
    """The prompt up to and including ``<think>``, in the chat format of an Ollama template."""
    # Ollama shows its own template or, in newer versions, the model's; DeepSeek's only strips
    # earlier reasoning, so it names the closing tag alone.
    thinks = "<think>" in template or "</think>" in template
    if thinks and "<|im_start|>" in template:  # ChatML: Qwen3, QwQ
        intro = f"<|im_start|>system\n{system}<|im_end|>\n" if system else ""
        return f"{intro}<|im_start|>user\n{question}<|im_end|>\n<|im_start|>assistant\n<think>\n"
    if thinks and "<｜Assistant｜>" in template:  # DeepSeek-R1 and its distills
        return f"{system}<｜User｜>{question}<｜Assistant｜><think>\n"
    raise UnsupportedFormatError(
        "dit model heeft een chatformaat dat MapMe niet kan voortzetten; "
        "het werkt met Qwen3 en DeepSeek-R1"
    )


@dataclass
class Branch:
    """One step of a trace, reasoned again by ``model``. ``text`` replaces the step if given."""

    trace: Trace
    node_id: str
    model: str
    text: str = ""
    timeout: float = 600.0
    transport: Transport = http_transport
    _start: str = field(default="", init=False, repr=False)
    _prompt: str = field(default="", init=False, repr=False)
    _received: list[Delta] = field(default_factory=list, init=False, repr=False)

    def prepare(self) -> None:
        """Check everything that can be refused before the model starts."""
        check_cloud_model(self.model, allow_remote=False)
        node = next(n for n in self.trace.nodes if n.id == self.node_id)
        # A space at the end would be half of the next token; the model writes its own.
        self._start = self.trace.thinking[: node.span[0]].rstrip(" ")
        if own := self.text.strip():
            if "<think>" in own or "</think>" in own:
                raise ValueError("de tekst mag geen <think>-tags bevatten")
            self._start += (" " if self._start and not self._start[-1].isspace() else "") + own
            self._start += "\n\n"
        shown = self._show_model()
        self._prompt = (
            chat_prompt(
                str(shown.get("template") or ""), str(shown.get("system") or ""), self.trace.prompt
            )
            + self._start
        )

    def _show_model(self) -> dict[str, Any]:
        body = json.dumps({"model": self.model}).encode()
        headers = {"Content-Type": "application/json"}
        try:
            shown = json.loads(
                b"".join(self.transport("POST", OLLAMA + "/api/show", body, headers, 10.0))
            )
        except OSError as e:
            if getattr(e, "code", None) == 404:
                reason = f"model {self.model} is niet geïnstalleerd in Ollama"
            else:
                reason = "Ollama is niet bereikbaar op deze computer"
            raise ModelUnavailableError(reason) from None
        except ValueError:
            shown = None
        if not isinstance(shown, dict):
            raise ModelUnavailableError("Ollama gaf een onverwacht antwoord")
        return shown

    def stream(self) -> Iterator[Delta]:
        """Run the model. Each call is a new variant; ``to_trace`` describes the last one."""
        self._received = []
        body = {"model": self.model, "prompt": self._prompt, "raw": True, "stream": True}
        lines = self.transport(
            "POST",
            OLLAMA + "/api/generate",
            json.dumps(body).encode(),
            {"Content-Type": "application/json"},
            self.timeout,
        )
        splitter = ThinkTagSplitter()
        splitter.inside = True  # the prompt opened the tag
        for line in lines:
            if not line.strip():
                continue
            chunk = json.loads(line)
            if "error" in chunk:
                raise RuntimeError(f"Ollama: {chunk['error']}")
            if chunk.get("thinking"):  # Ollama split the reasoning off itself
                splitter.inside = False
                yield self._keep(Delta("thinking", chunk["thinking"]))
            for delta in splitter.feed(chunk.get("response") or ""):
                yield self._keep(delta)
        for delta in splitter.flush():
            yield self._keep(delta)

    def _keep(self, delta: Delta) -> Delta:
        self._received.append(delta)
        return delta

    def to_trace(self, origin: str) -> Trace:
        """The variant as a normal trace. ``origin`` is the id of the trace it started from."""
        parts = {
            kind: "".join(d.text for d in self._received if d.kind == kind)
            for kind in ("thinking", "answer")
        }
        thinking = (self._start + parts["thinking"]).rstrip()
        mode: Literal["replace", "again"] = "replace" if self.text.strip() else "again"
        step = [n.id for n in self.trace.nodes].index(self.node_id) + 1
        variant = build_trace(
            RawTrace(thinking, parts["answer"].strip(), "ollama_raw"),
            prompt=self.trace.prompt,
            adapter="ollama",
            model=self.model,
            params={"branch": {"from": origin, "step": step, "mode": mode}},
        )
        # The steps before the change are the same ones: keep the user's types and any summaries
        # that a model wrote.
        known = {n.span: n for n in self.trace.nodes[: step - 1]}
        for node in variant.nodes:
            if original := known.get(node.span):
                node.type = original.type
                node.summary, node.summary_source = original.summary, original.summary_source
        return variant


def describe_branch(trace: Trace) -> str:
    """Dutch text for reports; empty for a trace that is not a variant."""
    branch = trace.meta.params.get("branch")
    if not isinstance(branch, dict):
        return ""
    how = "met eigen tekst" if branch.get("mode") == "replace" else "opnieuw geredeneerd"
    return f"vanaf stap {branch.get('step')}, {how}"
