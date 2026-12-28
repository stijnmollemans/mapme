"""Local HTTP API for the MapMe UI (spec §4, plan step 7).

Binds to localhost only. Server-Sent Events stream reasoning while a model runs. Raw reasoning is
never part of a normal response (N3): it has its own endpoint that requires ``confirm=true``.

Hardening for a localhost service: a Host-header allow-list (against DNS rebinding), a check that
API requests come from the app itself and not from another website (CSRF), and headers that keep
the page free of outside content and the browser's cache free of reasoning text.
"""

from __future__ import annotations

import http.client
import json
import queue
import threading
import uuid
from collections import OrderedDict
from collections.abc import Callable, Generator
from dataclasses import asdict
from importlib.resources import files
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlparse

import anyio
import anyio.to_thread
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from mapme import __version__
from mapme.adapters import OllamaAdapter, OpenAICompatAdapter, Think
from mapme.analysis import analysis_schema, to_analysis
from mapme.branch import Branch
from mapme.consistency import compare_answers
from mapme.critic import CriticError, OllamaCritic
from mapme.export import Format, to_csv_zip, to_graphml, to_json
from mapme.figures import trace_figures
from mapme.internals import attribute as attribution
from mapme.internals import labels, registry, step_influence
from mapme.internals.export import graph_to_csv_zip, graph_to_graphml, graph_to_json
from mapme.internals.importer import (
    MAX_IMPORT_CHARS,
    GraphImportError,
    parse_graph,
    target_of,
    unexplained_share,
)
from mapme.links import reasons
from mapme.load import load_series
from mapme.net import RemoteNotAllowedError, Transport, http_transport
from mapme.parsers import ParseError
from mapme.report import to_markdown, to_pdf
from mapme.signals import estimate_tokens, find_signals, is_complete
from mapme.summarise import (
    HeuristicSummariser,
    ModelUnavailableError,
    OllamaSummariser,
    shorten,
)
from mapme.trace import (
    AGENT_TYPES,
    DISCLAIMER,
    INTERNALS_DISCLAIMER,
    Annotation,
    InternalGraph,
    Internals,
    NodeType,
    Review,
    Trace,
)
from mapme.training import dataset_zip, judge_all

MAX_TRACES = 100
LOCAL_HOSTS = ["localhost", "127.0.0.1", "[::1]", "::1"]


SECURITY_HEADERS = {
    # Only our own files. Cytoscape adds a <style> element; no other site may frame the app.
    "Content-Security-Policy": (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
        "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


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

    def items(self) -> list[tuple[str, Trace]]:
        return list(self._items.items())

    def remove(self, trace_id: str) -> None:
        self.get(trace_id)
        del self._items[trace_id]


class GraphStore:
    """In-memory attribution graphs imported without a trace (spec-fase2 G1)."""

    def __init__(self, limit: int = MAX_TRACES) -> None:
        self.limit = limit
        self._items: OrderedDict[str, InternalGraph] = OrderedDict()

    def add(self, graph: InternalGraph) -> str:
        graph_id = uuid.uuid4().hex[:12]
        self._items[graph_id] = graph
        while len(self._items) > self.limit:
            self._items.popitem(last=False)
        return graph_id

    def get(self, graph_id: str) -> InternalGraph:
        try:
            return self._items[graph_id]
        except KeyError:
            raise HTTPException(404, "graph not found") from None

    def replace(self, graph_id: str, graph: InternalGraph) -> None:
        self.get(graph_id)
        self._items[graph_id] = graph


class GraphImportRequest(BaseModel):
    text: str = Field(max_length=MAX_IMPORT_CHARS)
    filename: str | None = Field(None, max_length=255)
    trace_id: str | None = None


def graph_view(graph_id: str, item: InternalGraph, *, redact: bool) -> dict[str, Any]:
    """Graph for the UI. Graphs attached to a trace hide token text by default (N3)."""
    graph = item.graph.redacted() if redact else item.graph
    return {
        "id": graph_id,
        "target": {**item.target.model_dump(mode="json"), **({"token": ""} if redact else {})},
        "unexplained": item.unexplained,
        "layers": graph.layers(),
        "disclaimer": INTERNALS_DISCLAIMER,
        "graph": graph.to_dict(),
    }


class InternalsRunRequest(BaseModel):
    model_id: str
    prompt: str = Field(min_length=1, max_length=4000)
    target: str | None = Field(None, max_length=200)
    confirm_download: bool = False


class StepInfluenceRequest(BaseModel):
    trace_id: str
    node_id: str
    model_id: str
    confirm_download: bool = False


class LabelsRequest(BaseModel):
    model_id: str
    consent: bool = False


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


class CheckRequest(BaseModel):
    model: str = Field(min_length=1, max_length=200)


class SummariesRequest(BaseModel):
    model: str | None = Field(None, max_length=200, description="None: the default summaries")


class BranchRequest(BaseModel):
    node_id: str
    model: str = Field(min_length=1, max_length=200)
    text: str = Field("", max_length=20_000, description="Replaces the step; empty: only redo it")


class CompareAnswersRequest(BaseModel):
    trace_ids: list[str] = Field(min_length=2, max_length=20)


class ReviewRequest(BaseModel):
    verdict: Literal["approved", "rejected"]
    reviewer: str = Field(max_length=120)
    remark: str = Field("", max_length=2000)


class NodePatch(BaseModel):
    type: NodeType | None = None
    annotations: list[Annotation] | None = None


def view(trace_id: str, trace: Trace) -> dict[str, Any]:
    """Trace as shown in the UI: summaries only, no raw reasoning (N3)."""
    data = json.loads(trace.to_json(include_raw=False))
    data["id"] = trace_id
    data["has_raw"] = bool(trace.thinking)
    data["signals"] = [s.to_dict() for s in find_signals(trace)]
    data["signals_complete"] = is_complete(trace)
    if figures := trace_figures(trace):
        data["figures"] = asdict(figures)
    found = reasons(trace)
    for shown, edge in zip(data["edges"], trace.edges, strict=True):  # spec-verbanden V5
        if reason := found.get((edge.source, edge.target)):
            shown |= asdict(reason)
    if trace.thinking:  # F6: where a step sits and how long it is, without its text
        for shown, node in zip(data["nodes"], trace.nodes, strict=True):
            shown["position"] = round(node.span[0] / len(trace.thinking), 4)
            shown["tokens_estimate"] = estimate_tokens(trace.raw_text(node.id))
    return data


def _adapter(req: RunRequest, transport: Transport):
    common = {"model": req.model, "allow_remote": req.allow_remote, "transport": transport}
    if req.base_url:
        common["base_url"] = req.base_url
    if req.adapter == "ollama":
        return OllamaAdapter(think=req.think, **common)
    return OpenAICompatAdapter(api_key=req.api_key, reasoning_effort=req.reasoning_effort, **common)


class ClosingStream(StreamingResponse):
    """Closes its generator as soon as the client is gone.

    Starlette leaves a synchronous generator open after a disconnect. The model behind it would
    then keep computing after the user pressed Stop.
    """

    def __init__(self, events: Generator[str]) -> None:
        self._events = events
        super().__init__(events, media_type="text/event-stream")

    async def __call__(self, scope, receive, send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            with anyio.CancelScope(shield=True):
                await anyio.to_thread.run_sync(self._events.close)


def _sse(event: str, data: Any) -> str:
    # ASCII only: half an emoji at the end of a chunk cannot be sent as UTF-8.
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def create_app(
    store: TraceStore | None = None,
    graphs: GraphStore | None = None,
    ui_dir: Path | None = None,
    transport: Transport = http_transport,
) -> FastAPI:
    store = store or TraceStore()
    graphs = graphs or GraphStore()
    app = FastAPI(
        title="MapMe", version=__version__, docs_url=None, redoc_url=None
    )  # docs need a CDN (N1)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=LOCAL_HOSTS)

    @app.middleware("http")
    async def protect(request: Request, call_next):
        response = _refusal(request) or await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"  # keeps reasoning off the disk (GDPR)
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_request: Request, e: RequestValidationError) -> JSONResponse:
        """Like FastAPI's own answer, without the input: that can hold a key or raw text."""
        errors = [{k: err[k] for k in ("type", "loc", "msg")} for err in e.errors()]
        return JSONResponse({"detail": errors}, status_code=422)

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
            source = _adapter(req, transport)
        except RemoteNotAllowedError as e:
            raise HTTPException(403, str(e)) from None
        except ValueError as e:
            raise HTTPException(422, str(e)) from None
        try:
            return source.list_models()
        except OSError as e:
            raise HTTPException(502, f"server not reachable: {e.__class__.__name__}") from None
        except (http.client.HTTPException, ValueError, KeyError, TypeError, AttributeError):
            raise HTTPException(502, "server gave an unexpected reply") from None

    @app.post("/api/import")
    def import_trace(req: ImportRequest) -> dict[str, Any]:
        try:
            runs = load_series(req.text, prompt=req.prompt)
        except ParseError as e:
            raise HTTPException(422, str(e)) from None
        traces = [r.trace for r in runs if r.trace]
        if not traces:
            raise HTTPException(422, f"none of the {len(runs)} runs can be read: {runs[0].error}")
        if len(traces) > store.limit:
            raise HTTPException(
                422,
                f"this holds {len(traces)} runs and the app keeps {store.limit}; "
                "use `mapme analyse` to check them all",
            )
        # The list of earlier traces starts with the newest, so the first run goes in last.
        ids = [store.add(trace) for trace in reversed(traces)]
        shown = view(ids[-1], traces[0])
        if len(runs) > 1:
            shown["series"] = {"opened": len(traces), "failed": len(runs) - len(traces)}
        return shown

    @app.post("/api/internals/import")
    def import_graph(req: GraphImportRequest) -> dict[str, Any]:
        """Read a circuit-tracer JSON graph; JSON only, never pickle (G1, M3)."""
        trace = store.get(req.trace_id) if req.trace_id else None
        try:
            graph = parse_graph(req.text, req.filename)
        except GraphImportError as e:
            raise HTTPException(422, str(e)) from None
        item = InternalGraph(
            target=target_of(graph), unexplained=unexplained_share(graph), graph=graph
        )
        if trace is None:
            return graph_view(graphs.add(item), item, redact=False)
        internals = trace.internals or Internals()
        internals.graphs.append(item)
        trace.internals = internals
        trace.update_schema()
        return {
            "trace": view(req.trace_id, trace),
            **graph_view(f"{req.trace_id}:{len(internals.graphs) - 1}", item, redact=True),
        }

    def resolve(graph_id: str) -> tuple[InternalGraph, bool]:
        """Standalone graph, or ``<trace_id>:<index>`` for one attached to a trace."""
        trace_id, sep, index = graph_id.partition(":")
        if not sep:
            return graphs.get(graph_id), False
        internals = store.get(trace_id).internals
        if internals is None or not index.isdigit() or int(index) >= len(internals.graphs):
            raise HTTPException(404, "graph not found")
        return internals.graphs[int(index)], True

    @app.get("/api/internals/models")
    def internals_models() -> dict[str, Any]:
        """Models for local attribution (G2). Nothing is downloaded here (M4)."""
        return {
            "extra_installed": registry.extra_installed(),
            "install_hint": 'pip install "mapme[internals]"',
            "models": [m.to_dict() for m in registry.MODELS],
        }

    @app.post("/api/internals/run")
    def internals_run(req: InternalsRunRequest) -> StreamingResponse:
        """Local attribution as SSE: stage events, then the graph (G2, G3, M2).

        Closing the connection cancels the run at the next stage boundary.
        """
        try:
            registry.get(req.model_id)
        except KeyError:
            raise HTTPException(404, "unknown model") from None
        if not registry.extra_installed():
            raise HTTPException(501, 'installeer de uitbreiding: pip install "mapme[internals]"')
        if not req.confirm_download:
            raise HTTPException(400, "download requires explicit confirmation (M4)")
        opts = attribution.RunOptions(model_id=req.model_id, prompt=req.prompt, target=req.target)

        def done(item: InternalGraph) -> tuple[str, Any]:
            return "graph", graph_view(graphs.add(item), item, redact=False)

        return ClosingStream(_run_events(opts, done))

    @app.post("/api/internals/step-influence")
    def step_influence_run(req: StepInfluenceRequest) -> StreamingResponse:
        """G5/G6: internal influence of earlier steps on a step, compared with the text."""
        trace = store.get(req.trace_id)
        try:
            form = registry.get(req.model_id).chat_form
            step_influence.context_for_step(trace, req.node_id)  # KeyError for an unknown step
        except KeyError:
            raise HTTPException(404, "unknown model or step") from None
        if not trace.thinking:
            raise HTTPException(422, "stapinvloed vraagt de ruwe tekst, en die ontbreekt")
        if trace.is_agent_run:
            raise HTTPException(422, "stapinvloed werkt nog niet voor een gesprek met een agent")
        context = step_influence.chat_context(trace, req.node_id, form)
        if not registry.extra_installed():
            raise HTTPException(501, 'installeer de uitbreiding: pip install "mapme[internals]"')
        if not req.confirm_download:
            raise HTTPException(400, "download requires explicit confirmation (M4)")
        opts = attribution.RunOptions(
            model_id=req.model_id,
            prompt=context.text,
            target_last_token=True,
            step_id=req.node_id,
            target_char=context.target,
            without=context.without,
        )

        def done(item: InternalGraph) -> tuple[str, Any]:
            tokens = item.graph.metadata.prompt_tokens
            steps = step_influence.token_steps(tokens, context.text, context.segments)
            shares = step_influence.step_shares(item.graph, steps)
            internals = trace.internals or Internals()
            internals.graphs.append(item)
            internals.step_influence[req.node_id] = shares
            internals.step_effects.pop(req.node_id, None)  # of an earlier run
            if item.effect is not None:
                internals.step_effects[req.node_id] = item.effect
            trace.internals = internals
            trace.update_schema()
            return "influence", {
                "trace": view(req.trace_id, trace),
                "node_id": req.node_id,
                "graph_id": f"{req.trace_id}:{len(internals.graphs) - 1}",
                "model": req.model_id,
                "comparison": step_influence.compare(trace, req.node_id, shares),
            }

        return ClosingStream(_run_events(opts, done))

    @app.post("/api/internals/graphs/{graph_id}/labels")
    def graph_labels(graph_id: str, req: LabelsRequest) -> dict[str, Any]:
        """G7: Neuronpedia labels, only with consent. Sends model id, layer and index only."""
        if not req.consent:
            raise HTTPException(400, "labels require explicit consent (G7, M4)")
        try:
            model = registry.get(req.model_id)
        except KeyError:
            raise HTTPException(404, "unknown model") from None
        item, redact = resolve(graph_id)
        try:
            found = labels.fetch_labels(model, labels.feature_refs(item.graph), transport)
        except labels.LabelsUnavailableError as e:
            raise HTTPException(422, str(e)) from None
        updated = item.model_copy(update={"graph": labels.apply_labels(item.graph, found)})
        trace_id, sep, index = graph_id.partition(":")
        if sep:
            store.get(trace_id).internals.graphs[int(index)] = updated
        else:
            graphs.replace(graph_id, updated)
        return {"labelled": len(found), **graph_view(graph_id, updated, redact=redact)}

    @app.get("/api/internals/graphs/{graph_id}")
    def get_graph(graph_id: str) -> dict[str, Any]:
        item, redact = resolve(graph_id)
        return graph_view(graph_id, item, redact=redact)

    @app.get("/api/internals/graphs/{graph_id}/export")
    def export_graph(
        graph_id: str, format: Literal["json", "csv", "graphml"], include_raw: bool = False
    ) -> Response:
        """G8. Graphs attached to a trace leave token text out unless include_raw (N3)."""
        item, redact = resolve(graph_id)
        if redact and not include_raw:
            item = item.model_copy(
                update={
                    "graph": item.graph.redacted(),
                    "target": item.target.model_copy(update={"token": ""}),
                }
            )
        if format == "json":
            body, media, ext = graph_to_json(item), "application/json", "json"
        elif format == "graphml":
            body, media, ext = graph_to_graphml(item), "application/xml", "graphml"
        else:
            body, media, ext = graph_to_csv_zip(item), "application/zip", "zip"
        name = f"mapme-graaf-{graph_id.replace(':', '-')}.{ext}"
        return Response(
            body,
            media_type=media,
            headers={"Content-Disposition": f'attachment; filename="{name}"'},
        )

    @app.post("/api/run")
    def run(req: RunRequest) -> StreamingResponse:
        try:
            adapter = _adapter(req, transport)
        except (RemoteNotAllowedError, ValueError) as e:
            raise HTTPException(
                403 if isinstance(e, RemoteNotAllowedError) else 422, str(e)
            ) from None

        def events() -> Generator[str]:
            try:
                for delta in adapter.stream(req.prompt):
                    yield _sse(delta.kind, {"text": delta.text})
                trace = adapter.to_trace(req.prompt)
                yield _sse("trace", view(store.add(trace), trace))
            except Exception as e:  # noqa: BLE001 - report to the UI, never leak the API key
                yield _sse("error", {"message": f"{e.__class__.__name__}: {e}"})

        return ClosingStream(events())

    @app.get("/api/traces")
    def list_traces() -> list[dict[str, Any]]:
        """H6: traces still in memory, newest first, so a reloaded page can reopen them."""
        return [
            {
                "id": trace_id,
                "model": t.meta.model,
                "prompt": shorten(t.prompt),
                "steps": len(t.nodes),
                "created": t.meta.created.isoformat(),
            }
            for trace_id, t in reversed(store.items())
        ]

    @app.post("/api/compare-answers")
    def compare_runs(req: CompareAnswersRequest) -> dict[str, Any]:
        """H11: do several runs of one question reach the same outcome?"""
        ids = list(dict.fromkeys(req.trace_ids))
        groups, unclear = compare_answers([(i, store.get(i)) for i in ids])
        return {"groups": [asdict(g) for g in groups], "unclear": unclear}

    @app.delete("/api/traces/{trace_id}")
    def delete_trace(trace_id: str) -> dict[str, str]:
        """H6: erase a trace, its raw text and its attached graphs from memory (GDPR)."""
        store.remove(trace_id)
        return {"deleted": trace_id}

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
        before = node.model_copy()
        if patch.type not in (None, node.type) and {patch.type, node.type} & AGENT_TYPES:
            raise HTTPException(
                422, "een bericht, toolaanroep of toolresultaat kan niet van type veranderen"
            )
        if patch.type is not None:
            node.type = patch.type
        if patch.annotations is not None:
            node.annotations = patch.annotations
        if node != before:
            trace.steps_changed()
        return view(trace_id, trace)

    @app.put("/api/traces/{trace_id}/review")
    def set_review(trace_id: str, req: ReviewRequest) -> dict[str, Any]:
        """K1: approve or reject the analysis. The date is the clock of this computer."""
        trace = store.get(trace_id)
        reviewer = " ".join(req.reviewer.split())
        if not reviewer:
            raise HTTPException(422, "vul de naam van de beoordelaar in")
        trace.review = Review(verdict=req.verdict, reviewer=reviewer, remark=req.remark.strip())
        trace.update_schema()
        return view(trace_id, trace)

    @app.delete("/api/traces/{trace_id}/review")
    def withdraw_review(trace_id: str) -> dict[str, Any]:
        """K1: withdraw the review; the name goes with it (GDPR)."""
        trace = store.get(trace_id)
        trace.review = None
        trace.update_schema()
        return view(trace_id, trace)

    @app.post("/api/traces/{trace_id}/summaries")
    def summarise_steps(trace_id: str, req: SummariesRequest) -> StreamingResponse:
        """H10: rewrite the summaries with a local model, or restore the default ones.

        Only the local Ollama: the raw text of every step goes to the model (N1, N3). The trace
        changes when all steps are done, so stopping halfway leaves it as it was.
        """
        trace = store.get(trace_id)
        if not trace.thinking:
            raise HTTPException(
                422, "zonder ruwe tekst zijn er geen nieuwe samenvattingen mogelijk"
            )
        summarise = HeuristicSummariser()
        if req.model:
            summarise = OllamaSummariser(req.model, timeout=120.0, transport=transport)
            try:
                summarise.check()
            except RemoteNotAllowedError as e:
                raise HTTPException(403, str(e)) from None
            except ModelUnavailableError as e:
                raise HTTPException(502, str(e)) from None

        nodes = [n for n in trace.nodes if n.tool is None]  # a tool keeps its own short form

        def events() -> Generator[str]:
            found = {}
            for i, node in enumerate(nodes):
                yield _sse("progress", {"done": i, "total": len(nodes)})
                found[node.id] = summarise(trace.raw_text(node.id))
            if any((n.summary, n.summary_source) != found[n.id] for n in nodes):
                trace.steps_changed()
            for node in nodes:
                node.summary, node.summary_source = found[node.id]
            yield _sse("trace", view(trace_id, trace))

        return ClosingStream(events())

    @app.post("/api/traces/{trace_id}/check")
    def check_with_model(trace_id: str, req: CheckRequest) -> StreamingResponse:
        """E10: a model in the local Ollama looks for the first wrong step."""
        trace = store.get(trace_id)
        critic = OllamaCritic(req.model.strip(), transport=transport)
        try:
            critic.accepts(trace)
            critic.check()
        except CriticError as e:
            raise HTTPException(422, str(e)) from None
        except RemoteNotAllowedError as e:
            raise HTTPException(403, str(e)) from None
        except ModelUnavailableError as e:
            raise HTTPException(502, str(e)) from None

        def events() -> Generator[str]:
            work = critic.examine(trace)
            try:
                yield _sse("progress", {"parts": 0})
                while True:
                    try:
                        parts = next(work)
                    except StopIteration as done:
                        trace.check = done.value
                        break
                    if parts % 10 == 0:
                        yield _sse("progress", {"parts": parts})
                trace.update_schema()
                yield _sse("trace", view(trace_id, trace))
            except (CriticError, OSError, http.client.HTTPException) as e:
                yield _sse("error", {"message": str(e)})
            finally:
                work.close()  # stops the model when the user presses Stop

        return ClosingStream(events())

    @app.delete("/api/traces/{trace_id}/check")
    def forget_check(trace_id: str) -> dict[str, Any]:
        trace = store.get(trace_id)
        trace.check = None
        trace.update_schema()
        return view(trace_id, trace)

    @app.post("/api/traces/{trace_id}/branch")
    def branch_from_step(trace_id: str, req: BranchRequest) -> StreamingResponse:
        """J4, J5: let a local model reason on from a step; the original trace stays as it is."""
        trace = store.get(trace_id)
        if req.node_id not in {n.id for n in trace.nodes}:
            raise HTTPException(404, "node not found")
        if trace.is_agent_run:
            raise HTTPException(422, "'wat als' werkt nog niet voor een gesprek met een agent")
        if not trace.thinking:
            raise HTTPException(422, "zonder ruwe tekst kan een model niet verder redeneren")
        if not trace.prompt.strip():
            raise HTTPException(422, "zonder de vraag kan een model niet verder redeneren")
        branch = Branch(trace, req.node_id, req.model.strip(), req.text, transport=transport)
        try:
            branch.prepare()
        except RemoteNotAllowedError as e:
            raise HTTPException(403, str(e)) from None
        except ModelUnavailableError as e:
            raise HTTPException(502, str(e)) from None
        except ValueError as e:
            raise HTTPException(422, str(e)) from None

        def events() -> Generator[str]:
            try:
                for delta in branch.stream():
                    yield _sse(delta.kind, {"text": delta.text})
                variant = branch.to_trace(trace_id)
                yield _sse("trace", view(store.add(variant), variant))
            except Exception as e:  # noqa: BLE001 - report to the UI
                yield _sse("error", {"message": f"{e.__class__.__name__}: {e}"})

        return ClosingStream(events())

    @app.get("/api/dataset")
    def dataset(include_raw: bool = False) -> Response:
        """T6: every trace in memory as test results, and as training data with include_raw (N3)."""
        body = dataset_zip(judge_all(store.items()), include_raw=include_raw)
        headers = {"Content-Disposition": 'attachment; filename="mapme-tests.zip"'}
        return Response(body, media_type="application/zip", headers=headers)

    @app.get("/api/schema/analysis")
    def schema() -> dict[str, Any]:
        """JSON Schema of the analysis export, also available offline."""
        return analysis_schema()

    @app.get("/api/traces/{trace_id}/export")
    def export(
        trace_id: str,
        format: Format,
        include_raw: bool = False,
    ) -> Response:
        trace = store.get(trace_id)
        name = f"mapme-{trace_id}"
        if format == "analysis":
            body, media = to_analysis(trace, include_raw=include_raw), "application/json"
            ext = "analysis.json"
        elif format == "json":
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

    static = ui_dir or interface_dir()
    if static.is_dir():
        app.mount("/", StaticFiles(directory=static, html=True), name="ui")
    return app


def interface_dir() -> Path:
    """The built web interface; it does not exist in an installation from the source code."""
    return Path(str(files("mapme"))) / "ui"


def _run_events(
    opts: attribution.RunOptions, done: Callable[[InternalGraph], tuple[str, Any]]
) -> Generator[str]:
    """Run ``compute`` in a worker thread and relay its progress as SSE."""
    events: queue.Queue[tuple[str, Any]] = queue.Queue()
    cancel = threading.Event()

    def work() -> None:
        try:
            item = attribution.compute(opts, lambda s: events.put(("stage", s)), cancel)
            events.put(("done", item))
        except Exception as e:  # noqa: BLE001 - reported to the UI
            events.put(("error", f"{e.__class__.__name__}: {e}"))

    threading.Thread(target=work, daemon=True).start()
    try:
        while True:
            try:
                kind, value = events.get(timeout=2)
            except queue.Empty:
                yield ": keep-alive\n\n"  # lets the server notice a closed connection
                continue
            if kind == "stage":
                yield _sse("stage", {"stage": value})
            elif kind == "error":
                yield _sse("error", {"message": value})
                return
            else:
                yield _sse(*done(value))
                return
    finally:
        cancel.set()  # no-op after success; stops a run whose client went away


def _refusal(request: Request) -> JSONResponse | None:
    """Refuse API requests that another website, or another local web app, makes (CSRF).

    GET counts too: ``/api/models`` contacts the address it is given.
    """
    if not request.url.path.startswith("/api/"):
        return None
    site = request.headers.get("sec-fetch-site")
    origin = request.headers.get("origin")
    if site is not None:  # set by the browser; a page cannot change it
        own = site in {"same-origin", "none"}
    else:
        own = origin is None or urlparse(origin).netloc == request.headers.get("host")
    if not own:
        return JSONResponse({"detail": "cross-origin request refused"}, status_code=403)
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        if "application/json" not in request.headers.get("content-type", ""):
            return JSONResponse({"detail": "JSON body required"}, status_code=415)
    return None
