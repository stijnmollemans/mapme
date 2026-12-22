"""Test results and training data (docs/sdlc/spec-training.md T1-T7)."""

import io
import json
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mapme import cli
from mapme.load import load_trace, read_trace
from mapme.parsers import ParseError
from mapme.server import create_app
from mapme.trace import Review
from mapme.training import Question, dataset_files, judge, judge_all, read_questions, training_rows

FIXTURES = Path(__file__).parent / "fixtures"
ASK = "How much is 16 × 15?"
RIGHT = "<think>So 16 × 15 = 240.</think>It is 240."
WRONG = "<think>So 16 × 15 = 250.</think>It is 250."


def label(text, expected=None, review=None, outdated=False):
    trace = load_trace(text, prompt=ASK)
    if review:
        trace.review = Review(verdict=review, reviewer="An Peeters", outdated=outdated)
    question = Question(question=ASK, expected=expected) if expected else None
    result = judge(trace, question).result
    return result.label, result.label_source


@pytest.mark.parametrize(
    ("args", "wanted"),
    [
        ((RIGHT,), (None, None)),  # no signal is not proof
        ((WRONG,), (False, "signals")),
        ((RIGHT, "240"), (True, "expected")),
        ((WRONG, "240"), (False, "expected")),
        ((WRONG, "250"), (None, None)),  # the expected answer, reached by a wrong sum
        ((RIGHT, "240", "rejected"), (False, "review")),
        ((WRONG, None, "approved"), (True, "review")),
        ((WRONG, None, "approved", True), (False, "signals")),  # outdated review
        (("<think>So 16 × 15 = 240.</think>",), (False, "signals")),  # cut off
        # A mistake that the model corrects itself does not make the run wrong.
        (("<think>16 × 15 = 250.\n\nWait, 16 × 15 = 240.\n\nSo it is 240.</think>It is 240.",),
         (None, None)),
        # Both figures are named: unclear, so not called wrong.
        (("<think>Hm.</think>Not 240, the total is 250.", "240"), (None, None)),
        # Other words can mean the same.
        (("<think>Hm.</think>Two hundred and forty", "a lot"), (None, None)),
    ],
)  # fmt: skip
def test_labels(args, wanted):
    assert label(*args) == wanted


def test_labels_of_real_runs_match_the_check_by_hand():
    backoff = "deepseek_r1_1.5b_backoff_wrong_answer"
    ask = read_trace(FIXTURES / "live_errors" / f"{backoff}.json").prompt
    questions = [Question(question=ask, expected="6200")]
    paths = sorted(FIXTURES.glob("live*/*.json"))
    found = {i.result.id: i.result.label for i in judge_all(
        [(p.stem, read_trace(p)) for p in paths], questions)}  # fmt: skip
    assert {k for k, v in found.items() if v is False} == {
        backoff,
        "deepseek_r1_1.5b_receipt_wrong_answer",
    }
    assert {k for k, v in found.items() if v} == {"qwen3_1.7b_backoff"}


def test_training_rows_have_the_documented_columns_and_pair_right_with_wrong():
    texts = [RIGHT, WRONG, WRONG, WRONG.replace("So", "Then")]
    question = Question(question=ASK, expected="240")
    rows = training_rows(judge(load_trace(t, prompt=ASK), question) for t in texts)
    user = [{"role": "user", "content": ASK}]
    good = "<think>\nSo 16 × 15 = 240.\n</think>\n\nIt is 240."
    assert rows["sft"] == [{"messages": [*user, {"role": "assistant", "content": good}]}]
    assert [r["label"] for r in rows["kto"]] == [True, False, False]  # the double run is dropped
    assert set(rows["kto"][0]) == {"prompt", "completion", "label"}
    assert len(rows["dpo"]) == 2
    for row in rows["dpo"]:
        assert row["prompt"] == user and row["chosen"][0]["content"] == good
        assert "250" in row["rejected"][0]["content"]


def test_test_questions_and_traces_without_reasoning_stay_out_of_training():
    held_out = Question(question=ASK, expected="240", split="test")
    bare = load_trace(load_trace(RIGHT, prompt=ASK).to_json())
    items = [judge(load_trace(RIGHT, prompt=ASK), held_out),
             judge(bare, Question(question=ASK, expected="240"))]  # fmt: skip
    assert items[0].result.label is True
    assert not any(training_rows(items).values())


def test_raw_reasoning_only_on_request_and_never_the_name_of_the_reviewer():
    trace = load_trace("<think>Fine. A secret plan.</think>It is 240.", prompt=ASK)
    trace.review = Review(verdict="approved", reviewer="An Peeters")
    closed = dataset_files([judge(trace)])
    assert set(closed) == {"README.md", "results.jsonl", "summary.json"}
    opened = dataset_files([judge(trace)], include_raw=True)
    assert "secret plan" not in "".join(closed.values()) and "secret plan" in opened["sft.jsonl"]
    assert "Peeters" not in "".join(opened.values())


@pytest.mark.parametrize("line", ['{"expected": 3}', '{"question": "x", "splt": "test"}', "x"])
def test_a_bad_question_file_names_the_line(line):
    with pytest.raises(ParseError, match="line 2"):
        read_questions('{"question": "ok"}\n' + line)


class FakeOllama:
    """Answers right, wrong, right, wrong."""

    def __init__(self, fail=False):
        self.calls, self.fail = 0, fail

    def __call__(self, method, url, body, headers, timeout):
        self.calls += 1
        if self.fail:
            raise ConnectionRefusedError("no server")
        n = 240 if self.calls % 2 else 250
        message = {"thinking": f"So 16 × 15 = {n}.", "content": f"It is {n}."}
        yield json.dumps({"message": message, "done": True}).encode()


@pytest.fixture
def questions(tmp_path):
    path = tmp_path / "q.jsonl"
    path.write_text(json.dumps({"question": ASK, "expected": 240}), encoding="utf-8")
    return str(path)


def test_command_test_asks_judges_and_keeps_the_traces(tmp_path, capsys, questions):
    out = tmp_path / "round1"
    args = ["test", questions, "--model", "m", "--runs", "4", "--output", str(out)]
    assert cli.main([*args, "--include-raw"], transport=FakeOllama()) == 0
    assert "4 runs, 2 right, 2 wrong, 0 unknown" in capsys.readouterr().out
    assert len((out / "dpo.jsonl").read_text(encoding="utf-8").splitlines()) == 1
    group = json.loads((out / "summary.json").read_text(encoding="utf-8"))["groups"][0]
    assert group["model"] == "m" and group["signals"]["arithmetic"] == 2
    # The saved traces give the same result again.
    again = ["dataset", str(out / "traces"), "--questions", questions, "--include-raw"]
    assert cli.main([*again, "--output", str(tmp_path / "again")]) == 0
    assert (tmp_path / "again" / "kto.jsonl").read_text() == (out / "kto.jsonl").read_text()
    assert cli.main(args, transport=FakeOllama()) == 2, "existing results are not overwritten"


def test_the_question_file_may_sit_next_to_the_traces(tmp_path, questions):
    (tmp_path / "a.txt").write_text(RIGHT, encoding="utf-8")
    args = ["dataset", str(tmp_path), "--questions", questions, "--output", str(tmp_path / "o")]
    assert cli.main(args) == 0
    assert len((tmp_path / "o" / "results.jsonl").read_text(encoding="utf-8").splitlines()) == 1


def test_command_test_without_raw_text_writes_none(tmp_path, questions):
    out = tmp_path / "r"
    args = ["test", questions, "--model", "m", "--output", str(out)]
    assert cli.main(args, transport=FakeOllama()) == 0
    assert not (out / "sft.jsonl").exists()
    trace = json.loads(next((out / "traces").iterdir()).read_text(encoding="utf-8"))
    assert trace["thinking"] == ""


@pytest.mark.parametrize(
    "extra", [["--model", "m:cloud"], ["--model", "m", "--base-url", "http://example.com"]]
)
def test_command_test_stays_on_this_computer(tmp_path, questions, extra):
    fake = FakeOllama()
    args = ["test", questions, *extra, "--output", str(tmp_path / "r")]
    assert cli.main(args, transport=fake) == 2 and fake.calls == 0


def test_command_test_stops_when_there_is_no_server(tmp_path, capsys, questions):
    fake = FakeOllama(fail=True)
    args = ["test", questions, "--model", "m", "--runs", "9", "--output", str(tmp_path / "r")]
    assert cli.main(args, transport=fake) == 1 and fake.calls == 3
    assert "stopping" in capsys.readouterr().err


def test_the_app_gives_all_traces_as_a_zip():
    client = TestClient(create_app(), base_url="http://localhost")
    for text, verdict in ((RIGHT, "approved"), (WRONG, "rejected")):
        view = client.post("/api/import", json={"text": text, "prompt": ASK}).json()
        body = {"verdict": verdict, "reviewer": "An Peeters"}
        client.put(f"/api/traces/{view['id']}/review", json=body)
    closed = zipfile.ZipFile(io.BytesIO(client.get("/api/dataset").content))
    assert "dpo.jsonl" not in closed.namelist()
    opened = zipfile.ZipFile(io.BytesIO(client.get("/api/dataset?include_raw=true").content))
    (pair,) = opened.read("dpo.jsonl").decode().splitlines()
    assert "240" in json.loads(pair)["chosen"][0]["content"]
