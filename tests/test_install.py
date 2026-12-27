"""Installing MapMe with one command (docs/sdlc/spec-installatie.md)."""

import pytest

from mapme import __version__
from mapme.cli import main


def test_version_is_shown(capsys):
    with pytest.raises(SystemExit) as stop:
        main(["--version"])
    assert stop.value.code == 0
    assert capsys.readouterr().out.strip() == f"mapme {__version__}"


def _serve(tmp_path, monkeypatch):
    monkeypatch.setattr("uvicorn.run", lambda *args, **kwargs: None)
    monkeypatch.setattr("mapme.server.files", lambda package: tmp_path)
    return main(["serve"])


def test_serve_says_that_the_interface_is_missing(tmp_path, monkeypatch, capsys):
    # An installation straight from the source code has no built interface: the page would be a 404.
    assert _serve(tmp_path, monkeypatch) == 0
    assert "without the web interface" in capsys.readouterr().err


def test_serve_is_silent_when_the_interface_is_there(tmp_path, monkeypatch, capsys):
    (tmp_path / "ui").mkdir()
    assert _serve(tmp_path, monkeypatch) == 0
    assert capsys.readouterr().err == ""
