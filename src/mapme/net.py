"""Network helpers shared by adapters and summarisers (spec N1: local by default)."""

from __future__ import annotations

import urllib.request
from collections.abc import Callable, Iterator
from urllib.error import HTTPError
from urllib.parse import urlparse

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}

# (method, url, body or None, headers, timeout) -> iterator over response lines (bytes)
Transport = Callable[[str, str, bytes | None, dict[str, str], float], Iterator[bytes]]


class RemoteNotAllowedError(PermissionError):
    pass


def is_remote(url: str) -> bool:
    return urlparse(url).hostname not in LOCAL_HOSTS


def check_cloud_model(model: str, *, allow_remote: bool) -> bool:
    """True for a model that Ollama forwards to its own servers, even from localhost (N1)."""
    cloud = model.strip().lower().endswith((":cloud", "-cloud"))
    if cloud and not allow_remote:
        raise RemoteNotAllowedError(
            f"{model.strip()} draait op de servers van Ollama, niet op deze computer (N1)"
        )
    return cloud


def check_url(url: str, *, allow_remote: bool) -> str:
    """Validate an inference URL. Non-local hosts need the user's explicit consent (N1)."""
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError(f"unsupported URL: {url}")
    if is_remote(url) and not allow_remote:
        raise RemoteNotAllowedError(
            f"{parsed.hostname} is not local; pass allow_remote=True after the user agrees (N1)"
        )
    return url.rstrip("/")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect would carry the API key to a server the user never agreed to (N1)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise HTTPError(req.full_url, code, "redirect refused", headers, fp)


def _opener(url: str) -> urllib.request.OpenerDirector:
    # A proxy from the environment would see questions meant for a model on this computer.
    local = [] if is_remote(url) else [urllib.request.ProxyHandler({})]
    return urllib.request.build_opener(_NoRedirect, *local)


def http_transport(
    method: str, url: str, body: bytes | None, headers: dict[str, str], timeout: float
) -> Iterator[bytes]:
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    with _opener(url).open(req, timeout=timeout) as resp:
        yield from resp
