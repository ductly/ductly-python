"""``python -m ductly.fastapi``: run the FastAPI CLI or uvicorn behind a Ductly tunnel.

``fastapi dev``, ``fastapi run`` and the ``uvicorn`` command all start the
server through ``uvicorn.run(app, host=..., port=..., ...)``, in the process
that also supervises ``--reload`` and ``--workers``. Wrapping that call opens
the tunnel to the exact address the server binds, once, in the process that
outlives every reload. Server processes it spawns learn the public URL from
the environment (see :func:`ductly.fastapi.public_url`).
"""

from __future__ import annotations

import importlib
import inspect
import os
import sys
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from typing import Any

import click
import uvicorn

from ductly import auth
from ductly.errors import DuctlyError
from ductly.fastapi import PUBLIC_URL_ENV
from ductly.tunnel import Tunnel, connect

# The module, not the `uvicorn.main` attribute (the click command it shadows).
_uvicorn_main: Any = importlib.import_module("uvicorn.main")

USAGE = """\
usage: python -m ductly.fastapi [--ductly | --no-ductly] COMMAND [ARGS]...

Runs the FastAPI CLI, or uvicorn, and serves the app on a public HTTPS URL via
Ductly.

  python -m ductly.fastapi dev main.py              fastapi dev main.py
  python -m ductly.fastapi run main.py              fastapi run main.py
  python -m ductly.fastapi uvicorn main:app --reload   uvicorn main:app --reload

  --ductly      open the tunnel even when DUCTLY_ENABLED=false
  --no-ductly   don't open a tunnel for this run

Other arguments go to the command unchanged.
"""

_Runner = Callable[..., Any]


def main(argv: Sequence[str] | None = None) -> None:
    args = list(sys.argv[1:] if argv is None else argv)
    flag: bool | None = None
    if "--ductly" in args and "--no-ductly" in args:
        _usage_error("--ductly and --no-ductly can't be used together")
    if "--ductly" in args:
        args.remove("--ductly")
        flag = True
    if "--no-ductly" in args:
        args.remove("--no-ductly")
        flag = False

    if not args or args[0] in ("-h", "--help", "help"):
        sys.stdout.write(USAGE)
        return

    enabled = flag if flag is not None else _bool_env("DUCTLY_ENABLED", default=True)
    command, rest = args[0], args[1:]
    with _tunnel_on_uvicorn_run(enabled):
        if command == "uvicorn":
            _uvicorn_main.main.main(args=rest, prog_name="uvicorn")
        else:
            cli = _fastapi_cli()
            cli(args=args, prog_name="fastapi")


def _fastapi_cli() -> Callable[..., Any]:
    try:
        from fastapi_cli.cli import app
    except ImportError:
        _usage_error(
            'the FastAPI CLI is not installed: pip install "ductly[fastapi]" '
            '(or "fastapi[standard]"). To run uvicorn directly, use '
            "`python -m ductly.fastapi uvicorn main:app`."
        )
    return app


def _usage_error(message: str) -> Any:
    click.secho(f"Ductly: {message}", fg="red", err=True)
    raise SystemExit(2)


@contextmanager
def _tunnel_on_uvicorn_run(enabled: bool) -> Iterator[None]:
    """Make ``uvicorn.run`` open a tunnel first and close it when it returns.

    The FastAPI CLI calls ``uvicorn.run``; the uvicorn command calls the
    ``run`` global of ``uvicorn.main``. Both are patched, and restored after.
    """
    originals = (uvicorn.run, _uvicorn_main.run)
    if enabled:
        uvicorn.run = _wrap(uvicorn.run)
        _uvicorn_main.run = _wrap(_uvicorn_main.run)
    try:
        yield
    finally:
        uvicorn.run, _uvicorn_main.run = originals


def _wrap(run: _Runner) -> _Runner:
    signature = inspect.signature(run)

    def run_with_tunnel(*args: Any, **kwargs: Any) -> Any:
        bound = signature.bind_partial(*args, **kwargs)
        options = {
            name: bound.arguments.get(name, param.default)
            for name, param in signature.parameters.items()
            if name in ("host", "port", "uds", "fd")
        }
        tunnel = _open_for(options)
        try:
            return run(*args, **kwargs)
        finally:
            if tunnel is not None:
                tunnel.close()
                os.environ.pop(PUBLIC_URL_ENV, None)

    return run_with_tunnel


def _open_for(options: dict[str, Any]) -> Tunnel | None:
    if options.get("uds") or options.get("fd") is not None:
        click.secho(
            "Ductly: the server listens on a Unix socket or file descriptor, not a "
            "port, so no public URL.",
            fg="yellow",
            err=True,
        )
        return None
    port = int(options.get("port") or 8000)
    if port == 0:
        click.secho(
            "Ductly: port 0 picks a random port, so no public URL. Pass --port.",
            fg="yellow",
            err=True,
        )
        return None
    tunnel = _open_tunnel(_local_host(str(options.get("host") or "127.0.0.1")), port)
    if tunnel is not None:
        os.environ[PUBLIC_URL_ENV] = tunnel.url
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


def _open_tunnel(host: str, port: int) -> Tunnel | None:
    api_key = _str_env("DUCTLY_API_KEY")
    if not auth.is_signed_in(api_key) and not _sign_in():
        return None

    click.echo("Opening a Ductly tunnel…")
    try:
        tunnel = connect(
            port,
            host=host,
            hostname=_str_env("DUCTLY_HOSTNAME"),
            temporary=_bool_env("DUCTLY_TEMPORARY", default=False),
            api_key=api_key,
            on_event=_on_event,
            portal_url=_str_env("DUCTLY_PORTAL_URL"),
            conduit=_str_env("DUCTLY_CONDUIT"),
            cacert=_str_env("DUCTLY_CACERT"),
            server_name=_str_env("DUCTLY_SERVER_NAME"),
        )
    except DuctlyError as exc:
        click.secho(f"Ductly: {exc}", fg="red", err=True)
        click.echo("The server runs locally only. Pass --no-ductly to skip the tunnel.", err=True)
        return None

    kind = "temporary URL" if tunnel.temporary else "permanent URL"
    click.echo(
        click.style(f"Ductly: serving {tunnel.url}", fg="green")
        + f"  ({kind} → http://{tunnel.local_addr})"
    )
    return tunnel


def _sign_in() -> bool:
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        click.secho(
            "Ductly: not signed in, so no public URL. Run `ductly auth login` once, "
            "or set DUCTLY_API_KEY.",
            fg="yellow",
            err=True,
        )
        return False
    click.echo("Ductly needs a free account to serve a public URL (a one-time sign-in).")
    try:
        auth.login(out=sys.stdout)
    except (DuctlyError, KeyboardInterrupt) as exc:
        click.secho(
            f"Ductly: sign-in failed ({exc}); continuing without a tunnel.",
            fg="yellow",
            err=True,
        )
        return False
    return True


def _on_event(kind: str, message: str) -> None:
    if kind in ("online", "closed"):
        return  # already announced, or we closed it
    if kind in ("warning", "reconnecting"):
        click.secho(f"Ductly: {message}", fg="yellow", err=True)
    elif kind == "error":
        click.secho(f"Ductly: {message}", fg="red", err=True)
    else:
        click.echo(f"Ductly: {message}")


def _str_env(name: str) -> str | None:
    return os.environ.get(name) or None


def _bool_env(name: str, *, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() not in ("0", "false", "no", "off", "")
