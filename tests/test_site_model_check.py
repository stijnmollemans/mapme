"""The figures about the check by a model are the measured ones, on the site and in the guides."""

import json
from pathlib import Path

ROOT = Path(__file__).parents[1]


def test_the_texts_state_the_measured_figures():
    data = ROOT / "docs" / "sdlc" / "data" / "model-meting.json"
    measured = json.loads(data.read_text(encoding="utf-8"))["with_reasoning"]["qwen3:4b"]["test"]
    results = json.loads((ROOT / "site" / "data" / "results.json").read_text(encoding="utf-8"))
    assert results["check_by_a_model"]["found"] == measured["found"]
    found, wrong = measured["found"], measured["wrong_solutions"]
    alarms, right = measured["false_alarms"], measured["right_solutions"]
    for name in ("site/llms.txt", "docs/getting-started.md", "site/text.js"):
        text = " ".join((ROOT / name).read_text(encoding="utf-8").split())
        assert f"{found} of {wrong} wrong" in text and f"{alarms} of {right}" in text, name
    for name in ("site/index.html", "CHANGELOG.md"):
        text = " ".join((ROOT / name).read_text(encoding="utf-8").split())
        assert f"{found} van {wrong} foute" in text and f"{alarms} van {right} juiste" in text, name
