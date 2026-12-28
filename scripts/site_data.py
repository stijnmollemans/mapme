"""Write the data files of the website: measurements (results.json) and the schemas.

Usage: uv run python scripts/site_data.py
Uses the real model runs in tests/fixtures/live (every calculation in them was checked by hand and
is right) and the real DeepSeek run with a wrong answer from ui/demo/samples.json.
"""

from __future__ import annotations

import json
import os
import platform
import re
import statistics
import time
from datetime import date
from pathlib import Path

from mapme import __version__
from mapme.analysis import analysis_schema
from mapme.load import load_trace, read_trace
from mapme.signals import SignalKind, find_signals
from mapme.trace import Trace

ROOT = Path(__file__).resolve().parents[1]
LIVE = ROOT / "tests" / "fixtures" / "live"
DATA = ROOT / "site" / "data"
MODELS = {"deepseek_r1_1.5b": "DeepSeek-R1 1.5B", "qwen3_1.7b": "Qwen3 1.7B"}
MODELS |= {"qwen3_1.7b_discount": "Qwen3 1.7B"}
# Deliberately simpler than the pattern in mapme.arithmetic, so that calculations which the checker
# cannot read are counted as missed: an operator between two numbers, "=" or "≈", then a number.
STATED = re.compile(
    r"\d[^\n=≈]*?(?:[x×*+/÷−-]|\\times|\\cdot|\\div)[^\n=≈]*?\d[^\n=≈]*?[=≈][^\d\n=≈]{0,8}(\d)"
)


def as_text(trace: Trace) -> str:
    return f"<think>\n{trace.thinking}\n</think>\n{trace.answer}"


def wrong_sums(text: str) -> int:
    return sum(s.kind == SignalKind.ARITHMETIC for s in find_signals(load_trace(text, prompt="")))


def planted_errors(texts: list[str]) -> dict:
    """Change the first digit of one stated result at a time and see whether a signal appears."""
    planted = found = 0
    for text in texts:
        before = wrong_sums(text)
        for m in STATED.finditer(text):
            digit = str(int(m[1]) % 9 + 1)
            planted += 1
            found += wrong_sums(text[: m.start(1)] + digit + text[m.end(1) :]) > before
    return {"planted": planted, "found": found}


def speed(paths: list[Path], rounds: int = 50) -> float:
    times = []
    for _ in range(rounds):
        for path in paths:
            start = time.perf_counter()
            find_signals(read_trace(path))
            times.append((time.perf_counter() - start) * 1000)
    return round(statistics.median(times), 1)


def trace_schema() -> dict:
    return Trace.model_json_schema(by_alias=True)


def write(name: str, data: dict) -> None:
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    (DATA / name).write_text(text, encoding="utf-8")
    print(f"site/data/{name} written")


def processbench() -> dict:
    """The half of ProcessBench that was not used to write the rules (spec-fouten.md E9)."""
    path = ROOT / "docs" / "sdlc" / "data" / "fouten-meting.json"
    measured = json.loads(path.read_text(encoding="utf-8"))
    test = measured["rules"]["test/all"]
    return {
        "method": "Solutions of maths questions in which people marked the first wrong step. This "
        "is the half that was not used to write the rules. Found: a signal on or after that step.",
        "dataset": measured["dataset"],
        "measured": measured["date"],
        **{k: test[k] for k in ("wrong_solutions", "found", "right_solutions", "false_alarms")},
    }


def model_check() -> dict:
    """What a local model finds in the same kind of solutions (spec-fouten.md E11)."""
    path = ROOT / "docs" / "sdlc" / "data" / "model-meting.json"
    measured = json.loads(path.read_text(encoding="utf-8"))
    test = measured["with_reasoning"]["qwen3:4b"]["test"]
    return {
        "method": "On request a reasoning model on this computer looks for the first wrong step. A "
        "small sample of the same half, as many wrong as right solutions, 4 CPUs without a GPU.",
        "model": "qwen3:4b",
        "dataset": measured["dataset"],
        "measured": measured["date"],
        **test,
    }


def main() -> None:
    paths = sorted(LIVE.glob("*.json"))
    traces = [read_trace(p) for p in paths]
    samples = json.loads((ROOT / "ui/demo/samples.json").read_text(encoding="utf-8"))["traces"]
    wrong = next(s for s in samples if "fout antwoord" in s["label"])
    wrong_trace = load_trace(wrong["text"], prompt=wrong["prompt"])
    results = {
        "project": "MapMe",
        "version": __version__,
        "measured": date.today().isoformat(),
        "script": "scripts/site_data.py",
        "false_alarms": {
            "method": "Real runs whose calculations and answers were all checked by hand and are "
            "right. Any signal is a false alarm.",
            "runs": [
                {"file": p.stem, "model": MODELS[p.stem.rsplit("_", 1)[0]], "steps": len(t.nodes),
                 "reasoning_characters": len(t.thinking), "signals": len(find_signals(t))}
                for p, t in zip(paths, traces, strict=True)
            ],
        },
        "planted_errors": {
            "method": "In the same runs, the first digit of one stated result is changed at a time."
            " Found means that a calculation signal appears that was not there before.",
            **planted_errors([as_text(t) for t in traces]),
        },
        "real_error": {
            "method": "A real run of DeepSeek-R1 1.5B with a right reasoning and a wrong answer.",
            "signals": [
                {k: v for k, v in s.to_dict().items() if v is not None}
                for s in find_signals(wrong_trace)
            ],
        },
        "speed": {
            "method": "Median time to read one of these runs and compute its signals, 50 rounds. "
            "Without the time the model itself needs.",
            "milliseconds": speed(paths),
            "machine": f"{platform.system()} {platform.machine()}, {os.cpu_count()} CPUs, "
            f"Python {platform.python_version()}",
        },
        "public_test_set": processbench(),
        "check_by_a_model": model_check(),
        "limits": "Small sample of own runs: 4, by two small models, two sorts of question. Only "
        "calculations, comparisons and simple equations are checked by the rules, not logic, code "
        "or facts.",
    }  # fmt: skip
    write("results.json", results)
    write("trace.schema.json", trace_schema())
    write("analysis.schema.json", analysis_schema())


if __name__ == "__main__":
    main()
