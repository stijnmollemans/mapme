"""Do several runs of one question agree? (spec-fase3 H11)"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mapme.consistency import compare_answers, outcome
from mapme.load import load_trace, read_trace
from mapme.server import create_app

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        (r"3 \times 2 = 6, so \[ \boxed{25,424\ \text{euro}} \]", "25,424"),
        (r"\boxed{1{,}5}", "1,5"),
        ("**Stap 1:** 7,50 + 0,45 = 7,95\n**Stap 2:** het totaal is 25,37 euro.", "25,37"),
        ("De klant betaalt **€ 185,13** (incl. 21% btw).", "185,13"),
        ("The total is 25.37 euros, including 21% VAT.", "25.37"),
        ("42", "42"),
        ("Chris.", "Chris"),
        ("Chris is de jongste, want Anna is ouder dan Bram en Bram is ouder dan Chris.", None),
        ("", None),
    ],
)
def test_reads_the_outcome_or_says_it_cannot(answer, expected):
    assert outcome(answer) == expected


def test_real_runs_are_grouped_and_the_wrong_one_stands_apart():
    paths = [
        FIXTURES / "live" / "qwen3_1.7b_receipt.json",
        FIXTURES / "live" / "deepseek_r1_1.5b_receipt.json",
        FIXTURES / "live_errors" / "deepseek_r1_1.5b_receipt_wrong_answer.json",
    ]
    groups, unclear = compare_answers([(p.stem, read_trace(p)) for p in paths])
    assert [(g.outcome, len(g.trace_ids)) for g in groups] == [("25,37", 2), ("25,424", 1)]
    assert unclear == []


def test_notation_does_not_matter_but_the_sign_does():
    answers = ["Totaal is 1.234,50", "The total is 1,234.50", "Het saldo is -1.234,50", ""]
    groups, unclear = compare_answers(
        [(str(i), load_trace(f"<think>Hm.</think>{a}")) for i, a in enumerate(answers)]
    )
    assert [g.trace_ids for g in groups] == [["0", "1"], ["2"]]
    assert unclear == ["3"]


def test_api():
    client = TestClient(create_app(), base_url="http://localhost")
    ids = [
        client.post("/api/import", json={"text": f"<think>Hm.</think>It is {n}."}).json()["id"]
        for n in (41, 42, 42)
    ]
    body = client.post("/api/compare-answers", json={"trace_ids": ids}).json()
    assert body == {
        "groups": [
            {"outcome": "42", "trace_ids": ids[1:]},
            {"outcome": "41", "trace_ids": ids[:1]},
        ],
        "unclear": [],
    }
    post = client.post
    assert post("/api/compare-answers", json={"trace_ids": [*ids, "gone"]}).status_code == 404
    assert post("/api/compare-answers", json={"trace_ids": ids[:1]}).status_code == 422
