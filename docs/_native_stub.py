"""A stand-in for ``ductly._native`` while the documentation builds.

The real native core ships only inside the release wheels, so a source
checkout (and ReadTheDocs) can't import it, and ``import ductly`` would fail.
``conf.py`` installs this module in its place. It only has to make the public
modules importable and give the exceptions their documentation: nothing here
runs. Its names must match ``src/ductly/_native.pyi``.
"""

from __future__ import annotations

from typing import Any

__version__ = "docs"


class DuctlyError(Exception):
    """Base class of every error the Ductly SDK raises."""

    #: A short, stable code for the failure, such as ``"auth_required"``.
    #: Match on it, or on the subclass, rather than on the message.
    kind: str = "internal"


class AuthRequiredError(DuctlyError):
    """No API key was given and there is no saved sign-in.

    Sign in with :func:`ductly.login` or ``ductly auth login``, or set
    ``DUCTLY_API_KEY``.
    """

    kind = "auth_required"


class InvalidApiKeyError(DuctlyError):
    """The API key was rejected: it is malformed, revoked or expired."""

    kind = "invalid_api_key"


class HostnameInUseError(DuctlyError):
    """The requested reserved hostname is already served by another tunnel."""

    kind = "hostname_in_use"


class ConcurrentLimitError(DuctlyError):
    """The account already has as many tunnels open as its plan allows."""

    kind = "concurrent_limit"


class BlockedError(DuctlyError):
    """The account or the hostname is blocked from opening tunnels."""

    kind = "blocked"


# Show the exceptions under the names users import them by.
for _cls in (
    DuctlyError,
    AuthRequiredError,
    InvalidApiKeyError,
    HostnameInUseError,
    ConcurrentLimitError,
    BlockedError,
):
    _cls.__module__ = "ductly"


class Tunnel:
    def __getattr__(self, name: str) -> Any:
        raise NotImplementedError("documentation stub")


class LoginFlow:
    def __getattr__(self, name: str) -> Any:
        raise NotImplementedError("documentation stub")


def _unavailable(*args: Any, **kwargs: Any) -> Any:
    raise NotImplementedError("documentation stub")


start_login = start_login_async = save_api_key = signed_in = _unavailable
