"""Agent runs: a conversation with turns, tool calls and tool results as one trace
(docs/sdlc/spec-agents.md A1-A4, A9).

Reads the message shapes of OpenAI chat completions, Ollama, Anthropic and the OpenAI Responses
API, and Harmony text (gpt-oss) with tool calls. MapMe only reads a run; it never calls a tool.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, replace
from typing import Any, Literal

from mapme.parsers import ParseError, RawTrace, _join_surrogates, parse_think_tags
from mapme.segment import _link, build_trace, classify, split
from mapme.summarise import HeuristicSummariser, Summariser, shorten
from mapme.trace import Edge, EdgeType, Node, NodeType, ToolUse, Trace, TraceMeta

Role = Literal["user", "system", "assistant"]

_ROLES: dict[str, Role] = {
    "user": "user",
    "human": "user",
    "system": "system",
    "developer": "system",
    "assistant": "assistant",
    "model": "assistant",
}
_TOOL_ROLES = {"tool", "function"}
_TEXT_BLOCKS = {"text", "input_text", "output_text"}


@dataclass(frozen=True)
class Event:
    """One thing that happened in the run, in order."""

    kind: Literal["reasoning", "message", "call", "result"]
    text: str
    role: Role = "assistant"
    name: str = ""
    call_id: str | None = None
    error: bool = False
    summary: str = ""  # calls and results

    @property
    def by_model(self) -> bool:
        return self.kind != "result" and self.role == "assistant"


# --- recognising a conversation ------------------------------------------------------------


def conversation_trace(payload: Any, *, prompt: str = "") -> Trace | None:
    """The trace of a parsed JSON payload, or None when it is not a conversation."""
    found = _items(payload)
    if found is None:
        return None
    items, model, source = found
    return _to_trace(list(_events(items)), prompt=prompt, model=model, source=source)


def harmony_trace(text: str, *, prompt: str = "") -> Trace | None:
    """The trace of Harmony text with tool calls or several turns; None for one plain answer."""
    events = list(_harmony(text))
    several = sum(e.kind == "message" and e.role == "user" for e in events) > 1
    if not several and not any(e.kind in ("call", "result") for e in events):
        return None
    return _to_trace(events, prompt=prompt, model="gpt-oss", source="harmony")


def _items(payload: Any) -> tuple[list[Any], str | None, str] | None:
    """The messages or items of a payload, the model, and the name of the format."""
    if isinstance(payload, list):
        first = payload[0] if payload else None
        if isinstance(first, dict):
            if "messages" in first and len(payload) > 1:
                raise ParseError("several conversations; read them one by one")
            if "messages" in first:
                return _items(first)
            if "role" in first or _string(first.get("type")) in _ITEMS:
                return payload, None, "messages"
        return _response(payload)
    if not isinstance(payload, dict):
        return None
    model = payload["model"] if isinstance(payload.get("model"), str) else None
    if isinstance(payload.get("messages"), list):
        return [*_system(payload.get("system")), *payload["messages"]], model, "messages"
    if isinstance(payload.get("output"), list):
        given = payload.get("input")
        before = [{"role": "user", "content": given}] if isinstance(given, str) else given or []
        if not isinstance(before, list):
            raise ParseError("unexpected structure in the input of the response")
        return (
            [*_system(payload.get("instructions")), *before, *payload["output"]],
            model,
            "responses",
        )
    if "role" in payload and "content" in payload:  # one message of the Anthropic API
        return [payload], model, "messages"
    return _response([payload])


def _system(text: Any) -> list[dict[str, Any]]:
    return [{"role": "system", "content": text}] if text else []


def _response(chunks: list[Any]) -> tuple[list[Any], str | None, str] | None:
    """One model answer, streamed or not, but only when it holds tool calls."""
    message: dict[str, Any] = {"role": "assistant", "reasoning": "", "content": ""}
    calls: dict[Any, dict[str, Any]] = {}
    model, source = None, "ollama"
    for chunk in chunks:
        if not isinstance(chunk, dict):
            return None
        model = chunk["model"] if isinstance(chunk.get("model"), str) else model
        part, streamed = chunk.get("message"), False
        choices = chunk.get("choices")
        if isinstance(choices, list) and choices and isinstance(choices[0], dict):
            source, streamed = "openai", "delta" in choices[0]
            part = choices[0].get("message") or choices[0].get("delta")
        if not isinstance(part, dict):
            continue
        message["reasoning"] += _reasoning(part)
        message["content"] += _text(part.get("content"))
        for call in _list(part.get("tool_calls")):
            _add_call(calls, call, streamed=streamed)
    if not calls:
        return None
    return [{**message, "tool_calls": list(calls.values())}], model, source


def _add_call(calls: dict[Any, dict[str, Any]], call: Any, *, streamed: bool) -> None:
    """A stream sends the arguments in pieces, marked with the index of the call."""
    if not isinstance(call, dict) or not isinstance(call.get("function"), dict):
        raise ParseError("unexpected structure in a tool call")
    index = call.get("index")
    key = index if streamed and isinstance(index, int) else len(calls)
    known = calls.get(key)
    if known is None:
        calls[key] = {**call, "function": dict(call["function"])}
        return
    piece = call["function"].get("arguments")
    if isinstance(piece, str):
        known["function"]["arguments"] = (known["function"].get("arguments") or "") + piece


# --- messages and items to events ----------------------------------------------------------


def _events(items: Iterable[Any]) -> Iterator[Event]:
    for item in items:
        if not isinstance(item, dict):
            raise ParseError("a message in the conversation is not an object")
        kind = _string(item.get("type"))
        if kind in _ITEMS:
            yield from _ITEMS[kind](item)
            continue
        role = _string(item.get("role"))
        if role in _TOOL_ROLES:
            name = item.get("tool_name") or item.get("name")
            yield _result(item.get("content"), name, item.get("tool_call_id"), item)
        elif role in _ROLES:
            yield from _message(item, _ROLES[role])
        elif role:
            raise ParseError(f"unknown role in the conversation: {role[:40]}")
        elif kind and "content" not in item:
            yield Event("message", f"[{kind}]")  # an item of a newer API: shown, not dropped
        else:
            raise ParseError("a message in the conversation has no role")


def _message(item: dict[str, Any], role: Role) -> Iterator[Event]:
    content = item.get("content")
    if role == "assistant" and (reasoning := _reasoning(item)):
        yield Event("reasoning", reasoning)
    for block in content if isinstance(content, list) else [content]:
        yield from _block(block, role)
    if isinstance(item.get("refusal"), str):
        yield Event("message", item["refusal"], role)
    calls = _list(item.get("tool_calls"))
    if isinstance(item.get("function_call"), dict):  # the older OpenAI form
        calls.append({"function": item["function_call"]})
    for call in calls:
        function = call.get("function") if isinstance(call, dict) else None
        if not isinstance(function, dict):
            raise ParseError("unexpected structure in a tool call")
        yield _call(function.get("name"), function.get("arguments"), call.get("id"))


def _block(block: Any, role: Role) -> Iterator[Event]:
    if block is None:
        return
    if isinstance(block, str):
        block = {"type": "text", "text": block}
    if not isinstance(block, dict):
        raise ParseError("unexpected structure in the content of a message")
    kind = _string(block.get("type"))
    if kind in _TEXT_BLOCKS:
        text = block.get("text")
        if isinstance(text, str):
            yield from _written(text) if role == "assistant" else [Event("message", text, role)]
    elif kind in ("thinking", "reasoning"):
        yield Event("reasoning", _reasoning(block))
    elif kind in ("tool_use", "server_tool_use"):
        yield _call(block.get("name"), block.get("input"), block.get("id"))
    elif kind.endswith("tool_result"):
        yield _result(block.get("content"), None, block.get("tool_use_id"), block)
    else:
        yield Event("message", f"[{kind or 'unknown'}]", role)


def _written(text: str) -> Iterator[Event]:
    """Text by the model. Servers without a parser leave the model's own markers in it."""
    if "<|channel|>" in text:
        yield from _harmony(text)
        return
    if "<think>" in text or "</think>" in text:
        raw = parse_think_tags(text)
        yield Event("reasoning", raw.thinking)
        text = raw.answer
    opening, closing = "<tool_call>", "</tool_call>"  # Qwen and Hermes
    before, *parts = text.split(opening)
    for part in parts:
        written, closed, after = part.partition(closing)
        call = _tagged_call(written) if closed else None
        if call is None:  # stays visible as text
            before += opening + part
            continue
        yield Event("message", before)
        yield call
        before = after
    yield Event("message", before)


def _tagged_call(text: str) -> Event | None:
    try:
        call = json.loads(text)
    except ValueError:
        return None
    if not isinstance(call, dict) or "name" not in call:
        return None
    return _call(call["name"], call.get("arguments"), None)


def _reasoning_item(item: dict[str, Any]) -> Iterator[Event]:
    yield Event("reasoning", _reasoning(item))


def _call_item(item: dict[str, Any]) -> Iterator[Event]:
    given = item.get("arguments", item.get("input"))
    yield _call(item.get("name"), given, item.get("call_id") or item.get("id"))


def _result_item(item: dict[str, Any]) -> Iterator[Event]:
    yield _result(item.get("output"), None, item.get("call_id"), item)


# Items of the OpenAI Responses API that are not messages.
_ITEMS = {
    "reasoning": _reasoning_item,
    "function_call": _call_item,
    "custom_tool_call": _call_item,
    "function_call_output": _result_item,
    "custom_tool_call_output": _result_item,
}


def _reasoning(part: dict[str, Any]) -> str:
    """The reasoning of a message, block or item, under the names that servers use."""
    for key in ("reasoning_content", "reasoning", "thinking"):
        if isinstance(part.get(key), str) and part[key]:
            return part[key]
    if part.get("type") != "reasoning":
        return ""
    for key in ("content", "summary"):  # the full text when it is there, else its summary
        texts = [b["text"] for b in _list(part.get(key)) if isinstance(b.get("text"), str)]
        if texts:
            return "\n\n".join(texts)
    return ""


_HARMONY_MARK = re.compile(r"<\|(start|channel|constrain|message|end|return|call)\|>")


def _harmony(text: str) -> Iterator[Event]:
    head = channel = ""
    _, *parts = _HARMONY_MARK.split(text)
    for mark, body in zip(parts[::2], parts[1::2], strict=True):
        if mark == "start":
            head, channel = body, ""
        elif mark == "channel":
            channel = body
        elif mark == "message":
            yield _harmony_message(head, channel, body)
            head = channel = ""


def _harmony_message(head: str, channel: str, body: str) -> Event:
    author = (head.split() or ["assistant"])[0]
    to = next((w[3:] for w in f"{head} {channel}".split() if w.startswith("to=")), "")
    if author not in _ROLES:  # a tool writes under its own name
        return _result(body, author.removeprefix("functions."), None, {})
    if _ROLES[author] != "assistant":
        return Event("message", body, _ROLES[author])
    if to:
        return _call(to.removeprefix("functions."), body, None)
    return Event("reasoning" if channel.startswith("analysis") else "message", body)


# --- tools ---------------------------------------------------------------------------------


def _call(name: Any, arguments: Any, call_id: Any) -> Event:
    name = name if isinstance(name, str) and name else "?"
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments)
        except ValueError:
            pass  # code or damaged JSON: shown as written
    if isinstance(arguments, dict):
        shown = ", ".join(f"{k}={_json(v)}" for k, v in arguments.items())
    else:
        shown = "" if arguments in (None, "") else _json(arguments)
    # Sorted, so that the same call written in another order is still the same call.
    full = "" if arguments in (None, "") else _json(arguments, sort=True)
    summary = shorten(_mask(f"{name}({shown})"))
    return Event("call", f"{name}({full})", name=name, call_id=_id(call_id), summary=summary)


def _result(content: Any, name: Any, call_id: Any, item: dict[str, Any]) -> Event:
    text = _output(content)
    given = item.get("is_error")
    failed = given if isinstance(given, bool) else item.get("status") == "failed" or _failed(text)
    return Event(
        "result",
        text,
        role="user",
        name=name if isinstance(name, str) else "",
        call_id=_id(call_id),
        error=failed,
        summary=shorten(_mask(text)),
    )


def _output(content: Any) -> str:
    if isinstance(content, list) and all(isinstance(b, dict) and "type" in b for b in content):
        return "\n".join(
            b["text"] if isinstance(b.get("text"), str) else f"[{b['type']}]" for b in content
        )
    return content if isinstance(content, str) else "" if content is None else _json(content)


def _starts_with_error(text: str) -> bool:
    """ "Error: ...", "json.JSONDecodeError: ..." or a Python traceback."""
    start = text.lstrip()[:200].lower()
    word, colon, _ = start.partition(":")
    named = word.endswith(("error", "exception")) and re.fullmatch(r"[\w.]+", word)
    return start.startswith("traceback (most recent call last)") or bool(colon and named)


def _failed(text: str) -> bool:
    """Whether a result says itself that the tool failed. An exit code alone does not count."""
    if _starts_with_error(text):
        return True
    if not text.lstrip().startswith("{"):
        return False
    try:
        data = json.loads(text)
    except ValueError:
        return False
    return (
        bool(data.get("error"))
        or data.get("isError") is True
        or data.get("success") is False
        or data.get("status") in ("error", "failed")
    )


_BEARER = re.compile(r"\b(bearer\s+)[^\s\"',)}]+", re.I)
_SECRET = re.compile(
    r"((?:api[_-]?key|token|passw(?:or)?d|secret|authorization)\\?[\"']?\s*[:=]\s*)"
    r"(?:\\?[\"'][^\"'\\]*(?:\\?[\"'])?|(?:basic\s+)?[^\s\"',)}\\]+)",
    re.I,
)


def _mask(text: str) -> str:
    """Hide what looks like a key or password. Summaries are shown without asking (N3)."""
    return _SECRET.sub(r"\1***", _BEARER.sub(r"\1***", text))


# --- events to a trace ---------------------------------------------------------------------


def _to_trace(events: list[Event], *, prompt: str, model: str | None, source: str) -> Trace:
    events = [replace(e, text=_join_surrogates(e.text).strip()) for e in events]
    events = _joined(e for e in events if e.text or e.kind == "result")
    if not any(e.by_model for e in events):
        raise ParseError("the conversation holds no output of a model")
    if not prompt.strip():
        first = next(i for i, e in enumerate(events) if e.by_model)
        asked = next(
            (i for i, e in enumerate(events[:first]) if (e.kind, e.role) == ("message", "user")),
            None,
        )
        if asked is not None:
            prompt = events.pop(asked).text
    end = len(events)
    while end and events[end - 1].kind == "message" and events[end - 1].by_model:
        end -= 1
    answer = "\n\n".join(e.text for e in events[end:])
    steps = events[:end]
    if all(e.kind == "reasoning" for e in steps):  # one question, one answer: a normal trace
        raw = RawTrace("\n\n".join(e.text for e in steps), answer, source, model)
        return build_trace(raw, prompt=prompt, adapter="import")
    thinking, nodes, edges = _Builder().build(steps)
    meta = TraceMeta(model=model or "unknown", adapter="import", params={"source_format": source})
    return Trace(
        meta=meta, prompt=prompt, thinking=thinking, answer=answer, nodes=nodes, edges=edges
    )


def _joined(events: Iterable[Event]) -> list[Event]:
    """Text that the model wrote in several blocks after each other is one message."""
    out: list[Event] = []
    for e in events:
        if e.kind == "message" and e.by_model and out and out[-1].by_model:
            if out[-1].kind == "message":
                out[-1] = replace(out[-1], text=f"{out[-1].text}\n\n{e.text}")
                continue
        out.append(e)
    return out


class _Builder:
    """Puts the events one after the other as steps, with their turns and relations."""

    def __init__(self, summariser: Summariser | None = None) -> None:
        self.summarise = summariser or HeuristicSummariser()
        self.text = ""
        self.nodes: list[Node] = []
        self.edges: list[Edge] = []
        self.tail: list[str] = []  # the steps that the next one follows from
        self.before_calls: list[str] | None = None  # shared by calls that are made together
        self.open: list[tuple[Event, str]] = []  # calls that wait for their result

    def build(self, events: list[Event]) -> tuple[str, list[Node], list[Edge]]:
        turn, model_before = 0, False
        for i, event in enumerate(events):
            if event.by_model and not model_before:
                turn += 1
            model_before = event.by_model
            after = events[i + 1] if i + 1 < len(events) else None
            if event.kind == "call":
                self._call(event, turn)
            elif event.kind == "result":
                self._result(event, max(turn, 1))
            elif event.kind == "message" and not event.by_model:
                self._single(event, turn + 1)
            elif event.kind == "message" and (after is None or not after.by_model):
                self._single(event, turn)  # what the user saw before asking on
            else:
                self._reasoning(event, turn, last=after is None)
        return self.text, self.nodes, self.edges

    def _add(self, text: str, **fields: Any) -> str:
        if self.nodes:
            self.text += "\n\n"
        start = len(self.text)
        self.text += text
        node = Node(id=f"n{len(self.nodes) + 1}", span=(start, len(self.text)), **fields)
        self.nodes.append(node)
        return node.id

    def _follow(self, node_id: str, sources: list[str]) -> None:
        self.edges += [Edge(source=node_id, target=s, type=EdgeType.FOLLOWS_FROM) for s in sources]

    def _reasoning(self, event: Event, turn: int, *, last: bool) -> None:
        segments = split(event.text)
        total = len(segments) + (not last)  # only the end of the run concludes by its place
        first = len(self.nodes)
        for i, s in enumerate(segments):
            summary, source = self.summarise(s.text)
            kind = classify(s.text, index=i, total=total)
            self._add(s.text, type=kind, summary=summary, summary_source=source, turn=turn)
        added = self.nodes[first:]
        self._follow(added[0].id, self.tail)
        self.edges += _link(added, [s.text for s in segments])
        self.tail, self.before_calls = [added[-1].id], None

    def _single(self, event: Event, turn: int) -> None:
        summary, source = self.summarise(event.text)
        node_id = self._add(
            event.text,
            type=NodeType.MESSAGE,
            summary=summary,
            summary_source=source,
            turn=turn,
            role=event.role,
        )
        self._follow(node_id, self.tail)
        self.tail, self.before_calls = [node_id], None

    def _call(self, event: Event, turn: int) -> None:
        if self.before_calls is None:
            self.before_calls, self.tail = self.tail, []
        node_id = self._add(
            event.text,
            type=NodeType.TOOL_CALL,
            summary=event.summary,
            turn=turn,
            tool=ToolUse(name=event.name),
        )
        self._follow(node_id, self.before_calls)
        self.tail = [*self.tail, node_id]
        self.open.append((event, node_id))

    def _result(self, event: Event, turn: int) -> None:
        match = self._match(event)
        name = event.name or (match[0].name if match else "?")
        node_id = self._add(
            event.text,
            type=NodeType.TOOL_RESULT,
            summary=event.summary,
            turn=turn,
            tool=ToolUse(name=name, error=event.error),
        )
        self.before_calls = None
        if match:
            self.open.remove(match)
            self.edges.append(Edge(source=node_id, target=match[1], type=EdgeType.RESULT_OF))
            self.tail = [t for t in self.tail if t != match[1]]
        self.tail = [*self.tail, node_id]

    def _match(self, event: Event) -> tuple[Event, str] | None:
        """By id; without one by name, in the order of the calls (Ollama, Harmony)."""
        if event.call_id is not None:
            return next((c for c in self.open if c[0].call_id == event.call_id), None)
        return next((c for c in self.open if event.name in ("", c[0].name)), None)


# --- small helpers -------------------------------------------------------------------------


def _text(content: Any) -> str:
    if isinstance(content, list):
        return "".join(b["text"] for b in _list(content) if isinstance(b.get("text"), str))
    return content if isinstance(content, str) else ""


def _list(value: Any) -> list[dict[str, Any]]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(v, dict) for v in value):
        raise ParseError("unexpected structure in the conversation")
    return list(value)


def _string(value: Any) -> str:
    return value if isinstance(value, str) else ""


def _id(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _json(value: Any, *, sort: bool = False) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=sort)
