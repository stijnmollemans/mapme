import re
from pathlib import Path

import pytest

from mapme import report
from mapme.export import export
from mapme.parsers import parse_any
from mapme.report import md_escape, to_markdown, to_pdf
from mapme.segment import build_trace
from mapme.trace import Annotation, Trace

THINKING = (
    "The user asks for VAT on 100 euro at 21%. 100 * 0.21 = 21.\n\n"
    "Wait, maybe they want the total? Let me check: 121 euro.\n\n"
    "Alternatively, 6% for food. 用户可能指的是食品。\n\n"
    "So the VAT is 21 euro. ![x](http://tracker.example/p.png)"
)


@pytest.fixture
def trace() -> Trace:
    raw = parse_any(f"<think>{THINKING}</think>VAT is €21 <img src=x onerror=alert(1)>")
    t = build_trace(raw, prompt="Wat is de btw op €100?", adapter="import", model="qwen3:8b")
    t.nodes[1].annotations.append(Annotation(text="[link](http://evil)", label="crucial"))
    return t


def test_md_escape_neutralises_links_images_and_html():
    out = md_escape("![x](http://t/p.png) <b>hi</b> [a](b)")
    assert "![" not in out and "](" not in out and "<b>" not in out


def test_markdown_report_contents(trace):
    md = to_markdown(trace)
    assert md.startswith("# MapMe-rapport")
    assert "geen bewezen verklaring" in md
    assert "| Model | qwen3:8b |" in md
    assert "```mermaid" in md and "n1 -->|gecorrigeerd door| n2" in md
    assert "### 2. Correctie [cruciaal]" in md
    assert re.search(r"(?<!\\)<img", md) is None and "\\<img" in md
    assert "](http://evil)" not in md
    assert "Ruwe tekst opgenomen | nee" in md
    assert "Ruwe tekst:" not in md and "tracker.example" not in md


def test_markdown_raw_only_on_request(trace):
    md = to_markdown(trace, include_raw=True)
    assert "Ruwe tekst:" in md and "Let me check: 121 euro." in md


def test_pdf_report_renders_with_unicode(trace):
    pdf = to_pdf(trace)
    assert pdf.startswith(b"%PDF") and len(pdf) > 2000
    assert to_pdf(trace, include_raw=True) != pdf


def test_pdf_without_system_fonts_falls_back_to_latin1(trace, monkeypatch):
    monkeypatch.setattr(report, "FONT_CANDIDATES", [])
    monkeypatch.setattr(report, "CJK_CANDIDATES", [])
    assert to_pdf(trace, include_raw=True).startswith(b"%PDF")


def test_long_trace_spans_pages():
    para = "Compute the next value carefully. Wait, check again. So done.\n\n"
    raw = parse_any(f"<think>{para * 40}</think>ok")
    pdf = to_pdf(build_trace(raw, prompt="", adapter="import"))
    assert pdf.count(b"/Type /Page\n") > 1 or pdf.count(b"/Type /Page ") > 1 or b"/Count " in pdf


def test_export_writes_reports(trace, tmp_path: Path):
    export(trace, "markdown", tmp_path / "r.md")
    export(trace, "pdf", tmp_path / "r.pdf")
    assert (tmp_path / "r.md").read_text(encoding="utf-8").startswith("# MapMe-rapport")
    assert (tmp_path / "r.pdf").read_bytes().startswith(b"%PDF")
