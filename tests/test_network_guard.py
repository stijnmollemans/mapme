"""The offline tests must refuse every connection, yet run on Windows.

Windows has no native ``socketpair``: Python builds one for each event loop from a connection to
127.0.0.1 within the process. Tests that replace ``socket.connect`` saw that as network traffic.
"""

import asyncio
import socket
import urllib.request

import pytest


@pytest.fixture
def refused(monkeypatch):
    """The same guard as in the offline tests."""
    attempts = []

    def refuse(self, address):
        attempts.append(address)
        raise AssertionError(f"network connection attempted: {address}")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    return attempts


def test_an_event_loop_starts_under_the_guard(refused):
    asyncio.run(asyncio.sleep(0))
    assert refused == []


def test_the_internal_pair_works_under_the_guard(refused):
    a, b = socket.socketpair()
    with a, b:
        a.sendall(b"ping")
        assert b.recv(4) == b"ping"
    assert refused == []


@pytest.mark.parametrize("address", [("192.0.2.1", 80), ("127.0.0.1", 11434)])
def test_other_connections_are_still_refused(refused, address):
    with socket.socket() as s, pytest.raises(AssertionError):
        s.connect(address)
    assert refused == [address]


def test_the_transport_of_mapme_is_still_refused(refused):
    with pytest.raises(AssertionError):
        urllib.request.urlopen("http://127.0.0.1:11434/", timeout=1)
    assert len(refused) == 1
