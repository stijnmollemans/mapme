"""Regressions found in the full evaluation of 2026-12-22 (failing-first, see CLAUDE.md)."""

import json

import pytest

from mapme.cli import main
from mapme.report import to_markdown, to_pdf
from mapme.segment import segment
from mapme.summarise import HeuristicSummariser
from mapme.trace import Internals, StepShare, Trace

TRACE = "<think>\nThe user asks 17+25.\n\nWait, check the carry.\n\nSo 42.\n</think>\n42"


@pytest.mark.parametrize(
    ("step", "summary"),
    [
        ("Some people pay VAT.", "Some people pay VAT."),
        ("Sold goods are exempt.", "Sold goods are exempt."),
        ("Waiting for the invoice.", "Waiting for the invoice."),
        ("Dusdanig hoog is het niet.", "Dusdanig hoog is het niet."),
        ("Wachtwoord is vereist.", "Wachtwoord is vereist."),
        ("So far we have 21.90.", "So far we have 21.90."),
        ("1. First add the VAT. Then round.", "First add the VAT."),
    ],
)
def test_summary_does_not_cut_words_that_start_like_a_marker(step, summary):
    assert HeuristicSummariser()(step)[0] == summary


@pytest.mark.parametrize(
    "step",
    [
        "So far we have 21.90 without VAT.",
        "So let me add the two amounts.",
        "So we need to add the VAT.",
        "Dus eerst de btw berekenen.",
        "Dus ik moet de btw nog optellen.",
    ],
)
def test_interim_steps_are_not_conclusions(step):
    nodes, _ = segment(f"Intro.\n\n{step}\n\nMore work.\n\nThe end.")
    assert nodes[1].type.value != "conclusion"


def test_convert_accepts_a_mapme_export(tmp_path):
    source, export, report = (tmp_path / n for n in ("in.txt", "trace.json", "report.md"))
    source.write_text(TRACE, encoding="utf-8")
    assert main(["convert", str(source), str(export), "--prompt", "17+25?"]) == 0
    assert main(["convert", str(export), str(report), "--format", "markdown"]) == 0
    assert "17\\+25?" in report.read_text(encoding="utf-8")


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16"])
def test_convert_reads_files_written_by_windows_powershell(tmp_path, encoding):
    source, out = tmp_path / "in.txt", tmp_path / "out.json"
    source.write_text(TRACE.replace("42.", "42 €."), encoding=encoding)
    assert main(["convert", str(source), str(out)]) == 0
    assert "42 €" in json.loads(out.read_text(encoding="utf-8"))["nodes"][-1]["summary"]


def test_convert_reports_unreadable_input_without_a_traceback(tmp_path, capsys):
    out = str(tmp_path / "out.json")
    assert main(["convert", str(tmp_path / "missing.txt"), out]) == 1
    (tmp_path / "binary.txt").write_bytes(b"\x80\x81\x82")
    assert main(["convert", str(tmp_path / "binary.txt"), out]) == 1
    (tmp_path / "empty.txt").write_text("")
    assert main(["convert", str(tmp_path / "empty.txt"), out]) == 1
    assert capsys.readouterr().err.count("Cannot read") == 3


def test_reports_contain_step_influence():
    """spec-fase2 G8: Markdown and PDF show the step influence, not only the graphs."""
    nodes, edges = segment("A is 1.\n\nB is 2.\n\nSo A plus B is 3.")
    trace = Trace(
        meta={"model": "m", "adapter": "import"},
        prompt="q",
        thinking="A is 1.\n\nB is 2.\n\nSo A plus B is 3.",
        answer="3",
        nodes=nodes,
        edges=edges,
        internals=Internals(
            step_influence={
                "n3": [StepShare(step="prompt", share=0.6), StepShare(step="n1", share=0.4)]
            }
        ),
    )
    md = to_markdown(trace)
    assert "Interne invloed per stap" in md
    assert "| 3 | vraag | 60% |" in md
    assert "| 3 | stap 1 | 40% | intern sterk, niet in de tekst |" in md
    without = trace.model_copy(update={"internals": None})
    assert len(to_pdf(trace)) > len(to_pdf(without))
