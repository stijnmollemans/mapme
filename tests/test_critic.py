"""A local model looks for the first wrong step (spec-fouten E10)."""

import json

import pytest

from mapme.critic import CriticError, OllamaCritic
from mapme.net import RemoteNotAllowedError


def critic(reply, sent=None):
    def transport(method, url, body, headers, timeout):
        assert url == "http://localhost:11434/api/chat"
        if sent is not None:
            sent.append(json.loads(body))
        yield json.dumps({"message": {"content": reply}}).encode()

    return OllamaCritic("m", transport=transport)


def answer(step, kind="logic", reason="Bob is not an admin."):
    return json.dumps({"check": "", "first_wrong_step": step, "kind": kind, "reason": reason})


def test_a_wrong_step_with_the_reason():
    sent = []
    found = critic(answer(2), sent)("Is Bob an admin?", ["Admins can write.", "So Bob is one."])
    assert (found.step, found.kind, found.reason) == (1, "logic", "Bob is not an admin.")
    text = sent[0]["messages"][0]["content"]
    assert "[Step 2]\nSo Bob is one." in text and "Is Bob an admin?" in text


def test_no_wrong_step():
    assert critic(answer(0, "none", ""))("q", ["a"]) is None


@pytest.mark.parametrize("reply", ["", "no json", "[]", answer(3), answer(-1), '{"kind": "logic"}'])
def test_an_unusable_reply_is_an_error_and_not_a_clean_bill(reply):
    with pytest.raises(CriticError):
        critic(reply)("q", ["a", "b"])


def test_too_long_and_cloud_models_are_refused():
    with pytest.raises(CriticError):
        critic(answer(0))("q", ["a" * 50_000])
    with pytest.raises(RemoteNotAllowedError):
        OllamaCritic("gpt-oss:120b-cloud").check()
