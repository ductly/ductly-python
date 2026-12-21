"""A stand-in for ``ductly._native`` while the documentation builds.

The real native core ships only inside the release wheels, so a source
checkout (and ReadTheDocs) can't import it, and ``import ductly`` would fail.
``conf.py`` installs this module in its place. It only has to make the public
modules importable and give the exceptions their documentation: nothing here
runs. Its names must match ``src/ductly/_native.pyi``, and its exception
docstrings and ``kind`` codes those of the native module (``sdk/python`` and
``sdk/core/src/error.rs`` in the Ductly monorepo).
"""

from __future__ import annotations

from typing import Any

__version__ = "docs"


class DuctlyError(Exception):
    """A Ductly tunnel or sign-in failure: the base of every error the SDK raises."""

    #: A short, stable code for the failure, such as ``"auth_required"``.
    #: Match on it, or on the subclass, rather than on the message.
    kind: str = "internal"


class AuthRequiredError(DuctlyError):
    """No Ductly account: sign in first.

    No API key was given, ``DUCTLY_API_KEY`` is unset and there is no saved
    sign-in. Sign in with :func:`ductly.login` or ``ductly auth login``, or set
    ``DUCTLY_API_KEY``.
    """

    kind = "auth_required"


class InvalidApiKeyError(DuctlyError):
    """The portal rejected the API key."""

    kind = "invalid_api_key"


class HostnameInUseError(DuctlyError):
    """The hostname is already served by another tunnel."""

    kind = "hostname_in_use"


class ConcurrentLimitError(DuctlyError):
    """The plan's concurrent tunnel limit is reached."""

    kind = "concurrent_limit"


class BlockedError(DuctlyError):
    """Blocked for violating the terms of service.

    The account, hostname or address is blocked. This is final: retrying
    doesn't help.
    """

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
