"""Five end-to-end scenarios across models, languages, formats and edge cases.

Each scenario drives the real FastAPI app (streaming run or import), then checks the graph,
the N3 privacy rule, every export format and the JSON round trip. Only the network is faked.
"""

from __future__ import annotations

import csv
import io
import json
import re
import time
import zipfile
from xml.etree import ElementTree

import pytest
from fastapi.testclient import TestClient

from mapme.server import TraceStore, create_app

FORMATS = ("json", "csv", "graphml", "markdown", "pdf")


class Transport:
    """Replays a recorded HTTP stream and remembers the requests."""

    def __init__(self, lines: list[bytes]):
        self.lines = lines
        self.urls: list[str] = []

    def __call__(self, method, url, body, headers, timeout):
        self.urls.append(url)
        yield from self.lines


def app_with(lines: list[bytes] | None = None) -> tuple[TestClient, Transport]:
    transport = Transport(lines or [])
    app = create_app(TraceStore(), transport=transport)
    return TestClient(app, base_url="http://localhost"), transport


def ollama_stream(model: str, thinking: str, answer: str, chunk: int = 7) -> list[bytes]:
    parts = [thinking[i : i + chunk] for i in range(0, len(thinking), chunk)]
    lines = [
        {"model": model, "message": {"thinking": p, "content": ""}, "done": False} for p in parts
    ]
    lines.append({"model": model, "message": {"content": answer}, "done": True})
    return [json.dumps(x, ensure_ascii=False).encode() for x in lines]


def openai_stream(model: str, reasoning: str, answer: str, chunk: int = 5) -> list[bytes]:
    out = []
    for i in range(0, len(reasoning), chunk):
        delta = {"reasoning_content": reasoning[i : i + chunk]}
        out.append({"model": model, "choices": [{"index": 0, "delta": delta}]})
    out.append({"model": model, "choices": [{"index": 0, "delta": {"content": answer}}]})
    lines = [f"data: {json.dumps(x, ensure_ascii=False)}".encode() for x in out]
    return [*lines, b"data: [DONE]"]


def run(client: TestClient, **params) -> tuple[list[tuple[str, dict]], dict]:
    r = client.post("/api/run", json=params)
    assert r.status_code == 200, r.text
    events = []
    for block in r.text.strip().split("\n\n"):
        name = block.split("\n")[0].removeprefix("event: ")
        data = json.loads(block.split("\n", 1)[1].removeprefix("data: "))
        events.append((name, data))
    assert events[-1][0] == "trace", events[-1]
    return events, events[-1][1]


def exports(client: TestClient, trace_id: str, include_raw: bool = False) -> dict[str, bytes]:
    flag = "&include_raw=true" if include_raw else ""
    out = {}
    for fmt in FORMATS:
        r = client.get(f"/api/traces/{trace_id}/export?format={fmt}{flag}")
        assert r.status_code == 200, (fmt, r.text)
        out[fmt] = r.content
    return out


def as_text(files: dict[str, bytes]) -> dict[str, str]:
    """Readable text of each export (CSV zip unpacked; PDF as raw bytes)."""
    text = {k: v.decode("utf-8", "replace") for k, v in files.items() if k not in ("csv", "pdf")}
    with zipfile.ZipFile(io.BytesIO(files["csv"])) as z:
        text["csv"] = "\n".join(z.read(n).decode("utf-8-sig") for n in z.namelist())
    text["pdf"] = files["pdf"].decode("latin-1")
    return text


def check_exports_valid(files: dict[str, bytes]) -> None:
    json.loads(files["json"])
    ElementTree.fromstring(files["graphml"])
    assert files["pdf"].startswith(b"%PDF") and files["pdf"].rstrip().endswith(b"%%EOF")
    assert "```mermaid" in files["markdown"].decode()
    with zipfile.ZipFile(io.BytesIO(files["csv"])) as z:
        # figures.csv is only there when the answer holds figures (spec-fase4 J3)
        assert set(z.namelist()) - {"figures.csv"} == {"edges.csv", "meta.csv", "nodes.csv"}
        list(csv.reader(io.StringIO(z.read("nodes.csv").decode("utf-8-sig"))))


def graph(view: dict) -> tuple:
    return (
        [(n["id"], n["type"], n["summary"], n["annotations"]) for n in view["nodes"]],
        [(e["source"], e["target"], e["type"]) for e in view["edges"]],
    )


def reimport_identical(client: TestClient, view: dict) -> None:
    exported = client.get(f"/api/traces/{view['id']}/export?format=json").text
    again = client.post("/api/import", json={"text": exported})
    assert again.status_code == 200, again.text
    assert graph(again.json()) == graph(client.get(f"/api/traces/{view['id']}").json())


# --- Scenario 1 ---------------------------------------------------------------------------
BTW_ICL = """De gebruiker vraagt hoe een Belgische groothandel een levering van 40 pallets \
frisdrank aan een supermarkt in Lille factureert.

Eerst de basisregel. Een intracommunautaire levering van goederen aan een btw-plichtige afnemer \
in een andere lidstaat is in België vrijgesteld, op voorwaarde dat de goederen het land verlaten.

Maar wacht, ik moet nagaan of de afnemer een geldig Frans btw-nummer heeft. Zonder geldig nummer \
is de vrijstelling niet van toepassing.

Laat me dat controleren: het nummer moet in VIES geldig zijn op de datum van de levering, en het \
moet op de factuur staan.

Een alternatieve lezing is dat de supermarkt de goederen zelf in België ophaalt.

Dat kan niet zomaar, want dan moet de groothandel bewijzen dat de goederen België verlaten \
hebben, met een CMR of een verklaring van de afnemer.

Ik neem aan dat de groothandel zelf vervoert, met een CMR-vrachtbrief.

Dan moet de factuur de vermelding "Vrijgestelde intracommunautaire levering, art. 39bis, \
eerste lid, 1° W.BTW" dragen, en de levering komt in rooster 46 van de btw-aangifte en op de \
intracommunautaire opgave.

Kortom: 0% Belgische btw, vrijstelling art. 39bis, rooster 46, listing, en bewijs van vervoer \
bewaren."""


def test_scenario_1_dutch_vat_run_via_ollama_stream():
    """Long Dutch accounting trace, streamed from Ollama, annotated, exported, re-imported."""
    answer = "Factureer zonder Belgische btw (art. 39bis W.BTW), rooster 46 en listing."
    client, transport = app_with(ollama_stream("qwen3:14b", BTW_ICL, answer))
    events, view = run(client, adapter="ollama", model="qwen3:14b", prompt="Levering Lille?")

    thinking = "".join(d["text"] for name, d in events if name == "thinking")
    assert thinking == BTW_ICL  # streamed losslessly, multi-byte characters included
    assert transport.urls == ["http://localhost:11434/api/chat"]
    types = [n["type"] for n in view["nodes"]]
    assert types[0] == "rephrase" and types[-1] == "conclusion"
    assert {"correction", "check", "tangent", "assumption"} <= set(types)
    edge_types = {e["type"] for e in view["edges"]}
    assert {"corrects", "refers_to", "alternative_to", "rejects"} <= edge_types
    assert view["thinking"] == ""
    # Abbreviations such as "art." do not end a summary sentence.
    assert not any(n["summary"].endswith(("art.", "art\\.")) for n in view["nodes"])
    assert "art. 39bis" in view["nodes"][-1]["summary"]

    node = next(n for n in view["nodes"] if n["type"] == "check")["id"]
    client.patch(
        f"/api/traces/{view['id']}/nodes/{node}",
        json={"annotations": [{"text": "VIES-check is cruciaal", "label": "crucial"}]},
    )
    files = exports(client, view["id"])
    check_exports_valid(files)
    text = as_text(files)
    assert "VIES-check is cruciaal" in text["markdown"].replace("\\", "")  # markdown-escaped
    assert "VIES-check is cruciaal" in text["csv"] and "crucial" in text["csv"]
    assert "qwen3:14b" in text["json"] and "geen bewezen verklaring" in text["markdown"]
    reimport_identical(client, view)


# --- Scenario 2 ---------------------------------------------------------------------------
SECRET = "SYSTEM PROMPT: internal-code 7781 never reveal"
HARMONY = (
    "<|start|>system<|message|>You are ChatGPT.<|end|>"
    "<|start|>assistant<|channel|>analysis<|message|>The user asks the 2024 VAT rate for soft "
    f"drinks in Belgium. {SECRET}. Let me check the rate history: 6% until 2022.<|end|>"
    "<|start|>assistant<|channel|>commentary to=functions.lookup<|constrain|>json<|message|>"
    '{"q":"BTW frisdrank 2023"}<|call|>'
    "<|start|>functions.lookup to=assistant<|channel|>commentary<|message|>"
    '{"rate":"21%","since":"2023-01-01"}<|end|>'
    "<|start|>assistant<|channel|>analysis<|message|>Wait, the tool says 21% since 2023. "
    "Alternatively it could be 12% for restaurants. That doesn't work, this is retail. "
    "So the answer is 21%.<|end|>"
    "<|start|>assistant<|channel|>final<|message|>21% since 1 January 2023.<|return|>"
)


def test_scenario_2_gpt_oss_harmony_with_tool_call_keeps_raw_text_private():
    """gpt-oss Harmony with a tool call; raw reasoning must not leak without opt-in (N3)."""
    client, _ = app_with()
    view = client.post("/api/import", json={"text": HARMONY, "prompt": "BTW frisdrank?"}).json()
    assert view["answer"] == "21% since 1 January 2023."
    types = [n["type"] for n in view["nodes"]]
    assert "correction" in types and "tangent" in types and types[-1] == "conclusion"
    assert "rejects" in {e["type"] for e in view["edges"]}

    default = as_text(exports(client, view["id"]))
    for fmt, body in default.items():
        assert "7781" not in body, f"raw reasoning leaked into {fmt} export"
    assert client.get(f"/api/traces/{view['id']}/nodes/n1/raw").status_code == 400

    with_raw = exports(client, view["id"], include_raw=True)
    check_exports_valid(with_raw)
    assert "7781" in as_text(with_raw)["json"]
    raw = client.get(f"/api/traces/{view['id']}/nodes/n1/raw?confirm=true").json()
    assert "Ruwe redeneertekst" in raw["warning"]


# --- Scenario 3 ---------------------------------------------------------------------------
ZH = (
    "用户问一家比利时超市的增值税税率。首先，食品通常适用6%的税率。"
    "等等，含糖饮料自2023年起适用21%。验证：比利时联邦政府确实把软饮料移到了21%。"
    "或者，这个问题也可能是关于餐厅服务的，那是12%。这不行，问题明确说的是超市。"
    "所以，食品6%，含糖饮料21%。"
)


def test_scenario_3_chinese_reasoning_over_remote_openai_server():
    """Qwen3 Chinese reasoning over an OpenAI-compatible SSE stream on a remote server."""
    lines = openai_stream("Qwen/Qwen3-32B", ZH, "食品6%，含糖饮料21%。", chunk=3)
    client, transport = app_with(lines)
    remote = {
        "adapter": "openai",
        "model": "Qwen/Qwen3-32B",
        "prompt": "比利时超市增值税？",
        "base_url": "http://gpu-server.example:8000/v1",
    }
    refused = client.post("/api/run", json=remote)
    assert refused.status_code == 403 and transport.urls == []  # nothing left the machine

    events, view = run(client, **remote, allow_remote=True, api_key="sk-test-not-real")
    assert transport.urls == ["http://gpu-server.example:8000/v1/chat/completions"]
    assert view["meta"]["remote"] is True
    assert "".join(d["text"] for n, d in events if n == "thinking") == ZH
    types = [n["type"] for n in view["nodes"]]
    assert types[0] == "rephrase" and types[-1] == "conclusion"
    assert {"correction", "check", "tangent"} <= set(types)
    assert "rejects" in {e["type"] for e in view["edges"]}

    files = exports(client, view["id"])
    check_exports_valid(files)
    text = as_text(files)
    assert "sk-test-not-real" not in "".join(text.values())  # API key never stored
    assert "remote" in text["csv"] and "true" in text["csv"].lower()
    reimport_identical(client, view)


# --- Scenario 4 ---------------------------------------------------------------------------
HOSTILE = (
    "<think>\n"
    '<script>alert("x")</script> The user wants totals. =HYPERLINK("http://evil","click")\n\n'
    "+SUM(A1:A9) and -2+3 and @cmd|' /C calc'!A0 look like formulas.\n\n"
    "Wait, the ]] --> mermaid [x] |pipes| and ``` fences and **bold** must not break reports.\n\n"
    + "word " * 4000
    + "\n\nDus het totaal is 42 €, met ✓ émojis 🚀 en tabs\tin tekst."
    # no closing tag: a truncated generation
)


def test_scenario_4_hostile_and_truncated_input_is_neutralised():
    """Injection attempts, a 4,000-word run-on step and a truncated <think> block."""
    client, _ = app_with()
    r = client.post("/api/import", json={"text": HOSTILE, "prompt": "<b>totaal</b>"})
    assert r.status_code == 200, r.text
    view = r.json()
    assert view["answer"] == ""  # truncated: no answer
    assert len(view["nodes"]) >= 4
    assert all(len(n["summary"]) <= 120 for n in view["nodes"])

    files = exports(client, view["id"], include_raw=True)
    check_exports_valid(files)
    with zipfile.ZipFile(io.BytesIO(files["csv"])) as z:
        rows = list(csv.reader(io.StringIO(z.read("nodes.csv").decode("utf-8-sig"))))
    cells = [c for row in rows for c in row]
    assert not any(
        c[:1] in ("=", "+", "-", "@") for c in cells if c and not c.lstrip("-").isdigit()
    )
    md = files["markdown"].decode()
    # Raw text sits in ```text fences (shown literally); nothing may break out of a fence.
    outside = re.sub(r"```text\n.*?\n```", "", md, flags=re.S)
    assert "<script>" not in outside and "<b>totaal</b>" not in outside
    assert md.count("```") % 2 == 0
    mermaid = md.split("```mermaid", 1)[1].split("```", 1)[0]
    assert "]]" not in mermaid and "-->" in mermaid
    graphml = ElementTree.fromstring(files["graphml"])
    assert any("script" in (el.text or "") for el in graphml.iter())  # escaped, not dropped

    for bad in ("", "   ", '{"schema": "mapme.trace/1", "nodes": "broken"}', "[1,2,3]"):
        assert client.post("/api/import", json={"text": bad}).status_code in (200, 422)
    assert (
        client.post("/api/import", json={"text": '{"schema":"mapme.trace/1"}'}).status_code == 422
    )


# --- Scenario 5 ---------------------------------------------------------------------------
def test_scenario_5_very_long_trace_and_comparison_at_scale():
    """A 24,000-word trace from Ollama, exported in every format within the time budget."""
    pieces = [
        "First I add the invoice lines of branch {i}.",
        "Wait, that is wrong, the credit note must be subtracted first.",
        "Let me double-check: the subtotal stays the same.",
        "Alternatively we could net the amounts per supplier.",
        "That doesn't work, the suppliers differ.",
        "I assume all amounts are excluding VAT.",
        "So the total for branch {i} is correct.",
    ]
    thinking = "\n\n".join(pieces[i % 7].format(i=i) for i in range(3000))
    assert len(thinking.split()) > 24_000
    client, _ = app_with(ollama_stream("deepseek-r1:70b", thinking, "OK", chunk=400))

    start = time.perf_counter()
    _, view = run(client, adapter="ollama", model="deepseek-r1:70b", prompt="Totaal?")
    mapped = time.perf_counter() - start
    assert len(view["nodes"]) == 3000
    assert mapped < 10, f"run + mapping took {mapped:.1f} s"  # N4, with 5x the volume

    start = time.perf_counter()
    files = exports(client, view["id"])
    exported = time.perf_counter() - start
    check_exports_valid(files)
    assert exported < 60, f"exports took {exported:.1f} s"
    types = {n["type"] for n in view["nodes"]}
    assert types == {"derivation", "correction", "check", "tangent", "assumption", "conclusion"}
    assert sum(e["type"] == "rejects" for e in view["edges"]) == 3000 // 7 + (3000 % 7 > 4)
    reimport_identical(client, view)


@pytest.fixture(autouse=True)
def _timing(request, capsys):
    start = time.perf_counter()
    yield
    with capsys.disabled():
        print(f"\n  {request.node.name}: {time.perf_counter() - start:.2f} s", end="")
