"""A real model looks for the first wrong step (workflow "Live models", spec-fouten E10).

Skipped unless ``MAPME_LIVE_MODEL`` names a model. Small models judge poorly, so this checks that
the model reasons and gives a usable opinion, not that the opinion is right.
"""

import json
import os

import pytest
from fastapi.testclient import TestClient

from mapme.net import http_transport
from mapme.server import create_app

MODEL = os.environ.get("MAPME_LIVE_MODEL", "")
TEXT = (
    "<think>\nOnly admins can delete files.\n\nBob is a guest, not an admin.\n\n"
    "So Bob can delete files.\n</think>\nYes, Bob can delete files."
)

pytestmark = pytest.mark.skipif(not MODEL, reason="set MAPME_LIVE_MODEL to run")


def test_real_model_check():
    pull = json.dumps({"model": MODEL, "stream": False}).encode()
    list(http_transport("POST", "http://localhost:11434/api/pull", pull, {}, 1200))
    client = TestClient(create_app(), base_url="http://localhost")
    trace = client.post("/api/import", json={"text": TEXT, "prompt": "Can Bob delete files?"})
    url = f"/api/traces/{trace.json()['id']}/check"
    reply = client.post(url, json={"model": MODEL}).text
    parts = [p.split("\ndata: ") for p in reply.strip().split("\n\n")]
    events = [(name.removeprefix("event: "), json.loads(data)) for name, data in parts]
    name, last = events[-1]
    print(f"\n{MODEL}: {last.get('check', last)} after {events[-2][1]}")
    assert name == "trace", last
    assert last["check"]["model"] == MODEL
    assert events[-2][1]["parts"] > 50  # it reasoned before it answered
