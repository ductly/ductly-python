"""The FastAPI (and Starlette) integration: a tunnel for the development server.

:class:`Ductly` opens the tunnel in one of two places, so that the app's code
is the only thing that changes, and ``fastapi dev`` or ``uvicorn`` run as usual:

1. **The ``fastapi dev`` process.** The FastAPI CLI imports the app's module in
   its own process to find the app, before it starts uvicorn, which runs the
   server (and, with ``--reload``, every reloaded copy of it) in a child
   process. ``Ductly(app)`` finds the CLI's ``dev`` command on the call
   stack, with its ``--host`` and ``--port``, and opens the tunnel right there, once: it
   outlives every reload. Server processes inherit its URL from the
   environment.

2. **The app's lifespan**, everywhere else: ``uvicorn main:app --reload``, or a
   server started with ``enabled=True`` or ``DUCTLY_ENABLED=1``. The address
   comes from the uvicorn config of the server running the lifespan (or
   *port*). With ``--reload`` it is reopened, on the same URL, after each
   reload.

Either way, the URL is known before the app's own startup code runs.
"""

from __future__ import annotations

import asyncio
import atexit
import os
import sys
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass
from typing import Any

from starlette.applications import Starlette
from starlette.middleware.trustedhost import TrustedHostMiddleware

from ductly import auth
from ductly.errors import DuctlyError
from ductly.tunnel import AsyncTunnel, Tunnel, aconnect, connect

__all__ = ["PUBLIC_URL_ENV", "Ductly", "public_host", "public_url"]

#: The tunnel's URL, once it is online. Set in the process that opened the
#: tunnel, and so inherited by the server processes it starts.
PUBLIC_URL_ENV = "DUCTLY_FASTAPI_PUBLIC_URL"
# Set by the FastAPI CLI's process once it decided about the tunnel, opened or
# not, so that the server processes it starts don't try again on every reload.
_CLI_DECIDED_ENV = "DUCTLY_FASTAPI_CLI_DECIDED"


def public_url() -> str | None:
    """The tunnel's public URL, e.g. ``https://quiet-river.via.ductly.io``.

    None when no tunnel is open: before the app's lifespan starts (under
    ``uvicorn``), when the tunnel is disabled or failed, and in production.
    """
    return os.environ.get(PUBLIC_URL_ENV) or None


def public_host() -> str | None:
    """The tunnel's public hostname, e.g. ``quiet-river.via.ductly.io``, or None."""
    url = public_url()
    if url is None:
        return None
    return url.split("://", 1)[-1].rstrip("/")


@dataclass(frozen=True)
class _Server:
    """Where the server listens, and whether it is a development server."""

    host: str
    port: int
    development: bool
    unix_socket: bool = False


class Ductly:
    """Serve a FastAPI (or any Starlette) app on a public HTTPS URL in development.

    ``Ductly(app)`` is all it takes. Keyword arguments, each defaulting to the
    environment variable of the same name in upper case with ``DUCTLY_`` in
    front:

    *enabled*
        ``None`` (default): open the tunnel under ``fastapi dev`` and
        ``uvicorn --reload`` only. ``True``: whenever the server starts, so
        also under ``fastapi run`` or plain ``uvicorn``. ``False``: never.
    *port*
        The port to serve. Default: the one the server was started with.
        Needed only for servers other than uvicorn (with ``enabled=True``).
    *hostname*
        A reserved hostname, instead of your account's permanent URL.
    *temporary*
        ``True`` for a fresh temporary URL on every run.
    *api_key*
        Portal API key. Default: ``DUCTLY_API_KEY``, then the saved sign-in.
    """

    def __init__(
        self,
        app: Starlette,
        *,
        enabled: bool | None = None,
        port: int | None = None,
        hostname: str | None = None,
        temporary: bool | None = None,
        api_key: str | None = None,
    ) -> None:
        self.app = app
        self.enabled = enabled
        self.port = port
        self.hostname = hostname
        self.temporary = temporary
        self.api_key = api_key

        inner = app.router.lifespan_context
        app.router.lifespan_context = self._wrap_lifespan(inner)

        server = _fastapi_cli_server()
        if server is not None and not os.environ.get(_CLI_DECIDED_ENV):
            self._open_in_cli_process(server)
            os.environ[_CLI_DECIDED_ENV] = "1"

    # -- 1. In the FastAPI CLI's process ----------------------------------

    def _open_in_cli_process(self, server: _Server) -> None:
        if not self._should_open(server):
            return
        tunnel = _open_sync(self, server)
        if tunnel is not None:
            os.environ[PUBLIC_URL_ENV] = tunnel.url
            atexit.register(tunnel.close)

    # -- 2. In the app's lifespan ------------------------------------------

    def _wrap_lifespan(
        self, inner: Callable[[Any], AbstractAsyncContextManager[Any]]
    ) -> Callable[[Any], AbstractAsyncContextManager[Any]]:
        @asynccontextmanager
        async def lifespan(app: Any) -> AsyncIterator[Any]:
            tunnel = None
            if not os.environ.get(_CLI_DECIDED_ENV):  # the CLI's process didn't decide
                server = _uvicorn_server()
                if self._should_open(server):
                    tunnel = await _open_async(self, server)
                    if tunnel is not None:
                        os.environ[PUBLIC_URL_ENV] = tunnel.url
            host = public_host()
            if host:
                _trust_public_host(self.app, host)
            try:
                async with inner(app) as state:
                    yield state
            finally:
                if tunnel is not None:
                    os.environ.pop(PUBLIC_URL_ENV, None)
                    await tunnel.close()

        return lifespan

    # -- Options ------------------------------------------------------------

    def _should_open(self, server: _Server | None) -> bool:
        enabled = self.enabled
        if enabled is None:
            enabled = _bool_env("DUCTLY_ENABLED")
        if enabled is None:
            enabled = server is not None and server.development
        if not enabled:
            return False
        if server is None and self.port is None:
            _warn(
                "can't tell which port the server listens on, so no public URL. "
                "Pass Ductly(app, port=...)."
            )
            return False
        if server is not None and server.unix_socket and self.port is None:
            _warn("the server listens on a Unix socket, not a port, so no public URL.")
            return False
        if self.port is None and server is not None and server.port == 0:
            _warn("port 0 picks a random port, so no public URL. Pass --port.")
            return False
        return True

    def _address(self, server: _Server | None) -> tuple[str, int]:
        host = _local_host(server.host) if server is not None else "127.0.0.1"
        port = self.port if self.port is not None else server.port  # type: ignore[union-attr]
        return host, port

    def _connect_options(self) -> dict[str, Any]:
        temporary = self.temporary
        if temporary is None:
            temporary = _bool_env("DUCTLY_TEMPORARY") or False
        return {
            "hostname": self.hostname or _str_env("DUCTLY_HOSTNAME"),
            "temporary": temporary,
            "api_key": self._api_key(),
            "on_event": _on_event,
            "portal_url": _str_env("DUCTLY_PORTAL_URL"),
            "conduit": _str_env("DUCTLY_CONDUIT"),
            "cacert": _str_env("DUCTLY_CACERT"),
            "server_name": _str_env("DUCTLY_SERVER_NAME"),
        }

    def _api_key(self) -> str | None:
        return self.api_key or _str_env("DUCTLY_API_KEY")


# -- Finding the server -------------------------------------------------------


def _fastapi_cli_server() -> _Server | None:
    """The address of ``fastapi dev`` / ``fastapi run``, when this process is
    the FastAPI CLI importing the app. None anywhere else.

    The CLI imports the app from its ``_run(..., host, port, command)``, which
    is on the call stack while ``Ductly(app)`` runs at import time.
    """
    if "fastapi_cli.cli" not in sys.modules:
        return None
    frame = sys._getframe(1)
    while frame is not None:
        if frame.f_globals.get("__name__") == "fastapi_cli.cli":
            local = frame.f_locals
            command = local.get("command", frame.f_code.co_name)
            if command in ("dev", "run") and "port" in local:
                default_host = "127.0.0.1" if command == "dev" else "0.0.0.0"
                return _Server(
                    host=str(local.get("host") or default_host),
                    port=int(local.get("port") or 8000),
                    development=command == "dev",
                )
        frame = frame.f_back  # type: ignore[assignment]
    return None


def _uvicorn_server() -> _Server | None:
    """The address of the uvicorn server running this lifespan, if any.

    uvicorn runs the lifespan in a task of its ``LifespanOn.main()``, whose
    ``self.config`` is the server's ``uvicorn.Config``.
    """
    try:
        task = asyncio.current_task()
    except RuntimeError:  # pragma: no cover - always called from the loop
        return None
    coro = task.get_coro() if task is not None else None
    frame = getattr(coro, "cr_frame", None)
    owner = frame.f_locals.get("self") if frame is not None else None
    config: Any = getattr(owner, "config", None)
    if config is None or type(config).__module__ != "uvicorn.config":
        return None
    return _Server(
        host=str(config.host or "127.0.0.1"),
        port=int(config.port),
        development=bool(config.reload),
        unix_socket=bool(config.uds) or config.fd is not None,
    )


def _local_host(host: str) -> str:
    """Where the tunnel dials the server: its bind address, or the matching
    loopback address when it binds every interface."""
    host = host.strip("[]")
    if host == "::":
        return "::1"
    if host in ("0.0.0.0", "0", ""):
        return "127.0.0.1"
    return host


# -- Opening the tunnel -------------------------------------------------------


def _open_sync(ductly: Ductly, server: _Server) -> Tunnel | None:
    if not auth.is_signed_in(ductly._api_key()) and not _sign_in_sync():
        return None
    host, port = ductly._address(server)
    _say("Opening a Ductly tunnel…")
    try:
        tunnel = connect(port, host=host, **ductly._connect_options())
    except DuctlyError as exc:
        _failed(exc)
        return None
    _announce(tunnel.url, tunnel.temporary, tunnel.local_addr)
    return tunnel


async def _open_async(ductly: Ductly, server: _Server | None) -> AsyncTunnel | None:
    if not auth.is_signed_in(ductly._api_key()) and not await _sign_in_async():
        return None
    host, port = ductly._address(server)
    _say("Opening a Ductly tunnel…")
    try:
        tunnel = await aconnect(port, host=host, **ductly._connect_options())
    except DuctlyError as exc:
        _failed(exc)
        return None
    _announce(tunnel.url, tunnel.temporary, tunnel.local_addr)
    return tunnel


def _interactive() -> bool:
    if sys.stdin.isatty() and sys.stdout.isatty():
        return True
    _warn("not signed in, so no public URL. Run `ductly auth login` once, or set DUCTLY_API_KEY.")
    return False


def _sign_in_sync() -> bool:
    if not _interactive():
        return False
    _say("Ductly needs a free account to serve a public URL (a one-time sign-in).")
    try:
        auth.login(out=sys.stdout)
    except (DuctlyError, KeyboardInterrupt) as exc:
        _warn(f"sign-in failed ({exc}); continuing without a tunnel.")
        return False
    return True


async def _sign_in_async() -> bool:
    if not _interactive():
        return False
    _say("Ductly needs a free account to serve a public URL (a one-time sign-in).")
    try:
        await auth.alogin(out=sys.stdout)
    except DuctlyError as exc:
        _warn(f"sign-in failed ({exc}); continuing without a tunnel.")
        return False
    return True


def _trust_public_host(app: Starlette, host: str) -> None:
    """Add *host* to every ``TrustedHostMiddleware`` in the app's middleware.

    Requests come through the tunnel with the public ``Host``. Starlette
    builds the middleware stack on the first ASGI call, the lifespan's, so it
    exists here; only this process's instances change.
    """
    seen: set[int] = set()
    layer: Any = app.middleware_stack
    while layer is not None and id(layer) not in seen:
        seen.add(id(layer))
        if (
            isinstance(layer, TrustedHostMiddleware)
            and not layer.allow_any
            and host not in layer.allowed_hosts
        ):
            layer.allowed_hosts = [*layer.allowed_hosts, host]
        layer = getattr(layer, "app", None)


# -- Output -------------------------------------------------------------------


def _say(message: str) -> None:
    print(message, flush=True)


def _warn(message: str) -> None:
    print(f"Ductly: {message}", file=sys.stderr, flush=True)


def _failed(exc: DuctlyError) -> None:
    _warn(f"{exc}\nThe server runs locally only. Set DUCTLY_ENABLED=0 to skip the tunnel.")


def _announce(url: str, temporary: bool, local_addr: str) -> None:
    kind = "temporary URL" if temporary else "permanent URL"
    _say(f"Ductly: serving {url}  ({kind} → http://{local_addr})")


def _on_event(kind: str, message: str) -> None:
    if kind in ("online", "closed"):
        return  # already announced, or we closed it
    if kind in ("warning", "reconnecting", "error"):
        _warn(message)
    else:
        _say(f"Ductly: {message}")


def _str_env(name: str) -> str | None:
    return os.environ.get(name) or None


def _bool_env(name: str) -> bool | None:
    value = os.environ.get(name)
    if value is None:
        return None
    return value.strip().lower() not in ("0", "false", "no", "off", "")
