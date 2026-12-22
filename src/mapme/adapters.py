"""Model adapters: run a prompt on an open-weight model and capture reasoning (spec F1, F2, N1).

- ``OllamaAdapter``: Ollama ``/api/chat`` with ``think`` (true/false or a level such as
  ``"low"``/``"medium"``/``"high"`` for gpt-oss), streamed as NDJSON.
- ``OpenAICompatAdapter``: OpenAI-compatible ``/chat/completions`` (vLLM, llama.cpp server,
  LM Studio, a self-hosted Amazon Ergo), streamed as SSE. Reads ``reasoning_content`` or
  ``reasoning``; ``<think>`` tags inside ``content`` are split out live.

Both stream ``Delta`` objects for the UI and return a full ``Trace`` from ``complete()``.
Non-local servers are refused unless ``allow_remote=True`` and are flagged ``remote`` in the trace.
API keys are sent as a header only; they are never stored in the trace or its exports.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any, Literal

from mapme.net import Transport, check_cloud_model, check_url, http_transport, is_remote
from mapme.parsers import parse_ollama, parse_openai
from mapme.segment import build_trace
from mapme.summarise import Summariser
from mapme.trace import Trace

Think = bool | Literal["low", "medium", "high"] | None


@dataclass(frozen=True)
class Delta:
    kind: Literal["thinking", "answer"]
    text: str


class ThinkTagSplitter:
    """Split streamed text that contains ``<think>…</think>`` into thinking/answer deltas."""

    OPEN, CLOSE = "<think>", "</think>"

    def __init__(self) -> None:
        self.inside = False
        self.buffer = ""

    def feed(self, text: str) -> Iterator[Delta]:
        self.buffer += text
        while True:
            tag = self.CLOSE if self.inside else self.OPEN
            idx = self.buffer.find(tag)
            if idx >= 0:
                if idx:
                    yield self._delta(self.buffer[:idx])
                self.buffer = self.buffer[idx + len(tag) :]
                self.inside = not self.inside
                continue
            keep = _partial_suffix(self.buffer, tag)  # tag may be split across chunks
            emit = self.buffer[: len(self.buffer) - keep]
            self.buffer = self.buffer[len(emit) :]
            if emit:
                yield self._delta(emit)
            return

    def flush(self) -> Iterator[Delta]:
        if self.buffer:
            yield self._delta(self.buffer)
            self.buffer = ""

    def _delta(self, text: str) -> Delta:
        return Delta("thinking" if self.inside else "answer", text)


@dataclass
class _Base:
    model: str
    base_url: str
    allow_remote: bool = False
    timeout: float = 600.0
    transport: Transport = http_transport
    summariser: Summariser | None = None
    _chunks: list[dict[str, Any]] = field(default_factory=list, init=False, repr=False)

    name = "base"

    def __post_init__(self) -> None:
        self.base_url = check_url(self.base_url, allow_remote=self.allow_remote)

    @property
    def remote(self) -> bool:
        return is_remote(self.base_url)

    def stream(self, prompt: str) -> Iterator[Delta]:
        raise NotImplementedError

    def params(self) -> dict[str, Any]:
        return {}

    def complete(self, prompt: str, on_delta: Callable[[Delta], None] | None = None) -> Trace:
        for delta in self.stream(prompt):
            if on_delta:
                on_delta(delta)
        return self.to_trace(prompt)

    def to_trace(self, prompt: str) -> Trace:
        """Build the trace from the chunks of the last ``stream()`` call."""
        raw = self._parse(self._chunks)
        return build_trace(
            raw,
            prompt=prompt,
            adapter=self.name,
            model=self.model,
            params=self.params(),
            remote=self.remote,
            summariser=self.summariser,
        )

    def _parse(self, chunks: list[dict[str, Any]]):
        raise NotImplementedError

    def _post_lines(self, path: str, payload: dict, headers: dict[str, str]) -> Iterator[bytes]:
        body = json.dumps(payload).encode()
        hdrs = {"Content-Type": "application/json", **headers}
        return self.transport("POST", self.base_url + path, body, hdrs, self.timeout)

    def _get_json(self, path: str, headers: dict[str, str] | None = None) -> Any:
        lines = self.transport("GET", self.base_url + path, None, headers or {}, 30.0)
        return json.loads(b"".join(lines))


@dataclass
class OllamaAdapter(_Base):
    base_url: str = "http://localhost:11434"
    think: Think = True
    name = "ollama"

    def __post_init__(self) -> None:
        super().__post_init__()
        self._cloud = check_cloud_model(self.model, allow_remote=self.allow_remote)

    @property
    def remote(self) -> bool:
        return self._cloud or super().remote

    def params(self) -> dict[str, Any]:
        return {"think": self.think}

    def list_models(self) -> list[str]:
        return [m["name"] for m in self._get_json("/api/tags").get("models", [])]

    def stream(self, prompt: str) -> Iterator[Delta]:
        self._chunks = []
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": True,
            "think": self.think,
        }
        for line in self._post_lines("/api/chat", payload, {}):
            if not line.strip():
                continue
            chunk = json.loads(line)
            if "error" in chunk:
                raise RuntimeError(f"Ollama: {chunk['error']}")
            self._chunks.append(chunk)
            msg = chunk.get("message") or {}
            if msg.get("thinking"):
                yield Delta("thinking", msg["thinking"])
            if msg.get("content"):
                yield Delta("answer", msg["content"])

    def _parse(self, chunks):
        return parse_ollama(chunks)


@dataclass
class OpenAICompatAdapter(_Base):
    base_url: str = "http://localhost:8000/v1"
    api_key: str | None = field(default=None, repr=False)
    reasoning_effort: Literal["low", "medium", "high"] | None = None
    name = "openai"

    def __post_init__(self) -> None:
        super().__post_init__()
        self.api_key = (self.api_key or "").strip() or None
        # http.client would quote the whole key in its own error message.
        if self.api_key and not (self.api_key.isascii() and self.api_key.isprintable()):
            raise ValueError("the API key contains characters that are not allowed")

    def params(self) -> dict[str, Any]:
        return {"reasoning_effort": self.reasoning_effort} if self.reasoning_effort else {}

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}

    def list_models(self) -> list[str]:
        return [m["id"] for m in self._get_json("/models", self._headers()).get("data", [])]

    def stream(self, prompt: str) -> Iterator[Delta]:
        self._chunks = []
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": True,
        }
        if self.reasoning_effort:
            payload["reasoning_effort"] = self.reasoning_effort
        splitter = ThinkTagSplitter()
        for line in self._post_lines("/chat/completions", payload, self._headers()):
            text = line.decode("utf-8").strip()
            if text.startswith("data:"):
                text = text[5:].strip()
            if not text or text == "[DONE]" or text.startswith(":"):
                continue
            chunk = json.loads(text)
            if "error" in chunk:
                raise RuntimeError(f"server: {chunk['error']}")
            self._chunks.append(chunk)
            for choice in chunk.get("choices", [])[:1]:
                delta = choice.get("delta") or choice.get("message") or {}
                reasoning = delta.get("reasoning_content") or delta.get("reasoning")
                if reasoning:
                    yield Delta("thinking", reasoning)
                if delta.get("content"):
                    yield from splitter.feed(delta["content"])
        yield from splitter.flush()

    def _parse(self, chunks):
        return parse_openai(chunks)


def _partial_suffix(text: str, tag: str) -> int:
    for n in range(min(len(tag) - 1, len(text)), 0, -1):
        if text.endswith(tag[:n]):
            return n
    return 0
