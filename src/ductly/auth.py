"""Signing in to Ductly.

Every Ductly client (this SDK, the ``ductly`` CLI, the Mac app) shares one
sign-in, the API key saved in ``~/.ductly/config.json``. Signing in with any of
them signs in all of them. ``DUCTLY_API_KEY`` in the environment takes
precedence over the saved key.
"""

from __future__ import annotations

import contextlib
import sys
import webbrowser
from typing import Protocol

from ductly._core import core

__all__ = ["alogin", "is_signed_in", "login", "login_with_key"]


class _Writer(Protocol):
    def write(self, s: str, /) -> object: ...
    def flush(self) -> object: ...


def is_signed_in(api_key: str | None = None) -> bool:
    """Whether an API key is available: *api_key*, ``DUCTLY_API_KEY``, or a saved sign-in."""
    return bool(core.signed_in(api_key))


def login(
    *,
    portal_url: str | None = None,
    open_browser: bool = True,
    timeout: float = 900.0,
    out: _Writer | None = None,
) -> str:
    """Sign in through the browser (or create a free account) and save the API key.

    Prints the sign-in URL to *out* (default ``sys.stdout``), opens it in the
    default browser unless *open_browser* is false, and waits up to *timeout*
    seconds for the browser to come back. Returns the path the key was saved to.
    """
    stream = out or sys.stdout
    flow = core.start_login(portal_url)
    _announce(stream, flow.authorize_url, open_browser)
    path = flow.finish(timeout)
    stream.write(f"Signed in. API key saved to {path}\n")
    stream.flush()
    return str(path)


async def alogin(
    *,
    portal_url: str | None = None,
    open_browser: bool = True,
    timeout: float = 900.0,
    out: _Writer | None = None,
) -> str:
    """:func:`login` for asyncio: waits for the browser without blocking the loop."""
    stream = out or sys.stdout
    flow = await core.start_login_async(portal_url)
    _announce(stream, flow.authorize_url, open_browser)
    path = await flow.finish_async(timeout)
    stream.write(f"Signed in. API key saved to {path}\n")
    stream.flush()
    return str(path)


def _announce(stream: _Writer, url: str, open_browser: bool) -> None:
    stream.write(
        "Opening your browser to sign in to Ductly (or create a free account)...\n"
        "If it doesn't open, visit this URL:\n\n"
        f"  {url}\n\n"
    )
    stream.flush()
    if open_browser:
        # No browser is fine: the URL is printed.
        with contextlib.suppress(Exception):
            webbrowser.open(url)


def login_with_key(api_key: str, *, portal_url: str | None = None) -> str:
    """Save an API key from the portal's API Keys page. Returns the path written."""
    return str(core.save_api_key(api_key, portal_url))
