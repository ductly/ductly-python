"""Ductly for FastAPI: ``fastapi dev`` serves your app on a public HTTPS URL.

Install with ``pip install "ductly[fastapi]"`` and put ``python -m ductly.fastapi``
in front of the command you already use::

    python -m ductly.fastapi dev main.py         # instead of: fastapi dev main.py
    python -m ductly.fastapi run main.py         # instead of: fastapi run main.py
    python -m ductly.fastapi uvicorn main:app --reload   # instead of: uvicorn ...

Every argument after the command goes to the FastAPI CLI (or uvicorn) unchanged.
It opens a Ductly tunnel to the port the server binds and prints the public URL.
The tunnel is opened by the outer process, the one that supervises
``--reload`` and ``--workers``, so it survives code reloads.

Your app can read the public URL with :func:`public_url` and
:func:`public_host`, for example to register webhooks, or to add the host to
Starlette's ``TrustedHostMiddleware``.

Configuration (all optional): environment variables, since FastAPI has no
settings module.

``DUCTLY_ENABLED``
    Open the tunnel on every run (default ``true``). With ``false``, pass
    ``--ductly`` to open it for one run; ``--no-ductly`` skips it for one run
    either way.
``DUCTLY_HOSTNAME``
    A reserved hostname to serve, instead of your account's permanent URL.
``DUCTLY_TEMPORARY``
    ``true`` for a fresh temporary URL on every run.
``DUCTLY_API_KEY``
    Portal API key. Default: the saved sign-in (``ductly auth login``). When
    there is none and the terminal is interactive, you are signed in through
    the browser first.
``DUCTLY_PORTAL_URL``, ``DUCTLY_CONDUIT``, ``DUCTLY_CACERT``, ``DUCTLY_SERVER_NAME``
    For a self-hosted Ductly only: the portal, the conduit (``host:port``),
    an extra CA certificate (PEM path) and the conduit's TLS name.
    ``DUCTLY_DOMAIN`` sets the first two from one apex.
"""

from __future__ import annotations

import os

__all__ = ["PUBLIC_URL_ENV", "public_host", "public_url"]

#: Set by ``python -m ductly.fastapi`` once the tunnel is online. Server
#: processes it starts, including reload and worker processes, inherit it.
PUBLIC_URL_ENV = "DUCTLY_FASTAPI_PUBLIC_URL"


def public_url() -> str | None:
    """The tunnel's public URL, e.g. ``https://quiet-river.via.ductly.io``.

    None when the app was not started by ``python -m ductly.fastapi``, or the
    tunnel could not be opened.
    """
    return os.environ.get(PUBLIC_URL_ENV) or None


def public_host() -> str | None:
    """The tunnel's public hostname, e.g. ``quiet-river.via.ductly.io``, or None."""
    url = public_url()
    if url is None:
        return None
    return url.split("://", 1)[-1].rstrip("/")
