"""``mapme analyse`` answers in English, or in Dutch with --lang nl (spec-installatie.md, I6)."""

import csv
import json

import pytest

from mapme.cli import main

WRONG = "<think>16 × 15 = 250 euro.</think>The output costs 250 euro."
IN_ANSWER = "<think>We calculate 16 × 15 = 240 euro.</think>16 × 15 = 250 euro."


@pytest.fixture
def analyse(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "wrong.txt").write_text(WRONG, encoding="utf-8")
    (tmp_path / "in-answer.txt").write_text(IN_ANSWER, encoding="utf-8")

    def run(*args):
        assert main(["analyse", *args]) == 0
        return capsys.readouterr().out

    return run


def test_english_is_the_default(analyse):
    assert analyse("wrong.txt").splitlines() == [
        "wrong.txt: 1 step, 1 signal",
        "  step 1: Wrong calculation: 16 × 15 = 250 (expected 240)",
    ]


def test_dutch_on_request(analyse):
    assert analyse("wrong.txt", "--lang", "nl").splitlines() == [
        "wrong.txt: 1 stappen, 1 signalen",
        "  stap 1: Berekening klopt niet: 16 × 15 = 250 (verwacht 240)",
    ]


@pytest.mark.parametrize(("lang", "answer"), [("en", "answer"), ("nl", "antwoord")])
def test_csv_and_json_follow_the_language(analyse, lang, answer):
    rows = list(
        csv.DictReader(analyse("in-answer.txt", "--format", "csv", "--lang", lang).split("\n"))
    )
    (signal,) = json.loads(analyse("in-answer.txt", "--format", "json", "--lang", lang))[0][
        "signals"
    ]
    assert rows[0]["step"] == signal["place"] == answer
    assert rows[0]["text"] == signal["text"]
