"""Signals in the API, the reports and the command line (spec-fase3 H4-H7)."""

import csv
import json

from fastapi.testclient import TestClient

from mapme.cli import main
from mapme.load import load_trace
from mapme.report import to_markdown, to_pdf
from mapme.server import create_app

WRONG = "<think>First 17 + 25 = 41.\n\nSo it is 41.</think>The answer is 42."
RIGHT = "<think>First 17 + 25 = 42.\n\nSo it is 42.</think>The answer is 42."
JSON = {"Content-Type": "application/json"}


def client():
    return TestClient(create_app(), base_url="http://localhost")


def test_api_view_has_signals_position_and_length_but_no_raw_text():
    view = client().post("/api/import", json={"text": WRONG}).json()
    assert [(s["kind"], s["node_id"]) for s in view["signals"]] == [
        ("arithmetic", "n1"),
        ("answer_mismatch", "n2"),
    ]
    assert view["signals_complete"] is True
    first, second = view["nodes"]
    assert first["position"] == 0 and 0 < second["position"] < 1
    assert first["tokens_estimate"] > 0
    assert view["thinking"] == "" and first["span"] == [0, 0]


def test_correcting_a_type_updates_the_signals():
    c = client()
    view = c.post("/api/import", json={"text": WRONG}).json()
    url = f"/api/traces/{view['id']}/nodes/n2"
    after = c.patch(url, json={"type": "derivation"}).json()
    assert [s["kind"] for s in after["signals"]] == ["arithmetic"]


def test_session_lists_newest_first_and_erases():
    c = client()
    a = c.post("/api/import", json={"text": WRONG, "prompt": "eerste"}).json()["id"]
    b = c.post("/api/import", json={"text": RIGHT, "prompt": "tweede"}).json()["id"]
    listed = c.get("/api/traces").json()
    assert [(t["id"], t["prompt"], t["steps"]) for t in listed] == [
        (b, "tweede", 2),
        (a, "eerste", 2),
    ]
    assert set(listed[0]) == {"id", "model", "prompt", "steps", "created"}  # no reasoning
    assert c.delete(f"/api/traces/{a}", headers=JSON).status_code == 200
    assert c.get(f"/api/traces/{a}").status_code == 404
    assert c.delete(f"/api/traces/{a}", headers=JSON).status_code == 404
    evil = {**JSON, "Origin": "https://evil.example"}
    assert c.delete(f"/api/traces/{b}", headers=evil).status_code == 403


def test_reports_list_the_signals():
    trace = load_trace(WRONG)
    md = to_markdown(trace).replace("\\", "")
    assert "- Stap 1: Berekening klopt niet: 17 + 25 = 41 (verwacht 42)" in md
    assert "Geen signaal betekent niet dat alles klopt" in md
    assert "## Signalen\n\n_(geen)_" in to_markdown(load_trace(RIGHT))
    assert to_pdf(trace).startswith(b"%PDF")


def test_analyse_checks_a_folder_and_keeps_going(tmp_path, capsys):
    (tmp_path / "a.txt").write_text(WRONG)
    (tmp_path / "b.txt").write_text(RIGHT)
    assert main(["analyse", str(tmp_path), "--lang", "nl"]) == 0
    out = capsys.readouterr().out
    assert "a.txt: 2 stappen, 2 signalen" in out and "b.txt: 2 stappen, geen signalen" in out
    assert main(["analyse", str(tmp_path / "*.txt"), "--fail-on-signals"]) == 3
    assert main(["analyse", str(tmp_path / "b.txt"), "--fail-on-signals"]) == 0
    (tmp_path / "c.json").write_text('{"not": "a trace"}')
    capsys.readouterr()
    assert main(["analyse", str(tmp_path), "--format", "json"]) == 1
    captured = capsys.readouterr()
    assert "c.json" in captured.err
    assert [len(r["signals"]) for r in json.loads(captured.out)] == [2, 0]


def test_analyse_writes_csv_for_excel(tmp_path):
    (tmp_path / "a.txt").write_text(WRONG)
    (tmp_path / "b.txt").write_text(RIGHT)
    out = tmp_path / "signals.csv"
    assert main(["analyse", str(tmp_path), "--format", "csv", "--output", str(out)]) == 0
    assert out.read_bytes().startswith(b"\xef\xbb\xbf")
    rows = list(csv.DictReader(out.read_text(encoding="utf-8-sig").splitlines()))
    assert [r["signal"] for r in rows] == ["arithmetic", "answer_mismatch", ""]
