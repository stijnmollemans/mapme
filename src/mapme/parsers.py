"""Extract reasoning and answer from model output in the formats MapMe supports (spec §4.1, F2, F3).

Supported sources:
- ``<think>…</think>`` tags in plain text (DeepSeek-R1, Qwen3 and others), including output
  where the chat template already opened the tag so only ``</think>`` appears.
- Harmony format (gpt-oss): ``analysis`` channel is reasoning, ``final`` channel is the answer.
- Ollama ``/api/chat`` and ``/api/generate`` responses, single JSON or NDJSON stream.
- OpenAI-compatible chat completions (vLLM, llama.cpp server, LM Studio): ``reasoning_content`` or
  ``reasoning`` fields, single JSON or SSE/NDJSON stream of chunks.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

_THINK_BLOCK = re.compile(r"<think>(.*?)</think>", re.DOTALL)
_HARMONY_MSG = re.compile(
    r"<\|channel\|>(?P<channel>\w+)(?:[^<]*)<\|message\|>(?P<body>.*?)(?=<\|end\|>|<\|return\|>|<\|call\|>|<\|start\|>|\Z)",
    re.DOTALL,
)


@dataclass(frozen=True)
class RawTrace:
    thinking: str
    answer: str
    source_format: str
    model: str | None = None


class ParseError(ValueError):
    pass


def parse_think_tags(text: str) -> RawTrace:
    blocks = _THINK_BLOCK.findall(text)
    if blocks:
        answer = _THINK_BLOCK.sub("", text)
        return RawTrace(_join(blocks), answer.strip(), "think_tags")
    if "</think>" in text:  # opening tag was part of the prompt template
        thinking, _, answer = text.partition("</think>")
        return RawTrace(thinking.strip(), answer.strip(), "think_tags")
    if "<think>" in text:  # truncated output: reasoning never closed
        before, _, thinking = text.partition("<think>")
        return RawTrace(thinking.strip(), before.strip(), "think_tags")
    return RawTrace("", text.strip(), "plain")


def parse_harmony(text: str) -> RawTrace:
    analysis: list[str] = []
    final: list[str] = []
    for m in _HARMONY_MSG.finditer(text):
        target = {"analysis": analysis, "final": final}.get(m.group("channel"))
        if target is not None:
            target.append(m.group("body"))
    if not analysis and not final:
        raise ParseError("no Harmony analysis/final messages found")
    return RawTrace(_join(analysis), _join(final), "harmony", model="gpt-oss")


def parse_ollama(payload: dict[str, Any] | list[dict[str, Any]]) -> RawTrace:
    chunks = payload if isinstance(payload, list) else [payload]
    thinking, answer, model = [], [], None
    for c in chunks:
        model = c.get("model", model)
        msg = c.get("message") or {}
        thinking.append(msg.get("thinking") or c.get("thinking") or "")
        answer.append(msg.get("content") or c.get("response") or "")
    raw = RawTrace("".join(thinking).strip(), "".join(answer).strip(), "ollama", model)
    return _fallback_to_tags(raw)


def parse_openai(payload: dict[str, Any] | list[dict[str, Any]]) -> RawTrace:
    chunks = payload if isinstance(payload, list) else [payload]
    thinking, answer, model = [], [], None
    for c in chunks:
        model = c.get("model", model)
        for choice in c.get("choices", [])[:1]:
            part = choice.get("message") or choice.get("delta") or {}
            thinking.append(part.get("reasoning_content") or part.get("reasoning") or "")
            answer.append(part.get("content") or "")
    raw = RawTrace("".join(thinking).strip(), "".join(answer).strip(), "openai", model)
    return _fallback_to_tags(raw)


def parse_any(text: str) -> RawTrace:
    """Detect the format of pasted or imported text and parse it."""
    payload = _load_json(text)
    if payload is not None:
        first = payload[0] if isinstance(payload, list) and payload else payload
        if isinstance(first, dict) and "choices" in first:
            return parse_openai(payload)
        if isinstance(first, dict) and ("message" in first or "response" in first):
            return parse_ollama(payload)
        raise ParseError("JSON is not an Ollama or OpenAI-compatible response")
    if "<|channel|>" in text:
        return parse_harmony(text)
    return parse_think_tags(text)


def _fallback_to_tags(raw: RawTrace) -> RawTrace:
    """Servers without a reasoning parser leave <think> tags inside the content."""
    if raw.thinking or "think>" not in raw.answer:
        return raw
    tagged = parse_think_tags(raw.answer)
    return RawTrace(tagged.thinking, tagged.answer, raw.source_format, raw.model)


def _load_json(text: str) -> Any | None:
    stripped = text.strip()
    if not stripped or stripped[0] not in "[{d":
        return None
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        pass
    items = []
    for line in stripped.splitlines():
        line = line.strip()
        if line.startswith("data:"):
            line = line[5:].strip()
        if not line or line == "[DONE]":
            continue
        try:
            items.append(json.loads(line))
        except json.JSONDecodeError:
            return None
    return items or None


def _join(parts: list[str]) -> str:
    return "\n\n".join(p.strip() for p in parts if p.strip())
