"""Wrong calculations in the answer itself (spec-fase3 H9)."""

import csv
import json
from pathlib import Path

from mapme.cli import main
from mapme.load import load_trace, read_trace
from mapme.report import to_markdown, to_pdf
from mapme.signals import SignalKind, find_signals

REAL = (
    Path(__file__).parent
    / "fixtures"
    / "live_errors"
    / "deepseek_r1_1.5b_receipt_wrong_answer.json"
)


def test_a_real_wrong_answer_is_explained():
    """DeepSeek-R1 1.5B reasoned 25,374 (right) and answered 25,424 (wrong)."""
    mismatch, cause = find_signals(read_trace(REAL))
    assert (mismatch.kind, mismatch.node_id) == (SignalKind.ANSWER_MISMATCH, "n4")
    assert (cause.kind, cause.node_id) == (SignalKind.ARITHMETIC, None)
    assert (cause.expression, cause.expected) == ("7,50 + 0,45 = 8,00", "7,95")


def test_an_answer_without_reasoning_is_checked_too():
    trace = load_trace("The total is 17 + 25 = 41.")
    assert trace.nodes == []
    assert [(s.node_id, s.expected) for s in find_signals(trace)] == [(None, "42")]


def test_a_right_answer_gives_no_signal():
    trace = load_trace("<think>So 17 + 25 = 42.</think>17 + 25 = 42")
    assert find_signals(trace) == []


def test_reports_and_batch_name_the_answer(tmp_path, capsys):
    markdown = to_markdown(read_trace(REAL)).replace("\\", "")
    assert "Antwoord: Berekening klopt niet: 7,50 + 0,45 = 8,00 (verwacht 7,95)" in markdown
    assert to_pdf(read_trace(REAL)).startswith(b"%PDF")
    assert main(["analyse", str(REAL), "--lang", "nl"]) == 0
    assert "  antwoord: Berekening klopt niet: 7,50 + 0,45" in capsys.readouterr().out
    out = tmp_path / "s.csv"
    main(["analyse", str(REAL), "--format", "csv", "--lang", "nl", "--output", str(out)])
    rows = list(csv.DictReader(out.open(encoding="utf-8-sig")))
    assert [r["step"] for r in rows] == ["4", "antwoord"]
    main(["analyse", str(REAL), "--format", "json"])
    signals = json.loads(capsys.readouterr().out.split("\n", 1)[1])[0]["signals"]
    assert [s["step"] for s in signals] == [4, None]
