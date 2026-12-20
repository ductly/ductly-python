"""Framework-agnostic tunnels: expose any local port on a public HTTPS URL."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from types import TracebackType

from ductly._core import core

__all__ = ["Event", "Tunnel", "connect"]

logger = logging.getLogger("ductly")

#: A tunnel event: ``(kind, message)``. Kinds are ``online``, ``reconnecting``,
#: ``reconnected``, ``moved``, ``notice``, ``warning``, ``error`` and ``closed``.
Event = tuple[str, str]
EventHandler = Callable[[str, str], None]


class Tunnel:
    """A running tunnel from a public URL to a local port.

    Create one with :func:`connect`. The tunnel runs in the background (in
    native threads, without holding the GIL) and reconnects by itself when the
    connection drops, until :meth:`close` is called or the process exits.
    It is also a context manager that closes on exit.
    """

    def __init__(self, native: core.Tunnel, on_event: EventHandler | None = None) -> None:
        self._native = native
        self._on_event = on_event or _log_event
        self._closed = threading.Event()
        self._pump = threading.Thread(target=self._pump_events, name="ductly-events", daemon=True)
        self._pump.start()

    @property
    def url(self) -> str:
        """The public URL, e.g. ``https://myapp.via.ductly.io``."""
        return str(self._native.url)

    @property
    def hostname(self) -> str:
        """The public hostname, e.g. ``myapp.via.ductly.io``."""
        return str(self._native.hostname)

    @property
    def local_addr(self) -> str:
        """The local ``host:port`` the tunnel forwards to."""
        return str(self._native.local_addr)

    @property
    def temporary(self) -> bool:
        """True for a temporary URL, False for a permanent one."""
        return bool(self._native.temporary)

    @property
    def state(self) -> str:
        """``online``, ``reconnecting`` or ``closed``."""
        return str(self._native.state)

    @property
    def error(self) -> str | None:
        """Why the tunnel closed, if it gave up; otherwise None."""
        err = self._native.error
        return None if err is None else str(err)

    def wait(self, timeout: float | None = None) -> bool:
        """Block until the tunnel ends. Returns False if *timeout* passed first."""
        return bool(self._native.wait(timeout))

    def close(self) -> None:
        """Close the tunnel and free its hostname. Safe to call more than once."""
        if not self._closed.is_set():
            self._closed.set()
            self._native.close()

    def __enter__(self) -> Tunnel:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

    def __repr__(self) -> str:
        return f"<ductly.Tunnel {self.url} -> {self.local_addr} ({self.state})>"

    def _pump_events(self) -> None:
        while True:
            event = self._native.next_event(1.0)
            if event is None:
                if self._native.state == "closed":
                    return
                continue
            kind, message = event
            try:
                self._on_event(kind, message)
            except Exception:
                logger.exception("ductly event handler failed")
            if kind in ("closed", "error"):
                return


def _log_event(kind: str, message: str) -> None:
    level = {
        "warning": logging.WARNING,
        "error": logging.ERROR,
        "reconnecting": logging.WARNING,
    }.get(kind, logging.INFO)
    logger.log(level, "%s", message)


def connect(
    port: int,
    *,
    host: str = "127.0.0.1",
    hostname: str | None = None,
    temporary: bool = False,
    api_key: str | None = None,
    on_event: EventHandler | None = None,
    portal_url: str | None = None,
    conduit: str | None = None,
    cacert: str | None = None,
    server_name: str | None = None,
    reconnect_attempts: int = 0,
) -> Tunnel:
    """Expose ``host:port`` on a public HTTPS URL and return the running tunnel.

    Blocks until the tunnel is online (typically about a second). By default
    it serves your account's permanent URL, the same one every run; pass
    *hostname* for a reserved hostname, or ``temporary=True`` for a fresh
    temporary URL. If the permanent URL is already in use by another tunnel,
    a temporary URL is used instead (a ``notice`` event says so).

    *api_key* defaults to ``DUCTLY_API_KEY``, then the saved sign-in (see
    :func:`ductly.login`); :class:`ductly.AuthRequiredError` is raised when
    there is neither. *on_event* is called from a background thread with
    ``(kind, message)`` for each event; by default events go to the
    ``ductly`` logger. *portal_url*, *conduit*, *cacert* and *server_name* are
    for self-hosted Ductly deployments (``DUCTLY_DOMAIN`` sets the first two).
    *reconnect_attempts* bounds reconnects after a dropped connection (0
    retries forever).

    Example::

        import ductly

        with ductly.connect(8000) as tunnel:
            print("Public URL:", tunnel.url)
            tunnel.wait()
    """
    if not 1 <= int(port) <= 65535:
        raise ValueError(f"port must be 1-65535, got {port!r}")
    native = core.Tunnel.open(
        _join_host_port(host, int(port)),
        api_key=api_key,
        hostname=hostname,
        temporary=temporary,
        portal_url=portal_url,
        conduit=conduit,
        cacert=cacert,
        server_name=server_name,
        reconnect_attempts=reconnect_attempts,
    )
    return Tunnel(native, on_event)


def _join_host_port(host: str, port: int) -> str:
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    return f"{host}:{port}"
