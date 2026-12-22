"""Ollama forwards cloud models to its own servers, so they are remote (N1, GDPR)."""

import json

import pytest
from fastapi.testclient import TestClient

from mapme.adapters import OllamaAdapter
from mapme.net import RemoteNotAllowedError
from mapme.server import create_app


def transport(method, url, body, headers, timeout):
    yield json.dumps({"message": {"thinking": "So 2.", "content": "2"}, "done": True}).encode()


@pytest.mark.parametrize("model", ["gemma4:cloud", "gpt-oss:120b-cloud", "Kimi-K2.5:Cloud "])
def test_a_cloud_model_needs_consent_and_is_flagged(model):
    with pytest.raises(RemoteNotAllowedError):
        OllamaAdapter(model, transport=transport)
    trace = OllamaAdapter(model, allow_remote=True, transport=transport).complete("1+1?")
    assert trace.meta.remote is True


def test_a_local_model_with_cloud_in_its_name_stays_local():
    trace = OllamaAdapter("cloudy:7b", transport=transport).complete("1+1?")
    assert trace.meta.remote is False


def test_the_server_refuses_a_cloud_model_without_consent():
    client = TestClient(create_app(transport=transport), base_url="http://localhost")
    body = {"adapter": "ollama", "model": "gemma4:cloud", "prompt": "1+1?"}
    assert client.post("/api/run", json=body).status_code == 403
