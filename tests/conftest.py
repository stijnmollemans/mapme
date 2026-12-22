"""Shared test setup: an internal socket pair on Windows that does not look like traffic."""

import _socket
import socket

import pytest

NATIVE_PAIR = hasattr(_socket, "socketpair")


def windows_socketpair(family=socket.AF_INET, type=socket.SOCK_STREAM, proto=0):
    """What Python does on Windows, but without the ``socket.connect`` that offline tests refuse.

    It only connects to its own listener, so the guard in those tests keeps refusing everything
    else, 127.0.0.1 included.
    """
    with socket.socket(family, type, proto) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        client = socket.socket(family, type, proto)
        try:
            _socket.socket.connect(client, listener.getsockname())
            server, peer = listener.accept()
            if peer != client.getsockname():
                server.close()
                raise ConnectionError("unexpected peer")
        except BaseException:
            client.close()
            raise
    return server, client


@pytest.fixture(autouse=not NATIVE_PAIR)
def _internal_pair(monkeypatch):
    monkeypatch.setattr(socket, "socketpair", windows_socketpair)
