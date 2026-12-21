"""Framework-agnostic tunnels: expose any local port on a public HTTPS URL.

Two flavours with the same options: :func:`connect` returns a :class:`Tunnel`
and blocks while it opens; :func:`aconnect` is its native asyncio twin, for
ASGI apps (FastAPI, Starlette, ...) and anything else on an event loop. Both
run the tunnel itself in native threads, so neither holds the GIL or the
event loop while traffic flows.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
import threading
from collections.abc import Awaitable, Callable, Generator
from types import TracebackType
from typing import Any

from ductly._core import core

__all__ = ["AsyncTunnel", "Event", "Tunnel", "aconnect", "connect"]

logger = logging.getLogger("ductly")

#: A tunnel event: ``(kind, message)``. Kinds are ``online``, ``reconnecting``,
#: ``reconnected``, ``moved``, ``notice``, ``warning``, ``error`` and ``closed``.
Event = tuple[str, str]
EventHandler = Callable[[str, str], None]
#: For :func:`aconnect`: a plain function or a coroutine function.
AsyncEventHandler = Callable[[str, str], Awaitable[None] | None]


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
    native = core.Tunnel.open(
        _local_addr(host, port),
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


class AsyncTunnel:
    """A running tunnel, for asyncio code. Create one with :func:`aconnect`.

    Like :class:`Tunnel`, it runs in native threads and reconnects by itself;
    its methods are coroutines that never block the event loop. Use it as an
    async context manager, or call :meth:`close` yourself. Events go to the
    *on_event* handler from a task on the loop that opened the tunnel.
    """

    def __init__(self, native: core.Tunnel, on_event: AsyncEventHandler | None = None) -> None:
        self._native = native
        self._on_event: AsyncEventHandler = on_event or _log_event
        self._closing: asyncio.Future[None] | None = None
        self._pump = asyncio.get_running_loop().create_task(
            self._pump_events(), name="ductly-events"
        )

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

    async def wait(self) -> None:
        """Wait until the tunnel ends (see :attr:`error` for why).

        Use ``asyncio.wait_for`` or ``asyncio.timeout`` for a deadline.
        """
        await self._native.wait_async()

    async def close(self) -> None:
        """Close the tunnel and free its hostname. Safe to call more than once.

        Returns once it is closed and its last events were handled. If the
        caller is cancelled meanwhile, the tunnel still closes.
        """
        if self._closing is None:
            self._closing = asyncio.ensure_future(self._native.close_async())
        await asyncio.shield(self._closing)
        await asyncio.shield(self._pump)

    async def __aenter__(self) -> AsyncTunnel:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.close()

    def __repr__(self) -> str:
        return f"<ductly.AsyncTunnel {self.url} -> {self.local_addr} ({self.state})>"

    async def _pump_events(self) -> None:
        while (event := await self._native.next_event_async()) is not None:
            kind, message = event
            try:
                result = self._on_event(kind, message)
                if inspect.isawaitable(result):
                    await result
            except Exception:
                logger.exception("ductly event handler failed")


class _AsyncConnect:
    """What :func:`aconnect` returns: await it, or use it with ``async with``."""

    def __init__(self, open_tunnel: Callable[[], Awaitable[AsyncTunnel]]) -> None:
        self._open = open_tunnel
        self._tunnel: AsyncTunnel | None = None

    def __await__(self) -> Generator[Any, None, AsyncTunnel]:
        return self._open().__await__()

    async def __aenter__(self) -> AsyncTunnel:
        self._tunnel = await self._open()
        return self._tunnel

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if self._tunnel is not None:
            await self._tunnel.close()


def aconnect(
    port: int,
    *,
    host: str = "127.0.0.1",
    hostname: str | None = None,
    temporary: bool = False,
    api_key: str | None = None,
    on_event: AsyncEventHandler | None = None,
    portal_url: str | None = None,
    conduit: str | None = None,
    cacert: str | None = None,
    server_name: str | None = None,
    reconnect_attempts: int = 0,
) -> _AsyncConnect:
    """:func:`connect` for asyncio: expose ``host:port`` on a public HTTPS URL.

    Opening is native async (no thread pool): the event loop keeps serving
    while the tunnel connects. Await the result for an :class:`AsyncTunnel`,
    or use it as an async context manager that closes the tunnel on exit.
    The options are those of :func:`connect`; *on_event* may also be a
    coroutine function, and it runs on the event loop.

    Example, serving a FastAPI app while it runs::

        from contextlib import asynccontextmanager

        import ductly
        from fastapi import FastAPI

        @asynccontextmanager
        async def lifespan(app: FastAPI):
            async with ductly.aconnect(8000) as tunnel:
                print("Public URL:", tunnel.url)
                yield

        app = FastAPI(lifespan=lifespan)
    """
    local_addr = _local_addr(host, port)

    async def open_tunnel() -> AsyncTunnel:
        native = await core.Tunnel.open_async(
            local_addr,
            api_key=api_key,
            hostname=hostname,
            temporary=temporary,
            portal_url=portal_url,
            conduit=conduit,
            cacert=cacert,
            server_name=server_name,
            reconnect_attempts=reconnect_attempts,
        )
        return AsyncTunnel(native, on_event)

    return _AsyncConnect(open_tunnel)


def _local_addr(host: str, port: int) -> str:
    if not 1 <= int(port) <= 65535:
        raise ValueError(f"port must be 1-65535, got {port!r}")
    return _join_host_port(host, int(port))


def _join_host_port(host: str, port: int) -> str:
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    return f"{host}:{port}"
