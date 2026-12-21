"""Official Python SDK for Ductly: serve your app on a public HTTPS URL.

Framework integrations ship as extras of this package, each with its own
install target, e.g. ``pip install "ductly[django]"`` (see the README).
The framework-agnostic API::

    import ductly

    with ductly.connect(8000) as tunnel:
        print(tunnel.url)
        tunnel.wait()

and its native asyncio twin::

    async with ductly.aconnect(8000) as tunnel:
        print(tunnel.url)
        await tunnel.wait()
"""

from ductly._version import __version__
from ductly.auth import alogin, is_signed_in, login, login_with_key
from ductly.errors import (
    AuthRequiredError,
    BlockedError,
    ConcurrentLimitError,
    DuctlyError,
    HostnameInUseError,
    InvalidApiKeyError,
)
from ductly.tunnel import AsyncTunnel, Event, Tunnel, aconnect, connect

__all__ = [
    "AsyncTunnel",
    "AuthRequiredError",
    "BlockedError",
    "ConcurrentLimitError",
    "DuctlyError",
    "Event",
    "HostnameInUseError",
    "InvalidApiKeyError",
    "Tunnel",
    "__version__",
    "aconnect",
    "alogin",
    "connect",
    "is_signed_in",
    "login",
    "login_with_key",
]
