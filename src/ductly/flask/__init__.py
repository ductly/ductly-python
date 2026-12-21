"""Ductly for Flask: ``flask run`` serves your app on a public HTTPS URL.

Install with ``pip install "ductly[flask]"`` and register the extension::

    from flask import Flask
    from ductly.flask import Ductly

    app = Flask(__name__)
    Ductly(app)

or, with an application factory, ``ductly = Ductly()`` and
``ductly.init_app(app)`` in the factory.

``flask run`` (and ``app.run()``) then opens a Ductly tunnel to the
development server and prints its public URL. The tunnel is opened by the
reloader's outer process, so it survives code reloads, and the public hostname
is added to ``TRUSTED_HOSTS`` when you set it. Production servers (gunicorn,
uWSGI, waitress, ...) never start the development server, so they never open
a tunnel.

Config keys (all optional; each falls back to the environment variable of the
same name, so ``DUCTLY_ENABLED=0 flask run`` skips the tunnel for one run):

``DUCTLY_ENABLED``
    Open the tunnel whenever the development server starts (default ``True``).
``DUCTLY_HOSTNAME``
    A reserved hostname to serve, instead of your account's permanent URL.
``DUCTLY_TEMPORARY``
    ``True`` for a fresh temporary URL on every run.
``DUCTLY_API_KEY``
    Portal API key. Default: ``DUCTLY_API_KEY`` from the environment, then
    the saved sign-in (``ductly auth login``). When there is none and the
    terminal is interactive, you are signed in through the browser first.
``DUCTLY_PORTAL_URL``, ``DUCTLY_CONDUIT``, ``DUCTLY_CACERT``, ``DUCTLY_SERVER_NAME``
    For a self-hosted Ductly only: the portal, the conduit (``host:port``),
    an extra CA certificate (PEM path) and the conduit's TLS name.
    ``DUCTLY_DOMAIN`` in the environment sets the first two from one apex.
"""

from ductly.flask._ext import PUBLIC_URL_ENV, Ductly, public_host, public_url

__all__ = ["PUBLIC_URL_ENV", "Ductly", "public_host", "public_url"]
