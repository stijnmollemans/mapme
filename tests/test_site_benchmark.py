"""The figures about ProcessBench on the site are the measured ones."""

import json
from pathlib import Path

ROOT = Path(__file__).parents[1]


def test_the_site_states_the_measured_hits_and_false_alarms():
    data = ROOT / "docs" / "sdlc" / "data" / "fouten-meting.json"
    test = json.loads(data.read_text(encoding="utf-8"))["rules"]["test/all"]
    results = json.loads((ROOT / "site" / "data" / "results.json").read_text(encoding="utf-8"))
    assert results["public_test_set"]["found"] == test["found"]
    pairs = [("found", "wrong_solutions"), ("false_alarms", "right_solutions")]
    for name in ("index.html", "text.js", "llms.txt"):
        text = (ROOT / "site" / name).read_text(encoding="utf-8")
        for part, whole in pairs:
            assert str(test[part]) in text and str(test[whole]) in text, name
