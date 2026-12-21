"""App config for the Ductly Django integration."""

from __future__ import annotations

import os

from django.apps import AppConfig

from ductly.django._hosts import PUBLIC_HOST_ENV, trust_public_host


class DuctlyConfig(AppConfig):
    name = "ductly.django"
    # The last path component ("django") would be a confusing app label.
    label = "ductly"
    verbose_name = "Ductly"

    def ready(self) -> None:
        # runserver's autoreloader runs the server in a child process; the
        # parent opened the tunnel and passed its hostname down in the
        # environment, so the child (which serves the requests) trusts it.
        host = os.environ.get(PUBLIC_HOST_ENV)
        if host:
            trust_public_host(host)
