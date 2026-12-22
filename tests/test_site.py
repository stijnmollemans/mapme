"""The website keeps up with the product (docs/sdlc/spec-site.md)."""

import json
import re
from pathlib import Path

from mapme import __version__
from mapme.analysis import analysis_schema
from mapme.trace import Trace

SITE = Path(__file__).resolve().parents[1] / "site"
PAGE = (SITE / "index.html").read_text(encoding="utf-8")
TEXT = (SITE / "text.js").read_text(encoding="utf-8")
RESULTS = json.loads((SITE / "data" / "results.json").read_text(encoding="utf-8"))


def test_every_text_exists_in_english_and_french():
    blocks = re.findall(r"page: \{\n(.*?)\n    \}", TEXT, flags=re.S)
    assert len(blocks) == 2
    keys = set(re.findall(r'data-t="(\w+)"', PAGE))
    for block in blocks:
        assert set(re.findall(r'(?:^\s*|", )(\w+): "', block, flags=re.M)) == keys


def test_numbers_on_the_page_are_the_measured_ones():
    planted = RESULTS["planted_errors"]
    runs = RESULTS["false_alarms"]["runs"]
    alarms = sum(r["signals"] > 0 for r in runs)
    longest = next(r for r in runs if r["file"] == "qwen3_1.7b_receipt")["reasoning_characters"]
    for word, text in {"van": PAGE, "of": TEXT, "sur": TEXT}.items():
        assert f"{planted['found']} {word} {planted['planted']}" in text
        assert f"{alarms} {word} {len(runs)}" in text
    assert f"{RESULTS['speed']['milliseconds']} ms".replace(".", ",") in PAGE
    assert f"{longest:,}".replace(",", ".") in PAGE
    assert f"{longest:,}" in TEXT
    assert __version__ in PAGE and __version__ == RESULTS["version"]


def test_trace_schema_is_current():
    schema = json.loads((SITE / "data" / "trace.schema.json").read_text(encoding="utf-8"))
    assert schema == Trace.model_json_schema(by_alias=True)


def test_analysis_schema_is_current():
    text = (SITE / "data" / "analysis.schema.json").read_text(encoding="utf-8")
    assert json.loads(text) == analysis_schema()


def test_local_links_exist():
    llms = (SITE / "llms.txt").read_text(encoding="utf-8")
    links = set(re.findall(r'(?:href|src)="([^"#:]+)"', PAGE)) | set(
        re.findall(r"\]\(([^):]+)\)", llms)
    )
    for link in links - {"demo.html"}:  # built separately, too large for Git
        assert (SITE / link).is_file(), link
    for anchor in re.findall(r'href="#([\w-]+)"', PAGE):
        assert f'id="{anchor}"' in PAGE, anchor
