"""The ProcessBench measurement counts what it says it counts (spec-fouten E9)."""

import importlib.util
import json
from pathlib import Path

PATH = Path(__file__).parents[1] / "scripts" / "benchmark.py"


def load():
    import sys

    spec = importlib.util.spec_from_file_location("benchmark", PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules["benchmark"] = module
    spec.loader.exec_module(module)
    return module


def test_hits_and_false_alarms(tmp_path):
    benchmark = load()
    rows = [
        {"steps": ["We add.", "4 + 4 = 9.\n\nThen on.", "Done."], "label": 1},  # on the step
        {"steps": ["4 + 4 = 9.", "Wrong idea.", "Done."], "label": 1},  # too early
        {"steps": ["A wrong idea.", "4 + 4 = 9."], "label": 0},  # later than the error
        {"steps": ["Nothing to see.", "A wrong idea."], "label": 1},  # missed
        {"steps": ["4 + 4 = 8."], "label": -1},
        {"steps": ["4 + 4 = 9."], "label": -1},  # false alarm
    ]
    items = [{"id": f"x-{i}", "problem": "q", **r} for i, r in enumerate(rows)]
    (tmp_path / "gsm8k.json").write_text(json.dumps(items), encoding="utf-8")
    scores, examples = benchmark.measure(benchmark.read_items(tmp_path))
    total = [s for name, s in scores.items() if name.endswith("/all")]
    assert sum(s.wrong for s in total) == 4 and sum(s.right for s in total) == 2
    assert sum(s.located for s in total) == 1 and sum(s.early for s in total) == 1
    assert sum(s.found for s in total) == 2 and sum(s.false_alarms for s in total) == 1
    dev = {i.id for i in benchmark.read_items(tmp_path) if i.half == "dev"}
    assert {e["id"] for e in examples} <= dev  # the other half stays unseen
