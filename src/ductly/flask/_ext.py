"""The Flask extension: open a tunnel when the development server starts.

``flask run`` and ``app.run()`` both start the development server with
``werkzeug.serving.run_simple``, after the app is loaded and, with the
reloader on, in the outer process that binds the socket and restarts the
server on every code change. Wrapping ``run_simple`` therefore opens the
tunnel to the exact address, once, in the process that outlives reloads.
The reloaded child (``WERKZEUG_RUN_MAIN=true``) only learns the public URL,
through the environment, when it loads the app and calls :meth:`Ductly.init_app`.

The wrapper is installed the first time an app registers the extension, and
passes every call for an app that didn't straight through.
"""

from __future__ import annotations

import atexit
import os
import sys
import weakref
from collections.abc import Callable
from typing import Any

import click
import flask.cli
import werkzeug.serving
from flask import Flask
from werkzeug.serving import is_running_from_reloader

from ductly import auth
from ductly.errors import DuctlyError
from ductly.tunnel import Tunnel, connect

__all__ = ["PUBLIC_URL_ENV", "Ductly", "public_host", "public_url"]

#: Set once the tunnel is online. The reloader's child processes inherit it.
PUBLIC_URL_ENV = "DUCTLY_FLASK_PUBLIC_URL"

# The real development server, captured before any wrapping.
_real_run_simple: Callable[..., Any] = werkzeug.serving.run_simple
# Apps that registered the extension; others are served without a tunnel.
_apps: weakref.WeakSet[Flask] = weakref.WeakSet()


def public_url() -> str | None:
    """The tunnel's public URL, e.g. ``https://quiet-river.via.ductly.io``.

    None until the development server opened a tunnel, and under production
    servers. Available in the reloader's child process too.
    """
    return os.environ.get(PUBLIC_URL_ENV) or None


def public_host() -> str | None:
    """The tunnel's public hostname, e.g. ``quiet-river.via.ductly.io``, or None."""
    url = public_url()
    if url is None:
        return None
    return url.split("://", 1)[-1].rstrip("/")


class Ductly:
    """Serve the app on a public HTTPS URL whenever its development server runs.

    ``Ductly(app)``, or ``Ductly()`` and later :meth:`init_app` for an
    application factory.
    """

    def __init__(self, app: Flask | None = None) -> None:
        if app is not None:
            self.init_app(app)

    def init_app(self, app: Flask) -> None:
        app.extensions["ductly"] = self
        _apps.add(app)
        _install()
        # In the reloader's child, the parent already opened the tunnel.
        host = public_host()
        if host:
            trust_public_host(app, host)


def trust_public_host(app: Flask, host: str) -> None:
    """Add *host* to ``TRUSTED_HOSTS``, when the app restricts hosts at all.

    Requests reach the development server through the tunnel as plain HTTP
    with the public ``Host``. Flask accepts any host unless ``TRUSTED_HOSTS``
    is set, so it is left alone when it is None. Only the running process's
    config changes.
    """
    trusted = app.config.get("TRUSTED_HOSTS")
    if trusted is None:
        return
    trusted = list(trusted)
    if host not in trusted:
        trusted.append(host)
    app.config["TRUSTED_HOSTS"] = trusted


def _install() -> None:
    """Wrap ``run_simple`` where ``flask run`` and ``app.run()`` look it up."""
    if getattr(werkzeug.serving.run_simple, "_ductly", False):
        return
    werkzeug.serving.run_simple = _run_simple
    # flask.cli imported it by name (from werkzeug import run_simple).
    flask.cli.run_simple = _run_simple  # type: ignore[attr-defined]


def _run_simple(hostname: str, port: int, application: Any, *args: Any, **kwargs: Any) -> Any:
    tunnel = None
    if application in _apps and not is_running_from_reloader():
        tunnel = _open_for(application, hostname, port)
    try:
        return _real_run_simple(hostname, port, application, *args, **kwargs)
    finally:
        if tunnel is not None:
            tunnel.close()
            os.environ.pop(PUBLIC_URL_ENV, None)


_run_simple._ductly = True  # type: ignore[attr-defined]


def _open_for(app: Flask, hostname: str, port: int) -> Tunnel | None:
    if not _bool_setting(app, "DUCTLY_ENABLED", default=True):
        return None
    if hostname.startswith("unix://"):
        _warn("the server listens on a Unix socket, not a port, so no public URL.")
        return None
    if not port:
        _warn("port 0 picks a random port, so no public URL. Pass --port.")
        return None
    tunnel = _open_tunnel(app, _local_host(hostname), int(port))
    if tunnel is not None:
        os.environ[PUBLIC_URL_ENV] = tunnel.url
        # The same process serves requests when the reloader is off.
        trust_public_host(app, tunnel.hostname)
    return tunnel


def _local_host(host: str) -> str:
    """Where the tunnel dials the server: its bind address, or the matching
    loopback address when it binds every interface."""
    host = host.strip("[]")
    if host == "::":
        return "::1"
    if host in ("0.0.0.0", "0", ""):
        return "127.0.0.1"
    return host


def _open_tunnel(app: Flask, host: str, port: int) -> Tunnel | None:
    api_key = _str_setting(app, "DUCTLY_API_KEY")
    if not auth.is_signed_in(api_key) and not _sign_in():
        return None

    click.echo("Opening a Ductly tunnel…")
    try:
        tunnel = connect(
            port,
            host=host,
            hostname=_str_setting(app, "DUCTLY_HOSTNAME"),
            temporary=_bool_setting(app, "DUCTLY_TEMPORARY", default=False),
            api_key=api_key,
            on_event=_on_event,
            portal_url=_str_setting(app, "DUCTLY_PORTAL_URL"),
            conduit=_str_setting(app, "DUCTLY_CONDUIT"),
            cacert=_str_setting(app, "DUCTLY_CACERT"),
            server_name=_str_setting(app, "DUCTLY_SERVER_NAME"),
        )
    except DuctlyError as exc:
        click.secho(f"Ductly: {exc}", fg="red", err=True)
        click.echo(
            "The development server runs locally only. Run with DUCTLY_ENABLED=0 to "
            "skip the tunnel.",
            err=True,
        )
        return None

    # A safety net for exits that skip run_simple's finally (os._exit aside).
    atexit.register(tunnel.close)
    kind = "temporary URL" if tunnel.temporary else "permanent URL"
    click.echo(
        click.style(f"Ductly: serving {tunnel.url}", fg="green")
        + f"  ({kind} → http://{tunnel.local_addr})"
    )
    return tunnel


def _sign_in() -> bool:
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        _warn(
            "not signed in, so no public URL. Run `ductly auth login` once, or set DUCTLY_API_KEY."
        )
        return False
    click.echo("Ductly needs a free account to serve a public URL (a one-time sign-in).")
    try:
        auth.login(out=sys.stdout)
    except (DuctlyError, KeyboardInterrupt) as exc:
        _warn(f"sign-in failed ({exc}); continuing without a tunnel.")
        return False
    return True


def _on_event(kind: str, message: str) -> None:
    if kind in ("online", "closed"):
        return  # already announced, or we closed it
    if kind in ("warning", "reconnecting"):
        _warn(message)
    elif kind == "error":
        click.secho(f"Ductly: {message}", fg="red", err=True)
    else:
        click.echo(f"Ductly: {message}")


def _warn(message: str) -> None:
    click.secho(f"Ductly: {message}", fg="yellow", err=True)


def _setting(app: Flask, name: str) -> object:
    """A DUCTLY_* value from the app's config, else from the environment."""
    value = app.config.get(name)
    if value is None:
        value = os.environ.get(name)
    return value


def _str_setting(app: Flask, name: str) -> str | None:
    value = _setting(app, name)
    if value is None or value == "":
        return None
    return str(value)


def _bool_setting(app: Flask, name: str, *, default: bool) -> bool:
    value = _setting(app, name)
    if value is None:
        return default
    if isinstance(value, str):
        return value.strip().lower() not in ("0", "false", "no", "off", "")
    return bool(value)
