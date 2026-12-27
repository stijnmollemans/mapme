"""The website keeps up with the product (docs/sdlc/spec-site.md)."""

import html
import json
import re
import shlex
from pathlib import Path

from mapme import __version__
from mapme.analysis import analysis_schema
from mapme.cli import main
from mapme.trace import Trace
from mapme.training import read_questions

SITE = Path(__file__).resolve().parents[1] / "site"
PAGE = (SITE / "index.html").read_text(encoding="utf-8")
TEXT = (SITE / "text.js").read_text(encoding="utf-8")
RESULTS = json.loads((SITE / "data" / "results.json").read_text(encoding="utf-8"))
CHANGELOG = (SITE.parent / "CHANGELOG.md").read_text(encoding="utf-8")
PUBLISHED = RESULTS["version"]  # the release that the site offers


def test_every_text_exists_in_english_and_french():
    blocks = re.findall(r"page: \{\n(.*?)\n    \}", TEXT, flags=re.S)
    assert len(blocks) == 2
    keys = sorted(re.findall(r'data-t="(\w+)"', PAGE))
    assert len(keys) == len(set(keys))  # a key used twice shows the wrong text
    for block in blocks:
        assert sorted(re.findall(r'(?:^\s*|", )(\w+): "', block, flags=re.M)) == keys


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
    assert PUBLISHED in PAGE


def test_downloads_are_of_the_published_version():
    # Between the version bump and the release the site still offers the previous installers.
    versions = re.findall(r"^## \[(\d[\d.]*)\]", CHANGELOG, flags=re.M)
    assert versions[0] == __version__
    assert PUBLISHED in versions[:2]
    release = "https://github.com/stijnmollemans/mapme/releases/"
    links = re.findall(rf'href="{re.escape(release)}download/([^"]+)"', PAGE)
    assert len(links) == 5
    assert all(link.startswith(f"v{PUBLISHED}/MapMe_{PUBLISHED}_") for link in links)
    for text in (PAGE, TEXT, (SITE / "llms.txt").read_text(encoding="utf-8")):
        assert set(re.findall(r"releases/tag/v([\d.]+)", text)) == {PUBLISHED}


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


def test_the_judging_example_gives_the_output_on_the_page(tmp_path, monkeypatch, capsys):
    section = PAGE.split('<section id="test">')[1].split("</section>")[0]
    blocks = [html.unescape(b) for b in re.findall(r"<pre[^>]*>(.*?)</pre>", section, flags=re.S)]
    questions, _, command, output = blocks
    assert [q.split for q in read_questions(questions)] == ["train", "test"]
    monkeypatch.chdir(SITE.parent)
    args = shlex.split(command.replace("\\\n", " "))[3:]
    args[args.index("--output") + 1] = str(tmp_path / "out")
    assert main(args) == 0
    assert capsys.readouterr().out.strip() == output
