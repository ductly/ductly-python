"""Ductly for FastAPI: serve your app on a public HTTPS URL while you develop.

Install with ``pip install "ductly[fastapi]"`` and add one line::

    from fastapi import FastAPI
    from ductly.fastapi import Ductly

    app = FastAPI()
    Ductly(app)

Then run it as usual. ``fastapi dev main.py`` and ``uvicorn main:app --reload``
open a Ductly tunnel to the server and print its public URL. Under
``fastapi dev`` the tunnel is opened once, by the process that watches for
changes, so it survives code reloads. Under ``uvicorn --reload`` it is reopened
on the same URL after each reload.

The tunnel opens on its own only in development (``fastapi dev``, or uvicorn
with ``--reload``), so the same app deployed with ``fastapi run``, uvicorn,
gunicorn and so on never opens one, unless ``enabled=True`` or
``DUCTLY_ENABLED=1`` says to. Any Starlette app works the same way.

Options are keyword arguments of :class:`Ductly`; each falls back to the
environment variable of the same name (``DUCTLY_ENABLED``, ``DUCTLY_HOSTNAME``,
``DUCTLY_TEMPORARY``, ``DUCTLY_API_KEY``), so ``DUCTLY_ENABLED=0 fastapi dev``
skips the tunnel for one run. ``DUCTLY_PORTAL_URL``, ``DUCTLY_CONDUIT``,
``DUCTLY_CACERT`` and ``DUCTLY_SERVER_NAME`` (or ``DUCTLY_DOMAIN``) are for a
self-hosted Ductly.

The app can read the URL with :func:`public_url` and :func:`public_host`, for
example in its own lifespan to register webhooks. If the app uses Starlette's
``TrustedHostMiddleware``, the public host is added to its allowed hosts.
"""

from ductly.fastapi._integration import PUBLIC_URL_ENV, Ductly, public_host, public_url

__all__ = ["PUBLIC_URL_ENV", "Ductly", "public_host", "public_url"]
