"""A file with several runs: each run is read on its own, and nothing unread passes as fine."""

import csv
import json

import pytest
from fastapi.testclient import TestClient

from mapme.cli import main
from mapme.load import load_trace
from mapme.parsers import ParseError
from mapme.server import create_app

WRONG = "16 * 15 = 250"
RIGHT = "16 * 15 = 240"


def lines(*items) -> str:
    return "\n".join(i if isinstance(i, str) else json.dumps(i) for i in items)


def chat(thinking, answer="ok", **extra):
    message = {"role": "assistant", "reasoning_content": thinking, "content": answer}
    choice = {"index": 0, "message": message, "finish_reason": "stop"}
    return {"object": "chat.completion", "model": "qwen3", "choices": [choice], **extra}


def batch(custom_id, body, status=200, error=None):
    response = {"status_code": status, "request_id": "r", "body": body}
    return {"id": "b", "custom_id": custom_id, "response": response, "error": error}


def chunk(delta, finish=None, index=0, **extra):
    choice = {"index": index, "delta": delta, "finish_reason": finish}
    return {"object": "chat.completion.chunk", "choices": [choice], **extra}


@pytest.fixture
def analyse(tmp_path, capsys):
    def run(text, *options):
        path = tmp_path / "runs.jsonl"
        path.write_text(text, encoding="utf-8")
        capsys.readouterr()
        code = main(["analyse", str(path), "--format", "json", *options])
        captured = capsys.readouterr()
        return code, json.loads(captured.out or "[]"), captured.err

    return run


def expressions(row):
    return [s["expression"] for s in row["signals"] if s["kind"] == "arithmetic"]


def test_openai_batch_output_is_checked_per_request(analyse):
    text = lines(batch("a", chat(WRONG)), batch("b", chat(RIGHT)), batch("c", chat(WRONG)))
    code, rows, _ = analyse(text, "--fail-on-signals")
    assert code == 3
    assert [r["id"] for r in rows] == ["a", "b", "c"]
    assert [expressions(r) for r in rows] == [["16 × 15 = 250"], [], ["16 × 15 = 250"]]
    assert [r["file"].rsplit("#", 1)[1] for r in rows] == ["1", "2", "3"]


def test_a_failed_request_in_a_batch_is_reported(analyse):
    failed = batch("bad", {"error": {"message": "SECRET"}}, status=500)
    expired = {"custom_id": "late", "response": None, "error": {"code": "batch_expired"}}
    code, rows, err = analyse(lines(batch("a", chat(RIGHT)), failed, expired))
    assert code == 1 and len(rows) == 1
    assert "#2" in err and "500" in err and "#3" in err and "SECRET" not in err


@pytest.mark.parametrize(
    "make",
    [
        lambda t, a: chat(t, a),
        lambda t, a: {"response": f"<think>{t}</think>{a}"},
        lambda t, a: {"model": "m", "message": {"thinking": t, "content": a}, "done": True},
        lambda t, a: {"choices": [{"text": f"<think>{t}</think>{a}", "finish_reason": "stop"}]},
    ],
)
@pytest.mark.parametrize("as_list", [False, True])
def test_answers_are_never_joined(analyse, make, as_list):
    items = [make(f"16 * {n} = 250", "250") for n in (2, 3, 4)]
    code, rows, _ = analyse(json.dumps(items, indent=1) if as_list else lines(*items))
    assert code == 0
    assert [expressions(r) for r in rows] == [[f"16 × {n} = 250"] for n in (2, 3, 4)]


def test_one_stream_stays_one_run_and_two_streams_become_two():
    ollama = [
        {"message": {"thinking": "One. "}, "done": False},
        {"message": {"thinking": "Two."}, "done": False},
        {"message": {"content": "2"}, "done": True},
    ]
    sse = [
        chunk({"role": "assistant", "reasoning": "One. "}),
        chunk({"reasoning": "Two."}),
        chunk({"content": "2"}),
        chunk({}, "stop"),
        {"object": "chat.completion.chunk", "choices": [], "usage": {}},
    ]
    for stream in (ollama, sse):
        for text in (lines(*stream), "\n\n".join(f"data: {json.dumps(c)}" for c in stream)):
            trace = load_trace(text)
            assert (trace.thinking, trace.answer) == ("One. Two.", "2")
            with pytest.raises(ParseError, match="2 runs"):
                load_trace(text + "\n" + text)


def test_a_stream_without_an_end_does_not_swallow_the_next_one():
    first = [chunk({"role": "assistant", "content": "a"}, id="1")]
    second = [chunk({"role": "assistant", "content": "b"}, id="2"), chunk({}, "stop", id="2")]
    with pytest.raises(ParseError, match="2 runs"):
        load_trace(lines(*first, *second))


def test_several_choices_are_several_runs(analyse):
    several = chat(RIGHT)
    several["choices"].append({"index": 1, "message": {"reasoning": WRONG, "content": "250"}})
    _, rows, _ = analyse(json.dumps(several))
    assert [expressions(r) for r in rows] == [[], ["16 × 15 = 250"]]
    streamed = lines(
        chunk({"content": "a"}), chunk({"content": "b"}, index=1),
        chunk({}, "stop"), chunk({}, "stop", index=1),
    )  # fmt: skip
    with pytest.raises(ParseError, match="2 runs"):
        load_trace(streamed)


@pytest.mark.parametrize(
    "text",
    [
        '{"response": {"status_code": 200, "body": {"foo": 1}}}',
        '{"choices": []}',
        '{"choices": [{"message": {"role": "assistant", "content": null}}]}',
        '{"message": "hello"}',
        '{"custom_id": "a", "response": {"status_code": 200, "body": {"output": []}}}',
        '{"messages": [{"role": "user", "content": "hi"}], "foo": 1}',
        "[]",
        "<think></think>",
    ],
)
def test_nothing_to_check_is_an_error_and_not_a_clean_result(analyse, text):
    code, rows, err = analyse(text, "--fail-on-signals")
    assert code == 1 and rows == [] and "Cannot read trace" in err


def test_a_damaged_line_is_named_and_the_rest_is_checked(analyse):
    cut = '{"response": "<think>SECRET 1 + 1 = 3'
    row = {"response": f"<think>{WRONG}</think>250"}
    for text, bad in ((lines(row, cut, row), "#2"), (lines(cut, row, row), "#1"),
                      (lines(row, row, cut), "#3")):  # fmt: skip
        code, rows, err = analyse(text)
        assert code == 1 and [expressions(r) for r in rows] == [["16 × 15 = 250"]] * 2
        assert bad in err and "SECRET" not in err


def test_unknown_records_between_good_ones_are_reported(analyse):
    code, rows, err = analyse(lines(chat(WRONG), {"foo": 1}, 7))
    assert code == 1 and len(rows) == 1 and "#2" in err and "#3" in err


def test_pretty_printed_objects_after_each_other(analyse):
    items = [{"response": f"<think>16 * {n} = 250</think>250"} for n in (2, 3)]
    _, rows, _ = analyse("\n".join(json.dumps(i, indent=2) for i in items))
    assert [expressions(r) for r in rows] == [["16 × 2 = 250"], ["16 × 3 = 250"]]


def test_mapme_exports_can_be_lines_too(analyse):
    one = json.dumps(json.loads(load_trace(f"<think>{WRONG}</think>250").to_json()))
    _, rows, _ = analyse(lines(one, one))
    assert [expressions(r) for r in rows] == [["16 × 15 = 250"]] * 2


def test_the_question_and_the_id_come_along(tmp_path, capsys):
    path = tmp_path / "r.jsonl"
    rows = [{"id": n, "prompt": f"Question {n}?", "response": f"{n}."} for n in (7, 8)]
    path.write_text(lines(*rows))
    assert main(["analyse", str(path), "--format", "jsonl"]) == 0
    found = [json.loads(x) for x in capsys.readouterr().out.strip().split("\n")]
    assert [f["question"] for f in found] == ["Question 7?", "Question 8?"]
    assert [f["run"]["params"]["source_id"] for f in found] == ["7", "8"]
    main(["analyse", str(path), "--format", "csv"])
    assert [r["id"] for r in csv.DictReader(capsys.readouterr().out.splitlines())] == ["7", "8"]


def test_convert_refuses_a_series_and_says_what_to_do(tmp_path, capsys):
    path = tmp_path / "r.jsonl"
    path.write_text(lines(chat(WRONG), chat(RIGHT)))
    assert main(["convert", str(path), str(tmp_path / "out.json")]) == 1
    err = capsys.readouterr().err
    assert "2 runs" in err and "analyse" in err


def test_dataset_judges_every_run(tmp_path):
    path = tmp_path / "r.jsonl"
    path.write_text(lines(chat(WRONG), chat(RIGHT)))
    assert main(["dataset", str(path), "--output", str(tmp_path / "out")]) == 0
    assert len((tmp_path / "out" / "results.jsonl").read_text().strip().split("\n")) == 2


def test_the_app_opens_every_run_of_a_series():
    client = TestClient(create_app(), base_url="http://127.0.0.1")
    text = lines(
        {"prompt": "One?", "response": "1."}, {"prompt": "Two?", "response": "2."}, {"x": 1}
    )
    first = client.post("/api/import", json={"text": text}).json()
    assert first["prompt"] == "One?" and first["series"] == {"opened": 2, "failed": 1}
    assert [t["prompt"] for t in client.get("/api/traces").json()] == ["One?", "Two?"]
    single = client.post("/api/import", json={"text": "<think>a</think>b"}).json()
    assert "series" not in single


def test_the_app_refuses_more_runs_than_it_can_keep():
    client = TestClient(create_app(), base_url="http://127.0.0.1")
    text = lines(*[{"response": f"{n}."} for n in range(101)])
    refused = client.post("/api/import", json={"text": text})
    assert refused.status_code == 422 and "101 runs" in refused.json()["detail"]
    assert client.get("/api/traces").json() == []


def test_a_rare_line_separator_inside_a_text_does_not_cut_a_run(analyse):
    row = json.dumps({"response": f"<think>a\u2028{WRONG}</think>250"}, ensure_ascii=False)
    code, rows, _ = analyse(lines(row, row, "{broken"))
    assert code == 1 and [expressions(r) for r in rows] == [["16 × 15 = 250"]] * 2
