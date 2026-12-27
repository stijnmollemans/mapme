"""Test results and training data from traces (docs/sdlc/spec-training.md T1-T7).

``results.jsonl`` holds one judged run per line, for measuring. ``sft.jsonl``, ``kto.jsonl`` and
``dpo.jsonl`` hold the same runs in the conversational formats that TRL reads. They contain raw
reasoning, so they are only made on request (spec N3).

A label is only given when there is a reason for it. No signal is not a reason to call a run right.
"""

from __future__ import annotations

import io
import json
import re
import zipfile
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from mapme.analysis import Run, SignalItem, analyse
from mapme.arithmetic import NUMBER, plain_numbers, same_number
from mapme.consistency import outcome, same_outcome
from mapme.parsers import ParseError
from mapme.trace import Trace

RESULT_ID = "mapme.result/1"
Split = Literal["train", "test"]

README = """# Test results and training data by MapMe

- `results.jsonl`: one run per line (`mapme.result/1`). `label` is true, false or null, and
  `label_source` says why: `review` (a person), `expected` (the known answer) or `signals`
  (the answer is missing, contradicts the last conclusion, or rests on a wrong calculation).
  null means unknown, not wrong.
- `summary.json`: the counts per model. Compare them between rounds.
- `sft.jsonl`: right runs as `messages`, for supervised fine-tuning.
- `kto.jsonl`: runs with `prompt`, `completion` and a true or false `label`.
- `dpo.jsonl`: `prompt` with a right (`chosen`) and a wrong (`rejected`) run of one question.

The last three are only there when raw reasoning was included. Runs with split `test` are never in
them, and neither are agent runs with tools. An empty file means that no run qualified.

Before you train:
- The reasoning is in the text between <think> tags. Some chat templates remove it, or expect it
  in a separate field. Render one example with the template of your model and look at it.
- Labels from `signals` come from fixed rules and can be wrong. Check a sample.
- Measure on questions that are not in the training files, or you only measure memory.
- Texts are model output. Check them for personal data and harmful content, and check whether the
  licence of the model allows training with its output.
"""


class Question(BaseModel):
    """One line of a question file."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1)
    expected: str | None = None
    split: Split = "train"

    @field_validator("expected", mode="before")
    @classmethod
    def _number_as_text(cls, value: Any) -> Any:
        return str(value) if isinstance(value, int | float) else value


class Result(BaseModel):
    """One judged run; ``label`` null means that MapMe cannot tell."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    schema_: Literal["mapme.result/1"] = Field(RESULT_ID, alias="schema")
    id: str
    question: str
    expected: str | None
    split: Split
    answer: str
    outcome: str | None = Field(description="The result that the answer states, if it is clear")
    label: bool | None
    label_source: Literal["review", "expected", "signals"] | None
    signals: list[SignalItem]
    run: Run


@dataclass(frozen=True)
class Judged:
    result: Result
    trace: Trace


def _key(question: str) -> str:
    return " ".join(question.split())


def read_questions(text: str) -> list[Question]:
    """JSON Lines with ``question`` and optionally ``expected`` and ``split``."""
    found = []
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            found.append(Question.model_validate_json(line))
        except ValidationError as e:
            first = e.errors(include_input=False, include_url=False)[0]
            where = ".".join(str(p) for p in first["loc"])
            raise ParseError(
                f"line {number}: {where + ': ' if where else ''}{first['msg']}"
            ) from None
    if not found:
        raise ParseError("no questions found")
    return found


def _matches(answer: str, expected: str) -> bool | None:
    """None when the answer is unclear, or names the expected figure without concluding it."""
    found, wanted = outcome(answer), outcome(expected) or expected.strip()
    if found is None:
        return None
    if same_outcome(found, wanted):
        return True
    if not re.fullmatch(rf"-?{NUMBER}", wanted):
        # Words can be put in many ways; only a figure can be called wrong.
        return None
    figures = re.findall(NUMBER, plain_numbers(answer))
    return None if any(same_number(wanted, f) for f in figures) else False


def judge(
    trace: Trace, question: Question | None = None, run_id: str = "", split: Split = "train"
) -> Judged:
    """Label a run: a person decides first, then the expected answer, then the signals."""
    analysis = analyse(trace)
    kinds = {s.kind.value for s in analysis.signals}
    origins = {f.origin for f in analysis.figures.answer} if analysis.figures else set()
    unsound = bool(
        kinds & {"answer_mismatch", "no_answer"} or origins & {"miscalculated", "tainted"}
    )

    label: bool | None = None
    source: Literal["review", "expected", "signals"] | None = None
    expected = question.expected if question else None
    if trace.review and not trace.review.outdated:
        label, source = trace.review.verdict == "approved", "review"
    elif expected is not None:
        label = _matches(trace.answer, expected)
        if label and unsound:
            label = None  # right answer, wrong road: not an example to learn from
        source = None if label is None else "expected"
    elif unsound:
        label, source = False, "signals"
    result = Result(
        id=run_id,
        question=trace.prompt,
        expected=expected,
        split=question.split if question else split,
        answer=trace.answer,
        outcome=outcome(trace.answer),
        label=label,
        label_source=source,
        signals=analysis.signals,
        run=analysis.run,
    )
    return Judged(result, trace)


def judge_all(
    traces: Iterable[tuple[str, Trace]], questions: Sequence[Question] = ()
) -> list[Judged]:
    known = {_key(q.question): q for q in questions}
    return [judge(t, known.get(_key(t.prompt)), run_id) for run_id, t in traces]


def _completion(trace: Trace) -> str:
    answer = trace.answer.strip()
    if not trace.thinking.strip():
        return answer
    return f"<think>\n{trace.thinking.strip()}\n</think>\n\n{answer}"


def _message(role: str, content: str) -> list[dict[str, str]]:
    return [{"role": role, "content": content}]


def training_rows(items: Iterable[Judged]) -> dict[str, list[dict[str, Any]]]:
    """Rows for SFT, KTO and DPO. Contains raw reasoning: callers gate this (N3)."""
    by_question: dict[str, dict[bool, list[str]]] = {}
    prompts: dict[str, str] = {}
    for item in items:
        r, t = item.result, item.trace
        lost = bool(t.nodes) and not t.thinking  # exported without its raw reasoning
        # An agent run is more than one question and one answer; as a single text it would teach
        # the model to make up the results of its tools.
        skip = lost or t.is_agent_run or not t.prompt.strip()
        if r.label is None or r.split == "test" or skip:
            continue
        key = _key(t.prompt)
        prompts.setdefault(key, t.prompt)
        runs = by_question.setdefault(key, {True: [], False: []})[r.label]
        if (text := _completion(t)) and text not in runs:
            runs.append(text)

    rows: dict[str, list[dict[str, Any]]] = {"sft": [], "kto": [], "dpo": []}
    for key, runs in by_question.items():
        prompt = _message("user", prompts[key])
        right, wrong = runs[True], runs[False]
        for text in right:
            rows["sft"].append({"messages": [*prompt, *_message("assistant", text)]})
        for label, texts in ((True, right), (False, wrong)):
            for text in texts:
                rows["kto"].append(
                    {"prompt": prompt, "completion": _message("assistant", text), "label": label}
                )
        # Every run is used at least once, without making all combinations.
        for i in range(max(len(right), len(wrong)) if right and wrong else 0):
            rows["dpo"].append(
                {
                    "prompt": prompt,
                    "chosen": _message("assistant", right[i % len(right)]),
                    "rejected": _message("assistant", wrong[i % len(wrong)]),
                }
            )
    return rows


def summary(items: Sequence[Judged]) -> dict[str, Any]:
    """Counts per model and split, to compare one round with the next."""
    groups: dict[tuple[str, str], list[Result]] = {}
    for item in items:
        groups.setdefault((item.result.run.model, item.result.split), []).append(item.result)
    return {
        "schema": "mapme.summary/1",
        "groups": [
            {
                "model": model,
                "split": split,
                "runs": len(found),
                "right": sum(r.label is True for r in found),
                "wrong": sum(r.label is False for r in found),
                "unknown": sum(r.label is None for r in found),
                "signals": dict(
                    sorted(Counter(s.kind.value for r in found for s in r.signals).items())
                ),
            }
            for (model, split), found in groups.items()
        ],
    }


def _jsonl(rows: Iterable[dict[str, Any]]) -> str:
    return "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)


def dataset_files(items: Sequence[Judged], *, include_raw: bool = False) -> dict[str, str]:
    """File name to content. The training files are only there with ``include_raw`` (N3)."""
    files = {
        "README.md": README,
        "results.jsonl": _jsonl(i.result.model_dump(mode="json", by_alias=True) for i in items),
        "summary.json": json.dumps(summary(items), ensure_ascii=False, indent=2) + "\n",
    }
    if include_raw:
        files |= {f"{name}.jsonl": _jsonl(rows) for name, rows in training_rows(items).items()}
    return files


def dataset_zip(items: Sequence[Judged], *, include_raw: bool = False) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in dataset_files(items, include_raw=include_raw).items():
            zf.writestr(name, content)
    return buf.getvalue()


def write_dataset(folder: Path, items: Sequence[Judged], *, include_raw: bool = False) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name, content in dataset_files(items, include_raw=include_raw).items():
        (folder / name).write_text(content, encoding="utf-8", newline="\n")
