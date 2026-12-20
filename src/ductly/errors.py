"""Exceptions raised by the Ductly SDK.

They are the native core's exception classes, re-exported so callers can catch
them without importing the core. Every one carries a ``kind`` attribute, a
short stable code such as ``"auth_required"``.
"""

from __future__ import annotations

from ductly._core import core

DuctlyError = core.DuctlyError
AuthRequiredError = core.AuthRequiredError
InvalidApiKeyError = core.InvalidApiKeyError
HostnameInUseError = core.HostnameInUseError
ConcurrentLimitError = core.ConcurrentLimitError
BlockedError = core.BlockedError

__all__ = [
    "AuthRequiredError",
    "BlockedError",
    "ConcurrentLimitError",
    "DuctlyError",
    "HostnameInUseError",
    "InvalidApiKeyError",
]
