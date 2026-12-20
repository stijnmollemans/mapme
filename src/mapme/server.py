"""Local HTTP API for the MapMe UI (spec §4, plan step 7).

Binds to localhost only. Server-Sent Events stream reasoning while a model runs. Raw reasoning is
never part of a normal response (N3): it has its own endpoint that requires ``confirm=true``.

Hardening for a localhost service: a Host-header allow-list (against DNS rebinding) and a check
that state-changing requests come from the app itself, not from another website (CSRF).
"""

from __future__ import annotations

import json
import uuid
from collections import OrderedDict
from collections.abc import Iterator
from importlib.resources import files
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from mapme import __version__
from mapme.adapters import OllamaAdapter, OpenAICompatAdapter, Think
from mapme.export import to_csv_zip, to_graphml, to_json
from mapme.net import RemoteNotAllowedError, Transport, http_transport
from mapme.parsers import ParseError, parse_any
from mapme.report import to_markdown, to_pdf
from mapme.segment import build_trace
from mapme.trace import DISCLAIMER, Annotation, NodeType, Trace

MAX_TRACES = 100
LOCAL_HOSTS = ["localhost", "127.0.0.1", "[::1]", "::1"]


class TraceStore:
    """In-memory store; nothing is written to disk unless the user exports (GDPR, N1)."""

    def __init__(self, limit: int = MAX_TRACES) -> None:
        self.limit = limit
        self._items: OrderedDict[str, Trace] = OrderedDict()

    def add(self, trace: Trace) -> str:
        trace_id = uuid.uuid4().hex[:12]
        self._items[trace_id] = trace
        while len(self._items) > self.limit:
            self._items.popitem(last=False)
        return trace_id

    def get(self, trace_id: str) -> Trace:
        try:
            return self._items[trace_id]
        except KeyError:
            raise HTTPException(404, "trace not found") from None


class ImportRequest(BaseModel):
    text: str = Field(max_length=5_000_000)
    prompt: str = ""


class RunRequest(BaseModel):
    adapter: Literal["ollama", "openai"]
    model: str
    prompt: str
    base_url: str | None = None
    think: Think = True
    reasoning_effort: Literal["low", "medium", "high"] | None = None
    allow_remote: bool = False
    api_key: str | None = Field(default=None, repr=False)


class NodePatch(BaseModel):
    type: NodeType | None = None
    annotations: list[Annotation] | None = None


def view(trace_id: str, trace: Trace) -> dict[str, Any]:
    """Trace as shown in the UI: summaries only, no raw reasoning (N3)."""
    data = json.loads(trace.to_json(include_raw=False))
    data["id"] = trace_id
    data["has_raw"] = bool(trace.thinking)
    return data


def _adapter(req: RunRequest, transport: Transport):
    common = {"model": req.model, "allow_remote": req.allow_remote, "transport": transport}
    if req.base_url:
        common["base_url"] = req.base_url
    if req.adapter == "ollama":
        return OllamaAdapter(think=req.think, **common)
    return OpenAICompatAdapter(api_key=req.api_key, reasoning_effort=req.reasoning_effort, **common)


def _mapme_export(text: str) -> Trace | None:
    """A MapMe JSON export is reloaded as is, annotations and corrections included (F8)."""
    stripped = text.strip()
    if not stripped.startswith("{") or '"mapme.trace/' not in stripped[:2000]:
        return None
    try:
        return Trace.from_json(stripped)  # validated against the trace schema (N8)
    except ValueError as e:
        raise HTTPException(422, f"invalid MapMe export: {e}") from None


def _sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def create_app(
    store: TraceStore | None = None,
    ui_dir: Path | None = None,
    transport: Transport = http_transport,
) -> FastAPI:
    store = store or TraceStore()
    app = FastAPI(title="MapMe", version=__version__, docs_url="/api/docs", redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=LOCAL_HOSTS)

    @app.middleware("http")
    async def same_origin_only(request: Request, call_next):
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            origin = request.headers.get("origin")
            if origin is not None and _host(origin) not in LOCAL_HOSTS:
                return JSONResponse({"detail": "cross-origin request refused"}, status_code=403)
            if "application/json" not in request.headers.get("content-type", ""):
                return JSONResponse({"detail": "JSON body required"}, status_code=415)
        return await call_next(request)

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__, "disclaimer": DISCLAIMER}

    @app.get("/api/models")
    def models(
        adapter: Literal["ollama", "openai"],
        base_url: str | None = None,
        allow_remote: bool = False,
    ) -> list[str]:
        req = RunRequest(
            adapter=adapter, model="", prompt="", base_url=base_url, allow_remote=allow_remote
        )
        try:
            return _adapter(req, transport).list_models()
        except RemoteNotAllowedError as e:
            raise HTTPException(403, str(e)) from None
        except OSError as e:
            raise HTTPException(502, f"server not reachable: {e.__class__.__name__}") from None

    @app.post("/api/import")
    def import_trace(req: ImportRequest) -> dict[str, Any]:
        exported = _mapme_export(req.text)
        if exported is not None:
            return view(store.add(exported), exported)
        try:
            raw = parse_any(req.text)
        except ParseError as e:
            raise HTTPException(422, str(e)) from None
        trace = build_trace(raw, prompt=req.prompt, adapter="import")
        return view(store.add(trace), trace)

    @app.post("/api/run")
    def run(req: RunRequest) -> StreamingResponse:
        try:
            adapter = _adapter(req, transport)
        except (RemoteNotAllowedError, ValueError) as e:
            raise HTTPException(
                403 if isinstance(e, RemoteNotAllowedError) else 422, str(e)
            ) from None

        def events() -> Iterator[str]:
            try:
                for delta in adapter.stream(req.prompt):
                    yield _sse(delta.kind, {"text": delta.text})
                trace = adapter.to_trace(req.prompt)
                yield _sse("trace", view(store.add(trace), trace))
            except Exception as e:  # noqa: BLE001 - report to the UI, never leak the API key
                yield _sse("error", {"message": f"{e.__class__.__name__}: {e}"})

        return StreamingResponse(events(), media_type="text/event-stream")

    @app.get("/api/traces/{trace_id}")
    def get_trace(trace_id: str) -> dict[str, Any]:
        return view(trace_id, store.get(trace_id))

    @app.get("/api/traces/{trace_id}/nodes/{node_id}/raw")
    def raw_text(trace_id: str, node_id: str, confirm: bool = False) -> dict[str, str]:
        if not confirm:
            raise HTTPException(400, "raw reasoning requires explicit confirmation (confirm=true)")
        trace = store.get(trace_id)
        if node_id not in {n.id for n in trace.nodes}:
            raise HTTPException(404, "node not found")
        return {
            "warning": "Ruwe redeneertekst kan schadelijke inhoud of systeeminstructies bevatten.",
            "text": trace.raw_text(node_id),
        }

    @app.patch("/api/traces/{trace_id}/nodes/{node_id}")
    def patch_node(trace_id: str, node_id: str, patch: NodePatch) -> dict[str, Any]:
        trace = store.get(trace_id)
        node = next((n for n in trace.nodes if n.id == node_id), None)
        if node is None:
            raise HTTPException(404, "node not found")
        if patch.type is not None:
            node.type = patch.type
        if patch.annotations is not None:
            node.annotations = patch.annotations
        return view(trace_id, trace)

    @app.get("/api/traces/{trace_id}/export")
    def export(
        trace_id: str,
        format: Literal["json", "csv", "graphml", "markdown", "pdf"],
        include_raw: bool = False,
    ) -> Response:
        trace = store.get(trace_id)
        name = f"mapme-{trace_id}"
        if format == "json":
            body, media, ext = to_json(trace, include_raw=include_raw), "application/json", "json"
        elif format == "graphml":
            body, media, ext = (
                to_graphml(trace, include_raw=include_raw),
                "application/xml",
                "graphml",
            )
        elif format == "markdown":
            body, media, ext = to_markdown(trace, include_raw=include_raw), "text/markdown", "md"
        elif format == "pdf":
            body, media, ext = to_pdf(trace, include_raw=include_raw), "application/pdf", "pdf"
        else:
            body, media, ext = to_csv_zip(trace, include_raw=include_raw), "application/zip", "zip"
        headers = {"Content-Disposition": f'attachment; filename="{name}.{ext}"'}
        return Response(body, media_type=media, headers=headers)

    static = ui_dir or Path(str(files("mapme"))) / "ui"
    if static.is_dir():
        app.mount("/", StaticFiles(directory=static, html=True), name="ui")
    return app


def _host(origin: str) -> str:
    return urlparse(origin).hostname or ""
