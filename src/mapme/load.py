"""Turn pasted text or a file into a trace: raw model output or a MapMe JSON export (F3, F8)."""

from __future__ import annotations

import codecs
from pathlib import Path

from pydantic import ValidationError

from mapme.agent import conversation_trace, harmony_trace
from mapme.parsers import ParseError, parse_any, parse_json
from mapme.segment import build_trace
from mapme.trace import Trace


def load_trace(text: str, *, prompt: str = "") -> Trace:
    """Raises ``ParseError`` when the text is not a supported format."""
    stripped = text.strip()
    if stripped.startswith("{") and '"mapme.analysis/' in stripped[:2000]:
        raise ParseError(
            "this is an analysis export, which cannot be read back; use the JSON export for that"
        )
    if stripped.startswith("{") and '"mapme.trace/' in stripped[:2000]:
        # A MapMe export is reloaded as is, annotations and corrections included, after
        # validation against the trace schema (N8).
        try:
            return Trace.from_json(stripped)
        except ValidationError as e:
            # Name the field and the reason, never the value: it can be raw reasoning (N3).
            first = e.errors(include_input=False, include_url=False)[0]
            where = ".".join(str(p) for p in first["loc"])
            raise ParseError(
                f"invalid MapMe export: {where + ': ' if where else ''}{first['msg']}"
            ) from None
    return _agent_run(text, prompt) or build_trace(parse_any(text), prompt=prompt, adapter="import")


def _agent_run(text: str, prompt: str) -> Trace | None:
    """A conversation with turns or tools; None for the output of one question."""
    payload = parse_json(text)
    try:
        if payload is not None:
            return conversation_trace(payload, prompt=prompt)
        return harmony_trace(text, prompt=prompt) if "<|channel|>" in text else None
    except RecursionError:
        raise ParseError("JSON is nested too deeply") from None


def read_trace(path: Path, *, prompt: str = "") -> Trace:
    """Like ``load_trace`` for a file. Every failure is a ``ParseError`` naming the file."""
    try:
        text = _decode(path.read_bytes())
    except (OSError, UnicodeDecodeError) as e:
        reason = e.strerror if isinstance(e, OSError) else "not a UTF-8 or UTF-16 text file"
        raise ParseError(f"{path}: {reason}") from None
    if not text.strip():
        raise ParseError(f"{path}: file is empty")
    try:
        return load_trace(text, prompt=prompt)
    except ParseError as e:
        raise ParseError(f"{path}: {e}") from None


def _decode(data: bytes) -> str:
    """UTF-8, or UTF-16 with a byte order mark as written by Windows PowerShell's ``>``."""
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return data.decode("utf-16")
    return data.decode("utf-8-sig")
