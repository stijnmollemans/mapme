"""Split a file into its runs, so that answers to different questions are never joined
(docs/sdlc/spec-reeksen.md).

One text can hold one response, one stream of chunks, or many runs: JSON Lines, a JSON list, the
batch output of OpenAI and vLLM, several choices per response, or several streams. Every item ends
up in a run or in an error. Errors never quote the input: that can be raw reasoning (N3).
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

EMPTY = "there is no reasoning or answer in it"
_UNKNOWN = "not an Ollama or OpenAI-compatible response"
_DAMAGED = "the JSON is incomplete or damaged"

_SSE_FIELD = re.compile(r"(?:event|id|retry)?:")
# Items of the OpenAI Responses API that show that a list is one conversation.
_CONVERSATION_ITEMS = {
    "reasoning",
    "function_call",
    "function_call_output",
    "custom_tool_call",
    "custom_tool_call_output",
}
_SAYS = ("content", "reasoning", "reasoning_content", "tool_calls")
_STREAM_END = object()
_BROKEN = object()


@dataclass
class Record:
    """One run: a list with the response or its chunks, or the reason why there is none."""

    parts: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None
    source_id: str | None = None  # custom_id or id in the file, to find the run back
    prompt: str = ""
    finished: bool = False


def split_records(text: str) -> list[Record] | None:
    """The runs in a text, in order; None when the text is not JSON, JSON Lines or a stream."""
    stripped = text.strip()
    if stripped.startswith("data:") or _SSE_FIELD.match(stripped):
        items = _by_line(stripped)
        # A stream also carries pings and the like; those are not runs.
        items = items and [i for i in items if not isinstance(i, dict) or _kind(i) or "data" in i]
    elif stripped.startswith(("{", "[")):
        items = _items(stripped)
    else:
        return None
    if items is None:
        return None
    records = _Splitter().split(items)
    return records or [Record(error=EMPTY)]


def _items(text: str) -> list[Any] | None:
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        return _one_after_another(text) or _by_line(text)
    items = value if isinstance(value, list) else [value]
    return [_conversation(items)] if _is_conversation(items) else items


def _is_conversation(items: list[Any]) -> bool:
    """A list, or lines, of messages: one conversation, not a run per message."""
    return (
        bool(items)
        and all(
            isinstance(i, dict) and ("role" in i or "type" in i) and not _kind(i) for i in items
        )
        and any("role" in i or i["type"] in _CONVERSATION_ITEMS for i in items if _typed(i))
    )


def _typed(item: dict[str, Any]) -> bool:
    return "role" in item or isinstance(item["type"], str)


def _conversation(items: list[dict[str, Any]]) -> dict[str, Any]:
    model = next((i["model"] for i in items if isinstance(i.get("model"), str)), None)
    return {"messages": items, **({"model": model} if model else {})}


def _one_after_another(text: str) -> list[Any] | None:
    """Objects below each other, on one line each or spread over several."""
    decoder, items, pos = json.JSONDecoder(), [], 0
    while pos < len(text):
        try:
            item, pos = decoder.raw_decode(text, pos)
        except json.JSONDecodeError:
            return None
        items.append(item)
        while pos < len(text) and text[pos].isspace():
            pos += 1
    if _is_conversation(items):
        return [_conversation(items)]
    return items if any(_kind(i) for i in items) else None


def _by_line(text: str) -> list[Any] | None:
    """Like ``_one_after_another`` when a line is damaged, and for a stream of events."""
    items: list[Any] = []
    for line in text.split("\n"):  # not splitlines: JSON may hold U+2028
        line = line.strip()
        if line.startswith("data:"):
            line = line[5:].strip()
        elif _SSE_FIELD.match(line):  # comments and event names in a stream
            continue
        if not line:
            continue
        if line == "[DONE]":
            items.append(_STREAM_END)
            continue
        try:
            items.append(json.loads(line))
        except json.JSONDecodeError:
            items.append(_BROKEN)
    return items if any(_kind(i) for i in items) else None


def _kind(item: Any) -> str | None:
    if not isinstance(item, dict):
        return None
    response = item.get("response")
    if "custom_id" in item or (isinstance(response, dict) and "body" in response):
        return "batch"
    if isinstance(item.get("schema"), str) and item["schema"].startswith("mapme."):
        return "mapme"
    if isinstance(item.get("choices"), list):
        return "openai"
    if isinstance(item.get("message"), dict) or isinstance(response, str):
        return "ollama"
    conversation = isinstance(item.get("messages"), list) or isinstance(item.get("output"), list)
    return "messages" if conversation else None


class _Splitter:
    def __init__(self) -> None:
        self.records: list[Record] = []
        self.streams: dict[Any, Record] = {}  # streams that may go on, per choice

    def split(self, items: list[Any]) -> list[Record]:
        for i, item in enumerate(items, start=1):
            if item is _STREAM_END:
                self.streams.clear()
            elif item is _BROKEN:
                # The last line of a stream that was cut off: keep what did arrive.
                if i < len(items) or all(s.finished for s in self.streams.values()):
                    self._add(Record(error=_DAMAGED))
            else:
                self._item(item)
        return self.records

    def _item(self, item: Any) -> None:
        match _kind(item):
            case "batch":
                self._batch(item)
            case "openai":
                self._openai(item, _source_id(item), _prompt(item))
            case "ollama" if "done" in item or "ollama" in self.streams or _only_thinking(item):
                stream = self.streams.get("ollama")
                if stream is None or stream.finished:
                    stream = self._add(Record([], None, _source_id(item), _prompt(item)))
                    self.streams["ollama"] = stream
                stream.parts.append(item)
                stream.finished = bool(item.get("done", not _only_thinking(item)))
            case "ollama" | "messages" | "mapme":
                self._add(Record([item], None, _source_id(item), _prompt(item)))
            case _:
                self._add(Record(error=_UNKNOWN))

    def _add(self, record: Record) -> Record:
        self.streams.clear()
        self.records.append(record)
        return record

    def _batch(self, item: dict[str, Any]) -> None:
        """A line of the batch output of OpenAI or vLLM."""
        source_id = _source_id(item)
        response = item.get("response")
        response = response if isinstance(response, dict) else {}
        status, body = response.get("status_code"), response.get("body")
        failed = isinstance(status, int) and status >= 400
        if failed or item.get("error") or not isinstance(body, dict):
            code = f" (status {status})" if failed else ""
            self._add(Record(error=f"this request has no response{code}", source_id=source_id))
        elif _kind(body) == "messages":
            self._add(Record([body], None, source_id))
        elif _kind(body) != "openai":
            self._add(Record(error=_UNKNOWN, source_id=source_id))
        elif not body["choices"]:
            self._add(Record(error=EMPTY, source_id=source_id))
        else:
            self._openai(body, source_id, "")

    def _openai(self, item: dict[str, Any], source_id: str | None, prompt: str) -> None:
        shared = {k: item[k] for k in ("model",) if k in item}
        for choice in item["choices"]:
            if not isinstance(choice, dict):
                self._add(Record(error=_UNKNOWN, source_id=source_id))
                continue
            part = {**shared, "choices": [choice]}
            if "message" in choice or "finish_reason" not in choice and "text" in choice:
                self._add(Record([part], None, source_id, prompt))
                continue
            index = choice.get("index", 0)
            index = index if isinstance(index, int) else 0
            delta = choice.get("delta")
            delta = delta if isinstance(delta, dict) else {"content": choice.get("text")}
            says = any(delta.get(k) for k in _SAYS)
            stream = self.streams.get(index)
            # Some servers send the role with every chunk, or a new id: only both mean a new run.
            other = stream and "role" in delta and source_id != stream.source_id
            if stream is None or other or (stream.finished and says):
                stream = Record([], None, source_id, prompt)
                self.records.append(stream)
                self.streams[index] = stream
            stream.parts.append(part)
            stream.finished = stream.finished or choice.get("finish_reason") is not None


def _only_thinking(item: dict[str, Any]) -> bool:
    """A chunk without an answer field and without ``done``: the rest is still to come."""
    message = item.get("message")
    return isinstance(message, dict) and "thinking" in message and "content" not in message


def _source_id(item: dict[str, Any]) -> str | None:
    for key in ("custom_id", "id"):
        value = item.get(key)
        if isinstance(value, str | int) and not isinstance(value, bool):
            return str(value)[:200]
    return None


def _prompt(item: dict[str, Any]) -> str:
    texts: Iterator[Any] = (item.get(k) for k in ("prompt", "question"))
    return next((t for t in texts if isinstance(t, str)), "")
