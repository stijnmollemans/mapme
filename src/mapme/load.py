"""Turn pasted text or a file into a trace: raw model output or a MapMe JSON export (F3, F8)."""

from __future__ import annotations

import codecs
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from mapme.agent import conversation_trace, harmony_trace
from mapme.parsers import ParseError, find_records, only_record, parse_record, parse_text
from mapme.segment import build_trace
from mapme.series import Record
from mapme.trace import Trace


@dataclass(frozen=True)
class Loaded:
    """One run of a file: a trace, or the reason why it could not be read."""

    trace: Trace | None
    error: str | None = None


def load_trace(text: str, *, prompt: str = "") -> Trace:
    """Text with one run. Raises ``ParseError`` when it holds several or is not supported."""
    records = find_records(text)
    if records is None:
        if "<|channel|>" in text and (run := harmony_trace(text, prompt=prompt)):
            return run
        return build_trace(parse_text(text), prompt=prompt, adapter="import")
    return _record_trace(only_record(records), prompt)


def load_series(text: str, *, prompt: str = "") -> list[Loaded]:
    """Every run in a text, in order. Raises ``ParseError`` when there is nothing to split."""
    records = find_records(text)
    if records is None or len(records) == 1:
        return [Loaded(load_trace(text, prompt=prompt))]
    runs = []
    for record in records:
        try:
            trace = _record_trace(record, prompt)
        except ParseError as e:
            runs.append(Loaded(None, str(e)))
            continue
        if record.source_id:
            trace.meta.params.setdefault("source_id", record.source_id)
        runs.append(Loaded(trace))
    return runs


def _record_trace(record: Record, prompt: str) -> Trace:
    """One run to a trace. A question in the file goes before the one typed for all."""
    if not record.error and str(record.parts[0].get("schema", "")).startswith("mapme."):
        return _mapme_export(record.parts[0])
    prompt = record.prompt or prompt
    if not record.error:
        try:
            if run := conversation_trace(record.parts, prompt=prompt):
                return run
        except RecursionError:
            raise ParseError("JSON is nested too deeply") from None
    return build_trace(parse_record(record), prompt=prompt, adapter="import")


def _mapme_export(data: dict[str, Any]) -> Trace:
    if data["schema"].startswith("mapme.analysis/"):
        raise ParseError(
            "this is an analysis export, which cannot be read back; use the JSON export for that"
        )
    # A MapMe export is reloaded as is, annotations and corrections included, after
    # validation against the trace schema (N8).
    try:
        return Trace.from_json(json.dumps(data))
    except ValidationError as e:
        # Name the field and the reason, never the value: it can be raw reasoning (N3).
        first = e.errors(include_input=False, include_url=False)[0]
        where = ".".join(str(p) for p in first["loc"])
        raise ParseError(
            f"invalid MapMe export: {where + ': ' if where else ''}{first['msg']}"
        ) from None


def read_trace(path: Path, *, prompt: str = "") -> Trace:
    """Like ``load_trace`` for a file. Every failure is a ``ParseError`` naming the file."""
    try:
        return load_trace(_read(path), prompt=prompt)
    except ParseError as e:
        raise ParseError(f"{path}: {e}") from None


def read_series(path: Path) -> list[Loaded]:
    """Like ``load_series`` for a file."""
    try:
        return load_series(_read(path))
    except ParseError as e:
        raise ParseError(f"{path}: {e}") from None


def _read(path: Path) -> str:
    try:
        text = _decode(path.read_bytes())
    except (OSError, UnicodeDecodeError) as e:
        reason = e.strerror if isinstance(e, OSError) else "not a UTF-8 or UTF-16 text file"
        raise ParseError(str(reason)) from None
    if not text.strip():
        raise ParseError("file is empty")
    return text


def _decode(data: bytes) -> str:
    """UTF-8, or UTF-16 with a byte order mark as written by Windows PowerShell's ``>``."""
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return data.decode("utf-16")
    return data.decode("utf-8-sig")
