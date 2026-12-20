import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mapme.cli import main
from mapme.server import TraceStore, create_app

FIXTURES = Path(__file__).parent / "fixtures"
TRACE_TEXT = (FIXTURES / "deepseek_r1_tags.txt").read_text(encoding="utf-8")


class FakeTransport:
    def __init__(self, lines):
        self.lines = lines

    def __call__(self, method, url, body, headers, timeout):
        yield from self.lines


@pytest.fixture
def client() -> TestClient:
    stream = (FIXTURES / "ollama_stream.ndjson").read_text().splitlines()
    app = create_app(TraceStore(), transport=FakeTransport([s.encode() for s in stream]))
    return TestClient(app, base_url="http://localhost")


def imported(client) -> dict:
    r = client.post("/api/import", json={"text": TRACE_TEXT, "prompt": "17+25?"})
    assert r.status_code == 200, r.text
    return r.json()


def test_health(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok" and "disclaimer" in body


def test_import_returns_summaries_without_raw(client):
    t = imported(client)
    assert t["nodes"] and t["has_raw"] is True
    assert t["thinking"] == "" and all(n["span"] == [0, 0] for n in t["nodes"])
    assert client.get(f"/api/traces/{t['id']}").json()["id"] == t["id"]


def test_raw_text_requires_confirmation(client):
    t = imported(client)
    url = f"/api/traces/{t['id']}/nodes/n1/raw"
    assert client.get(url).status_code == 400
    r = client.get(url, params={"confirm": True})
    assert r.status_code == 200 and r.json()["text"] and "warning" in r.json()
    assert client.get(f"/api/traces/{t['id']}/nodes/nX/raw?confirm=true").status_code == 404


def test_patch_node_type_and_annotation(client):
    t = imported(client)
    r = client.patch(
        f"/api/traces/{t['id']}/nodes/n1",
        json={"type": "assumption", "annotations": [{"text": "key step", "label": "crucial"}]},
    )
    node = r.json()["nodes"][0]
    assert node["type"] == "assumption" and node["annotations"][0]["label"] == "crucial"


def test_exports(client):
    t = imported(client)
    base = f"/api/traces/{t['id']}/export"
    j = client.get(base, params={"format": "json"})
    assert j.headers["content-disposition"].endswith('.json"')
    assert json.loads(j.text)["thinking"] == ""
    assert json.loads(client.get(base, params={"format": "json", "include_raw": True}).text)[
        "thinking"
    ]
    assert client.get(base, params={"format": "csv"}).content[:2] == b"PK"
    assert b"<graphml" in client.get(base, params={"format": "graphml"}).content


def test_run_streams_sse_and_stores_trace(client):
    r = client.post(
        "/api/run", json={"adapter": "ollama", "model": "deepseek-r1:8b", "prompt": "5^2?"}
    )
    events = [b.split("\n") for b in r.text.strip().split("\n\n")]
    kinds = [e[0].removeprefix("event: ") for e in events]
    assert kinds == ["thinking", "thinking", "answer", "trace"]
    final = json.loads(events[-1][1].removeprefix("data: "))
    assert final["answer"] == "25" and final["thinking"] == ""
    assert client.get(f"/api/traces/{final['id']}").status_code == 200


def test_run_remote_refused_without_consent(client):
    r = client.post(
        "/api/run",
        json={
            "adapter": "openai",
            "model": "ergo",
            "prompt": "q",
            "base_url": "https://gpu.example.com/v1",
        },
    )
    assert r.status_code == 403


def test_security_host_and_origin_checks(client):
    assert client.get("/api/health", headers={"host": "evil.example"}).status_code == 400
    r = client.post("/api/import", json={"text": "x"}, headers={"origin": "https://evil.example"})
    assert r.status_code == 403
    r = client.post("/api/import", content="text=x", headers={"content-type": "text/plain"})
    assert r.status_code == 415


def test_store_keeps_limited_number_of_traces():
    store = TraceStore(limit=2)
    client = TestClient(create_app(store), base_url="http://localhost")
    ids = [imported(client)["id"] for _ in range(3)]
    assert client.get(f"/api/traces/{ids[0]}").status_code == 404
    assert client.get(f"/api/traces/{ids[2]}").status_code == 200


def test_cli_convert(tmp_path, capsys):
    out = tmp_path / "t.graphml"
    assert (
        main(["convert", str(FIXTURES / "gpt_oss_harmony.txt"), str(out), "--format", "graphml"])
        == 0
    )
    assert out.read_text(encoding="utf-8").startswith("<?xml")
    assert "steps written" in capsys.readouterr().out


def test_cli_refuses_non_local_host():
    assert main(["serve", "--host", "0.0.0.0"]) == 2


def test_report_exports(client):
    t = imported(client)
    base = f"/api/traces/{t['id']}/export"
    md = client.get(base, params={"format": "markdown"})
    assert md.headers["content-disposition"].endswith('.md"') and md.text.startswith("# MapMe")
    assert client.get(base, params={"format": "pdf"}).content.startswith(b"%PDF")
