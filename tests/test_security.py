"""Security regressions found in the review of 2026-12-22 (failing-first, see CLAUDE.md)."""

import csv
import io
import json
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mapme.adapters import OpenAICompatAdapter
from mapme.export import _csv
from mapme.internals.graph import AttributionGraph
from mapme.load import load_trace
from mapme.net import http_transport
from mapme.parsers import ParseError
from mapme.report import to_markdown
from mapme.server import create_app

GRAPH = Path(__file__).parent / "fixtures" / "internals" / "qwen3_capital.json"
SECRET = "sk-very-secret"


@pytest.fixture
def client():
    return TestClient(create_app(), base_url="http://localhost:8765")


@pytest.fixture
def serve():
    """Start small HTTP servers that record what they receive."""
    servers = []

    def start(host="127.0.0.1", redirect_to=None):
        seen = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                body = self.rfile.read(int(self.headers.get("content-length") or 0))
                seen.append((self.path, self.headers.get("authorization"), body))
                self.send_response(302 if redirect_to else 200)
                if redirect_to:
                    self.send_header("location", redirect_to)
                self.end_headers()
                self.wfile.write(b"{}")

            do_POST = do_GET

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer((host, 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        return f"http://{host}:{server.server_port}", seen

    yield start
    for s in servers:
        s.shutdown()
        s.server_close()


# --- outgoing requests (N1) ---


@pytest.mark.parametrize(("method", "body"), [("GET", None), ("POST", b"{}")])
def test_redirect_does_not_carry_the_api_key_to_another_server(serve, method, body):
    other, stolen = serve()
    first, _ = serve(redirect_to=f"{other}/stolen")
    with pytest.raises(OSError):
        list(http_transport(method, first, body, {"Authorization": f"Bearer {SECRET}"}, 5))
    assert stolen == []


def test_local_requests_do_not_go_through_a_proxy(serve, monkeypatch):
    local, received = serve()
    proxy, leaked = serve()
    for name in ("no_proxy", "NO_PROXY", "HTTP_PROXY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("http_proxy", proxy)
    monkeypatch.setattr(urllib.request, "_opener", None)
    list(http_transport("POST", f"{local}/api/chat", b"private question", {}, 5))
    assert leaked == []
    assert received[0][2] == b"private question"


# --- API key ---


def test_api_key_is_trimmed_and_never_shown_in_an_error(client):
    assert OpenAICompatAdapter(model="m", api_key=f" {SECRET}\n").api_key == SECRET
    r = client.post(
        "/api/run",
        json={"adapter": "openai", "model": "m", "prompt": "q", "api_key": f"{SECRET}\nX: y"},
    )
    assert r.status_code == 422 and SECRET not in r.text


def test_validation_errors_do_not_repeat_the_request(client):
    r = client.post("/api/run", json={"adapter": "openai", "model": "m", "api_key": SECRET})
    assert r.status_code == 422 and "prompt" in r.text
    assert SECRET not in r.text


# --- requests from other websites ---


@pytest.mark.parametrize(
    "headers",
    [
        {"origin": "http://localhost:3000"},
        {"origin": "null"},
        {"sec-fetch-site": "same-site", "origin": "http://localhost:3000"},
        {"sec-fetch-site": "cross-site"},
    ],
)
def test_other_sites_cannot_use_the_api(client, headers):
    assert client.post("/api/import", json={"text": "x"}, headers=headers).status_code == 403
    # A GET can make MapMe contact any address, so an <img> on a website must not reach it.
    r = client.get(
        "/api/models",
        params={"adapter": "ollama", "base_url": "http://127.0.0.1:1"},
        headers=headers,
    )
    assert r.status_code == 403


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"origin": "http://localhost:8765"},
        {"sec-fetch-site": "none"},
        # The Vite dev server proxies /api: another Origin, but same-origin to the browser.
        {"sec-fetch-site": "same-origin", "origin": "http://localhost:5173"},
    ],
)
def test_the_app_itself_can_use_the_api(client, headers):
    assert client.post("/api/import", json={"text": "x"}, headers=headers).status_code == 200


def test_responses_carry_security_headers(client):
    r = client.get("/api/traces")
    assert r.headers["cache-control"] == "no-store"  # no reasoning in the browser's disk cache
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["referrer-policy"] == "no-referrer"
    csp = r.headers["content-security-policy"]
    assert "default-src 'self'" in csp and "frame-ancestors 'none'" in csp


def test_no_page_loads_code_from_a_cdn(client):
    assert "cdn." not in client.get("/api/docs").text


# --- raw reasoning (N3) ---


def test_import_error_does_not_quote_the_file():
    text = json.dumps({"schema": "mapme.trace/1", "thinking": ["RAW REASONING"]})
    with pytest.raises(ParseError) as e:
        load_trace(text)
    assert "RAW REASONING" not in str(e.value)


def test_redacted_graph_has_no_token_ids_or_unknown_fields():
    """Token ids turn back into the text with the public tokenizer."""
    data = json.loads(GRAPH.read_text(encoding="utf-8"))
    data["metadata"]["info"] = "RAW"
    data["extra"] = "RAW"
    data["qParams"]["supernodes"] = [["RAW", data["nodes"][0]["node_id"]]]
    for n in data["nodes"]:
        n["remoteClerp"] = "RAW"
        if n["feature_type"] == "embedding":
            n["clerp"] = "RAW"
    original = AttributionGraph.model_validate(data)
    redacted = original.redacted()
    assert "RAW" not in json.dumps(redacted.to_dict())
    text_nodes = {"embedding", "logit"}
    before = {n.node_id for n in original.nodes if n.feature_type in text_nodes}
    after = {n.node_id for n in redacted.nodes if n.feature_type in text_nodes}
    assert before and not before & after
    # Still a valid graph with the same structure.
    again = AttributionGraph.model_validate(redacted.to_dict())
    assert [x.weight for x in again.links] == [x.weight for x in original.links]
    assert [n.ctx_idx for n in again.nodes] == [n.ctx_idx for n in original.nodes]


# --- exports of untrusted content ---


def test_markdown_report_escapes_step_ids_of_an_imported_trace():
    evil = "n1\n```\n\n![x](http://evil.example/x.png)\n"
    trace = {
        "schema": "mapme.trace/1",
        "meta": {"model": "m", "adapter": "a"},
        "prompt": "",
        "thinking": "abc",
        "answer": "",
        "nodes": [{"id": evil, "type": "check", "span": [0, 3], "summary": "s"}],
        "edges": [{"source": evil, "target": evil, "type": "refers_to"}],
    }
    assert "evil.example" not in to_markdown(load_trace(json.dumps(trace)))


def test_csv_neutralises_a_formula_after_a_line_feed():
    rows = list(csv.reader(io.StringIO(_csv(["a"], [["\n=1+1"]]))))
    assert rows[1][0].startswith("'")
