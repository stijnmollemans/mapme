"""Real open-weight models through Ollama and the MapMe server (workflow "Live models").

Skipped unless ``MAPME_LIVE_MODEL`` names a model. The questions are synthetic, so the full trace
may be printed: that lets a reviewer check each signal by hand (spec-fase3 §5.3).
"""

import base64
import gzip
import json
import os
import time
import urllib.request
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mapme import cli
from mapme.server import create_app

MODEL = os.environ.get("MAPME_LIVE_MODEL", "")
OLLAMA = "http://localhost:11434"
QUESTIONS = {
    "receipt": "Een klant koopt 3 broden van 2,50 euro (6% btw) en 12 blikjes frisdrank van 1,20 "
    "euro (21% btw). De prijzen zijn exclusief btw. Wat is het totaal inclusief btw?",
    "discount": "A shop sells a coat for 180 euro with a 15% discount, then adds 21% VAT. "
    "What does the customer pay?",
    "traffic": "An API gets 250 requests per second. Each response is 12 KB. How many GB "
    "does it send per day? Use 1 GB = 1,000,000 KB.",
    "backoff": "A client retries a failed request 5 times. It waits 200 ms before the first "
    "retry and doubles the wait each time. How many milliseconds does it wait in total?",
    "multiply": "What is 47 × 38 + 129?",
    "logic": "Anna is ouder dan Bram. Bram is ouder dan Chris. Wie is de jongste?",
}

pytestmark = pytest.mark.skipif(not MODEL, reason="set MAPME_LIVE_MODEL to run")


def ollama(path: str, body: dict) -> dict:
    data = json.dumps({**body, "stream": False}).encode()
    req = urllib.request.Request(OLLAMA + path, data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=1200) as resp:
        assert resp.status == 200
        return json.loads(resp.read())


@pytest.fixture(scope="module")
def model() -> str:
    """The model with a fixed seed and a cap, because small models can reason endlessly."""
    ollama("/api/pull", {"model": MODEL})
    parameters = {"num_predict": 2500, "num_ctx": 4096, "seed": 1, "temperature": 0.6}
    ollama("/api/create", {"model": "mapme-live", "from": MODEL, "parameters": parameters})
    return "mapme-live"


@pytest.mark.parametrize("name", QUESTIONS)
def test_real_reasoning_becomes_a_graph(model, name):
    client = TestClient(create_app(), base_url="http://localhost")
    body = {"adapter": "ollama", "model": model, "prompt": QUESTIONS[name]}
    t0 = time.perf_counter()
    events = client.post("/api/run", json=body).text.strip().split("\n\n")
    seconds = time.perf_counter() - t0
    kind, data = events[-1].split("\n", 1)
    assert kind == "event: trace", data
    view = json.loads(data.removeprefix("data: "))
    t0 = time.perf_counter()
    raw = client.get(f"/api/traces/{view['id']}/export?format=json&include_raw=true").content
    client.get(f"/api/traces/{view['id']}/export?format=pdf").raise_for_status()
    print(f"\n{MODEL} {name}: {len(view['nodes'])} steps, model {seconds:.0f} s, "
          f"exports {time.perf_counter() - t0:.2f} s")  # fmt: skip
    print("  answer:", " ".join(view["answer"].split())[:300])
    for s in view["signals"]:
        print("  signal:", {k: v for k, v in s.items() if v is not None})
    print(f"MAPME-TRACE {name} {base64.b64encode(gzip.compress(raw, 9)).decode()}")
    assert len(view["nodes"]) >= 2
    assert view["thinking"] == ""


def test_real_model_rewrites_the_summaries(model):
    """H10. Prints both versions: whether they are good summaries is for a reader to judge."""
    client = TestClient(create_app(), base_url="http://localhost")
    fixtures = Path(__file__).parent / "fixtures"
    sources = set()
    for name in (
        "live/deepseek_r1_1.5b_receipt",
        "live_errors/deepseek_r1_1.5b_receipt_wrong_answer",
    ):
        text = (fixtures / f"{name}.json").read_text(encoding="utf-8")
        before = client.post("/api/import", json={"text": text}).json()
        t0 = time.perf_counter()
        response = client.post(f"/api/traces/{before['id']}/summaries", json={"model": model})
        seconds = time.perf_counter() - t0
        kind, data = response.text.strip().split("\n\n")[-1].split("\n", 1)
        assert kind == "event: trace", data
        after = json.loads(data.removeprefix("data: "))
        print(f"\n{MODEL} summaries: {len(after['nodes'])} steps in {seconds:.0f} s")
        for old, new in zip(before["nodes"], after["nodes"], strict=True):
            print(f"  was: {old['summary']}\n  now ({new['summary_source']}): {new['summary']}")
            sources.add(new["summary_source"])
    assert "model" in sources


def test_two_real_runs_are_compared(model):
    """H11. Whether the runs agree is up to the model, so a reader judges the printed result."""
    client = TestClient(create_app(), base_url="http://localhost")
    body = {"adapter": "ollama", "model": model, "prompt": QUESTIONS["multiply"]}
    ids = []
    for _ in range(2):
        last = client.post("/api/run", json=body).text.strip().split("\n\n")[-1]
        view = json.loads(last.split("\n", 1)[1].removeprefix("data: "))
        print("\n  answer:", " ".join(view["answer"].split())[-200:])
        ids.append(view["id"])
    result = client.post("/api/compare-answers", json={"trace_ids": ids}).json()
    print("  compared:", [(g["outcome"], len(g["trace_ids"])) for g in result["groups"]],
          len(result["unclear"]), "unclear")  # fmt: skip
    assert sum(len(g["trace_ids"]) for g in result["groups"]) + len(result["unclear"]) == 2


def test_real_model_reasons_on_from_a_corrected_step(model):
    """J4, J5. A reader judges from the printed steps whether the model follows the correction."""
    client = TestClient(create_app(), base_url="http://localhost")
    shown = ollama("/api/show", {"model": model})
    print("\n  show:", {k: v for k, v in shown.items() if k in ("template", "system", "parser",
          "renderer", "capabilities", "details")})  # fmt: skip
    path = Path(__file__).parent / "fixtures" / "live" / "deepseek_r1_1.5b_receipt.json"
    before = client.post("/api/import", json={"text": path.read_text(encoding="utf-8")}).json()
    correction = (
        "Wait, the cans are sold with 6% VAT too, so the VAT on them is 14.40 × 0.06 = 0.864."
    )
    for node, text in (("n7", correction), ("n4", "")):
        t0 = time.perf_counter()
        body = {"node_id": node, "model": model, "text": text}
        response = client.post(f"/api/traces/{before['id']}/branch", json=body)
        assert response.status_code == 200, response.text
        kind, data = response.text.strip().split("\n\n")[-1].split("\n", 1)
        assert kind == "event: trace", data
        view = json.loads(data.removeprefix("data: "))
        print(f"\n{MODEL} branch from {node}: {len(view['nodes'])} steps in "
              f"{time.perf_counter() - t0:.0f} s")  # fmt: skip
        for n in view["nodes"]:
            print(f"  {n['id']} {n['type']}: {n['summary']}")
        print("  answer:", " ".join(view["answer"].split())[-300:])
        assert view["answer"], "the model did not close its reasoning"
        assert "<think>" not in view["answer"] and "</think>" not in view["answer"]
        assert "<|im_end|>" not in view["answer"]
        same = int(node[1:]) - 1  # the steps before the branch are those of the original
        assert [n["summary"] for n in view["nodes"][:same]] == [
            n["summary"] for n in before["nodes"][:same]
        ]
        if text:
            assert "14.40 × 0.06 = 0.864" in view["nodes"][same]["summary"]


def test_command_test_with_a_real_model(model, tmp_path):
    """T1-T3. How many answers are right is up to the model; a reader judges the printed result."""
    questions = tmp_path / "q.jsonl"
    questions.write_text('{"question": "What is 47 × 38 + 129?", "expected": 1915}')
    out = tmp_path / "round"
    args = ["test", str(questions), "--model", model, "--runs", "2", "--output", str(out)]
    assert cli.main([*args, "--include-raw"]) == 0
    results = [json.loads(line) for line in (out / "results.jsonl").read_text().splitlines()]
    for r in results:
        print("\n ", r["label"], r["label_source"], r["outcome"], "|", r["answer"][-120:])
    assert len(results) == 2
