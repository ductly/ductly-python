"""``runserver`` that also serves the app on a public Ductly URL.

Subclasses whichever ``runserver`` is otherwise in effect
(``django.contrib.staticfiles``'s when installed, else the core one), so
static files, autoreload, threading and every other option behave as before.
For this override to win, ``"ductly.django"`` must come before
``"django.contrib.staticfiles"`` in ``INSTALLED_APPS``.
"""

from __future__ import annotations

import atexit
import os
import sys
from typing import Any

from django.conf import settings

try:  # keep static file serving when django.contrib.staticfiles is installed
    from django.contrib.staticfiles.management.commands.runserver import (
        Command as BaseRunserverCommand,
    )
except ImportError:  # pragma: no cover - staticfiles is almost always installed
    from django.core.management.commands.runserver import (  # type: ignore[assignment]
        Command as BaseRunserverCommand,
    )
from django.utils.autoreload import DJANGO_AUTORELOAD_ENV

from ductly import auth
from ductly.django._hosts import PUBLIC_HOST_ENV, trust_public_host
from ductly.errors import DuctlyError
from ductly.tunnel import Tunnel, connect


class Command(BaseRunserverCommand):
    help = BaseRunserverCommand.help + " Also serves it on a public HTTPS URL via Ductly."

    def add_arguments(self, parser: Any) -> None:
        super().add_arguments(parser)
        group = parser.add_mutually_exclusive_group()
        group.add_argument(
            "--ductly",
            action="store_true",
            dest="ductly",
            default=None,
            help="Serve this server on a public HTTPS URL via Ductly (the default "
            "unless DUCTLY_ENABLED = False).",
        )
        group.add_argument(
            "--no-ductly",
            action="store_false",
            dest="ductly",
            help="Don't open a Ductly tunnel for this run.",
        )

    def run(self, **options: Any) -> None:
        # Open the tunnel only in the outer process: with the autoreloader on
        # it is the supervisor that outlives every reload, so one tunnel stays
        # up across code changes. The reloaded child (RUN_MAIN=true) only
        # learns the hostname, through the environment (see apps.ready).
        is_reloaded_child = os.environ.get(DJANGO_AUTORELOAD_ENV) == "true"
        if not is_reloaded_child and self._ductly_enabled(options.get("ductly")):
            tunnel = self._open_tunnel()
            if tunnel is not None:
                os.environ[PUBLIC_HOST_ENV] = tunnel.hostname
                # Same process when --noreload: apps.ready() has already run.
                trust_public_host(tunnel.hostname)
        super().run(**options)

    @staticmethod
    def _ductly_enabled(flag: bool | None) -> bool:
        if flag is not None:
            return flag
        return _bool_setting("DUCTLY_ENABLED", default=True)

    def _local_host(self) -> str:
        """Where the tunnel dials the dev server: its bind address, or the
        matching loopback address when it binds every interface."""
        addr = str(getattr(self, "addr", ""))
        if ":" in addr:  # IPv6 literal (runserver -6, or [::]:8000)
            return "::1" if addr == "::" else addr
        if addr in ("0.0.0.0", "0", ""):
            return "127.0.0.1"
        return addr

    def _open_tunnel(self) -> Tunnel | None:
        api_key = _str_setting("DUCTLY_API_KEY")
        if not auth.is_signed_in(api_key) and not self._sign_in():
            return None

        self.stdout.write("Opening a Ductly tunnel…")
        try:
            tunnel = connect(
                int(getattr(self, "port", 8000)),
                host=self._local_host(),
                hostname=_str_setting("DUCTLY_HOSTNAME"),
                temporary=_bool_setting("DUCTLY_TEMPORARY", default=False),
                api_key=api_key,
                on_event=self._on_event,
                portal_url=_str_setting("DUCTLY_PORTAL_URL"),
                conduit=_str_setting("DUCTLY_CONDUIT"),
                cacert=_str_setting("DUCTLY_CACERT"),
                server_name=_str_setting("DUCTLY_SERVER_NAME"),
            )
        except DuctlyError as exc:
            self.stderr.write(
                self.style.ERROR(f"Ductly: {exc}")
                + "\nThe development server runs locally only. Pass --no-ductly to skip "
                "the tunnel."
            )
            return None

        atexit.register(tunnel.close)
        kind = "temporary URL" if tunnel.temporary else "permanent URL"
        self.stdout.write(
            self.style.SUCCESS(f"Ductly: serving {tunnel.url}")
            + f"  ({kind} → http://{tunnel.local_addr})"
        )
        return tunnel

    def _sign_in(self) -> bool:
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            self.stderr.write(
                self.style.WARNING(
                    "Ductly: not signed in, so no public URL. Run `python -m ductly login` "
                    "once, or set DUCTLY_API_KEY."
                )
            )
            return False
        self.stdout.write("Ductly needs a free account to serve a public URL (a one-time sign-in).")
        try:
            auth.login(out=self.stdout)
        except (DuctlyError, KeyboardInterrupt) as exc:
            self.stderr.write(
                self.style.WARNING(f"Ductly: sign-in failed ({exc}); continuing without a tunnel.")
            )
            return False
        return True

    def _on_event(self, kind: str, message: str) -> None:
        if kind == "online":
            return  # already announced
        if kind in ("warning", "reconnecting"):
            self.stderr.write(self.style.WARNING(f"Ductly: {message}"))
        elif kind == "error":
            self.stderr.write(self.style.ERROR(f"Ductly: {message}"))
        elif kind == "closed":
            return
        else:
            self.stdout.write(f"Ductly: {message}")


def _setting(name: str) -> object:
    """A DUCTLY_* value from Django settings, else from the environment."""
    value = getattr(settings, name, None)
    if value is None:
        value = os.environ.get(name)
    return value


def _str_setting(name: str) -> str | None:
    value = _setting(name)
    if value is None or value == "":
        return None
    return str(value)


def _bool_setting(name: str, *, default: bool) -> bool:
    value = _setting(name)
    if value is None:
        return default
    if isinstance(value, str):
        return value.strip().lower() not in ("0", "false", "no", "off", "")
    return bool(value)
