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

_THINK_TAG = re.compile(r"<(/?)think>")
_HARMONY_MSG = re.compile(
    r"<\|channel\|>(?P<channel>\w+)(?:(?!<\|message\|>).){0,200}<\|message\|>(?P<body>.*?)(?=<\|end\|>|<\|return\|>|<\|call\|>|<\|start\|>|\Z)",
    re.DOTALL,
)


@dataclass(frozen=True)
class RawTrace:
    thinking: str
    answer: str
    source_format: str
    model: str | None = None

    def __post_init__(self) -> None:
        for name in ("thinking", "answer", "model"):
            value = getattr(self, name)
            if value is not None:
                object.__setattr__(self, name, _join_surrogates(value))


class ParseError(ValueError):
    pass


def parse_think_tags(text: str) -> RawTrace:
    """Everything between tags is reasoning, also when a tag is missing, nested or repeated (N3)."""
    tags = list(_THINK_TAG.finditer(text))
    if not tags:
        return RawTrace("", text.strip(), "plain")
    thinking: list[str] = []
    answer: list[str] = []
    inside = bool(tags[0][1])  # starts with </think>: the prompt template opened the tag
    nested = pos = 0
    for tag in tags:
        part, pos = text[pos : tag.start()], tag.end()
        closing = bool(tag[1])
        if inside:
            thinking.append(part)
            nested += not closing
            inside = not closing
        elif closing and nested:  # closes the outer one of two nested tags
            thinking.append(part)
            nested -= 1
        else:
            answer.append(part)
            inside = not closing
    (thinking if inside else answer).append(text[pos:])  # inside: output was cut off
    return RawTrace(_join(thinking), "".join(answer).strip(), "think_tags")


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
    thinking, answer, model = [], [], None
    for c in _objects(payload):
        model = c.get("model", model)
        msg = _object(c.get("message"))
        thinking.append(_text(msg.get("thinking") or c.get("thinking")))
        answer.append(_text(msg.get("content") or c.get("response")))
    raw = RawTrace("".join(thinking).strip(), "".join(answer).strip(), "ollama", _name(model))
    return _fallback_to_tags(raw)


def parse_openai(payload: dict[str, Any] | list[dict[str, Any]]) -> RawTrace:
    thinking, answer, model = [], [], None
    for c in _objects(payload):
        model = c.get("model", model)
        for choice in _objects(c.get("choices") or [])[:1]:
            part = _object(choice.get("message") or choice.get("delta"))
            content = part.get("content")
            thinking.append(_text(part.get("reasoning_content") or part.get("reasoning")))
            thinking.append(_text(content, "thinking"))
            answer.append(_text(content))
    raw = RawTrace("".join(thinking).strip(), "".join(answer).strip(), "openai", _name(model))
    return _fallback_to_tags(raw)


def parse_any(text: str) -> RawTrace:
    """Detect the format of pasted or imported text and parse it."""
    # The depth at which Python itself gives up differs per version, so there is an own limit.
    if _TOO_DEEP.match(text):
        raise ParseError("JSON is nested too deeply")
    try:
        return _parse_any(text)
    except RecursionError:
        raise ParseError("JSON is nested too deeply") from None


def parse_json(text: str) -> Any | None:
    """The JSON, JSON Lines or event stream in the text; None when it is something else."""
    if _TOO_DEEP.match(text):
        raise ParseError("JSON is nested too deeply")
    try:
        return _load_json(text)
    except RecursionError:
        raise ParseError("JSON is nested too deeply") from None


def _parse_any(text: str) -> RawTrace:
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
    if _JSON_START.match(text) and not _THINK_TAG.search(text):
        # Showing it as an answer could reveal the reasoning inside (N3).
        raise ParseError("JSON is incomplete or damaged")
    return parse_think_tags(text)


def _fallback_to_tags(raw: RawTrace) -> RawTrace:
    """Servers without a reasoning parser leave the model's own markers inside the content."""
    if raw.thinking:
        return raw
    if "<|channel|>" in raw.answer:
        own = parse_harmony(raw.answer)
    elif _THINK_TAG.search(raw.answer):
        own = parse_think_tags(raw.answer)
    else:
        return raw
    return RawTrace(own.thinking, own.answer, raw.source_format, raw.model)


def _objects(value: Any) -> list[dict[str, Any]]:
    items = value if isinstance(value, list) else [value]
    if not all(isinstance(i, dict) for i in items):
        raise ParseError("unexpected structure in the JSON response")
    return items


def _object(value: Any) -> dict[str, Any]:
    return _objects(value or {})[0]


def _name(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def _text(value: Any, kind: str = "text") -> str:
    """A string, or the parts of one kind from a list such as ``[{"type": "text", …}]``."""
    if isinstance(value, list):
        parts = [p for p in value if isinstance(p, dict) and p.get("type") == kind]
        return "".join(_text(p.get(kind)) for p in parts)
    return value if isinstance(value, str) and kind == "text" else ""


def _join_surrogates(text: str) -> str:
    """Join an emoji that was split over two chunks; replace halves that stay alone."""
    if text.isascii():
        return text
    return text.encode("utf-16", "surrogatepass").decode("utf-16", "replace")


_JSON_START = re.compile(r'\s*(?:\[\s*)?\{\s*"|\s*data:\s*\{')
_TOO_DEEP = re.compile(r"\s*(?:[\[{]\s*+){100}")
_SSE_FIELD = re.compile(r"(?:event|id|retry)?:")


def _load_json(text: str) -> Any | None:
    stripped = text.strip()
    if not stripped.startswith(("[", "{", "data:")) and not _SSE_FIELD.match(stripped):
        return None
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        pass
    items = []
    lines = stripped.splitlines()
    for i, line in enumerate(lines, start=1):
        line = line.strip()
        if _SSE_FIELD.match(line):  # comments and event names in a stream
            continue
        if line.startswith("data:"):
            line = line[5:].strip()
        if not line or line == "[DONE]":
            continue
        try:
            items.append(json.loads(line))
        except json.JSONDecodeError:
            if items and i == len(lines):
                break  # the stream was cut off: keep what did arrive
            return None
    return items or None


def _join(parts: list[str]) -> str:
    return "\n\n".join(p.strip() for p in parts if p.strip())
